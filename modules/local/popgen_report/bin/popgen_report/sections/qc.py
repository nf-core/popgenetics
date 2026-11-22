"""Genotype QC section.

Reads:  summary (qc_summary.tsv, always present: QC_SUMMARY runs even when QC is skipped)
        smiss, vmiss, afreq (QC_METRICS, only when genotype QC runs)
        popmap (FID IID POP, for missingness by population; optional)

The thresholds are read from the summary's own options line (what the run actually used),
not from the pipeline defaults.

PLINK 2 rules, applied here exactly:
  --geno x  removes a variant whose missing call rate is above x   (MISSING_CT / OBS_CT > x)
  --mind x  removes an animal whose missing call rate is above x
  --maf  x  removes a variant whose minor allele frequency is below x, MAF = min(f, 1 - f)
The filters run in sequence (geno, mind, maf), so a count above a line in the input
can differ from the number the pipeline removed; both are reported.
"""
import re

import numpy as np

from ..inputs import read_commented_tsv, read_plink_table, read_tsv, to_float_column, to_int
from ..model import FAILED_CHECK, MISSING, SKIPPED, CheckFailed, Figure, Section, Table
from ..plots import qc as qc_plots
from ..plots import style

STAGE_LABELS = {
    "raw": "Input",
    "geno": "Variant missingness (--geno)",
    "geno_chr": "Chromosome selection + variant missingness",
    "mind": "Animal missingness (--mind)",
    "maf": "Minor allele frequency (--maf)",
    "ld_pruned": "LD pruning (not a quality filter)",
}
QC_STAGES = ("raw", "geno", "mind", "maf", "ld_pruned")
EPS = 1e-9


def parse_options(text):
    """'--geno 0.1 --mind 0.1 --maf 0.0 --chr 1-29 ...' -> dict of floats/strings."""
    found = {}
    for key in ("geno", "mind", "maf"):
        match = re.search(rf"--{key}\s+(\S+)", text or "")
        if match:
            try:
                found[key] = float(match.group(1))
            except ValueError:
                raise CheckFailed(f"qc_summary options: --{key} value '{match.group(1)}' is not a number")
    match = re.search(r"--chr\s+(\S+)", text or "")
    found["chr_include"] = match.group(1) if match else None
    found["qc_skipped"] = "QC skipped" in (text or "")
    found["ld_skipped"] = "LD pruning skipped" in (text or "")
    return found


def read_stages(path):
    comments, table = read_commented_tsv(path)
    needed = {"stage", "variants", "animals", "variants_removed", "animals_removed"}
    if not needed.issubset(table.columns):
        raise CheckFailed(f"qc_summary.tsv: missing columns {sorted(needed - set(table.columns))}")
    stages = []
    for _, row in table.iterrows():
        if row["stage"] not in QC_STAGES:
            continue  # prune-list rows
        stages.append({
            "stage": row["stage"],
            "variants": to_int(row["variants"], f"qc_summary {row['stage']} variants"),
            "animals": to_int(row["animals"], f"qc_summary {row['stage']} animals"),
            "removed_variants": None if row["variants_removed"] == "NA" else to_int(row["variants_removed"], "variants_removed"),
            "removed_animals": None if row["animals_removed"] == "NA" else to_int(row["animals_removed"], "animals_removed"),
        })
    if not stages or stages[0]["stage"] != "raw":
        raise CheckFailed("qc_summary.tsv: the first stage must be 'raw' (the input)")
    order = [s["stage"] for s in stages]
    if order != [s for s in QC_STAGES if s in order]:
        raise CheckFailed(f"qc_summary.tsv: stages out of order: {order}")
    for prev, cur in zip(stages, stages[1:]):
        for key, removed in (("variants", "removed_variants"), ("animals", "removed_animals")):
            if cur[key] > prev[key]:
                raise CheckFailed(f"qc_summary.tsv: {key} increase from '{prev['stage']}' ({prev[key]}) "
                                  f"to '{cur['stage']}' ({cur[key]})")
            if cur[removed] is not None and cur[removed] != prev[key] - cur[key]:
                raise CheckFailed(f"qc_summary.tsv: '{cur['stage']}' {removed} is {cur[removed]}, "
                                  f"but the counts differ by {prev[key] - cur[key]}")
    return comments, stages


