"""Which kind of fold costs effort, and which measure sees it. Usage: folds_effects.py"""
import ast
import json
from itertools import combinations
from math import exp, log
from statistics import fmean as mean, median

from analyse import interval, spearman
from effects import load
from folds import walruses
from pack import statements

KINDS = {"folded": "ordinary", "joined": "joined", "named": "named", "branched": "branched", "packed": "all folds"}
PARTS = ("twins", "ordinary", "folds")
MEASURES = ("bits", "length", "characters", "lines", "gzip", "halstead", "cyclomatic", "nesting", "length x nesting")


def show(values, change=exp, form="{:.2f} [{:.2f}, {:.2f}]"):
    return form.format(*map(change, interval(values)))


def same(x):
    return x


def ratios(functions, kind, outcome, chosen=lambda name, style: True):
    """For each function, the mean log ratio over the bases where this kind of fold applies."""
    found = []
    for name, f in functions.items():
        logs = [log(f[f"{b} {kind}"][outcome] / f[b][outcome]) for b in ("original", "simplified")
                if f"{b} {kind}" in f and chosen(name, f"{b} {kind}")]
        if logs:
            found.append(mean(logs))
    return found


def agreement(versions, measure):
    return spearman([v[measure] for v in versions], [v["cost"] for v in versions])


def main():
    programs = [p for part in PARTS for p in json.load(open(f"data/{part}.json"))]
    measures = {k: v for part in PARTS for k, v in json.load(open(f"data/{part}_measures.json")).items()}
    code = {(p["group"], p["style"]): p["code"] for p in programs}
    names = list(dict.fromkeys(p["group"] for p in programs if p["group"] != "empty"))

    def count(kind, node):
        """In how many versions this kind of fold adds such a node."""
        def nodes(source):
            return sum(isinstance(n, node) for n in ast.walk(ast.parse(source)))
        return sum(nodes(c) > nodes(code[f, s.rsplit(" ", 1)[0]]) for (f, s), c in code.items() if s.endswith(" " + kind))

    print("versions that gain", {
        f"{label}: {what}": count(kind, node) for kind, label in KINDS.items() for what, node in
        {"comprehension": (ast.ListComp, ast.SetComp, ast.DictComp), "conditional expression": ast.IfExp,
         ":=": ast.NamedExpr}.items()})
    for reader in ("haiku", "sonnet"):
        rows = [json.loads(line) for part in PARTS for line in open(f"data/{part}_{reader}.jsonl")]
        functions = dict(zip(names, load(programs, rows, measures)))
        for f in functions.values():
            for v in f.values():
                v["length x nesting"] = v["length"] * v["nesting"]

        print(f"\n{reader:12}statements {'effort':>18} median raised {'length':>18} {'bits':>18} {'nesting':>18} {'cost':>18}")
        for kind, label in KINDS.items():
            kept = [statements(c) / statements(code[f, s.rsplit(" ", 1)[0]]) for (f, s), c in code.items()
                    if s.endswith(" " + kind)]
            effort = ratios(functions, kind, "effort")
            print(f"{label:12}{mean(kept):10.2f} {show(effort):>18} {exp(median(effort)):6.2f} "
                  f"{sum(e > 0 for e in effort):3}/{len(effort)}",
                  *(f"{show(ratios(functions, kind, k)):>18}" for k in ("length", "bits", "nesting", "cost")))

        def free(name, style):
            return walruses(ast.parse(code[name, style])) <= walruses(ast.parse(code[name, style.rsplit(" ", 1)[0]]))

        for label, chosen in (("without new :=", free), ("with new :=", lambda *v: not free(*v))):
            effort = ratios(functions, "branched", "effort", chosen)
            print(f"branched, {label:15}", show(effort), len(effort), "functions")
        extra = [log(f["original packed"]["effort"] / f["original"]["effort"]) for f in functions.values()]
        saved = [-log(f["original packed"]["length"] / f["original"]["length"]) for f in functions.values()]
        print("rank correlation across functions of tokens saved and effort added by packing", round(spearman(saved, extra), 2))

        print("rank correlation with cost, and how often the cheaper of two versions is picked")
        sets = {"every version": lambda s: True, "unpacked and one kind of fold": lambda s: not s.endswith("packed")
                and s not in ("original spread", "simplified commented")}
        for label, chosen in sets.items():
            groups = [[v for s, v in f.items() if chosen(s)] for f in functions.values()]
            print(" ", label)
            for m in MEASURES:
                scores = [agreement(g, m) for g in groups]
                gain = [agreement(g, "bits") - s for g, s in zip(groups, scores)]
                picks = mean((a[m] < b[m]) == (a["cost"] < b["cost"]) for g in groups for a, b in combinations(g, 2) if a[m] != b[m])
                print(f"    {m:18}{show(scores, same)}  {picks:.0%}   bits ahead by", show(gain, same, "{:+.2f} [{:+.2f}, {:+.2f}]"))


if __name__ == "__main__":
    main()
