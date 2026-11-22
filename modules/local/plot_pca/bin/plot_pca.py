#!/usr/bin/env python3
"""Plot PLINK PCA results as PNG images.

Adapted from the PCA plotting script of the original analysis.
Each selected PC pair is coloured by population and by user-specified k-means clusters.
With --popmap, population names come from POP, matched by FID and IID. Without
a population map, FID supplies the population names. The population plots retain
the _by_FID filename suffix; samples with the same POP share a colour and label.
Requires pandas, numpy, matplotlib and scikit-learn; PyYAML reads --params-file.

Examples:
    python3 plot_pca.py --eigenvec data.eigenvec --eigenval data.eigenval \
        --params-file params.yml --popmap popmap.tsv --outdir plots
    python3 plot_pca.py --eigenvec data.eigenvec --eigenval data.eigenval \
        --outdir plots --pcs-plot 1-2 2-4 5-6 --clusters 4 --prefix cohort_a

params.yml keys: pcs_plot: ["1-2", "2-3"] and pca_cluster_k: 4.
Optional: 3d_plot: yes/no and pcs_plot_3d: [1, 2, 3] for the x/y/z axes.
Enabled 3D PCs also join the shared clustering and scree PCs.
Command-line values override YAML. Both settings must be provided.
K-means uses the unique selected PCs, standardized to unit variance, with
random_state=42 and n_init=50. One fit is shared by all plots. No samples are
removed. The scree chart shows the unique selected PCs in numerical order.
Percentages use the sum of ALL supplied eigenvalues, not necessarily total
genome variance; selecting fewer PCs does not change that denominator.
Population and cluster colour tables are always written to pipeline_info/ beside
--outdir. There is no colour-directory override. Other TSVs stay in --outdir.
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # Works on Slurm and other systems without a display.
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import to_hex
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler


def pc_pair(value):
    try:
        parts = value.upper().replace("PC", "").split("-")
        a, b = map(int, parts)
        if min(a, b) < 1 or a == b:
            raise ValueError
        return a, b
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"Invalid PC pair {value!r}; use two different positive PCs, e.g. 1-2."
        ) from None


def yes_no(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.lower() in {"yes", "true", "no", "false"}:
        return value.lower() in {"yes", "true"}
    raise argparse.ArgumentTypeError("3d_plot must be yes or no (true/false also accepted).")


def load_pca(path):
    with path.open() as handle:
        first = handle.readline().split()
    if not first:
        raise ValueError("The eigenvector file is empty.")
    header = first[0].lstrip("#") in {"FID", "IID"} and "PC1" in first
    frame = pd.read_csv(path, sep=r"\s+", header=0 if header else None, dtype=str,
                        keep_default_na=False)
    if header:
        frame.columns = [str(c).lstrip("#") for c in frame.columns]
        if "FID" not in frame:
            raise ValueError("Population colouring requires FID in the eigenvector header.")
    else:
        if frame.shape[1] < 3:
            raise ValueError("Expected FID, IID and at least one PC column.")
        frame.columns = ["FID", "IID"] + [f"PC{i}" for i in range(1, frame.shape[1] - 1)]
    pcs = [c for c in frame if c.startswith("PC") and c[2:].isdigit()]
    if "IID" not in frame or not pcs or frame.empty:
        raise ValueError("Eigenvectors must contain samples, FID, IID and PC columns.")
    frame[pcs] = frame[pcs].apply(pd.to_numeric, errors="raise")
    if not np.isfinite(frame[pcs].to_numpy(dtype=float)).all():
        raise ValueError("PC coordinates must be finite numbers.")
    if frame.duplicated(["FID", "IID"]).any():
        raise ValueError("Duplicate FID/IID sample identifiers in eigenvectors.")
    return frame, pcs


def save_plot(fig, outdir, name, dpi):
    path = outdir / f"{name}.png"
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    print(path)
    plt.close(fig)


def add_populations(frame, popmap):
    """Match population names on both identifiers, preserving all PCA samples."""
    frame = frame.drop(columns=["POP"], errors="ignore").copy()
    if popmap is None:
        frame["POP"] = frame["FID"]
        return frame
    rows = []
    with popmap.open() as handle:
        for number, line in enumerate(handle, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            fields = line.split()
            if not rows and fields == ["FID", "IID", "POP"]:
                continue
            if len(fields) != 3:
                raise ValueError(f"Population map line {number}: expected FID IID POP.")
            rows.append(fields)
    if not rows:
        raise ValueError("Population map contains no sample entries.")
    mapping = pd.DataFrame(rows, columns=["FID", "IID", "POP"])
    if mapping.duplicated(["FID", "IID"]).any():
        raise ValueError("Duplicate FID/IID sample identifiers in population map.")
    frame = frame.merge(mapping, on=["FID", "IID"], how="left", sort=False,
                        validate="one_to_one", indicator=True)
    missing = frame["_merge"] == "left_only"
    if missing.any():
        examples = ", ".join(f"{row.FID}/{row.IID}" for row in
                             frame.loc[missing, ["FID", "IID"]].head(5).itertuples())
        raise ValueError(f"Population map is missing {missing.sum()} PCA samples: {examples}.")
    return frame.drop(columns="_merge")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--eigenvec", required=True, type=Path)
    parser.add_argument("--eigenval", required=True, type=Path)
    parser.add_argument("--popmap", type=Path,
                        help="FID IID POP map; use POP for population colours and legend names")
    parser.add_argument("--outdir", type=Path, default=Path("pca_plots"))
    parser.add_argument("--prefix", default="pca")
    parser.add_argument("--title", default="Population PCA")
    parser.add_argument("--params-file", type=Path,
                        help="Pipeline params.yml containing pcs_plot and pca_cluster_k")
    parser.add_argument("--pcs-plot", "--pairs", dest="pairs", nargs="+", type=pc_pair,
                        metavar="1-2", help="PC pairs to plot; overrides pcs_plot in YAML")
    parser.add_argument("--clusters", type=int,
                        help="User-selected k-means K; overrides pca_cluster_k in YAML")
    parser.add_argument("--3d-plot", dest="plot_3d", type=yes_no, nargs="?", const=True,
                        help="Generate 3D PNGs: yes/no; defaults to no")
    parser.add_argument("--pcs-plot-3d", nargs=3, type=int, metavar="PC",
                        help="Three PC numbers for the 3D axes; defaults to 1 2 3")
    parser.add_argument("--dpi", type=int, default=300)
    args = parser.parse_args()
    settings = {}
    if args.params_file:
        try:
            import yaml
        except ImportError:
            parser.error("--params-file requires PyYAML.")
        try:
            with args.params_file.open() as handle:
                settings = yaml.safe_load(handle)
            if not isinstance(settings, dict):
                raise ValueError("Parameter file must contain a YAML mapping.")
        except (OSError, ValueError, yaml.YAMLError) as error:
            parser.error(str(error))
    try:
        args.plot_3d = yes_no(settings.get("3d_plot", False) if args.plot_3d is None else args.plot_3d)
    except argparse.ArgumentTypeError as error:
        parser.error(str(error))
    if args.pcs_plot_3d is None:
        args.pcs_plot_3d = settings.get("pcs_plot_3d", [1, 2, 3])
    if args.plot_3d and (
        not isinstance(args.pcs_plot_3d, (list, tuple)) or len(args.pcs_plot_3d) != 3
        or any(type(pc) is not int or pc < 1 for pc in args.pcs_plot_3d)
        or len(set(args.pcs_plot_3d)) != 3
    ):
        parser.error("pcs_plot_3d must contain three different positive PC numbers, e.g. [1, 2, 3].")
    if args.pairs is None:
        raw_pairs = settings.get("pcs_plot")
        if isinstance(raw_pairs, str):
            raw_pairs = [raw_pairs]
        if not isinstance(raw_pairs, list) or not raw_pairs:
            parser.error('Set pcs_plot: ["1-2", "2-3"] in YAML or use --pcs-plot.')
        try:
            if not all(isinstance(value, str) for value in raw_pairs):
                raise ValueError("pcs_plot must contain PC-pair strings.")
            args.pairs = [pc_pair(value) for value in raw_pairs]
        except (ValueError, argparse.ArgumentTypeError) as error:
            parser.error(str(error))
    if args.clusters is None:
        args.clusters = settings.get("pca_cluster_k")
    if type(args.clusters) is not int or args.clusters < 2:
        parser.error("Set pca_cluster_k to an integer >= 2 in YAML or use --clusters.")
    if args.dpi < 1:
        parser.error("--dpi must be positive.")
    if not args.prefix or args.prefix in {".", ".."} or Path(args.prefix).name != args.prefix:
        parser.error("--prefix must be a filename prefix without directories.")
    pipeline_info_dir = args.outdir.parent / "pipeline_info"
    if pipeline_info_dir.resolve() == args.outdir.resolve():
        parser.error("--outdir must be a plotting directory separate from pipeline_info.")

    try:
        frame, pcs = load_pca(args.eigenvec)
        frame = add_populations(frame, args.popmap)
        eigenvalues = np.loadtxt(args.eigenval, ndmin=1)
        if eigenvalues.ndim != 1 or eigenvalues.size == 0:
            raise ValueError("Eigenvalues must be a nonempty single column.")
        if not np.isfinite(eigenvalues).all() or (eigenvalues < 0).any() or eigenvalues.sum() <= 0:
            raise ValueError("Eigenvalues must be finite, nonnegative and have a positive sum.")
        expected = [f"PC{i}" for i in range(1, len(eigenvalues) + 1)]
        if set(pcs) != set(expected):
            raise ValueError("PC columns and eigenvalue count do not match.")
        pairs = list(dict.fromkeys(args.pairs))
        for a, b in pairs:
            if f"PC{a}" not in pcs or f"PC{b}" not in pcs:
                raise ValueError(f"Requested PC{a}-PC{b}; available PCs are PC1-PC{len(pcs)}. "
                                 "Use --pairs to select available components.")
        selected = sorted({pc for pair in pairs for pc in pair})
        if args.plot_3d:
            missing_3d = [pc for pc in args.pcs_plot_3d if f"PC{pc}" not in pcs]
            if missing_3d:
                raise ValueError(f"Requested 3D PCs {missing_3d}; available PCs are PC1-PC{len(pcs)}.")
            selected = sorted(set(selected).union(args.pcs_plot_3d))
        cluster_pcs = [f"PC{pc}" for pc in selected]
        scaler = StandardScaler()
        coordinates = scaler.fit_transform(frame[cluster_pcs])
        distinct = len(np.unique(coordinates, axis=0))
        if args.clusters > distinct:
            raise ValueError(f"K={args.clusters} exceeds the {distinct} distinct sample "
                             "coordinates in the selected PCs.")
        model = KMeans(n_clusters=args.clusters, random_state=42, n_init=50)
        frame["Cluster"] = model.fit_predict(coordinates) + 1
    except (OSError, ValueError, pd.errors.ParserError) as error:
        parser.error(str(error))

    args.outdir.mkdir(parents=True, exist_ok=True)
    pipeline_info_dir.mkdir(parents=True, exist_ok=True)
    frame.to_csv(args.outdir / f"{args.prefix}_samples_with_PCs_and_clusters.tsv",
                 sep="\t", index=False)
    frame.groupby("Cluster").size().rename("N_samples").to_csv(
        args.outdir / f"{args.prefix}_cluster_counts.tsv", sep="\t")
    pd.DataFrame({"PC": cluster_pcs, "Mean": frame[cluster_pcs].mean().to_numpy(),
                  "Scale": scaler.scale_,
                  "K": args.clusters, "Seed": 42, "NInit": 50}).to_csv(
        args.outdir / f"{args.prefix}_clustering.tsv", sep="\t", index=False)
    percent = 100 * eigenvalues / eigenvalues.sum()
    pd.DataFrame({"PC": expected, "Eigenvalue": eigenvalues,
                  "PercentOfSuppliedEigenvalues": percent,
                  "CumulativePercent": percent.cumsum()}).to_csv(
        args.outdir / f"{args.prefix}_variance.tsv", sep="\t", index=False)

    fig, ax = plt.subplots(figsize=(10, 6))
    selected_percent = percent[np.array(selected) - 1]
    bars = ax.bar(np.arange(len(selected)), selected_percent, color="#4477AA")
    ax.bar_label(bars, labels=[f"{value:.2f}%" for value in selected_percent], padding=3)
    ax.margins(y=0.15)
    ax.set_xticks(np.arange(len(selected)), cluster_pcs)
    ax.set(xlabel="Selected principal component", ylabel="% of supplied eigenvalue sum",
           title=f"{args.title}: scree plot")
    fig.text(0.01, 0.01, "Percentages are relative to all supplied eigenvalues.", fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    save_plot(fig, args.outdir, f"{args.prefix}_scree", args.dpi)

    populations = sorted(frame["POP"].unique())
    cmap = matplotlib.colormaps["tab20" if len(populations) <= 20 else "turbo"]
    colours = {pop: cmap(i / max(len(populations) - 1, 1))
               for i, pop in enumerate(populations)}
    pd.DataFrame({"POP": populations,
                  "Colour": [to_hex(colours[p]) for p in populations]}).to_csv(
        pipeline_info_dir / f"{args.prefix}_population_colours.tsv", sep="\t", index=False)
    cluster_cmap = matplotlib.colormaps["tab20" if args.clusters <= 20 else "turbo"]
    cluster_colours = {cluster: cluster_cmap((cluster - 1) / max(args.clusters - 1, 1))
                       for cluster in range(1, args.clusters + 1)}
    pd.DataFrame({"Cluster": list(cluster_colours),
                  "Colour": [to_hex(c) for c in cluster_colours.values()]}).to_csv(
        pipeline_info_dir / f"{args.prefix}_cluster_colours.tsv", sep="\t", index=False)
    colour_modes = (
        ("POP", colours, "by_FID", "Population (POP)"),
        ("Cluster", cluster_colours, "by_cluster", f"K-means cluster (K={args.clusters})"),
    )
    for a, b in pairs:
        for column, palette, suffix, legend in colour_modes:
            fig, ax = plt.subplots(figsize=(10, 7))
            for label, group in frame.groupby(column, sort=True):
                ax.scatter(group[f"PC{a}"], group[f"PC{b}"], s=18, alpha=0.8,
                           color=palette[label], label=str(label), edgecolors="none")
            ax.set(xlabel=f"PC{a} ({percent[a - 1]:.2f}%)",
                   ylabel=f"PC{b} ({percent[b - 1]:.2f}%)",
                   title=f"{args.title}: PC{a} vs PC{b} ({legend})")
            ax.grid(alpha=0.2)
            ax.set_axisbelow(True)
            ax.legend(title=legend, bbox_to_anchor=(1.02, 1), loc="upper left",
                      fontsize=8, ncol=max(1, (len(palette) + 29) // 30))
            fig.text(0.01, 0.01, "Percentages are relative to all supplied eigenvalues.",
                     fontsize=8)
            fig.tight_layout(rect=(0, 0.03, 1, 1))
            save_plot(fig, args.outdir, f"{args.prefix}_PC{a}_PC{b}_{suffix}", args.dpi)

    if args.plot_3d:
        a, b, c = args.pcs_plot_3d
        for column, palette, suffix, legend in colour_modes:
            fig = plt.figure(figsize=(11, 8))
            ax = fig.add_subplot(111, projection="3d")
            for label, group in frame.groupby(column, sort=True):
                ax.scatter(group[f"PC{a}"], group[f"PC{b}"], group[f"PC{c}"],
                           s=18, alpha=0.8, color=palette[label], label=str(label),
                           edgecolors="none", depthshade=False)
            ax.set(xlabel=f"PC{a} ({percent[a - 1]:.2f}%)",
                   ylabel=f"PC{b} ({percent[b - 1]:.2f}%)",
                   zlabel=f"PC{c} ({percent[c - 1]:.2f}%)",
                   title=f"{args.title}: PC{a} vs PC{b} vs PC{c} ({legend})")
            ax.legend(title=legend, bbox_to_anchor=(1.1, 1), loc="upper left",
                      fontsize=8, ncol=max(1, (len(palette) + 29) // 30))
            fig.text(0.01, 0.01, "Percentages are relative to all supplied eigenvalues.", fontsize=8)
            fig.subplots_adjust(left=0.02, right=0.73, bottom=0.08, top=0.9)
            save_plot(fig, args.outdir, f"{args.prefix}_3D_PC{a}_PC{b}_PC{c}_{suffix}", args.dpi)


if __name__ == "__main__":
    main()
