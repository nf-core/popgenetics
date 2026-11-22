"""ADMIXTURE section.

Reads:  cv        (cv_errors.tsv from COLLECT_CV: K, CV_Error)
        fam       (.fam of the exact panel ADMIXTURE read; .Q rows follow its order)
        popmap    (popmap_qc.tsv: FID IID POP, the checked population map)
        q_<K>     (<panel>.<K>.Q for every K in admixture_k_min..admixture_k_max)

The K shown by default has the lowest CV error; a tie goes to the smaller K. report_admixture_k
adds other K. A .Q file carries no IDs: its rows are the .fam rows in order, so the check is that
the file was written for that panel (ADMIXTURE names it <bed stem>.<K>.Q) and has one row per
animal.
"""
import math
import os

import numpy as np

from ..inputs import read_tsv, to_float_column, to_int
from ..model import FAILED_CHECK, MISSING, SKIPPED, CheckFailed, Figure, Section, Table
from ..plots import admixture as adm_plots
from ..plots import style
from .populations import read_tsv_noheader

Q_TOLERANCE = 1e-4   # ADMIXTURE writes 6 decimals; a row must sum to 1 within this
RANGE_EPS = 1e-9


def parse_requested(value):
    if value in (None, "", False):
        return []
    out = []
    for item in str(value).split(","):
        item = item.strip()
        if item:
            out.append(to_int(item, "report_admixture_k"))
    return sorted(set(out))


def build(manifest):
    sec = Section("admixture", "ADMIXTURE")
    conf = manifest.section("admixture")
    files = conf.get("files", {})
    for role in files:
        sec.sources[role] = manifest.file_name("admixture", role)
    if not conf.get("enabled", True):
        sec.set_state(SKIPPED, f"Not run: {conf.get('skip_param') or 'skip_admixture'} = true.")
        sec.sources = {}
        return sec
    absent = [r for r in ("cv", "fam", "popmap") if manifest.path("admixture", r) is None]
    if absent:
        sec.set_state(MISSING, "expected output not found: " +
                      ", ".join(manifest.file_name("admixture", r) or r for r in absent))
        return sec
    try:
        _build(sec, manifest, conf)
    except CheckFailed as err:
        sec.figures = []
        sec.tables = []
        sec.set_state(FAILED_CHECK, str(err))
    except _Missing as err:
        sec.figures = []
        sec.tables = []
        sec.set_state(MISSING, str(err))
    return sec


class _Missing(Exception):
    pass


def read_cv(path, k_min, k_max):
    cv = read_tsv(path)
    if not {"K", "CV_Error"}.issubset(cv.columns):
        raise CheckFailed("cv_errors.tsv: expected columns K, CV_Error")
    ks = [to_int(k, "cv_errors.tsv K") for k in cv["K"]]
    errs = list(to_float_column(cv["CV_Error"], "cv_errors.tsv CV_Error"))
    if len(set(ks)) != len(ks):
        raise CheckFailed("cv_errors.tsv: a K appears twice")
    for k, e in zip(ks, errs):
        if e is None or not math.isfinite(e) or e < 0:
            raise CheckFailed(f"cv_errors.tsv: K = {k} has no valid CV error")
        if not (k_min <= k <= k_max):
            raise CheckFailed(f"cv_errors.tsv: K = {k} is outside admixture_k_min..admixture_k_max ({k_min}..{k_max})")
    absent = [k for k in range(k_min, k_max + 1) if k not in ks]
    if absent:
        raise CheckFailed(f"cv_errors.tsv has no CV error for K = {', '.join(map(str, absent))} "
                          f"(expected every K in {k_min}..{k_max})")
    return dict(sorted(zip(ks, errs)))


def read_q(path, k, n_animals, fam_stem):
    name = os.path.basename(path)
    if name != f"{fam_stem}.{k}.Q":
        raise CheckFailed(f"{name} was not written for the panel ADMIXTURE read ({fam_stem}.fam): "
                          f"expected {fam_stem}.{k}.Q")
    rows = []
    with open(path) as handle:
        for i, line in enumerate(handle, start=1):
            parts = line.split()
            if not parts:
                continue
            if len(parts) != k:
                raise CheckFailed(f"{name} row {i} has {len(parts)} columns, expected K = {k}")
            try:
                rows.append([float(p) for p in parts])
            except ValueError:
                raise CheckFailed(f"{name} row {i}: a value is not a number")
    q = np.array(rows, dtype=float).reshape(-1, k)
    if len(q) != n_animals:
        raise CheckFailed(f"{name} has {len(q)} rows, the panel ADMIXTURE read has {n_animals} animals")
    if not np.isfinite(q).all():
        raise CheckFailed(f"{name}: a value is not finite")
    bad = np.where((q < -RANGE_EPS) | (q > 1 + RANGE_EPS))
    if len(bad[0]):
        raise CheckFailed(f"{name} row {bad[0][0] + 1}: proportion {q[bad[0][0], bad[1][0]]} is outside [0, 1]")
    sums = q.sum(axis=1)
    off = np.where(np.abs(sums - 1.0) > Q_TOLERANCE)[0]
    if len(off):
        raise CheckFailed(f"{name} row {off[0] + 1}: ancestry proportions sum to {sums[off[0]]:.6f}, "
                          f"not 1 within {Q_TOLERANCE:g}")
    return q, float(np.abs(sums - 1.0).max())


