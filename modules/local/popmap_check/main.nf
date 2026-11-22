/*
 * Check a population map against the .fam of the fileset it describes, and write the cluster
 * and keep files the population-level analyses need.
 *
 * LOCAL MODULE: no nf-core equivalent exists. The upstream `custom/*` family has 27 members and
 * none of them does this, so there is nothing to install or to patch.
 *
 * Reused unmodified from Othman Aljurayyad's (@Othmanaljurayyad) implementation in the
 * team's TreeMix test harness. `templates/popmapcheck.py` is byte-identical to that copy,
 * so every rule it enforces is the validated one. The only
 * changes are to this wrapper: the process is renamed to sit with POPMAP_FROM_FAM and
 * POPMAP_MIN_SIZE_FILTER, and the `custom/` prefix is dropped because this is not part of the
 * upstream custom module family.
 *
 * It always exits 0 so that the report reaches the results directory even when the input is
 * unusable. The caller reads `status` from the JSON and stops the run on FAIL; in this pipeline
 * that gate lives in subworkflows/local/population_frequencies.
 */
process POPMAP_CHECK {
    tag "$meta.id"
    label 'process_single'

    conda "${moduleDir}/environment.yml"
    container "${ workflow.containerEngine in ['singularity', 'apptainer'] && !task.ext.singularity_pull_docker_container ?
        'https://depot.galaxyproject.org/singularity/python:3.10.4' :
        'quay.io/biocontainers/python:3.10.4' }"

    input:
    tuple val(meta), path(fam), path(popmap)
    val allow_duplicate_iid

    output:
    tuple val(meta), path("*.popmap_qc.tsv")        , emit: popmap_qc
    tuple val(meta), path("*.popmap_qc_report.tsv") , emit: report
    tuple val(meta), path("*.population_sizes.tsv") , emit: population_sizes
    tuple val(meta), path("*.treemix_within.txt")   , emit: within
    tuple val(meta), path("*.treemix_keep.txt")     , emit: keep
    tuple val(meta), path("*.popmap_qc.json")       , emit: json
    path "versions.yml", emit: versions, topic: versions

    when:
    task.ext.when == null || task.ext.when

    script:
    template 'popmapcheck.py'

    stub:
    def prefix = task.ext.prefix ?: "${meta.id}"
    """
    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        python: \$(python3 --version | sed 's/Python //')
    END_VERSIONS

    printf '#FID\\tIID\\tPOP\\n' > ${prefix}.popmap_qc.tsv
    printf 'level\\tcheck\\tdetail\\taction\\n' > ${prefix}.popmap_qc_report.tsv
    printf 'POP\\tn_animals\\ttreemix\\n' > ${prefix}.population_sizes.tsv
    touch ${prefix}.treemix_within.txt
    touch ${prefix}.treemix_keep.txt
    echo '{"dataset": "${meta.id}", "status": "PASS", "message": "stub"}' > ${prefix}.popmap_qc.json
    """
}
