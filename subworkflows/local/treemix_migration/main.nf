//
// TreeMix with migration edges, simple mode (v1):
//   1. CUSTOM_TREEMIXVALIDATE  check the input file and settings; stop on FAIL
//   2. TREEMIX_SWEEP           m = m_min..m_max, n runs per m, free topology        (skipped when m is given)
//   3. OPTM                    choose m from the sweep                              (skipped when m is given)
//   4. TREEMIX_FINAL           reps runs at the chosen m, different seeds
//   5. CUSTOM_TREEMIXSELECT    best final run = highest ln(likelihood); tables, Newick, migration edges
//   6. CUSTOM_TREEMIXPLOT      tree, residuals and f of the best run
//
// TreeMix options that are the same for every run (-root, -k, -global, -se, -noss ...) come from
// ext.args of TREEMIX_SWEEP and TREEMIX_FINAL (conf/modules.config). Pass the same root and k to
// this subworkflow so the input check tests the settings that TreeMix will actually use.
// -bootstrap is decided here: each sweep run carries meta.bootstrap = true/false, and ext.args of
// TREEMIX_SWEEP adds -bootstrap when meta.bootstrap is true. Final runs never use -bootstrap.
//

include { CUSTOM_TREEMIXVALIDATE         } from '../../../modules/local/custom/treemixvalidate/main'
include { TREEMIX as TREEMIX_SWEEP       } from '../../../modules/local/treemix/main'
include { TREEMIX as TREEMIX_FINAL       } from '../../../modules/local/treemix/main'
include { OPTM                          } from '../../../modules/local/optm/main'
include { CUSTOM_TREEMIXSELECT           } from '../../../modules/local/custom/treemixselect/main'
include { CUSTOM_TREEMIXPLOT             } from '../../../modules/local/custom/treemixplot/main'

// Each TreeMix run gets its own meta.id (dataset.stage.m<m>.r<replicate>), so output names never clash
// even without ext.prefix. baseMeta() removes the run keys again when the runs are grouped.
def runMeta(meta, stage, m, replicate, bootstrap) {
    return meta + [ id: "${meta.id}.${stage}.m${m}.r${replicate}".toString(), dataset_id: meta.id, stage: stage, m: m, replicate: replicate, bootstrap: bootstrap ]
}

def baseMeta(meta) {
    return meta.findAll { key, _value -> !(key in ['dataset_id', 'stage', 'm', 'replicate', 'bootstrap']) } + [ id: meta.dataset_id ]
}

def readJson(json_file) {
    return new groovy.json.JsonSlurper().parseText(json_file.text)
}

// Reads the final ln(likelihood) of one TreeMix run and decides whether OptM may use the run.
// Only the last "Exiting ln(likelihood) with N migration events: L" line counts; earlier lines
// (e.g. a NaN while the search starts) are ignored. Returns a map:
//   usable  true when OptM may use the run
//   value   L as a Double, or null when it is missing, unreadable or not finite
//   reason  null when usable, otherwise why the run is left out
// A run is left out when the Exiting line is missing (TreeMix did not finish), reports a different
// number of migration events than the run asked for, or holds a value that is not a finite number
// (NaN, Inf). A positive L is a valid TreeMix result (TreeMix reports a composite Gaussian density
// likelihood, which exceeds 1 as the fit tightens). It is left out only when drop_positive is true:
// the legacy filter of the original analysis, kept only to reproduce those results.
def treemixFinalLlik(text, expected_m, drop_positive) {
    def rows = text.toString().readLines().findAll { row -> row.trim().startsWith('Exiting ln(likelihood)') }
    if (!rows) {
        return [ usable: false, value: null, reason: 'no final "Exiting ln(likelihood)" line, so TreeMix did not finish' ]
    }
    def line = rows[-1].trim()
    def match = line =~ /^Exiting ln\(likelihood\) with (\d+) migration events:\s*(\S+)$/
    if (!match.matches()) {
        return [ usable: false, value: null, reason: "unreadable final line '${line}'".toString() ]
    }
    def n_migration = match.group(1).toInteger()
    def token = match.group(2)
    if (expected_m != null && n_migration != expected_m.toString().toInteger()) {
        return [ usable: false, value: null, reason: "final line reports ${n_migration} migration events, the run asked for ${expected_m}".toString() ]
    }
    if (token ==~ /(?i)[+-]?(nan|inf|infinity)/) {
        return [ usable: false, value: null, reason: "final ln(likelihood) is ${token}, not a finite number".toString() ]
    }
    if (!token.isNumber()) {
        return [ usable: false, value: null, reason: "final ln(likelihood) '${token}' is not a number".toString() ]
    }
    def value = token.toDouble()
    if (value.isNaN() || value.isInfinite()) {
        return [ usable: false, value: null, reason: "final ln(likelihood) is ${token}, not a finite number".toString() ]
    }
    if (drop_positive && value > 0) {
        return [ usable: false, value: value, reason: "final ln(likelihood) ${token} is positive (legacy treemix_drop_positive_llik filter)".toString() ]
    }
    return [ usable: true, value: value, reason: null ]
}

