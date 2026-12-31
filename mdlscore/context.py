"""Gather repo context text from arbitrary files/directories."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable, Iterator

_SKIP_DIRS = {"__pycache__", "node_modules", "venv", "dist", "build"}


def _iter_files(path: Path) -> Iterator[Path]:
    if not path.exists():
        raise FileNotFoundError(f"{path}: no such file or directory")
    if path.is_file():
        yield path
        return
    for dirpath, dirnames, filenames in os.walk(path):
        dirnames[:] = sorted(
            d
            for d in dirnames
            if d not in _SKIP_DIRS and not d.startswith(".") and not d.endswith(".egg-info")
        )
        for name in sorted(filenames):
            if not name.startswith("."):
                yield Path(dirpath) / name


def format_files(files: Iterable[tuple[str | Path, str]]) -> str:
    """Join (label, text) pairs, each preceded by a path header so the model sees
    filenames as part of the signal."""
    return "\n\n".join(f"# --- {label} ---\n{text}" for label, text in files)


def gather_context(
    paths: Iterable[str | Path],
    root: Path | None = None,
    exclude: Iterable[str | Path] = (),
) -> str:
    """Concatenate every file under `paths` (files or directories) into one context string.

    Files that aren't valid UTF-8 (binaries, etc.) are skipped, since
    they carry no text signal a code LM can condition on. Hidden files are skipped
    unless named directly. Paths are deduplicated if they overlap, and files in
    `exclude` are left out.
    """
    root = root or Path.cwd()
    files = []
    seen = {Path(p).resolve() for p in exclude}
    for raw in paths:
        for f in _iter_files(Path(raw)):
            resolved = f.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            try:
                text = f.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            try:
                label = resolved.relative_to(root.resolve())
            except ValueError:
                label = f
            files.append((label, text))
    return format_files(files)
