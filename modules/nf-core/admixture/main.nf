process ADMIXTURE {
    tag "$meta.id"
    label 'process_medium'

    conda "${moduleDir}/environment.yml"
    container "${ workflow.containerEngine in ['singularity', 'apptainer'] && !task.ext.singularity_pull_docker_container ?
        'https://depot.galaxyproject.org/singularity/admixture:1.3.0--0':
        'quay.io/biocontainers/admixture:1.3.0--0' }"

    input:
    tuple val(meta), path (bed_ped_geno), path(bim_map), path(fam)
    val K


    output:
    tuple val(meta), path("*.Q"), emit: ancestry_fractions
    tuple val(meta), path("*.P"), emit: allele_frequencies
    // Local patch, tracked in admixture.diff. ADMIXTURE prints the cross-validation error to
    // stdout and nowhere else, so with the upstream output block `--cv` computes that error and
    // then throws it away, which makes K selection impossible. The script below tees stdout to
    // `<prefix>.<K>.log` and it is emitted here. Additive only: the admixture command line is
    // unchanged. Candidate for upstream.
    tuple val(meta), path("*.log"), emit: log
    tuple val("${task.process}"), val('admixture'), eval('admixture --version | tail -n 1'), emit: versions_admixture, topic: versions

    when:
    task.ext.when == null || task.ext.when

    script:
    def args = task.ext.args   ?: ''
    def prefix = task.ext.prefix ?: "${meta.id}"
    """
    admixture \\
        ${bed_ped_geno} \\
        ${K} \\
        -j${task.cpus} \\
        ${args} \\
        2>&1 | tee ${prefix}.${K}.log
    """

    stub:
    def prefix = task.ext.prefix ?: "${meta.id}"
    """
    touch "${prefix}.Q"
    touch "${prefix}.P"
    touch "${prefix}.${K}.log"
    """
}
