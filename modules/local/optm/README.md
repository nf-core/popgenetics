# optm (`OPTM`)

Chooses the number of migration edges (m) from a sweep of TreeMix runs with the R package
[OptM](https://cran.r-project.org/package=OptM) 0.1.9.

## How it works

1. Every sweep run's `.llik`, `.cov.gz` and `.modelcov.gz` are staged in `sweep/`. The m of each run
   is read from its `.llik` (`Exiting ln(likelihood) with N migration events`), so file names do not matter.
2. Files are linked into `optm_input/` as `treemix.<m>.<replicate>.*`, the layout OptM reads.
3. `optM()` runs with `method` and `thresh` **only when given**; otherwise OptM's own defaults are used
   (read from the function: `method = "Evanno"`, `thresh = 0.05`). The status file says which.
4. m is picked from the result:
   - **Evanno**: m with the largest `Deltam` (NA rows skipped).
   - **linear**: model with the lowest AIC (`delta.aic = 0`); m = its `ChangePoints`, rounded.
   - other methods (SiZer): no automatic pick; the status says to set `treemix_m`.
5. If the chosen m is the largest m in the sweep, a note says the best m may be larger.

## When OptM fails

OptM errors are caught. `m_opt.txt` is then not written, and `optm_status.json` has `status: error`,
the OptM message and what to do. `TREEMIX_MIGRATION` stops the run with that text.
The common case: **Evanno with replicates that all have the same likelihood** (`SD is zero for 1 or
more runs`), which happens with a sweep run without `-bootstrap`. Fix: set
`treemix_bootstrap`, or `optm_method: linear`, or `treemix_m`.

## Inputs

| Input                           | Description                                                    |
| ------------------------------- | -------------------------------------------------------------- |
| `[ meta, llik, cov, modelcov ]` | lists of files from all sweep runs                             |
| `method`                        | `''` = OptM default (Evanno), or `Evanno` / `linear` / `SiZer` |
| `thresh`                        | `''` = OptM default (0.05)                                     |

## Outputs

| Emit       | File                                                                                                                       |
| ---------- | -------------------------------------------------------------------------------------------------------------------------- |
| `m_opt`    | `<prefix>.m_opt.txt` (only when an m was picked)                                                                           |
| `status`   | `<prefix>.optm_status.json` (status, method/thresh and their source, m values, runs per m, m_opt, message, guidance, note) |
| `tsv`      | `<prefix>.optm.tsv` (Evanno: per m; linear: per model)                                                                     |
| `pdf`      | `<prefix>.optm.pdf` (`plot_optM`)                                                                                          |
| `versions` | `versions.yml` (r-base, r-optm)                                                                                            |

## Container

The module uses the pinned image `community.wave.seqera.io/library/r-base_r-optm:e03fd795542d1854`
(R 4.4.1, OptM 0.1.9, RColorBrewer 1.1.3). Singularity uses the same image through `docker://`.
With `-profile conda`, the environment is built from `environment.yml`.

## Test

```bash
nf-test test tests/treemix.nf.test --profile test,singularity
```

The test runs a sweep (m 0..3, 3 bootstrap runs each) with TreeMix first, then OptM with Evanno and linear.
