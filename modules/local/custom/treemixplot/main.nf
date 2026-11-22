process CUSTOM_TREEMIXPLOT {
    tag "$meta.id"
    label 'process_single'

    conda "${moduleDir}/environment.yml"
    // The Bioconda TreeMix package ships R, RColorBrewer and TreeMix's own plotting_funcs.R (installed in bin/),
    // so the TreeMix container is used here.
    container "${ workflow.containerEngine in ['singularity', 'apptainer'] && !task.ext.singularity_pull_docker_container ?
        'https://depot.galaxyproject.org/singularity/treemix:1.13--hffe338e_4' :
        'quay.io/biocontainers/treemix:1.13--hffe338e_4' }"

    input:
    tuple val(meta), path(run_files, stageAs: 'best/*')
    path plotting_funcs

    output:
    tuple val(meta), path("*.tree.pdf")     , emit: tree_pdf
    tuple val(meta), path("*.tree.png")     , emit: tree_png
    tuple val(meta), path("*.residuals.pdf"), optional: true, emit: residuals_pdf
    tuple val(meta), path("*.residuals.png"), optional: true, emit: residuals_png
    tuple val(meta), path("*.f.tsv")        , optional: true, emit: f
    tuple val(meta), path("*.poporder.txt") , emit: poporder
    path "versions.yml", emit: versions, topic: versions

    when:
    task.ext.when == null || task.ext.when

    script:
    template 'treemixplot.R'

    stub:
    def prefix = task.ext.prefix ?: "${meta.id}"
    """
    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        r-base: \$(Rscript -e 'cat(as.character(getRversion()))' 2>/dev/null || echo stub)
    END_VERSIONS

    touch ${prefix}.tree.pdf ${prefix}.tree.png ${prefix}.residuals.pdf ${prefix}.residuals.png
    printf 'dataset\\tf\\n${meta.id}\\t1\\n' > ${prefix}.f.tsv
    printf 'PopA\\nPopB\\nPopC\\n' > ${prefix}.poporder.txt
    """
}
