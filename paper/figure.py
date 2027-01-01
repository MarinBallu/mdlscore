"""Draw the paper's figure. Usage: figure.py"""
import json
from math import exp

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

from analyse import interval
from effects import CONTRASTS, load, ratios

READERS = {"haiku": "Haiku 5.5", "sonnet": "Sonnet 5.6"}
ROWS = {"packing": "pack", "simplifying": "simplify", "spreading": "spread", "commenting": "comment"}
SERIES = (("length", "tokens to read", "#257de0", "s"), ("bits", "bits to describe", "#00b894", "D"),
          ("effort", "tokens to work it out", "#f47230", "o"))
INK, GREY, GRID = "#191919", "#666666", "#e4e4e4"

plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 8, "axes.edgecolor": GRID, "text.color": INK, "axes.titlesize": 9,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False, "pdf.fonttype": 42,
    "xtick.color": GREY, "ytick.color": INK,
})


def main():
    programs, measures = (json.load(open(f"data/twins{part}.json")) for part in ("", "_measures"))
    fig, axes = plt.subplots(1, 2, figsize=(6.3, 2.5), sharey=True, sharex=True)
    for ax, (reader, title) in zip(axes, READERS.items()):
        functions = load(programs, [json.loads(line) for line in open(f"data/twins_{reader}.jsonl")], measures)
        for y, name in enumerate(ROWS):
            for i, (outcome, label, color, marker) in enumerate(SERIES):
                middle, low, high = map(exp, interval(ratios(functions, CONTRASTS[name], outcome)))
                height = y + 0.24 * (i - 1)
                ax.plot([low, high], [height, height], color=color, lw=1.8, solid_capstyle="round")
                ax.plot(middle, height, marker, color=color, ms=6 if marker != "D" else 5, mec="white", mew=0.8,
                        label=label if y == 0 else None)
        ax.axvline(1, color=GREY, lw=0.8, zorder=1)
        ax.set_xscale("log")
        ax.xaxis.set_major_locator(FixedLocator((0.7, 1, 1.4, 1.8)))
        ax.xaxis.set_minor_locator(NullLocator())
        ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:g}×"))
        ax.grid(axis="x", color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.set_yticks(range(len(ROWS)), ROWS.values())
        ax.tick_params(length=0)
        ax.set_title(title, loc="left")
    axes[0].invert_yaxis()
    fig.supxlabel("compared with the code before the change", fontsize=8, color=GREY, y=0.05)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper right", ncols=3, frameon=False, labelcolor=GREY,
               bbox_to_anchor=(1, 1.07))
    fig.tight_layout()
    fig.savefig("effects.pdf", bbox_inches="tight")


if __name__ == "__main__":
    main()
