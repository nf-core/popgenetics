# popgen_report (`POPGEN_REPORT`)

One self-contained HTML report per dataset (`report/<dataset>/<dataset>.popgen_report.html`),
plus `report_data.json` with every value it shows and `figures/*.png`. Built only from the run's
outputs: nothing about a dataset, K, m or population count is written into the code.

## Section states

| State          | Meaning                                                               |
| -------------- | --------------------------------------------------------------------- |
| `ran`          | outputs present, every check passed                                   |
| `skipped`      | switched off by its parameter (the reason names it)                   |
| `missing`      | enabled, but an expected output never reached the report              |
| `failed_check` | outputs present but inconsistent; no figures are drawn from that data |

`report_validation` (in the manifest): `lenient` (default) writes the report, flags every
`missing` or `failed_check` section in a red notice at the top of the Summary and in the run log,
and succeeds; `strict` writes the report and then exits non-zero, naming the sections. Skipped
analyses never fail either mode.

## Package layout (`bin/popgen_report`)

| Part            | Role                                                                                                       |
| --------------- | ---------------------------------------------------------------------------------------------------------- |
| `inputs.py`     | manifest and table readers                                                                                 |
| `model.py`      | `Section`, states, `CheckFailed`                                                                           |
| `sections/*.py` | one per analysis: read files, run checks, compute numbers                                                  |
| `plots/*.py`    | one per analysis: pure figure functions (data in, matplotlib Figure out); reusable for publication figures |
| `render.py`     | the HTML page (original design, no external files) and `report_data.json`                                  |

## Sections so far (stage 1 of 4)

- **Summary**: input and post-QC counts, populations, the state of every analysis, all warnings.
- **Genotype QC**: filtering steps from `qc_summary.tsv` (thresholds read from its options line);
  missingness and MAF distributions from `QC_METRICS`, each with its threshold and both counts
  (beyond the line in the input; removed by the pipeline); missingness by population. When
  `skip_genotype_qc` is true the section is `skipped`, draws no filtering steps or thresholds, and
  (when `qc_metrics` ran) shows the input distributions as descriptive only.
- **Populations**: animals per population in the input and after QC, TreeMix minimum, check messages.

PCA, ADMIXTURE, ROH and TreeMix follow in stages 2 and 3.
