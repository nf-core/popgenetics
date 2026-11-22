"""Runs of homozygosity section.

Reads:  hom_indiv  (*_ROH.hom.indiv: FID IID PHE NSEG KB KBAVG, one row per animal analysed,
                    including the animals with no segment at all)
        hom        (*_ROH.hom: one row per detected segment, for the length distribution)
        popmap     (popmap_qc.tsv: FID IID POP, the checked map)
        froh       (F_ROH_estimates.csv, optional: the summary's own per-group means)

Two things about the inherited summary make it unsafe to quote directly, and both are shown
here rather than hidden:

  1. F_ROH_estimates.csv is built from the segment table, so an animal with no segment never
     appears in it. A mean taken over that file is a mean over carriers only, which is higher
     than the population's inbreeding level, sometimes far higher.
  2. It groups by FID. FID is a family column and is only the population when the population
     map was derived from it; when a real population map is supplied the two differ.

This section therefore recomputes F_ROH per animal from *_ROH.hom.indiv, which lists every
analysed animal, groups by the population map, and reports the inherited numbers beside its
own so that any difference is visible instead of silent.

F_ROH = total length of runs of homozygosity / roh_genome_mb, the denominator the run used.
"""
import numpy as np
import pandas as pd

from ..inputs import read_tsv
from ..model import FAILED_CHECK, MISSING, SKIPPED, CheckFailed, Figure, Section, Table
from ..plots import roh as roh_plots
from ..plots import style


def build(manifest):
    sec = Section("roh", "Runs of homozygosity")
    conf = manifest.section("roh")
    for role in ("hom_indiv", "hom", "popmap", "froh"):
        sec.sources[role] = manifest.file_name("roh", role)

    if not conf.get("enabled", True):
        param = conf.get("skip_param") or "skip_roh"
        sec.set_state(SKIPPED, f"Runs of homozygosity not detected ({param} = true).")
        return sec

    absent = [r for r in ("hom_indiv", "popmap") if manifest.path("roh", r) is None]
    if absent:
        sec.set_state(MISSING, "expected output not found: " +
                      ", ".join(manifest.file_name("roh", r) or r for r in absent))
        return sec
    try:
        _build(sec, manifest)
    except CheckFailed as err:
        sec.figures = []
        sec.set_state(FAILED_CHECK, str(err))
    return sec


def _read_whitespace(path, what):
    table = pd.read_csv(path, sep=r"\s+", dtype=str, keep_default_na=False)
    if table.empty and not list(table.columns):
        raise CheckFailed(f"{what}: no header line")
    return table


def _numeric(series, what):
    values = pd.to_numeric(series, errors="coerce")
    if values.isna().any():
        bad = series[values.isna()].iloc[0]
        raise CheckFailed(f"{what}: non-numeric value '{bad}'")
    return values.to_numpy(dtype=float)


