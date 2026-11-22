#!/usr/bin/env python3
"""Check a popmap (FID IID POP) against a PLINK .fam file and write the checked copy.

Nextflow template. Values in dollar-brace form are filled in by Nextflow before the
script runs. The script never uses a dollar sign or a backslash itself.

Input popmap: three columns FID IID POP, separated by tabs or spaces.
  Lines starting with # are comments. A first line "FID IID POP" (any case) is read as a header.

Outputs (PREFIX = task.ext.prefix, default meta.id):
  PREFIX.popmap_qc.tsv         checked popmap: header "#FID IID POP", animals in .fam order
  PREFIX.popmap_qc_report.tsv  every problem found: level, check, detail, action
  PREFIX.population_sizes.tsv  POP, n_animals, treemix (included/excluded)
  PREFIX.treemix_within.txt    FID IID POP, no header, only populations with >= MIN_POP animals
  PREFIX.treemix_keep.txt      FID IID of those animals (for plink --keep)
  PREFIX.popmap_qc.json        status (PASS / WARN / FAIL) and counts

All problems are written to the report first. The script exits 0; the calling workflow
reads "status" from the JSON and stops the run on FAIL, so the report is always published.
"""

import json
from collections import Counter, OrderedDict

FAM = "${fam}"
POPGENETICS = "${popmap}"
DATASET = "${meta.id}"
PREFIX = "${task.ext.prefix ?: meta.id}"
ALLOW_DUPLICATE_IID = "${allow_duplicate_iid}".strip().lower() in ("true", "1", "yes")

TAB = chr(9)
NL = chr(10)
MIN_POP = 2  # populations with fewer animals are left out of TreeMix
SAFE = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-")

rows = []


def add(level, check, detail, action):
    rows.append((level, check, detail, action))


def strip_number_prefix(name):
    """'01_Najdi' -> 'najdi', '3-Najdi' -> 'najdi', 'Najdi' -> 'najdi'."""
    i = 0
    while i < len(name) and name[i].isdigit():
        i += 1
    rest = name[i:]
    if i and rest[:1] in ("_", "-", "."):
        rest = rest[1:]
    return rest.lower()


def is_number(text):
    try:
        float(text)
        return True
    except ValueError:
        return False


# ----------------------------------------------------------------- read .fam
fam_animals = []  # (FID, IID) in file order
iid_fids = {}
with open(FAM) as handle:
    for line in handle:
        fields = line.split()
        if len(fields) >= 2:
            fam_animals.append((fields[0], fields[1]))
            iid_fids.setdefault(fields[1], set()).add(fields[0])
fam_set = set(fam_animals)

for iid, fids in sorted(iid_fids.items()):
    if len(fids) > 1:
        level = "WARN" if ALLOW_DUPLICATE_IID else "STOP"
        action = ("Accepted because allow_duplicate_iid is true; animals are matched on FID + IID."
                  if ALLOW_DUPLICATE_IID else
                  "Make IIDs unique, or set allow_duplicate_iid: true if the same IID in different FIDs is intended.")
        add(level, "iid_in_several_fids", "IID " + iid + " is used with FIDs " + ", ".join(sorted(fids)), action)

