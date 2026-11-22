process PLOT_PCA {
    tag "$meta.id"
    label 'process_single'
    conda "${moduleDir}/environment.yml"
    container 'community.wave.seqera.io/library/python_numpy_pandas_matplotlib-base_pruned:881afca143035359'

    input:
    tuple val(meta), path(eigenvec), path(eigenval), path(popmap)
    val pairs
    val clusters
    val plot_3d
    val pcs_3d
    path plot_script

    output:
    tuple val(meta), path('plots/*.png'), emit: plots
    tuple val(meta), path('plots/*_variance.tsv'), emit: variance
    tuple val(meta), path('plots/*_samples_with_PCs_and_clusters.tsv'), emit: samples
    tuple val(meta), path('plots/*_cluster_counts.tsv'), emit: cluster_counts
    tuple val(meta), path('plots/*_clustering.tsv'), emit: clustering
    tuple val(meta), path('pipeline_info/*_population_colours.tsv'), emit: population_colours
    tuple val(meta), path('pipeline_info/*_cluster_colours.tsv'), emit: cluster_colours
    path 'versions.yml', emit: versions, topic: versions

    when:
    task.ext.when == null || task.ext.when

    script:
    def prefix = task.ext.prefix ?: "${meta.id}.pca"
    def pairs_arg = pairs.join(' ')
    def args_3d = plot_3d ? "--3d-plot yes --pcs-plot-3d ${pcs_3d.join(' ')}" : '--3d-plot no'
    """
    export MPLCONFIGDIR="\$PWD/.matplotlib"
    export OMP_NUM_THREADS=${task.cpus}
    export OPENBLAS_NUM_THREADS=${task.cpus}
    export MKL_NUM_THREADS=${task.cpus}
    python3 ${plot_script} \\
        --eigenvec ${eigenvec} \\
        --eigenval ${eigenval} \\
        --popmap ${popmap} \\
        --pcs-plot ${pairs_arg} \\
        --clusters ${clusters} \\
        --prefix '${prefix}' \\
        --outdir plots ${args_3d}

    python3 - <<'PY' > versions.yml
    import sys
    import matplotlib
    import numpy
    import pandas
    import sklearn
    print('"${task.process}":')
    for name, version in [('python', sys.version.split()[0]),
                          ('matplotlib', matplotlib.__version__), ('numpy', numpy.__version__),
                          ('pandas', pandas.__version__), ('scikit-learn', sklearn.__version__)]:
        print(f'  {name}: {version}')
    PY
    """

    stub:
    def prefix = task.ext.prefix ?: "${meta.id}.pca"
    def touches = pairs.collect { pair ->
        def pcs = pair.split('-')
        "touch plots/${prefix}_PC${pcs[0]}_PC${pcs[1]}_by_FID.png plots/${prefix}_PC${pcs[0]}_PC${pcs[1]}_by_cluster.png"
    }.join('\n')
    def touches_3d = plot_3d ? "touch plots/${prefix}_3D_PC${pcs_3d[0]}_PC${pcs_3d[1]}_PC${pcs_3d[2]}_by_FID.png plots/${prefix}_3D_PC${pcs_3d[0]}_PC${pcs_3d[1]}_PC${pcs_3d[2]}_by_cluster.png" : ''
    """
    mkdir -p plots pipeline_info
    ${touches}
    ${touches_3d}
    touch plots/${prefix}_scree.png
    touch plots/${prefix}_variance.tsv plots/${prefix}_samples_with_PCs_and_clusters.tsv
    touch plots/${prefix}_cluster_counts.tsv plots/${prefix}_clustering.tsv
    printf 'POP\\tColour\\n' > pipeline_info/${prefix}_population_colours.tsv
    printf 'Cluster\\tColour\\n' > pipeline_info/${prefix}_cluster_colours.tsv
    printf '"${task.process}":\\n  python: stub\\n' > versions.yml
    """
}
