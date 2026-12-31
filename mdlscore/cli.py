from __future__ import annotations

import argparse
import sys
from importlib import import_module

from . import compare


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="mdlscore",
        description="Did your changes make the code simpler to describe? Fewer bits is simpler.",
    )
    parser.add_argument(
        "since", nargs="?", default="HEAD", help="git revision to compare with (default: HEAD)"
    )
    parser.add_argument("paths", nargs="*", help="limit to these paths (default: everything)")
    parser.add_argument(
        "--model",
        choices=("llm", "ngram"),
        default="llm",
        help="llm: a small local language model (default); ngram: instant, experimental",
    )
    args = parser.parse_args(argv)

    try:
        model = import_module(f".{args.model}", __package__).bits
        change = compare(model, args.since, args.paths)
    except (OSError, ValueError) as exc:
        print(f"mdlscore: {exc}", file=sys.stderr)
        return 1

    if change is None:
        print(f"no changes since {args.since}")
    else:
        bits, tokens = change
        print(f"{bits:+.0f} bits, {tokens:+d} tokens since {args.since}")
    return 0
