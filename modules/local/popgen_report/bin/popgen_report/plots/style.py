"""One visual style for every figure (light surface, validated categorical palette)."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK_2 = "#52514e"
MUTED = "#898781"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"
REMOVED = "#c3c2b7"     # neutral track for "input" context (visible on the surface and in legends)
DATA = "#2a78d6"        # categorical slot 1 (blue): the data series
DATA_2 = "#eb6834"      # categorical slot 2 (orange): a second series, when needed
CATEGORICAL = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]

FONT = ["DejaVu Sans", "Arial", "sans-serif"]


def apply():
    plt.rcParams.update({
        "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE,
        "savefig.facecolor": SURFACE,
        "font.family": "sans-serif",
        "font.sans-serif": FONT,
        "font.size": 9,
        "axes.edgecolor": AXIS,
        "axes.labelcolor": INK_2,
        "axes.titlecolor": INK,
        "axes.titlesize": 10,
        "axes.titleweight": "bold",
        "axes.titlepad": 16,
        "axes.titlelocation": "left",
        "axes.grid": False,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "xtick.labelcolor": INK_2,
        "ytick.labelcolor": INK_2,
        "grid.color": GRID,
        "grid.linewidth": 0.6,
        "legend.frameon": False,
        "svg.hashsalt": "popgen_report",
    })


def hgrid(ax):
    ax.grid(axis="x", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)


def vgrid(ax):
    ax.grid(axis="y", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)


def threshold_line(ax, x, label, vertical=True):
    """A threshold drawn in ink (status colours stay reserved), labelled on the line."""
    if vertical:
        ax.axvline(x, color=INK, linewidth=1.2, linestyle=(0, (4, 3)))
        ax.annotate(label, xy=(x, 1), xycoords=("data", "axes fraction"), xytext=(0, 3),
                    textcoords="offset points", ha="center", va="bottom", fontsize=8, color=INK)
    else:
        ax.axhline(x, color=INK, linewidth=1.2, linestyle=(0, (4, 3)))


def fmt_int(n):
    return f"{int(n):,}"


def fmt_pct(part, whole):
    return "0%" if not whole else f"{100.0 * part / whole:.1f}%"
