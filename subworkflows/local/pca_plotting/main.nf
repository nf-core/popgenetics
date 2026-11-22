include { PLOT_PCA } from '../../../modules/local/plot_pca/main'

workflow PCA_PLOTTING {
    take:
    ch_eigenvec // [ meta, eigenvec ]
    ch_eigenval // [ meta, eigenval ]
    ch_popmap   // [ meta, checked FID/IID/POP map ], before population-size filtering

    main:
    def ch_input = channel.empty()
    // pcs_plot and pcs_plot_3d are comma-separated strings ('1-2,2-3' and '1,2,3'), the
    // form nf-core parameters and the schema linter both handle. PLOT_PCA takes lists.
    def plot_3d = params.pca_plot_3d
    def pairs = (params.pcs_plot ?: '').toString().tokenize(',').collect { pair -> pair.trim() }
    def pcs_3d = (params.pcs_plot_3d ?: '').toString().tokenize(',').collect { pc -> pc.trim() }
        .collect { pc -> pc ==~ /[0-9]+/ ? pc.toInteger() : pc }
    if (!params.skip_pca) {
        if (!pairs || pairs.any { pair -> !(pair ==~ /[1-9][0-9]*-[1-9][0-9]*/) }) {
            error("Set pcs_plot to comma-separated PC pairs, for example '1-2,2-3'.")
        }
        pairs.each { pair ->
            def pcs = pair.split('-').collect { pc -> pc as Integer }
            if (pcs[0] == pcs[1] || pcs.max() > params.pca_n) {
                error("Invalid pcs_plot pair '${pair}': choose different PCs between 1 and pca_n (${params.pca_n}).")
            }
        }
        if (params.pca_cluster_k == null || !(params.pca_cluster_k.toString() ==~ /[0-9]+/) || params.pca_cluster_k.toInteger() < 2) {
            error('Set pca_cluster_k to your chosen number of k-means clusters (integer >= 2).')
        }
        if (plot_3d) {
            if (pcs_3d.size() != 3 ||
                pcs_3d.any { pc -> !(pc instanceof Integer) || pc < 1 || pc > params.pca_n } ||
                pcs_3d.unique(false).size() != 3) {
                error("pcs_plot_3d must be three different PC numbers between 1 and pca_n (${params.pca_n}), for example '1,2,3'.")
            }
        }
        // Match the existing ID: PCA metadata includes a panel, while popmap metadata does not.
        ch_input = ch_eigenvec.map { meta, eigenvec -> [meta.id, meta, eigenvec] }
            .join(ch_eigenval.map { meta, eigenval -> [meta.id, eigenval] }, failOnMismatch: true, failOnDuplicate: true)
            .join(ch_popmap.map { meta, popmap -> [meta.id, popmap] }, failOnMismatch: true, failOnDuplicate: true)
            .map { _id, meta, eigenvec, eigenval, popmap -> [meta, eigenvec, eigenval, popmap] }
    }
    PLOT_PCA(
        ch_input,
        pairs.unique(false),
        params.pca_cluster_k ?: 2,
        plot_3d,
        pcs_3d,
        file("${projectDir}/modules/local/plot_pca/bin/plot_pca.py", checkIfExists: true)
    )
    emit:
    plots = PLOT_PCA.out.plots
    variance = PLOT_PCA.out.variance
    samples = PLOT_PCA.out.samples
    cluster_counts = PLOT_PCA.out.cluster_counts
    clustering = PLOT_PCA.out.clustering
    population_colours = PLOT_PCA.out.population_colours
    cluster_colours = PLOT_PCA.out.cluster_colours
}