def _build(sec, manifest):
    genome_mb = manifest.params.get("roh_genome_mb")
    if not genome_mb:
        raise CheckFailed("roh_genome_mb is not in the manifest, so F_ROH has no denominator")
    genome_mb = float(genome_mb)

    indiv = _read_whitespace(manifest.path("roh", "hom_indiv"), "*_ROH.hom.indiv")
    for col in ("FID", "IID", "NSEG", "KB"):
        if col not in indiv.columns:
            raise CheckFailed(f"*_ROH.hom.indiv: missing column {col}")
    nseg = _numeric(indiv["NSEG"], "hom.indiv NSEG")
    kb = _numeric(indiv["KB"], "hom.indiv KB")
    if np.any(nseg < 0) or np.any(kb < 0):
        raise CheckFailed("*_ROH.hom.indiv: a negative NSEG or KB")
    if np.any((nseg == 0) & (kb > 0)) or np.any((nseg > 0) & (kb == 0)):
        raise CheckFailed("*_ROH.hom.indiv: an animal has segments but no length, or length but no segments")

    pm = read_tsv(manifest.path("roh", "popmap"))
    pm.columns = [c.lstrip("#") for c in pm.columns]
    if not {"IID", "POP"}.issubset(pm.columns):
        raise CheckFailed("population map: expected columns FID IID POP")
    key_cols = ["FID", "IID"] if "FID" in pm.columns else ["IID"]
    merged = indiv.assign(_nseg=nseg, _kb=kb).merge(pm[key_cols + ["POP"]], on=key_cols, how="left")
    unmatched = int(merged["POP"].isna().sum())
    if unmatched:
        raise CheckFailed(f"{unmatched} animals in the ROH table have no population in the population map")

    merged["_froh"] = merged["_kb"] / (genome_mb * 1000.0)
    if float(merged["_froh"].max()) > 1.0:
        raise CheckFailed(
            f"an animal has F_ROH above 1 ({float(merged['_froh'].max()):.3f}): the roh_genome_mb "
            f"denominator of {style.fmt_int(genome_mb)} Mb is smaller than the genome the segments span")

    n_animals = len(merged)
    carriers = merged["_nseg"] > 0
    n_carriers = int(carriers.sum())
    total_segments = int(merged["_nseg"].sum())
    mean_all = float(merged["_froh"].mean())
    mean_carriers = float(merged.loc[carriers, "_froh"].mean()) if n_carriers else 0.0

    sec.numbers.update({
        "roh_genome_mb": genome_mb,
        "n_animals_analysed": n_animals,
        "n_animals_with_roh": n_carriers,
        "n_segments": total_segments,
        "f_roh_mean_all_animals": round(mean_all, 6),
        "f_roh_mean_carriers_only": round(mean_carriers, 6),
        "f_roh_max": round(float(merged["_froh"].max()), 6),
    })

    if total_segments == 0:
        sec.paragraphs.append(
            f"No run of homozygosity was detected in any of the {style.fmt_int(n_animals)} animals "
            f"analysed, so F_ROH is 0 throughout. This is a result, not a missing output: PLINK "
            f"scanned the panel and found nothing that met the length, density and SNP-count "
            f"thresholds in force. A panel with few markers, or one that has been LD pruned, can "
            f"make detection impossible on its own.")
        sec.numbers["no_segments"] = True
        _inherited(sec, manifest, merged, genome_mb)
        return

    # --- per population, every animal counted
    groups = []
    rows = []
    for pop, grp in merged.groupby("POP"):
        values = grp["_froh"].to_numpy(dtype=float)
        has = grp["_nseg"].to_numpy() > 0
        groups.append((pop, values))
        rows.append([pop, str(len(values)), str(int(has.sum())),
                     f"{values.mean():.4f}",
                     f"{values[has].mean():.4f}" if has.any() else "0.0000",
                     f"{values.max():.4f}",
                     f"{grp['_kb'].sum() / 1000.0:.2f}"])
    sec.numbers["f_roh_mean_by_population"] = {
        pop: round(float(np.mean(v)), 6) for pop, v in groups}
    sec.numbers["animals_with_roh_by_population"] = {
        pop: int((merged.loc[merged["POP"] == pop, "_nseg"] > 0).sum()) for pop, _v in groups}

    sec.figures.append(Figure(
        "roh_froh_by_population", roh_plots.froh_by_population(groups, genome_mb),
        f"F_ROH per animal, by population, against a genome of {style.fmt_int(genome_mb)} Mb. Grey points "
        f"are animals in which no segment was detected; they are part of every mean shown here. The black "
        f"line is the population mean over all of its animals."))

    hom_path = manifest.path("roh", "hom")
    if hom_path is not None:
        hom = _read_whitespace(hom_path, "*_ROH.hom")
        if "KB" not in hom.columns:
            raise CheckFailed("*_ROH.hom: missing column KB")
        lengths = _numeric(hom["KB"], "hom KB") / 1000.0
        if len(lengths) != total_segments:
            raise CheckFailed(f"*_ROH.hom holds {len(lengths)} segments, *_ROH.hom.indiv counts {total_segments}")
        if len(lengths):
            sec.numbers["segment_length_mb_median"] = round(float(np.median(lengths)), 4)
            sec.numbers["segment_length_mb_max"] = round(float(lengths.max()), 4)
            sec.figures.append(Figure(
                "roh_segment_lengths", roh_plots.segment_lengths(lengths),
                "Length of every detected segment. A few long segments point to recent common ancestry; "
                "many short ones point to older, more distant relatedness."))

    sec.figures.append(Figure(
        "roh_count_vs_length", roh_plots.count_vs_length(
            [(row["POP"], int(row["_nseg"]), float(row["_kb"]) / 1000.0)
             for _i, row in merged.iterrows() if row["_nseg"] > 0]),
        "Each animal that carries at least one segment, placed by how many segments it has and how much "
        "of its genome they cover."))

    sec.paragraphs.append(
        f"{style.fmt_int(n_carriers)} of {style.fmt_int(n_animals)} animals "
        f"({style.fmt_pct(n_carriers, n_animals)}) carry at least one run of homozygosity, "
        f"{style.fmt_int(total_segments)} segments in all. Mean F_ROH over every analysed animal is "
        f"{mean_all:.4f}; over the {style.fmt_int(n_carriers)} animals that carry a segment it is "
        f"{mean_carriers:.4f}. The first is the population figure, the second describes carriers only.")

    sec.tables.append(Table(
        "F_ROH per population",
        ["Population", "Animals", "With ROH", "Mean F_ROH (all)", "Mean F_ROH (carriers)",
         "Max F_ROH", "Total ROH (Mb)"],
        sorted(rows, key=lambda r: -float(r[3])),
        note="'Mean F_ROH (all)' includes animals with no detected segment, at F_ROH 0, and is the "
             "population's inbreeding level. 'Mean F_ROH (carriers)' leaves them out and is always the "
             "higher of the two."))

    _inherited(sec, manifest, merged, genome_mb)


