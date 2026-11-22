# PCA plotting

Runs `bin/plot_pca.py` on PLINK eigenvectors/eigenvalues and a checked FID/IID/POP map.
The script is packaged here; pipeline runs do not depend on `/tmp` or the external scripts directory.

For each pair in `pcs_plot`, writes population-coloured `_by_FID.png` and k-means-coloured
`_by_cluster.png` images. Population labels and colours use POP, matched on FID plus IID.
K-means is fitted once on the unique selected PCs after standardization, with the user-selected
K, seed 42, and 50 initializations. All plots share these assignments.

In the pipeline, set `pca_plot_3d: true` and `pcs_plot_3d: "1,2,3"` to add 3D
population and cluster PNGs. The three numbers select the x/y/z axes in order. By default,
`pca_plot_3d: false` keeps the 2D output. Enabled 3D PCs join the shared clustering and scree PCs.

The scree PNG shows the unique selected PCs. Percentages use the sum of all supplied eigenvalues,
so they are not necessarily percentages of total genome variance. No PDFs are generated.

The main pipeline publishes plots and result TSVs to `pca/plots/`, and both colour TSVs to
`pipeline_info/`. The process runs in a pinned dependency container or its Conda environment.
