"""A complexity model that learns only from the context: fast, but knows no English."""
from __future__ import annotations

from collections import Counter, defaultdict
from math import log2

from . import TOKEN

ORDER = 4


def bits(text: str, context: str) -> float:
    tokens = TOKEN.findall(context)
    known = len(tokens)
    tokens = tuple(tokens + TOKEN.findall(text))
    seen: defaultdict[tuple[str, ...], Counter[str]] = defaultdict(Counter)

    total = 0.0
    for i, token in enumerate(tokens):
        histories = [tokens[i - n : i] for n in range(min(ORDER, i + 1))]
        if i >= known:
            p = 2.0 ** -(5 * len(token) + 3)  # a new token is spelled out
            for history in histories:  # Witten-Bell smoothing, shortest history first
                if history not in seen:
                    break
                counts = seen[history]
                p = (counts[token] + len(counts) * p) / (counts.total() + len(counts))
            total -= log2(p)
        for history in histories:
            seen[history][token] += 1
    return total
