# nf-core/popgenetics: Changelog

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/)
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## v1.0.0dev - [unreleased<!-- TODO nf-core: replace with date on release -->]

Initial release of nf-core/popgenetics, created with the [nf-core](https://nf-co.re/) template.

### `Added`

- The report's TreeMix section now tabulates the sweep as a matrix: one row per migration count, one column per replicate run, the ln(likelihood) each run reached, and the replicate that reached the highest ln(likelihood) at that m (a tie goes to the lowest replicate). The m OptM chose is given with the table, and the per-run values are written to `report_data.json` as `sweep_ln_likelihood_by_m_replicate` and `sweep_best_replicate_by_m`.

- Scientific report per dataset (`POPGEN_REPORT`, `report/<dataset>/`), built only from the run's outputs, with explicit ran / skipped / missing / failed-check states; sections: Summary, Genotype QC, Populations, PCA (shares of the computed eigenvalues, IDs checked against the panel PCA read) and ADMIXTURE (lowest-CV K, ties to the smaller K, extra K with `--report_admixture_k`, `.Q` files checked against the panel ADMIXTURE read). `--skip_report` turns it off. The report is reused from the cache on `-resume`.

- `QC_METRICS`: per-animal and per-variant missingness and allele frequencies of the QC input (`qc/metrics/`), for the report's QC distributions.

- MultiQC report titles are derived from the samplesheet dataset name; email and manual-title fields are no longer in the public parameter template.

- Optional 3D PCA PNGs controlled by `pca_plot_3d` and `pcs_plot_3d` axis selection.

- PCA plotting subworkflow called automatically after PCA, with user-selected PC pairs and
  k-means K, POP-based population labels, PNG-only images, and colour tables in `pipeline_info/`.

### `Fixed`

- TreeMix sweep runs with a positive ln(likelihood) are no longer dropped before OptM; a positive TreeMix likelihood is valid. Only runs that did not finish, report the wrong m, or end with NaN/Inf are left out, judged on the final `Exiting ln(likelihood)` line (an earlier NaN line no longer discards a finished run). The old filter stays available as the legacy `treemix_drop_positive_llik` (default `false`) for reproducing the original results.

### `Dependencies`

- Built on the nf-core/tools 4.2.2 template (development used 3.5.2): nf-schema 2.7.3, MultiQC module 1.35, nft-utils 1.2.1. The template no longer provides `--hook_url` notifications.

### `Deprecated`

- Replaced the per-analysis chromosome selectors (`chr_qc`, `chr_freq`, `chr_treemix`, `chr_roh`, `chr_distance`, `chr_ibd`) with one `chr_include`, applied during genotype QC and inherited by every downstream analysis.

- Renamed the genotype-QC switch from `skip_qc` to `skip_genotype_qc`.

- Removed the `live_map_*` parameters; use `nf-metro serve` with `-with-weblog` instead (see usage). Removed `skip_distance` and `skip_ibd`, which had no analysis behind them.

- Renamed `3d_plot` to `pca_plot_3d`; `pcs_plot` and `pcs_plot_3d` are now comma-separated strings (`'1-2,2-3'`, `'1,2,3'`).