// Whole number >= minimum, or null when empty. Stops the run with a clear message otherwise.
def wholeNumber(value, name, minimum) {
    // null, '' and false mean "not set"; so does the text 'null' (as given on the command line: --treemix_m null)
    if (value == null || (value instanceof Boolean && !value) || value.toString().trim() in ['', 'null']) {
        return null
    }
    def text = value.toString().trim()
    if (!text.isInteger() || text.toInteger() < minimum) {
        error("TREEMIX_MIGRATION: ${name} must be a whole number >= ${minimum}, got '${value}'.")
    }
    return text.toInteger()
}

workflow TREEMIX_MIGRATION {

    take:
    ch_treemix          // channel: [ val(meta), path(treemix.gz) ]
    val_m               // value: integer or null. Set = use this m (no sweep, no OptM). null = OptM chooses m
    val_m_min           // value: integer or null. null = 0 (TreeMix -m default)
    val_m_max           // value: integer. Required when val_m is null
    val_reps            // value: integer. Required: runs at the final m (and sweep runs per m without bootstrap)
    val_bootstrap       // value: integer or null. Set = sweep runs per m, each with -bootstrap. null = off
    val_seed            // value: integer or null. Base seed; null = TreeMix picks a seed (it is logged)
    val_root            // value: string or null. Same root as in ext.args (-root); null = TreeMix places the root
    val_k               // value: integer or null. Same k as in ext.args (-k); null = TreeMix default (1)
    val_optm_method     // value: string or null. null = OptM default (Evanno)
    val_optm_thresh     // value: number or null. null = OptM default (0.05)
    val_plotting_funcs  // value: path or null. null = plotting_funcs.R from the TreeMix package
    val_drop_positive_llik // value: boolean or null. true = legacy filter: leave sweep runs with a positive ln(likelihood) out of OptM. null/false = keep them

    main:

    //
    // 0. Settings. Anything missing that has no tool default stops the run here.
    //
    def m_fixed   = wholeNumber(val_m, 'treemix_m', 0)
    def reps      = wholeNumber(val_reps, 'treemix_reps', 1)
    def bootstrap = wholeNumber(val_bootstrap, 'treemix_bootstrap', 1)
    def seed      = wholeNumber(val_seed, 'treemix_seed', 0)
    def m_min     = wholeNumber(val_m_min, 'treemix_m_min', 0)
    def m_max     = wholeNumber(val_m_max, 'treemix_m_max', 0)
    wholeNumber(val_k, 'treemix_block_size', 1)
    if (val_drop_positive_llik != null && !(val_drop_positive_llik instanceof Boolean)) {
        error("TREEMIX_MIGRATION: treemix_drop_positive_llik must be true or false, got '${val_drop_positive_llik}'.")
    }
    def drop_positive = val_drop_positive_llik == true

    if (reps == null) {
        error("TREEMIX_MIGRATION: treemix_reps is required (number of TreeMix runs at the final m). TreeMix has no default for this.")
    }
    def n_sweep = bootstrap ?: reps
    def method  = val_optm_method ? val_optm_method.toString() : ''
    def thresh  = (val_optm_thresh != null && val_optm_thresh != '') ? val_optm_thresh.toString() : ''

    if (m_fixed != null) {
        log.info("TREEMIX_MIGRATION: treemix_m = ${m_fixed} was given, so the m sweep and OptM are skipped and ${reps} runs are made at m = ${m_fixed}.")
    } else {
        if (m_max == null) {
            error("TREEMIX_MIGRATION: treemix_m is empty, so OptM chooses m and treemix_m_max is required (the largest m to try).")
        }
        if (m_min == null) {
            m_min = 0
            log.info("TREEMIX_MIGRATION: treemix_m_min is empty; using 0, the TreeMix default for -m.")
        }
        if (m_min > m_max) {
            error("TREEMIX_MIGRATION: treemix_m_min (${m_min}) is larger than treemix_m_max (${m_max}).")
        }
        if ((method == '' || method == 'Evanno') && n_sweep < 2) {
            error("TREEMIX_MIGRATION: the OptM Evanno method needs at least 2 sweep runs per m; set treemix_reps or treemix_bootstrap to 2 or more, or set optm_method: linear.")
        }
        if ((method == '' || method == 'Evanno') && bootstrap == null) {
            log.warn("TREEMIX_MIGRATION: OptM Evanno without treemix_bootstrap. Replicate runs often give identical likelihoods, and OptM then stops with 'SD is zero'. Consider treemix_bootstrap or optm_method: linear.")
        }
        log.info("TREEMIX_MIGRATION: sweep m = ${m_min}..${m_max}, ${n_sweep} run(s) per m" + (bootstrap ? " with -bootstrap" : "") + "; OptM method: " + (method ?: 'OptM default') + "; then ${reps} final runs.")
    }
    if (!val_root) {
        log.info("TREEMIX_MIGRATION: no root set; TreeMix will place the root itself. The TreeMix manual advises setting a root before adding migration edges.")
    }
    if (seed == null) {
        log.info("TREEMIX_MIGRATION: no seed set; TreeMix picks a seed for each run and the seeds are recorded in likelihoods.tsv.")
    }

    //
    // 1. Check the input
    //
    CUSTOM_TREEMIXVALIDATE (
        ch_treemix,
        val_root ?: '',
        val_k ?: [],
        m_fixed != null ? m_fixed : (m_max != null ? m_max : [])
    )

    ch_valid = CUSTOM_TREEMIXVALIDATE.out.treemix
        .join(CUSTOM_TREEMIXVALIDATE.out.json)
        .map { meta, treemix, json ->
            def check = readJson(json)
            if (check.status == 'FAIL') {
                error("TreeMix input check failed for '${meta.id}': ${check.message}. See ${check.report ?: 'the treemix_validate report'}.")
            }
            [ meta, treemix ]
        }

    //
    // 2-3. Sweep and OptM, or the m given by the user
    //
    ch_m            = channel.empty()
    ch_sweep_select = channel.empty()
    ch_optm_status  = channel.empty()
    ch_optm_tsv     = channel.empty()
    ch_optm_pdf     = channel.empty()
    ch_sweep_llik   = channel.empty()

    if (m_fixed == null) {
        def n_sweep_total = (m_max - m_min + 1) * n_sweep
        ch_sweep_input = ch_valid
            .flatMap { meta, treemix ->
                (m_min..m_max).collectMany { m ->
                    (1..n_sweep).collect { r ->
                        [ runMeta(meta, 'sweep', m, r, bootstrap != null), treemix, m, seed != null ? seed + 1000 * m + r : null, [] ]
                    }
                }
            }

        TREEMIX_SWEEP (
            ch_sweep_input
        )

        if (drop_positive) {
            log.warn("TREEMIX_MIGRATION: treemix_drop_positive_llik is true. This is the LEGACY filter of the original analysis, kept only to reproduce those results; " +
                "it is not scientifically justified (a positive TreeMix ln(likelihood) is valid) and it removes the best high-m fits from OptM's input.")
        }

        // Each sweep run is checked on its own final ln(likelihood) (see treemixFinalLlik). Runs that
        // did not finish or ended with a non-finite value are left out of OptM, with a warning.
        ch_optm_input = TREEMIX_SWEEP.out.llik
            .join(TREEMIX_SWEEP.out.cov)
            .join(TREEMIX_SWEEP.out.modelcov)
            .map { meta, llik, cov, modelcov -> [ baseMeta(meta), treemixFinalLlik(llik.text, meta.m, drop_positive), llik, cov, modelcov ] }
            .groupTuple()
            .map { meta, checks, lliks, covs, modelcovs ->
                if (lliks.size() != n_sweep_total) {
                    error("TREEMIX_MIGRATION for '${meta.id}': ${lliks.size()} of ${n_sweep_total} sweep runs finished.")
                }
                def keep = (0..<lliks.size()).findAll { i -> checks[i].usable }
                def dropped = (0..<lliks.size()) - keep
                def why = dropped.collect { i -> "${lliks[i].name} (${checks[i].reason})" }.join('; ')
                if (!keep) {
                    error("TREEMIX_MIGRATION for '${meta.id}': no sweep run is usable for OptM: ${why}")
                }
                if (dropped) {
                    log.warn("TREEMIX_MIGRATION for '${meta.id}': ${dropped.size()} of ${lliks.size()} sweep run(s) are left out of OptM: ${why}")
                }
                [ meta, keep.collect { i -> lliks[i] }, keep.collect { i -> covs[i] }, keep.collect { i -> modelcovs[i] } ]
            }

        OPTM (
            ch_optm_input,
            method,
            thresh
        )

        ch_m = OPTM.out.status
            .join(OPTM.out.m_opt, remainder: true)
            .map { meta, status, m_file ->
                def result = readJson(status)
                if (!m_file) {
                    error("OptM did not choose m for '${meta.id}': ${result.message}\n${result.guidance}")
                }
                if (result.note) {
                    log.warn("OptM for '${meta.id}': ${result.note}")
                }
                def m_opt = m_file.text.trim().toInteger()
                log.info("OptM chose m = ${m_opt} for '${meta.id}' (method ${result.method ?: (method ?: 'OptM default')}).")
                [ meta, m_opt, 'optm' ]
            }

        ch_sweep_select = TREEMIX_SWEEP.out.llik
            .mix(TREEMIX_SWEEP.out.log)
            .map { meta, run_file -> [ baseMeta(meta).id, run_file ] }
            .groupTuple()

        ch_optm_status = OPTM.out.status
        ch_optm_tsv    = OPTM.out.tsv
        ch_optm_pdf    = OPTM.out.pdf
        ch_sweep_llik  = TREEMIX_SWEEP.out.llik
    } else {
        ch_m = ch_valid.map { meta, _treemix -> [ meta, m_fixed, 'user' ] }
    }

    //
    // 4. Final runs at the chosen m
    //
    ch_final_input = ch_valid
        .join(ch_m)
        .flatMap { meta, treemix, m, source ->
            (1..reps).collect { r ->
                [ runMeta(meta + [ m_source: source ], 'final', m, r, false), treemix, m, seed != null ? seed + 100000 + r : null, [] ]
            }
        }

    TREEMIX_FINAL (
        ch_final_input
    )

    //
    // 5. Pick the best final run
    //
    ch_final_files = TREEMIX_FINAL.out.llik
        .mix(
            TREEMIX_FINAL.out.treeout,
            TREEMIX_FINAL.out.vertices,
            TREEMIX_FINAL.out.edges,
            TREEMIX_FINAL.out.cov,
            TREEMIX_FINAL.out.modelcov,
            TREEMIX_FINAL.out.covse,
            TREEMIX_FINAL.out.log
        )
        .map { meta, run_file -> [ baseMeta(meta), run_file ] }
        .groupTuple()
        .map { meta, files ->
            def n_llik = files.count { run_file -> run_file.name.endsWith('.llik') }
            if (n_llik != reps) {
                error("TREEMIX_MIGRATION for '${meta.id}': ${n_llik} of ${reps} final runs finished.")
            }
            [ meta.id, meta, files ]
        }

    ch_select_input = ch_final_files
        .join(ch_sweep_select, remainder: true)
        .filter { row -> row[1] != null }
        .map { _id, meta, final_files, sweep_files -> [ meta, final_files, sweep_files ?: [] ] }

    CUSTOM_TREEMIXSELECT (
        ch_select_input
    )

    //
    // 6. Plots of the best run
    //
    CUSTOM_TREEMIXPLOT (
        CUSTOM_TREEMIXSELECT.out.best,
        val_plotting_funcs ? file(val_plotting_funcs, checkIfExists: true) : []
    )

    emit:
    treemix          = ch_valid                                // channel: [ val(meta), path(treemix.gz) ]  checked input
    validate_report  = CUSTOM_TREEMIXVALIDATE.out.report       // channel: [ val(meta), path(treemix_validate.tsv) ]
    validate_json    = CUSTOM_TREEMIXVALIDATE.out.json         // channel: [ val(meta), path(treemix_validate.json) ]
    m                = ch_m                                    // channel: [ val(meta), val(m), val(source) ]  source = 'optm' or 'user'
    sweep_llik       = ch_sweep_llik                           // channel: [ val(meta), path(llik) ]  one per sweep run
    optm_status      = ch_optm_status                          // channel: [ val(meta), path(optm_status.json) ]
    optm_tsv         = ch_optm_tsv                             // channel: [ val(meta), path(optm.tsv) ]
    optm_pdf         = ch_optm_pdf                             // channel: [ val(meta), path(optm.pdf) ]
    final_llik       = TREEMIX_FINAL.out.llik                  // channel: [ val(meta), path(llik) ]  one per final run
    likelihoods      = CUSTOM_TREEMIXSELECT.out.likelihoods    // channel: [ val(meta), path(likelihoods.tsv) ]
    selection        = CUSTOM_TREEMIXSELECT.out.json           // channel: [ val(meta), path(selection.json) ]
    newick           = CUSTOM_TREEMIXSELECT.out.newick         // channel: [ val(meta), path(best.nwk) ]
    migration_edges  = CUSTOM_TREEMIXSELECT.out.migration_edges // channel: [ val(meta), path(migration_edges.tsv) ]
    best             = CUSTOM_TREEMIXSELECT.out.best           // channel: [ val(meta), [ path(best files) ] ]
    tree_pdf         = CUSTOM_TREEMIXPLOT.out.tree_pdf         // channel: [ val(meta), path(tree.pdf) ]
    tree_png         = CUSTOM_TREEMIXPLOT.out.tree_png         // channel: [ val(meta), path(tree.png) ]
    residuals_pdf    = CUSTOM_TREEMIXPLOT.out.residuals_pdf    // channel: [ val(meta), path(residuals.pdf) ]
    residuals_png    = CUSTOM_TREEMIXPLOT.out.residuals_png    // channel: [ val(meta), path(residuals.png) ]
    f                = CUSTOM_TREEMIXPLOT.out.f                // channel: [ val(meta), path(f.tsv) ]
}
