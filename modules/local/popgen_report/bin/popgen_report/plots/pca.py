"""PCA figures. Pure functions: values in, matplotlib figure out."""
from collections import Counter

import matplotlib.pyplot as plt
import numpy as np

from . import style

OTHER = "#c3c2b7"
MARKERS = ["o", "s", "^", "D", "v", "P", "X", "h"]


def population_colours(pops):
    """Fixed colour per population, never cycled: up to 8 populations each get a hue (largest
    first); with more, the 7 largest get a hue and the rest share grey "other populations"."""
    counts = Counter(pops)
    order = sorted(counts, key=lambda p: (-counts[p], p))
    named = order if len(order) <= len(style.CATEGORICAL) else order[:len(style.CATEGORICAL) - 1]
    colour = {p: style.CATEGORICAL[i] for i, p in enumerate(named)}
    marker = {p: MARKERS[i % len(MARKERS)] for i, p in enumerate(named)}
    return {"order": named, "colour": colour, "marker": marker,
            "n_named": len(named), "n_other": len(order) - len(named), "counts": counts}


def eigenvalue_shares(shares, approximate):
    style.apply()
    n = len(shares)
    fig, ax = plt.subplots(figsize=(7.5, 2.8))
    x = np.arange(1, n + 1)
    ax.bar(x, shares, width=0.62, color=style.DATA)
    ax.set_xticks(x)
    ax.set_xticklabels([f"PC{i}" for i in x], fontsize=7 if n > 12 else 8, rotation=90 if n > 16 else 0)
    ax.set_ylabel("% of computed eigenvalues")
    ax.set_title(f"Share of the {n} computed {'approximate ' if approximate else ''}eigenvalues (not variance explained)")
    ax.set_ylim(0, max(shares) * 1.18 if shares else 1)
    for xi, s in zip(x[:3], shares[:3]):
        ax.annotate(f"{s:.1f}%", (xi, s), xytext=(0, 3), textcoords="offset points", ha="center",
                    fontsize=8, color=style.INK)
    style.vgrid(ax)
    fig.tight_layout()
    return fig


def scatter(xs, ys, pops, colouring, a, b, shares):
    style.apply()
    fig, ax = plt.subplots(figsize=(7.5, 5.6))
    xs, ys, pops = np.asarray(xs, float), np.asarray(ys, float), np.asarray(pops)
    n = len(xs)
    size = 26 if n <= 300 else (12 if n <= 3000 else 6)
    alpha = 0.9 if n <= 3000 else 0.6
    other = ~np.isin(pops, colouring["order"])
    if other.any():
        ax.scatter(xs[other], ys[other], s=size, color=OTHER, linewidths=0, alpha=alpha,
                   label=f"other populations ({colouring['n_other']})", zorder=1)
    # smallest named population drawn last, so it is not hidden under the largest
    for pop in reversed(colouring["order"]):
        sel = pops == pop
        ax.scatter(xs[sel], ys[sel], s=size, color=colouring["colour"][pop], marker=colouring["marker"][pop],
                   edgecolors=style.SURFACE, linewidths=0.5, alpha=alpha,
                   label=f"{pop} ({colouring['counts'][pop]})", zorder=2)
    ax.set_xlabel(f"PC{a} ({shares[a - 1]:.1f}% of computed eigenvalues)")
    ax.set_ylabel(f"PC{b} ({shares[b - 1]:.1f}% of computed eigenvalues)")
    ax.set_title(f"PC{a} and PC{b} by population")
    handles, labels = ax.get_legend_handles_labels()
    # legend in population-size order, "other" last
    order = sorted(range(len(labels)), key=lambda i: (labels[i].startswith("other populations"),
                                                       -int(labels[i].rsplit("(", 1)[1].rstrip(")"))))
    ax.legend([handles[i] for i in order], [labels[i] for i in order], loc="upper left",
              bbox_to_anchor=(1.01, 1.0), fontsize=8, markerscale=1.2 if size < 12 else 1.0)
    ax.grid(color=style.GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    fig.tight_layout()
    return fig
