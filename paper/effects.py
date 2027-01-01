"""The second study's contrasts between versions of the same function.

Usage: effects.py programs.json readings.jsonl [measures.json]
"""
import json
import sys
from collections import defaultdict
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
    def correlations(measure, outcome):
        return [spearman([v[measure] for v in f.values()], [v[outcome] for v in f.values()]) for f in functions]

    names = [k for k in functions[0]["original"] if k not in ("length", "effort", "cost", "correct", "tokens")]
    print(f"\n{'rank correlation':18}{'cost':>22}{'effort':>22}")
    for name in ("length", *names):
        print(f"{name:18}{show(interval(correlations(name, 'cost'))):>22}{show(interval(correlations(name, 'effort'))):>22}")
    difference = [b - t for b, t in zip(correlations("bits", "cost"), correlations("length", "cost"))]
    print("bits minus length, with cost", show(interval(difference)))


if __name__ == "__main__":
    programs = json.load(open(sys.argv[1]))
    measures = json.load(open(sys.argv[3])) if len(sys.argv) > 3 else {}
    functions = load(programs, [json.loads(line) for line in open(sys.argv[2])], measures)
    print(f"{len(functions)} functions\n")
    report(functions)
    if measures:
        measures_report(functions)
