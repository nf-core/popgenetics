"""TreeMix and OptM figures."""
import numpy as np
import matplotlib.image as mpimg
import matplotlib.pyplot as plt

from . import style


def sweep_likelihood(by_m, m_opt=None):
    """ln(likelihood) of every sweep run, against the migration count it was run with.

    by_m: {m: [ln_likelihood, ...]}, one value per replicate.

    A positive ln(likelihood) is a valid TreeMix result: it reports a density, not a
    probability, so the axis is not clipped at zero and no run is hidden for being above it.
    """
    style.apply()
    fig, ax = plt.subplots(figsize=(7.0, 3.6))
    ms = sorted(by_m)
    means = [float(np.mean(by_m[m])) for m in ms]
    for m in ms:
        values = np.asarray(by_m[m], dtype=float)
        offsets = np.linspace(-0.12, 0.12, len(values)) if len(values) > 1 else np.zeros(1)
        ax.scatter(np.full(len(values), m) + offsets, values, s=26, color=style.DATA,
                   edgecolor=style.SURFACE, linewidth=0.5, zorder=3)
    ax.plot(ms, means, color=style.INK, linewidth=1.2, zorder=2, label="mean per m")
    if m_opt is not None and m_opt in by_m:
        ax.axvline(m_opt, color=style.DATA_2, linewidth=1.4, linestyle=(0, (4, 3)), zorder=1)
        # ln(likelihood) can only rise with m, because every extra migration edge fits the data
        # at least as well. The curve therefore runs low-left to high-right, which leaves the
        # foot of the panel clear: the label sits at the bottom of the chosen-m line, turning to
        # the left of it near the right edge so it does not run off. The legend goes to the top
        # left, the other corner the curve cannot reach. The box behind the label keeps it
        # readable on the rare falling curve that breaks this assumption.
        at_right = bool(ms) and m_opt >= ms[0] + 0.8 * (ms[-1] - ms[0])
        ax.annotate(f"OptM chose m = {m_opt}", xy=(m_opt, 0), xycoords=("data", "axes fraction"),
                    xytext=(-5 if at_right else 5, 6), textcoords="offset points",
                    ha="right" if at_right else "left", va="bottom",
                    fontsize=8, color=style.DATA_2, zorder=4,
                    bbox=dict(boxstyle="round,pad=0.25", facecolor=style.SURFACE, alpha=0.85,
                              edgecolor="none"))
    ax.set_xticks(ms)
    ax.set_xlabel("migration events (m)")
    ax.set_ylabel("ln(likelihood)")
    ax.set_title("Sweep: model fit against the number of migration events")
    style.vgrid(ax)
    ax.legend(fontsize=8, loc="upper left")
    fig.tight_layout()
    return fig


def image(path, title):
    """Place a figure TreeMix itself drew into the report, unchanged.

    The tree is drawn by the plotting module from the best run's own output, so it is
    reproduced here rather than redrawn, which would risk showing a different tree.
    """
    style.apply()
    data = mpimg.imread(path)
    height, width = data.shape[0], data.shape[1]
    scale = 8.5 / max(width, 1)
    fig, ax = plt.subplots(figsize=(8.5, max(2.0, height * scale)))
    ax.imshow(data)
    ax.set_axis_off()
    ax.set_title(title)
    fig.tight_layout()
    return fig
