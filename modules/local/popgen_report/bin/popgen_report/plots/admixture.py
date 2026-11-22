"""ADMIXTURE figures. Pure functions: values in, matplotlib figure out."""
from collections import Counter

import matplotlib.pyplot as plt
import numpy as np

from . import style

MAX_LABELLED = 60   # population names under the bars beyond this would overlap


def component_style(i):
    """Fill for ancestry component i (0-based). The 8 categorical hues in fixed order; from the 9th
    component on, the hues repeat with a hatch, so no extra hue is generated."""
    n = len(style.CATEGORICAL)
    return style.CATEGORICAL[i % n], (None if i < n else ("////" if i < 2 * n else "xxxx"))


def cv_curve(cv, best_k):
    style.apply()
    ks, errs = list(cv), list(cv.values())
    fig, ax = plt.subplots(figsize=(7.5, 3.0))
    ax.plot(ks, errs, color=style.DATA, linewidth=2, marker="o", markersize=5, zorder=2)
    ax.plot([best_k], [cv[best_k]], marker="o", markersize=10, markerfacecolor=style.SURFACE,
            markeredgecolor=style.INK, markeredgewidth=1.6, linestyle="none", zorder=3)
    ax.annotate(f"lowest: K = {best_k}", (best_k, cv[best_k]), xytext=(0, -16), textcoords="offset points",
                ha="center", va="top", fontsize=8, color=style.INK)
    ax.set_xticks(ks)
    ax.set_xlabel("K")
    ax.set_ylabel("CV error")
    ax.set_title("Cross-validation error by K")
    span = (max(errs) - min(errs)) or abs(max(errs)) * 0.05 or 0.01
    ax.set_ylim(min(errs) - 0.35 * span, max(errs) + 0.15 * span)
    style.vgrid(ax)
    fig.tight_layout()
    return fig


def ancestry_bars(q, pops, k, label):
    """One bar per animal, stacked components, animals grouped by population (largest first,
    the .fam order kept within a population)."""
    style.apply()
    pops = np.asarray(pops)
    counts = Counter(pops.tolist())
    order = sorted(counts, key=lambda p: (-counts[p], p))
    idx = np.concatenate([np.where(pops == p)[0] for p in order])
    qs = q[idx]
    n = len(idx)
    fig, ax = plt.subplots(figsize=(10, 3.4 if len(order) <= 30 else 4.0))
    # steps: each animal spans [i, i+1); drawn as filled steps, which scales to thousands of animals
    edges = np.arange(n + 1)
    bottom = np.zeros(n)
    for c in range(k):
        colour, hatch = component_style(c)
        top = bottom + qs[:, c]
        ax.stairs(top, edges, baseline=bottom, fill=True, color=colour, hatch=hatch,
                  edgecolor=style.SURFACE if hatch else None, linewidth=0, label=f"Q{c + 1}")
        bottom = top
    boundaries = np.cumsum([counts[p] for p in order])[:-1]
    for x in boundaries:
        ax.axvline(x, color=style.SURFACE, linewidth=1.5 if len(order) <= MAX_LABELLED else 0.4)
    if len(order) <= MAX_LABELLED:
        centres = np.concatenate([[0], boundaries]) + np.array([counts[p] for p in order]) / 2
        ax.set_xticks(centres)
        ax.set_xticklabels(order, rotation=90 if len(order) > 6 else 0, fontsize=6 if len(order) > 30 else 8)
    else:
        ax.set_xticks([])
        ax.set_xlabel(f"{len(order)} populations, largest first (names omitted; see the table below)")
    ax.tick_params(axis="x", length=0)
    ax.set_xlim(0, n)
    ax.set_ylim(0, 1)
    ax.set_ylabel("ancestry proportion")
    ax.set_title(f"K = {k} ({label})")
    ax.legend(loc="lower right", bbox_to_anchor=(1, 1.0), ncol=min(k, 10), fontsize=7, borderaxespad=0.4,
              handlelength=1.2, columnspacing=0.8)
    fig.tight_layout()
    return fig
