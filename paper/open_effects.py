"""The open model's readings. Usage: open_effects.py programs.json readings.jsonl"""
import json
import sys
from math import exp, log
from statistics import fmean as mean, median

from analyse import interval
from effects import load
from layout_effects import show

STYLES = ("original", "original packed", "simplified")
CONTRASTS = [("original packed", "original"), ("simplified", "original")]


def main(programs, readings):
    rows = {r["id"]: r for r in map(json.loads, open(readings))}
    groups = {}
    for p in json.load(open(programs)):
        if p["id"] != "empty" and p["style"] in STYLES and p["id"] in rows:
            groups.setdefault(p["group"], []).append(p)
    complete = {g: versions for g, versions in groups.items() if len(versions) == len(STYLES)}
    functions = load([p for versions in complete.values() for p in versions], rows.values(), {})
    cut = [{p["style"]: rows[p["id"]]["stop"] == "length" for p in versions} for versions in complete.values()]
    print(len(functions), "complete functions")

    for a, b in CONTRASTS:
        effort = [log(f[a]["effort"] / f[b]["effort"]) for f in functions]
        finished = [e for e, c in zip(effort, cut) if not (c[a] or c[b])]
        accuracy = interval([f[a]["correct"] - f[b]["correct"] for f in functions])
        print(f"{a} / {b}: effort {show(effort)}, median {exp(median(effort)):.2f}, "
              f"raised {sum(e > 0 for e in effort)}/{len(effort)}, "
              f"neither cut off {show(finished)} ({len(finished)}), accuracy "
              + "{:+.3f} [{:+.3f}, {:+.3f}]".format(*accuracy))
    for style in STYLES:
        print(f"{style:16} effort {mean(f[style]['effort'] for f in functions):5.0f}  "
              f"correct {mean(f[style]['correct'] for f in functions):.1%}  cut off {sum(c[style] for c in cut)}")


if __name__ == "__main__":
    main(*sys.argv[1:])
