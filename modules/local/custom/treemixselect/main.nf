process CUSTOM_TREEMIXSELECT {
    tag "$meta.id"
    label 'process_single'

    conda "${moduleDir}/environment.yml"
    container "${ workflow.containerEngine in ['singularity', 'apptainer'] && !task.ext.singularity_pull_docker_container ?
        'https://depot.galaxyproject.org/singularity/python:3.10.4' :
        'quay.io/biocontainers/python:3.10.4' }"

    input:
    tuple val(meta), path(final_runs, stageAs: 'runs/*'), path(sweep_runs, stageAs: 'sweep/*')

    output:
    tuple val(meta), path("*.likelihoods.tsv")    , emit: likelihoods
    tuple val(meta), path("*.selection.json")     , emit: json
    tuple val(meta), path("*.best.nwk")           , emit: newick
    tuple val(meta), path("*.migration_edges.tsv"), emit: migration_edges
    tuple val(meta), path("best/*")               , emit: best
    path "versions.yml", emit: versions, topic: versions

    when:
    task.ext.when == null || task.ext.when

    script:
    template 'treemixselect.py'

    stub:
    def prefix = task.ext.prefix ?: "${meta.id}"
    """
    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        python: \$(python3 --version | sed 's/Python //')
    END_VERSIONS

    mkdir -p best
    printf 'stage\\trun\\tm\\treplicate\\tseed\\tln_likelihood\\tis_best\\n' > ${prefix}.likelihoods.tsv
    echo '{"dataset": "${meta.id}", "stub": true}' > ${prefix}.selection.json
    echo '(PopA:0.1,PopB:0.1,PopC:0.1);' > ${prefix}.best.nwk
    printf 'edge\\tweight\\tother_fields\\tfrom_subtree\\tto_subtree\\n' > ${prefix}.migration_edges.tsv
    touch best/${prefix}.best.llik
    """
}
