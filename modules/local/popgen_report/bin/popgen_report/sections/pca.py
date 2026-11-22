"""PCA section.

Reads:  eigenvec  (PLINK 2 .eigenvec: '#FID IID PC1..' or '#IID PC1..')
        eigenval  (PLINK 2 .eigenval: one eigenvalue per line)
        fam       (.fam of the exact panel PLINK2_PCA read: pruned, post-QC or input)
        popmap    (popmap_qc.tsv: FID IID POP, the checked population map)
        variance  (optional: pca_variance.tsv from PCA_PLOTTING, cross-checked when present)

PLINK reports the top pca_n eigenvalues only, never the total, so every percentage here is a share
of the computed eigenvalues. It is never called "variance explained".
"""
import math

import pandas as pd

from ..inputs import read_tsv, to_float_column
from ..model import FAILED_CHECK, MISSING, SKIPPED, CheckFailed, Figure, Section, Table
from ..plots import image as plots_image
from ..plots import pca as pca_plots
from ..plots import style
from .populations import read_tsv_noheader

EPS = 1e-6
LIST_CAP = 10  # most names ever written into a warning or into report_data.json
PANEL_TEXT = {"pruned": "LD-pruned panel", "qc": "post-QC panel (LD pruning skipped)",
              "input": "input panel (genotype QC and LD pruning skipped)"}


def build(manifest):
    sec = Section("pca", "PCA")
    conf = manifest.section("pca")
    for role in ("eigenvec", "eigenval", "fam", "popmap", "variance",
                 "samples", "cluster_counts", "clustering", "plot3d_pop", "plot3d_cluster"):
        sec.sources[role] = manifest.file_name("pca", role)
    if not conf.get("enabled", True):
        sec.set_state(SKIPPED, f"Not run: {conf.get('skip_param') or 'skip_pca'} = true.")
        sec.sources = {}
        return sec
    required = ("eigenvec", "eigenval", "fam", "popmap")
    absent = [r for r in required if manifest.path("pca", r) is None]
    if absent:
        sec.set_state(MISSING, "expected output not found: " +
                      ", ".join(manifest.file_name("pca", r) or r for r in absent))
        return sec
    try:
        _build(sec, manifest, conf)
    except CheckFailed as err:
        sec.figures = []
        sec.tables = []
        sec.set_state(FAILED_CHECK, str(err))
    return sec


def parse_pairs(text, pca_n):
    pairs = []
    for item in str(text or "").split(","):
        item = item.strip()
        if not item:
            continue
        a, _, b = item.partition("-")
        try:
            pairs.append((int(a), int(b)))
        except ValueError:
            raise CheckFailed(f"pcs_plot: '{item}' is not a PC pair such as 1-2")
    return pairs


def read_eigenvec(path):
    with open(path) as handle:
        header = handle.readline().rstrip("\n")
    if not header.startswith("#"):
        raise CheckFailed("eigenvec: expected a header line starting with '#'")
    names = header[1:].split("\t")
    if names[:2] == ["FID", "IID"]:
        id_cols = ["FID", "IID"]
    elif names[:1] == ["IID"]:
        id_cols = ["IID"]
    else:
        raise CheckFailed(f"eigenvec: expected the header to start with FID IID or IID, got {names[:2]}")
    pcs = names[len(id_cols):]
    for i, name in enumerate(pcs, start=1):
        if name != f"PC{i}":
            raise CheckFailed(f"eigenvec: column {i + len(id_cols)} is '{name}', expected PC{i}")
    table = pd.read_csv(path, sep="\t", skiprows=1, header=None, names=names, dtype=str, keep_default_na=False)
    values = {pc: to_float_column(table[pc], f"eigenvec {pc}") for pc in pcs}
    for pc, col in values.items():
        if col.isna().any() or not all(math.isfinite(v) for v in col):
            raise CheckFailed(f"eigenvec: {pc} has a missing or non-finite value")
    return table[id_cols], pd.DataFrame(values), pcs


def read_eigenval(path):
    with open(path) as handle:
        lines = [line.strip() for line in handle if line.strip()]
    out = []
    for i, line in enumerate(lines, start=1):
        try:
            value = float(line)
        except ValueError:
            raise CheckFailed(f"eigenval line {i}: '{line}' is not a number")
        if not math.isfinite(value):
            raise CheckFailed(f"eigenval line {i}: non-finite value")
        out.append(value)
    return out


