#!/usr/bin/env python3
"""Pick the best of several TreeMix runs and write the likelihood tables.

Nextflow template. Values in dollar-brace form are filled in by Nextflow before the
script runs. The script never uses a dollar sign or a backslash itself.

Inputs (staged by the module):
  runs/   all files of the final runs (same m, different replicates):
          .llik .treeout.gz .vertices.gz .edges.gz .cov.gz .modelcov.gz [.covse.gz] .log
  sweep/  optional: .llik and .log files of the sweep runs (only used for the table)

For each run the script reads
  m, ln(likelihood)  from the last "Exiting ln(likelihood) with N migration events: L" line of .llik
  seed               from the "SEED: n" line TreeMix prints to its log
  replicate          from the run name (".r<number>" at the end), else the order of the files

Best run = the final run with the highest ln(likelihood). On a tie the lowest replicate wins,
and the tie is reported.

Outputs (PREFIX = task.ext.prefix, default meta.id):
  PREFIX.likelihoods.tsv      stage, run, m, replicate, seed, ln_likelihood, is_best
  PREFIX.selection.json       best run, m and where it came from, replicate spread
  PREFIX.best.nwk             tree of the best run (first line of its .treeout.gz)
  PREFIX.migration_edges.tsv  migration edges of the best run (from its .treeout.gz)
  best/PREFIX.best.*          copies of all files of the best run, for plotting
"""

import gzip
import json
import os
import shutil
import statistics

DATASET = "${meta.id}"
PREFIX = "${task.ext.prefix ?: meta.id}"
M_SOURCE = "${meta.m_source ?: ''}"

TAB = chr(9)
NL = chr(10)
EXTS = [".llik", ".treeout.gz", ".vertices.gz", ".edges.gz", ".cov.gz", ".modelcov.gz", ".covse.gz", ".log"]


def read_llik(path):
    m, value = None, None
    with open(path) as handle:
        for line in handle:
            if line.startswith("Exiting"):
                words = line.split()
                if "with" in words:
                    m = int(words[words.index("with") + 1])
                value = float(line.rsplit(":", 1)[1])
    if value is None:
        raise SystemExit("ERROR: no 'Exiting ln(likelihood)' line in " + path + "; did TreeMix finish?")
    return m, value


def read_seed(path):
    if not os.path.exists(path):
        return None
    with open(path, errors="replace") as handle:
        for line in handle:
            if line.strip().upper().startswith("SEED:"):
                try:
                    return int(line.split(":", 1)[1].strip())
                except ValueError:
                    return None
    return None


def replicate_from_name(name):
    tail = name.rsplit(".", 1)[-1]
    if tail.startswith("r") and tail[1:].isdigit():
        return int(tail[1:])
    return None


def collect(folder):
    if not os.path.isdir(folder):
        return []
    runs = []
    names = sorted(f[: -len(".llik")] for f in os.listdir(folder) if f.endswith(".llik"))
    for i, name in enumerate(names, 1):
        m, value = read_llik(os.path.join(folder, name + ".llik"))
        rep = replicate_from_name(name)
        runs.append({
            "run": name,
            "folder": folder,
            "m": m,
            "replicate": rep if rep is not None else i,
            "seed": read_seed(os.path.join(folder, name + ".log")),
            "ln_likelihood": value,
        })
    return runs


final_runs = collect("runs")
sweep_runs = collect("sweep")
if not final_runs:
    raise SystemExit("ERROR: no final TreeMix runs (.llik files) were staged in runs/")

m_values = sorted({r["m"] for r in final_runs})
if len(m_values) != 1:
    raise SystemExit("ERROR: the final runs have different m values: " + ", ".join(str(m) for m in m_values))

best_value = max(r["ln_likelihood"] for r in final_runs)
tied = sorted((r for r in final_runs if r["ln_likelihood"] == best_value), key=lambda r: r["replicate"])
best = tied[0]