def build(manifest):
    sec = Section("qc", "Genotype quality control")
    conf = manifest.section("qc")
    summary_path = manifest.path("qc", "summary")
    sec.sources["summary"] = manifest.file_name("qc", "summary")
    if summary_path is None:
        sec.set_state(MISSING, f"expected output not found: {manifest.file_name('qc', 'summary') or 'qc_summary.tsv'}")
        return sec

    try:
        comments, stages = read_stages(summary_path)
    except CheckFailed as err:
        sec.set_state(FAILED_CHECK, str(err))
        return sec
    options = parse_options(comments.get("options", ""))
    raw = stages[0]
    sec.numbers["input"] = {"variants": raw["variants"], "animals": raw["animals"]}
    sec.numbers["stages"] = stages
    sec.numbers["options"] = comments.get("options", "")

    if not conf.get("enabled", True):
        param = conf.get("skip_param") or "skip_genotype_qc"
        sec.set_state(SKIPPED, f"Genotype QC not run ({param} = true): the input was used as supplied.")
        sec.paragraphs.append(
            f"Genotype QC was not run, so no animal or variant was removed for missingness or allele "
            f"frequency. The input holds {style.fmt_int(raw['variants'])} variants and "
            f"{style.fmt_int(raw['animals'])} animals.")
        if any(s["stage"] in ("geno", "mind", "maf") for s in stages):
            sec.set_state(FAILED_CHECK, "The QC summary lists filter steps although genotype QC was skipped.")
            return sec
        if conf.get("metrics", False):
            # QC_METRICS ran on the input: show the distributions, descriptive only (no threshold).
            for role in ("smiss", "vmiss", "afreq", "popmap"):
                sec.sources[role] = manifest.file_name("qc", role)
            missing_roles = [r for r in ("smiss", "vmiss", "afreq") if manifest.path("qc", r) is None]
            if missing_roles:
                names = ", ".join(manifest.file_name("qc", r) or f"*.{r}" for r in missing_roles)
                sec.set_state(MISSING, f"QC metrics were requested (qc_metrics = true) but not found ({names}).")
                _ld_paragraph(sec, stages)
                return sec
            try:
                _distributions(sec, manifest, raw, {}, None, None)
            except CheckFailed as err:
                sec.figures = []
                sec.set_state(FAILED_CHECK, str(err))
        _ld_paragraph(sec, stages)
        return sec

    for key in ("geno", "mind", "maf"):
        if key not in options:
            sec.set_state(FAILED_CHECK, f"qc_summary.tsv options line has no --{key} value: '{comments.get('options', '')}'")
            return sec
    metrics_expected = conf.get("metrics", True)
    missing_roles = [r for r in ("smiss", "vmiss", "afreq") if metrics_expected and manifest.path("qc", r) is None]
    if metrics_expected:
        for role in ("smiss", "vmiss", "afreq", "popmap"):
            sec.sources[role] = manifest.file_name("qc", role)
    thresholds = {k: options[k] for k in ("geno", "mind", "maf")}
    sec.numbers["thresholds"] = thresholds
    sec.numbers["chr_include"] = options["chr_include"]

    by_stage = {s["stage"]: s for s in stages}
    _filter_figure(sec, stages, thresholds, options["chr_include"])

    if missing_roles:
        names = ", ".join(manifest.file_name("qc", r) or f"*.{r}" for r in missing_roles)
        sec.set_state(MISSING, f"QC metrics not found ({names}); distributions are not shown.")
        _ld_paragraph(sec, stages)
        return sec

    if not metrics_expected:
        sec.paragraphs.append("Distributions are not shown: QC metrics were turned off (qc_metrics = false).")
        _ld_paragraph(sec, stages)
        return sec

    try:
        _distributions(sec, manifest, raw, by_stage, thresholds, options["chr_include"])
    except CheckFailed as err:
        sec.set_state(FAILED_CHECK, str(err))
        sec.figures = [f for f in sec.figures if f.name == "qc_filtering_steps"]
        _ld_paragraph(sec, stages)
        return sec
    _ld_paragraph(sec, stages)
    return sec