def _build(sec, manifest, conf):
    params = manifest.params
    pca_n = params.get("pca_n")
    approx = bool(params.get("pca_approx"))
    panel = conf.get("panel", "pruned")

    ids, pcs, pc_names = read_eigenvec(manifest.path("pca", "eigenvec"))
    eigenval = read_eigenval(manifest.path("pca", "eigenval"))
    fam = read_tsv_noheader(manifest.path("pca", "fam"))

    # Sample IDs, in order, against the exact panel PCA read
    if len(ids) != len(fam):
        raise CheckFailed(f"eigenvec has {len(ids)} animals, the {panel} panel PCA read has {len(fam)}")
    fam_keys = list(zip(fam[0], fam[1]))
    if "FID" in ids.columns:
        vec_keys = list(zip(ids["FID"], ids["IID"]))
        pos = next((i for i, (a, b) in enumerate(zip(vec_keys, fam_keys)) if a != b), None)
    else:
        vec_keys = None
        pos = next((i for i, (a, b) in enumerate(zip(ids["IID"], fam[1])) if a != b), None)
    if pos is not None:
        got = vec_keys[pos] if vec_keys else ids["IID"].iloc[pos]
        raise CheckFailed(f"eigenvec row {pos + 1} is {got}, the {panel} panel .fam has {fam_keys[pos]} "
                          "there: the IDs are not in the order PCA read them")

    # Component counts and eigenvalue order
    if pca_n is not None and len(pc_names) != int(pca_n):
        raise CheckFailed(f"eigenvec has {len(pc_names)} PCs, pca_n = {pca_n}")
    if len(eigenval) != len(pc_names):
        raise CheckFailed(f"eigenval has {len(eigenval)} values, eigenvec has {len(pc_names)} PCs")
    for i in range(1, len(eigenval)):
        if eigenval[i] > eigenval[i - 1] + EPS:
            raise CheckFailed(f"eigenvalues increase from PC{i} ({eigenval[i - 1]}) to PC{i + 1} ({eigenval[i]})")
    if any(v < -EPS for v in eigenval):
        raise CheckFailed("eigenval: a negative eigenvalue")
    total = sum(eigenval)
    if total <= 0:
        raise CheckFailed("eigenval: the computed eigenvalues sum to zero")
    shares = [100.0 * v / total for v in eigenval]

    # Population of every PCA animal, from the checked map
    pm = read_tsv(manifest.path("pca", "popmap"))
    pm.columns = [c.lstrip("#") for c in pm.columns]
    if not {"IID", "POP"}.issubset(pm.columns):
        raise CheckFailed("population map: expected columns FID IID POP")
    pop_of = dict(zip(zip(pm.get("FID", pm["IID"]), pm["IID"]), pm["POP"]))
    unknown = [k for k in fam_keys if k not in pop_of]
    if unknown:
        raise CheckFailed(f"{len(unknown)} PCA animals are not in the population map, e.g. {unknown[0]}")
    pops = [pop_of[k] for k in fam_keys]

    # Optional cross-check against the plotting step's variance table
    var_path = manifest.path("pca", "variance")
    if var_path is not None:
        var = read_tsv(var_path)
        if "Eigenvalue" in var.columns and "PercentOfSuppliedEigenvalues" in var.columns:
            ev = to_float_column(var["Eigenvalue"], "pca_variance Eigenvalue")
            pct = to_float_column(var["PercentOfSuppliedEigenvalues"], "pca_variance PercentOfSuppliedEigenvalues")
            if len(ev) != len(eigenval) or any(abs(a - b) > EPS for a, b in zip(ev, eigenval)) \
                    or any(abs(a - b) > 1e-4 for a, b in zip(pct, shares)):
                raise CheckFailed("pca_variance.tsv disagrees with the eigenval file")
        else:
            sec.warnings.append("pca_variance.tsv has unexpected columns and was not cross-checked.")

    pairs = parse_pairs(params.get("pcs_plot", "1-2"), len(pc_names))
    shown = []
    for a, b in pairs:
        if max(a, b) > len(pc_names) or min(a, b) < 1 or a == b:
            sec.warnings.append(f"pcs_plot pair {a}-{b} is not drawn: only PC1-PC{len(pc_names)} were computed.")
        else:
            shown.append((a, b))

    label = "approximate eigenvalues (pca_approx)" if approx else "eigenvalues"
    sec.numbers.update({
        "panel": panel,
        "n_animals": len(fam),
        "n_pcs": len(pc_names),
        "approximate": approx,
        "eigenvalues": eigenval,
        "share_of_computed_eigenvalues_pct": [round(s, 6) for s in shares],
        "pairs_drawn": [f"{a}-{b}" for a, b in shown],
        "ids_checked_against": panel,
        "n_populations": len(set(pops)),
    })

    sec.paragraphs.append(
        f"PCA on the {PANEL_TEXT.get(panel, panel)}: {style.fmt_int(len(fam))} animals, "
        f"{len(pc_names)} principal components computed"
        + (" with PLINK's approximate algorithm (pca_approx), so the eigenvalues are approximate." if approx else ".")
        + " The animals and their order in the PCA output match that panel, and every animal is in the "
          "checked population map.")
    sec.paragraphs.append(
        f"Percentages are each component's share of the {len(pc_names)} computed {label}, not the share of "
        "total genetic variance: PLINK does not report the total, so the variance explained is unknown and "
        "smaller than these shares.")

    sec.figures.append(Figure(
        "pca_eigenvalues", pca_plots.eigenvalue_shares(shares, approx),
        f"Share of the {len(pc_names)} computed {label} per principal component. "
        "Not variance explained."))
    colouring = pca_plots.population_colours(pops)
    for a, b in shown:
        sec.figures.append(Figure(
            f"pca_PC{a}_PC{b}", pca_plots.scatter(pcs[f"PC{a}"], pcs[f"PC{b}"], pops, colouring, a, b, shares),
            f"PC{a} against PC{b}, one point per animal, coloured by population"
            + (f" ({colouring['n_named']} largest populations named, the other {colouring['n_other']} in grey)."
               if colouring["n_other"] else ".")
            + " Axis labels give each PC's share of the computed eigenvalues."))

    _clusters(sec, manifest, fam_keys, pcs, pops, shown, shares)
    _plots_3d(sec, manifest, params)

    cum = 0.0
    rows = []
    for i, (v, s) in enumerate(zip(eigenval, shares), start=1):
        cum += s
        rows.append([f"PC{i}", f"{v:.6g}", f"{s:.2f}%", f"{cum:.2f}%"])
    sec.tables.append(Table("Eigenvalues", ["PC", "Eigenvalue", "Share of computed", "Cumulative share"], rows))

    plotted = sorted({pc for pair in shown for pc in pair})
    if plotted:
        frame = pcs[[f"PC{p}" for p in plotted]].copy()
        frame["POP"] = pops
        means = frame.groupby("POP").mean()
        counts = frame.groupby("POP").size()
        cent_rows = [[pop, str(int(counts[pop]))] + [f"{means.loc[pop, f'PC{p}']:.4f}" for p in plotted]
                     for pop in sorted(means.index, key=lambda p: (-counts[p], p))]
        sec.tables.append(Table("Population centroids (mean PC score)", ["Population", "Animals"]
                                + [f"PC{p}" for p in plotted], cent_rows))


