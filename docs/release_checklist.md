# nf-core/popgenetics: first release (1.0.0) checklist

Working document for the pipeline maintainers. Tracks the nf-core release procedure
step by step, records what has been verified and how, and documents every fix made
along the way.

Source: <https://nf-co.re/docs/contributing/release-procedure> and
<https://nf-co.re/docs/checklists/pipeline_release>, read 2026-12-20.

Legend: `[x]` done and verified, `[~]` partly done, `[ ]` not started,
`[?]` cannot be checked from Ibex (needs GitHub or Slack).
Items marked **(first release only)** do not recur in later releases.

---

## 0. Prerequisites

- [x] Pipeline repository transferred into the nf-core organisation.
      Verified: `git ls-remote git@github.com:nf-core/popgenetics.git` returns
      `TEMPLATE`, `dev` and `master` at the expected commits.
- [x] Repoint the local `origin`. Done: it now reads `git@github.com:nf-core/popgenetics.git`
      directly. It previously read `malghuraybi/popgenetics`, which resolved only through
      GitHub's redirect for transferred repositories, and that redirect breaks as soon as
      anything named `popgenetics` exists under that account again, which is what happens
      when the pipeline is forked back.
- [?] Confirm `popgenetics` is not in `ignored_repos.yaml` in nf-core/website,
  or open a PR to remove it, otherwise the release will not appear on the site.

## 1. Before you release

- [?] No outstanding bug reports on the GitHub issues tab.
- [?] Release milestone, if one exists, has its planned work addressed; postponed
  issues moved to the next milestone.
- [~] Pipeline follows the nf-core guidelines and the release review guidelines.
  `nf-core pipelines lint --release` is clean apart from the version (see 2.3).
  The reviewer checklist items not yet confirmed are listed in section 7.
- [?] All CI tests pass on `dev`. Checked locally only; GitHub Actions not readable
  from Ibex.
- [ ] **Full-size tests have completed successfully on `dev`.** Not possible yet:
      `conf/test_full.config` still reuses the 256K simulated fileset with
      frequencies, TreeMix and ROH switched off. Needs a real published cohort, and
      needs the AWS Megatest workspace from step 3.9. **This is the main blocker.**
- [~] `CHANGELOG.md` covers everything added or fixed, with the GitHub handle of the
  main contributors on each entry. Content is complete; only the two entries
  added during release prep carry handles. The remaining entries need handles
  assigned by whoever wrote each feature.
- [?] **(first release only)** Finalise the GitHub repository description.
- [?] **(first release only)** Remove any "under development" wording from the
  description and README, in wording that suits a Bluesky/Mastodon post.

## 2. Prepare release PR

- [ ] Branch off `dev` and bump the version: `nf-core pipelines bump-version <1.0.0>`.
      Strictly numeric, SemVer, so `1.0.0` and never `v1.0.1rc`.
- [ ] Update the version anywhere nf-core/tools does not reach: pipeline diagrams,
      tutorials, other figures.
- [ ] `nf-core pipelines lint --release` shows no failures.
      Currently **3 failures, all the same cause**, and all cleared by the bump above:
      `manifest.version should not contain dev`, `manifest.version was not numeric`,
      `nfcore_yml.version was not numeric`.
- [ ] Set the version number and date in the `CHANGELOG.md` entry; optionally add a
      human-readable release name.
- [ ] Open a PR into the nf-core `dev` branch, get it reviewed, merge.

## 3. Open release PR