# ----------------------------------------------------------------- read popmap
popmap = OrderedDict()  # (FID, IID) -> POP
seen_lines = Counter()
first_data = True
with open(POPGENETICS) as handle:
    for number, raw in enumerate(handle, 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        fields = line.split()
        if first_data and [f.upper() for f in fields] == ["FID", "IID", "POP"]:
            first_data = False
            add("NOTE", "header", "line " + str(number) + " read as the header FID IID POP", "")
            continue
        first_data = False
        if len(fields) != 3:
            add("STOP", "columns", "line " + str(number) + " has " + str(len(fields)) + " columns: " + line,
                "Each line must be FID IID POP. Population names cannot contain spaces.")
            continue
        fid, iid, pop = fields
        key = (fid, iid)
        seen_lines[key] += 1
        if seen_lines[key] == 2:
            add("STOP", "duplicate_animal", fid + " " + iid + " is listed more than once",
                "List each animal once.")
        if seen_lines[key] > 1:
            continue
        popmap[key] = pop

# ----------------------------------------------------------------- compare
missing = [a for a in fam_animals if a not in popmap]
for fid, iid in missing:
    add("STOP", "animal_missing", fid + " " + iid + " is in the .fam file but not in the popmap",
        "Add the animal to the popmap, or remove it from the PLINK set first.")

extra = [a for a in popmap if a not in fam_set]
for fid, iid in extra:
    add("WARN", "animal_not_in_fam", fid + " " + iid + " (" + popmap[(fid, iid)] + ") is in the popmap but not in the .fam file",
        "Ignored. Check the FID and IID spelling if this animal should be in the data.")

# populations of the animals that are in the .fam
sizes = Counter(popmap[a] for a in fam_animals if a in popmap)

for pop in sorted(sizes):
    bad = sorted(set(c for c in pop if c not in SAFE))
    if bad:
        add("STOP", "unsafe_population_name", repr(pop) + " contains " + " ".join(repr(c) for c in bad),
            "Use only letters, digits, dot, underscore and dash in population names.")
    if is_number(pop):
        add("WARN", "numeric_population_name", repr(pop) + " is a number",
            "Allowed, but plots and TreeMix output are easier to read with a name.")

for pop, n in sorted(sizes.items()):
    if n < MIN_POP:
        add("WARN", "small_population", pop + " has " + str(n) + " animal(s)",
            "Kept for PCA and ADMIXTURE plots; left out of TreeMix, which needs at least " + str(MIN_POP) + " animals per population.")

groups = {}
for pop in sizes:
    groups.setdefault(strip_number_prefix(pop), []).append(pop)
for key, names in sorted(groups.items()):
    if len(names) > 1:
        add("WARN", "similar_population_names", "these names differ only by a number prefix or case: " + ", ".join(sorted(names)),
            "Check whether they are the same population written two ways.")

if sizes and len(sizes) == sum(sizes.values()):
    add("WARN", "one_animal_per_population", "every animal is its own population",
        "Check that the third column holds the population, not an animal ID.")
if not popmap:
    add("STOP", "empty_popmap", "no animals found in the popmap", "Check the popmap path and format.")

# ----------------------------------------------------------------- write outputs
n_stop = sum(1 for r in rows if r[0] == "STOP")
n_warn = sum(1 for r in rows if r[0] == "WARN")
status = "FAIL" if n_stop else ("WARN" if n_warn else "PASS")

with open(PREFIX + ".popmap_qc_report.tsv", "w") as out:
    out.write(TAB.join(["level", "check", "detail", "action"]) + NL)
    order = {"STOP": 0, "WARN": 1, "NOTE": 2}
    for row in sorted(rows, key=lambda r: order[r[0]]):
        out.write(TAB.join(row) + NL)

with open(PREFIX + ".popmap_qc.tsv", "w") as out:
    out.write("#FID" + TAB + "IID" + TAB + "POP" + NL)
    for fid, iid in fam_animals:
        if (fid, iid) in popmap:
            out.write(TAB.join([fid, iid, popmap[(fid, iid)]]) + NL)

included = sorted(p for p, n in sizes.items() if n >= MIN_POP)
excluded = sorted(p for p, n in sizes.items() if n < MIN_POP)
with open(PREFIX + ".population_sizes.tsv", "w") as out:
    out.write(TAB.join(["POP", "n_animals", "treemix"]) + NL)
    for pop in sorted(sizes):
        out.write(TAB.join([pop, str(sizes[pop]), "included" if sizes[pop] >= MIN_POP else "excluded"]) + NL)

with open(PREFIX + ".treemix_within.txt", "w") as within, open(PREFIX + ".treemix_keep.txt", "w") as keep:
    for fid, iid in fam_animals:
        pop = popmap.get((fid, iid))
        if pop is not None and sizes[pop] >= MIN_POP:
            within.write(" ".join([fid, iid, pop]) + NL)
            keep.write(" ".join([fid, iid]) + NL)

stop_checks = sorted({r[1] for r in rows if r[0] == "STOP"})
summary = {
    "dataset": DATASET,
    "status": status,
    "message": ("STOP problems: " + ", ".join(stop_checks)) if stop_checks else "no STOP problems",
    "n_animals_fam": len(fam_animals),
    "n_animals_popmap": len(popmap),
    "n_animals_missing": len(missing),
    "n_animals_not_in_fam": len(extra),
    "n_populations": len(sizes),
    "min_animals_per_population_treemix": MIN_POP,
    "populations_treemix": included,
    "populations_excluded_treemix": excluded,
    "n_stop": n_stop,
    "n_warn": n_warn,
    "report": PREFIX + ".popmap_qc_report.tsv",
}
with open(PREFIX + ".popmap_qc.json", "w") as out:
    out.write(json.dumps(summary, indent=2) + NL)

print("Popmap check for " + DATASET + ": " + status + " (" + str(len(sizes)) + " populations, " +
      str(len(included)) + " used by TreeMix, " + str(n_stop) + " STOP, " + str(n_warn) + " WARN)")

# ----------------------------------------------------------------- versions.yml
# Template scripts cannot use eval() outputs (those need a Bash script), so the version is written here.
import platform
with open("versions.yml", "w") as handle:
    handle.write('"${task.process}":' + chr(10) + "    python: " + platform.python_version() + chr(10))