def _clusters(sec, manifest, fam_keys, pcs, pops, shown, shares):
    """The unsupervised view of the same scatter: k-means on the PCs, from PLOT_PCA.

    The population colouring above shows where the labels say the animals belong. This shows
    where the genotypes put them when nothing is told to the algorithm. The two agreeing is
    evidence the populations are genetically distinct; the two disagreeing is the finding, and
    it cannot be seen in a figure coloured by label alone.

    The clustering is the pipeline's own, not a second one computed here: the assignment is read
    from *_samples_with_PCs_and_clusters.tsv so that the report and the published cluster plots
    can never disagree.
    """
    path = manifest.path("pca", "samples")
    if path is None:
        return
    samples = read_tsv(path)
    samples.columns = [c.lstrip("#") for c in samples.columns]
    if "Cluster" not in samples.columns or "IID" not in samples.columns:
        raise CheckFailed("*_samples_with_PCs_and_clusters.tsv: expected columns IID and Cluster")

    key_cols = ["FID", "IID"] if "FID" in samples.columns else ["IID"]
    cluster_of = dict(zip(
        zip(samples.get("FID", samples["IID"]), samples["IID"]) if key_cols == ["FID", "IID"]
        else zip(samples["IID"], samples["IID"]),
        samples["Cluster"]))
    lookup = fam_keys if key_cols == ["FID", "IID"] else [(k[1], k[1]) for k in fam_keys]
    missing = [k for k in lookup if k not in cluster_of]
    if missing:
        raise CheckFailed(f"{len(missing)} PCA animals have no k-means cluster, e.g. {missing[0]}")
    clusters = [str(cluster_of[k]) for k in lookup]

    settings = {}
    settings_path = manifest.path("pca", "clustering")
    if settings_path is not None:
        table = read_tsv(settings_path)
        for field in ("K", "Seed", "NInit"):
            if field in table.columns and len(table):
                settings[field] = table[field].iloc[0]

    labels = sorted(set(clusters), key=lambda c: (len(c), c))
    sec.numbers["n_clusters"] = len(labels)
    sec.numbers["cluster_k_requested"] = settings.get("K")
    sec.numbers["cluster_seed"] = settings.get("Seed")
    sec.numbers["cluster_n_init"] = settings.get("NInit")
    sec.numbers["cluster_sizes"] = {c: clusters.count(c) for c in labels}

    named = [f"Cluster {c}" for c in clusters]
    colouring = pca_plots.population_colours(named)
    for a, b in shown[:1]:
        sec.figures.append(Figure(
            f"pca_PC{a}_PC{b}_clusters",
            pca_plots.scatter(pcs[f"PC{a}"], pcs[f"PC{b}"], named, colouring, a, b, shares),
            f"The same PC{a} against PC{b}, coloured by k-means cluster instead of by population "
            f"label. The clustering used {settings.get('K', len(labels))} clusters with seed "
            f"{settings.get('Seed', '42')}, so it is reproducible. Compare it with the figure above: "
            f"where the two disagree, the labels and the genotypes disagree."))

    # --- cluster against population
    pairs = {}
    for pop, cluster in zip(pops, clusters):
        pairs[(pop, cluster)] = pairs.get((pop, cluster), 0) + 1
    pop_list = sorted(set(pops))
    rows = []
    for pop in pop_list:
        row = [pop] + [str(pairs.get((pop, c), 0)) for c in labels]
        rows.append(row)
    sec.tables.append(Table(
        "k-means cluster against population",
        ["Population"] + [f"Cluster {c}" for c in labels],
        rows,
        note="Animals per population in each cluster. A population confined to one cluster and a "
             "cluster holding one population means the two agree. Off-diagonal weight means a "
             "population split across clusters, or several populations the clustering cannot separate."))

    split = [pop for pop in pop_list if sum(1 for c in labels if pairs.get((pop, c), 0)) > 1]
    merged = {c: [pop for pop in pop_list if pairs.get((pop, c), 0)] for c in labels}
    merged_clusters = {c: p for c, p in merged.items() if len(p) > 1}
    # A cohort can carry hundreds of populations (one animal each is a real case), so neither the
    # stored numbers nor the warning may enumerate them: both become unreadable and the JSON bloats.
    sec.numbers["populations_split_across_clusters"] = split[:LIST_CAP]
    sec.numbers["n_populations_split_across_clusters"] = len(split)
    sec.numbers["clusters_holding_several_populations"] = {
        c: {"n_populations": len(p), "populations": p[:LIST_CAP]} for c, p in merged_clusters.items()}

    text = (f"k-means on the principal components put the {style.fmt_int(len(clusters))} animals into "
            f"{len(labels)} clusters.")
    if not split and not merged_clusters:
        text += " Each population falls in one cluster and each cluster holds one population, so the "\
                "unsupervised structure agrees with the labels."
    else:
        text += " The clustering and the population labels do not correspond one to one."
    sec.paragraphs.append(text)

    if split:
        sec.warnings.append(
            f"{len(split)} population(s) are split across clusters: {_few(split)}"
            ". The animals of one label sit in more than one part of the PC space.")
    if merged_clusters:
        if len(labels) < len(pop_list):
            # Fewer clusters than populations: merging is arithmetic, so say it once and do not
            # list the populations, which here can run into the hundreds.
            sec.warnings.append(
                f"{len(merged_clusters)} of {len(labels)} clusters hold more than one population. "
                f"With K below the number of populations this is arithmetic rather than a finding: "
                f"{len(labels)} clusters cannot separate {len(pop_list)} populations. The table above "
                f"gives the full correspondence.")
        else:
            detail = "; ".join(f"cluster {c} holds {_few(p)}" for c, p in list(merged_clusters.items())[:3])
            sec.warnings.append(
                f"{len(merged_clusters)} cluster(s) hold more than one population ({detail}), although "
                f"there are at least as many clusters as populations. The clustering is not separating "
                f"populations the labels treat as distinct.")


