# custom/treemixvalidate (`CUSTOM_TREEMIXVALIDATE`)

Checks a TreeMix input file and the planned settings before any TreeMix run, and passes the file on
unchanged.

| Level | Check                                                                                                             |
| ----- | ----------------------------------------------------------------------------------------------------------------- |
| STOP  | fewer than 3 populations; repeated or unsafe population names                                                     |
| STOP  | a line with the wrong number of fields, or a field that is not `integer,integer`                                  |
| STOP  | no SNPs; a population with no data at all                                                                         |
| STOP  | a root population that is not in the file                                                                         |
| STOP  | SNPs with a `0,0` population (WARN instead when `--allow-missing` is in `ext.args`)                               |
| WARN  | fewer than 500 blocks of `k` SNPs                                                                                 |
| WARN  | `m_max` larger than the number of populations                                                                     |
| NOTE  | no root set: TreeMix places the root itself (the TreeMix manual advises setting it before adding migration edges) |
| NOTE  | `k` empty: TreeMix default `-k 1`; `k` > 1 needs SNPs in genomic order                                            |

The script exits 0; `TREEMIX_MIGRATION` stops the run on status FAIL after the report is published.

## Inputs

| Input               | Description                                  |
| ------------------- | -------------------------------------------- |
| `[ meta, treemix ]` | TreeMix file (`.gz`)                         |
| `root`              | root population(s), comma separated, or `''` |
| `k`                 | SNPs per block, or `[]`                      |
| `m_max`             | largest m that will be run, or `[]`          |

## Outputs

| Emit       | File                                                                              |
| ---------- | --------------------------------------------------------------------------------- |
| `treemix`  | the input file, unchanged                                                         |
| `report`   | `<prefix>.treemix_validate.tsv`                                                   |
| `json`     | `<prefix>.treemix_validate.json` (status, populations, SNP count, root, k, m_max) |
| `versions` | `versions.yml`                                                                    |

## Test

```bash
nf-test test modules/nf-core/custom/treemixvalidate --profile singularity
```
