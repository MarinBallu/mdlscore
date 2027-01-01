"""Turn functions seen in a package's tests into standalone programs that print one result.

Usage: slice.py, from a directory with src/<package>-<version>/ and calls/<package>-<version>.json.
Writes pool.json.
"""
import ast
import builtins
import dis
import glob
import json
import os
import re
import signal
import sys
import warnings
from collections import Counter

STANDARD = {"math", "itertools", "functools", "operator", "collections", "bisect", "heapq", "string"}
WORD = re.compile(r"\w+|[^\w\s]")
NUMBER = re.compile(r"\d\.\d|inf|nan|e-\d")  # results with decimals are left out
TRIVIAL = ("True", "False", "''", "[]", "()", "{}", "0", "1")
WORDS, LINES_RUN = (80, 900), (25, 250)
LONGEST_PART, LONGEST_ARGS, LONGEST_RESULT = 4500, 260, 40
LEAST_CHECKS, TYPICAL_LINES = 3, 100
IMPORTED, VALUE, DEFINITION = range(3)  # the order of the parts of a program
trees = {}


class Unusable(Exception):
    """Why a function can't be used. The first word is counted."""


class TooSlow(Exception):
    pass


def stop(*_):
    raise TooSlow


signal.signal(signal.SIGALRM, stop)


def package_root(package):
    path = f"src/{package}"
    return path + "/src" if os.path.isdir(path + "/src") else path


def parse(path):
    if path not in trees:
        trees[path] = ast.parse(open(path, encoding="utf8").read())
    return trees[path]


class Strip(ast.NodeTransformer):
    """Remove docstrings and annotations."""

    def visit_FunctionDef(self, node):
        self.generic_visit(node)
        node.returns = None
        arguments = node.args
        for a in (*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs, arguments.vararg, arguments.kwarg):
            if a:
                a.annotation = None
        if ast.get_docstring(node) is not None:
            node.body = node.body[1:] or [ast.Pass()]
        return node

    def visit_AnnAssign(self, node):
        return ast.Assign(targets=[node.target], value=node.value, lineno=0) if node.value else None


def free_names(code):
    """The global names a compiled program reads."""
    for instruction in dis.get_instructions(code):
        if instruction.opname in ("LOAD_GLOBAL", "LOAD_NAME"):
            yield instruction.argval
    for constant in code.co_consts:
        if hasattr(constant, "co_code"):
            yield from free_names(constant)


def find(path, name):
    """The statement of a module that gives a name its value."""
    found = None
    for top in parse(path).body:
        for node in top.body if isinstance(top, ast.Try) else [top]:
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                names = [node.name]
            elif isinstance(node, ast.Assign) and len(node.targets) == 1:
                names = [getattr(node.targets[0], "id", None)]
            elif isinstance(node, ast.AnnAssign) and node.value:
                names = [getattr(node.target, "id", None)]
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [a.asname or a.name for a in node.names]
            else:
                names = []
            if name in names:
                found = node
    return found


def simplified(node):
    """A definition without what the program doesn't need."""
    node = Strip().visit(ast.fix_missing_locations(ast.parse(ast.unparse(node)).body[0]))
    if isinstance(node, ast.ClassDef):
        base = getattr(builtins, getattr(node.bases[0], "id", ""), None) if len(node.bases) == 1 else None
        if not (isinstance(base, type) and issubclass(base, Exception)):
            raise Unusable("class")
        node.body, node.decorator_list = [ast.Pass()], []
    if isinstance(node, ast.FunctionDef):
        node.decorator_list = [d for d in node.decorator_list if "cache" not in ast.unparse(d)]
        if node.decorator_list:
            raise Unusable("decorator")
        if any(isinstance(n, (ast.Global, ast.Import, ast.ImportFrom, ast.With)) for n in ast.walk(node)):
            raise Unusable("construct")
    return node


