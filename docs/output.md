# nf-core/popgenetics: Output

## Introduction

This document describes the output produced by the pipeline. Most of the plots are taken from the MultiQC report, which summarises results at the end of the pipeline.

The directories listed below will be created in the results directory after the pipeline has finished. All paths are relative to the top-level results directory.

## Pipeline overview

The pipeline is built using [Nextflow](https://www.nextflow.io/) and processes data using the following steps:

- [Genotype QC](#genotype-qc) - Variant and sample filtering with PLINK 2
- [The QC summary](#the-qc-summary) - What each filter removed, as a table
- [QC metrics](#qc-metrics) - Missingness and allele frequencies of the QC input, for the report
- [LD pruning](#ld-pruning) - Approximately independent marker set with PLINK 1.9
- [PCA](#pca) - Principal components of the pruned panel with PLINK 2
- [ADMIXTURE ancestry](#admixture-ancestry) - Ancestry fractions over a range of K, and the cross-validation table
- [The population map](#the-population-map) - Which animals form which population, and what the check found
- [Population allele frequencies](#population-allele-frequencies) - Per-population allele counts with PLINK 1.9
- [ROH](#roh) - Runs of homozygosity, F_ROH summaries and plots
- [Scientific report](#scientific-report) - One self-contained report per dataset, built from this run's outputs
- [MultiQC](#multiqc) - Aggregate report describing results and QC from the whole pipeline
- [Pipeline information](#pipeline-information) - Report metrics generated during the workflow execution

Outputs use the `dataset` column in their filename or parent directory, so a run over several
datasets keeps them apart without extra configuration.

### Genotype QC

<details markdown="1">
<summary>Output files</summary>

- `qc/`
  - `<dataset>.qc.{bed,bim,fam}`: the QC panel, after all three filters. This is the fileset
    every later analysis starts from.
  - `<dataset>.qc_summary.tsv`: how many variants and animals survived each filter, and the
    thresholds that were in force.

</details>

The two intermediate filesets, after `--geno` alone and after `--geno` plus `--mind`, are
deliberately **not** published: they are identical in shape to the final panel, so publishing
them would put the whole genotype matrix in the results three times. Their counts are in
`<dataset>.qc_summary.tsv`, which is where the attrition is meant to be read.

### The QC summary

`<dataset>.qc_summary.tsv` is the pipeline's record of what the filters did, and it covers the
LD-pruning step as well:

```
# nf-core/popgenetics genotype QC and LD pruning summary
# dataset	cohort_a
# options	--chr-set 29 --allow-extra-chr --geno 0.1 --mind 0.1 --maf 0.01 --indep-pairwise 50 5 0.2
# variants_removed and animals_removed are relative to the row above
stage	fileset	variants	animals	variants_removed	animals_removed
raw	cohort_a	53347	7472	NA	NA
geno	cohort_a.qc_geno	52180	7472	1167	0
mind	cohort_a.qc_mind	52180	7409	0	63
maf	cohort_a.qc	48991	7409	3189	0
ld_pruned	cohort_a.pruned	21044	7409	27947	0
ld_prune_in	cohort_a.ld.prune.in	21044	NA	NA	NA
ld_prune_out	cohort_a.ld.prune.out	27947	NA	NA	NA
```

The numbers above are illustrative, not from a real run. Rows appear only for the stages that
ran, so skipping QC or LD pruning shortens the table rather than leaving gaps. Comment lines
start with `#`, so `awk 'NR>1'` on the uncommented part is enough to read it.

It exists because `plink2/filter`, `plink/indeppairwise` and `plink/extract` do not declare the
PLINK log as an output, so for those five steps no log reaches the results directory at all. The
summary counts the filesets instead, which is exact: one variant per `.bim` line, one animal per
`.fam` line. Publishing the real logs needs a change to those three modules upstream, and until
that lands this is the substitute. The resolved thresholds are also in
`pipeline_info/params_<timestamp>.json`, which records every **resolved** parameter, not only the
ones given on the command line.

The three filters are three separate PLINK 2 calls in a fixed order, not one combined call.
The order is part of the analysis: `--geno` removes variants before `--mind` counts per-sample
missingness, so applying them together, or in the other order, keeps a different set of
animals. On the `qc_missing` test fixture the two orders give 18 variants and 17 animals one way
against 24 variants and 8 animals the other, which is the measurement behind this paragraph
rather than an assertion about it.

Skip the whole step with `--skip_genotype_qc`, which sends the samplesheet filesets straight to LD
pruning.

### QC metrics

<details markdown="1">
<summary>Output files</summary>

- `qc/metrics/`
  - `<dataset>.qc_metrics.smiss`: per-animal missing call count and rate (`F_MISS`).
  - `<dataset>.qc_metrics.vmiss`: per-variant missing call count and rate.
  - `<dataset>.qc_metrics.afreq`: per-variant ALT allele frequency.
  - `<dataset>.qc_metrics.log`: PLINK 2 log.

</details>

One `plink2 --missing --freq` on the fileset that enters genotype QC, with the same `--chr-set`,
`--allow-extra-chr` and `--chr` (`chr_include`) as the filters. Nothing is filtered. These tables
describe the input before any filter; because the filters run in sequence, a count above a
threshold here can differ from the number a filter removed (the scientific report shows both).
Produced whenever `--qc_metrics` is true (the default), with or without genotype QC. With
`--skip_genotype_qc`, `--chr_include` cannot be set, so the tables cover every input chromosome
and the report shows them as descriptive distributions with no thresholds.

### LD pruning

<details markdown="1">
<summary>Output files</summary>

- `ld_pruning/`
  - `<dataset>.ld.prune.in`: markers retained by `--indep-pairwise`.
  - `<dataset>.ld.prune.out`: markers removed. **An empty `prune.out` is a valid result, not a
    failed step**: it means no marker pair in any window reached the r2 threshold. On the
    `plink_simulated` test fixture that is exactly what happens, because the highest pairwise r2
    anywhere in that fileset is 0.074, far below the default cut of 0.2.
  - `<dataset>.pruned.{bed,bim,fam}`: the QC panel restricted to `prune.in`.

</details>

`plink/indeppairwise` and `plink/extract` do not declare their PLINK logs as outputs either, so
as with QC there is no published log for this step. The `ld_pruned`, `ld_prune_in` and
`ld_prune_out` rows of `qc/<dataset>.qc_summary.tsv` carry the counts instead.

Pruning uses PLINK 1.9 rather than PLINK 2 deliberately. The two return different prune lists
on the same input, so the engine is part of the result and cannot be swapped without repeating
the comparison. Window, step and r2 come from `--ld_window`, `--ld_step` and `--ld_r2`.

Skip with `--skip_ld_pruning`, in which case the PCA runs on the unpruned QC panel. That is a
different analysis, not a faster one: it is the right choice only if you mean to reproduce a
PCA that was itself computed on an unpruned panel.

### PCA

<details markdown="1">
<summary>Output files</summary>

- `pca/`
  - `<dataset>.pca.eigenvec`: principal component scores, one row per animal, `--pca_n`
    components.
  - `<dataset>.pca.eigenval`: the corresponding eigenvalues.
  - `<dataset>.pca.log`: the PLINK 2 log. This is the one PLINK log the pipeline publishes,
    because `plink2/pca` is the only one of these modules that declares it as an output. It
    records the options that were actually in force, the number of animals and variants that
    reached the PCA, and the RAM and thread count used.

</details>

PCA runs in PLINK 2 on the pruned panel. The intermediate PLINK 2 fileset that the PCA needs is
not published, because it carries no information the published filesets do not.

`--pca_approx` switches on PLINK 2's approximate algorithm. It is off by default: the
approximation is a good trade on cohorts of thousands, and a needless source of difference on
anything smaller.

PCA plotting also produces:

- `pca/plots/`
  - `<dataset>.pca_PC<A>_PC<B>_by_FID.png`: scores coloured and labelled by the checked map's POP.
  - `<dataset>.pca_PC<A>_PC<B>_by_cluster.png`: the same scores coloured by k-means cluster.
  - `<dataset>.pca_scree.png`: percentage bars for the unique PCs selected for enabled 2D and 3D plots.
  - `<dataset>.pca_3D_PC<A>_PC<B>_PC<C>_by_FID.png`: optional 3D scores coloured by POP.
  - `<dataset>.pca_3D_PC<A>_PC<B>_PC<C>_by_cluster.png`: optional 3D scores coloured by cluster.
  - `<dataset>.pca_variance.tsv`: all supplied eigenvalues, percentages and cumulative percentages.
  - `<dataset>.pca_samples_with_PCs_and_clusters.tsv`: sample IDs, PC scores, POP and cluster.
  - `<dataset>.pca_cluster_counts.tsv`: samples per k-means cluster.
  - `<dataset>.pca_clustering.tsv`: selected PCs, scaling, K, seed and initialization count.
- `pipeline_info/`
  - `<dataset>.pca_population_colours.tsv`: POP and its hex colour.
  - `<dataset>.pca_cluster_colours.tsv`: cluster number and its hex colour.

Enable 3D images with `pca_plot_3d: true` and choose the axes with `pcs_plot_3d: "1,2,3"`.
Images are PNG only. Colour tables are shared by all requested 2D and 3D views, and are kept outside
the plotting directory. Percentages use the sum of all supplied eigenvalues.

Skip PCA computation and plotting together with `--skip_pca`.

### ADMIXTURE ancestry

<details markdown="1">
<summary>Output files</summary>

- `admixture/`
  - `<panel>.<K>.Q`: ancestry fractions, one row per animal, one column per ancestral
    population, for each tested K.
  - `<panel>.<K>.P`: the allele frequencies ADMIXTURE inferred for each ancestral population.
  - `<panel>.<K>.log`: ADMIXTURE's own output, including the cross-validation error.
- `admixture/cv/`
  - `<dataset>_cv_errors.tsv`: two columns, `K` and `CV_Error`, one row per K, sorted by K.
  - `<dataset>_cv_raw.txt`: the matching `CV error` lines exactly as ADMIXTURE printed them.

</details>

The file names carry the panel and the K, for example `cohort_a.qc.4.Q`, so a sweep is readable
without opening anything.

> **The `.Q` file has no sample identifiers.** Its rows are in the same order as the `.fam` of
> the panel ADMIXTURE ran on: `ld_pruning/` when pruning is enabled, or `qc/` when
> `--skip_ld_pruning` is set. Join on row order, not on anything inside the `.Q`.

ADMIXTURE uses the LD-pruned panel when pruning is enabled, or the unpruned QC panel when
`--skip_ld_pruning` is set. Reproducing the recorded unpruned analyses requires skipping pruning.

`admixture/cv/<dataset>_cv_errors.tsv` is the input to choosing K, and nothing in the pipeline
chooses K for you. On real data the CV error can fall monotonically across the whole K range
with no minimum, which is a result worth seeing rather than a number to pick an answer from
automatically.

### The population map

<details markdown="1">
<summary>Output files</summary>

- `population_map/`
  - `<dataset>.popmap_qc.tsv`: the checked population map, `FID IID POP` with a header
  - `<dataset>.popmap_qc_report.tsv`: every problem found, one row each, at level `STOP`, `WARN` or `NOTE`
  - `<dataset>.popmap_qc.json`: the same result in machine-readable form, including the status and the counts
  - `<dataset>.population_sizes.tsv`: one row per population with its animal count
  - `<dataset>.within.txt`: the cluster file PLINK was given, after `--min_pop_size` filtering
  - `<dataset>.keep.txt`: the animals PLINK was given
  - `<dataset>.min_pop_size_report.tsv`: one row per population, retained or dropped

</details>

This directory answers the question "which animals were actually analysed, and as what?". It is
written whether the populations came from the samplesheet `popmap` column or from the FID column
of the `.fam`, so the two routes leave the same record.

`population_sizes.tsv` lists **every** population, including the ones too small to carry a
frequency. `min_pop_size_report.tsv` then says what happened to each:

```tsv
POP	n_animals	status
PopA	6	retained
PopB	3	retained
PopC	2	dropped
```

`within.txt` and `keep.txt` are the files PLINK received, after filtering. They always describe
the same animals as each other, because `keep.txt` is derived from the filtered `within.txt`
rather than filtered alongside it. The unfiltered pair is deliberately not published: when
`--min_pop_size` removes nothing the two pairs are byte-identical, and two copies of the same
file with different names is worse than one.

> **A failing check still writes this directory.** The check process succeeds and publishes its
> report, and the run is stopped afterwards. So when a run fails on the population map, the
> reason is here, in `popmap_qc_report.tsv`, at level `STOP`.

### Population allele frequencies

<details markdown="1">
<summary>Output files</summary>

- `freq/`
  - `<dataset>.freq.frq.strat`: allele frequencies per population
  - `<dataset>.freq.log`: PLINK's log, including how many clusters it loaded

</details>

`.frq.strat` is a whitespace-aligned table with one row per variant and population:

```
 CHR        SNP     CLST   A1   A2      MAF    MAC  NCHROBS
   1   snp00001     PopA    T    C   0.6667      8       12
   1   snp00001     PopB    T    C   0.3333      4       12
   1   snp00001     PopE    T    C        0      0        0
```

`MAC` counts copies of `A1` and `NCHROBS` counts observed chromosomes, so `MAF = MAC / NCHROBS`.
A population with `NCHROBS = 0` at a variant was not genotyped there at all, which is information
rather than an error: the third row above is a population with no calls at that marker.

Two properties of this file regularly surprise people:

- **`A1` is the minor allele, so its identity depends on which animals were included.** The same
  variant can be reported as `A1 = T, MAC = 8` in one run and `A1 = C, MAC = 4` in a run over a
  subset of the animals. The counts agree; the orientation does not. Within one file the
  orientation is the same for every population of a given variant.
- **It is not compressed**, because the TreeMix converter that reads it next does not accept
  gzip. For 44 populations and 44,000 markers it is around 170 MB.

Frequencies use the LD-pruned panel when pruning is enabled, or the unpruned QC panel when
`--skip_ld_pruning` is set. No frequency-specific chromosome subset is applied.
TreeMix consumes the same population frequencies without an additional chromosome subset.

### TreeMix

TreeMix results are published per dataset under `treemix/<dataset>/`:

| Directory | Contents                                                                                           |
| --------- | -------------------------------------------------------------------------------------------------- |
| `input/`  | `.treemix.gz`, conversion summary, validation report and status JSON                               |
| `sweep/`  | Per-migration-count replicate outputs; absent with a fixed `--treemix_m`                           |
| `optm/`   | OptM status, selected migration count, and available table/plot; absent with fixed m               |
| `final/`  | All final replicate outputs, including likelihoods, graphs, covariance files and logs              |
| `best/`   | Likelihood table, selection JSON, `.best.nwk`, migration-edge table, and copies of the winning run |
| `plots/`  | Tree PDF/PNG and population order; residual plots and variance-explained table when available      |

`selection.json` records the chosen m, its source (`user` or `optm`), best replicate, seed,
likelihood, and ties. The likelihood table includes both sweep and final runs. The converted
input summary records chromosome and missing-data exclusions. A validation `FAIL` stops the
branch before TreeMix runs; warnings remain in the published report.

### ROH

The custom ROH module publishes to `roh/<dataset>/`:

| Files                                                                   | Contents                                                                    |
| ----------------------------------------------------------------------- | --------------------------------------------------------------------------- |
| `<dataset>_ROH.hom`, `.hom.indiv`, `.hom.summary`, `.log`               | PLINK segments, per-animal statistics, per-marker summary and detection log |
| `F_ROH_estimates.csv`                                                   | Legacy sum of segment lengths per FID divided by one genome length          |
| `F_ROH_per_individual.csv`                                              | F_ROH per IID from size bins at or above 1 Mb                               |
| `<dataset>_ROH_metadata.csv`                                            | FID/IID metadata; FID supplies the breed label                              |
| `ROH_bins_per_individual.csv`, `ROH_bins_per_breed.csv`                 | Segment counts by size bin                                                  |
| `ROH_total_length_per_individual.csv`, `ROH_total_length_per_breed.csv` | Segment lengths by size bin in Mb                                           |
| `*.png`                                                                 | Summary plots, including a diagnostic plot when no ROH are detected         |

Both F_ROH calculations use `--roh_genome_mb`. Custom summaries omit animals without
binned ROH, and breed means cover represented individuals. The FID aggregate is not a
per-animal mean when a FID is shared. See [ROH usage](usage.md#runs-of-homozygosity-roh)
for input routing and the inherited calculation details.

> [!WARNING]
> **Known limitation, to be corrected before the first release.** The custom F_ROH and bin
> summaries are inherited unchanged from the original analysis. Because animals without binned ROH
> are left out rather than counted as zero, breed means are means over the represented animals
> only and overstate the cohort's mean F_ROH; breeds are taken from the FID column, not from the
> population map. PLINK's `.hom.indiv` lists every animal and is unaffected.

### Scientific report

<details markdown="1">
<summary>Output files</summary>

- `report/<dataset>/`
  - `<dataset>.popgen_report.html`: the report, one self-contained file (figures embedded, opens offline).
  - `<dataset>.report_data.json`: every value the report shows, each section's state and its source files.
  - `figures/*.png`: each report figure on its own.

</details>

One report per dataset, built only from that run's outputs, separate from MultiQC. Each analysis
section carries one state: **ran**; **skipped** (switched off by its parameter, which is named);
**missing** (enabled, but an expected output never reached the report); or **failed check**
(outputs present but inconsistent, for example QC counts that increase between steps; no figures
are drawn from that data). With `--report_validation lenient` (default) a missing or failed section
is flagged at the top of the report and in the run log and the run continues; with `strict` the
report is still written and then the report task fails, naming the sections.

Sections: Summary, Genotype QC (filtering steps, missingness and MAF distributions with
the thresholds used, missingness by population), Populations, PCA, ADMIXTURE, ROH and TreeMix.
Turn the report off with `--skip_report`.

- **PCA**: the eigenvalue plot and each `--pcs_plot` pair coloured by population, with population
  centroids. Percentages are each component's share of the `pca_n` computed eigenvalues, not
  variance explained (PLINK does not report the total). The sample IDs and their order are checked
  against the `.fam` of the panel PCA read, and every animal against the checked population map.
- **ADMIXTURE**: CV error by K and the ancestry bars at the K with the lowest CV error (a tie goes
  to the smaller K), plus any K listed in `--report_admixture_k`. Every `.Q` file is checked
  against the panel ADMIXTURE read: written for that panel, one row per animal, K columns,
  proportions in [0, 1], rows summing to 1 within 1e-4.
- **TreeMix**: the sweep as a matrix, one row per migration count and one column per replicate
  run, each cell the ln(likelihood) that run reached, and the replicate that reached the highest
  ln(likelihood) at that m named in the last column (a tie goes to the lowest replicate). The m
  OptM chose is given with the table. ln(likelihood) rises with m by construction, because more
  migration edges always fit the data at least as well, so the matrix is there to show how stable
  the search was at each m, not to choose m. The section then shows the selected tree, its
  residuals and its migration edges, and reports plainly where the chain stopped if OptM could
  not choose an m.

The report header names the Nextflow session, which `-resume` keeps, so an unchanged report is
reused from the cache on `-resume` instead of being regenerated.

### MultiQC

<details markdown="1">
<summary>Output files</summary>

- `multiqc/`
  - `multiqc_report.html`: a standalone HTML file that can be viewed in your web browser.
  - `multiqc_report_data/`: directory containing parsed statistics from the different tools used in the pipeline.
  - `multiqc_plots/`: directory containing static images from the report in various formats.

</details>

[MultiQC](http://multiqc.info) is a visualization tool that generates a single HTML report summarising all samples in your project. Most of the pipeline QC results are visualised in the report and further statistics are available in the report data directory.

Results generated by MultiQC collate pipeline QC from supported tools e.g. FastQC. The pipeline has special steps which also allow the software versions to be reported in the MultiQC output for future traceability. For more information about how to use MultiQC reports, see <http://multiqc.info>.

### Pipeline information

<details markdown="1">
<summary>Output files</summary>

- `pipeline_info/`
  - Reports generated by Nextflow: `execution_report.html`, `execution_timeline.html`, `execution_trace.txt` and `pipeline_dag.dot`/`pipeline_dag.svg`.
  - Reports generated by the pipeline: `pipeline_report.html`, `pipeline_report.txt` and `software_versions.yml`. The `pipeline_report*` files will only be present if the `--email` / `--email_on_fail` parameter's are used when running the pipeline.
  - Reformatted samplesheet files used as input to the pipeline: `samplesheet.valid.csv`.
  - Parameters used by the pipeline run: `params_<timestamp>.json`.

</details>

[Nextflow](https://docs.seqera.io/platform-cloud/reports/overview) provides excellent functionality for generating various reports relevant to the running and execution of the pipeline. This will allow you to troubleshoot errors with the running of the pipeline, and also provide you with other information such as launch commands, run times and resource usage.
