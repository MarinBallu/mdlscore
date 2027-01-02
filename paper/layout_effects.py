"""Crowded lines or dense expressions? The layout study. Usage: layout_effects.py programs.json readings.jsonl"""
import json
import sys
from math import exp, log
from statistics import fmean as mean, median

from analyse import interval
from effects import load

BASES = ("original", "simplified")
CONTRASTS = {
    "packed / compact": [(f"{b} packed", f"{b} compact") for b in BASES],
    "packed / unpacked": [(f"{b} packed", b) for b in BASES],
    "compact / unpacked": [(f"{b} compact", b) for b in BASES],
    "simplified / original": [("simplified", "original")],
}


def show(values, change=exp, form="{:.2f} [{:.2f}, {:.2f}]"):
    return form.format(*map(change, interval(values)))


def main(programs, readings):
    functions = load(json.load(open(programs)), [json.loads(line) for line in open(readings)], {})
    print(f"{'ratio of':24}{'effort':>18} median raised {'length':>18} {'cost':>18} {'accuracy':>24}")
    for name, pairs in CONTRASTS.items():
        def ratios(outcome):
            return [mean(log(f[a][outcome] / f[b][outcome]) for a, b in pairs) for f in functions]
        effort = ratios("effort")
        accuracy = [mean(f[a]["correct"] - f[b]["correct"] for a, b in pairs) for f in functions]
        print(f"{name:24}{show(effort):>18} {exp(median(effort)):6.2f} {sum(e > 0 for e in effort):3}/{len(effort)} "
              f"{show(ratios('length')):>18} {show(ratios('cost')):>18}",
              show(accuracy, lambda x: x, "{:+.3f} [{:+.3f}, {:+.3f}]"))
    for style in functions[0]:
        print(f"{style:20} effort {mean(f[style]['effort'] for f in functions):6.0f}  correct {mean(f[style]['correct'] for f in functions):.1%}")


if __name__ == "__main__":
    main(*sys.argv[1:])
