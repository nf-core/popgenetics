<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/nf-core-popgenetics_logo_dark.png">
    <img alt="nf-core/popgenetics" src="docs/images/nf-core-popgenetics_logo_light.png">
  </picture>
</h1>

[![Open in GitHub Codespaces](https://img.shields.io/badge/Open_In_GitHub_Codespaces-black?labelColor=grey&logo=github)](https://github.com/codespaces/new/nf-core/popgenetics)
[![GitHub Actions CI Status](https://github.com/nf-core/popgenetics/actions/workflows/nf-test.yml/badge.svg)](https://github.com/nf-core/popgenetics/actions/workflows/nf-test.yml)
[![GitHub Actions Linting Status](https://github.com/nf-core/popgenetics/actions/workflows/linting.yml/badge.svg)](https://github.com/nf-core/popgenetics/actions/workflows/linting.yml)[![AWS CI](https://img.shields.io/badge/CI%20tests-full%20size-FF9900?labelColor=000000&logo=Amazon%20AWS)](https://nf-co.re/popgenetics/results)[![Cite with Zenodo](http://img.shields.io/badge/DOI-10.5281/zenodo.XXXXXXX-1073c8?labelColor=000000)](https://doi.org/10.5281/zenodo.XXXXXXX)
[![nf-test](https://img.shields.io/badge/unit_tests-nf--test-337ab7.svg)](https://www.nf-test.com)

[![Nextflow](https://img.shields.io/badge/version-%E2%89%A525.10.4-green?style=flat&logo=nextflow&logoColor=white&color=%230DC09D&link=https%3A%2F%2Fnextflow.io)](https://www.nextflow.io/)
[![nf-core template version](https://img.shields.io/badge/nf--core_template-4.2.2-green?style=flat&logo=nfcore&logoColor=white&color=%2324B064&link=https%3A%2F%2Fnf-co.re)](https://github.com/nf-core/tools/releases/tag/4.2.2)
[![run with conda](http://img.shields.io/badge/run%20with-conda-3EB049?labelColor=000000&logo=anaconda)](https://docs.conda.io/en/latest/)
[![run with docker](https://img.shields.io/badge/run%20with-docker-0db7ed?labelColor=000000&logo=docker)](https://www.docker.com/)
[![run with singularity](https://img.shields.io/badge/run%20with-singularity-1d355c.svg?labelColor=000000)](https://sylabs.io/docs/)
[![Launch on Seqera Platform](https://img.shields.io/badge/Launch%20%F0%9F%9A%80-Seqera%20Platform-%234256e7)](https://cloud.seqera.io/launch?pipeline=https://github.com/nf-core/popgenetics)

[![Get help on Slack](http://img.shields.io/badge/slack-nf--core%20%23popgenetics-4A154B?labelColor=000000&logo=slack)](https://nfcore.slack.com/channels/popgenetics)[![Follow on Bluesky](https://img.shields.io/badge/bluesky-%40nf__core-1185fe?labelColor=000000&logo=bluesky)](https://bsky.app/profile/nf-co.re)[![Follow on Mastodon](https://img.shields.io/badge/mastodon-nf__core-6364ff?labelColor=FFFFFF&logo=mastodon)](https://mstdn.science/@nf_core)[![Watch on YouTube](http://img.shields.io/badge/youtube-nf--core-FF0000?labelColor=000000&logo=youtube)](https://www.youtube.com/c/nf-core)

## Introduction

**nf-core/popgenetics** analyses PLINK genotype datasets using genotype QC, optional LD
pruning, PCA, ADMIXTURE, population allele frequencies, TreeMix/OptM and runs of
homozygosity (ROH). Input is a samplesheet pointing to matching BED/BIM/FAM files.

<!-- TODO nf-core:
   Complete this sentence with a 2-3 sentence summary of what types of data the pipeline ingests, a brief overview of the
   major pipeline sections and the types of output it produces. You're giving an overview to someone new
   to nf-core here, in 15-20 seconds. For an example, see https://github.com/nf-core/rnaseq/blob/master/README.md#introduction
-->

<p align="center">
    <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/images/popgenetics_metro_map_dark.svg">
        <img alt="nf-core/popgenetics workflow" src="docs/images/popgenetics_metro_map_light.svg">
    </picture>
</p>

## Usage

> [!NOTE]
> If you are new to Nextflow and nf-core, please refer to [this page](https://nf-co.re/docs/get_started/environment_setup/overview) on how to set-up Nextflow. Make sure to [test your setup](https://nf-co.re/docs/get_started/run-your-first-pipeline) with `-profile test` before running the workflow on actual data.

<!-- TODO nf-core: Describe the minimum required steps to execute the pipeline, e.g. how to prepare samplesheets.
     Explain what rows and columns represent. For instance (please edit as appropriate):

First, prepare a samplesheet with your input data that looks as follows:

`samplesheet.csv`:

```csv
sample,fastq_1,fastq_2
CONTROL_REP1,AEG588A1_S1_L002_R1_001.fastq.gz,AEG588A1_S1_L002_R2_001.fastq.gz
```

Each row represents a fastq file (single-end) or a pair of fastq files (paired end).

-->

### Public parameter file

Copy [assets/params_public.yml](assets/params_public.yml) to `params.yml`. Fill in
`input` (samplesheet CSV) and `outdir` (results directory). Every optional parameter
has a short explanation and a commented default; leave it commented to inherit
the default, or uncomment it and set your value. Set `roh_genome_mb` for your species,
or set `skip_roh: true`.

| Parameter group                       | Purpose                                                                               |
| ------------------------------------- | ------------------------------------------------------------------------------------- |
| `chr_*`, `allow_extra_chr`            | Chromosome coding and included chromosomes.                                           |
| `geno`, `mind`, `maf`                 | Variant/sample missingness and minimum allele frequency.                              |
| `ld_*`, `skip_ld_pruning`             | LD pruning; selects pruned or unpruned input for downstream analyses.                 |
| `pca_*`, `admixture_*`                | Components, ancestry-cluster range, cross-validation and seed.                        |
| `min_pop_size`, `allow_duplicate_iid` | Population checking/filtering for frequencies and TreeMix.                            |
| `roh_genome_mb`, `roh_args`           | F_ROH genome denominator and optional ROH detection flags.                            |
| `treemix_*`, `optm_*`                 | Migration counts, replicates, missing-data handling and model selection.              |
| `skip_*`                              | Disable an analysis with `true`; skipping frequencies also requires skipping TreeMix. |

From a local pipeline checkout:

```bash
cp assets/params_public.yml params.yml
# Edit params.yml before running; fill paths and choose ROH genome length or skip ROH.
nextflow run . -params-file params.yml -profile singularity
```

Input is one PLINK cohort per samplesheet row (`dataset,bed,bim,fam,popmap`),
with the population-map column optional.
See the [usage guide](docs/usage.md) for further details.

Alternatively, you can pass parameters on the command line:

<!-- TODO nf-core: update the following command to include all required parameters for a minimal example -->

```bash
nextflow run nf-core/popgenetics \
   -profile <docker/singularity/.../institute> \
   --input samplesheet.csv \
   --outdir <OUTDIR> \
   --skip_roh
```

> [!WARNING]
> Please provide pipeline parameters via the CLI or Nextflow `-params-file` option. Custom config files including those provided by the `-c` Nextflow option can be used to provide any configuration _**except for parameters**_; see [docs](https://nf-co.re/docs/running/run-pipelines#using-parameter-files).

For more details and further functionality, please refer to the [usage documentation](https://nf-co.re/popgenetics/usage) and the [parameter documentation](https://nf-co.re/popgenetics/parameters).

## Pipeline output

To see the results of an example test run with a full size dataset refer to the [results](https://nf-co.re/popgenetics/results) tab on the nf-core website pipeline page.
For more details about the output files and reports, please refer to the
[output documentation](https://nf-co.re/popgenetics/output).

## Credits

nf-core/popgenetics was originally written by Mashael Alghuraybi ([@malghuraybi](https://github.com/malghuraybi)), Norah Alharbi ([@NouraMalharbi](https://github.com/NouraMalharbi)), Othman Aljurayyad ([@Othmanaljurayyad](https://github.com/Othmanaljurayyad)) and Areej Almuhayya ([@AlmuhayyaA](https://github.com/AlmuhayyaA)).

We thank the following people for their extensive assistance in the development of this pipeline:

<!-- TODO nf-core: If applicable, make list of people who have also contributed -->

## Contributions and Support

If you would like to contribute to this pipeline, please see the [contributing guidelines](docs/CONTRIBUTING.md).

For further information or help, don't hesitate to get in touch on the [Slack `#popgenetics` channel](https://nfcore.slack.com/channels/popgenetics) (you can join with [this invite](https://nf-co.re/join/slack)).

## Citations

<!-- TODO nf-core: Add citation for pipeline after first release. Uncomment lines below and update Zenodo doi and badge at the top of this file. -->
<!-- If you use nf-core/popgenetics for your analysis, please cite it using the following doi: [10.5281/zenodo.XXXXXX](https://doi.org/10.5281/zenodo.XXXXXX) -->

<!-- TODO nf-core: Add bibliography of tools and data used in your pipeline -->

An extensive list of references for the tools used by the pipeline can be found in the [`CITATIONS.md`](CITATIONS.md) file.

You can cite the `nf-core` publication as follows:

> **The nf-core framework for community-curated bioinformatics pipelines.**
>
> Philip Ewels, Alexander Peltzer, Sven Fillinger, Harshil Patel, Johannes Alneberg, Andreas Wilm, Maxime Ulysse Garcia, Paolo Di Tommaso & Sven Nahnsen.
>
> _Nat Biotechnol._ 2020 Feb 13. doi: [10.1038/s41587-020-0439-x](https://dx.doi.org/10.1038/s41587-020-0439-x).