def _plots_3d(sec, manifest, params):
    """The 3D PNGs PLOT_PCA writes when pca_plot_3d is on, embedded unchanged.

    These are static images at one fixed camera angle, not an interactive view: a third axis
    shown on paper. They are included because a structure that separates on PC3 can be invisible
    in every PC1 against PC2 scatter.
    """
    axes = str(params.get("pcs_plot_3d") or "1,2,3")
    for role, what in (("plot3d_pop", "population"), ("plot3d_cluster", "k-means cluster")):
        path = manifest.path("pca", role)
        if path is None:
            continue
        sec.figures.append(Figure(
            f"pca_3d_{role.split('_')[-1]}",
            plots_image(path, f"PCs {axes.replace(',', ', ')} in three dimensions, by {what}"),
            f"The three principal components {axes} together, coloured by {what}, as PLOT_PCA drew "
            f"them. A single fixed viewing angle: the image cannot be rotated, so a separation that "
            f"happens to lie along the line of sight can be hidden. Read it beside the 2D scatters "
            f"rather than instead of them."))
    if manifest.path("pca", "plot3d_pop") is not None:
        sec.numbers["pcs_plot_3d"] = axes


def _few(names):
    """At most LIST_CAP names, then a count. Cohorts with hundreds of populations are normal."""
    shown = ", ".join(names[:LIST_CAP])
    return shown if len(names) <= LIST_CAP else f"{shown} and {len(names) - LIST_CAP} more"
