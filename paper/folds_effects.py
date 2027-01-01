"""The effect of each kind of fold, next to that of all folds on the same functions. Usage: folds_effects.py"""
import json
from math import exp, log
from statistics import fmean as mean, median

from analyse import interval
from effects import load
from pack import statements

KINDS = {"folded": "ordinary", "named": "named", "joined": "joined", "branched": "branched"}
PARTS = ("twins", "ordinary", "folds")


def show(values):
    return "{:.2f} [{:.2f}, {:.2f}]".format(*map(exp, interval(values)))


def main():
    programs = [p for part in PARTS for p in json.load(open(f"data/{part}.json"))]
    measures = {k: v for part in PARTS for k, v in json.load(open(f"data/{part}_measures.json")).items()}
    size = {(p["group"], p["style"]): statements(p["code"]) for p in programs}
    for reader in ("haiku", "sonnet"):
        rows = [json.loads(line) for part in PARTS for line in open(f"data/{part}_{reader}.jsonl")]
        functions = load(programs, rows, measures)
        print(f"\n{reader:16}statements {'effort':>18} median raised {'length':>18} {'bits':>18}   all folds: effort")
        for kind, label in KINDS.items():
            kept = [n / size[f, s.rsplit(" ", 1)[0]] for (f, s), n in size.items() if s.endswith(" " + kind)]
            present = [(f, [b for b in ("original", "simplified") if f"{b} {kind}" in f]) for f in functions]
            present = [(f, bases) for f, bases in present if bases]

            def ratios(outcome, kind):
                return [mean(log(f[f"{b} {kind}"][outcome] / f[b][outcome]) for b in bases) for f, bases in present]

            effort = ratios("effort", kind)
            print(f"{label:16}{mean(kept):10.2f} {show(effort):>18} {exp(median(effort)):6.2f} "
                  f"{sum(e > 0 for e in effort):3}/{len(effort)} {show(ratios('length', kind)):>18} "
                  f"{show(ratios('bits', kind)):>18}   {show(ratios('effort', 'packed'))}")


if __name__ == "__main__":
    main()
