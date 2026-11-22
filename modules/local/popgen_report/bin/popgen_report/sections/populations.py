"""Populations section.

Reads:  popmap_json  (popmap_qc.json from the population-map check, run before any genotype analysis)
        sizes        (population_sizes.tsv: POP, n_animals, treemix kept/excluded)
        report       (popmap_qc_report.tsv: level, check, detail, action)
        popmap       (popmap_qc.tsv: FID IID POP, the checked map)
        qc_fam       (the .fam after genotype QC; the input .fam when QC is skipped)

Population sizes in the check are counted on the input, before genotype QC; the figure
shows both the input and the post-QC count per population.
"""
import json

from ..inputs import read_tsv, to_int
from ..model import FAILED_CHECK, MISSING, CheckFailed, Figure, Section, Table
from ..plots import populations as pop_plots
from ..plots import style


def build(manifest, qc_enabled):
    sec = Section("populations", "Populations")
    roles = ("popmap_json", "sizes", "report", "popmap", "qc_fam")
    for role in roles:
        sec.sources[role] = manifest.file_name("populations", role)
    required = ("popmap_json", "sizes", "popmap")
    absent = [r for r in required if manifest.path("populations", r) is None]
    if absent:
        sec.set_state(MISSING, "expected output not found: " +
                      ", ".join(manifest.file_name("populations", r) or r for r in absent))
        return sec
    try:
        _build(sec, manifest, qc_enabled)
    except CheckFailed as err:
        sec.figures = []
        sec.set_state(FAILED_CHECK, str(err))
    return sec


def _build(sec, manifest, qc_enabled):
    with open(manifest.path("populations", "popmap_json")) as handle:
        check = json.load(handle)
    sizes = read_tsv(manifest.path("populations", "sizes"))
    if not {"POP", "n_animals"}.issubset(sizes.columns):
        raise CheckFailed("population_sizes.tsv: expected columns POP, n_animals")
    pm = read_tsv(manifest.path("populations", "popmap"))
    pm.columns = [c.lstrip("#") for c in pm.columns]
    if not {"IID", "POP"}.issubset(pm.columns):
        raise CheckFailed("population map: expected columns FID IID POP")

    n_input = {row["POP"]: to_int(row["n_animals"], f"population size of {row['POP']}") for _, row in sizes.iterrows()}
    total = sum(n_input.values())
    if total != len(pm):
        raise CheckFailed(f"population sizes sum to {total}, the checked population map has {len(pm)} animals")
    counted = pm.groupby("POP").size().to_dict()
    if counted != n_input:
        diff = sorted(set(counted.items()) ^ set(n_input.items()))[:3]
        raise CheckFailed(f"population sizes do not match the population map, e.g. {diff}")

    n_after = None
    fam_path = manifest.path("populations", "qc_fam")
    if fam_path is not None:
        fam = read_tsv_noheader(fam_path)
        key = list(zip(pm.get("FID", pm["IID"]), pm["IID"]))
        pop_of = dict(zip(key, pm["POP"]))
        unknown = [k for k in zip(fam[0], fam[1]) if k not in pop_of]
        if unknown:
            raise CheckFailed(f"{len(unknown)} animals after QC are not in the population map, e.g. {unknown[0]}")
        n_after = {}
        for k in zip(fam[0], fam[1]):
            n_after[pop_of[k]] = n_after.get(pop_of[k], 0) + 1
        for pop, n in n_after.items():
            if n > n_input.get(pop, 0):
                raise CheckFailed(f"population {pop} has more animals after QC ({n}) than in the input ({n_input.get(pop, 0)})")

    treemix_col = "treemix" if "treemix" in sizes.columns else None
    treemix_min = check.get("min_animals_per_population_treemix")
    excluded = list(check.get("populations_excluded_treemix", []))
    rows = [(pop, n, (n_after or {}).get(pop, 0) if n_after is not None else None) for pop, n in n_input.items()]

    sec.numbers.update({
        "check_status": check.get("status"),
        "check_message": check.get("message"),
        "n_populations": len(n_input),
        "n_animals_input": total,
        "n_animals_after_qc": None if n_after is None else sum(n_after.values()),
        "n_stop": check.get("n_stop"),
        "n_warn": check.get("n_warn"),
        "treemix_min_animals": treemix_min,
        "populations_excluded_from_treemix": excluded,
        "animals_per_population": {pop: {"input": n, "after_qc": a} for pop, n, a in rows},
    })
    emptied = [pop for pop, n, a in rows if a == 0 and n > 0] if n_after is not None else []
    sec.numbers["populations_emptied_by_qc"] = emptied

    after_label = "after genotype QC" if qc_enabled else "analysed (QC not run)"
    sec.figures.append(Figure(
        "populations_sizes", pop_plots.population_sizes(rows, treemix_min, after_label),
        "Animals per population in the input (grey) and " + after_label + " (blue). The dashed line is the "
        "minimum the population-map check requires for TreeMix; populations below it stay in PCA and "
        "ADMIXTURE plots."))

    text = (f"{len(n_input)} populations and {style.fmt_int(total)} animals passed the population-map check "
            f"(status {check.get('status')}: {check.get('message')}).")
    if n_after is not None and qc_enabled:
        text += f" After genotype QC, {style.fmt_int(sum(n_after.values()))} animals remain."
    sec.paragraphs.append(text)
    if excluded:
        sec.paragraphs.append(
            f"{len(excluded)} populations have fewer than {treemix_min} animals and are left out of TreeMix: "
            + ", ".join(excluded[:20]) + (" ..." if len(excluded) > 20 else "") + ".")
    if emptied:
        sec.warnings.append(f"Genotype QC removed every animal of {len(emptied)} population(s): {', '.join(emptied)}.")

    report_path = manifest.path("populations", "report")
    if report_path is not None:
        rep = read_tsv(report_path)
        if {"level", "check", "detail"}.issubset(rep.columns) and len(rep):
            grouped = rep.groupby(["level", "check"], sort=True)
            table_rows = []
            for (level, name), grp in grouped:
                examples = "; ".join(grp["detail"].head(3))
                table_rows.append([level, name, str(len(grp)), examples + (" ..." if len(grp) > 3 else "")])
                if level == "WARN":
                    sec.warnings.append(f"Population map: {len(grp)} x {name} (e.g. {grp['detail'].iloc[0]}).")
            sec.tables.append(Table("Population-map check messages", ["Level", "Check", "Count", "Examples"], table_rows))
    sec.tables.append(Table(
        "Animals per population", ["Population", "Input", after_label.capitalize()] + (["TreeMix"] if treemix_col else []),
        [[pop, str(n), "" if a is None else str(a)] + ([sizes.set_index("POP").loc[pop, treemix_col]] if treemix_col else [])
         for pop, n, a in sorted(rows, key=lambda r: (-r[1], r[0]))]))


def read_tsv_noheader(path):
    import pandas as pd
    fam = pd.read_csv(path, sep=r"\s+", header=None, dtype=str, keep_default_na=False)
    if fam.shape[1] < 2:
        raise CheckFailed(f"{path}: not a PLINK .fam file")
    return fam
