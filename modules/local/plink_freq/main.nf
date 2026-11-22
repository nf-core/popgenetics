/*
 * Cluster-stratified allele frequencies, PLINK 1.9 (--freq).
 *
 * LOCAL MODULE: no nf-core equivalent exists. Checked against the whole
 * nf-core/modules catalogue (2,112 modules): nothing under plink/ or plink2/
 * wraps --freq, so there is no upstream module to install or to patch. The
 * .frq.strat layout is what both TreeMix and the SplitsTree allele-frequency
 * converter consume, so it is the join point for the whole population-history
 * half of this workflow.
 * Candidate upstream contribution: plink/freq.
 *
 * Reused from the team's earlier PLINK --freq module, byte-identical to the
 * copy validated on the original panels. Two adaptations, both required by this
 * pipeline's population-map design and nothing more:
 *
 *   1. `within` and `keep` path inputs. The original groups with --family,
 *      which means "the FID is the population" and cannot express a
 *      population map at all, because --within needs a file and a module
 *      cannot be handed a file through ext.args. An acceptance test established
 *      that the two are the same analysis when the within file's POP column
 *      repeats the FID: every arm produced a byte-identical .frq.strat, equal to
 *      the recorded result.
 *   2. A stub that writes the file the real run would write, because which of
 *      .frq.strat and .frq PLINK produces depends on whether it was given
 *      clusters.
 *
 * Deliberately NOT adopted from the other vendored copy: --threads and
 * --memory. Neither is needed here, and the recorded original command passed no
 * --threads, so PLINK ran single-threaded. Keeping it that way means this
 * module's output is the recorded analysis rather than something close to it.
 * Both can still be set through ext.args if a cohort ever needs them.
 */
process PLINK_FREQ {
    tag "$meta.id"
    label 'process_medium'

    conda "${moduleDir}/environment.yml"
    container "${ workflow.containerEngine in ['singularity', 'apptainer'] && !task.ext.singularity_pull_docker_container ?
        'https://depot.galaxyproject.org/singularity/plink:1.90b6.21--h779adbc_1' :
        'quay.io/biocontainers/plink:1.90b6.21--h779adbc_1' }"

    input:
    tuple val(meta), path(bed), path(bim), path(fam), path(within), path(keep)

    output:
    tuple val(meta), path("*.frq.strat"), emit: frq_strat, optional: true
    tuple val(meta), path("*.frq")      , emit: frq      , optional: true
    tuple val(meta), path("*.log")      , emit: log
    tuple val("${task.process}"), val('plink'), eval("plink --version 2>&1 | sed 's/^PLINK v//;s/ .*//'"), emit: versions_plink, topic: versions

    when:
    task.ext.when == null || task.ext.when

    script:
    def args   = task.ext.args ?: ''
    def prefix = task.ext.prefix ?: "${meta.id}"
    // --within reads `FID IID cluster` with no header, so comment and header lines are removed
    // first. That lets a popmap written for people (`#FID IID POP`) be passed in unchanged. An
    // empty result means the file held no assignments, which must stop the task rather than
    // silently fall through to an unstratified --freq.
    def within_prep = within ? "grep -v '^#' ${within} > ${prefix}.within_clusters.txt || { echo 'ERROR: the --within file ${within} has no FID IID cluster lines' >&2; exit 1; }" : ''
    def within_cmd  = within ? "--within ${prefix}.within_clusters.txt" : ''
    def keep_cmd    = keep   ? "--keep ${keep}" : ''
    """
    ${within_prep}

    plink \\
        --bed ${bed} \\
        --bim ${bim} \\
        --fam ${fam} \\
        --freq \\
        ${within_cmd} \\
        ${keep_cmd} \\
        $args \\
        --out $prefix
    """

    stub:
    def prefix  = task.ext.prefix ?: "${meta.id}"
    // PLINK writes .frq.strat only when it was given clusters, and .frq otherwise.
    def outfile = within ? "${prefix}.frq.strat" : "${prefix}.frq"
    """
    touch ${outfile} ${prefix}.log
    """
}