# ----------------------------------------------------------------- likelihood table
with open(PREFIX + ".likelihoods.tsv", "w") as out:
    out.write(TAB.join(["stage", "run", "m", "replicate", "seed", "ln_likelihood", "is_best"]) + NL)
    for stage, runs in (("sweep", sweep_runs), ("final", final_runs)):
        for r in sorted(runs, key=lambda x: (x["m"], x["replicate"])):
            out.write(TAB.join([
                stage, r["run"], str(r["m"]), str(r["replicate"]),
                "" if r["seed"] is None else str(r["seed"]),
                repr(r["ln_likelihood"]),
                "true" if (stage == "final" and r is best) else "false",
            ]) + NL)

# ----------------------------------------------------------------- copy the best run
os.makedirs("best", exist_ok=True)
copied = []
for ext in EXTS:
    src = os.path.join("runs", best["run"] + ext)
    if os.path.exists(src):
        dst = os.path.join("best", PREFIX + ".best" + ext)
        shutil.copyfile(src, dst)
        copied.append(dst)

# ----------------------------------------------------------------- tree and migration edges
tree_line = ""
edges = []
treeout = os.path.join("runs", best["run"] + ".treeout.gz")
with gzip.open(treeout, "rt") as handle:
    lines = [line.strip() for line in handle if line.strip()]
if lines:
    tree_line = lines[0]
    for line in lines[1:]:
        parts = line.split()
        if len(parts) < 3:
            continue
        # TreeMix: weight, then statistics (jackknife estimate, SE, p-value; NA when not computed),
        # then the source subtree and the target subtree.
        numbers = parts[:-2]
        edges.append({
            "weight": numbers[0],
            "stats": " ".join(numbers[1:]),
            "from": parts[-2],
            "to": parts[-1],
        })
with open(PREFIX + ".best.nwk", "w") as out:
    out.write(tree_line + NL)
with open(PREFIX + ".migration_edges.tsv", "w") as out:
    out.write(TAB.join(["edge", "weight", "other_fields", "from_subtree", "to_subtree"]) + NL)
    for i, e in enumerate(edges, 1):
        out.write(TAB.join([str(i), e["weight"], e["stats"], e["from"], e["to"]]) + NL)

# ----------------------------------------------------------------- summary
values = [r["ln_likelihood"] for r in final_runs]
summary = {
    "dataset": DATASET,
    "m": m_values[0],
    "m_source": M_SOURCE if M_SOURCE else None,
    "n_final_runs": len(final_runs),
    "best_run": best["run"],
    "best_replicate": best["replicate"],
    "best_seed": best["seed"],
    "best_ln_likelihood": best_value,
    "tie": len(tied) > 1,
    "tied_runs": [r["run"] for r in tied] if len(tied) > 1 else [],
    "final_ln_likelihood_min": min(values),
    "final_ln_likelihood_max": max(values),
    "final_ln_likelihood_range": max(values) - min(values),
    "final_ln_likelihood_sd": statistics.stdev(values) if len(values) > 1 else None,
    "n_sweep_runs": len(sweep_runs),
    "n_migration_edges_in_tree": len(edges),
    "best_files": copied,
    "selection_rule": "highest final ln(likelihood); ties go to the lowest replicate",
}
with open(PREFIX + ".selection.json", "w") as out:
    out.write(json.dumps(summary, indent=2) + NL)

print("TreeMix selection for " + DATASET + ": m = " + str(m_values[0]) + ", best run " + best["run"] +
      " (ln L = " + repr(best_value) + ", " + str(len(final_runs)) + " runs)")

# ----------------------------------------------------------------- versions.yml
# Template scripts cannot use eval() outputs (those need a Bash script), so the version is written here.
import platform
with open("versions.yml", "w") as handle:
    handle.write('"${task.process}":' + chr(10) + "    python: " + platform.python_version() + chr(10))
