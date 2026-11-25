"""TreeMix section.

Reads:  prep_json       (*.treemix_prep.json: how the allele-count input was built)
        validate_json   (*.treemix_validate.json: the pre-run checks on that input)
        optm_status     (*.optm_status.json: always written, including when OptM failed)
        likelihoods     (*.likelihoods.tsv, optional: stage, run, m, replicate, seed,
                         ln_likelihood, is_best, one row per sweep and final run; the sweep rows
                         are tabulated as m x replicate, see _sweep_table)
        selection       (*.selection.json, optional: the chosen run and its spread)
        migration_edges (*.migration_edges.tsv, optional: the edges of the best tree)
        tree_png        (*.tree.png, optional: the tree as the plotting module drew it)
        residuals_png   (*.residuals.png, optional)

The chain can stop part way and still have something worth reporting: OptM is the step most
likely to fail, and when it does the sweep has already run and its likelihoods are on disk.
This section therefore reports whatever stage was reached, and says plainly where it stopped,
rather than treating a missing tree as a missing output.

A positive ln(likelihood) is a valid TreeMix result. It is a density, not a probability, so it
is not capped at 1 and its logarithm is not capped at 0. No run is excluded here for being
positive.
"""
import json

import numpy as np

from ..inputs import read_tsv
from ..model import FAILED_CHECK, MISSING, SKIPPED, CheckFailed, Figure, Section, Table
from ..plots import style
from ..plots import treemix as tm_plots


def build(manifest):
    sec = Section("treemix", "Population history (TreeMix)")
    conf = manifest.section("treemix")
    for role in ("prep_json", "validate_json", "optm_status", "likelihoods", "selection",
                 "migration_edges", "tree_png", "residuals_png"):
        sec.sources[role] = manifest.file_name("treemix", role)

    if not conf.get("enabled", True):
        param = conf.get("skip_param") or "skip_treemix"
        sec.set_state(SKIPPED, f"TreeMix not run ({param} = true).")
        return sec

    if manifest.path("treemix", "prep_json") is None:
        sec.set_state(MISSING, "expected output not found: " +
                      (manifest.file_name("treemix", "prep_json") or "*.treemix_prep.json"))
        return sec
    try:
        _build(sec, manifest)
    except CheckFailed as err:
        sec.figures = []
        sec.set_state(FAILED_CHECK, str(err))
    return sec


def _load(manifest, role):
    path = manifest.path("treemix", role)
    if path is None:
        return None
    with open(path) as handle:
        return json.load(handle)


