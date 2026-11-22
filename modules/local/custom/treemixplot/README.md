# custom/treemixplot (`CUSTOM_TREEMIXPLOT`)

Plots one TreeMix run with TreeMix's own R functions (`plot_tree`, `plot_resid`, `get_f` from
`plotting_funcs.R`).

- The Bioconda TreeMix package installs `plotting_funcs.R` in `bin/` and depends on R and
  RColorBrewer, so this module runs in the **TreeMix container**. Pass `[]` as `plotting_funcs` to
  use that copy, or a file to use another version.
- The population order of the residual plot is the header of the run's `.cov.gz`.
- The tree plot is required. If the residual plot or `get_f` fails, a warning is printed and the
  half-written files are removed; the task still succeeds.

## Inputs

| Input                 | Description                                                                                                    |
| --------------------- | -------------------------------------------------------------------------------------------------------------- |
| `[ meta, run_files ]` | files of one run (`.llik`, `.treeout.gz`, `.vertices.gz`, `.edges.gz`, `.cov.gz`, `.modelcov.gz`, `.covse.gz`) |
| `plotting_funcs`      | `plotting_funcs.R`, or `[]`                                                                                    |

## Outputs

| Emit                             | File                                                        |
| -------------------------------- | ----------------------------------------------------------- |
| `tree_pdf`, `tree_png`           | `<prefix>.tree.pdf/.png`                                    |
| `residuals_pdf`, `residuals_png` | `<prefix>.residuals.pdf/.png` (optional)                    |
| `f`                              | `<prefix>.f.tsv` (fraction of variance explained, optional) |
| `poporder`                       | `<prefix>.poporder.txt`                                     |
| `versions`                       | `versions.yml` (r-base, r-rcolorbrewer)                     |

## Check on IBEX

The recipe installs `plotting_funcs.R`; confirm the image you use has it:

```bash
singularity exec treemix.sif bash -c 'command -v plotting_funcs.R Rscript; Rscript -e "library(RColorBrewer)"'
```

## Test

```bash
nf-test test modules/nf-core/custom/treemixplot --profile singularity
```
