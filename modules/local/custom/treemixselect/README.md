# custom/treemixselect (`CUSTOM_TREEMIXSELECT`)

Picks the best of the final TreeMix runs and writes the tables for the report.

- **Best run** = the final run with the highest `Exiting ln(likelihood)`. On a tie the lowest
  replicate wins, and `tie: true` is written (runs without `-bootstrap` often tie).
- Seeds come from the `SEED:` line of each run's log, so runs without a fixed seed are still reproducible.
- The sweep runs (optional input) are added to the likelihood table, marked `stage = sweep`.

## Inputs

| Input                              | Description                                                                |
| ---------------------------------- | -------------------------------------------------------------------------- |
| `[ meta, final_runs, sweep_runs ]` | all files of the final runs (same m); sweep `.llik` + `.log` files or `[]` |

`meta.m_source` (`optm` or `user`), when present, is copied into `selection.json`.

## Outputs

| Emit              | File                           | Content                                                                                         |
| ----------------- | ------------------------------ | ----------------------------------------------------------------------------------------------- |
| `likelihoods`     | `<prefix>.likelihoods.tsv`     | stage, run, m, replicate, seed, ln_likelihood, is_best                                          |
| `json`            | `<prefix>.selection.json`      | m, m_source, best run / replicate / seed / likelihood, ties, min/max/range/sd of the final runs |
| `newick`          | `<prefix>.best.nwk`            | tree of the best run (first line of its `.treeout.gz`)                                          |
| `migration_edges` | `<prefix>.migration_edges.tsv` | weight, other fields, source and target subtree                                                 |
| `best`            | `best/<prefix>.best.*`         | copies of all files of the best run (input for the plots)                                       |
| `versions`        | `versions.yml`                 | Python version                                                                                  |

## Test

```bash
nf-test test modules/nf-core/custom/treemixselect --profile singularity
```
