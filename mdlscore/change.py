"""Score a whole change: what it does to the description length of a set of paths."""
from __future__ import annotations

import subprocess
from dataclasses import dataclass
from os.path import commonprefix
from pathlib import Path
from typing import Iterable, Iterator

from .backends import get_backend
from .context import format_files
from .scorer import ScoreResult


@dataclass(frozen=True)
class Change:
    """Description length of the changed files from the first changed line on."""

    before: ScoreResult
    after: ScoreResult


def _git(*args: str | Path, cwd: Path | None = None) -> bytes:
    try:
        return subprocess.run(
            ["git", *args], cwd=cwd, check=True, capture_output=True
        ).stdout
    except subprocess.CalledProcessError as exc:
        raise ValueError(exc.stderr.decode(errors="replace").strip()) from None


def _names(output: bytes) -> set[str]:
    return {name.decode() for name in output.split(b"\0") if name}


def _texts(files: Iterable[tuple[str, bytes]]) -> Iterator[tuple[str, str]]:
    """The files that are UTF-8 text, decoded."""
    for name, data in files:
        try:
            yield name, data.decode("utf-8")
        except UnicodeDecodeError:
            continue


def score_change(
    paths: Iterable[str | Path] = (".",),
    since: str = "HEAD",
    backend: str = "local-lm",
    **backend_kwargs,
) -> Change:
    """Compare the working tree with the git revision `since`, within `paths`.

    The changed files are scored together as one text, conditioned on the unchanged
    ones. So code moved between files mostly cancels out, and code repeated in
    several changed files is only expensive once.
    """
    root = Path(_git("rev-parse", "--show-toplevel").decode().rstrip("\n"))
    scope = [Path(p).resolve() for p in paths]
    for path in scope:
        if not path.exists() and not _git("ls-tree", since, "--", path, cwd=root):
            raise ValueError(f"{path}: not in the working tree or in {since}")
    tracked = _names(_git("ls-files", "-z", "--", *scope, cwd=root))
    untracked = _names(
        _git("ls-files", "-z", "--others", "--exclude-standard", "--", *scope, cwd=root)
    )
    differing = _names(
        _git("diff", "--name-only", "--no-renames", "-z", since, "--", *scope, cwd=root)
    )
    old = differing & _names(
        _git("ls-tree", "-r", "--name-only", "-z", since, cwd=root)
    )

    def current(names: Iterable[str]) -> str:
        files = (n for n in sorted(names) if (root / n).is_file())
        return format_files(_texts((n, (root / n).read_bytes()) for n in files))

    before = format_files(
        _texts((n, _git("show", f"{since}:{n}", cwd=root)) for n in sorted(old))
    )
    after = current(differing | untracked)
    context = current(tracked - differing) + "\n\n"

    # What precedes the first changed line costs the same in both versions, so it
    # serves as context: scoring it twice would only take time.
    shared = commonprefix([before, after])
    shared = shared[: shared.rfind("\n") + 1]
    context += shared
    before, after = before[len(shared) :], after[len(shared) :]

    scorer = get_backend(backend)(**backend_kwargs)
    return Change(scorer.score(before, context), scorer.score(after, context))
