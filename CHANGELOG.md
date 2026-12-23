# nf-core/popgenetics: Changelog

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/)
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## v1.0.0dev - [unreleased<!-- TODO nf-core: replace with date on release -->]

Initial release of nf-core/popgenetics, created with the [nf-core](https://nf-co.re/) template.

### `Added`

- Release preparation: `CITATIONS.md` now covers every tool the pipeline runs, adding TreeMix, OptM, R, RColorBrewer and the Python stack (Python, NumPy, pandas, SciPy, Matplotlib, seaborn) alongside the existing PLINK, ADMIXTURE and MultiQC entries. The MultiQC methods description now names the tools used instead of citing MultiQC alone, and names only the analyses that actually ran: ADMIXTURE drops out under `--skip_admixture`, TreeMix and OptM under `--skip_treemix`. The README introduction, samplesheet description and contribution guidelines replace the remaining pipeline-template placeholders ([@malghuraybi](https://github.com/malghuraybi)).

- The report's TreeMix section now tabulates the sweep as a matrix: one row per migration count, one column per replicate run, the ln(likelihood) each run reached, and the replicate that reached the highest ln(likelihood) at that m (a tie goes to the lowest replicate). The m OptM chose is given with the table, and the per-run values are written to `report_data.json` as `sweep_ln_likelihood_by_m_replicate` and `sweep_best_replicate_by_m` ([@Othmanaljurayyad](https://github.com/Othmanaljurayyad)).

- Scientific report per dataset (`POPGEN_REPORT`, `report/<dataset>/`), built only from the run's outputs, with explicit ran / skipped / missing / failed-check states; sections: Summary, Genotype QC, Populations, PCA (shares of the computed eigenvalues, IDs checked against the panel PCA read) and ADMIXTURE (lowest-CV K, ties to the smaller K, extra K with `--report_admixture_k`, `.Q` files checked against the panel ADMIXTURE read). `--skip_report` turns it off. The report is reused from the cache on `-resume` ([@Othmanaljurayyad](https://github.com/Othmanaljurayyad)).

- `QC_METRICS`: per-animal and per-variant missingness and allele frequencies of the QC input (`qc/metrics/`), for the report's QC distributions.

- MultiQC report titles are derived from the samplesheet dataset name; email and manual-title fields are no longer in the public parameter template.

- Optional 3D PCA PNGs controlled by `pca_plot_3d` and `pcs_plot_3d` axis selection ([@Othmanaljurayyad](https://github.com/Othmanaljurayyad)).

- PCA plotting subworkflow called automatically after PCA, with user-selected PC pairs and
  k-means K, POP-based population labels, PNG-only images, and colour tables in `pipeline_info/` ([@Othmanaljurayyad](https://github.com/Othmanaljurayyad)).

### `Fixed`

- `PLINK2_PCA`, `PLINK_HOMOZYG` and `OPTM` are given explicit cpus, memory and time instead of inheriting `process_single`. The first two matter because their modules read the allocation: `plink2 --pca` reads both `task.cpus` and `task.memory`, and `plink --homozyg` reads `task.cpus`, so both were written to use resources they were never given (one core and 6 GB). OptM is single-threaded, so it keeps one core and gains memory instead, because it reads every sweep run's `.llik`, `.cov` and `.modelcov` at once. The values are headroom rather than measurements and should be revised against the first full-size run; `TREEMIX_SWEEP`, `TREEMIX_FINAL`, `ADMIXTURE` and `PLINK_FREQ` already carried measured requirements and are unchanged ([@malghuraybi](https://github.com/malghuraybi)).

- `--roh_genome_mb` is required again when ROH runs, instead of silently defaulting to 2500 Mb. The parameter is documented as having no species-independent default in the schema, `docs/usage.md`, `assets/params_public.yml` and the README, and the pipeline carries a guard that errors when it is unset, but `nextflow.config` set it to 2500, so the guard could never fire. A run with ROH enabled and no genome length therefore computed every F_ROH against 2500 Mb without warning, which rescales F_ROH for any species whose genome is not that length. The default is now `null`, so such a run stops with the message that was already written for it. No test relied on the default: every ROH test sets a genome length explicitly ([@malghuraybi](https://github.com/malghuraybi)).

- `workflows/popgenetics.nf` now parses under the strict Nextflow syntax. The list of expected PCA outputs continued onto a second line with a leading `+`, which the legacy parser accepted and the strict parser rejects; the operator now ends the first line instead. The expression is unchanged. This error also made `main.nf` unparseable, since it could no longer resolve the `POPGENETICS` include, so `nextflow lint` reported four errors across the two files and now reports none across all 68 ([@malghuraybi](https://github.com/malghuraybi)).

- TreeMix sweep runs with a positive ln(likelihood) are no longer dropped before OptM; a positive TreeMix likelihood is valid. Only runs that did not finish, report the wrong m, or end with NaN/Inf are left out, judged on the final `Exiting ln(likelihood)` line (an earlier NaN line no longer discards a finished run). The old filter stays available as the legacy `treemix_drop_positive_llik` (default `false`) for reproducing the original results.

### `Dependencies`

- Built on the nf-core/tools 4.2.2 template (development used 3.5.2): nf-schema 2.7.3, MultiQC module 1.35, nft-utils 1.2.1. The template no longer provides `--hook_url` notifications.

### `Deprecated`

- Replaced the per-analysis chromosome selectors (`chr_qc`, `chr_freq`, `chr_treemix`, `chr_roh`, `chr_distance`, `chr_ibd`) with one `chr_include`, applied during genotype QC and inherited by every downstream analysis.

- Renamed the genotype-QC switch from `skip_qc` to `skip_genotype_qc`.

- Removed the `live_map_*` parameters; use `nf-metro serve` with `-with-weblog` instead (see usage). Removed `skip_distance` and `skip_ibd`, which had no analysis behind them.

- Renamed `3d_plot` to `pca_plot_3d`; `pcs_plot` and `pcs_plot_3d` are now comma-separated strings (`'1-2,2-3'`, `'1,2,3'`).
