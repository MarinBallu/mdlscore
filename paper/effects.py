"""The second study's contrasts between versions of the same function.

Usage: effects.py programs.json readings.jsonl [measures.json]
"""
import json
import sys
from collections import defaultdict
from itertools import combinations
from math import exp, log
from statistics import fmean as mean, median

from analyse import interval, spearman
from read import matches

PRICE = 5  # a written token costs as much as five read ones
CONTRASTS = {  # effort of the first over the second, as a mean of log ratios
    "packing": [("original packed", "original"), ("simplified packed", "simplified")],
    "  the original": [("original packed", "original")],
    "  the simplified": [("simplified packed", "simplified")],
    "spreading": [("original spread", "original")],
    "simplifying": [("simplified", "original")],
    "commenting": [("simplified commented", "simplified")],
    "packing a bug": [("packed", "as is")],
    "spreading a bug": [("spread", "as is")],
}


def load(programs, rows, measures):
    """For each function, its versions by style."""
    overhead = next(r["input_tokens"] for r in rows if r["id"] == "empty")
    readings = defaultdict(list)
    for row in rows:
        readings[row["id"]].append(row)
    functions = defaultdict(dict)
    for p in programs:
        if p["id"] == "empty":
            continue
        rs = readings[p["id"]]
        length, effort = rs[0]["input_tokens"] - overhead, mean(r["output_tokens"] for r in rs)
        functions[p["group"]][p["style"]] = {
            "length": length, "effort": effort, "cost": length + PRICE * effort,
            "correct": mean(r["correct"] if "prompt" in p else matches(r["answer"], p["answer"]) for r in rs), **measures.get(p["id"], {})}
    return list(functions.values())


def ratios(functions, pairs, outcome):
    return [mean(log(f[a][outcome] / f[b][outcome]) for a, b in pairs) for f in functions]


def show(numbers, form="{:.2f}"):
    return "{} [{}, {}]".format(*(form.format(n) for n in numbers))


def percent(values):
    return show([exp(x) for x in interval(values)])


def report(functions):
    present = {name: pairs for name, pairs in CONTRASTS.items()
               if all(style in functions[0] for pair in pairs for style in pair)}
    print(f"{'ratio of':18}{'effort':>18}{'length':>18}{'cost':>18}{'median':>8}{'raised':>8}{'total':>7}"
          f"{'easier half':>18}{'harder half':>18}{'accuracy':>25}")
    for name, pairs in present.items():
        effort = ratios(functions, pairs, "effort")
        styles = {style for pair in pairs for style in pair}
        # Difficulty comes from the other versions, so that noise can't create a trend.
        difficulty = [mean(v["effort"] for s, v in f.items() if s not in styles or len(styles) == len(f))
                      for f in functions]
        ordered = [e for _, e in sorted(zip(difficulty, effort))]
        half = len(ordered) // 2
        total = mean(sum(f[a]["effort"] for f in functions) / sum(f[b]["effort"] for f in functions) for a, b in pairs)
        accuracy = interval([mean(f[a]["correct"] - f[b]["correct"] for a, b in pairs) for f in functions])
        print(f"{name:18}{percent(effort):>18}{percent(ratios(functions, pairs, 'length')):>18}"
              f"{percent(ratios(functions, pairs, 'cost')):>18}{exp(median(effort)):8.2f}"
              f"{sum(e > 0 for e in effort):5}/{len(effort)}{total:7.2f}"
              f"{percent(ordered[:half]):>18}{percent(ordered[half:]):>18}{show(accuracy, '{:+.3f}'):>25}")
    print(f"\n{'mean':22}{'length':>8}{'effort':>8}{'correct':>9}")
    for style in functions[0]:
        length, effort, correct = (mean(f[style][k] for f in functions) for k in ("length", "effort", "correct"))
        print(f"{style:22}{length:8.0f}{effort:8.0f}{correct:9.1%}")


def measures_report(functions):
    """How each measure ranks the versions of a function, against cost and effort."""
    def correlations(measure, outcome, styles):
        return [spearman([f[s][measure] for s in styles], [f[s][outcome] for s in styles]) for f in functions]

    def advantage(other, outcome, styles):
        """Of bits over another measure."""
        pairs = zip(correlations("bits", outcome, styles), correlations(other, outcome, styles))
        return show(interval([b - o for b, o in pairs]), "{:+.2f}")

    for f in functions:
        for v in f.values():
            v["length x nesting"] = v["length"] * v["nesting"]
            v.update({price: v["length"] + price * v["effort"] for price in (1, 2, 3, PRICE, 10, 20)})
    styles = list(functions[0])
    names = ["bits", "length", "characters", "lines", "gzip", "halstead", "cyclomatic", "nesting", "bits per token",
             "length x nesting"]
    print(f"\n{'rank correlation':18}{'cost':>22}{'effort':>22}   picks the cheaper of two versions")
    for name in names:
        picks = mean((f[a][name] < f[b][name]) == (f[a]["cost"] < f[b]["cost"])
                     for f in functions for a, b in combinations(styles, 2) if f[a][name] != f[b][name])
        print(f"{name:18}{show(interval(correlations(name, 'cost', styles))):>22}"
              f"{show(interval(correlations(name, 'effort', styles))):>22}{picks:7.0%}")
    print("\nadvantage of bits over length, in rank correlation with cost")
    for price in (1, 2, 3, PRICE, 10, 20):
        print(f"  a written token costs {price:2}   ", advantage("length", price, styles))
    for left_out in styles:
        print(f"  without {left_out:20}", advantage("length", "cost", [s for s in styles if s != left_out]))
    print("  without any packed version  ", advantage("length", "cost", [s for s in styles if "packed" not in s]))
    print("advantage of bits over")
    for name in ("halstead", "nesting", "length x nesting"):
        print(f"  {name:28}", advantage(name, "cost", styles))
    print("\nratio of              bits               nesting")
    for name, pairs in CONTRASTS.items():
        if all(style in functions[0] for pair in pairs for style in pair):
            print(f"{name:18}", *(percent(ratios(functions, pairs, k)) for k in ("bits", "nesting")))


def rereadings(functions):
    """How often code must be read from the cache before the tokens that packing saves pay for
    the extra effort. Writing to the cache costs 1.25 read tokens, and reading from it 0.1."""
    for base in ("original", "simplified"):
        saved = sum(f[base]["length"] - f[base + " packed"]["length"] for f in functions)
        extra = PRICE * sum(f[base + " packed"]["effort"] - f[base]["effort"] for f in functions)
        print(f"packing the {base} pays after {(extra / saved - 1.25) / 0.1:.0f} readings per answer")


if __name__ == "__main__":
    programs = json.load(open(sys.argv[1]))
    measures = json.load(open(sys.argv[3])) if len(sys.argv) > 3 else {}
    functions = load(programs, [json.loads(line) for line in open(sys.argv[2])], measures)
    print(f"{len(functions)} functions\n")
    report(functions)
    if measures:
        measures_report(functions)
        rereadings(functions)
