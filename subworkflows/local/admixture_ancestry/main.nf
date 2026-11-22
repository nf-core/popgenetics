/*
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    ADMIXTURE ancestry: a K sweep, then the cross-validation table
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

    Carried over from the original validated workflow, which reproduced the recorded CV table on two real panels. What that workflow established,
    and what must not be changed without repeating the measurement:

      panel       follows the pipeline's LD-pruning choice: pruned when enabled, otherwise
                  the unpruned post-QC panel. Reproducing the historical unpruned runs therefore
                  requires --skip_ld_pruning.
      cpus = 1    a fidelity requirement, not a resource choice. The module always emits
                  -j${task.cpus}, and thread count changes the floating-point reduction order.
      --cv        passed through ext.args, so the fold count stays a parameter.
      seed        ADMIXTURE's default is 43, which is what the recorded runs used. The pipeline
                  passes --seed=${params.admixture_seed} explicitly, defaulting to the same 43,
                  so the result is identical but no longer depends on a tool default.

    The one structural change from the validated workflow: it used `ch_panel.first()` to turn a
    single panel into a value channel that every K could reuse. That handles one dataset. popmap
    can carry several, so the panel is combined with the K range and split with multiMap, which
    guarantees element-wise correspondence between the two process inputs.
----------------------------------------------------------------------------------------
*/

include { ADMIXTURE  } from '../../../modules/nf-core/admixture/main'
include { COLLECT_CV } from '../../../modules/local/collect_cv/main'

workflow ADMIXTURE_ANCESTRY {

    take:
    ch_qc     // channel: [ val(meta), path(bed), path(bim), path(fam) ]
    ch_pruned // channel: [ val(meta), path(bed), path(bim), path(fam) ]

    main:

    def ch_q      = channel.empty()
    def ch_p      = channel.empty()
    def ch_logs   = channel.empty()
    def ch_cv     = channel.empty()
    def ch_cv_raw = channel.empty()
    def ch_panel  = channel.empty()

    if (!params.skip_admixture) {

        // The schema can bound each of these but cannot express the relationship between them,
        // so it is checked here. Left unchecked, an inverted range yields an empty channel and a
        // pipeline that silently produces no ancestry at all.
        if (params.admixture_k_max < params.admixture_k_min) {
            error("--admixture_k_max (${params.admixture_k_max}) is below --admixture_k_min (${params.admixture_k_min}), so there is no K to run")
        }

        def ch_panels = params.skip_ld_pruning ? ch_qc : ch_pruned
        ch_panel = ch_panels

        def ch_input = ch_panels
            .combine(channel.of(params.admixture_k_min..params.admixture_k_max))
            .multiMap { meta, bed, bim, fam, k ->
                // ADMIXTURE names .Q and .P after the staged bed file, while the log takes
                // ext.prefix. meta.id is set to the bed basename so all three agree and match
                // the recorded <panel>.<K>.{Q,P,log} artefacts; the dataset name is carried in
                // meta.dataset and restored below.
                panel: [ meta + [ dataset: meta.id, id: bed.baseName, k: k ], bed, bim, fam ]
                k:     k
            }

        ADMIXTURE(ch_input.panel, ch_input.k)

        ch_q    = ADMIXTURE.out.ancestry_fractions.map { meta, q -> [ restoreId(meta), q ] }
        ch_p    = ADMIXTURE.out.allele_frequencies.map { meta, p -> [ restoreId(meta), p ] }
        ch_logs = ADMIXTURE.out.log.map { meta, log -> [ restoreId(meta), log ] }

        // One table per dataset. groupTuple on the dataset key rather than collect(), so that a
        // samplesheet with several datasets gets several independent sweeps and several tables.
        COLLECT_CV(
            ADMIXTURE.out.log
                .map { meta, log -> [ [ id: meta.dataset ], log ] }
                .groupTuple()
        )
        ch_cv     = COLLECT_CV.out.cv
        ch_cv_raw = COLLECT_CV.out.raw
    }

    emit:
    q      = ch_q      // channel: [ val(meta), path(Q) ]
    p      = ch_p      // channel: [ val(meta), path(P) ]
    logs   = ch_logs   // channel: [ val(meta), path(log) ]
    cv     = ch_cv     // channel: [ val(meta), path(cv_errors.tsv) ]
    cv_raw = ch_cv_raw // channel: [ val(meta), path(cv_raw.txt) ]
    panel  = ch_panel  // channel: [ val(meta), path(bed), path(bim), path(fam) ]; the exact fileset ADMIXTURE read, .Q rows follow its .fam
}

// Put meta.id back to the dataset name and drop the borrowed key, so nothing downstream sees
// the basename that ADMIXTURE needed. meta.k is kept: it is the only thing distinguishing the
// per-K items of these channels.
def restoreId(Map meta) {
    def restored = meta.findAll { key, _value -> key != 'dataset' }
    return restored + [ id: meta.dataset ]
}
