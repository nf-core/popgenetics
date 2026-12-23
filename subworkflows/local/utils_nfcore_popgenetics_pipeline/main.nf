//
// Subworkflow with functionality specific to the nf-core/popgenetics pipeline
//

/*
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    IMPORT FUNCTIONS / MODULES / SUBWORKFLOWS
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
*/

include { UTILS_NFSCHEMA_PLUGIN     } from '../../nf-core/utils_nfschema_plugin'
include { paramsSummaryMap          } from 'plugin/nf-schema'
include { samplesheetToList         } from 'plugin/nf-schema'
include { paramsHelp                } from 'plugin/nf-schema'
include { completionEmail           } from '../../nf-core/utils_nfcore_pipeline'
include { completionSummary         } from '../../nf-core/utils_nfcore_pipeline'
include { UTILS_NFCORE_PIPELINE     } from '../../nf-core/utils_nfcore_pipeline'
include { UTILS_NEXTFLOW_PIPELINE   } from '../../nf-core/utils_nextflow_pipeline'

/*
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    SUBWORKFLOW TO INITIALISE PIPELINE
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
*/

workflow PIPELINE_INITIALISATION {

    take:
    version           // boolean: Display version and exit
    validate_params   // boolean: Boolean whether to validate parameters against the schema at runtime
    monochrome_logs   // boolean: Do not use coloured log outputs
    nextflow_cli_args //   array: List of positional nextflow CLI args
    outdir            //  string: The output directory where the results will be saved
    input             //  string: Path to input samplesheet
    help              // boolean: Display help message and exit
    help_full         // boolean: Show the full help message
    show_hidden       // boolean: Show hidden parameters in the help message

    main:

    ch_versions = channel.empty()

    //
    // Print version and exit if required and dump pipeline parameters to JSON file
    //
    UTILS_NEXTFLOW_PIPELINE (
        version,
        true,
        outdir,
        workflow.profile.tokenize(',').intersect(['conda', 'mamba']).size() >= 1
    )

    //
    // Validate parameters and generate parameter summary to stdout
    //

    def before_text = ""
    def after_text = ""
    before_text = """
-\033[2m----------------------------------------------------\033[0m-
                                        \033[0;32m,--.\033[0;30m/\033[0;32m,-.\033[0m
\033[0;34m        ___     __   __   __   ___     \033[0;32m/,-._.--~\'\033[0m
\033[0;34m  |\\ | |__  __ /  ` /  \\ |__) |__         \033[0;33m}  {\033[0m
\033[0;34m  | \\| |       \\__, \\__/ |  \\ |___     \033[0;32m\\`-._,-`-,\033[0m
                                        \033[0;32m`._,._,\'\033[0m
\033[0;35m  nf-core/popgenetics ${workflow.manifest.version}\033[0m
-\033[2m----------------------------------------------------\033[0m-
"""
    after_text = """${workflow.manifest.doi ? "\n* The pipeline\n" : ""}${workflow.manifest.doi.tokenize(",").collect { doi -> "    https://doi.org/${doi.trim().replace('https://doi.org/','')}"}.join("\n")}${workflow.manifest.doi ? "\n" : ""}
* The nf-core framework
    https://doi.org/10.1038/s41587-020-0439-x

* Software dependencies
    https://github.com/nf-core/popgenetics/blob/master/CITATIONS.md
"""
    if (monochrome_logs) {
        before_text = before_text.replaceAll(/\033\[[0-9;]*m/, '')
    }

    command = "nextflow run ${workflow.manifest.name} -profile <docker/singularity/.../institute> --input samplesheet.csv --outdir <OUTDIR>"

    UTILS_NFSCHEMA_PLUGIN (
        workflow,
        validate_params,
        null,
        help,
        help_full,
        show_hidden,
        before_text,
        after_text,
        command,
        null
    )

    //
    // Check config provided to the pipeline
    //
    UTILS_NFCORE_PIPELINE (
        nextflow_cli_args
    )

    //
    // Reject analysis selections and parameter combinations that cannot be satisfied
    //
    validateAnalysisSelection()

    //
    // Create channel from the samplesheet provided through params.input
    //
    // One samplesheet row is one genotype dataset, not one sample: every analysis in this
    // pipeline consumes a whole PLINK fileset. `meta.panel` records which derived fileset a
    // channel item holds, so that panels of the same dataset never collide on output.
    //

    ch_samplesheet = channel
        .fromList(samplesheetToList(input, "${projectDir}/assets/schema_input.json"))
        .map { meta, bed, bim, fam, popmap ->
            validateGenotypeFileset(meta, bed, bim, fam)
            [ meta + [ panel: 'raw', popmap: popmap ? true : false ], bed, bim, fam, popmap ?: [] ]
        }

    ch_genotypes = ch_samplesheet.map { meta, bed, bim, fam, _popmap -> [ meta, bed, bim, fam ] }

    // Datasets that carry a population map pass it on; the others get an empty slot and their
    // populations are derived from the FID column of the .fam further down the pipeline.
    ch_popmap = ch_samplesheet.map { meta, _bed, _bim, _fam, popmap -> [ meta, popmap ] }

    emit:
    genotypes = ch_genotypes
    popmap    = ch_popmap
    versions  = ch_versions
}

/*
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    SUBWORKFLOW FOR PIPELINE COMPLETION
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
*/

workflow PIPELINE_COMPLETION {

    take:
    email           //  string: email address
    email_on_fail   //  string: email address sent on pipeline failure
    plaintext_email // boolean: Send plain-text email instead of HTML
    outdir          //    path: Path to output directory where results will be published
    monochrome_logs // boolean: Disable ANSI colour codes in log output
    multiqc_report  //  string: Path to MultiQC report

    main:
    summary_params = paramsSummaryMap(workflow, parameters_schema: "nextflow_schema.json")
    def multiqc_reports = multiqc_report.toList()

    //
    // Completion email and summary
    //
    workflow.onComplete {
        if (email || email_on_fail) {
            completionEmail(
                summary_params,
                email,
                email_on_fail,
                plaintext_email,
                outdir,
                monochrome_logs,
                multiqc_reports.isBound() ? multiqc_reports.getVal() : [],
            )
        }

        completionSummary(monochrome_logs)

    }

    workflow.onError {
        log.error "Pipeline failed. Please refer to troubleshooting docs for common issues: https://nf-co.re/docs/running/troubleshooting"
    }
}

/*
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    FUNCTIONS
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
*/

//
// Validate one samplesheet row: the three members of a PLINK 1 binary fileset must share a basename
//
// plink2 reconstructs a `--bfile` prefix from the name of the staged genotype file, so a fileset
// whose members have different basenames is silently unusable for the QC steps.
//
def validateGenotypeFileset(meta, bed, bim, fam) {
    def basenames = [ bed, bim, fam ].collect { member -> member.getBaseName() }.unique()
    if (basenames.size() != 1) {
        error("Please check input samplesheet -> the bed, bim and fam files of dataset '${meta.id}' must share a basename, found: ${basenames.join(', ')}")
    }

    return [ meta, bed, bim, fam ]
}

//
// Validate parameter combinations that the analysis graph cannot satisfy
//
def validateAnalysisSelection() {
    // chr_include is applied inside the genotype-QC filters, so with QC skipped it would be
    // silently ignored.
    if (params.chr_include && params.skip_genotype_qc) {
        error("--chr_include is applied during genotype QC, so it cannot be combined with --skip_genotype_qc. Drop one of them.")
    }

    if (!params.skip_treemix && params.skip_freq) {
        error("TreeMix is built from the population-stratified allele frequencies, so --skip_freq cannot be combined with TreeMix. Add --skip_treemix, or drop --skip_freq.")
    }

    if (!params.skip_roh && !params.roh_genome_mb) {
        error("Runs of homozygosity need a genome length for F_ROH, which has no species-independent default. Set --roh_genome_mb, or add --skip_roh.")
    }

    if (params.admixture_k_min > params.admixture_k_max) {
        error("--admixture_k_min (${params.admixture_k_min}) cannot be larger than --admixture_k_max (${params.admixture_k_max}).")
    }

    if (!params.skip_treemix && params.treemix_m == null && params.treemix_m_min > params.treemix_m_max) {
        error("--treemix_m_min (${params.treemix_m_min}) cannot be larger than --treemix_m_max (${params.treemix_m_max}).")
    }

    // The population QC step excludes populations with fewer than two animals when it writes the
    // TreeMix inputs, so a smaller threshold here could never take effect.
    if (params.min_pop_size < 2) {
        error("--min_pop_size (${params.min_pop_size}) cannot be smaller than 2: a population needs at least two animals for a population-level allele frequency, and the population QC step enforces that floor regardless.")
    }
}
//
// Generate methods description for MultiQC
//
def toolCitationText() {
    // Only the analyses that actually ran are named, so the methods text matches the run.
    // Built by joining the surviving entries rather than by joining placeholders and
    // patching the punctuation afterwards, which leaves a space before the full stop.
    def tools = [
            "PLINK (Purcell et al. 2007; Chang et al. 2015)",
            params.skip_admixture ? null : "ADMIXTURE (Alexander et al. 2009; Alexander and Lange 2011)",
            params.skip_treemix ? null : "TreeMix (Pickrell and Pritchard 2012)",
            params.skip_treemix ? null : "OptM (Fitak 2021)",
            "MultiQC (Ewels et al. 2016)",
        ].findAll { entry -> entry }

    return "Tools used in the workflow included: " + tools.join(', ') + "."
}

def toolBibliographyText() {
    // Kept in step with toolCitationText above: an entry appears only if its analysis ran.
    def reference_text = [
            "<li>Purcell, S., Neale, B., Todd-Brown, K., Thomas, L., Ferreira, M. A. R., Bender, D., Maller, J., Sklar, P., de Bakker, P. I. W., Daly, M. J., & Sham, P. C. (2007). PLINK: a tool set for whole-genome association and population-based linkage analyses. American Journal of Human Genetics, 81(3), 559-575. doi: 10.1086/519795</li>",
            "<li>Chang, C. C., Chow, C. C., Tellier, L. C. A. M., Vattikuti, S., Purcell, S. M., & Lee, J. J. (2015). Second-generation PLINK: rising to the challenge of larger and richer datasets. GigaScience, 4, 7. doi: 10.1186/s13742-015-0047-8</li>",
            params.skip_admixture ? null : "<li>Alexander, D. H., Novembre, J., & Lange, K. (2009). Fast model-based estimation of ancestry in unrelated individuals. Genome Research, 19(9), 1655-1664. doi: 10.1101/gr.094052.109</li>",
            params.skip_admixture ? null : "<li>Alexander, D. H., & Lange, K. (2011). Enhancements to the ADMIXTURE algorithm for individual ancestry estimation. BMC Bioinformatics, 12, 246. doi: 10.1186/1471-2105-12-246</li>",
            params.skip_treemix ? null : "<li>Pickrell, J. K., & Pritchard, J. K. (2012). Inference of population splits and mixtures from genome-wide allele frequency data. PLoS Genetics, 8(11), e1002967. doi: 10.1371/journal.pgen.1002967</li>",
            params.skip_treemix ? null : "<li>Fitak, R. R. (2021). OptM: estimating the optimal number of migration edges on population trees using Treemix. Biology Methods and Protocols, 6(1), bpab017. doi: 10.1093/biomethods/bpab017</li>",
            "<li>Ewels, P., Magnusson, M., Lundin, S., & Käller, M. (2016). MultiQC: summarize analysis results for multiple tools and samples in a single report. Bioinformatics, 32(19), 3047-3048. doi: 10.1093/bioinformatics/btw354</li>"
        ].findAll { entry -> entry }.join(' ')

    return reference_text
}

def methodsDescriptionText(mqc_methods_yaml) {
    // Convert  to a named map so can be used as with familiar NXF ${workflow} variable syntax in the MultiQC YML file
    def meta = [:]
    meta.workflow = workflow.toMap()
    meta["manifest_map"] = workflow.manifest.toMap()

    // Pipeline DOI
    if (meta.manifest_map.doi) {
        // Using a loop to handle multiple DOIs
        // Removing `https://doi.org/` to handle pipelines using DOIs vs DOI resolvers
        // Removing ` ` since the manifest.doi is a string and not a proper list
        def temp_doi_ref = ""
        def manifest_doi = meta.manifest_map.doi.tokenize(",")
        manifest_doi.each { doi_ref ->
            temp_doi_ref += "(doi: <a href=\'https://doi.org/${doi_ref.replace("https://doi.org/", "").replace(" ", "")}\'>${doi_ref.replace("https://doi.org/", "").replace(" ", "")}</a>), "
        }
        meta["doi_text"] = temp_doi_ref.substring(0, temp_doi_ref.length() - 2)
    } else meta["doi_text"] = ""
    meta["nodoi_text"] = meta.manifest_map.doi ? "" : "<li>If available, make sure to update the text to include the Zenodo DOI of version of the pipeline used. </li>"

    // Tool references
    meta["tool_citations"] = ""
    meta["tool_bibliography"] = ""

    meta["tool_citations"] = toolCitationText().replaceAll(", \\.", ".").replaceAll("\\. \\.", ".").replaceAll(", \\.", ".")
    meta["tool_bibliography"] = toolBibliographyText()


    def methods_text = mqc_methods_yaml.text

    def engine =  new groovy.text.SimpleTemplateEngine()
    def description_html = engine.createTemplate(methods_text).make(meta)

    return description_html.toString()
}
