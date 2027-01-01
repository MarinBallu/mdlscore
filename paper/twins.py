"""Write each function in the versions of the second study. Usage: twins.py functions.json programs.json limit

A model simplifies the function once. Scripts do the rest: they remove comments, pack the same
operations into fewer statements, or spread them over more.
"""
import ast
import json
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

import pack
from slice import show
from versions import ASK, STYLES, ask

EMPTY = {"id": "empty", "group": "empty", "style": "empty", "code": "", "answer": ""}  # to measure the overhead
TRIES = 3
FEWER = 0.9  # packing must remove at least a tenth of the statements


def accepts(function, source, checks=None):
    """Whether a program gives the recorded result of every recorded call."""
    try:
        return all(show(source, function["name"], args)[0] == right
                   for args, right in function["checks"][:checks])
    except BaseException:
        return False


def simplify(function):
    """The function rewritten by a model to be as easy to understand as possible."""
    prompt = ASK.format(function["src"] + "\n", STYLES["clear"], function["name"])
    for _ in range(TRIES):
        try:
            code = ask(prompt)[0]
        except Exception as error:
            print("call failed", function["id"], type(error).__name__, flush=True)
            continue
        if code:
            return code


def rewrite(source, steps, function):
    new, _ = pack.rewrite(source, steps, lambda s: accepts(function, s, 12))
    if not accepts(function, new):
        new, _ = pack.rewrite(source, steps, lambda s: accepts(function, s))
    return new


def versions(job):
    function, commented = job
    if not commented or not accepts(function, commented):
        return None
    original, simplified = pack.strip(function["src"]), pack.strip(commented)
    if not accepts(function, original) or not accepts(function, simplified):
        return None
    made = {
        "original": original,
        "original spread": rewrite(original, pack.unpackings, function),
        "original packed": rewrite(original, pack.packings, function),
        "simplified": simplified,
        "simplified packed": rewrite(simplified, pack.packings, function),
        "simplified commented": commented,
    }
    for base in ("original", "simplified"):
        if pack.statements(made[base + " packed"]) > FEWER * pack.statements(made[base]):
            return None
    return made


def main(functions, out, limit):
    functions = json.load(open(functions))
    with ThreadPoolExecutor(6) as pool:
        commented = list(pool.map(simplify, functions))
    with ProcessPoolExecutor(3) as pool:
        made = list(pool.map(versions, zip(functions, commented)))
    kept = [(f, m) for f, m in zip(functions, made) if m][:int(limit)]
    programs = [EMPTY] + [
        {"id": f"{f['id']}-{style}", "group": f["id"], "style": style, "answer": str(ast.literal_eval(f["result"])),
         "code": f"{code.rstrip()}\n\n\nprint({f['name']}({f['args']}))\n"}
        for f, m in kept for style, code in m.items()
    ]
    json.dump(programs, open(out, "w"), indent=1)
    print(len(functions), "functions,", sum(map(bool, made)), "suitable,", len(kept), "kept")


if __name__ == "__main__":
    main(*sys.argv[1:])
