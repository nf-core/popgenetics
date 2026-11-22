/*
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    IMPORT MODULES / SUBWORKFLOWS / FUNCTIONS
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
*/
include { POPMAP_FROM_FAM        } from '../modules/local/popmap_from_fam/main'
include { POPMAP_CHECK           } from '../modules/local/popmap_check/main'
include { PLINK_QC_PCA           } from '../subworkflows/local/plink_qc_pca'
include { PCA_PLOTTING           } from '../subworkflows/local/pca_plotting'
include { ADMIXTURE_ANCESTRY    } from '../subworkflows/local/admixture_ancestry'
include { POPULATION_FREQUENCIES } from '../subworkflows/local/population_frequencies'
include { TREEMIX_ANALYSIS        } from '../subworkflows/local/treemix_analysis'
include { PLINK_HOMOZYG           } from '../modules/nf-core/plink/homozyg/main'
include { ROH_SUMMARY             } from '../modules/local/roh_summary/main'
include { POPGEN_REPORT           } from '../modules/local/popgen_report/main'
include { MULTIQC                } from '../modules/nf-core/multiqc/main'
include { paramsSummaryMap       } from 'plugin/nf-schema'
include { paramsSummaryMultiqc   } from '../subworkflows/nf-core/utils_nfcore_pipeline'
include { softwareVersionsToYAML } from '../subworkflows/nf-core/utils_nfcore_pipeline'
include { methodsDescriptionText } from '../subworkflows/local/utils_nfcore_popgenetics_pipeline'

/*
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    RUN MAIN WORKFLOW
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
*/

