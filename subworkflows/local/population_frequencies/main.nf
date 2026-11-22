/*
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    Population allele frequencies: resolve a population map, check it, then PLINK --freq
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

    PLINK_FREQ is reused from the team's earlier PLINK --freq module, which is
    byte-identical to the copy validated on the original panels. See that module's header for the two
    adaptations and for what was deliberately not carried over.

    What the validated analysis established, and what must not change without repeating the
    measurement:

      PLINK 1.9    a fidelity requirement, not a preference. PLINK 2 has no --family for --freq
                   and does not write .frq.strat at all.
      panel        follows the pipeline's LD-pruning choice: pruned when enabled, otherwise
                   the unpruned post-QC panel. Historical unpruned runs require --skip_ld_pruning.
      chromosomes  uses the shared genotype panel and global chromosome settings;
                   no frequency-specific chromosome subset is applied.
      --within     rather than --family. An acceptance test ran both on the same panel and on
                   the recorded command: every .frq.strat was byte-identical. They are the
                   same analysis when the map's POP column repeats the FID,
                   and --within is the only one of the two that can express a population map.

    The .frq.strat is published uncompressed on purpose. The specification writes
    `.frq.strat.gz` because the original analysis gzipped it by hand afterwards, but the TreeMix
    converter that consumes it reads the file with a plain open(), so compressing it inside the
    pipeline would break the next branch.
----------------------------------------------------------------------------------------
*/

include { POPMAP_FROM_FAM        } from '../../../modules/local/popmap_from_fam/main'
include { POPMAP_CHECK           } from '../../../modules/local/popmap_check/main'
include { POPMAP_MIN_SIZE_FILTER } from '../../../modules/local/popmap_min_size_filter/main'
include { PLINK_FREQ             } from '../../../modules/local/plink_freq/main'

//
// Read the status a check module wrote. Kept as a function rather than inlined so that the
// closure below reads as the gate it is. There is no `import` here on purpose: Nextflow's strict
// syntax rejects imports in a pipeline script.
//
def readCheckStatus(json_file) {
    return new groovy.json.JsonSlurper().parseText(json_file.text)
}

workflow POPULATION_FREQUENCIES {

    take:
    ch_qc     // channel: [ val(meta), path(bed), path(bim), path(fam) ]
    ch_pruned // channel: [ val(meta), path(bed), path(bim), path(fam) ]
    ch_popmap // channel: [ val(meta), path(popmap) ], popmap may be [], samplesheet meta

    main:

    def ch_frq_strat        = channel.empty()
    def ch_freq_log         = channel.empty()
    def ch_popmap_qc        = channel.empty()
    def ch_popmap_report    = channel.empty()
    def ch_population_sizes = channel.empty()
    def ch_within           = channel.empty()
    def ch_keep             = channel.empty()
    def ch_size_report      = channel.empty()

    if (!params.skip_freq) {

        def ch_panels = params.skip_ld_pruning ? ch_qc : ch_pruned

        // The samplesheet meta carries `panel: 'raw'` while a panel carries `panel: 'qc'` or
        // `panel: 'pruned'`, so the two cannot be joined on meta itself. Both sides are keyed on
        // the dataset name instead, which is what identifies a samplesheet row.
        def ch_keyed = ch_panels
            .map { meta, bed, bim, fam -> [ meta.id, meta, bed, bim, fam ] }
            .join(
                ch_popmap.map { meta, popmap -> [ meta.id, popmap ] },
                failOnMismatch: true,
                failOnDuplicate: true
            )

        // A dataset that brought its own population map uses it. The rest derive one from the FID
        // column, which is PLINK's own convention that the family is the population, and is what
        // --family would have done.
        def ch_routed = ch_keyed.branch { _key, _meta, _bed, _bim, _fam, popmap ->
            supplied: popmap
            derived: true
        }

        POPMAP_FROM_FAM(
            ch_routed.derived.map { _key, meta, _bed, _bim, fam, _popmap -> [ meta, fam ] }
        )

        def ch_resolved = ch_routed.supplied
            .map { _key, meta, _bed, _bim, _fam, popmap -> [ meta, popmap ] }
            .mix(POPMAP_FROM_FAM.out.popmap)

        POPMAP_CHECK(
            ch_panels
                .map { meta, _bed, _bim, fam -> [ meta, fam ] }
                .join(ch_resolved, failOnMismatch: true, failOnDuplicate: true),
            params.allow_duplicate_iid
        )

        // POPMAP_CHECK always exits 0 so that its report reaches the results directory even when
        // the map is unusable; the run is stopped here instead. So every problem with a dataset's
        // own map is published, at once, rather than the run dying on the first one. Across
        // datasets the guarantee is weaker: this closure aborts on the first FAIL it sees, and a
        // second failing dataset whose check had not finished by then will not have reported.
        def ch_checked = POPMAP_CHECK.out.json
            .map { meta, json ->
                def summary = readCheckStatus(json)
                if (summary.status == 'FAIL') {
                    error("Population map check failed for dataset '${meta.id}': ${summary.message}\nEvery problem is listed in the published popmap_qc report. Fix them and run again.")
                }
                if (summary.status == 'WARN') {
                    log.warn("Population map check for dataset '${meta.id}' passed with warnings; see the published popmap_qc report.")
                }
                [ meta, summary.status ]
            }

        // The check already excludes populations below two animals, because a population-level
        // allele frequency needs two. A higher --min_pop_size is applied here, to the within and
        // keep files together so that they cannot disagree about which animals are in play.
        POPMAP_MIN_SIZE_FILTER(
            POPMAP_CHECK.out.within
                .join(POPMAP_CHECK.out.keep, failOnMismatch: true, failOnDuplicate: true)
                .join(ch_checked, failOnMismatch: true, failOnDuplicate: true)
                .map { meta, within, keep, _status -> [ meta, within, keep ] },
            params.min_pop_size
        )

        PLINK_FREQ(
            ch_panels
                .join(POPMAP_MIN_SIZE_FILTER.out.within, failOnMismatch: true, failOnDuplicate: true)
                .join(POPMAP_MIN_SIZE_FILTER.out.keep, failOnMismatch: true, failOnDuplicate: true)
        )

        ch_frq_strat        = PLINK_FREQ.out.frq_strat
        ch_freq_log         = PLINK_FREQ.out.log
        ch_popmap_qc        = POPMAP_CHECK.out.popmap_qc
        ch_popmap_report    = POPMAP_CHECK.out.report
        ch_population_sizes = POPMAP_CHECK.out.population_sizes
        ch_within           = POPMAP_MIN_SIZE_FILTER.out.within
        ch_keep             = POPMAP_MIN_SIZE_FILTER.out.keep
        ch_size_report      = POPMAP_MIN_SIZE_FILTER.out.report
    }

    emit:
    frq_strat        = ch_frq_strat        // channel: [ val(meta), path(frq.strat) ]
    freq_log         = ch_freq_log         // channel: [ val(meta), path(log) ]
    popmap_qc        = ch_popmap_qc        // channel: [ val(meta), path(popmap_qc.tsv) ]
    popmap_report    = ch_popmap_report    // channel: [ val(meta), path(popmap_qc_report.tsv) ]
    population_sizes = ch_population_sizes // channel: [ val(meta), path(population_sizes.tsv) ]
    within           = ch_within           // channel: [ val(meta), path(within.txt) ]
    keep             = ch_keep             // channel: [ val(meta), path(keep.txt) ]
    size_report      = ch_size_report      // channel: [ val(meta), path(min_pop_size_report.tsv) ]
}