def parts(root, path, name):
    """The function and everything it needs, in the order they should appear."""
    found, done = [], {}

    def follow(path, node, name):
        """Keep an import from the standard library, or go to the module it names."""
        alias = next(a for a in node.names if (a.asname or a.name) == name)
        plain = isinstance(node, ast.Import)
        module = alias.name if plain else node.module or ""
        if plain or (not node.level and module.split(".")[0] in STANDARD):
            if module.split(".")[0] not in STANDARD:
                raise Unusable("import")
            done[name] = path
            found.append((IMPORTED, ast.Import([alias]) if plain else ast.ImportFrom(module, [alias], 0)))
            return
        if alias.asname and alias.asname != alias.name:
            raise Unusable("alias")
        base = os.path.dirname(path) if node.level else root
        for _ in range(node.level - 1):
            base = os.path.dirname(base)
        target = os.path.join(base, *module.split("."))
        for candidate in (target + ".py", target + "/__init__.py"):
            if os.path.isfile(candidate):
                return need(candidate, alias.name)
        raise Unusable("module")

    def need(path, name):
        if name in done:
            if done[name] != path:
                raise Unusable("clash")
            return
        node = find(path, name)
        if node is None:
            if hasattr(builtins, name):
                return
            raise Unusable("unresolved")
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            return follow(path, node, name)
        node = simplified(node)
        source = ast.unparse(node)
        if len(source) > LONGEST_PART:
            raise Unusable("big")
        done[name] = path
        for other in dict.fromkeys(free_names(compile(source, "part", "exec"))):
            if other != name:
                need(path, other)
        found.append((DEFINITION if isinstance(node, (ast.FunctionDef, ast.ClassDef)) else VALUE, node))

    need(path, name)
    return [node for _, node in sorted(found, key=lambda part: part[0])]


def show(source, name, args):
    """The result of a call as text, and the number of lines run."""
    scope, lines = {}, 0

    def trace(frame, event, _):
        nonlocal lines
        if frame.f_code.co_filename != "slice":
            return None
        lines += event == "line"
        return trace

    signal.setitimer(signal.ITIMER_REAL, 1.0)
    try:
        exec(compile(source, "slice", "exec"), scope)
        sys.settrace(trace)
        return repr(eval(f"{name}({args})", scope)), lines
    finally:
        sys.settrace(None)
        signal.setitimer(signal.ITIMER_REAL, 0)


def written(function, call):
    """The arguments of a recorded call as one would write them, without the defaults."""
    arguments = function.args
    positional = [a.arg for a in arguments.posonlyargs + arguments.args]
    first = len(positional) - len(arguments.defaults)
    defaults = dict(zip(positional[first:], map(ast.unparse, arguments.defaults)))
    keywords = {a.arg: ast.unparse(d) if d else None for a, d in zip(arguments.kwonlyargs, arguments.kw_defaults)}
    values = eval(call)
    given = [i for i, a in enumerate(positional) if repr(values[a]) != defaults.get(a)]
    shown = [repr(values[a]) for a in positional[:given[-1] + 1 if given else 0]]
    return ", ".join(shown + [f"{a}={values[a]!r}" for a in keywords if repr(values[a]) != keywords[a]])


def usable(package, key, calls):
    """A function as an entry of the pool, if it follows the rules."""
    path, name = key.split("::")
    root = package_root(package)
    nodes = parts(root, f"{root}/{path}", name)
    source = "\n\n".join(map(ast.unparse, nodes))
    functions = [n for n in nodes if isinstance(n, ast.FunctionDef)]
    words = len(WORD.findall(source))
    if not functions:
        raise Unusable("none")
    if not WORDS[0] <= words <= WORDS[1]:
        raise Unusable("size")
    function = next(n for n in functions if n.name == name)
    checks, wrong = [], False
    for call, right in calls.items():
        if (len(call) > LONGEST_ARGS or not 1 <= len(right) <= LONGEST_RESULT or right in TRIVIAL
                or NUMBER.search(call) or NUMBER.search(right)):
            continue
        args = written(function, call)
        try:
            result, lines = show(source, name, args)
        except BaseException:
            wrong = True
            continue
        wrong |= result != right
        checks.append((lines, args, right))
    if wrong:
        raise Unusable("result differs")
    suitable = [c for c in checks if LINES_RUN[0] <= c[0] <= LINES_RUN[1]]
    if len(checks) < LEAST_CHECKS or not suitable:
        raise Unusable("too few or too short runs")
    lines, args, result = min(suitable, key=lambda c: (abs(c[0] - TYPICAL_LINES), c[1]))
    return {"pkg": package, "file": path, "name": name, "src": source, "args": args, "result": result,
            "lines_run": lines, "functions": len(functions), "words": words, "checks": [[a, r] for _, a, r in checks]}


def main():
    warnings.simplefilter("ignore")
    pool, why = [], Counter()
    for recorded in sorted(glob.glob("calls/*.json")):
        package = os.path.basename(recorded)[:-5]
        for key, calls in json.load(open(recorded)).items():
            try:
                pool.append(usable(package, key, calls))
            except Unusable as reason:
                why[str(reason).split()[0]] += 1
            except (TooSlow, RecursionError, SyntaxError, KeyError, StopIteration) as error:
                why[type(error).__name__] += 1
    json.dump(pool, open("pool.json", "w"), indent=1)
    print(len(pool), "usable;", dict(why))


if __name__ == "__main__":
    main()