def _build(sec, manifest):
    prep = _load(manifest, "prep_json")
    validate = _load(manifest, "validate_json")
    status = _load(manifest, "optm_status")
    selection = _load(manifest, "selection")

    pops = prep.get("populations") or []
    sec.numbers.update({
        "n_populations": prep.get("n_populations"),
        "populations": pops,
        "n_snps_written": prep.get("n_snps_written"),
        "n_snps_in": prep.get("n_snps_in"),
        "n_snps_dropped_low_animals": prep.get("n_snps_dropped_low_animals"),
        "n_snps_monomorphic_written": prep.get("n_snps_monomorphic_written"),
    })
    text = (f"TreeMix was given {style.fmt_int(prep.get('n_snps_written') or 0)} markers across "
            f"{prep.get('n_populations')} populations ({', '.join(pops[:10])}"
            + (" ..." if len(pops) > 10 else "") + ").")
    dropped = prep.get("n_snps_dropped_low_animals") or 0
    if dropped:
        text += (f" {style.fmt_int(dropped)} markers were left out because too few animals carried a "
                 f"call in some population.")
    sec.paragraphs.append(text)

    if validate:
        sec.numbers["validate_status"] = validate.get("status")
        sec.numbers["validate_message"] = validate.get("message")
        sec.numbers["root"] = validate.get("root")
        if validate.get("status") not in (None, "OK", "PASS"):
            sec.warnings.append(f"Input check: {validate.get('status')}: {validate.get('message')}.")
        if not validate.get("root"):
            sec.warnings.append(
                "No root was set, so TreeMix placed the root itself. The TreeMix manual advises "
                "choosing a root before adding migration edges, because the edges are read relative "
                "to it.")

    # --- the sweep
    by_m, m_opt = _sweep(sec, manifest, status)

    # --- what OptM did
    if status is None:
        # A migration count given with --treemix_m is not a failure: OptM is not asked to run at
        # all, so there is no status file to find and nothing is missing.
        user_m = manifest.params.get("treemix_m")
        if user_m is not None:
            sec.numbers["selected_m_source"] = "user"
            sec.paragraphs.append(
                f"The migration count was set directly with --treemix_m {user_m}, so OptM was not "
                f"run and no sweep was needed. Nothing here chose m; the tree below is the fit at "
                f"the value that was asked for.")
        else:
            sec.set_state(MISSING, "expected output not found: *.optm_status.json")
            return
    else:
        sec.numbers.update({
            "optm_status": status.get("status"),
            "optm_method": status.get("method"),
            "optm_m_opt": status.get("m_opt"),
            "optm_message": status.get("message"),
            "optm_m_values": status.get("m_values"),
            "optm_runs_per_m": status.get("runs_per_m"),
        })
    if status is not None and (status.get("status") != "ok" or status.get("m_opt") is None):
        sec.alerts.append(
            f"OptM did not choose a migration count: {status.get('message')}. "
            f"{status.get('guidance') or ''}".strip())
        text = (f"The sweep ran, but OptM could not pick a migration count with the "
                f"'{status.get('method')}' method, so no final tree was built.")
        if by_m:
            text += (" The sweep likelihoods are shown above and can be read directly, or a value "
                     "can be set with --treemix_m to skip the choice.")
        else:
            text += (" The likelihood of each sweep run is published under treemix/<dataset>/sweep/ "
                     "as one .llik file per run, and a migration count can be set with --treemix_m "
                     "to skip the choice. A sweep over too few migration counts is the usual cause: "
                     "the method fits a breakpoint and needs more than a handful of values of m.")
        sec.paragraphs.append(text)
        return
    if status is not None:
        sec.paragraphs.append(
            f"OptM chose m = {status.get('m_opt')} with the '{status.get('method')}' method.")

    # --- the selected tree
    if selection is None:
        sec.paragraphs.append("No final run was selected, so no tree is shown.")
        return
    sec.numbers.update({
        "selected_m": selection.get("m"),
        "best_run": selection.get("best_run"),
        "best_ln_likelihood": selection.get("best_ln_likelihood"),
        "n_final_runs": selection.get("n_final_runs"),
        "final_ln_likelihood_range": selection.get("final_ln_likelihood_range"),
        "n_migration_edges_in_tree": selection.get("n_migration_edges_in_tree"),
        "tie": selection.get("tie"),
    })
    spread = selection.get("final_ln_likelihood_range")
    text = (f"Of {selection.get('n_final_runs')} final runs at m = {selection.get('m')}, "
            f"{selection.get('best_run')} had the highest ln(likelihood), "
            f"{_num(selection.get('best_ln_likelihood'))}.")
    if spread is not None:
        text += (f" The final runs spread over {_num(spread)} in ln(likelihood); a wide spread means "
                 f"the search landed in different optima and the tree should be read with care.")
    sec.paragraphs.append(text)
    if selection.get("tie"):
        sec.warnings.append(
            f"{len(selection.get('tied_runs') or [])} final runs tie on ln(likelihood); the lowest "
            f"replicate was taken. The tree shown is one of several equally good fits.")

    for role, title, caption in (
        ("tree_png", "Maximum-likelihood tree with migration edges",
         "The tree of the selected run, drawn by the pipeline's TreeMix plotting step. Arrows are "
         "migration edges, coloured by the weight of the migration."),
        ("residuals_png", "Residuals of the fitted model",
         "Residual covariance between pairs of populations. Pairs that stay strongly positive are "
         "worse fitted than the tree alone can explain, which is where a further migration edge "
         "would go."),
    ):
        path = manifest.path("treemix", role)
        if path is not None:
            sec.figures.append(Figure(f"treemix_{role[:-4]}", tm_plots.image(path, title), caption))

    edges_path = manifest.path("treemix", "migration_edges")
    if edges_path is not None:
        edges = read_tsv(edges_path)
        if len(edges) and {"edge", "weight"}.issubset(edges.columns):
            sec.tables.append(Table(
                "Migration edges of the selected tree",
                list(edges.columns),
                [[str(v) for v in row] for row in edges.values.tolist()],
                note="Weight is the fraction of ancestry the edge carries, as TreeMix reports it."))
            sec.numbers["migration_edge_weights"] = [
                _safe_float(w) for w in edges["weight"].tolist()]