def _filter_figure(sec, stages, thresholds, chr_include):
    rows = []
    for st in stages:
        label_key = "geno_chr" if (st["stage"] == "geno" and chr_include) else st["stage"]
        label = STAGE_LABELS[label_key]
        if st["stage"] in thresholds:
            label += f" {thresholds[st['stage']]}"
        rows.append(dict(st, label=label, is_qc=st["stage"] != "ld_pruned"))
    sec.figures.append(Figure(
        "qc_filtering_steps", qc_plots.filtering_steps(rows),
        "Counts kept after each step, in the order the pipeline ran them. Removed counts are relative "
        "to the step above; percentages are of the input."))
    last_qc = [s for s in stages if s["stage"] in ("raw", "geno", "mind", "maf")][-1]
    sec.numbers["after_qc"] = {"variants": last_qc["variants"], "animals": last_qc["animals"]}
    raw = stages[0]
    sec.paragraphs.append(
        f"Genotype QC kept {style.fmt_int(last_qc['variants'])} of {style.fmt_int(raw['variants'])} variants "
        f"({style.fmt_pct(last_qc['variants'], raw['variants'])}) and {style.fmt_int(last_qc['animals'])} of "
        f"{style.fmt_int(raw['animals'])} animals ({style.fmt_pct(last_qc['animals'], raw['animals'])}), "
        f"with --geno {thresholds['geno']}, --mind {thresholds['mind']} and --maf {thresholds['maf']}"
        + (f", restricted to chromosomes {chr_include}" if chr_include else "") + ".")


