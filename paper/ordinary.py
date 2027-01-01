"""Pack with ordinary folds only: values used once, conditional returns and comprehensions.

Usage: ordinary.py programs.json functions.json out.json
Exploratory: added after seeing the second study's results for Sonnet. It leaves out assignment
expressions, tuple assignments and branches turned into expressions, which are less usual.
Versions without any ordinary fold are left out.
"""
import ast
import json
import sys
from concurrent.futures import ProcessPoolExecutor

import pack
from twins import EMPTY, accepts

CALL = "\n\n\nprint("


def walruses(tree):
    return sum(isinstance(node, ast.NamedExpr) for node in ast.walk(tree))


def ordinary(tree):
    for fold in (pack.fold_loop, pack.fold_choice, pack.fold_value):
        yield from (new for new in pack.folded(tree, fold) if walruses(new) <= walruses(tree))


def version(job):
    program, function = job
    source, call = program["code"].split(CALL)
    new, folds = pack.rewrite(source, ordinary, lambda s: accepts(function, s))
    style = program["style"] + " folded"
    return folds and {**program, "id": f"{program['group']}-{style}", "style": style, "code": new + CALL + call}


if __name__ == "__main__":
    functions = {f["id"]: f for f in json.load(open(sys.argv[2]))}
    jobs = [(p, functions[p["group"]]) for p in json.load(open(sys.argv[1]))
            if p["style"] in ("original", "simplified")]
    with ProcessPoolExecutor(3) as pool:
        programs = [p for p in pool.map(version, jobs) if p]
    json.dump([EMPTY] + programs, open(sys.argv[3], "w"), indent=1)
    print(len(programs), "versions of", len({p["group"] for p in programs}), "functions")
