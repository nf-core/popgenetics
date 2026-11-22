# custom/treemixprep (`CUSTOM_TREEMIXPREP`)

Turns PLINK 1.9 `.frq.strat` output into a TreeMix input file (`<prefix>.treemix.gz`).

- First line: population names, **sorted**.
- One line per SNP, in `.bim` order (genomic order, which TreeMix `-k` blocks rely on).
- Each field is `NCHROBS-MAC,MAC` (count of A2, count of A1) for one population.
- Reads the file once, line by line, so large files are fine. The gzip header has no time stamp,
  so the same input always gives the same checksum.

## Missing data

By default a SNP is **dropped** when any population has no genotyped animal at it (it would be
written as `0,0`). The number dropped, overall and per population, is in the JSON.

| `ext.args`        | Effect                                                                                                 |
| ----------------- | ------------------------------------------------------------------------------------------------------ |
| `--min-animals N` | keep a SNP only if every population has at least N genotyped animals there (N = NCHROBS/2). Default 1  |
| `--keep-missing`  | keep every SNP and write `0,0` (what the older `frqstrat_to_treemix.py` did; reproduces earlier files) |

The pipeline sets these from `treemix_min_animals` and `treemix_keep_missing`.

## Outputs

| Emit       | File                         | Content                                                                               |
| ---------- | ---------------------------- | ------------------------------------------------------------------------------------- |
| `treemix`  | `<prefix>.treemix.gz`        | TreeMix input                                                                         |
| `json`     | `<prefix>.treemix_prep.json` | populations, SNPs read / written / dropped, missing cells, monomorphic SNPs, settings |
| `versions` | `versions.yml`               | Python version                                                                        |

## Test

```bash
nf-test test modules/nf-core/custom/treemixprep --profile singularity
```

The toy data has 30 SNPs where PopE has no genotypes: the default drops them (2970 of 3000 written),
`--keep-missing` writes them with `0,0`.
