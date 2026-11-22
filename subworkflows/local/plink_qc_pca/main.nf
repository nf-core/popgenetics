/*
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    Genotype QC, LD pruning and PCA
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

    The engine for each step is fixed by measurement, not preference, and must not be
    swapped without repeating that measurement:

      QC            PLINK 2    --geno/--mind/--maf counts match PLINK 1.9 exactly
      LD pruning    PLINK 1.9  PLINK 2 --indep-pairwise returns a different prune list
      extract       PLINK 1.9  keeps the pruned fileset byte-comparable
      bed -> pgen   PLINK 2    plink2/pca accepts nothing else
      PCA           PLINK 2    reproduces PLINK 1.9 --pca byte for byte on this data

    The three QC filters are three separate calls in a fixed order. Order is not cosmetic:
    --geno before --mind changes which samples exceed the missingness threshold, so a
    single combined call is a different analysis, not a faster one.
----------------------------------------------------------------------------------------
*/

include { PLINK2_FILTER as PLINK2_QC_GENO } from '../../../modules/nf-core/plink2/filter/main'
include { PLINK2_FILTER as PLINK2_QC_MIND } from '../../../modules/nf-core/plink2/filter/main'
include { PLINK2_FILTER as PLINK2_QC_MAF  } from '../../../modules/nf-core/plink2/filter/main'
include { PLINK_INDEPPAIRWISE             } from '../../../modules/nf-core/plink/indeppairwise/main'
include { PLINK_EXTRACT                   } from '../../../modules/nf-core/plink/extract/main'
include { PLINK2_MAKEPGEN                 } from '../../../modules/nf-core/plink2/makepgen/main'
include { PLINK2_PCA                      } from '../../../modules/nf-core/plink2/pca/main'
include { QC_SUMMARY                      } from '../../../modules/local/qc_summary/main'
include { QC_METRICS                      } from '../../../modules/local/qc_metrics/main'

