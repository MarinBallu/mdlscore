"""Plant one small bug in each function, and ask for a fix.

Usage: bugs.py functions.json programs.json   write the tasks
       bugs.py programs.json readings.jsonl functions.json   judge the fixes, on every recorded call
"""
import ast
import copy
import hashlib
import json
import re
import signal
import sys
from concurrent.futures import ProcessPoolExecutor

import pack

PROMPT = """This Python program has a bug. `{call}` returns `{wrong}`, but it should return `{right}`.

```python
{code}
```

Fix the bug with one small replacement. Reply with just this, where the old text is copied exactly from the program and appears in it only once:

<old>text to replace</old>
<new>new text</new>"""
EMPTY = {"id": "empty", "group": "empty", "style": "empty", "code": "", "answer": ""}  # to measure the overhead
SWAPS = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq,
         ast.Is: ast.IsNot, ast.IsNot: ast.Is, ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Add: ast.Sub, ast.Sub: ast.Add,
         ast.Mult: ast.Add, ast.FloorDiv: ast.Mult, ast.And: ast.Or, ast.Or: ast.And}


def mutants(source):
    """Every program that differs by one operator or by one in a number."""
    tree = ast.parse(source)
    for i, node in enumerate(ast.walk(tree)):
        for field in ("op", "ops", "value"):
            old = getattr(node, field, None)
            old = old[0] if isinstance(old, list) else old
            number = isinstance(node, ast.Constant) and type(old) is int
            if not number and type(old) not in SWAPS:
                continue
            changed = copy.deepcopy(tree)
            twin = list(ast.walk(changed))[i]
            new = old + 1 if number else SWAPS[type(old)]()
            setattr(twin, field, [new] + twin.ops[1:] if field == "ops" else new)
            yield ast.unparse(changed)


class TooSlow(Exception):
    pass


def stop(*_):
    raise TooSlow


def outcome(source, name, args):
    """The result of a call as text, or the name of the error it raises."""
    signal.signal(signal.SIGALRM, stop)
    signal.setitimer(signal.ITIMER_REAL, 0.3)
    try:
        scope = {}
        exec(source, scope)
        return repr(eval(f"{name}({args})", scope))
    except BaseException as error:
        return type(error).__name__
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


def plant(function):
    """The first bug, in a fixed shuffled order, that gives a wrong result but not always."""
    name, checks = function["name"], function["checks"]
    source = pack.strip(function["src"])
    order = sorted(set(mutants(source)), key=lambda s: hashlib.sha256(s.encode()).hexdigest())
    for buggy in order:
        sample = [outcome(buggy, name, args) != right for args, right in checks[:10]]
        if sum(sample) > 7:
            continue
        results = [outcome(buggy, name, args) for args, _ in checks]
        if "TooSlow" in results:
            continue
        wrong = [(args, got, right) for (args, right), got in zip(checks, results) if got != right]
        shown = [w for w in wrong if not w[1].isidentifier() or w[1] in ("True", "False", "None")]
        shown = [w for w in shown if len(w[0]) + len(w[1]) <= 300]
        if not shown or len(wrong) > len(checks) / 2:
            continue

        def same(new):
            return all(outcome(new, name, args) == got for (args, _), got in zip(checks, results))

        args, got, right = shown[0]
        versions = {"as is": buggy}
        for style, steps in (("packed", pack.packings), ("spread", pack.unpackings)):
            versions[style] = pack.rewrite(buggy, steps, same)[0]
        return [{"id": f"{function['id']}-{style}", "group": function["id"], "style": style, "code": code,
                 "name": name, "answer": "", "prompt": PROMPT.format(call=f"{name}({args})", wrong=got, right=right, code=code)}
                for style, code in versions.items()]
    return []


def fixed(program, checks, reply):
    """Whether the replacement applies and repairs every recorded call."""
    found = re.search(r"<old>(.*?)</old>\s*<new>(.*?)</new>", reply, re.S)
    if not found:
        return False
    for old, new in (found.groups(), [text.strip("\n") for text in found.groups()], [text.strip() for text in found.groups()]):
        if old and program["code"].count(old) == 1:
            code = program["code"].replace(old, new)
            return all(outcome(code, program["name"], args) == right for args, right in checks)
    return False


if __name__ == "__main__":
    if sys.argv[2].endswith(".jsonl"):
        programs = {p["id"]: p for p in json.load(open(sys.argv[1]))}
        checks = {f["id"]: f["checks"] for f in json.load(open(sys.argv[3]))}
        rows = [json.loads(line) for line in open(sys.argv[2])]
        for row in rows:
            program = programs[row["id"]]
            row["correct"] = fixed(program, checks.get(program["group"], []), row["answer"])
        with open(sys.argv[2], "w") as file:
            file.writelines(json.dumps(row) + "\n" for row in rows)
        print(sum(row["correct"] for row in rows), "of", len(rows), "fixed")
    else:
        with ProcessPoolExecutor(3) as pool:
            tasks = list(pool.map(plant, json.load(open(sys.argv[1]))))
        json.dump([EMPTY] + [p for versions in tasks for p in versions], open(sys.argv[2], "w"), indent=1)
        print(sum(map(bool, tasks)), "functions with a bug, of", len(tasks))
