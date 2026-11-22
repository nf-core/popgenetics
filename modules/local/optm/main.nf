process OPTM {
    tag "$meta.id"
    label 'process_single'

    conda "${moduleDir}/environment.yml"
    container "${ workflow.containerEngine in ['singularity', 'apptainer'] && !task.ext.singularity_pull_docker_container ?
        'docker://community.wave.seqera.io/library/r-base_r-optm:e03fd795542d1854' :
        'community.wave.seqera.io/library/r-base_r-optm:e03fd795542d1854' }"

    input:
    tuple val(meta), path(llik, stageAs: 'sweep/*'), path(cov, stageAs: 'sweep/*'), path(modelcov, stageAs: 'sweep/*')
    val method
    val thresh

    output:
    tuple val(meta), path("*.m_opt.txt")      , optional: true, emit: m_opt
    tuple val(meta), path("*.optm_status.json"), emit: status
    tuple val(meta), path("*.optm.tsv")       , optional: true, emit: tsv
    tuple val(meta), path("*.optm.pdf")       , optional: true, emit: pdf
    path "versions.yml", emit: versions, topic: versions

    when:
    task.ext.when == null || task.ext.when

    script:
    template 'optm.R'

    stub:
    def prefix = task.ext.prefix ?: "${meta.id}"
    """
    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        r-base: \$(Rscript -e 'cat(as.character(getRversion()))' 2>/dev/null || echo stub)
    END_VERSIONS

    echo 1 > ${prefix}.m_opt.txt
    echo '{"dataset": "${meta.id}", "status": "ok", "m_opt": 1}' > ${prefix}.optm_status.json
    touch ${prefix}.optm.tsv
    touch ${prefix}.optm.pdf
    """
}
