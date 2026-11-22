"""Population figures."""
import numpy as np
import matplotlib.pyplot as plt

from . import style


def population_sizes(rows, treemix_min, after_label):
    """Animals per population: input (grey track) and after QC (blue), largest at top.

    rows: list of (population, n_input, n_after) ; n_after may be None when unknown.
    treemix_min: the TreeMix minimum animals per population, drawn as a line (None = not drawn).
    """
    style.apply()
    rows = sorted(rows, key=lambda r: (-r[1], r[0]))[::-1]
    n = len(rows)
    fig, ax = plt.subplots(figsize=(7.5, max(2.2, 0.24 * n + 1.1)))
    y = np.arange(n)
    ax.barh(y, [r[1] for r in rows], height=0.7, color=style.REMOVED, label="input")
    if any(r[2] is not None for r in rows):
        ax.barh(y, [r[2] or 0 for r in rows], height=0.42, color=style.DATA, label=after_label)
    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in rows], fontsize=7 if n > 30 else 8)
    if treemix_min is not None:
        style.threshold_line(ax, treemix_min, f"TreeMix minimum {treemix_min}")
    ax.set_xlabel("animals")
    ax.set_title("Animals per population")
    ax.legend(loc="lower right", bbox_to_anchor=(1, 1.0), ncol=2, fontsize=8, borderaxespad=0.6)
    style.hgrid(ax)
    fig.tight_layout()
    return fig
