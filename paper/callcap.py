"""pytest plugin: record calls to module-level functions whose arguments and result are plain data.

CAP_ROOT is the directory of the package, and CAP_OUT the file to write.
"""
import json
import os
import sys

ROOT, OUT = os.environ["CAP_ROOT"], os.environ["CAP_OUT"]
MOST_CALLS, LONGEST_TEXT, MOST_ITEMS, DEEPEST = 150, 200, 60, 4
VARIADIC, GENERATOR, COROUTINE, ASYNC_GENERATOR = 0x4 | 0x8, 0x20, 0x80, 0x200
keys, calls, running = {}, {}, {}


def key(code):
    """file::name for a function of the package, or "" for any other code."""
    if code not in keys:
        path, name = code.co_filename, code.co_qualname
        ours = (path.startswith(ROOT) and "test" not in path[len(ROOT):].lower()
                and "." not in name and "<" not in name
                and not code.co_flags & (GENERATOR | COROUTINE | ASYNC_GENERATOR))
        keys[code] = f"{os.path.relpath(path, ROOT)}::{name}" if ours else ""
    return keys[code]


def plain(value, depth=0):
    if type(value) is str:
        return len(value) < LONGEST_TEXT
    if type(value) in (int, bool, float, type(None)):
        return True
    if type(value) in (tuple, list, set, dict):
        items = [x for pair in value.items() for x in pair] if type(value) is dict else value
        return depth < DEEPEST and len(value) < MOST_ITEMS and all(plain(x, depth + 1) for x in items)
    return False


def profile(frame, event, result):
    if event == "call":
        code = frame.f_code
        name = key(code)
        if not name or len(calls.setdefault(name, {})) >= MOST_CALLS or code.co_flags & VARIADIC:
            return
        arguments = code.co_varnames[:code.co_argcount + code.co_kwonlyargcount]
        values = [frame.f_locals.get(a) for a in arguments]
        if all(map(plain, values)):
            running[id(frame)] = name, repr(dict(zip(arguments, values)))
    elif event == "return":
        call = running.pop(id(frame), None)
        if call and result is not None and plain(result):
            calls[call[0]][call[1]] = repr(result)


def pytest_collection_finish(session):
    sys.setprofile(profile)


def pytest_unconfigure(config):
    sys.setprofile(None)
    with open(OUT, "w") as file:
        json.dump({name: recorded for name, recorded in calls.items() if recorded}, file)
