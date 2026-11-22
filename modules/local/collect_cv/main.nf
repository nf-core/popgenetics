/*
 * Collect the ADMIXTURE cross-validation errors from the per-K logs into one table.
 *
 * PIPELINE-LEVEL GLUE, carried over from the original validated workflow with the parsing
 * unchanged, so that a pipeline run
 * can be diffed directly against the recorded `*_cv_errors.tsv` artefacts. The original was:
 *
 *   grep -h "CV error" log*.out
 *
 * followed by a plotting script; only the table is reproduced here, because the plot is
 * presentation rather than a result.
 *
 * This step exists only because ADMIXTURE prints the CV error to stdout and nowhere else. The
 * local patch to modules/nf-core/admixture captures that stdout; without it there is nothing
 * here to collect.
 */
process COLLECT_CV {
    tag "$meta.id"
    label 'process_single'

    conda "conda-forge::coreutils=9.1"
    container "${ workflow.containerEngine in ['singularity', 'apptainer'] && !task.ext.singularity_pull_docker_container ?
        'https://depot.galaxyproject.org/singularity/ubuntu:20.04' :
        'nf-core/ubuntu:20.04' }"

    input:
    tuple val(meta), path(logs)

    output:
    tuple val(meta), path("*_cv_errors.tsv"), emit: cv
    tuple val(meta), path("*_cv_raw.txt")   , emit: raw
    tuple val("${task.process}"), val('coreutils'), eval("sort --version | head -n 1 | sed 's/^sort (GNU coreutils) //'"), emit: versions_coreutils, topic: versions

    when:
    task.ext.when == null || task.ext.when

    script:
    def prefix = task.ext.prefix ?: "${meta.id}"
    """
    set -euo pipefail

    # `|| true` so that a log with no CV line reaches the readable error below rather than
    # failing here on grep's exit status.
    grep -h "CV error" ${logs} | sort -t= -k2 -g > ${prefix}_cv_raw.txt || true

    printf 'K\\tCV_Error\\n' > ${prefix}_cv_errors.tsv
    # 'CV error (K=7): 0.50000' -> '7<TAB>0.50000'
    sed -n 's/^CV error (K=\\([0-9]*\\)): \\(.*\\)\$/\\1\\t\\2/p' ${prefix}_cv_raw.txt \\
        | sort -n -k1,1 >> ${prefix}_cv_errors.tsv

    n_k=\$(( \$(wc -l < ${prefix}_cv_errors.tsv) - 1 ))
    if [ "\$n_k" -eq 0 ]; then
        echo "ERROR: no 'CV error' line was found in any of the ADMIXTURE logs. ADMIXTURE only" >&2
        echo "       prints it when --cv is passed, so check ext.args for the ADMIXTURE process." >&2
        exit 1
    fi
    echo "K values collected: \$n_k" >&2
    """

    stub:
    def prefix = task.ext.prefix ?: "${meta.id}"
    """
    printf 'K\\tCV_Error\\n' > ${prefix}_cv_errors.tsv
    touch ${prefix}_cv_raw.txt
    """
}