workflow POPGENETICS {

    take:
    ch_genotypes // channel: [ val(meta), path(bed), path(bim), path(fam) ]
    ch_popmap    // channel: [ val(meta), path(popmap) ], popmap may be []
    multiqc_config
    multiqc_logo
    multiqc_methods_description
    outdir

    main:

    def ch_versions = channel.empty()
    def ch_multiqc_files = channel.empty()

    //
    // GATE: check every population map before any genotype analysis starts.
    // A dataset without its own map gets one from the FID column, as in POPULATION_FREQUENCIES.
    // PLINK_QC_PCA waits for this gate, so a bad map stops the run before PCA or ADMIXTURE
    // spend hours of compute. POPULATION_FREQUENCIES keeps its own check as well.
    //
    def ch_pm = ch_genotypes
        .map { meta, _bed, _bim, fam -> [ meta, fam ] }
        .join(ch_popmap, failOnMismatch: true, failOnDuplicate: true)
    def ch_pm_routed = ch_pm.branch { _meta, _fam, popmap ->
        supplied: popmap
        derived: true
    }
    POPMAP_FROM_FAM(
        ch_pm_routed.derived.map { meta, fam, _popmap -> [ meta, fam ] }
    )
    def ch_pm_resolved = ch_pm_routed.supplied
        .map { meta, fam, popmap -> [ meta, fam, popmap ] }
        .mix(
            POPMAP_FROM_FAM.out.popmap
                .join(ch_pm_routed.derived.map { meta, fam, _popmap -> [ meta, fam ] }, failOnMismatch: true, failOnDuplicate: true)
                .map { meta, popmap, fam -> [ meta, fam, popmap ] }
        )
    POPMAP_CHECK(
        ch_pm_resolved,
        params.allow_duplicate_iid
    )
    def ch_gate = POPMAP_CHECK.out.json.map { meta, json ->
        def summary = new groovy.json.JsonSlurper().parseText(json.text)
        if (summary.status == 'FAIL') {
            error("Population map check failed for dataset '${meta.id}': ${summary.message}\nEvery problem is listed in the published popmap_qc report. Fix them and run again.")
        }
        [ meta.id, summary.status ]
    }
    def ch_genotypes_gated = ch_genotypes
        .map { meta, bed, bim, fam -> [ meta.id, meta, bed, bim, fam ] }
        .join(ch_gate, failOnMismatch: true, failOnDuplicate: true)
        .map { _id, meta, bed, bim, fam, _status -> [ meta, bed, bim, fam ] }

    //
    // SUBWORKFLOW: genotype QC, LD pruning and PCA
    //
    PLINK_QC_PCA (
        ch_genotypes_gated
    )

    // Reuse the checked population map before frequency-specific size filtering.
    PCA_PLOTTING(
        PLINK_QC_PCA.out.eigenvec,
        PLINK_QC_PCA.out.eigenval,
        POPMAP_CHECK.out.popmap_qc
    )

    //
    // ROH shares the selected genotype panel, not PCA or ADMIXTURE results.
    // Empty input disables the process without introducing a dependency on either branch.
    //
    def ch_roh_input = params.skip_roh ? channel.empty() :
        (params.skip_ld_pruning ? PLINK_QC_PCA.out.qc : PLINK_QC_PCA.out.pruned)
    PLINK_HOMOZYG(ch_roh_input)
    ROH_SUMMARY(
        PLINK_HOMOZYG.out.hom.join(ch_roh_input.map { meta, _bed, _bim, fam -> [ meta, fam ] }, failOnMismatch: true, failOnDuplicate: true),
        file("${projectDir}/modules/local/roh_summary/bin", checkIfExists: true)
    )

    //
    // SUBWORKFLOW: ADMIXTURE ancestry, following the LD-pruning choice
    //
    ADMIXTURE_ANCESTRY (
        PLINK_QC_PCA.out.qc,
        PLINK_QC_PCA.out.pruned
    )

    //
    // SUBWORKFLOW: population allele frequencies, following the LD-pruning choice
    //
    POPULATION_FREQUENCIES (
        PLINK_QC_PCA.out.qc,
        PLINK_QC_PCA.out.pruned,
        ch_popmap
    )

    //
    // TreeMix consumes the same frequencies and retained populations as the rest of the pipeline.
    //
    TREEMIX_ANALYSIS(
        POPULATION_FREQUENCIES.out.frq_strat,
        [ enabled: !params.skip_treemix,
          m: params.treemix_m, m_min: params.treemix_m_min, m_max: params.treemix_m_max,
          reps: params.treemix_reps, bootstrap: params.treemix_bootstrap,
          seed: params.treemix_seed, root: params.treemix_root,
          block_size: params.treemix_block_size,
          optm_method: params.optm_method, optm_thresh: params.optm_thresh,
          plotting_funcs: params.treemix_plotting_funcs,
          drop_positive_llik: params.treemix_drop_positive_llik ]
    )

    //
    // MODULE: scientific report, one per dataset, from this run's outputs only.
    // Every expected file is listed per section; one that never arrives stays null in the
    // manifest and the report marks that section "missing" instead of hiding it.
    //
    if (!params.skip_report) {
        // Checked now, before any compute, so a typo does not surface only at the end of a long run.
        if (params.report_admixture_k && !params.skip_admixture) {
            def requested_k = params.report_admixture_k.toString().tokenize(',')*.trim()
            def bad_k = requested_k.findAll { k -> !(k ==~ /\d+/) || !((k as Integer) in (params.admixture_k_min..params.admixture_k_max)) }
            if (bad_k) {
                error("--report_admixture_k: ${bad_k.join(', ')} is not a K in admixture_k_min..admixture_k_max (${params.admixture_k_min}..${params.admixture_k_max})")
            }
        }
        def ch_report_files = channel.empty()
            .mix(PLINK_QC_PCA.out.summary.map { meta, f -> [ meta.id, [ 'qc', 'summary', f ] ] })
            .mix(PLINK_QC_PCA.out.metrics.flatMap { meta, smiss, vmiss, afreq ->
                [ [ meta.id, [ 'qc', 'smiss', smiss ] ], [ meta.id, [ 'qc', 'vmiss', vmiss ] ], [ meta.id, [ 'qc', 'afreq', afreq ] ] ] })
            .mix(POPMAP_CHECK.out.popmap_qc.flatMap { meta, f ->
                [ [ meta.id, [ 'qc', 'popmap', f ] ], [ meta.id, [ 'populations', 'popmap', f ] ] ] })
            .mix(POPMAP_CHECK.out.json.map { meta, f -> [ meta.id, [ 'populations', 'popmap_json', f ] ] })
            .mix(POPMAP_CHECK.out.population_sizes.map { meta, f -> [ meta.id, [ 'populations', 'sizes', f ] ] })
            .mix(POPMAP_CHECK.out.report.map { meta, f -> [ meta.id, [ 'populations', 'report', f ] ] })
            .mix(PLINK_QC_PCA.out.qc.map { meta, _bed, _bim, fam -> [ meta.id, [ 'populations', 'qc_fam', fam ] ] })
            // PCA: checked against the .fam of the exact panel PLINK2_PCA read (PLINK_QC_PCA.out.pruned
            // is that panel: pruned, post-QC or the input, whichever steps ran)
            .mix(PLINK_QC_PCA.out.eigenvec.map { meta, f -> [ meta.id, [ 'pca', 'eigenvec', f ] ] })
            .mix(PLINK_QC_PCA.out.eigenval.map { meta, f -> [ meta.id, [ 'pca', 'eigenval', f ] ] })
            .mix(params.skip_pca ? channel.empty() : PLINK_QC_PCA.out.pruned.map { meta, _bed, _bim, fam -> [ meta.id, [ 'pca', 'fam', fam ] ] })
            .mix(params.skip_pca ? channel.empty() : POPMAP_CHECK.out.popmap_qc.map { meta, f -> [ meta.id, [ 'pca', 'popmap', f ] ] })
            .mix(PCA_PLOTTING.out.variance.map { meta, f -> [ meta.id, [ 'pca', 'variance', f ] ] })
            // k-means clustering of the PCs: the unsupervised view of the same scatter. Without it
            // the report can only colour by the population label, which cannot show a population
            // that splits or two that merge.
            .mix(PCA_PLOTTING.out.samples.map { meta, f -> [ meta.id, [ 'pca', 'samples', f ] ] })
            .mix(PCA_PLOTTING.out.cluster_counts.map { meta, f -> [ meta.id, [ 'pca', 'cluster_counts', f ] ] })
            .mix(PCA_PLOTTING.out.clustering.map { meta, f -> [ meta.id, [ 'pca', 'clustering', f ] ] })
            // The 3D PNGs, when pca_plot_3d is on. They are embedded as PLOT_PCA drew them rather
            // than redrawn, so the report and the published figure cannot differ.
            .mix(PCA_PLOTTING.out.plots.flatMap { meta, files ->
                (files instanceof List ? files : [ files ])
                    .findAll { f -> f.name.contains('_3D_') }
                    .collect { f -> [ meta.id,
                        [ 'pca', f.name.endsWith('_by_cluster.png') ? 'plot3d_cluster' : 'plot3d_pop', f ] ] }
            })
            // ADMIXTURE: one .Q per K, checked against the .fam of the panel ADMIXTURE read
            .mix(ADMIXTURE_ANCESTRY.out.cv.map { meta, f -> [ meta.id, [ 'admixture', 'cv', f ] ] })
            .mix(ADMIXTURE_ANCESTRY.out.q.map { meta, f -> [ meta.id, [ 'admixture', "q_${meta.k}".toString(), f ] ] })
            .mix(ADMIXTURE_ANCESTRY.out.panel.map { meta, _bed, _bim, fam -> [ meta.id, [ 'admixture', 'fam', fam ] ] })
            .mix(params.skip_admixture ? channel.empty() : POPMAP_CHECK.out.popmap_qc.map { meta, f -> [ meta.id, [ 'admixture', 'popmap', f ] ] })
            // ROH: the per-animal table rather than the summary's own means, because it is the only
            // file that lists the animals in which no segment was found. The report needs them to
            // compute an F_ROH that is not a carriers-only average.
            .mix(PLINK_HOMOZYG.out.hom_indiv.map { meta, f -> [ meta.id, [ 'roh', 'hom_indiv', f ] ] })
            .mix(PLINK_HOMOZYG.out.hom.map { meta, f -> [ meta.id, [ 'roh', 'hom', f ] ] })
            .mix(params.skip_roh ? channel.empty() : POPMAP_CHECK.out.popmap_qc.map { meta, f -> [ meta.id, [ 'roh', 'popmap', f ] ] })
            .mix(ROH_SUMMARY.out.froh_breed.map { meta, f -> [ meta.id, [ 'roh', 'froh', f ] ] })
            // TreeMix: the chain can stop at OptM, so everything past the sweep is optional and the
            // section reports whichever stage was reached.
            .mix(TREEMIX_ANALYSIS.out.prep_json.map { meta, f -> [ meta.id, [ 'treemix', 'prep_json', f ] ] })
            .mix(TREEMIX_ANALYSIS.out.validate_json.map { meta, f -> [ meta.id, [ 'treemix', 'validate_json', f ] ] })
            .mix(TREEMIX_ANALYSIS.out.optm_status.map { meta, f -> [ meta.id, [ 'treemix', 'optm_status', f ] ] })
            .mix(TREEMIX_ANALYSIS.out.likelihoods.map { meta, f -> [ meta.id, [ 'treemix', 'likelihoods', f ] ] })
            .mix(TREEMIX_ANALYSIS.out.selection.map { meta, f -> [ meta.id, [ 'treemix', 'selection', f ] ] })
            .mix(TREEMIX_ANALYSIS.out.migration_edges.map { meta, f -> [ meta.id, [ 'treemix', 'migration_edges', f ] ] })
            .mix(TREEMIX_ANALYSIS.out.tree_png.map { meta, f -> [ meta.id, [ 'treemix', 'tree_png', f ] ] })
            .mix(TREEMIX_ANALYSIS.out.residuals_png.map { meta, f -> [ meta.id, [ 'treemix', 'residuals_png', f ] ] })
            .groupTuple()

        def admixture_ks = params.skip_admixture ? [] : (params.admixture_k_min..params.admixture_k_max).toList()
        def expected = [
            qc         : [ 'summary' ] + (params.qc_metrics ? [ 'smiss', 'vmiss', 'afreq', 'popmap' ] : []),
            populations: [ 'popmap_json', 'sizes', 'report', 'popmap', 'qc_fam' ],
            pca        : params.skip_pca ? [] : [ 'eigenvec', 'eigenval', 'fam', 'popmap', 'variance',
                                                  'samples', 'cluster_counts', 'clustering' ]
                                                 + (params.pca_plot_3d ? [ 'plot3d_pop', 'plot3d_cluster' ] : []),
            admixture  : params.skip_admixture ? [] : [ 'cv', 'fam', 'popmap' ] + admixture_ks.collect { k -> "q_${k}".toString() },
            roh        : params.skip_roh ? [] : [ 'hom_indiv', 'hom', 'popmap', 'froh' ],
            // Everything from 'likelihoods' on is written only if OptM chose an m; the section
            // reports the sweep on its own when it did not.
            treemix    : params.skip_treemix ? [] : [ 'prep_json', 'validate_json', 'optm_status',
                                                      'likelihoods', 'selection', 'migration_edges',
                                                      'tree_png', 'residuals_png' ]
        ]
        // The panel each analysis read, named for the report
        def analysed_panel = !params.skip_ld_pruning ? 'pruned' : (!params.skip_genotype_qc ? 'qc' : 'input')

        def ch_report_in = ch_genotypes
            .map { meta, _bed, _bim, _fam -> [ meta.id, meta ] }
            .join(ch_report_files, remainder: true)
            .map { _id, meta, entries ->
                def found = [:]
                (entries ?: []).each { entry -> found["${entry[0]}:${entry[1]}".toString()] = entry[2] }
                def manifest = [
                    dataset : meta.id,
                    validation: params.report_validation,
                    // The session ID, not the run name: -resume keeps the session, so the report task is
                    // cached when its inputs are unchanged and still names the run that produced it.
                    pipeline: [ name: workflow.manifest.name, version: workflow.manifest.version,
                                session_id: workflow.sessionId.toString(), revision: workflow.commitId ],
                    params  : [ geno: params.geno, mind: params.mind, maf: params.maf, chr_include: params.chr_include,
                                skip_genotype_qc: params.skip_genotype_qc, skip_ld_pruning: params.skip_ld_pruning,
                                pca_n: params.pca_n, pca_approx: params.pca_approx, pcs_plot: params.pcs_plot,
                                pca_cluster_k: params.pca_cluster_k,
                                pca_plot_3d: params.pca_plot_3d, pcs_plot_3d: params.pcs_plot_3d?.toString(),
                                admixture_k_min: params.admixture_k_min, admixture_k_max: params.admixture_k_max,
                                admixture_cv: params.admixture_cv, admixture_seed: params.admixture_seed,
                                report_admixture_k: params.report_admixture_k?.toString(),
                                // F_ROH has no meaning without the denominator the run used
                                skip_roh: params.skip_roh, roh_genome_mb: params.roh_genome_mb,
                                roh_args: params.roh_args?.toString(),
                                skip_treemix: params.skip_treemix, treemix_m: params.treemix_m,
                                optm_method: params.optm_method ],
                    sections: [
                        qc         : [ enabled: !params.skip_genotype_qc, skip_param: 'skip_genotype_qc', metrics: params.qc_metrics,
                                       files: reportFiles(expected.qc, 'qc', found) ],
                        populations: [ enabled: true, skip_param: null, files: reportFiles(expected.populations, 'populations', found) ],
                        pca        : [ enabled: !params.skip_pca, skip_param: 'skip_pca', panel: analysed_panel,
                                       files: reportFiles(expected.pca, 'pca', found) ],
                        admixture  : [ enabled: !params.skip_admixture, skip_param: 'skip_admixture', panel: analysed_panel,
                                       files: reportFiles(expected.admixture, 'admixture', found) ],
                        roh        : [ enabled: !params.skip_roh, skip_param: 'skip_roh', panel: analysed_panel,
                                       files: reportFiles(expected.roh, 'roh', found) ],
                        treemix    : [ enabled: !params.skip_treemix, skip_param: 'skip_treemix',
                                       files: reportFiles(expected.treemix, 'treemix', found) ]
                    ]
                ]
                [ meta, groovy.json.JsonOutput.toJson(manifest), (found.values() as List).unique(false) { f -> f.toString() } ]
            }
        POPGEN_REPORT(
            ch_report_in,
            file("${projectDir}/modules/local/popgen_report/bin", checkIfExists: true)
        )
        // Lenient mode still flags every section that could not be reported in full, in the run log.
        POPGEN_REPORT.out.json.subscribe { meta, json ->
            def report = new groovy.json.JsonSlurper().parse(json.toFile())
            report.sections.each { _key, section ->
                if (section.state in [ 'missing', 'failed_check' ]) {
                    log.warn("Report for '${meta.id}': section '${section.title}' is ${section.state.replace('_', ' ')}: ${section.reason}")
                }
            }
        }
    }

    //
    // Collate and save software versions
    //
    def topic_versions = channel.topic("versions")
        .distinct()
        .branch { entry ->
            versions_file: entry instanceof Path
            versions_tuple: true
        }

    def topic_versions_string = topic_versions.versions_tuple
        .map { process, tool, version ->
            [ process[process.lastIndexOf(':')+1..-1], "  ${tool}: ${version}" ]
        }
        .groupTuple(by:0)
        .map { process, tool_versions ->
            tool_versions.unique().sort()
            "${process}:\n${tool_versions.join('\n')}"
        }

    def ch_collated_versions = softwareVersionsToYAML(ch_versions.mix(topic_versions.versions_file))
        .mix(topic_versions_string)
        .collectFile(
            storeDir: "${outdir}/pipeline_info",
            name: 'nf_core_'  +  'popgenetics_software_'  + 'mqc_'  + 'versions.yml',
            sort: true,
            newLine: true
        )

    //
    // MODULE: MultiQC
    //
    // The subset name is the samplesheet dataset ID. Preserve custom report settings,
    // but always derive the title from the dataset metadata.
    def ch_multiqc_custom_config = ch_genotypes
        .map { meta, _bed, _bim, _fam -> meta.id }
        .collect()
        .map { ids ->
            def yaml = new org.yaml.snakeyaml.Yaml()
            def config = multiqc_config ?
                yaml.load(file(multiqc_config, checkIfExists: true).text) : [:]
            if (config == null) config = [:]
            if (!(config instanceof Map)) error('The MultiQC custom configuration must be a YAML mapping.')
            config['title'] = ids.unique(false).sort().join(', ')
            yaml.dump(config)
        }
        .collectFile(name: 'popgenetics_multiqc_config.yml', newLine: true)

    ch_multiqc_files = ch_multiqc_files.mix(ch_collated_versions)
    def ch_summary_params = paramsSummaryMap(workflow, parameters_schema: "nextflow_schema.json")
    def ch_workflow_summary = channel.value(paramsSummaryMultiqc(ch_summary_params))
    ch_multiqc_files = ch_multiqc_files.mix(ch_workflow_summary.collectFile(name: 'workflow_summary_mqc.yaml'))
    def ch_multiqc_custom_methods_description = multiqc_methods_description
        ? file(multiqc_methods_description, checkIfExists: true)
        : file("${projectDir}/assets/methods_description_template.yml", checkIfExists: true)
    def ch_methods_description = channel.value(methodsDescriptionText(ch_multiqc_custom_methods_description))
    ch_multiqc_files = ch_multiqc_files.mix(ch_methods_description.collectFile(name: 'methods_description_mqc.yaml', sort: true))
    MULTIQC(
        ch_multiqc_files.flatten().collect().map { files -> [files] }
            .combine(ch_multiqc_custom_config)
            .map { files, custom_config ->
                [
                    [id: 'popgenetics'],
                    files,
                    [file("${projectDir}/assets/multiqc_config.yml", checkIfExists: true), custom_config],
                    multiqc_logo ? file(multiqc_logo, checkIfExists: true) : [],
                    [],
                    [],
                ]
            }
    )
    emit:multiqc_report = MULTIQC.out.report.map { _meta, report -> [report] }.toList() // channel: /path/to/multiqc_report.html
    qc_panel       = PLINK_QC_PCA.out.qc         // channel: [ val(meta), path(bed), path(bim), path(fam) ]
    pruned_panel   = PLINK_QC_PCA.out.pruned     // channel: [ val(meta), path(bed), path(bim), path(fam) ]
    eigenvec       = PLINK_QC_PCA.out.eigenvec   // channel: [ val(meta), path(eigenvec) ]
    eigenval       = PLINK_QC_PCA.out.eigenval   // channel: [ val(meta), path(eigenval) ]
    pca_plots      = PCA_PLOTTING.out.plots
    pca_variance   = PCA_PLOTTING.out.variance
    pca_samples    = PCA_PLOTTING.out.samples
    pca_cluster_counts = PCA_PLOTTING.out.cluster_counts
    pca_clustering = PCA_PLOTTING.out.clustering
    pca_population_colours = PCA_PLOTTING.out.population_colours
    pca_cluster_colours = PCA_PLOTTING.out.cluster_colours
    qc_summary     = PLINK_QC_PCA.out.summary    // channel: [ val(meta), path(qc_summary.tsv) ]
    admixture_q    = ADMIXTURE_ANCESTRY.out.q    // channel: [ val(meta), path(Q) ]
    admixture_p    = ADMIXTURE_ANCESTRY.out.p    // channel: [ val(meta), path(P) ]
    admixture_cv   = ADMIXTURE_ANCESTRY.out.cv   // channel: [ val(meta), path(cv_errors.tsv) ]
    frq_strat      = POPULATION_FREQUENCIES.out.frq_strat        // channel: [ val(meta), path(frq.strat) ]
    popmap_qc      = POPULATION_FREQUENCIES.out.popmap_qc        // channel: [ val(meta), path(popmap_qc.tsv) ]
    population_sizes = POPULATION_FREQUENCIES.out.population_sizes // channel: [ val(meta), path(population_sizes.tsv) ]
    roh_hom = PLINK_HOMOZYG.out.hom
    roh_hom_indiv = PLINK_HOMOZYG.out.hom_indiv
    roh_hom_summary = PLINK_HOMOZYG.out.hom_summary
    roh_log = PLINK_HOMOZYG.out.log
    roh_froh_fid = ROH_SUMMARY.out.froh_breed
    roh_froh_individual = ROH_SUMMARY.out.froh_individual
    roh_metadata = ROH_SUMMARY.out.metadata
    roh_bins_individual = ROH_SUMMARY.out.bins_individual
    roh_bins_breed = ROH_SUMMARY.out.bins_breed
    roh_length_individual = ROH_SUMMARY.out.length_individual
    roh_length_breed = ROH_SUMMARY.out.length_breed
    roh_plots = ROH_SUMMARY.out.plots
    treemix_prep_json = TREEMIX_ANALYSIS.out.prep_json
    treemix_input = TREEMIX_ANALYSIS.out.treemix
    treemix_validate_report = TREEMIX_ANALYSIS.out.validate_report
    treemix_validate_json = TREEMIX_ANALYSIS.out.validate_json
    treemix_m = TREEMIX_ANALYSIS.out.m
    treemix_sweep_llik = TREEMIX_ANALYSIS.out.sweep_llik
    treemix_optm_status = TREEMIX_ANALYSIS.out.optm_status
    treemix_optm_tsv = TREEMIX_ANALYSIS.out.optm_tsv
    treemix_optm_pdf = TREEMIX_ANALYSIS.out.optm_pdf
    treemix_final_llik = TREEMIX_ANALYSIS.out.final_llik
    treemix_likelihoods = TREEMIX_ANALYSIS.out.likelihoods
    treemix_selection = TREEMIX_ANALYSIS.out.selection
    treemix_newick = TREEMIX_ANALYSIS.out.newick
    treemix_migration_edges = TREEMIX_ANALYSIS.out.migration_edges
    treemix_best = TREEMIX_ANALYSIS.out.best
    treemix_tree_pdf = TREEMIX_ANALYSIS.out.tree_pdf
    treemix_tree_png = TREEMIX_ANALYSIS.out.tree_png
    treemix_residuals_pdf = TREEMIX_ANALYSIS.out.residuals_pdf
    treemix_residuals_png = TREEMIX_ANALYSIS.out.residuals_png
    treemix_f = TREEMIX_ANALYSIS.out.f
    versions       = ch_versions                 // channel: [ path(versions.yml) ]
}

/*
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    THE END
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
*/

/*
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    FUNCTIONS
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
*/

// Staged file name for each expected role of one report section; null when it never arrived.
def reportFiles(List roles, String key, Map found) {
    return roles.collectEntries { role -> [ (role): found["${key}:${role}".toString()]?.name ] }
}
