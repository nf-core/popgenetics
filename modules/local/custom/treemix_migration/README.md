# treemix_migration (`TREEMIX_MIGRATION`)

TreeMix with migration edges, **simple mode (v1)**. TreeMix builds a tree of **populations**
(not animals).

```
treemix.gz ─► 1 CUSTOM_TREEMIXVALIDATE ── FAIL? stop
              │
              ├─ treemix_m empty ─► 2 TREEMIX_SWEEP  m = m_min..m_max, n runs per m, free topology
              │                     │                     (sweep runs that did not finish or ended NaN/Inf are left out, with a warning)
              │                     3 OPTM           choose m  ── no m? stop with OptM's message + what to do
              │
              └─ treemix_m set ───► (no sweep, no OptM) m = treemix_m
              ▼
              4 TREEMIX_FINAL   reps runs at m, different seeds, never -bootstrap
              5 CUSTOM_TREEMIXSELECT  best run = highest ln(likelihood) → likelihoods.tsv, selection.json, best.nwk, migration_edges.tsv
              6 CUSTOM_TREEMIXPLOT    tree, residuals, f of the best run
```

## Settings

| Setting (pipeline param)     | Empty means                            | Notes                                                                                                                           |
| ---------------------------- | -------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| `treemix_m`                  | OptM chooses m                         | a number skips the sweep and OptM; the log says so                                                                              |
| `treemix_m_min`              | 0 (TreeMix `-m` default)               |                                                                                                                                 |
| `treemix_m_max`              | **required** when `treemix_m` is empty |                                                                                                                                 |
| `treemix_reps`               | **required**                           | TreeMix has no replicate setting. Runs at the final m; also sweep runs per m when bootstrap is off                              |
| `treemix_bootstrap`          | off (TreeMix default)                  | a number = sweep runs per m, each with `-bootstrap`. Final runs never bootstrap                                                 |
| `treemix_seed`               | TreeMix picks a seed per run           | the seeds are read from the logs into `likelihoods.tsv`. With a base seed: sweep = seed + 1000·m + r, final = seed + 100000 + r |
| `treemix_root`               | TreeMix places the root                | a note goes to the log; the TreeMix manual advises setting a root before adding migration edges                                 |
| `treemix_k`                  | TreeMix default 1                      |                                                                                                                                 |
| `treemix_args`               | none                                   | other options for every run, e.g. `-global -se`                                                                                 |
| `optm_method`                | OptM default (Evanno)                  | Evanno needs >= 2 sweep runs per m (stop at step 0 otherwise) and runs that differ: without bootstrap the log warns             |
| `optm_thresh`                | OptM default (0.05)                    |                                                                                                                                 |
| `treemix_plotting_funcs`     | the copy in the TreeMix package        |                                                                                                                                 |
| `treemix_drop_positive_llik` | `false`: positive runs are kept        | **LEGACY, not recommended.** `true` reproduces the original filter, see below                                                   |

All of these are checked when the workflow starts, before any task runs.

**Which sweep runs OptM sees.** Each sweep run is judged on the last
`Exiting ln(likelihood) with N migration events: L` line of its `.llik` file (`treemixFinalLlik`
in `main.nf`; earlier lines are ignored). A run is left out of OptM, with a warning that names it
and says why, when that line is missing (TreeMix did not finish), reports a different N than the
run asked for, or L is not a finite number (NaN, Inf). If no run is left, the workflow stops.

A **positive** L is a valid TreeMix result: TreeMix reports a composite Gaussian _density_
likelihood, which exceeds 1 as the fit tightens, so positive values are normal at higher m.
The original analysis dropped these runs as "impossible", which removed the best fits at
high m from OptM's input. `treemix_drop_positive_llik: true` brings that filter back **only** so the
historical result can be reproduced; it is not a scientifically recommended setting and is
planned to be removed before the first nf-core release.

**Where the options go.** `-root`, `-k` and `treemix_args` reach TreeMix through `ext.args` of
`TREEMIX_SWEEP` and `TREEMIX_FINAL` (`conf/modules.config`). Pass the same root and k to the
subworkflow so the input check tests what TreeMix will use. `-bootstrap` is decided by the
subworkflow: each sweep run has `meta.bootstrap`, and `ext.args` adds `-bootstrap` when it is true.

Each run gets its own `meta.id` (`<id>.sweep.m2.r3`, `<id>.final.m1.r2`), so output names never
clash; `meta.dataset_id` keeps the dataset name.

## Inputs

13 takes, in this order: `ch_treemix`, `val_m`, `val_m_min`, `val_m_max`, `val_reps`, `val_bootstrap`,
`val_seed`, `val_root`, `val_k`, `val_optm_method`, `val_optm_thresh`, `val_plotting_funcs`,
`val_drop_positive_llik`.
The `val_` inputs are plain values (params), not channels.

## Outputs

`treemix`, `validate_report`, `validate_json`, `m` (`[meta, m, 'optm'|'user']`), `sweep_llik`,
`optm_status`, `optm_tsv`, `optm_pdf`, `final_llik`, `likelihoods`, `selection`, `newick`,
`migration_edges`, `best`, `tree_pdf`, `tree_png`, `residuals_pdf`, `residuals_png`, `f`.

## Use

```nextflow
include { TREEMIX_MIGRATION } from './subworkflows/nf-core/treemix_migration/main'

TREEMIX_MIGRATION (
    PLINK_TO_TREEMIX.out.treemix,
    params.treemix_m, params.treemix_m_min, params.treemix_m_max, params.treemix_reps,
    params.treemix_bootstrap, params.treemix_seed, params.treemix_root, params.treemix_k,
    params.optm_method, params.optm_thresh, params.treemix_plotting_funcs
)
```

## Not in v1

The consensus/bootstrap mode (free bootstraps → PHYLIP consense → consensus tree as `-tf` for the
sweep and final runs → fixed-tree bootstraps for migration-edge support) is postponed.

## Test

```bash
nf-test test subworkflows/nf-core/treemix_migration --profile singularity,optm_env   # NFT_OPTM_ENV=/path/to/env
```

Tests: OptM chooses m (sweep 0..3 × 3 bootstrap runs), `treemix_m` given, unknown root (stops), stub.
