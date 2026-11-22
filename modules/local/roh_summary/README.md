# ROH_SUMMARY (local module)

F_ROH tables, ROH length bins and plots from the segments that the nf-core module
`plink/homozyg` writes. The five Python scripts in `bin/` are the historical ROH summary
steps, unchanged. Until 2026-11 they ran in the same task as PLINK (local `PLINK_HOMOZYG`,
personal container); detection now uses the upstream module and its public container.

Inputs: `[meta, hom, fam]`, plus the module's `bin/` directory, staged into the task so the
scripts are available inside the container. `ext.genome_kb` and `ext.genome_mb` supply the
F_ROH denominators; the pipeline derives both from the required `roh_genome_mb` parameter.

## Summary semantics inherited from the source

- `F_ROH_estimates.csv` groups by FID, sums segment lengths, and divides by one genome length.
  This is a legacy FID aggregate, not a mean per-individual inbreeding estimate for a shared FID.
- `F_ROH_per_individual.csv` groups by IID and sums the five bins at or above 1 Mb.
- FID supplies the breed label; this module does not consume an external population map.
- IID-based metadata joins assume IID is unique across the input cohort.
- Individuals with no binned ROH are omitted from the custom tables, rather than added as zeros.
  Breed means therefore summarize represented individuals. PLINK's own `.hom.indiv` is also
  published.
- No-ROH datasets complete with empty custom tables and explanatory plots.

popgenetics publishes these files beside the PLINK outputs under `roh/<dataset>/`.