def _build(sec, manifest, conf):
    params = manifest.params
    k_min, k_max = int(params.get("admixture_k_min")), int(params.get("admixture_k_max"))
    requested = parse_requested(params.get("report_admixture_k"))
    panel = conf.get("panel", "pruned")

    cv = read_cv(manifest.path("admixture", "cv"), k_min, k_max)
    best_err = min(cv.values())
    tied = [k for k, e in cv.items() if abs(e - best_err) <= 1e-12]
    best_k = min(tied)

    out_of_range = [k for k in requested if not (k_min <= k <= k_max)]
    if out_of_range:
        raise CheckFailed(f"report_admixture_k asks for K = {', '.join(map(str, out_of_range))}, "
                          f"outside admixture_k_min..admixture_k_max ({k_min}..{k_max})")

    fam_path = manifest.path("admixture", "fam")
    fam = read_tsv_noheader(fam_path)
    fam_stem = os.path.basename(fam_path)[:-4] if fam_path.endswith(".fam") else os.path.basename(fam_path)
    keys = list(zip(fam[0], fam[1]))

    pm = read_tsv(manifest.path("admixture", "popmap"))
    pm.columns = [c.lstrip("#") for c in pm.columns]
    if not {"IID", "POP"}.issubset(pm.columns):
        raise CheckFailed("population map: expected columns FID IID POP")
    pop_of = dict(zip(zip(pm.get("FID", pm["IID"]), pm["IID"]), pm["POP"]))
    unknown = [k for k in keys if k not in pop_of]
    if unknown:
        raise CheckFailed(f"{len(unknown)} ADMIXTURE animals are not in the population map, e.g. {unknown[0]}")
    pops = [pop_of[k] for k in keys]

    shown = sorted(set([best_k] + requested))
    q_by_k, max_dev = {}, {}
    for k in range(k_min, k_max + 1):
        path = manifest.path("admixture", f"q_{k}")
        if path is None:
            if k in shown:
                raise _Missing(f"expected output not found: {manifest.file_name('admixture', f'q_{k}') or f'{fam_stem}.{k}.Q'}"
                               f" (K = {k} is {'the lowest-CV K' if k == best_k else 'requested by report_admixture_k'})")
            continue
        q_by_k[k], max_dev[k] = read_q(path, k, len(fam), fam_stem)

    sec.numbers.update({
        "panel": panel,
        "n_animals": len(fam),
        "k_range": [k_min, k_max],
        "cv_error": {str(k): e for k, e in cv.items()},
        "lowest_cv_k": best_k,
        "lowest_cv_error": best_err,
        "tied_k": tied,
        "requested_k": requested,
        "k_shown": shown,
        "q_files_checked": sorted(q_by_k),
        "q_row_sum_max_deviation": {str(k): v for k, v in max_dev.items()},
        "q_tolerance": Q_TOLERANCE,
        "cv_folds": params.get("admixture_cv"),
        "seed": params.get("admixture_seed"),
    })

    tie_text = ""
    if len(tied) > 1:
        tie_text = (f" K = {', '.join(map(str, tied))} share the lowest CV error ({best_err:g}); "
                    f"the smaller, K = {best_k}, is shown.")
        sec.warnings.append(f"CV error tie between K = {', '.join(map(str, tied))}; K = {best_k} (the smaller) is shown.")
    sec.paragraphs.append(
        f"ADMIXTURE ran for K = {k_min} to {k_max} on the {panel} panel ({style.fmt_int(len(fam))} animals)"
        + (f", with {params.get('admixture_cv')}-fold cross-validation" if params.get("admixture_cv") else "")
        + f". The lowest cross-validation error is {best_err:g} at K = {best_k}.{tie_text}"
        + " The lowest CV error is a guide to a K that predicts held-out genotypes well; it is not evidence "
          "that the sample descends from that many ancestral populations.")
    if requested:
        sec.paragraphs.append("Also shown, as requested by report_admixture_k: K = "
                              + ", ".join(map(str, requested)) + ".")
    sec.paragraphs.append(
        f"Each .Q file was checked against the panel ADMIXTURE read: one row per animal in its order, K columns, "
        f"proportions in [0, 1], each row summing to 1 within {Q_TOLERANCE:g}.")

    sec.figures.append(Figure(
        "admixture_cv", adm_plots.cv_curve(cv, best_k),
        "Cross-validation error by K. The marked point is the lowest (a tie goes to the smaller K)."))
    for k in shown:
        label = "lowest CV error" if k == best_k else "requested"
        sec.figures.append(Figure(
            f"admixture_K{k}", adm_plots.ancestry_bars(q_by_k[k], pops, k, label),
            f"Ancestry proportions at K = {k} ({label}), one bar per animal, grouped by population. "
            "Component colours are arbitrary and not matched between K."))

    sec.tables.append(Table("Cross-validation error", ["K", "CV error", ""],
                            [[str(k), f"{e:g}", "lowest" if k == best_k else ("tie" if k in tied else "")]
                             for k, e in cv.items()]))
    q = q_by_k[best_k]
    order = sorted(set(pops), key=lambda p: (-pops.count(p), p))
    arr_pops = np.array(pops)
    rows = []
    for pop in order:
        mean = q[arr_pops == pop].mean(axis=0)
        rows.append([pop, str(int((arr_pops == pop).sum()))] + [f"{v:.3f}" for v in mean])
    sec.tables.append(Table(f"Mean ancestry per population at K = {best_k}", ["Population", "Animals"]
                            + [f"Q{i}" for i in range(1, best_k + 1)], rows))
