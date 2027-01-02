"""Lay programs out on as few lines as their syntax tree allows. Usage: compact.py programs.json out.json

Keeps the unpacked and packed versions next to the compact ones, so that all are read together.

Neighbouring simple statements share a line, and so do a condition or loop and a body of simple
statements: `if c: a; b`. The syntax tree stays exactly the same, unlike when code is packed.
"""
import ast
import copy
import json
import sys

from folds import CALL
from twins import EMPTY

COMPOUND = (ast.If, ast.For, ast.While, ast.With, ast.Try, ast.FunctionDef, ast.ClassDef, ast.Match)


def clauses(node):
    """The headers of a compound statement, each with its block."""
    found = []
    if isinstance(node, ast.If):
        found.append((f"if {ast.unparse(node.test)}:", node.body))
        while len(node.orelse) == 1 and isinstance(node.orelse[0], ast.If):
            node = node.orelse[0]
            found.append((f"elif {ast.unparse(node.test)}:", node.body))
    elif isinstance(node, ast.Try):
        found.append(("try:", node.body))
        for handler in node.handlers:
            caught = f" {ast.unparse(handler.type)}" if handler.type else ""
            found.append((f"except{caught}{f' as {handler.name}' if handler.name else ''}:", handler.body))
    else:
        bare = copy.copy(node)
        bare.body, bare.orelse = [ast.Pass()], []
        found.append((ast.unparse(bare).strip().removesuffix("pass").rstrip(), node.body))
    if getattr(node, "orelse", None):
        found.append(("else:", node.orelse))
    if getattr(node, "finalbody", None):
        found.append(("finally:", node.finalbody))
    return found


def lay_out(block, indent=""):
    lines, row = [], []
    for statement in block:
        if not isinstance(statement, COMPOUND):
            row.append(ast.unparse(statement))
            continue
        if row:
            lines.append(indent + "; ".join(row))
            row = []
        for header, body in clauses(statement):
            if isinstance(statement, ast.FunctionDef) or any(isinstance(s, COMPOUND) for s in body):
                lines += [indent + header, *lay_out(body, indent + "    ")]
            else:
                lines.append(f"{indent}{header} {'; '.join(map(ast.unparse, body))}")
    return lines + ([indent + "; ".join(row)] if row else [])


def compact(source):
    """One function or assignment after the other, each as dense as it can be."""
    tree = ast.parse(source)
    parts = ["\n".join(lay_out([node])) for node in tree.body]
    dense = "\n\n\n".join(parts) + "\n"
    assert ast.dump(ast.parse(dense)) == ast.dump(tree)
    return dense


if __name__ == "__main__":
    programs = [EMPTY]
    for p in json.load(open(sys.argv[1])):
        if p["style"] in ("original", "simplified"):
            source, call = p["code"].split(CALL)
            style = p["style"] + " compact"
            programs += [p, {**p, "id": f"{p['group']}-{style}", "style": style,
                             "code": compact(source).rstrip() + CALL + call}]
        elif p["style"] in ("original packed", "simplified packed"):
            programs.append(p)
    json.dump(programs, open(sys.argv[2], "w"), indent=1)
    print(len(programs) - 1, "versions")
