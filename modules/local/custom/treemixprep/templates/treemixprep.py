#!/usr/bin/env python3
"""Convert a PLINK 1.9 .frq.strat file into a TreeMix allele-count file (.treemix.gz).

Nextflow template. Values in dollar-brace form are filled in by Nextflow before the
script runs. The script never uses a dollar sign or a backslash itself.

Input: PLINK 1.9 "plink --freq --within" output. Columns:
    CHR SNP CLST A1 A2 MAF MAC NCHROBS
  one line per SNP per cluster (population), SNPs in .bim order.

Output: gzip file, first line = population names (sorted), then one line per SNP with
  "count_A2,count_A1" per population, where count_A1 = MAC and count_A2 = NCHROBS - MAC.
  SNPs stay in .bim (genomic) order, which TreeMix -k blocks rely on.

Options (task.ext.args):
  --min-animals N   keep a SNP only if every population has at least N genotyped animals
                    at it (N = NCHROBS / 2). Default 1: drop SNPs where any population
                    has no data (these would be written as 0,0).
  --keep-missing    keep every SNP and write 0,0 where a population has no data.
                    This reproduces the older converter. --min-animals is then ignored.
"""

import argparse
import gzip
import json
import shlex
import re

FRQ = "${frq_strat}"
DATASET = "${meta.id}"
PREFIX = "${task.ext.prefix ?: meta.id}"
ARGS = "${task.ext.args ?: ''}"

NL = chr(10)

parser = argparse.ArgumentParser(prog="treemixprep")
parser.add_argument("--min-animals", type=int, default=1)
parser.add_argument("--keep-missing", action="store_true")
parser.add_argument("--chr", default="", help="Comma-separated chromosome names or numeric ranges")
opts = parser.parse_args(shlex.split(ARGS))
if opts.min_animals < 1:
    raise SystemExit("ERROR: --min-animals must be 1 or more, got " + str(opts.min_animals))


def snp_groups(path):
    """Yield (chrom, snp, {cluster: (mac, nchrobs)}) for each SNP in file order."""
    current_key = None
    current = {}
    with open(path) as handle:
        header = handle.readline().split()
        need = ["CHR", "SNP", "CLST", "MAC", "NCHROBS"]
        missing = [c for c in need if c not in header]
        if missing:
            raise SystemExit("ERROR: " + path + " is not a PLINK 1.9 .frq.strat file (missing columns: " +
                             ", ".join(missing) + "). Run plink --freq with --within.")
        i_chr, i_snp, i_clst = header.index("CHR"), header.index("SNP"), header.index("CLST")
        i_mac, i_nobs = header.index("MAC"), header.index("NCHROBS")
        for number, line in enumerate(handle, 2):
            f = line.split()
            if not f:
                continue
            key = (f[i_chr], f[i_snp])
            clst = f[i_clst]
            # A new SNP starts when CHR/SNP changes, or when a cluster repeats
            # (two neighbouring SNPs can share an ID such as ".").
            if key != current_key or clst in current:
                if current_key is not None:
                    yield current_key[0], current_key[1], current
                current_key, current = key, {}
            try:
                current[clst] = (int(f[i_mac]), int(f[i_nobs]))
            except ValueError:
                raise SystemExit("ERROR: line " + str(number) + " of " + path + " has non-integer MAC/NCHROBS: " + line.strip())
    if current_key is not None:
        yield current_key[0], current_key[1], current


selected_chromosomes = set()
for token in opts.chr.replace(" ", ",").split(","):
    if not token:
        continue
    if re.fullmatch(r"[0-9]+-[0-9]+", token):
        start, end = map(int, token.split("-"))
        if start > end:
            raise SystemExit("ERROR: reversed chromosome range " + token)
        selected_chromosomes.update(str(chrom) for chrom in range(start, end + 1))
    else:
        selected_chromosomes.add(token)

n_dropped_chromosome = 0
n_in = 0
n_written = 0
n_dropped = 0
n_missing_cells = 0
n_monomorphic = 0
populations = None
dropped_by_population = {}

with open(PREFIX + ".treemix.gz", "wb") as raw:
    # mtime=0 keeps the gzip header the same between runs (stable checksums).
    with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as out:
        for chrom, snp, clusters in snp_groups(FRQ):
            n_in += 1
            if selected_chromosomes and chrom not in selected_chromosomes:
                n_dropped_chromosome += 1
                continue
            if populations is None:
                populations = sorted(clusters)
                out.write((" ".join(populations) + NL).encode())
            if set(clusters) != set(populations):
                raise SystemExit("ERROR: SNP " + snp + " on chromosome " + chrom + " has populations " +
                                 ", ".join(sorted(clusters)) + " but the first SNP has " + ", ".join(populations))
            low = [p for p in populations if clusters[p][1] // 2 < opts.min_animals]
            if low and not opts.keep_missing:
                n_dropped += 1
                for p in low:
                    dropped_by_population[p] = dropped_by_population.get(p, 0) + 1
                continue
            cells = []
            total_mac = 0
            total_obs = 0
            for p in populations:
                mac, nobs = clusters[p]
                if nobs == 0:
                    n_missing_cells += 1
                total_mac += mac
                total_obs += nobs
                cells.append(str(nobs - mac) + "," + str(mac))
            if total_mac == 0 or total_mac == total_obs:
                n_monomorphic += 1
            out.write((" ".join(cells) + NL).encode())
            n_written += 1

if populations is None:
    raise SystemExit("ERROR: " + FRQ + " has no SNP lines")

summary = {
    "dataset": DATASET,
    "input": FRQ,
    "output": PREFIX + ".treemix.gz",
    "populations": populations,
    "n_populations": len(populations),
    "n_snps_in": n_in,
    "chromosomes": sorted(selected_chromosomes),
    "n_snps_dropped_chromosome": n_dropped_chromosome,
    "n_snps_written": n_written,
    "n_snps_dropped_low_animals": n_dropped,
    "snps_dropped_per_population": dict(sorted(dropped_by_population.items())),
    "n_missing_cells_written": n_missing_cells,
    "n_snps_monomorphic_written": n_monomorphic,
    "min_animals": opts.min_animals,
    "keep_missing": opts.keep_missing,
    "count_order": "NCHROBS-MAC,MAC (A2,A1)",
}
with open(PREFIX + ".treemix_prep.json", "w") as handle:
    handle.write(json.dumps(summary, indent=2) + NL)

print("TreeMix input for " + DATASET + ": " + str(len(populations)) + " populations, " + str(n_written) + " of " +
      str(n_in) + " SNPs written, " + str(n_dropped) + " dropped (fewer than " + str(opts.min_animals) +
      " animals in a population)")

# ----------------------------------------------------------------- versions.yml
# Template scripts cannot use eval() outputs (those need a Bash script), so the version is written here.
import platform
with open("versions.yml", "w") as handle:
    handle.write('"${task.process}":' + chr(10) + "    python: " + platform.python_version() + chr(10))