def _distributions(sec, manifest, raw, by_stage, thresholds, chr_include):
    smiss = read_plink_table(manifest.path("qc", "smiss"))
    vmiss = read_plink_table(manifest.path("qc", "vmiss"))
    afreq = read_plink_table(manifest.path("qc", "afreq"))
    for name, table, cols in (("smiss", smiss, ("IID", "MISSING_CT", "OBS_CT")),
                              ("vmiss", vmiss, ("ID", "MISSING_CT", "OBS_CT")),
                              ("afreq", afreq, ("ID", "ALT_FREQS"))):
        absent = [c for c in cols if c not in table.columns]
        if absent:
            raise CheckFailed(f"{name}: missing columns {absent}")

    # --- shape checks against the QC summary
    if len(smiss) != raw["animals"]:
        raise CheckFailed(f"smiss has {len(smiss)} animals, the input has {raw['animals']}")
    if len(vmiss) != len(afreq):
        raise CheckFailed(f"vmiss has {len(vmiss)} variants, afreq has {len(afreq)}")
    if len(vmiss) > raw["variants"]:
        raise CheckFailed(f"vmiss has {len(vmiss)} variants, more than the input's {raw['variants']}")
    if not chr_include and len(vmiss) != raw["variants"]:
        raise CheckFailed(f"vmiss has {len(vmiss)} variants, the input has {raw['variants']} and no chromosome selection was set")

    s_miss = to_float_column(smiss["MISSING_CT"], "smiss MISSING_CT").to_numpy()
    s_obs = to_float_column(smiss["OBS_CT"], "smiss OBS_CT").to_numpy()
    v_miss = to_float_column(vmiss["MISSING_CT"], "vmiss MISSING_CT").to_numpy()
    v_obs = to_float_column(vmiss["OBS_CT"], "vmiss OBS_CT").to_numpy()
    if np.any(s_obs <= 0) or np.any(v_obs <= 0):
        raise CheckFailed("a PLINK missingness table has an OBS_CT of 0")
    if np.any(s_miss > s_obs) or np.any(v_miss > v_obs) or np.any(s_miss < 0) or np.any(v_miss < 0):
        raise CheckFailed("a PLINK missingness table has MISSING_CT outside 0..OBS_CT")
    alt = to_float_column(afreq["ALT_FREQS"], "afreq ALT_FREQS").to_numpy()
    finite = alt[~np.isnan(alt)]
    if np.any((finite < 0) | (finite > 1)):
        raise CheckFailed("afreq: an ALT_FREQS value is outside [0, 1]")

    animal_rate = s_miss / s_obs
    variant_rate = v_miss / v_obs
    maf = np.minimum(alt, 1 - alt)

    no_freq = int(np.sum(np.isnan(alt)))
    chr_excluded = raw["variants"] - len(vmiss)
    if thresholds is None:
        _descriptive(sec, manifest, smiss, animal_rate, variant_rate, maf, no_freq)
        return

    # --- counts beyond each line in the input (PLINK 2 inequalities, on exact counts)
    above_mind = int(np.sum(s_miss > thresholds["mind"] * s_obs + EPS))
    above_geno = int(np.sum(v_miss > thresholds["geno"] * v_obs + EPS))
    below_maf = int(np.sum(maf < thresholds["maf"] - EPS))

    removed_geno = (by_stage.get("geno") or {}).get("removed_variants")
    removed_mind = (by_stage.get("mind") or {}).get("removed_animals")
    removed_maf = (by_stage.get("maf") or {}).get("removed_variants")
    sec.numbers["distributions"] = {
        "animals": len(smiss), "variants": len(vmiss), "variants_outside_chr_include": chr_excluded,
        "animals_above_mind_in_input": above_mind, "animals_removed_by_mind": removed_mind,
        "variants_above_geno_in_input": above_geno, "variants_removed_by_geno": removed_geno,
        "variants_below_maf_in_input": below_maf, "variants_removed_by_maf": removed_maf,
        "variants_without_frequency": no_freq,
        "animal_missingness_median": _r(np.median(animal_rate)),
        "variant_missingness_median": _r(np.median(variant_rate)),
    }

    # --geno is the first filter, so on the input it must remove exactly the variants above the
    # line (plus, when chr_include is set, the variants outside the selection).
    if removed_geno is not None and removed_geno != chr_excluded + above_geno:
        sec.warnings.append(
            f"--geno removed {removed_geno} variants, but {above_geno} are above {thresholds['geno']} in the "
            f"input" + (f" and {chr_excluded} are outside chr_include" if chr_excluded else "")
            + ". These should agree; check the QC inputs.")
    for stage, key in (("geno", "removed_animals"), ("maf", "removed_animals"), ("mind", "removed_variants")):
        value = (by_stage.get(stage) or {}).get(key)
        if value:
            sec.warnings.append(f"The '{stage}' step removed {value} {key.split('_')[1]}, which that filter does not do.")

    notes = {
        "mind": f"above the line in the input: {above_mind:,}\nremoved by the pipeline: {_n(removed_mind)}\n(--mind runs after --geno)",
        "geno": f"above the line in the input: {above_geno:,}\nremoved by the pipeline: {_n(removed_geno)}"
                + (f"\n(includes {chr_excluded:,} outside chr_include)" if chr_excluded else ""),
        "maf": f"below the line in the input: {below_maf:,}\nremoved by the pipeline: {_n(removed_maf)}\n(--maf runs after --geno and --mind)",
    }
    sec.figures.append(Figure(
        "qc_distributions",
        qc_plots.distributions(animal_rate, variant_rate, maf[~np.isnan(maf)], thresholds, notes),
        "Distributions in the QC input, before any filter. Dashed lines are the thresholds used. The "
        "filters run in sequence, so the count beyond a line in the input can differ from the count removed."))
    sec.paragraphs.append(
        f"In the input, {above_mind:,} animals are above the --mind line; the pipeline removed "
        f"{_n(removed_mind)} of them at that step, because --mind is applied after --geno has already "
        f"removed {_n(removed_geno)} variants.")
    if no_freq:
        sec.paragraphs.append(f"{no_freq:,} variants have no observed allele and no frequency; they are not in the MAF histogram.")

    _by_population(sec, manifest, smiss, animal_rate, thresholds["mind"])


