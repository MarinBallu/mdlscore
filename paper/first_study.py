"""The first study's exploratory numbers quoted in the paper. Usage: first_study.py"""
import io
import json
import tokenize
from math import exp, log
from statistics import fmean as mean

from analyse import correlations, interval, load
from pack import strip

READERS = ("haiku", "sonnet")
LAYOUT = {tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER}


def show(numbers):
    return "{:.2f} [{:.2f}, {:.2f}]".format(*numbers)


def ratio(values):
    return show(interval(values, lambda xs: exp(mean(map(log, xs)))))


def code_length(source):
    """Python tokens, without comments and docstrings."""
    return sum(t.type not in LAYOUT for t in tokenize.generate_tokens(io.StringIO(strip(source)).readline))


def main():
    programs, measures = (json.load(open(f"data/real{part}.json")) for part in ("", "_measures"))
    code = {(p["group"], p["style"]): code_length(p["code"]) for p in programs}
    functions = list(dict.fromkeys(p["group"] for p in programs))
    print("code length, without comments")
    for style, base in (("clear", "original"), ("packed", "original"), ("packed", "clear")):
        print(f"  {style} / {base}", ratio([code[f, style] / code[f, base] for f in functions]))
    for reader in READERS:
        groups = load(programs, measures, [json.loads(line) for line in open(f"data/real_{reader}.jsonl")])
        by_style = [{v["style"]: v for v in g} for g in groups]
        print(f"\n{reader}: effort")
        for style, base in (("short", "original"), ("packed", "original"), ("renamed", "original"),
                            ("clear", "original"), ("packed", "clear")):
            print(f"  {style} / {base}", ratio([g[style]["effort"] / g[base]["effort"] for g in by_style]))
        print("  short / original, tokens", ratio([g["short"]["tokens"] / g["original"]["tokens"] for g in by_style]))
        print("  short / original, cost", ratio([(g["short"]["tokens"] + 5 * g["short"]["effort"])
                                                 / (g["original"]["tokens"] + 5 * g["original"]["effort"]) for g in by_style]))
        print("  rank correlation with cost, bits minus tokens")
        for price in (1, 2, 5, 10):
            for g in groups:
                for v in g:
                    v["priced"] = v["tokens"] + price * v["effort"]
            pairs = zip(correlations(groups, "bits", "priced"), correlations(groups, "tokens", "priced"))
            print(f"    a written token costs {price:2}", show(interval([b - t for b, t in pairs])))


if __name__ == "__main__":
    main()