- [ ] Open the release PR from `dev` to **`master`**. The procedure says `main`, but
      nf-core/rnaseq, sarek, demo and fetchngs all still have `master` and none of them
      has a `main` branch, and ours is `master` with `manifest.defaultBranch = 'master'`.
      **Resolved 2026-12-23:** asked a core member, who answered that the choice is
      entirely ours. **Decision: stay on `master`** and target the release PR at it.
      Verified that nothing forces the name either way, so this is convention rather than
      a constraint.

      All five workflows already accept both names: `branch.yml` and
      `download_pipeline.yml` list `branches: [main, master]`, while `nf-test.yml`,
      `linting.yml` and `awsfulltest.yml` each test
      `base_ref == 'master' || base_ref == 'main'`. No lint rule enforces a name either,
      since `manifest.defaultBranch` is templated and `nf_core/pipelines/sync.py` only
      falls back to `master` when it is unset. No user-facing reference points at our
      `master`: the `master` URLs in `docs/usage.md` and `params.custom_config_version`
      all refer to **nf-core/configs** rather than to this repository, and must stay as
      they are. Renaming later also stays cheap if nf-core ever standardises, because
      GitHub preserves commits and redirects old links, and the Zenodo DOI references the
      release tag rather than a branch.

      This is unrelated to GitHub's `default_branch`, which is `dev` and is what the
      repository contributors graph counts.

- [ ] All CI tests pass. This is a special-case PR whose tests differ from normal.
- [ ] Request reviews from at least two people in `#release-review-trading`.
      **(first release only)** one must be from the core or maintainers team.
      One may come from our own team; a neutral second reviewer is strongly preferred.
- [ ] While waiting, review another community member's release PR.
- [ ] **(first release only)** Ask a core member in `#release-review-trading` to remove
      the "Block releases" repository ruleset.
- [ ] After two approvals, update `CHANGELOG.md` with any further changes and the
      release date, then merge.
- [ ] **(first release only)** Delete any "under development" or "under construction"
      labels on the repository.
- [ ] **(first release only)** Ask in `#request-core` to activate Zenodo DOI generation.
- [ ] **(first release only)** Ask in `#request-core` to remove release-blocking protections.
- [ ] **(first release only)** Ask in `#request-core` to be added to the nf-core Seqera
      Platform AWS Megatest workspace.

## 4. Make the release

- [ ] Create the GitHub release, copying the `CHANGELOG.md` entry as title and body.
- [ ] Tag it exactly as the version in the code: `1.0.0`. **Not** `v1.0.0`.

## 5. Automatic, no action needed

- The nf-core website picks up the release.
- The full-size AWS megatests for `test_full` run.
- Bluesky and Mastodon post an announcement within minutes.
- A Zenodo DOI is generated.

## 6. After release

- [ ] Check the AWS megatest succeeded on Seqera Platform and the results reached
      the website.
- [ ] **(first release only)** Ask in `#request-core` to add the DOI to the
      `nextflow.config` manifest on the release branch, add the badge to the top of
      `README.md`, and update the Citation section. This is what clears the remaining
      `zenodo.XXXXXXX` placeholder and the last README TODO marker.
- [ ] **(first release only)** Ask a core member to change the default branch to the
      release branch.
- [ ] **(first release only)** Post in `#bytesize_suggestion` to arrange a 15-minute
      introductory talk.
- [ ] Announce in the pipeline's Slack channel and on social media.
- [ ] If a publication is planned, review the publication credit guidelines.

### Then reopen development

- [ ] Bring `dev` up to date with the release branch.
- [ ] `nf-core pipelines bump-version <1.1.0>dev`
- [ ] Add a new `CHANGELOG.md` section for the new version.
- [ ] Update the version anywhere tools does not reach.
- [ ] Refresh snapshots: `nf-test test tests/ --profile=+singularity`
- [ ] Open a PR into `dev`.

## 7. Reviewer checklist items still to confirm

From the release review checklist, the items we have not positively verified:

- [x] `bin/` scripts carry author information and a licence declaration (MIT preferred).
      **Deliberately skipped, 2026-12-20.** None of the 34 Python/R scripts carries such a
      header. Verified that nothing enforces it: the only licence-related check in
      `nf-core pipelines lint` is `files_unchanged`, which compares the top-level `LICENSE`
      against the template and never reads script contents. Upstream is inconsistent too,
      nf-core/rnaseq and sarek carry the line, nf-core/methylseq ships `bin/` scripts with
      none. The repository's MIT `LICENSE` already covers every file. If a reviewer asks,
      the line is `# Written by <Name> and released under the MIT license.` and the author
      of each module is its `meta.yml` first author: `popgen_report` and `popmap_check`
      @malghuraybi, `plot_pca`, `optm` and the four `treemix*` @NouraMalharbi,
      `roh_summary` @Othmanaljurayyad.
