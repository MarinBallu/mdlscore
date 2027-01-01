"""Pack with one kind of fold only. Usage: folds.py programs.json functions.json out.json kind...

folded    values used once, conditional returns and comprehensions: the ordinary folds
named     assignment expressions: f((x := a)), when x is used again
joined    neighbouring assignments in one: x, y = a, b
branched  branches turned into expressions: f(a) if c else None

Versions without any fold of their kind are left out.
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


def named(tree):
    return (new for new in pack.folded(tree, pack.fold_value) if walruses(new) > walruses(tree))


KINDS = {"folded": ordinary, "named": named,
         "joined": lambda tree: pack.folded(tree, pack.fold_assignments),
         "branched": lambda tree: pack.folded(tree, pack.fold_branches)}


def version(job):
    kind, program, function = job
    source, call = program["code"].split(CALL)
    new, folds = pack.rewrite(source, KINDS[kind], lambda s: accepts(function, s))
    style = f"{program['style']} {kind}"
    return folds and {**program, "id": f"{program['group']}-{style}", "style": style, "code": new + CALL + call}


if __name__ == "__main__":
    functions = {f["id"]: f for f in json.load(open(sys.argv[2]))}
    jobs = [(kind, p, functions[p["group"]]) for kind in sys.argv[4:] for p in json.load(open(sys.argv[1]))
            if p["style"] in ("original", "simplified")]
    with ProcessPoolExecutor(3) as pool:
        programs = [p for p in pool.map(version, jobs) if p]
    json.dump([EMPTY] + programs, open(sys.argv[3], "w"), indent=1)
    for kind in sys.argv[4:]:
        chosen = [p for p in programs if p["style"].endswith(" " + kind)]
        print(kind, len(chosen), "versions of", len({p["group"] for p in chosen}), "functions")
