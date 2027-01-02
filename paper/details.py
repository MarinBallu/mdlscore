"""Smaller checks quoted in the paper: what simplifying changes, and which functions carry the effects.

Usage: details.py
"""
import ast
import json
from collections import defaultdict
from math import exp, log
from statistics import fmean as mean

from analyse import interval
from effects import load
from operations import run

BLOCKS = (ast.If, ast.For, ast.While, ast.With, ast.Try)


def show(values):
    return "{:.2f} [{:.2f}, {:.2f}] of {}".format(*map(exp, interval(values)), len(values)) if len(values) > 2 else "-"


def depth(node, level=0):
    return max([level] + [depth(child, level + isinstance(node, BLOCKS)) for child in ast.iter_child_nodes(node)])


def describe(source):
    nodes = list(ast.walk(ast.parse(source)))
    return {"branches": sum(isinstance(n, (ast.If, ast.IfExp)) for n in nodes),
            "loops": sum(isinstance(n, (ast.For, ast.While)) for n in nodes),
            "nested blocks": depth(ast.parse(source)),
            "functions": sum(isinstance(n, (ast.FunctionDef, ast.Lambda)) for n in nodes)}


def names(source):
    return {n.id for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}


def by_package(functions, values):
    """An interval that resamples packages instead of functions."""
    packages = defaultdict(list)
    for f, value in zip(functions, values):
        packages[f.split(":")[0]].append(value)
    return "{:.2f} [{:.2f}, {:.2f}]".format(*map(exp, interval(list(packages.values()), lambda chosen: mean(sum(chosen, [])))))


def main():
    programs = json.load(open("data/twins.json"))
    code = {(p["group"], p["style"]): p["code"] for p in programs if p["code"]}
    functions = list(dict.fromkeys(f for f, _ in code))
    pairs = [(code[f, "original"], code[f, "simplified"]) for f in functions]
    print("simplified versions with new names:", sum(bool(names(b) - names(a)) for a, b in pairs))
    for feature in describe(pairs[0][0]):
        before, after = ([describe(source)[feature] for source in side] for side in zip(*pairs))
        print(f"{feature:14} fewer in {sum(b < a for a, b in zip(before, after))}, "
              f"more in {sum(b > a for a, b in zip(before, after))}")
    operations = {f: run(code[f, "simplified"])[1] / run(code[f, "original"])[1] for f in functions}
    print("same number of operations:", sum(r == 1 for r in operations.values()))
    for reader in ("haiku", "sonnet"):
        rows = [json.loads(line) for line in open(f"data/twins_{reader}.jsonl")]
        by_name = dict(zip(functions, load(programs, rows, {})))
        thought = defaultdict(list)
        for row in rows:
            thought[row["id"]].append(row["thinking_tokens"] > 0)
        print(f"\n{reader}: {1 - mean(t for ts in thought.values() for t in ts):.0%} of readings without hidden thinking")

        def effect(style, base, chosen=lambda f: True):
            return show([log(by_name[f][style]["effort"] / by_name[f][base]["effort"]) for f in functions if chosen(f)])

        def shorter(f):
            return by_name[f]["simplified"]["length"] < 0.95 * by_name[f]["original"]["length"]

        print("simplifying, operations within 5%      ", effect("simplified", "original", lambda f: abs(operations[f] - 1) <= 0.05))
        print("simplifying, code at least 5% shorter  ", effect("simplified", "original", shorter))
        print("simplifying, code not shorter          ", effect("simplified", "original", lambda f: not shorter(f)))
        for style, base in (("simplified", "original"), ("original packed", "original"), ("simplified packed", "simplified")):
            print(f"{style + ' / ' + base + ', always thinking':48}", effect(
                style, base, lambda f: all(thought[f"{f}-{style}"] + thought[f"{f}-{base}"])))
        packing = [mean(log(by_name[f][f"{base} packed"]["effort"] / by_name[f][base]["effort"])
                        for base in ("original", "simplified")) for f in functions]
        print("packing, resampling packages            ", by_package(functions, packing))
        bugs = json.load(open("data/bugs.json"))
        found = load(bugs, [json.loads(line) for line in open(f"data/bugs_{reader}.jsonl")], {})
        print("repair, packed / spread                ", show([log(f["packed"]["effort"] / f["spread"]["effort"]) for f in found]))


if __name__ == "__main__":
    main()
