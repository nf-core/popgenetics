"""Runs of homozygosity figures."""
import numpy as np
import matplotlib.pyplot as plt

from . import style


def froh_by_population(groups, genome_mb):
    """F_ROH per animal, by population, every animal included.

    groups: list of (population, array of F_ROH), one entry per animal of that population,
    including the animals with no detected segment, whose F_ROH is 0. Those animals are the
    reason this figure exists: a mean taken only over the animals that carry a segment is
    not the population's inbreeding level.
    """
    style.apply()
    groups = sorted(groups, key=lambda g: (-float(np.mean(g[1])) if len(g[1]) else 0.0, g[0]))
    n = len(groups)
    fig, ax = plt.subplots(figsize=(7.5, max(2.4, 0.42 * n + 1.2)))
    for i, (pop, values) in enumerate(groups):
        y = n - i
        values = np.asarray(values, dtype=float)
        carriers = values > 0
        # a little vertical jitter so that overlapping animals stay countable
        offsets = np.linspace(-0.16, 0.16, len(values)) if len(values) > 1 else np.zeros(1)
        ax.scatter(values[~carriers], y + offsets[~carriers], s=18, color=style.REMOVED,
                   edgecolor=style.SURFACE, linewidth=0.5, zorder=2, label="no segment" if i == 0 else None)
        ax.scatter(values[carriers], y + offsets[carriers], s=22, color=style.DATA,
                   edgecolor=style.SURFACE, linewidth=0.5, zorder=3, label="has ROH" if i == 0 else None)
        mean = float(np.mean(values)) if len(values) else 0.0
        ax.plot([mean, mean], [y - 0.3, y + 0.3], color=style.INK, linewidth=1.6, zorder=4)
        ax.annotate(f"mean {mean:.4f}  (n={len(values)}, {int(carriers.sum())} with ROH)",
                    xy=(mean, y + 0.32), xytext=(0, 2), textcoords="offset points",
                    ha="left", va="bottom", fontsize=7.5, color=style.INK_2)
    ax.set_yticks(range(1, n + 1))
    ax.set_yticklabels([g[0] for g in reversed(groups)])
    ax.set_xlim(left=0)
    ax.set_ylim(0.4, n + 0.9)
    ax.set_xlabel(f"F_ROH per animal (total ROH length / {style.fmt_int(genome_mb)} Mb)")
    ax.set_title("Inbreeding from runs of homozygosity, by population")
    style.hgrid(ax)
    if n:
        ax.legend(loc="lower right", fontsize=8, ncol=2)
    fig.tight_layout()
    return fig


def segment_lengths(lengths_mb):
    """How long the detected segments are. Long segments mean recent common ancestry."""
    style.apply()
    fig, ax = plt.subplots(figsize=(7.0, 3.2))
    lengths_mb = np.asarray(lengths_mb, dtype=float)
    upper = float(lengths_mb.max()) if len(lengths_mb) else 1.0
    bins = np.linspace(0, upper * 1.05 if upper > 0 else 1.0, min(30, max(6, len(lengths_mb))))
    ax.hist(lengths_mb, bins=bins, color=style.DATA, edgecolor=style.SURFACE, linewidth=0.6)
    ax.yaxis.set_major_locator(plt.MaxNLocator(integer=True))
    ax.set_xlabel("segment length (Mb)")
    ax.set_ylabel("segments")
    ax.set_title("Length of each detected run of homozygosity")
    ax.annotate(f"{len(lengths_mb):,} segments\nmedian {np.median(lengths_mb):.2f} Mb\n"
                f"longest {upper:.2f} Mb",
                xy=(0.98, 0.95), xycoords="axes fraction", ha="right", va="top", fontsize=8,
                color=style.INK_2, bbox=dict(boxstyle="round,pad=0.3", fc=style.SURFACE, ec=style.GRID))
    style.vgrid(ax)
    fig.tight_layout()
    return fig


def count_vs_length(points):
    """Segments per animal against their total length, the usual way of telling recent from
    ancient inbreeding apart: few long segments sit low and right, many short ones high and left.

    points: list of (population, n_segments, total_mb)
    """
    style.apply()
    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    pops = sorted({p for p, _n, _t in points})
    colours = {pop: style.CATEGORICAL[i % len(style.CATEGORICAL)] for i, pop in enumerate(pops)}
    for pop in pops:
        xs = [t for p, _n, t in points if p == pop]
        ys = [n for p, n, _t in points if p == pop]
        ax.scatter(xs, ys, s=34, color=colours[pop], edgecolor=style.SURFACE, linewidth=0.6,
                   label=pop, zorder=3)
    ax.set_xlabel("total length of runs of homozygosity per animal (Mb)")
    ax.set_ylabel("number of segments")
    ax.yaxis.set_major_locator(plt.MaxNLocator(integer=True))
    ax.set_xlim(left=0)
    ax.set_ylim(bottom=0)
    ax.set_title("Segments per animal against their total length")
    style.vgrid(ax)
    if len(pops) <= 12:
        ax.legend(fontsize=8, ncol=2 if len(pops) > 6 else 1)
    fig.tight_layout()
    return fig
