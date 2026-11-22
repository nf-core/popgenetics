#!/usr/bin/env python3
"""Generate the popgenetics test fixtures as PLINK text filesets.

Everything here is deterministic: there is no random number generator, so the
same genotypes come out on every machine and every Python version. The caller
converts the .ped/.map pairs to bed/bim/fam with PLINK 1.9, which is the step
that needs a container.

Two fixtures, each built for one job that nf-core/test-datasets cannot do yet:

  qc_missing      24 animals, 24 variants, chromosome 1, with a deliberate
                  block structure of missing calls so that --geno and --mind
                  remove a known and explainable set. See the layout below.

  chrset_29     12 animals, 10 variants on chromosomes 1, 15 and 29, which a
                  human --chr-set cannot load at all. Exercises --chr-set and
                  --chr.

  chrset_scaffold chrset_29 plus 2 variants on a non-numeric contig, which
                  needs --allow-extra-chr on top. Exercises --allow-extra-chr.

One population map, which contains no genotypes at all:

  plink_simulated.popmap.tsv
                  Groups the 200 animals of nf-core/test-datasets'
                  plink_simulated into 4 populations of 50. That fileset has
                  200 distinct FIDs of one animal each, so the FID cannot be
                  the population and the frequency analyses have nothing to
                  stratify by without this file. The genotypes are untouched;
                  only the grouping is supplied.

Genotypes follow g = (sample_index + variant_index) % 3, counted in copies of
the G allele, which keeps every variant polymorphic without any randomness.
"""

import os
import sys

ALLELES = {0: "A A", 1: "A G", 2: "G G"}
MISSING = "0 0"


def genotype(i, j, missing):
    return MISSING if (i, j) in missing else ALLELES[(i + j) % 3]


def write_fileset(stem, n_samples, variants, missing, fids, sexes):
    """variants is a list of (chrom, snp_id, bp). missing is a set of (i, j)."""
    with open(f"{stem}.map", "w") as fh:
        for chrom, snp, bp in variants:
            fh.write(f"{chrom}\t{snp}\t0\t{bp}\n")
    with open(f"{stem}.ped", "w") as fh:
        for i in range(n_samples):
            calls = " ".join(genotype(i, j, missing) for j in range(len(variants)))
            fh.write(f"{fids[i]}\tsample{i + 1:02d}\t0\t0\t{sexes[i]}\t-9\t{calls}\n")


def qc_missing(outdir):
    """24 animals, 24 variants, three overlapping blocks of missing calls.

    Variants           missing in                 per-variant missingness
      v1  to v8        animals 21 to 24            4/24 = 16.7%
      v9  to v12       nobody                      0
      v13 to v18       animals 1 to 3              3/24 = 12.5%
      v19 to v24       animals 1 to 12            12/24 = 50.0%

    Animals            missing at                 per-animal missingness
      1 to 3           v13 to v24                 12/24 = 50.0%
      4 to 12          v19 to v24                  6/24 = 25.0%
      13 to 20         nothing                     0
      21 to 24         v1 to v8                    8/24 = 33.3%

    Animals 4 to 12 are the point of the design: every one of their missing
    calls sits on a variant that --geno 0.2 removes first, so after --geno they
    have no missing calls left, while on the raw fileset they sit above
    --mind 0.2. They are kept or dropped depending only on the order of the two
    filters, which is what makes the order testable rather than asserted.
    """
    n_samples, n_variants = 24, 24
    missing = set()
    for j in range(0, 8):                      # v1 to v8
        for i in range(20, 24):                # animals 21 to 24
            missing.add((i, j))
    for j in range(12, 18):                    # v13 to v18
        for i in range(0, 3):                  # animals 1 to 3
            missing.add((i, j))
    for j in range(18, 24):                    # v19 to v24
        for i in range(0, 12):                 # animals 1 to 12
            missing.add((i, j))
    variants = [(1, f"snp{j + 1:02d}", j + 1) for j in range(n_variants)]
    # three populations of eight, so the fileset is also usable for population
    # level analyses later without being regenerated
    fids = [f"pop{i // 8 + 1}" for i in range(n_samples)]
    write_fileset(os.path.join(outdir, "qc_missing"), n_samples, variants,
                  missing, fids, [2] * n_samples)


def chrset(outdir, with_scaffold):
    """Chromosomes a human --chr-set cannot represent.

    Chromosome 29 exists in goats and not in humans, so PLINK rejects the whole
    fileset unless --chr-set is raised. No sex chromosome is used: under
    --chr-set 29 the code 30 would be X, and heterozygous X calls in males turn
    into a different error that would confuse the test.
    """
    n_samples = 12
    variants = ([(1, f"chr1_snp{j + 1}", j + 1) for j in range(3)]
                + [(15, f"chr15_snp{j + 1}", j + 1) for j in range(3)]
                + [(29, f"chr29_snp{j + 1}", j + 1) for j in range(4)])
    stem = "chrset_29"
    if with_scaffold:
        variants += [("scaffold_42", f"scaf_snp{j + 1}", j + 1) for j in range(2)]
        stem = "chrset_scaffold"
    fids = [f"sample{i + 1:02d}" for i in range(n_samples)]
    write_fileset(os.path.join(outdir, stem), n_samples, variants, set(),
                  fids, [2] * n_samples)


def plink_simulated_popmap(outdir):
    """Write a population map for nf-core/test-datasets' plink_simulated.

    That fileset names its animals per0 to per199, with the FID equal to the
    IID on every row, so it carries 200 populations of one animal. Four equal
    blocks of 50 in index order give a grouping that is reproducible from the
    animal name alone, needs no access to the .fam, and is large enough for
    any --min_pop_size this pipeline allows.

    The names share no numeric prefix and are not numbers, so the check step
    reports PASS rather than a cosmetic warning.
    """
    populations = ["PopNorth", "PopSouth", "PopEast", "PopWest"]
    block = 50
    path = os.path.join(outdir, "plink_simulated.popmap.tsv")
    with open(path, "w") as handle:
        handle.write("#FID\tIID\tPOP\n")
        for i in range(len(populations) * block):
            animal = f"per{i}"
            handle.write(f"{animal}\t{animal}\t{populations[i // block]}\n")
    return path


if __name__ == "__main__":
    outdir = sys.argv[1] if len(sys.argv) > 1 else "."
    qc_missing(outdir)
    chrset(outdir, with_scaffold=False)
    chrset(outdir, with_scaffold=True)
    plink_simulated_popmap(outdir)
    print(f"wrote qc_missing, chrset_29 and chrset_scaffold .ped/.map, "
          f"and plink_simulated.popmap.tsv, to {outdir}")
