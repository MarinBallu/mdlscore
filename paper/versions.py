"""Write each function in the six styles of the first study. Usage: versions.py functions.json programs.json"""
import ast
import contextlib
import io
import json
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

from slice import show

MODEL, ATTEMPTS = "sonnet", 3
STYLES = {
    "short": "Rewrite it to use as few tokens as possible.",
    "packed": "Rewrite it with as few statements as possible, by combining steps into larger expressions. "
              "Keep the names descriptive.",
    "wordy": "Rewrite it in a verbose, heavily structured style: small classes or helper functions, "
             "intermediate variables and docstrings.",
    "clear": "Rewrite it to be as easy to understand as possible.",
}
ASK = """Here is a Python program.

```python
{}```

{} It must behave the same: `{}` must still be callable with the same arguments and return equal results of the same types. Use only the standard library. Don't include any example calls or prints. Reply with just the code, in one Python code block."""


def rename(source):
    """The program with meaningless names for everything it defines, and the names given."""
    tree, names = ast.parse(source), {}

    def new(name):
        if name not in names and not name.startswith("__"):
            names[name] = f"v{len(names) + 1}"

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            new(node.name)
        elif isinstance(node, ast.arg):
            new(node.arg)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            new(node.id)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            new(node.name)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            node.name = names.get(node.name, node.name)
        elif isinstance(node, ast.arg):
            node.arg = names.get(node.arg, node.arg)
        elif isinstance(node, ast.Name):
            node.id = names.get(node.id, node.id)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            node.name = names[node.name]
        elif isinstance(node, ast.Nonlocal):
            node.names = [names.get(name, name) for name in node.names]
        elif isinstance(node, ast.Call) and getattr(node.func, "id", None) in {*names, *names.values()}:
            rename_keywords(node, names)
    return ast.unparse(tree), names


def rename_keywords(call, names):
    for keyword in call.keywords:
        keyword.arg = names.get(keyword.arg, keyword.arg)


def rename_args(args, names):
    call = ast.parse(f"f({args})").body[0].value
    rename_keywords(call, names)
    return ast.unparse(call)[2:-1]


def check(source, name, checks):
    """Whether a program gives the recorded result of every recorded call."""
    try:
        return all(show(source, name, args)[0] == right for args, right in checks)
    except BaseException:
        return False


def printed(code):
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        exec(compile(code, "program", "exec"), {"__name__": "program"})
    return output.getvalue().strip()


def ask(prompt):
    """The code in the model's reply, and what the call cost."""
    command = ["claude", "-p", "--model", MODEL, "--tools", "", "--output-format", "json"]
    with tempfile.TemporaryDirectory() as directory:
        run = subprocess.run(command, input=prompt, capture_output=True, text=True, cwd=directory, timeout=600)
    reply = json.loads(run.stdout)
    code = re.search(r"```(?:python)?\n(.*?)```", reply["result"], re.S)
    return code[1].strip() if code else "", reply["total_cost_usd"]


def write(job):
    function, style = job
    try:
        return ask(ASK.format(function["src"] + "\n", STYLES[style], function["name"]))[0]
    except Exception as error:
        print("call failed", function["id"], style, error, flush=True)
        return ""


def main(functions, out):
    functions = json.load(open(functions))
    programs = {}  # (function, style): code, name, args
    for f in functions:
        programs[f["id"], "original"] = f["src"], f["name"], f["args"]
        source, names = rename(f["src"])
        name = names.get(f["name"], f["name"])
        if check(source, name, [(rename_args(args, names), right) for args, right in f["checks"]]):
            programs[f["id"], "renamed"] = source, name, rename_args(f["args"], names)
    todo = [(f, style) for f in functions for style in STYLES]
    for attempt in range(ATTEMPTS):
        with ThreadPoolExecutor(8) as pool:
            replies = list(pool.map(write, todo))
        failed = []
        for (f, style), code in zip(todo, replies):
            if code and check(code, f["name"], f["checks"]):
                programs[f["id"], style] = code, f["name"], f["args"]
            else:
                failed.append((f, style))
        todo = failed
        print("attempt", attempt + 1, "failed", [(f["id"], style) for f, style in todo], flush=True)
    rows = []
    for f in functions:
        versions = []
        for style in ("original", "renamed", *STYLES):
            if (f["id"], style) in programs:
                code, name, args = programs[f["id"], style]
                code = f"{code.rstrip()}\n\n\nprint({name}({args}))\n"
                versions.append({"id": f"{f['id']}-{style}", "group": f["id"], "style": style,
                                 "code": code, "answer": printed(code)})
        assert len({v["answer"] for v in versions}) == 1, f["id"]
        rows += versions
    json.dump(rows, open(out, "w"), indent=1)
    print(len(rows), "versions of", len(functions), "functions")


if __name__ == "__main__":
    main(*sys.argv[1:])
