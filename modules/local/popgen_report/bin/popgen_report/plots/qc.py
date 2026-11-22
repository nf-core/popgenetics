"""Genotype QC figures."""
import numpy as np
import matplotlib.pyplot as plt

from . import style


def filtering_steps(stages):
    """Two aligned bar panels (variants, animals): count kept after each stage, as the pipeline ran it.

    stages: list of dicts with label, variants, animals, removed_variants, removed_animals, is_qc
    (is_qc False marks LD pruning, drawn as not a quality filter).
    """
    style.apply()
    n = len(stages)
    fig, axes = plt.subplots(1, 2, figsize=(10, 0.55 * n + 1.3), sharey=True)
    y = np.arange(n)[::-1]
    for ax, key, removed_key, title in (
        (axes[0], "variants", "removed_variants", "Variants kept"),
        (axes[1], "animals", "removed_animals", "Animals kept"),
    ):
        first = stages[0][key] or 1
        for yi, st in zip(y, stages):
            colour = style.DATA if st["is_qc"] else style.MUTED
            ax.barh(yi, st[key], height=0.6, color=colour)
            removed = st.get(removed_key)
            text = style.fmt_int(st[key])
            if removed:
                text += f"   −{style.fmt_int(removed)} ({style.fmt_pct(removed, first)} of input)"
            elif removed == 0:
                text += "   no change"
            ax.annotate(text, xy=(st[key], yi), xytext=(4, 0), textcoords="offset points",
                        va="center", ha="left", fontsize=8, color=style.INK)
        ax.set_xlim(0, first * 1.6)
        ax.set_title(title)
        style.hgrid(ax)
        ax.tick_params(axis="x", labelsize=8)
        ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _p: f"{int(v):,}"))
    axes[0].set_yticks(y)
    axes[0].set_yticklabels([st["label"] for st in stages])
    fig.tight_layout()
    return fig


def _histogram(ax, values, threshold, title, xlabel, threshold_label, note, side):
    values = np.asarray(values, dtype=float)
    values = values[~np.isnan(values)]
    upper = max(float(values.max()) if len(values) else 0.0, threshold if threshold is not None else 0.0)
    upper = 0.5 if upper <= 0 else upper
    bins = np.linspace(0, upper * 1.02 if upper < 1 else 1.0, 41)
    counts, _edges, _patches = ax.hist(values, bins=bins, color=style.DATA, edgecolor=style.SURFACE, linewidth=0.6)
    top = float(counts.max()) if len(counts) else 1.0
    ax.set_ylim(0, max(top, 1.0) * 1.75)  # headroom: the count box sits above the tallest bar
    ax.yaxis.set_major_locator(plt.MaxNLocator(integer=True))
    if threshold is not None:
        style.threshold_line(ax, threshold, threshold_label)
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("count")
    style.vgrid(ax)
    ax.text(0.98 if side == "right" else 0.02, 0.97, note, transform=ax.transAxes,
            ha="right" if side == "right" else "left", va="top", fontsize=8, color=style.INK_2,
            bbox=dict(boxstyle="round,pad=0.3", fc=style.SURFACE, ec=style.GRID))


def distributions(animal_fmiss, variant_fmiss, maf, thresholds, notes):
    """Three histograms of the QC input, each with its threshold and the counts beyond it.

    thresholds: {"mind": x, "geno": x, "maf": x} (None = filter not applied)
    notes: {"mind": str, "geno": str, "maf": str}  text boxes with both counts
    """
    style.apply()
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.4))
    _histogram(axes[0], animal_fmiss, thresholds.get("mind"), "Missingness per animal",
               "fraction of calls missing", f"mind {thresholds.get('mind')}", notes["mind"], "right")
    _histogram(axes[1], variant_fmiss, thresholds.get("geno"), "Missingness per variant",
               "fraction of calls missing", f"geno {thresholds.get('geno')}", notes["geno"], "right")
    _histogram(axes[2], maf, thresholds.get("maf"), "Minor allele frequency",
               "MAF", f"maf {thresholds.get('maf')}", notes["maf"], "right")
    fig.tight_layout()
    return fig


def missingness_by_population(groups, threshold):
    """Per-animal missingness per population, as box plots sorted by median (highest at top).

    groups: list of (population, array of F_MISS)
    """
    style.apply()
    groups = sorted(groups, key=lambda g: (np.median(g[1]) if len(g[1]) else 0, g[0]))
    n = len(groups)
    fig, ax = plt.subplots(figsize=(7.5, max(2.2, 0.24 * n + 1.0)))
    ax.boxplot([g[1] for g in groups], vert=False, widths=0.6, patch_artist=True,
               boxprops=dict(facecolor="#cde2fb", edgecolor=style.DATA, linewidth=0.8),
               medianprops=dict(color=style.DATA, linewidth=1.6),
               whiskerprops=dict(color=style.DATA, linewidth=0.8),
               capprops=dict(color=style.DATA, linewidth=0.8),
               flierprops=dict(marker="o", markersize=3, markerfacecolor=style.DATA,
                               markeredgecolor=style.SURFACE, alpha=0.8))
    ax.set_yticks(range(1, n + 1))
    ax.set_yticklabels([f"{g[0]} (n={len(g[1])})" for g in groups], fontsize=7 if n > 30 else 8)
    if threshold is not None:
        style.threshold_line(ax, threshold, f"mind {threshold}")
    ax.set_xlabel("fraction of calls missing per animal (input, before any filter)")
    ax.set_title("Missingness per animal, by population")
    style.hgrid(ax)
    fig.tight_layout()
    return fig
