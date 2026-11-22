process CUSTOM_TREEMIXPREP {
    tag "$meta.id"
    label 'process_single'

    conda "${moduleDir}/environment.yml"
    container "${ workflow.containerEngine in ['singularity', 'apptainer'] && !task.ext.singularity_pull_docker_container ?
        'https://depot.galaxyproject.org/singularity/python:3.10.4' :
        'quay.io/biocontainers/python:3.10.4' }"

    input:
    tuple val(meta), path(frq_strat)

    output:
    tuple val(meta), path("*.treemix.gz")       , emit: treemix
    tuple val(meta), path("*.treemix_prep.json"), emit: json
    path "versions.yml", emit: versions, topic: versions

    when:
    task.ext.when == null || task.ext.when

    script:
    template 'treemixprep.py'

    stub:
    def prefix = task.ext.prefix ?: "${meta.id}"
    """
    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        python: \$(python3 --version | sed 's/Python //')
    END_VERSIONS

    echo "" | gzip > ${prefix}.treemix.gz
    echo '{"dataset": "${meta.id}", "stub": true}' > ${prefix}.treemix_prep.json
    """
}