workflow PLINK_QC_PCA {

    take:
    ch_genotypes // channel: [ val(meta), path(bed), path(bim), path(fam) ]

    main:

    ch_logs = channel.empty()

    // Rows for the QC summary, as [ [id:..], order, label, bim, fam ]. They are collected as the
    // chain goes rather than afterwards, because the intermediate QC filesets are no longer
    // published and the summary is the only place their counts survive.
    def ch_rows = ch_genotypes.map { meta, _bed, bim, fam -> [ [ id: meta.id ], 0, 'raw', bim, fam ] }

    //
    // QC, one filter per call, in the recorded order
    //
    // Missingness and allele frequencies of the input, for the report. Not a filter, and
    // independent of genotype QC (qc_metrics), so the input can be inspected before choosing
    // thresholds or when filtering is skipped.
    def ch_qc_metrics = channel.empty()
    if (params.qc_metrics) {
        QC_METRICS(ch_genotypes)
        ch_qc_metrics = QC_METRICS.out.smiss
            .join(QC_METRICS.out.vmiss, failOnMismatch: true, failOnDuplicate: true)
            .join(QC_METRICS.out.afreq, failOnMismatch: true, failOnDuplicate: true)
    }

    def ch_qc = ch_genotypes
    if (!params.skip_genotype_qc) {
        PLINK2_QC_GENO(ch_genotypes)
        def ch_geno = PLINK2_QC_GENO.out.bed
            .join(PLINK2_QC_GENO.out.bim)
            .join(PLINK2_QC_GENO.out.fam)

        PLINK2_QC_MIND(ch_geno)
        def ch_mind = PLINK2_QC_MIND.out.bed
            .join(PLINK2_QC_MIND.out.bim)
            .join(PLINK2_QC_MIND.out.fam)

        PLINK2_QC_MAF(ch_mind)
        ch_qc = PLINK2_QC_MAF.out.bed
            .join(PLINK2_QC_MAF.out.bim)
            .join(PLINK2_QC_MAF.out.fam)
            .map { meta, bed, bim, fam -> [ meta + [ panel: 'qc' ], bed, bim, fam ] }

        ch_rows = ch_rows
            .mix(ch_geno.map { meta, _bed, bim, fam -> [ [ id: meta.id ], 1, 'geno', bim, fam ] })
            .mix(ch_mind.map { meta, _bed, bim, fam -> [ [ id: meta.id ], 2, 'mind', bim, fam ] })
            .mix(ch_qc.map   { meta, _bed, bim, fam -> [ [ id: meta.id ], 3, 'maf',  bim, fam ] })
    }

    //
    // LD pruning, then extract the pruned marker set
    //
    def ch_prune_in  = channel.empty()
    def ch_prune_out = channel.empty()
    def ch_pruned    = ch_qc
    if (!params.skip_ld_pruning) {
        PLINK_INDEPPAIRWISE(
            ch_qc,
            params.ld_window,
            params.ld_step,
            params.ld_r2
        )
        ch_prune_in  = PLINK_INDEPPAIRWISE.out.prunein
        ch_prune_out = PLINK_INDEPPAIRWISE.out.pruneout

        // plink/extract builds "--bfile ${meta.id}" instead of using the staged file, so
        // meta.id has to equal the staged bed basename for the duration of that call. The
        // original id is carried in meta.dataset and restored immediately afterwards, so
        // nothing downstream sees the temporary key. Reported upstream; the module is not
        // edited here.
        def ch_extract = ch_qc
            .join(ch_prune_in)
            .map { meta, bed, bim, fam, prune_in ->
                [ meta + [ dataset: meta.id, id: bed.baseName ], bed, bim, fam, prune_in ]
            }

        PLINK_EXTRACT(ch_extract)
        ch_pruned = PLINK_EXTRACT.out.bed
            .join(PLINK_EXTRACT.out.bim)
            .join(PLINK_EXTRACT.out.fam)
            .map { meta, bed, bim, fam ->
                def restored = meta.findAll { key, _value -> key != 'dataset' }
                [ restored + [ id: meta.dataset, panel: 'pruned' ], bed, bim, fam ]
            }

        ch_rows = ch_rows
            .mix(ch_pruned.map { meta, _bed, bim, fam -> [ [ id: meta.id ], 4, 'ld_pruned', bim, fam ] })
    }

    //
    // One published summary of the whole filtering chain
    //
    // The prune lists are joined with `remainder: true` so that a skipped LD-pruning step leaves
    // the summary with an empty file list instead of dropping the dataset altogether.
    //
    // The grouped list is sorted by file name. `mix` makes no ordering promise, so without this
    // the two prune lists reach QC_SUMMARY in whichever order they happen to arrive, the summary
    // writes its `ld_prune_in` and `ld_prune_out` rows in that order, and the published file's
    // checksum changes between runs. That is exactly how it behaved: the pipeline snapshot passed
    // for four steps and then failed on a run where the two rows came out the other way round.
    // Sorting by name gives `.prune.in` before `.prune.out`, which is the order the snapshot
    // recorded.
    //
    def ch_prune_files = ch_prune_in
        .mix(ch_prune_out)
        .map { meta, prune_file -> [ [ id: meta.id ], prune_file ] }
        .groupTuple()
        .map { key, prune_files -> [ key, prune_files.toSorted { prune_file -> prune_file.name } ] }

    def ch_summary_in = ch_rows
        .groupTuple()
        .map { key, orders, labels, bims, fams ->
            def order_index = (0..<orders.size()).toList().sort { position -> orders[position] }
            [ key, order_index.collect { position -> labels[position] },
                   order_index.collect { position -> bims[position] },
                   order_index.collect { position -> fams[position] } ]
        }
        .join(ch_prune_files, remainder: true)
        .map { key, labels, bims, fams, prune_files -> [ key, labels, bims, fams, prune_files ?: [] ] }

    QC_SUMMARY(ch_summary_in)

    //
    // PCA, which needs a PLINK 2 fileset
    //
    def ch_eigenvec = channel.empty()
    def ch_eigenval = channel.empty()
    if (!params.skip_pca) {
        PLINK2_MAKEPGEN(ch_pruned)

        def ch_pca_in = PLINK2_MAKEPGEN.out.pgen
            .join(PLINK2_MAKEPGEN.out.psam)
            .join(PLINK2_MAKEPGEN.out.pvar)
            .map { meta, pgen, psam, pvar ->
                [ meta, params.pca_n as Integer, params.pca_approx, pgen, psam, pvar ]
            }

        PLINK2_PCA(ch_pca_in)
        ch_eigenvec = PLINK2_PCA.out.evecfile
        ch_eigenval = PLINK2_PCA.out.evfile
        ch_logs     = ch_logs.mix(PLINK2_PCA.out.logfile)
    }

    emit:
    qc        = ch_qc                  // channel: [ val(meta), path(bed), path(bim), path(fam) ]
    pruned    = ch_pruned              // channel: [ val(meta), path(bed), path(bim), path(fam) ]
    prune_in  = ch_prune_in            // channel: [ val(meta), path(prune.in) ]
    prune_out = ch_prune_out           // channel: [ val(meta), path(prune.out) ]
    summary   = QC_SUMMARY.out.summary // channel: [ val(meta), path(qc_summary.tsv) ]
    metrics   = ch_qc_metrics          // channel: [ val(meta), path(smiss), path(vmiss), path(afreq) ]; empty when qc_metrics is false
    eigenvec  = ch_eigenvec            // channel: [ val(meta), path(eigenvec) ]
    eigenval  = ch_eigenval            // channel: [ val(meta), path(eigenval) ]
    logs      = ch_logs                // channel: [ val(meta), path(log) ]
}