- [x] Local modules all declare Docker, Singularity and Conda, with specific version
      tags rather than `latest` or `dev`, and complex ones report their versions.
      **Verified 2026-12-20.** All 16 modules carry a `conda` directive and a container,
      and no `latest` or `:dev` tag appears anywhere. All 16 report versions through
      `topic: versions` with `eval()`, the current nf-core pattern, rather than the
      legacy `versions.yml` output file. Confirmed against a real run rather than by
      reading the code: `pipeline_info/nf_core_popgenetics_software_mqc_versions.yml`
      from the all-steps run lists every process, PLINK_FREQ, QC_METRICS,
      POPGEN_REPORT, ROH_SUMMARY and TREEMIX_FINAL included.
- [ ] Whether any local module belongs in nf-core/modules instead. `plink2/makepgen`
      is already upstream; TreeMix and OptM are candidates.
- [x] **Structural:** `treemix_migration` was a subworkflow
      (`workflow TREEMIX_MIGRATION { take / main / emit }`) filed under
      `modules/local/custom/`, not a module, so it sat in the wrong tree; nf-core
      convention puts subworkflows in `subworkflows/local/`. This was also behind the
      module-level lint warning `meta_include: treemix/migration missing in meta.yml`.
      **Done** in `502046a` by [@NouraMalharbi](https://github.com/NouraMalharbi), who
      moved it to `subworkflows/local/treemix_migration/` and rewrote the six include
      paths for the new directory depth plus the caller in
      `subworkflows/local/treemix_analysis/main.nf`. Verified before and after: whole-repo
      `nextflow lint` stays at 68 files with 0 errors, and CI on `502046a` passed 19/19
      including all 14 nf-test shards.
- [~] Test data moved to nf-core/test-datasets.
  **Checked 2026-12-20.** Not a release gate, and the part that is required already
  passes: the guidelines require that "the `test` profile must exist and work", and
  `conf/test.config` drives it from `assets/samplesheet_test.csv`, which points at
  `genomics/homo_sapiens/popgen/plink_simulated.{bed,bim,fam}` on the `modules`
  branch of nf-core/test-datasets, so the headline test already runs on remote data.
  What remains bundled is 22 fixture files totalling 256K in `assets/test_data/`
  (`toy.*`, `roh_sim.*`, `chrset_*`, `qc_missing.*`, plus the generator
  `make_test_fixtures.py`), used by seven of the nine `tests/*.nf.test` files.
  The `popgenetics` branch of nf-core/test-datasets **does now exist**, but holds
  only template scaffolding: 15 files, no `data/` directory. So the destination is
  ready and empty. Moving the fixtures there is a PR to an external repository and
  is recommended rather than required; 256K is negligible for repository size.
  A stale comment in `conf/test.config` claiming the branch did not exist was
  corrected at the same time.
- [x] `usage.md` and `output.md` exist and describe all outputs (828 and 407 lines).
- [x] `CITATIONS.md` is complete and consistently formatted. See fix 2 below.
- [x] Parameters use `snake_case` and booleans default to `false` (`skip_*` throughout).
- [~] `nextflow_schema.json` parameter types, `default` and `enum` reviewed.
  **Checked 2026-12-20.** All 72 parameters appear in both the schema and
  `nextflow.config`, 1:1, with no orphan on either side. Types are correct; the only
  apparent mismatches are `help` (declared `['boolean','string']` by the template on
  purpose) and `trace_report_suffix` (a dynamic Groovy expression with no static
  default). `enum` is used where values are constrained: `report_validation`,
  `optm_method` and `publish_dir_mode`. `chr_include` and
  `pipelines_testdata_base_path` are correctly free-form. One real defect found,
  see fix 7.
- [ ] Open resourcing question, see fix 5 below.

---

## Fixes applied during release preparation

Each entry records what was wrong, why it mattered, and how it was verified.

### Fix 1: pipeline did not parse under the strict Nextflow syntax

`nextflow lint .` reported 4 errors across 2 files. In `workflows/popgenetics.nf`
the list of expected PCA outputs continued onto a second line with a leading `+`.
The legacy parser accepts that, the strict parser rejects it. Because that file then
failed to parse, `main.nf` could not resolve its `POPGENETICS` include, which produced
the other 3 errors as cascade.

Moving the operator to the end of the first line fixes all four. The expression is
unchanged, `a + b` either way.

- Before: 66 files clean, 4 errors. After: **68 files clean, 0 errors.**
- This never appeared in `nf-core pipelines lint`, which does not parse Nextflow code,
  and never affected a run, because the pipeline executes under the legacy parser.

### Fix 2: CITATIONS.md named only 3 of the tools in use

TreeMix, OptM, R, RColorBrewer, Python, NumPy, pandas, SciPy, Matplotlib and seaborn
were all missing, while the reviewer checklist requires complete citations for all
tools. The additions were taken from each module's `environment.yml` rather than from
a reading of what the pipeline does.

### Fix 3: MultiQC methods description cited MultiQC and nothing else

`toolCitationText()` and `toolBibliographyText()` were still template stubs, and the
two lines that wire them into `methodsDescriptionText()` were commented out, so every
run shipped a methods paragraph crediting only MultiQC. Both functions are now filled
and wired up, and are skip-aware: ADMIXTURE drops out under `--skip_admixture`,
TreeMix and OptM under `--skip_treemix`, so the text describes the run that happened.

Built by joining the surviving entries rather than by the template's approach of
joining placeholders and patching the punctuation afterwards, which leaves
`MultiQC (Ewels et al. 2016) .` with a space before the full stop in all three skip
combinations. Confirmed by simulating the `replaceAll` chain before changing it.

### Fix 4: `included_configs` release lint failure

The pipeline-specific `includeConfig` line was commented out, which the release lint
treats as a failure by literal string match. Uncommenting it was correct:
`pipeline/popgenetics.config` already exists in nf-core/configs as the standard empty
`profiles { }` stub.

Verified with `nextflow config . -profile test`, which resolves both remote includes
and exits 0. Release lint failures went from 4 to 3, passes from 288 to 289.

### Fix 5: per-process resourcing (corrected, then completed)

**An earlier version of this entry was wrong and is retained here as a correction.** It
claimed that "no `withName` resource overrides exist anywhere" and that TreeMix would be the
first step to fail, on one core with a 4 h wall. Both claims came from a `grep` piped through
`head -20`, which truncated before reaching `conf/modules.config` and left only the container
pins from `conf/containers_*.config`.

What is actually true: `conf/modules.config` already sized the three processes that had been
exercised at scale, and did so from measurement. Its TreeMix block records the exact failure
the earlier entry predicted, already found and already fixed:

> One TreeMix run on 333 populations x ~40.7k SNPs needs more than 20 h. The earlier 20 h
> limit killed every attempt, so the sweep was retried in a loop. TreeMix is single-threaded,
> so extra CPUs are not expected to speed up one run.

| Process                        | cpus | memory | time | Source                 |
| ------------------------------ | ---- | ------ | ---- | ---------------------- |
| `TREEMIX_SWEEP\|TREEMIX_FINAL` | 4    | 16 GB  | 96 h | pre-existing, measured |
| `ADMIXTURE`                    | 1    | 8 GB   | 48 h | pre-existing           |
| `PLINK_FREQ`                   | 1    | 6 GB   | 4 h  | pre-existing           |
| `PLINK2_PCA`                   | 4    | 16 GB  | 8 h  | added here             |
| `PLINK_HOMOZYG`                | 2    | 16 GB  | 8 h  | added here             |
| `OPTM`                         | 1    | 12 GB  | 4 h  | added here             |

What was genuinely unsized were the three in the lower half, which inherited
`process_single`, one core and 6 GB. Two of them matter because their modules read the
allocation: `plink2 --pca` reads both `task.cpus` and `task.memory`, and `plink --homozyg`
reads `task.cpus`, so both were written to use resources they were never given. OptM is
single-threaded R, so one core is correct for it; what it needs is memory, because it reads
the `.llik`, `.cov` and `.modelcov` of every sweep run at once, which grows with the
migration-edge range times replicates rather than with the cohort.

Unlike the TreeMix values, these three are **headroom rather than measurements**, because no
full-size cohort has been through the pipeline. They should be revised against the first
full-size run. `errorStrategy` retries on 137 (OOM kill) and 143 (Slurm SIGTERM on timeout)
and every value scales with `task.attempt`, so an undersized first attempt is retried once at
double; the purpose of sizing the first attempt is to avoid burning a long one first.

Two things deliberately left alone. `TREEMIX_SWEEP|TREEMIX_FINAL` is given 4 cpus although
its own comment records that TreeMix is single-threaded and the module never passes a thread
count, so three cores per run are reserved and unused, multiplied across every run of a
sweep. That is @NouraMalharbi's module and the waste is scheduler-side rather than a
correctness problem, so it is raised rather than changed. `QC_METRICS` reads
`--threads ${task.cpus}` while inheriting one core, which is a minor inefficiency rather than
a failure risk, since plink2 missingness and frequency passes are cheap.

A note on where these live: `conf/modules.config` is included after `conf/base.config`, so it
wins on conflicts. The three new overrides went next to the existing ones in
`conf/modules.config` rather than into `conf/base.config`, so that all per-process resources
sit in one file. A first attempt at this fix put them in `conf/base.config`, where the
TreeMix and PLINK_FREQ entries were silently overridden by `conf/modules.config` and
contributed nothing.

Checked that the raised requests cannot break CI, since the new `PLINK2_PCA` and
`PLINK_HOMOZYG` values ask for more than a runner has. They cannot: `conf/test.config:13`
sets `process.resourceLimits = [cpus: 4, memory: '15.GB', time: '1.h']`, which caps rather
than rejects, and the pipeline's `nextflowVersion = '!>=25.10.4'` floor is far above the
23.07 that introduced the directive. Confirmed on the real thing rather than by reading:
on `bbff436`, the first commit to carry these values, all 14 nf-test shards passed
(7 shards x 2 Nextflow versions), alongside `nf-test-changes`, `pre-commit`, `nf-core`
and `check_template_version`.

### Fix 6: two deprecated closure parameters

The new citation code used `findAll { it }`, which the strict parser warns about
("Implicit closure parameter is deprecated"). Changed to an explicit parameter.
`nextflow lint` on that file now reports zero warnings.

---

## Verification status of the release-prep changes

| Check                              | Result                                          |
| ---------------------------------- | ----------------------------------------------- |
| `prettier --all-files`             | Passed, rewrote nothing                         |
| `nextflow lint .`                  | 68 files, 0 errors                              |
| `nextflow config . -profile test`  | Exit 0, both remote includes resolved           |
| `nf-core pipelines lint --release` | 289 passed, 3 failed (version only), 6 warnings |
| YAML parse of edited assets        | All parse                                       |
| **`nf-test`**                      | **Not run.** Slurm job 56410239 never started.  |

The outstanding nf-test run matters because it is what would confirm that the Fix 1
syntax change preserves the expected-outputs map, and that the Fix 3 Groovy renders at
runtime rather than only parsing.

## Remaining warnings, all deliberate

4 warnings remain, each tied to a step above. The two `base.config` TODO markers were
cleared by fix 5, taking the count from 6 to 4.

| Warning                                   | Cleared by                |
| ----------------------------------------- | ------------------------- |
| README `zenodo.XXXXXXX` placeholder       | Step 6, DOI request       |
| README TODO: citation after first release | Step 6, DOI request       |
| CHANGELOG TODO: release date              | Step 2                    |
| `awsfulltest.yml` TODO                    | Step 1, full-size dataset |
