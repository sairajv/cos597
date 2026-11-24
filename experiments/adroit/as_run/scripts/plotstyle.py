"""Shared matplotlib style: validated categorical palette (slots 1-4, fixed order), recessive chrome."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]  # fixed order, never cycled
SEQ_BLUE = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#1c5cab", "#104281"]
INK, INK2, MUTED, GRID, AXIS, SURFACE = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#fcfcfb"
plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 2.0, "lines.markersize": 6,
    "font.family": "sans-serif", "font.size": 10, "axes.titlesize": 11, "axes.titleweight": "bold", "legend.frameon": False,
    "figure.dpi": 150, "figure.constrained_layout.use": True, "figure.titlesize": 10, "savefig.dpi": 200, "savefig.bbox": "tight",
})
def finish(fig, path_base, caption=None):
    """Save PNG + PDF; caption (trial counts, path) goes below the axes."""
    if caption:
        fig.text(0.01, -0.03, caption, ha="left", va="top", fontsize=7.5, color=INK2, wrap=True)
    for ext in ("png", "pdf"):
        fig.savefig(f"{path_base}.{ext}")
    plt.close(fig)
