#!/usr/bin/env python3
"""Check a TreeMix allele-count file before TreeMix runs.

Nextflow template. Values in dollar-brace form are filled in by Nextflow before the
script runs. The script never uses a dollar sign or a backslash itself.

STOP (status FAIL): fewer than 3 populations, repeated or unsafe population names,
  a line with the wrong number of fields, a field that is not "integer,integer",
  no SNPs, a population with no data at all, a root population that is not in the file,
  sites where a population is 0,0 (unless --allow-missing is in task.ext.args).
WARN: few SNP blocks for the chosen -k, a large m_max for the number of populations,
  0,0 sites when --allow-missing is set.
NOTE: no root set (TreeMix then places the root itself), -k > 1 needs genomic order.

The script exits 0; the calling workflow stops the run on FAIL, after the report is published.
"""

import gzip
import json
import shlex

TREEMIX = "${treemix}"
DATASET = "${meta.id}"
PREFIX = "${task.ext.prefix ?: meta.id}"
ROOT = "${root ?: ''}"
K = "${k ?: ''}"
M_MAX = "${m_max ?: ''}"
ARGS = "${task.ext.args ?: ''}"

TAB = chr(9)
NL = chr(10)
SAFE = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-")
MIN_BLOCKS = 500
ALLOW_MISSING = "--allow-missing" in shlex.split(ARGS)

rows = []


def add(level, check, detail, action):
    rows.append((level, check, detail, action))


def as_int(text, name):
    text = text.strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        add("STOP", name, name + " is " + repr(text) + ", not a whole number", "Give a whole number or leave it empty.")
        return None


k = as_int(K, "k")
m_max = as_int(M_MAX, "m_max")

populations = []
n_snps = 0
n_missing_sites = 0
bad_lines = 0
observed = []
with gzip.open(TREEMIX, "rt") as handle:
    populations = handle.readline().split()
    observed = [0] * len(populations)
    for number, line in enumerate(handle, 2):
        fields = line.split()
        if not fields:
            continue
        if len(fields) != len(populations):
            bad_lines += 1
            if bad_lines <= 20:
                add("STOP", "field_count", "line " + str(number) + " has " + str(len(fields)) + " fields, expected " +
                    str(len(populations)), "Each SNP line needs one count pair per population.")
            continue
        site_missing = False
        for i, value in enumerate(fields):
            parts = value.split(",")
            if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
                bad_lines += 1
                if bad_lines <= 20:
                    add("STOP", "count_format", "line " + str(number) + ": " + repr(value) + " is not integer,integer",
                        "Each field must be two non-negative whole numbers joined by a comma.")
                site_missing = None
                break
            total = int(parts[0]) + int(parts[1])
            observed[i] += total
            if total == 0:
                site_missing = True
        if site_missing is None:
            continue
        n_snps += 1
        if site_missing:
            n_missing_sites += 1
if bad_lines > 20:
    add("STOP", "bad_lines", str(bad_lines - 20) + " more bad lines not listed", "")

# populations
if len(populations) < 3:
    add("STOP", "population_count", "the header has " + str(len(populations)) + " population(s)",
        "TreeMix needs at least 3 populations (populations with fewer than 2 animals are already left out).")
seen = set()
for pop in populations:
    if pop in seen:
        add("STOP", "duplicate_population", pop + " appears twice in the header", "Population names must be unique.")
    seen.add(pop)
    if any(c not in SAFE for c in pop):
        add("STOP", "unsafe_population_name", repr(pop), "Use only letters, digits, dot, underscore and dash.")
for pop, total in zip(populations, observed):
    if total == 0:
        add("STOP", "population_without_data", pop + " has no allele counts at any SNP", "Remove this population.")
if n_snps == 0:
    add("STOP", "no_snps", "the file has no usable SNP lines", "Check the frequency step.")

if n_missing_sites:
    if ALLOW_MISSING:
        add("WARN", "missing_sites", str(n_missing_sites) + " SNPs have a population with 0,0",
            "Kept because --allow-missing is set (treemix_keep_missing: true).")
    else:
        add("STOP", "missing_sites", str(n_missing_sites) + " SNPs have a population with 0,0",
            "Remove these SNPs (the default TreeMix preparation does this) or set treemix_keep_missing: true.")

# root
if ROOT.strip():
    for r in ROOT.split(","):
        if r not in populations:
            add("STOP", "root_not_found", "root population " + repr(r) + " is not in the TreeMix file",
                "Use one of: " + ", ".join(populations) + ". Populations with fewer than 2 animals are not in the file.")
    if all(r in populations for r in ROOT.split(",")):
        add("NOTE", "root", "TreeMix will root the tree with " + ROOT, "")
else:
    add("NOTE", "root", "no root given; TreeMix will place the root itself",
        "The TreeMix manual advises setting the root before adding migration edges. Set treemix_root if you know an outgroup.")

# blocks and m
k_eff = k if k is not None else 1
if k is None:
    add("NOTE", "k", "k is empty; TreeMix uses its default -k 1", "")
if k_eff > 1:
    add("NOTE", "k_order", "with -k " + str(k_eff) + " SNPs are grouped into blocks in file order",
        "The file must be in genomic order (the TreeMix preparation step keeps .bim order).")
if n_snps and n_snps // k_eff < MIN_BLOCKS:
    add("WARN", "few_blocks", str(n_snps) + " SNPs / k " + str(k_eff) + " = " + str(n_snps // k_eff) + " blocks",
        "Standard errors and bootstraps are less reliable with fewer than " + str(MIN_BLOCKS) + " blocks.")
if m_max is not None and len(populations) >= 3 and m_max > len(populations):
    add("WARN", "m_max", "m_max " + str(m_max) + " is larger than the number of populations (" + str(len(populations)) + ")",
        "Large m values take long and rarely improve the fit. Consider a smaller m_max.")

n_stop = sum(1 for r in rows if r[0] == "STOP")
n_warn = sum(1 for r in rows if r[0] == "WARN")
status = "FAIL" if n_stop else ("WARN" if n_warn else "PASS")

with open(PREFIX + ".treemix_validate.tsv", "w") as out:
    out.write(TAB.join(["level", "check", "detail", "action"]) + NL)
    order = {"STOP": 0, "WARN": 1, "NOTE": 2}
    for row in sorted(rows, key=lambda r: order[r[0]]):
        out.write(TAB.join(row) + NL)

stop_checks = sorted({r[1] for r in rows if r[0] == "STOP"})
summary = {
    "dataset": DATASET,
    "status": status,
    "message": ("STOP problems: " + ", ".join(stop_checks)) if stop_checks else "no STOP problems",
    "populations": populations,
    "n_populations": len(populations),
    "n_snps": n_snps,
    "n_missing_sites": n_missing_sites,
    "root": ROOT if ROOT.strip() else None,
    "k": k,
    "m_max": m_max,
    "n_stop": n_stop,
    "n_warn": n_warn,
    "report": PREFIX + ".treemix_validate.tsv",
}
with open(PREFIX + ".treemix_validate.json", "w") as out:
    out.write(json.dumps(summary, indent=2) + NL)

print("TreeMix input check for " + DATASET + ": " + status + " (" + str(len(populations)) + " populations, " +
      str(n_snps) + " SNPs, " + str(n_stop) + " STOP, " + str(n_warn) + " WARN)")

# ----------------------------------------------------------------- versions.yml
# Template scripts cannot use eval() outputs (those need a Bash script), so the version is written here.
import platform
with open("versions.yml", "w") as handle:
    handle.write('"${task.process}":' + chr(10) + "    python: " + platform.python_version() + chr(10))
