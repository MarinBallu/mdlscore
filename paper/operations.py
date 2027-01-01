"""Check that every program prints its answer, and count the operations each one executes.

Usage: operations.py programs.json
An operation is a call, an arithmetic operation, a comparison or a lookup by index.
"""
import contextlib
import io
import json
import sys
from collections import defaultdict
from dis import opname
from statistics import median

from pack import statements

OPERATIONS = ("CALL", "BINARY", "COMPARE", "CONTAINS", "IS_OP")
TOOL = sys.monitoring.PROFILER_ID


def run(code):
    """What a program prints, and the number of operations it executes."""
    program, output, count = compile(code, "program", "exec"), io.StringIO(), 0

    def step(running, offset):
        nonlocal count
        if running.co_filename != "program":
            return sys.monitoring.DISABLE
        count += opname[running.co_code[offset]].startswith(OPERATIONS)

    sys.monitoring.use_tool_id(TOOL, "operations")
    sys.monitoring.register_callback(TOOL, sys.monitoring.events.INSTRUCTION, step)
    sys.monitoring.set_events(TOOL, sys.monitoring.events.INSTRUCTION)
    try:
        with contextlib.redirect_stdout(output):
            exec(program, {"__name__": "program"})
    finally:
        sys.monitoring.set_events(TOOL, 0)
        sys.monitoring.free_tool_id(TOOL)
    return output.getvalue().strip(), count


if __name__ == "__main__":
    functions, right = defaultdict(dict), 0
    programs = [p for p in json.load(open(sys.argv[1])) if p["code"]]
    for p in programs:
        printed, count = run(p["code"])
        right += printed == p["answer"].strip()
        functions[p["group"]][p["style"]] = count, statements(p["code"])
    print(right, "of", len(programs), "print their answer")
    print(f"\n{'median ratio':38}{'operations':>11}{'statements':>11}{'same operations':>16}")
    for style, base in (("original spread", "original"), ("original packed", "original"),
                        ("simplified", "original"), ("simplified packed", "simplified")):
        pairs = [(f[style], f[base]) for f in functions.values()]
        print(f"{style + ' / ' + base:38}" + "".join(f"{median(a[i] / b[i] for a, b in pairs):11.2f}" for i in (0, 1))
              + f"{sum(a[0] == b[0] for a, b in pairs):12}/{len(pairs)}")
