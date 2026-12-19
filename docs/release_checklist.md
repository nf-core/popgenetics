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
- [ ] Repoint the local `origin`. It still reads `malghuraybi/popgenetics`, which
      resolves only through GitHub's redirect for transferred repositories. That
      redirect breaks as soon as anything named `popgenetics` exists under that
      account again, which is what happens when the pipeline is forked back.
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

- [ ] Open the release PR from `dev` to `main`. **Flag:** the procedure says `main`,
      but nf-core/rnaseq, sarek, demo and fetchngs all still have `master` and none
      of them has a `main` branch, and ours is `master` with
      `manifest.defaultBranch = 'master'`. There is a separate "Renaming branches"
      guide, so a rename appears to be in progress. Confirm the target with a core
      member before opening, rather than renaming the branch ourselves.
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
- [ ] **Structural:** `modules/local/custom/treemix_migration/` is a subworkflow
      (`workflow TREEMIX_MIGRATION { take / main / emit }`), not a module, so it sits in
      the wrong tree; nf-core convention puts subworkflows in `subworkflows/local/`.
      This is also behind the module-level lint warning
      `meta_include: treemix/migration missing in meta.yml`. Owned by @NouraMalharbi,
      so it is handed over rather than moved here.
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

### Fix 5: open, not fixed, resourcing for a full-size run

No `withName` resource overrides exist anywhere; the only `withName` blocks in `conf/`
are container pins. Every process therefore runs on a generic label:

| Process         | Label            | Allocation        |
| --------------- | ---------------- | ----------------- |
| `TREEMIX`       | `process_single` | 1 cpu, 6 GB, 4 h  |
| `OPTM`          | `process_single` | 1 cpu, 6 GB, 4 h  |
| `PLINK2_PCA`    | `process_single` | 1 cpu, 6 GB, 4 h  |
| `PLINK_HOMOZYG` | `process_single` | 1 cpu, 6 GB, 4 h  |
| `ADMIXTURE`     | `process_medium` | 6 cpu, 36 GB, 8 h |

ADMIXTURE is the only step that threads (`-j${task.cpus}`) and the only one with a
label that fits. TreeMix across a sweep of migration edges with replicates and
`-bootstrap`, on one core with a 4 h wall, is the entry expected to fail first on a
real cohort. This is why the two `conf/base.config` TODO markers are still open.

The fix belongs in `conf/base.config` as `withName` overrides rather than in the module
labels, since TreeMix and OptM are maintained by @NouraMalharbi. Sizing it needs the
real cohort, so it is deferred to the full-size test in step 1.

### Fix 8: three files had no trailing newline, which broke CI

The `pre-commit` job of the `nf-core linting` workflow failed on PR #1 with the
`end-of-file-fixer` hook, on `modules/local/roh_summary/bin/2_calculate_froh.py`,
`modules/local/roh_summary/bin/3_create_metadata.py` and
`modules/local/popgen_report/tests/fixtures/qc_missing.popmap_qc.json`.

Pre-existing and unrelated to the release-prep changes: all three were last committed in
`3fb218f` on 2026-11-22. It had never shown up because PR #1 is the first pull request
this repository has had, and both CI workflows trigger only on `pull_request`, so no
pre-commit run had ever happened against the code.

Worth noting for future local checks: `nf-core pipelines lint` does not run these hooks,
and the prettier-only config shipped with nf-core/tools covers one of the seven hooks in
the repository's own `.pre-commit-config.yaml`. To reproduce what CI does, run
`prek run --config .pre-commit-config.yaml --all-files` with both the nf-core tools bin
and Nextflow 25.10.4 on `PATH`; without Nextflow the `nextflow-lint` hook fails
misleadingly with "Expected a command, got lint".

### Fix 7: `roh_genome_mb` had a default it was documented not to have

`nextflow.config` set `roh_genome_mb = 2500`, while five other places state the parameter
is required and has no default: the guard in
`subworkflows/local/utils_nfcore_popgenetics_pipeline/main.nf` ("which has no
species-independent default"), the schema description ("Required when ROH runs", with no
`default` declared), `docs/usage.md`, `assets/params_public.yml` and the README.

The effect was that the guard was dead code. `params.roh_genome_mb` was always truthy, so
`if (!params.skip_roh && !params.roh_genome_mb)` could never fire. A ROH run that never set
the parameter computed every F_ROH against 2500 Mb with no warning. F_ROH is total ROH
length over genome length, so a wrong denominator rescales every animal; the report checks
for F_ROH above 1, but a denominator 15 to 40 per cent out yields plausible, silently wrong
values that no check catches.

Fixed by setting the default to `null`, which makes the existing guard live. Two pieces of
evidence that the 2500 was a leftover rather than a decision: the guard's own error message
asserts the opposite of the config, and every ROH-enabling test sets a genome length
explicitly (1000, 2500, 2500) while every other test sets `skip_roh = true`, so the test
suite was written as though no default existed. Confirmed that nothing depended on it.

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

6 warnings, each tied to a step above:

| Warning                                    | Cleared by                |
| ------------------------------------------ | ------------------------- |
| README `zenodo.XXXXXXX` placeholder        | Step 6, DOI request       |
| README TODO: citation after first release  | Step 6, DOI request       |
| CHANGELOG TODO: release date               | Step 2                    |
| `awsfulltest.yml` TODO                     | Step 1, full-size dataset |
| `base.config` TODO: check defaults         | Fix 5                     |
| `base.config` TODO: customise requirements | Fix 5                     |
