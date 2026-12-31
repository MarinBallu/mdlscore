"""Did a change make the code simpler to describe?

Measures -log2 p(edited regions | everything else) before and after the change.
Everything else costs the same either way, so the difference is the change in the
description length of the whole codebase.
"""
from __future__ import annotations

import re
import subprocess
from collections.abc import Callable, Sequence
from difflib import SequenceMatcher
from pathlib import Path

NEARBY = 3  # unchanged lines to keep around each edit
TOKEN = re.compile(r"\n[ \t]*|\w+|[^\w\s]")

# A complexity model: the bits needed to describe `text` to someone who has just
# read `context`.
Model = Callable[[str, str], float]


def _git(*args: str) -> bytes:
    try:
        return subprocess.run(["git", *args], check=True, capture_output=True).stdout
    except subprocess.CalledProcessError as exc:
        raise ValueError(exc.stderr.decode(errors="replace").strip()) from None


def _names(*args: str) -> set[str]:
    return {name for name in _git(*args).decode().split("\0") if name}


def _text(data: bytes) -> str:
    try:
        return data.decode()
    except UnicodeDecodeError:  # binary files can't be scored
        return ""


def _old(since: str, name: str) -> str:
    try:
        return _text(_git("show", f"{since}:{name}"))
    except ValueError:  # the file is new
        return ""


def _new(path: Path) -> str:
    return _text(path.read_bytes()) if path.is_file() else ""


def _split(old: str, new: str) -> tuple[str, str, str]:
    """The lines away from any edit, then the edited regions before and after."""
    a, b = old.splitlines(keepends=True), new.splitlines(keepends=True)
    away, before, after = [], [], []
    end = 0
    for group in SequenceMatcher(None, a, b, autojunk=False).get_grouped_opcodes(NEARBY):
        (_, a1, _, b1, _), (_, _, a2, _, b2) = group[0], group[-1]
        away += a[end:a1]
        before += a[a1:a2]
        after += b[b1:b2]
        end = a2
    return "".join(away + a[end:]), "".join(before), "".join(after)


def compare(
    model: Model, since: str = "HEAD", paths: Sequence[str] = ()
) -> tuple[float, int] | None:
    """The change in (bits, tokens) from revision `since` to the working tree.

    `paths` are git pathspecs, by default the whole repository. Returns None if
    nothing changed there.
    """
    scope = ["--", *(paths or [":/"])]
    root = Path(_git("rev-parse", "--show-toplevel").decode().rstrip("\n"))
    listed = "ls-files", "--full-name", "-z"
    changed = _names("diff", "--name-only", "--no-renames", "-z", since, *scope)
    changed |= _names(*listed, "--others", "--exclude-standard", *scope)
    unchanged = _names(*listed, *scope) - changed
    if not changed | unchanged:
        raise ValueError("no files match " + " ".join(paths))
    if not changed:
        return None

    context = [_new(root / name) for name in sorted(unchanged)]
    before, after = [], []
    for name in sorted(changed):
        away, old, new = _split(_old(since, name), _new(root / name))
        context.append(away)
        before.append(old)
        after.append(new)

    shared, old, new = ("\n".join(parts) for parts in (context, before, after))
    return (
        model(new, shared) - model(old, shared),
        len(TOKEN.findall(new)) - len(TOKEN.findall(old)),
    )
