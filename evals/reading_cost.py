"""Does the score predict how many tokens an LLM needs to work code out?

reading_cost.json holds the same programs written in different styles. A small Claude
model read each one once and said what it prints, without running it. The cost is the
tokens in the program plus the tokens the model wrote to get its answer.

    python evals/reading_cost.py [ngram]
"""
import json
import sys
from importlib import import_module
from itertools import combinations
from pathlib import Path

GAP = 1.25  # only compare versions whose costs differ by at least this factor


def cost(program):
    return program["code_tokens"] + program["answer_tokens"]


def picks_cheaper(measure, pairs):
    right = sum((measure(a) < measure(b)) == (cost(a) < cost(b)) for a, b in pairs)
    return f"{right}/{len(pairs)}"


if __name__ == "__main__":
    bits = import_module(f"mdlscore.{'ngram' if 'ngram' in sys.argv else 'llm'}").bits
    programs = json.loads(Path(__file__).with_suffix(".json").read_text())
    for program in programs:
        program["bits"] = bits(program["code"], "")

    print(f"{'picks the cheaper version':28}{'bits':>10}{'tokens':>10}")
    for kind in dict.fromkeys(p["kind"] for p in programs):
        pairs = [
            (a, b)
            for a, b in combinations([p for p in programs if p["kind"] == kind], 2)
            if a["puzzle"] == b["puzzle"]
            and max(cost(a), cost(b)) >= GAP * min(cost(a), cost(b))
        ]
        by_bits = picks_cheaper(lambda p: p["bits"], pairs)
        by_tokens = picks_cheaper(lambda p: p["code_tokens"], pairs)
        print(f"{kind:28}{by_bits:>10}{by_tokens:>10}")