def _inherited(sec, manifest, merged, genome_mb):
    """Show F_ROH_estimates.csv beside the recomputed means and name the difference."""
    path = manifest.path("roh", "froh")
    if path is None:
        return
    table = pd.read_csv(path, dtype=str, keep_default_na=False)
    if not {"FID", "F_ROH_mean"}.issubset(table.columns) or table.empty:
        sec.numbers["inherited_f_roh_rows"] = 0
        return
    inherited = {r["FID"]: float(r["F_ROH_mean"]) for _i, r in table.iterrows()}
    sec.numbers["inherited_f_roh_rows"] = len(inherited)

    by_fid = merged.groupby("FID")["_froh"].mean().to_dict()
    n_fid_total = len(by_fid)
    missing_fids = [f for f in by_fid if f not in inherited]
    rows = []
    for fid in sorted(set(inherited) | set(by_fid)):
        rows.append([fid,
                     f"{inherited[fid]:.4f}" if fid in inherited else "not listed",
                     f"{by_fid.get(fid, 0.0):.4f}",
                     str(int((merged["FID"] == fid).sum()))])
    sec.tables.append(Table(
        "F_ROH_estimates.csv compared with this report",
        ["FID", "In F_ROH_estimates.csv", "Recomputed over all animals", "Animals with this FID"],
        rows,
        note="The inherited file is built from the segment table, so a group whose animals carry no "
             "segment is absent from it entirely, and a group's mean in it covers only the animals that "
             "do carry one. It also groups by FID, which is the population only when the population map "
             "was derived from the FID column."))

    if missing_fids:
        sec.warnings.append(
            f"F_ROH_estimates.csv lists {len(inherited)} of {n_fid_total} FIDs: "
            f"{len(missing_fids)} are absent because no animal in them carries a segment. Their F_ROH is "
            f"0, not unknown, so a mean taken over that file alone is too high.")
    grouped_by_fid = sec.numbers.get("f_roh_mean_by_population")
    if grouped_by_fid is not None and set(by_fid) != set(grouped_by_fid):
        sec.warnings.append(
            "F_ROH_estimates.csv groups by FID, and the FIDs of this dataset are not its populations. "
            "The per-population table above is grouped by the population map instead.")
