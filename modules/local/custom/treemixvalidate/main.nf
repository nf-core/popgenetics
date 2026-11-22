process CUSTOM_TREEMIXVALIDATE {
    tag "$meta.id"
    label 'process_single'

    conda "${moduleDir}/environment.yml"
    container "${ workflow.containerEngine in ['singularity', 'apptainer'] && !task.ext.singularity_pull_docker_container ?
        'https://depot.galaxyproject.org/singularity/python:3.10.4' :
        'quay.io/biocontainers/python:3.10.4' }"

    input:
    tuple val(meta), path(treemix)
    val root
    val k
    val m_max

    output:
    tuple val(meta), path("*.gz", includeInputs: true) , emit: treemix  // the input file, passed on unchanged
    tuple val(meta), path("*.treemix_validate.tsv")    , emit: report
    tuple val(meta), path("*.treemix_validate.json")   , emit: json
    path "versions.yml", emit: versions, topic: versions

    when:
    task.ext.when == null || task.ext.when

    script:
    template 'treemixvalidate.py'

    stub:
    def prefix = task.ext.prefix ?: "${meta.id}"
    """
    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        python: \$(python3 --version | sed 's/Python //')
    END_VERSIONS

    printf 'level\\tcheck\\tdetail\\taction\\n' > ${prefix}.treemix_validate.tsv
    echo '{"dataset": "${meta.id}", "status": "PASS", "message": "stub"}' > ${prefix}.treemix_validate.json
    """
}