def _descriptive(sec, manifest, smiss, animal_rate, variant_rate, maf, no_freq):
    """Distributions of the input when no QC filter was applied: no threshold lines."""
    sec.numbers["distributions"] = {
        "animals": len(smiss), "variants": len(variant_rate), "variants_without_frequency": no_freq,
        "animal_missingness_median": _r(np.median(animal_rate)),
        "variant_missingness_median": _r(np.median(variant_rate)),
        "descriptive_only": True,
    }
    notes = {
        "mind": f"{len(smiss):,} animals\nno filter applied",
        "geno": f"{len(variant_rate):,} variants\nno filter applied",
        "maf": f"{int(np.sum(~np.isnan(maf))):,} variants with a frequency\nno filter applied",
    }
    sec.figures.append(Figure(
        "qc_distributions",
        qc_plots.distributions(animal_rate, variant_rate, maf[~np.isnan(maf)], {}, notes),
        "Distributions in the input. Descriptive only: genotype QC was not run, so no threshold was applied."))
    sec.paragraphs.append("The distributions below are descriptive only: they show the input as supplied, "
                          "to help choose thresholds; no animal or variant was removed.")
    if no_freq:
        sec.paragraphs.append(f"{no_freq:,} variants have no observed allele and no frequency; they are not in the MAF histogram.")
    _by_population(sec, manifest, smiss, animal_rate, None)


def _by_population(sec, manifest, smiss, animal_rate, mind):
    popmap_path = manifest.path("qc", "popmap")
    if popmap_path is not None:
        pm = read_tsv(popmap_path)
        pm.columns = [c.lstrip("#") for c in pm.columns]
        if not {"IID", "POP"}.issubset(pm.columns):
            raise CheckFailed("population map: expected columns FID IID POP")
        key_cols = ["FID", "IID"] if ("FID" in pm.columns and "FID" in smiss.columns) else ["IID"]
        merged = smiss.assign(rate=animal_rate).merge(pm[key_cols + ["POP"]], on=key_cols, how="left")
        unmatched = int(merged["POP"].isna().sum())
        if unmatched:
            raise CheckFailed(f"{unmatched} animals in smiss have no population in the population map")
        groups = [(pop, grp["rate"].to_numpy()) for pop, grp in merged.groupby("POP")]
        sec.figures.append(Figure(
            "qc_missingness_by_population", qc_plots.missingness_by_population(groups, mind),
            "Per-animal missingness in the input, by population. A population that stands apart can point "
            "to a batch or genotyping effect rather than biology."))
        sec.numbers["missingness_by_population_median"] = {pop: _r(np.median(v)) for pop, v in groups}


def _ld_paragraph(sec, stages):
    ld = [s for s in stages if s["stage"] == "ld_pruned"]
    if ld:
        before = [s for s in stages if s["stage"] != "ld_pruned"][-1]
        sec.numbers["after_ld_pruning"] = {"variants": ld[0]["variants"], "animals": ld[0]["animals"]}
        sec.paragraphs.append(
            f"LD pruning, which is not a quality filter, kept {style.fmt_int(ld[0]['variants'])} of "
            f"{style.fmt_int(before['variants'])} variants for the analyses that use the pruned set.")
    sec.tables.append(Table(
        "Counts per step",
        ["Step", "Variants", "Animals", "Variants removed", "Animals removed"],
        [[STAGE_LABELS[s["stage"]], style.fmt_int(s["variants"]), style.fmt_int(s["animals"]),
          _n(s["removed_variants"]), _n(s["removed_animals"])] for s in stages]))


def _n(value):
    return "n/a" if value is None else f"{int(value):,}"


def _r(value):
    return None if value is None or np.isnan(value) else round(float(value), 6)
