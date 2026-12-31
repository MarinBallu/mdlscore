from math import log2

import pytest

from mdlscore.ngram import bits


def test_empty_text_is_free():
    assert bits("", "anything") == 0


def test_probabilities_by_hand():
    # Unseen: spelled out. Then 1 of 1 tokens seen is "a", smoothed with that.
    unseen = 2**-8
    assert bits("a", "") == pytest.approx(8)
    assert bits("a", "a") == pytest.approx(-log2((1 + unseen) / 2))


def test_chain_rule():
    assert bits("a b c a b", "") == pytest.approx(bits("a b", "") + bits(" c a b", "a b"))


def test_familiar_code_is_cheaper():
    code = "def total(items):\n    return sum(items)\n"
    assert bits(code, code) < bits(code, "") / 4
