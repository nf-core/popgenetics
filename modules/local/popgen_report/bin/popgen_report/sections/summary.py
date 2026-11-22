"""Summary section: headline counts and the state of every analysis, from the other sections."""
from ..model import Section, Table
from ..plots import style

STATE_TEXT = {"ran": "Ran", "skipped": "Skipped", "missing": "Missing output", "failed_check": "Failed check"}


def build(manifest, sections):
    sec = Section("summary", "Summary")
    by_key = {s.key: s for s in sections}
    qc = by_key.get("qc")
    pops = by_key.get("populations")
    rows = []
    if qc and "input" in qc.numbers:
        inp = qc.numbers["input"]
        rows.append(["Input", style.fmt_int(inp["variants"]) + " variants", style.fmt_int(inp["animals"]) + " animals"])
        if "after_qc" in qc.numbers and qc.state != "skipped":
            aq = qc.numbers["after_qc"]
            rows.append(["After genotype QC", style.fmt_int(aq["variants"]) + " variants", style.fmt_int(aq["animals"]) + " animals"])
        if "after_ld_pruning" in qc.numbers:
            lp = qc.numbers["after_ld_pruning"]
            rows.append(["After LD pruning", style.fmt_int(lp["variants"]) + " variants", style.fmt_int(lp["animals"]) + " animals"])
    if pops and "n_populations" in pops.numbers:
        rows.append(["Populations", str(pops.numbers["n_populations"]), ""])
    sec.numbers["headline"] = rows
    if rows:
        sec.tables.append(Table("Dataset", ["", "Variants / count", "Animals"], rows))

    sec.tables.append(Table(
        "Analyses", ["Analysis", "State", "Detail"],
        [[s.title, STATE_TEXT[s.state], s.reason] for s in sections]))
    sec.numbers["analyses"] = {s.key: s.state for s in sections}
    sec.numbers["counts"] = {state: sum(1 for s in sections if s.state == state) for state in STATE_TEXT}

    warnings = [(s.title, w) for s in sections for w in s.warnings]
    problems = [s for s in sections if s.state in ("missing", "failed_check")]
    if problems:
        sec.alerts.append(
            f"{len(problems)} analysis section(s) could not be reported in full: "
            + "; ".join(f"{s.title} ({STATE_TEXT[s.state].lower()}: {s.reason})" for s in problems)
            + ". Results from these sections are not shown and must not be read from this report.")
    if warnings:
        sec.tables.append(Table("Warnings", ["Section", "Warning"], [[t, w] for t, w in warnings]))
    sec.numbers["n_warnings"] = len(warnings)
    return sec
