"""Exploratory: what each style costs next to the original, and the paper's figures."""
import json
from math import exp, log
from statistics import mean

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

from analyse import correlations, interval, load

STYLES = ("clear", "renamed", "short", "packed", "wordy")
COLORS = dict(zip(("short", "packed", "clear", "wordy", "renamed"),
                  ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac")))
READERS = {"haiku": "Haiku 5.5", "sonnet": "Sonnet 5.6"}
WEIGHTS = (1, 2, 5, 10, 20, 50)
INK, GREY, GRID = "#191919", "#666666", "#e4e4e4"

plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 8, "axes.edgecolor": GRID, "text.color": INK,
    "axes.labelcolor": GREY, "xtick.color": GREY, "ytick.color": INK, "axes.titlesize": 9,
    "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42,
})


def read(dataset, reader):
    return load(json.load(open(f"data/{dataset}.json")),
                json.load(open(f"data/{dataset}_measures.json")),
                [json.loads(line) for line in open(f"data/{dataset}_{reader}.jsonl")])


def geometric_mean(ratios):
    return exp(mean(map(log, ratios)))


def relative(groups, style, value):
    """A style's value over the original's: geometric mean over functions, with interval."""
    by_style = [{v["style"]: v for v in g} for g in groups]
    return interval([value(g[style]) / value(g["original"]) for g in by_style], geometric_mean)


def weighted(weight):
    return lambda v: v["tokens"] + weight * v["effort"]


def log_axis(axis, ticks):
    axis.set_major_locator(FixedLocator(ticks))
    axis.set_minor_locator(NullLocator())
    axis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:g}×"))


def figure_styles(real):
    fig, axes = plt.subplots(1, 2, figsize=(6.3, 2.3), sharey=True)
    for ax, (reader, groups) in zip(axes, real.items()):
        for i, (label, value, color, marker) in enumerate((
            ("code to read", lambda v: v["tokens"], "#257de0", "s"),
            ("tokens to work it out", lambda v: v["effort"], "#f47230", "o"),
        )):
            for y, style in enumerate(STYLES):
                middle, low, high = relative(groups, style, value)
                y += 0.17 * (2 * i - 1)
                ax.plot([low, high], [y, y], color=color, lw=1.5, solid_capstyle="round")
                ax.plot(middle, y, marker, color=color, ms=6, mec="white", mew=0.8,
                        label=label if style == STYLES[0] else None)
        ax.axvline(1, color=GREY, lw=0.8, zorder=1)
        ax.set_xscale("log")
        log_axis(ax.xaxis, (0.5, 1, 2, 4))
        ax.grid(axis="x", color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.set_title(READERS[reader], loc="left", color=INK)
        ax.set_yticks(range(len(STYLES)), STYLES)
        ax.tick_params(length=0)
        ax.spines["left"].set_visible(False)
    axes[0].invert_yaxis()
    fig.supxlabel("compared with the original code", fontsize=8, color=GREY, y=0.06)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper right", ncols=2, frameon=False, labelcolor=GREY,
               bbox_to_anchor=(1, 1.07))
    fig.tight_layout()
    fig.savefig("styles.pdf", bbox_inches="tight")


def figure_price(real):
    fig, axes = plt.subplots(1, 2, figsize=(6.3, 2.7), sharey=True)
    weights = [10 ** (k / 20 * log(50) / log(10)) for k in range(21)]
    for ax, (reader, groups) in zip(axes, real.items()):
        for style in ("short", "packed", "clear", "wordy"):
            by_style = [{v["style"]: v for v in g} for g in groups]
            costs = [geometric_mean([weighted(w)(g[style]) / weighted(w)(g["original"])
                                     for g in by_style]) for w in weights]
            ax.plot(weights, costs, color=COLORS[style], lw=2, solid_capstyle="round", label=style)
            ax.annotate(style, (weights[0], costs[0]), xytext=(-5, 0), textcoords="offset points",
                        ha="right", va="center", color=INK, fontsize=7)
        ax.axhline(1, color=GREY, lw=0.8, zorder=1)
        ax.axvline(5, color=GREY, lw=0.8, ls=(0, (2, 2)), zorder=0)
        ax.text(5.4, 0.65, "API prices", color=GREY, fontsize=7)
        ax.set_xscale("log")
        ax.set_yscale("log")
        log_axis(ax.xaxis, (1, 2, 5, 10, 20, 50))
        log_axis(ax.yaxis, (0.7, 1, 1.5, 2, 3))
        ax.set_ylim(0.62, 3.3)
        ax.set_xlim(0.45, 55)
        ax.grid(axis="y", color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.tick_params(length=0)
        ax.set_title(READERS[reader], loc="left", color=INK)
    axes[0].set_ylabel("cost compared with the original")
    fig.supxlabel("price of a written token, in read tokens", fontsize=8, color=GREY, y=0.05)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper right", ncols=4, frameon=False, labelcolor=GREY,
               bbox_to_anchor=(1, 1.06))
    fig.tight_layout()
    fig.savefig("price.pdf", bbox_inches="tight")


def show(numbers):
    return "{:5.2f} [{:.2f}, {:.2f}]".format(*numbers)


if __name__ == "__main__":
    real = {reader: read("real", reader) for reader in READERS}
    for reader, groups in real.items():
        print(f"\n== real functions, {READERS[reader]}: each style over the original")
        print(f"{'':9}{'length':>19}{'effort':>19}{'cost at 1:1':>19}{'cost at 5:1':>19}{'accuracy':>23}")
        for style in STYLES:
            by_style = [{v["style"]: v for v in g} for g in groups]
            accuracy = interval([g[style]["correct"] - g["original"]["correct"] for g in by_style])
            print(f"{style:9}", show(relative(groups, style, lambda v: v["tokens"])),
                  show(relative(groups, style, lambda v: v["effort"])),
                  show(relative(groups, style, weighted(1))),
                  show(relative(groups, style, weighted(5))),
                  "{:+6.3f} [{:+.3f}, {:+.3f}]".format(*accuracy))
        by_style = [{v["style"]: v for v in g} for g in groups]
        for w in (1, 5):
            print(f"short over clear at {w}:1", show(interval(
                [weighted(w)(g["short"]) / weighted(w)(g["clear"]) for g in by_style], geometric_mean)))
    print("\n== generated 30-step pipelines, mean effort (steps per line, out of 30)")
    for reader in READERS:
        steps = {1: "flat", 2: "pack2", 3: "pack3", 5: "pack5", 10: "pack10", 30: "golfed"}
        groups = [{v["style"]: v for v in g} for g in read("generated", reader)]
        groups = [g for g in groups if "pack2" in g]
        print(READERS[reader], {n: round(mean(g[s]["effort"] for g in groups)) for n, s in steps.items()})
    figure_styles(real)
    figure_price(real)
