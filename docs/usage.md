# nf-core/popgenetics: Usage

## :warning: Please read this documentation on the nf-core website: [https://nf-co.re/popgenetics/usage](https://nf-co.re/popgenetics/usage)

## Introduction

The blank public parameter template is `assets/params_public.yml`.
Parameter meanings and **REQUIRED**, **CONDITIONAL**, and **OPTIONAL** labels are documented
in the [parameter reference](#parameter-reference). Input-file instructions remain below.

nf-core/popgenetics runs population structure and population history analyses on genotype data
that is already called: one row of the samplesheet is one PLINK 1 binary fileset, not one
sample. Starting from those filesets it applies genotype QC, prunes for linkage, and then
runs the structure analyses you select, each on the panel that analysis is defined on.

The unit of input is a dataset rather than a sample, as described under
[Samplesheet input](#samplesheet-input). Chromosome settings are shared across the pipeline;
see [Shared chromosome handling](#shared-chromosome-handling). For common nf-core behavior,
see the [nf-core website](https://nf-co.re/docs).

## Samplesheet input

You will need to create a samplesheet describing the genotype datasets you want to analyse. Use `--input` to specify its location. It is a comma-separated file with a header row and up to five columns, four of which are required.

```bash
--input '[path to samplesheet file]'
```

**One row is one dataset, not one sample.** Every analysis in this pipeline consumes a whole PLINK fileset (QC, PCA, LD pruning, ADMIXTURE, allele frequencies, distance, IBD, TreeMix, ROH), so the unit of input is a cohort or panel rather than an individual animal.

```csv title="samplesheet.csv"
dataset,bed,bim,fam,popmap
cohort_a,/path/to/plink/cohort_a.bed,/path/to/plink/cohort_a.bim,/path/to/plink/cohort_a.fam,/path/to/plink/cohort_a.popmap.tsv
cohort_b,/path/to/plink/cohort_b.bed,/path/to/plink/cohort_b.bim,/path/to/plink/cohort_b.fam,
```

`popmap` is optional: omit the column entirely, or leave it empty per row as `cohort_b` does.

| Column    | Description                                                                                                                               |
| --------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| `dataset` | Dataset identifier, used as the output prefix. Letters, digits and underscores only, and unique within the samplesheet.                   |
| `bed`     | Full path to the PLINK binary genotype file. Extension `.bed`.                                                                            |
| `bim`     | Full path to the matching PLINK extended variant file. Extension `.bim`.                                                                  |
| `fam`     | Full path to the matching PLINK sample file. Extension `.fam`. Its first column (FID) is read as the population unless `popmap` is given. |
| `popmap`  | Optional. Full path to a population map for this dataset, `FID IID POP`. Omit it, or leave it empty, to use the FIDs.                     |

The three files of one dataset must **share a basename** (`cohort_a.bed`, `cohort_a.bim`, `cohort_a.fam`). They may live in different directories. PLINK 2 reconstructs a `--bfile` prefix from the staged genotype file name, so filesets with mismatched basenames are rejected at start-up rather than failing mid-run.

An [example samplesheet](../assets/samplesheet.csv) is provided with the pipeline.

### Input format support

This version accepts **PLINK 1 binary filesets only** (`.bed`/`.bim`/`.fam`). VCF input is planned: it will be converted to a PLINK fileset at the front of the pipeline, and will appear as an additional optional column, so samplesheets written today will keep working.

### Populations

Population-level analyses, the allele frequencies and TreeMix, need to know which animals belong
together. There are two ways to say so, and both produce the same downstream files.

**Default: the FID is the population.** With no `popmap`, the first column of the `.fam` is the
population name. This is PLINK's own convention, the same grouping `--freq --family` would give,
so nothing extra is needed. The pipeline always passes the grouping as a cluster file rather than
using `--family`, because a cluster file is the only form that can also express a population map;
the two were checked against each other on a real panel and give the same frequencies to the
byte.

**Optional: a population map.** Give a `popmap` per dataset when your FIDs are not populations, for
example when FID equals IID because the data was exported per animal:

```tsv title="cohort_a.popmap.tsv"
#FID	IID	POP
FAM_01	ANIMAL_001	Najdi
FAM_01	ANIMAL_002	Najdi
FAM_02	ANIMAL_003	Harri
```

Rules for either route, checked before any analysis runs:

- Three whitespace-separated columns, `FID IID POP`. A `#FID IID POP` header and `#` comments are
  allowed.
- Every animal in the `.fam` must appear in the map. Animals in the map but not in the `.fam` are
  reported and ignored.
- Population names may contain only letters, digits, dot, underscore and dash. A name holding a
  slash, a space or an apostrophe stops the run instead of being silently rewritten, because
  renaming a population changes which animals are grouped with which.

That last rule also applies on the FID route. If your FIDs contain such characters, relabel them
before running the pipeline:

```bash
plink --bfile cohort_a --update-ids new_ids.txt --make-bed --out cohort_a_pops
```

`--min_pop_size` is the smallest population that takes part in the population-level analyses. It
must be 2 or more, because one animal cannot give a population allele frequency, and the population
QC step enforces that floor regardless. Smaller populations are reported and left out of the
population-level analyses only; they are retained everywhere else.

### Analysing several datasets, and datasets that need different analyses

Add one row per dataset and every enabled analysis runs on every row. Analysis selection is a run-level setting, not a per-row one, so a dataset that should only be used for one analysis belongs in its own run:

```bash
# cohort analyses
nextflow run nf-core/popgenetics --input cohorts.csv --outdir results/cohorts --skip_roh -profile singularity

# a separate, smaller dataset for runs of homozygosity only
nextflow run nf-core/popgenetics --input roh_dataset.csv --outdir results/roh \
    --roh_genome_mb 2500 \
    --skip_pca --skip_ld_pruning --skip_admixture --skip_freq --skip_treemix \
    -profile singularity
```

### Choosing analyses

All analyses run by default and are switched off individually with `--skip_<analysis>`: `--skip_genotype_qc`, `--skip_pca`, `--skip_ld_pruning`, `--skip_admixture`, `--skip_freq`, `--skip_treemix`, `--skip_roh`, and the scientific report with `--skip_report`.

Two dependencies are enforced at start-up, because the pipeline cannot satisfy them silently:

- TreeMix is built from the population-stratified allele frequencies, so `--skip_freq` cannot be combined with TreeMix.
- LD pruning is optional for TreeMix. Downstream analyses use the pruned panel when pruning is enabled, or the unpruned QC panel with `--skip_ld_pruning`.

ROH additionally needs `--roh_genome_mb`, the genome length used as the denominator for F_ROH. There is no species-independent default, so either give a value or pass `--skip_roh`.

### What is implemented so far

The connected analyses are **genotype QC, LD pruning, PCA, ADMIXTURE, population allele
frequencies, TreeMix/OptM and ROH**.

#### Live progress map

To watch a run on the metro map, start the nf-metro server yourself and point Nextflow's
built-in weblog at it; the pipeline needs no parameter for this:

```bash
nf-metro serve assets/popgenetics_metro_map.mmd --host 127.0.0.1 --port 8080 --token "$TOKEN" --shutdown-after-complete &
nextflow run nf-core/popgenetics ... -with-weblog "http://127.0.0.1:8080/events?token=$TOKEN"
```

### Genotype QC, LD pruning and PCA

The engine for each step was chosen by measurement on a 60k caprine array and is not
interchangeable:

| Step                       | Engine    | Why this one                                                                    |
| -------------------------- | --------- | ------------------------------------------------------------------------------- |
| QC (`--geno/--mind/--maf`) | PLINK 2   | counts match PLINK 1.9 exactly, and PLINK 2 is far faster                       |
| LD pruning                 | PLINK 1.9 | PLINK 2 `--indep-pairwise` returns a **different** prune list on the same input |
| Extract pruned markers     | PLINK 1.9 | keeps the pruned fileset byte-comparable with the PLINK 1.9 chain               |
| PCA                        | PLINK 2   | reproduces PLINK 1.9 `--pca` byte for byte on this data                         |

The three QC thresholds are applied as three separate PLINK calls, in the order `--geno`, then
`--mind`, then `--maf`. This is not an implementation detail. `--geno` drops variants before
`--mind` counts per-sample missingness, so a single combined call keeps a different set of
animals: on the pipeline's own `qc_missing` fixture this order keeps 18 variants and 17 animals,
while the reverse keeps 24 variants and 8 animals from the same input.

Only the final `qc/<dataset>.qc.{bed,bim,fam}` panel is published. The attrition at each
threshold is in `qc/<dataset>.qc_summary.tsv`, one row per stage with the counts and the change
from the stage above, so there is no need to go into the `work/` directory to find out what a
filter did.

| Parameter      | Default | Meaning                                                                                          |
| -------------- | ------- | ------------------------------------------------------------------------------------------------ |
| `--geno`       | `0.1`   | maximum per-variant missingness                                                                  |
| `--mind`       | `0.1`   | maximum per-sample missingness                                                                   |
| `--maf`        | `0.01`  | minimum minor allele frequency                                                                   |
| `--ld_window`  | `50`    | `--indep-pairwise` window, in variants                                                           |
| `--ld_step`    | `5`     | `--indep-pairwise` step, in variants                                                             |
| `--ld_r2`      | `0.2`   | `--indep-pairwise` r2 threshold                                                                  |
| `--pca_n`      | `20`    | number of principal components                                                                   |
| `--pca_approx` | `false` | use PLINK 2's approximate PCA, worth it only on large cohorts (**not yet validated**, see below) |

`--skip_ld_pruning` sends the unpruned QC panel to the PCA. That reproduces a PCA computed on an
unpruned panel, which is a different analysis rather than a shortcut.

#### What a `-profile test` run does and does not prove

The bundled fixture is 200 samples and 220 variants, and it is clean in two ways that matter:
no genotype is missing, and its markers were drawn independently, so the highest pairwise r2
anywhere in it is 0.074. A `-profile test` run therefore removes nothing at any stage, and its
QC panel is byte-identical to the input. That is the expected result, and it is enough to prove
the plumbing, the containers and the PCA, but it is not evidence that any threshold is doing
anything. The thresholds are checked separately, against counts measured outside Nextflow, by
the parameter-propagation tests in
`subworkflows/local/plink_qc_pca/tests/main.nf.test`. Expect your own first run on real data to
look very different from the test run.

Those tests use three further fixtures under `assets/test_data/`, built for the parameters the
bundled fileset cannot reach: `qc_missing` has deliberate blocks of missing calls, so `--geno`
and `--mind` have something to remove, and `chrset_29` and `chrset_scaffold` carry chromosome
29 and a non-numeric contig, so `--chr_set` and `--allow_extra_chr` can be checked.
See `assets/test_data/README.md`.

#### PCA plots

PCA plotting runs automatically after PCA. Choose the PC pairs and k-means K in `params.yml`:

```yaml
pca_n: 20
pcs_plot: "1-2,2-3"
pca_cluster_k: 4
pca_plot_3d: false # Also write 3D PCA plots?
pcs_plot_3d: "1,2,3" # x, y, z PCs when enabled
```

`pca_cluster_k` has no inferred default: select it for your analysis. Each pair must use two
different PCs no higher than `pca_n`. The test profile uses PC1-PC2 and K=4.
`--skip_pca` skips both PCA computation and plotting.

For each pair, `PCA_PLOTTING` creates two PNGs, retaining the `_by_FID` and `_by_cluster`
suffixes. Population colours and legend names use the checked population map's POP column,
matched on FID plus IID. When no map is supplied, the pipeline derives POP from FID.
All samples retained by genotype QC are plotted; the frequency branch's `min_pop_size` filter
does not apply. K-means runs once on the unique PCs selected for enabled 2D and 3D plots, standardized to
unit variance, with seed 42 and 50 initializations. The same assignments appear in all plots.

Set `pca_plot_3d: true` to add two 3D scatter PNGs using the three different PCs in
`pcs_plot_3d`, in x/y/z order. They share POP colours and cluster assignments with the
2D plots. When enabled, the selected 3D PCs also contribute to the shared k-means fit
and scree chart; adding a new PC can therefore change cluster assignments.
3D plotting is off by default, and each selected axis must be no higher than `pca_n`.

The scree PNG shows all unique selected PCs. Percentages use the sum of all supplied
eigenvalues, so they are not necessarily percentages of total genome variance.
PNGs and result TSVs are published in `pca/plots/`; population and cluster colour tables
are published only in `pipeline_info/`. There is no colour-directory parameter and no PDF output.

#### `--pca_approx` is not validated

Every other parameter in the table above is covered by a test that changes its value and checks
that the output changes. `--pca_approx` is not: PLINK 2's approximate PCA is designed for
cohorts of many thousands, and on fixtures of 200 animals or fewer it has nothing to approximate,
so a test on them would prove only that the flag is accepted. Treat it as untested until it has
been compared against the exact algorithm on a cohort of realistic size. The flag is off by
default, so nothing uses it unless you ask for it.

### ADMIXTURE ancestry

| Parameter           | Default | Meaning                                            |
| ------------------- | ------- | -------------------------------------------------- |
| `--admixture_k_min` | `2`     | smallest K in the sweep                            |
| `--admixture_k_max` | `10`    | largest K in the sweep                             |
| `--admixture_cv`    | `5`     | cross-validation folds, ADMIXTURE `--cv`           |
| `--admixture_seed`  | `43`    | random seed, which is also ADMIXTURE's own default |

One ADMIXTURE task runs per K, per dataset, and the tasks are independent, so a sweep fans out
across the cluster instead of running as a serial loop.

**The K range is a parameter, not a fixed range.** The original analysis used 2 to 20; that
was specific to that study. The default here is 2 to 10, and the cost of raising it is steep.
From the recorded run on 7,104 animals and 48,255 variants, single-threaded:

| K   | Runtime   |
| --- | --------- |
| 2   | 17 m 29 s |
| 10  | 5 h 10 m  |
| 20  | 19 h 39 m |

The whole 2 to 20 sweep was **127.8 hours of CPU time**. Peak memory stayed under 1 GB
throughout, so time, not memory, is what a sweep costs. Setting `--admixture_k_max` below
`--admixture_k_min` fails immediately with a message rather than silently producing nothing.

**ADMIXTURE is pinned to one CPU and this is deliberate.** The thread count changes the order of
floating-point reductions, so a multi-threaded run returns different numbers rather than the same
numbers sooner. The pipeline sets `cpus = 1` for this process; if you override it in your own
config, you are changing the analysis. Memory defaults to 8 GB and the time limit to 48 hours,
both overridable in the usual way:

```groovy
process {
    withName: 'ADMIXTURE' {
        time = { 96.h * task.attempt }
    }
}
```

The seed defaults to 43, which is ADMIXTURE's own default, so the recorded analyses and a run of
this pipeline use the same value. The pipeline passes it explicitly, so the result no longer
depends on a tool default that could change.

### Population allele frequencies

`--skip_freq false`, the default, computes allele frequencies per population with PLINK 1.9
`--freq`, writing one `.frq.strat` per dataset with the columns
`CHR SNP CLST A1 A2 MAF MAC NCHROBS`. This is the input the TreeMix branch consumes, and it is
also what the allele-frequency converters for other phylogenetic tools expect.

Four things happen before PLINK is called, and all four are reported in `population_map/`:

1. A population map is resolved, from the samplesheet `popmap` column or from the FID column.
2. It is checked against the `.fam` of the panel it describes. An animal in the `.fam` with no
   population, a duplicated animal, or a population name holding an unsafe character stops the
   run. An animal in the map that is not in the fileset is a warning.
3. Populations below `--min_pop_size` are dropped from the cluster and keep files together, and
   which ones were dropped is written to `*.min_pop_size_report.tsv`.
4. The surviving animals and their populations are handed to PLINK.

A map that fails the check stops the run **after** the report is written, so the reason is always
readable in `population_map/` rather than only in the Nextflow log.

```bash
nextflow run nf-core/popgenetics \
  -profile singularity \
  --input samplesheet.csv \
  --min_pop_size 10 \
  --outdir results
```

PCA, ADMIXTURE and population frequencies follow the same LD-pruning choice: when pruning is
enabled they use the LD-pruned panel; with `--skip_ld_pruning` they use the unpruned post-QC
panel. TreeMix consumes these frequencies and does not require LD pruning. The former
`--freq_panel` and `--admixture_panel` selectors have been removed; use `--skip_ld_pruning`
to reproduce the historical unpruned analyses.

Frequencies use the shared chromosome settings without an analysis-specific chromosome subset.

Two details worth knowing before you read the output:

- **`A1` is the minor allele, and which allele is minor depends on the animals included.** PLINK's
  `--freq` names the less frequent allele `A1`, so the same variant can be reported as
  `A1 = T, MAC = 8` in one run and `A1 = C, MAC = 4` in another that analysed a subset. The
  counts are consistent; the orientation is not. Within a single `.frq.strat` the orientation is
  the same for every population of a variant, which is what the downstream converters rely on.
- **The `.frq.strat` is not compressed.** On a large cohort it is a big text file, around 170 MB
  for 44 populations and 44,000 markers. It is left uncompressed because the TreeMix converter
  reads it directly; compress it yourself if you are keeping it rather than passing it on.

### TreeMix

TreeMix uses the existing population-stratified frequency output. Genotype QC, the shared
LD-pruning choice, population-map validation and `--min_pop_size` are applied upstream and
are not repeated. At least three retained populations are required by the TreeMix validator.

The branch converts frequencies to allele counts, validates the converted input, runs either
an OptM sweep or a supplied migration count, runs final replicates, selects the final run with
the highest likelihood, and plots it. Ties select the lowest replicate number.

```bash
nextflow run . -profile singularity \
    --input samplesheet.csv --outdir results --skip_roh \
    --treemix_m 0 --treemix_reps 2 --treemix_root PopA \
    --treemix_block_size 10 --skip_ld_pruning
```

Omit `--treemix_m` for automatic selection. For an Evanno bootstrap sweep, for example:

```bash
nextflow run . -profile singularity \
    --input samplesheet.csv --outdir results --skip_roh \
    --treemix_m_min 0 --treemix_m_max 5 --treemix_reps 5 \
    --treemix_bootstrap 5 --optm_method Evanno \
    --treemix_root PopA --treemix_block_size 10
```

These commands illustrate parameter syntax; choose the root and block size for your data.
LD pruning is optional: omit `--skip_ld_pruning` to use the pruned frequency panel. Skip the
whole branch with `--skip_treemix`; frequencies must remain enabled when TreeMix is enabled.

| Parameter                            | Default          | Effect                                                                                       |
| ------------------------------------ | ---------------- | -------------------------------------------------------------------------------------------- |
| `--treemix_m`                        | unset            | Fixed migration count, including zero; bypasses sweep and OptM                               |
| `--treemix_m_min`, `--treemix_m_max` | `0`, `5`         | Inclusive sweep range                                                                        |
| `--treemix_reps`                     | `5`              | Final replicate count; also sweep replicates when bootstrap is unset                         |
| `--treemix_bootstrap`                | unset            | Bootstrap sweep replicates per m; final runs never bootstrap                                 |
| `--treemix_seed`                     | `12345`          | Base seed; each run receives a distinct derived seed                                         |
| `--treemix_root`                     | unset            | Root population name, checked against retained populations                                   |
| `--treemix_block_size`               | unset            | TreeMix `-k`; unset leaves the tool default of 1                                             |
| `--treemix_min_animals`              | `1`              | Minimum observed animals per population at each SNP; distinct from population size           |
| `--treemix_keep_missing`             | unset            | Retain missing population counts as `0,0`; validator permits them with a warning             |
| `--optm_method`, `--optm_thresh`     | `linear`, `0.05` | OptM selection settings                                                                      |
| `--treemix_args`                     | unset            | Additional TreeMix flags, e.g. `-global -se`                                                 |
| `--treemix_plotting_funcs`           | unset            | Optional replacement for the plotting functions shipped in the TreeMix image                 |
| `--treemix_drop_positive_llik`       | `false`          | **Legacy, not recommended.** Also drop sweep runs with a positive ln(likelihood) before OptM |

Before OptM, each sweep run is checked on its final `Exiting ln(likelihood)` value only. Runs
where TreeMix did not finish, or that ended with NaN or Inf, are left out with a warning naming
them. A positive ln(likelihood) is a valid TreeMix result (it reports a density likelihood), so
those runs are kept. `--treemix_drop_positive_llik true` restores the filter of the original
analysis, which dropped them and so removed the best fits at high m. Use it only to reproduce that
historical result; it will be removed before the
first nf-core release.

If OptM cannot choose a migration count, the workflow stops with its status message and
suggested actions. Its table and status JSON are published for inspection.

### Runs of homozygosity (ROH)

The local `PLINK_HOMOZYG` module runs independently of PCA and ADMIXTURE. All three
branches can run concurrently once their genotype input is available, subject to executor
resources. ROH receives the shared pruned panel when pruning is enabled, or the unpruned
QC panel with `--skip_ld_pruning`. It does not consume PCA, ADMIXTURE or population-map outputs.

Supply `--roh_genome_mb <Mb>` when ROH is enabled; this sets both the kilobase and megabase
denominators used by the inherited F_ROH scripts. Use `--skip_roh` to disable the branch.
ROH uses the shared chromosome settings; `--roh_args` passes additional PLINK ROH flags.
PLINK's default ROH detection settings apply unless overridden.

Results are published to `<outdir>/roh/<dataset>/`: PLINK `.hom`, `.hom.indiv`, `.hom.summary`
and log; F_ROH tables; metadata; counts and lengths by size bin; and PNG plots. No detected
segments produces empty custom tables and explanatory plots.

The custom calculations are retained from the validated ROH runner. `F_ROH_estimates.csv`
sums segment lengths per FID and divides by one genome length; with a shared FID this is
an aggregate rather than a per-individual breed mean. `F_ROH_per_individual.csv` uses IID
and segments in bins at or above 1 Mb. IID must be unique across the cohort. FID supplies
the breed label, and individuals without binned ROH are omitted from the custom tables;
breed means therefore cover represented individuals. PLINK's own `.hom.indiv` is also available.

### Shared chromosome handling

The public chromosome settings are `chr_set`, `allow_extra_chr` and `chr_include`.

- `chr_set` defines the number of autosomes passed to the PLINK steps.
- `allow_extra_chr` controls acceptance of nonstandard chromosome labels.
- `chr_include` keeps only the listed chromosomes (PLINK `--chr`, for example
  `1-29,X,Y,MT`). It is applied once, during genotype QC.

Because `chr_include` acts in genotype QC, LD pruning, PCA, ADMIXTURE, ROH, frequencies
and TreeMix all use the same chromosome set; there are no per-analysis subsets. Most SNP
arrays carry markers on chromosome 0 or on unplaced contigs, and `chr_include` is the way
to drop them. It cannot be combined with `--skip_genotype_qc`.

### Reproducing a published parameter set

Anything the parameter list does not expose is reachable through `ext.args` in a custom config (see [Custom Tool Arguments](#custom-tool-arguments)), so no module code needs editing. A whole run is reproducible from one parameter file, starting from [`assets/params_public.yml`](../assets/params_public.yml):

```bash
nextflow run nf-core/popgenetics -params-file params.yml -profile singularity
```

Record the pipeline revision with the parameter file: a run that used analysis-specific filters needs the pipeline version it was made with.

## Running the pipeline

The typical command for running the pipeline is as follows:

```bash
nextflow run nf-core/popgenetics --input ./samplesheet.csv --outdir ./results  -profile docker
```

This will launch the pipeline with the `docker` configuration profile. See below for more information about profiles.

Note that the pipeline will create the following files in your working directory:

```bash
work                # Directory containing the nextflow working files
<OUTDIR>            # Finished results in specified location (defined with --outdir)
.nextflow_log       # Log file from Nextflow
# Other nextflow hidden files, eg. history of pipeline runs and old logs.
```

If you wish to repeatedly use the same parameters for multiple runs, rather than specifying each flag in the command, you can specify these in a params file.

Pipeline settings can be provided in a `yaml` or `json` file via `-params-file <file>`.

> [!WARNING]
> Do not use `-c <file>` to specify parameters as this will result in errors. Custom config files specified with `-c` must only be used for [tuning process resource specifications](https://nf-co.re/docs/running/run-pipelines#configuring-pipelines), other infrastructural tweaks (such as output directories), or module arguments (args).

The above pipeline run specified with a params file in yaml format:

```bash
nextflow run nf-core/popgenetics -profile docker -params-file params.yaml
```

with:

```yaml title="params.yaml"
input: './samplesheet.csv'
outdir: './results/'
<...>
```

You can also generate such `YAML`/`JSON` files via [nf-core/launch](https://nf-co.re/launch).

### Running on an HPC cluster

Every analysis in this pipeline is a batch job: there is no interactive step and no step that
needs a GPU. On a Slurm, SGE or LSF cluster, use the institutional profile for your site rather
than hand-writing an executor block, so that the queue names, filesystem paths and container
cache are the ones your site actually supports. The available profiles are listed under
[nf-core/configs](https://github.com/nf-core/configs/tree/master/conf).

On KAUST Ibex the recommended production command is:

```bash
nextflow run nf-core/popgenetics \
  -profile kaust,singularity \
  --input samplesheet.csv \
  --outdir results
```

`-profile kaust` sets the Slurm executor, the queue and the shared Singularity image cache;
`singularity` selects the container engine. Submit the `nextflow` process itself as a small batch
job, or run it inside a long-lived allocation, and let it submit the analysis tasks: the head
process is mostly idle and needs one core, but it must outlive the longest task.

Two details specific to this pipeline:

- **ADMIXTURE is pinned to one CPU** by `conf/modules.config`, because thread count changes the
  floating-point reduction order and therefore the Q, P and CV values. A `withName` selector
  outranks a profile's `withLabel`, so the pin survives `-profile kaust`. If you deliberately
  want more threads, accept that your results will not be numerically comparable with a
  single-threaded run.
- **Do not set `NXF_OFFLINE`** when you want an institutional profile. `nextflow.config` includes
  the nf-core/configs profiles only when `NXF_OFFLINE` is unset, so setting it makes
  `-profile kaust` resolve to nothing, silently and without an error.

Resource requests scale with cohort size rather than with the number of samplesheet rows. The
defaults suit a few thousand animals on a genotyping array; see
[Resource requests](#resource-requests) for how to raise them for a larger cohort.

### Updating the pipeline

When you run the above command, Nextflow automatically pulls the pipeline code from GitHub and stores it as a cached version. When running the pipeline after this, it will always use the cached version if available - even if the pipeline has been updated since. To make sure that you're running the latest version of the pipeline, make sure that you regularly update the cached version of the pipeline:

```bash
nextflow pull nf-core/popgenetics
```

### Reproducibility

It is a good idea to specify the pipeline version when running the pipeline on your data. This ensures that a specific version of the pipeline code and software are used when you run your pipeline. If you keep using the same tag, you'll be running the same version of the pipeline, even if there have been changes to the code since.

First, go to the [nf-core/popgenetics releases page](https://github.com/nf-core/popgenetics/releases) and find the latest pipeline version - numeric only (eg. `1.3.1`). Then specify this when running the pipeline with `-r` (one hyphen) - eg. `-r 1.3.1`. Of course, you can switch to another version by changing the number after the `-r` flag.

This version number will be logged in reports when you run the pipeline, so that you'll know what you used when you look back in the future. For example, at the bottom of the MultiQC reports.

To further assist in reproducibility, you can use share and reuse [parameter files](#running-the-pipeline) to repeat pipeline runs with the same settings without having to write out a command with every single parameter.

> [!TIP]
> If you wish to share such profile (such as upload as supplementary material for academic publications), make sure to NOT include cluster specific paths to files, nor institutional specific profiles.

## Core Nextflow arguments

> [!NOTE]
> These options are part of Nextflow and use a _single_ hyphen (pipeline parameters use a double-hyphen)

### `-profile`

Use this parameter to choose a configuration profile. Profiles can give configuration presets for different compute environments.

Several generic profiles are bundled with the pipeline which instruct the pipeline to use software packaged using different methods (Docker, Singularity, Podman, Shifter, Charliecloud, Apptainer, Conda) - see below.

> [!IMPORTANT]
> We highly recommend the use of Docker or Singularity containers for full pipeline reproducibility, however when this is not possible, Conda is also supported.

The pipeline also dynamically loads configurations from [https://github.com/nf-core/configs](https://github.com/nf-core/configs) when it runs, making multiple config profiles for various institutional clusters available at run time. For more information and to check if your system is supported, please see the [nf-core/configs documentation](https://github.com/nf-core/configs#documentation).

Note that multiple profiles can be loaded, for example: `-profile test,docker` - the order of arguments is important!
They are loaded in sequence, so later profiles can overwrite earlier profiles.

If `-profile` is not specified, the pipeline will run locally and expect all software to be installed and available on the `PATH`. This is _not_ recommended, since it can lead to different results on different machines dependent on the computer environment.

- `test`
  - A profile with a complete configuration for automated testing
  - Includes links to test data so needs no other parameters
- `docker`
  - A generic configuration profile to be used with [Docker](https://docker.com/)
- `singularity`
  - A generic configuration profile to be used with [Singularity](https://sylabs.io/docs/)
- `podman`
  - A generic configuration profile to be used with [Podman](https://podman.io/)
- `shifter`
  - A generic configuration profile to be used with [Shifter](https://nersc.gitlab.io/development/shifter/how-to-use/)
- `charliecloud`
  - A generic configuration profile to be used with [Charliecloud](https://charliecloud.io/)
- `apptainer`
  - A generic configuration profile to be used with [Apptainer](https://apptainer.org/)
- `wave`
  - A generic configuration profile to enable [Wave](https://seqera.io/wave/) containers. Use together with one of the above (requires Nextflow `24.03.0-edge` or later).
- `conda`
  - A generic configuration profile to be used with [Conda](https://conda.io/docs/). Please only use Conda as a last resort i.e. when it's not possible to run the pipeline with Docker, Singularity, Podman, Shifter, Charliecloud, or Apptainer.

### `-resume`

Specify this when restarting a pipeline. Nextflow will use cached results from any pipeline steps where the inputs are the same, continuing from where it got to previously. For input to be considered the same, not only the names must be identical but the files' contents as well. For more info about this parameter, see [this blog post](https://www.nextflow.io/blog/2019/demystifying-nextflow-resume.html).

You can also supply a run name to resume a specific run: `-resume [run-name]`. Use the `nextflow log` command to show previous run names.

### `-c`

Specify the path to a specific config file (this is a core Nextflow command). See the [nf-core website documentation](https://nf-co.re/usage/configuration) for more information.

## Custom configuration

### Resource requests

Whilst the default requirements set within the pipeline will hopefully work for most people and with most input data, you may find that you want to customise the compute resources that the pipeline requests. Each step in the pipeline has a default set of requirements for number of CPUs, memory and time. For most of the pipeline steps, if the job exits with any of the error codes specified [here](https://github.com/nf-core/rnaseq/blob/4c27ef5610c87db00c3c5a3eed10b1d161abf575/conf/base.config#L18) it will automatically be resubmitted with higher resources request (2 x original, then 3 x original). If it still fails after the third attempt then the pipeline execution is stopped.

To change the resource requests, please see the [max resources](https://nf-co.re/docs/running/configuration/nextflow-for-your-system#set-max-resources) and [customise process resources](https://nf-co.re/docs/running/configuration/nextflow-for-your-system#customize-process-resources) section of the nf-core website.

### Custom Containers

In some cases, you may wish to change the container or conda environment used by a pipeline steps for a particular tool. By default, nf-core pipelines use containers and software from the [biocontainers](https://biocontainers.pro/) or [bioconda](https://bioconda.github.io/) projects. However, in some cases the pipeline specified version maybe out of date.

To use a different container from the default container or conda environment specified in a pipeline, please see the [updating tool versions](https://nf-co.re/docs/running/configuration/nextflow-for-your-system#update-tool-versions) section of the nf-core website.

### Custom Tool Arguments

A pipeline might not always support every possible argument or option of a particular tool used in pipeline. Fortunately, nf-core pipelines provide some freedom to users to insert additional parameters that the pipeline does not include by default.

To learn how to provide additional arguments to a particular tool of the pipeline, please see the [customising tool arguments](https://nf-co.re/docs/running/configuration/nextflow-for-your-system#modifying-tool-arguments) section of the nf-core website.

### nf-core/configs

In most cases, you will only need to create a custom config as a one-off but if you and others within your organisation are likely to be running nf-core pipelines regularly and need to use the same settings regularly it may be a good idea to request that your custom config file is uploaded to the `nf-core/configs` git repository. Before you do this please can you test that the config file works with your pipeline of choice using the `-c` parameter. You can then create a pull request to the `nf-core/configs` repository with the addition of your config file, associated documentation file (see examples in [`nf-core/configs/docs`](https://github.com/nf-core/configs/tree/master/docs)), and amending [`nfcore_custom.config`](https://github.com/nf-core/configs/blob/master/nfcore_custom.config) to include your custom profile.

See the main [Nextflow documentation](https://www.nextflow.io/docs/latest/config.html) for more information about creating your own configuration files.

If you have any questions or issues please send us a message on [Slack](https://nf-co.re/join/slack) on the [`#configs` channel](https://nfcore.slack.com/channels/configs).

## Running the tests

This section is for developers of the pipeline. It is about the `nf-test` suite, which runs on
tiny built-in fixtures and proves that the wiring is correct. It is not about analysing data: an
analysis run is the `nextflow run` command above, on a real samplesheet, under an institutional
profile.

A single test or a single file, which is what to use while changing one thing:

```bash
nf-test test modules/local/collect_cv --profile test,singularity
nf-test test subworkflows/local/admixture_ancestry --profile test,singularity
nf-test test tests/default.nf.test --profile test,singularity
```

> [!WARNING]
> `--profile` on the nf-test command line **replaces** the `profile` set in `nf-test.config`, it
> does not add to it. Passing `--profile singularity` alone drops the `test` profile, so
> `conf/test.config` is never loaded and the run fails on a missing `--input`. Always pass
> `test,singularity` together.

Most of a test's cost is start-up rather than work: a test that executes no task at all still
costs about 34 s on a shared login node, roughly 16 s of nf-test plus 18 s of Nextflow launch.
The cost is therefore per test, not per unit of work, which is why `-resume` does not help.

**Run the tests on a compute node**, not on a login or submit host: on a shared submit host a
test took about six times as long as on a compute node. `nf-test test --shard <i>/<n>` splits the
suite across jobs; run each shard in its own copy of the working tree, because nf-test writes
temporary files into the project directory. A sharded run verifies snapshots but cannot create
them, so create a new snapshot with an unsharded run first.

### Before opening a pull request

```bash
nextflow lint .                      # Nextflow strict syntax
nf-core pipelines schema lint        # nextflow_schema.json against nextflow.config
nf-core pipelines lint               # nf-core community standards
pre-commit run --all-files
```

Run the full suite last, after linting and after any `meta.yml` or patch regeneration, so that
what passed is what will be committed.

## Running in the background

Nextflow handles job submissions and supervises the running jobs. The Nextflow process must run until the pipeline is finished.

The Nextflow `-bg` flag launches Nextflow in the background, detached from your terminal so that the workflow does not stop if you log out of your session. The logs are saved to a file.

Alternatively, you can use `screen` / `tmux` or similar tool to create a detached session which you can log back into at a later time.
Some HPC setups also allow you to run nextflow within a cluster job submitted your job scheduler (from where it submits more jobs).

## Nextflow memory requirements

In some cases, the Nextflow Java virtual machines can start to request a large amount of memory.
We recommend adding the following line to your environment to limit this (typically in `~/.bashrc` or `~./bash_profile`):

```bash
NXF_OPTS='-Xms1g -Xmx4g'
```

## Parameter reference

`params_public.yml` is an unfilled template. It contains no selected analysis settings,
thresholds, chromosome sets, genome lengths, paths, or seeds. Parameter values are supplied
by the user. Input-file instructions are in [the pipeline usage documentation](#samplesheet-input).

### Requirement labels

| Label           | Meaning                                                                  |
| --------------- | ------------------------------------------------------------------------ |
| **REQUIRED**    | A valid value is needed for every run.                                   |
| **CONDITIONAL** | A valid value is needed when the named analysis or mode is enabled.      |
| **OPTIONAL**    | An additional setting or an override of existing pipeline/tool behavior. |

Labels are YAML comments; they do not change pipeline behavior. Required values may come
from the parameter file, command line, or configuration. Some conditional parameters have
pipeline defaults when omitted; `pca_cluster_k` has no default selection.

An empty YAML field is parsed as `null`. It is different from an omitted field and can
override a configured default. The blank template is not a ready-to-run parameter file.
Unused optional fields can be omitted; a retained field must have a value accepted by its
parameter definition. An explicit `null` is accepted only for parameters supporting an unset value.

### Required-parameter convention

The published nf-core/rnaseq pipeline declares unconditional requirements in a JSON Schema
`required` list and describes conditional requirements in parameter help text.
[Source: nf-core/rnaseq parameter schema](https://github.com/nf-core/rnaseq/blob/master/nextflow_schema.json).

popgenetics already declares `input` and `outdir` as required in `nextflow_schema.json`.
The public template adds visible **REQUIRED**, **CONDITIONAL**, and **OPTIONAL** comment
labels. Conditional requirements are described below and checked by the relevant workflow
where implemented. The labels describe requirements; they do not add new validation rules.

### Analysis selection

The `skip_` switches accept booleans: `true` skips the step and `false` enables it.

| Parameter            | Meaning                                                                                                                                                                                                                                              |
| -------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `skip_genotype_qc`   | Skip variant-missingness, sample-missingness and allele-frequency QC filters.                                                                                                                                                                        |
| `skip_ld_pruning`    | Skip LD pruning; downstream analyses receive the unpruned QC panel.                                                                                                                                                                                  |
| `skip_pca`           | Skip PCA computation and all PCA plotting.                                                                                                                                                                                                           |
| `skip_admixture`     | Skip ADMIXTURE ancestry estimation.                                                                                                                                                                                                                  |
| `skip_freq`          | Skip population-stratified allele frequencies.                                                                                                                                                                                                       |
| `skip_roh`           | Skip runs-of-homozygosity detection and summaries.                                                                                                                                                                                                   |
| `skip_treemix`       | Skip TreeMix and OptM.                                                                                                                                                                                                                               |
| `skip_report`        | Skip the scientific report (`report/<dataset>/`).                                                                                                                                                                                                    |
| `qc_metrics`         | Default `true`. Missingness and allele frequencies of the input (`qc/metrics/`), with or without genotype QC; with `skip_genotype_qc` the report shows them as descriptive distributions with no thresholds.                                         |
| `report_validation`  | `lenient` (default): a missing required output or failed consistency check is flagged at the top of the report and in the run log. `strict`: the report is still written, then the report task fails and names the affected sections.                |
| `report_admixture_k` | Extra ADMIXTURE K values drawn in the report, e.g. `'3,5'`. The K with the lowest cross-validation error is always drawn (a tie goes to the smaller K). Each K must lie in `admixture_k_min..admixture_k_max`; otherwise the run stops at the start. |

TreeMix requires the frequency branch. `skip_freq` cannot be enabled while TreeMix is enabled.
Analysis selection applies to the run.

### Input and output

| Parameter | Requirement | Meaning                                                                               |
| --------- | ----------- | ------------------------------------------------------------------------------------- |
| `input`   | Required    | Samplesheet CSV path. Its structure is documented in the existing input instructions. |
| `outdir`  | Required    | Directory receiving the published results.                                            |

### Chromosome handling

| Parameter         | Meaning                                                                                                                                      |
| ----------------- | -------------------------------------------------------------------------------------------------------------------------------------------- |
| `chr_set`         | Number of autosomes passed to PLINK's `--chr-set`; it is not a total chromosome count. Unset uses PLINK's human chromosome convention.       |
| `allow_extra_chr` | Boolean controlling whether nonstandard chromosome labels are accepted.                                                                      |
| `chr_include`     | Chromosomes to keep, passed to PLINK `--chr` in genotype QC (for example `1-29,X,Y,MT`). Unset keeps every chromosome. Requires genotype QC. |

`chr_set` and `allow_extra_chr` are passed to every PLINK step. `chr_include` is applied
once, in genotype QC, and every later analysis inherits its chromosome set.

### Genotype QC and LD pruning

QC runs variant missingness, sample missingness, then minor allele frequency, in that order.

| Parameter   | Meaning                                            |
| ----------- | -------------------------------------------------- |
| `geno`      | Maximum missing-call fraction per variant.         |
| `mind`      | Maximum missing-call fraction per sample.          |
| `maf`       | Minimum minor allele frequency retained.           |
| `ld_window` | LD-pruning window size in variants.                |
| `ld_step`   | Number of variants advanced between LD windows.    |
| `ld_r2`     | Squared-correlation threshold used for LD pruning. |

QC thresholds are relevant when QC is enabled; LD settings are relevant when pruning is enabled.

### PCA and plotting

| Parameter       | Meaning                                                                                                            |
| --------------- | ------------------------------------------------------------------------------------------------------------------ |
| `pca_n`         | Number of principal components computed.                                                                           |
| `pca_approx`    | Boolean selecting approximate rather than exact PCA.                                                               |
| `pcs_plot`      | Comma-separated PC pairs, each two PC numbers joined by a hyphen, for example `1-2,2-3`.                           |
| `pca_cluster_k` | User-selected number of k-means clusters; required when PCA is enabled.                                            |
| `pca_plot_3d`   | Boolean; also write 3D PNGs.                                                                                       |
| `pcs_plot_3d`   | Three different PC numbers in x/y/z order, comma-separated (for example `1,2,3`), used when `pca_plot_3d` is true. |

Selected PC numbers must be positive, available in `pca_n`, and different within a pair or
3D triple. K-means uses the unique PCs selected for enabled plots after standardization.
The same cluster assignments and colour mappings are shared across those plots.
POP names come from the checked population map. Percentages use the supplied eigenvalue sum.
Images are PNG only; colour tables are published in `pipeline_info/`.

### ADMIXTURE

| Parameter         | Meaning                                                      |
| ----------------- | ------------------------------------------------------------ |
| `admixture_k_min` | First ancestral-cluster count tested.                        |
| `admixture_k_max` | Last ancestral-cluster count tested; the range is inclusive. |
| `admixture_cv`    | Number of cross-validation folds.                            |
| `admixture_seed`  | Random seed for the ADMIXTURE runs.                          |

The minimum K cannot exceed the maximum K. These settings apply when ADMIXTURE is enabled.

### Populations and ROH

| Parameter             | Meaning                                                                                                     |
| --------------------- | ----------------------------------------------------------------------------------------------------------- |
| `min_pop_size`        | Minimum samples per population retained for frequencies and TreeMix; does not filter PCA, ADMIXTURE or ROH. |
| `allow_duplicate_iid` | Boolean allowing the same IID under different FIDs; matching still uses FID plus IID.                       |
| `roh_genome_mb`       | Genome length in megabases used as the F_ROH denominator; required when ROH is enabled.                     |
| `roh_args`            | Optional string of additional PLINK ROH-detection arguments.                                                |

The current run-level validation checks `min_pop_size` even when frequencies are disabled.
An active empty value for this field does not inherit its configured default.

### TreeMix and OptM

| Parameter                    | Meaning                                                                                                     |
| ---------------------------- | ----------------------------------------------------------------------------------------------------------- |
| `treemix_m`                  | Fixed number of migration edges. When set, skips the migration-count sweep and OptM.                        |
| `treemix_m_min`              | First migration-edge count in the sweep.                                                                    |
| `treemix_m_max`              | Last migration-edge count in the inclusive sweep.                                                           |
| `treemix_reps`               | Replicate runs at the final migration count; also controls sweep replicates without bootstrap mode.         |
| `treemix_block_size`         | SNPs per TreeMix block.                                                                                     |
| `treemix_seed`               | Base random seed.                                                                                           |
| `treemix_root`               | Root population name, matching a population retained in TreeMix input.                                      |
| `treemix_bootstrap`          | Number of bootstrapped sweep replicates when set; final runs do not bootstrap.                              |
| `treemix_min_animals`        | Minimum genotyped samples per population at a marker for marker filtering.                                  |
| `treemix_keep_missing`       | Boolean retaining markers with missing population counts instead of applying that marker filter.            |
| `optm_method`                | OptM migration-count selection method.                                                                      |
| `optm_thresh`                | Threshold passed to OptM.                                                                                   |
| `treemix_drop_positive_llik` | Legacy, not recommended: also leave sweep runs with a positive ln(likelihood) out of OptM. Default `false`. |

The sweep needs a migration-count range when `treemix_m` is unset. Its minimum cannot exceed
its maximum. OptM settings apply only to the sweep; bootstrap sweep replicates and final
replicates are different settings.

### MultiQC report title

The MultiQC title is the subset name from the samplesheet's `dataset` column.
For a samplesheet with several datasets, the report title lists their names in sorted order.
The public parameter template has no email or manual report-title fields.
