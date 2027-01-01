"""Compare ordinary folds with all folds, on the same functions. Usage: ordinary_effects.py"""
import json
from math import log
from statistics import fmean as mean

from effects import load, percent
from pack import statements


def main():
    parts = [[json.load(open(f"data/{name}{kind}.json")) for name in ("twins", "ordinary")] for kind in ("", "_measures")]
    programs, measures = parts[0][0] + parts[0][1], parts[1][0] | parts[1][1]
    length = {(p["group"], p["style"]): statements(p["code"]) for p in programs}
    kept = [length[f, style] / length[f, style.removesuffix(" folded")] for f, style in length if style.endswith("folded")]
    print(f"ordinary folds keep {mean(kept):.2f} of the statements")
    for reader in ("haiku", "sonnet"):
        rows = [json.loads(line) for name in ("twins", "ordinary") for line in open(f"data/{name}_{reader}.jsonl")]
        functions = [f for f in load(programs, rows, measures) if any(style.endswith("folded") for style in f)]
        for kind, label in ((" folded", "ordinary folds"), (" packed", "all folds")):
            values = {k: [mean(log(f[base + kind][k] / f[base][k]) for base in ("original", "simplified")
                               if base + " folded" in f) for f in functions] for k in ("effort", "length", "bits")}
            print(f"{reader:7}{label:15}", *(f"{k} {percent(v)}  " for k, v in values.items()),
                  f"raised in {sum(x > 0 for x in values['effort'])} of {len(functions)}")


if __name__ == "__main__":
    main()
