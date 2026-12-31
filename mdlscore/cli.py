from __future__ import annotations

import argparse
import json
import sys

from . import score_change, score_file
from .scorer import ScoreResult


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--backend", default="local-lm", help="scoring backend (default: local-lm)"
    )
    common.add_argument("--model", help="model name for the local-lm backend")
    common.add_argument(
        "--unit",
        choices=("bits", "nats"),
        default="bits",
        help="unit for the scores (default: bits)",
    )
    common.add_argument(
        "--json", action="store_true", help="emit machine-readable JSON"
    )

    parser = argparse.ArgumentParser(
        prog="mdlscore",
        description=(
            "Score description length under a code LM, conditioned on context: "
            "Sum of -log p(token | context). A Kolmogorov-complexity proxy for "
            "how much code adds, given what already exists."
        ),
    )
    commands = parser.add_subparsers(dest="command", required=True)

    file = commands.add_parser("file", parents=[common], help="score one file")
    file.add_argument("file", help="path to the file to score")
    file.add_argument(
        "--context",
        nargs="*",
        default=(),
        metavar="PATH",
        help="files/directories to condition on (not scored themselves)",
    )

    diff = commands.add_parser(
        "diff",
        parents=[common],
        help="score the working tree's changes since a git revision",
    )
    diff.add_argument(
        "paths",
        nargs="*",
        default=["."],
        metavar="PATH",
        help="score changed files under these paths, given the unchanged ones (default: .)",
    )
    diff.add_argument(
        "--since", default="HEAD", metavar="REV", help="compare with REV (default: HEAD)"
    )
    return parser


def _report(result: ScoreResult, unit: str) -> dict[str, float]:
    bits = unit == "bits"
    return {
        "tokens": result.num_tokens,
        "total": result.total_bits if bits else result.total_nats,
        "per_token": result.bits_per_token if bits else result.nats_per_token,
    }


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    unit = args.unit
    options = {"backend": args.backend}
    if args.model:
        options["model_name"] = args.model

    try:
        if args.command == "file":
            score = _report(score_file(args.file, args.context, **options), unit)
            report = {"file": args.file, "unit": unit, **score}
            text = (
                f"{args.file}: {score['total']:.1f} {unit}, {score['tokens']} tokens, "
                f"{score['per_token']:.3f} {unit}/token"
            )
        else:
            change = score_change(args.paths, args.since, **options)
            before, after = _report(change.before, unit), _report(change.after, unit)
            delta = after["total"] - before["total"]
            report = {
                "since": args.since, "unit": unit,
                "before": before, "after": after, "change": delta,
            }
            text = (
                f"{delta:+.1f} {unit} since {args.since} "
                f"({before['total']:.1f} -> {after['total']:.1f}), "
                f"{after['tokens'] - before['tokens']:+d} tokens"
            )
    except (OSError, ValueError) as exc:
        print(f"mdlscore: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(report) if args.json else text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
