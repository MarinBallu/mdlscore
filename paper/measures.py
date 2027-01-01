"""Measures of a program. Usage: measures.py programs.json measures.json"""
import ast
import gzip
import json
import math
import sys
from collections import Counter

from mdlscore import llm

BRANCHES = (ast.If, ast.IfExp, ast.For, ast.While, ast.ExceptHandler, ast.comprehension)


def depth(node):
    return 1 + max((depth(child) for child in ast.iter_child_nodes(node)), default=0)


def halstead_volume(tree):
    operators, operands = Counter(), Counter()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            operands[node.id] += 1
        elif isinstance(node, ast.arg):
            operands[node.arg] += 1
        elif isinstance(node, ast.Constant):
            operands[repr(node.value)] += 1
        elif not isinstance(node, (ast.expr_context, ast.Module, ast.Expr, ast.arguments)):
            operators[type(node).__name__] += 1
    length = operators.total() + operands.total()
    return length * math.log2(len(operators) + len(operands))


def cyclomatic(tree):
    nodes = list(ast.walk(tree))
    return (
        1
        + sum(isinstance(node, BRANCHES) for node in nodes)
        + sum(len(node.values) - 1 for node in nodes if isinstance(node, ast.BoolOp))
        + sum(len(node.ifs) for node in nodes if isinstance(node, ast.comprehension))
    )


def measure(code):
    tree = ast.parse(code)
    bits = llm.bits(code, "")
    return {
        "bits": bits,
        "bits per token": bits / len(llm._load()[0].encode(code)),
        "characters": len(code),
        "lines": sum(bool(line.strip()) for line in code.splitlines()),
        "gzip": len(gzip.compress(code.encode(), mtime=0)),
        "cyclomatic": cyclomatic(tree),
        "halstead": halstead_volume(tree),
        "nesting": depth(tree),
    }


if __name__ == "__main__":
    programs = json.load(open(sys.argv[1]))
    json.dump({p["id"]: measure(p["code"]) for p in programs if p["code"]}, open(sys.argv[2], "w"), indent=1)