def _sweep(sec, manifest, status):
    """The likelihood of every sweep run, read from likelihoods.tsv when the selection step got
    far enough to write it. Returns ({m: [values]}, chosen m or None)."""
    m_opt = (status or {}).get("m_opt")
    path = manifest.path("treemix", "likelihoods")
    if path is None:
        return {}, m_opt
    table = read_tsv(path)
    needed = {"stage", "m", "ln_likelihood"}
    if not needed.issubset(table.columns):
        raise CheckFailed(f"likelihoods.tsv: missing columns {sorted(needed - set(table.columns))}")
    sweep = table[table["stage"] == "sweep"]
    if not len(sweep):
        return {}, m_opt
    by_m = {}
    by_m_rep = {}
    non_finite = []
    has_rep = "replicate" in sweep.columns
    for _i, row in sweep.iterrows():
        try:
            m = int(row["m"])
            value = float(row["ln_likelihood"])
        except (TypeError, ValueError):
            raise CheckFailed(f"likelihoods.tsv: m '{row['m']}' or ln_likelihood "
                              f"'{row['ln_likelihood']}' is not a number")
        if np.isfinite(value):
            by_m.setdefault(m, []).append(value)
        else:
            non_finite.append((m, row.get("run")))
        if has_rep:
            try:
                rep = int(row["replicate"])
            except (TypeError, ValueError):
                raise CheckFailed(f"likelihoods.tsv: replicate '{row['replicate']}' is not a "
                                  f"whole number")
            if rep in by_m_rep.setdefault(m, {}):
                raise CheckFailed(f"likelihoods.tsv: two sweep runs at m = {m} share "
                                  f"replicate {rep}")
            by_m_rep[m][rep] = value

    positive = sum(1 for values in by_m.values() for v in values if v > 0)
    n_runs = len(sweep)
    sec.numbers["n_sweep_runs"] = n_runs
    sec.numbers["n_sweep_runs_positive_ln_likelihood"] = positive
    sec.numbers["n_sweep_runs_non_finite_ln_likelihood"] = len(non_finite)
    # Only finite runs are averaged. A non-finite one would make the mean non-finite, and
    # report_data.json has to stay valid JSON: Python writes a bare NaN, which no strict JSON
    # reader accepts, and the pipeline parses this file after the report is written.
    sec.numbers["sweep_mean_ln_likelihood_by_m"] = {
        str(m): round(float(np.mean(v)), 4) for m, v in sorted(by_m.items()) if v}
    if non_finite:
        runs = ", ".join(str(run) for _m, run in non_finite[:5])
        sec.warnings.append(
            f"{len(non_finite)} of {n_runs} sweep runs returned a non-finite ln(likelihood) "
            f"({runs}{' ...' if len(non_finite) > 5 else ''}). TreeMix did not converge on those "
            f"runs; they are left out of the mean, of the plot and of OptM's input, and their "
            f"cells in the table below read 'nan'.")

    sec.figures.append(Figure(
        "treemix_sweep_likelihood", tm_plots.sweep_likelihood(by_m, m_opt),
        "Every sweep run, placed by the migration count it was run with and the ln(likelihood) it "
        "reached. The black line joins the mean at each m."))
    if by_m_rep:
        _sweep_table(sec, by_m_rep, m_opt, status)
    if positive:
        sec.paragraphs.append(
            f"{positive} of {sum(len(v) for v in by_m.values())} sweep runs reached a positive "
            f"ln(likelihood). That is a valid TreeMix result, because the likelihood it reports is a "
            f"density rather than a probability, and those runs are kept.")
    return by_m, m_opt


def _sweep_table(sec, by_m_rep, m_opt, status):
    """The sweep as a matrix: one row per migration count, one column per replicate run, and the
    replicate that reached the highest ln(likelihood) at that m named in the last column.

    The cells are left as plain numbers so the renderer keeps the columns right-aligned; the
    winner is named rather than starred for the same reason. A replicate that produced no value
    at some m leaves its cell empty, which is visible rather than silently averaged away.
    """
    reps = sorted({rep for row in by_m_rep.values() for rep in row})
    columns = ["m"] + [f"r{rep}" for rep in reps] + ["best"]
    rows = []
    best_by_m = {}
    for m in sorted(by_m_rep):
        values = by_m_rep[m]
        # A run TreeMix did not finish cannot be the best one, so the winner is chosen among the
        # finite values only. Its cell still shows 'nan' rather than being blanked, because a run
        # that failed to converge is a result worth seeing.
        finite = [rep for rep in sorted(values) if np.isfinite(values[rep])]
        best_rep = max(finite, key=lambda rep: values[rep]) if finite else None
        best_by_m[str(m)] = None if best_rep is None else f"r{best_rep}"
        cells = [str(m)]
        for rep in reps:
            cells.append("" if rep not in values else f"{values[rep]:.3f}")
        cells.append("" if best_rep is None else f"r{best_rep}")
        rows.append(cells)

    note = ("One row per migration count, one column per replicate run; the value is the "
            "ln(likelihood) that run reached, or 'nan' for a run TreeMix did not converge on. "
            "'best' names the replicate with the highest finite ln(likelihood) at that m; on a "
            "tie the lowest replicate is named. ")
    if m_opt is not None:
        note += (f"OptM chose m = {m_opt}"
                 + (f" with the '{status.get('method')}' method. " if (status or {}).get("method")
                    else ". "))
    else:
        note += "OptM did not choose an m from this sweep. "
    note += ("ln(likelihood) rises with m for a mechanical reason, more migration edges always fit "
             "the data at least as well, so the highest row is not the best model; that is the "
             "choice OptM makes.")
    sec.tables.append(Table(
        "Sweep ln(likelihood) by migration count and replicate", columns, rows, note=note))
    # null, not NaN: report_data.json must stay valid JSON (see the note on the mean above).
    sec.numbers["sweep_ln_likelihood_by_m_replicate"] = {
        str(m): {str(rep): (round(float(v), 4) if np.isfinite(v) else None)
                 for rep, v in sorted(row.items())}
        for m, row in sorted(by_m_rep.items())}
    sec.numbers["sweep_best_replicate_by_m"] = best_by_m


def _num(value):
    if value is None:
        return "n/a"
    return f"{float(value):.3f}"


def _safe_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
