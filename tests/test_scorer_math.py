"""Scoring maths and windowing, against stand-in models whose answers are known."""
import math
from types import SimpleNamespace

import pytest
import torch

from mdlscore.backends import local_lm
from mdlscore.backends.local_lm import LocalLMScorer

VOCAB = 50


class _FakeLocalLM(LocalLMScorer):
    """Skips loading weights. One token per character; `logits_for(ids)` gives the
    model's output, and every window passed to the model is recorded."""

    start_id = 0

    def __init__(self, window, logits_for=lambda ids: torch.zeros(len(ids), VOCAB)):
        self.device = "cpu"
        self.window = window
        self.logits_for = logits_for
        self.windows = []

    def _encode(self, text):
        return [ord(c) % VOCAB for c in text]

    def _nats(self, ids, start):
        self.windows.append((len(ids), start))
        return super()._nats(ids, start)

    def model(self, ids, cache, use_cache):
        return SimpleNamespace(
            logits=self.logits_for(ids[0].tolist())[None], cache=None
        )


def _predicts_successor(ids):
    """Near-certain that token t is followed by t + 1."""
    logits = torch.zeros(len(ids), VOCAB)
    for i, t in enumerate(ids):
        logits[i, (t + 1) % VOCAB] = 1e4
    return logits


@pytest.mark.parametrize("window", [3, 4, 8, 64])
@pytest.mark.parametrize("context", ["", "c", "some context"])
def test_every_target_token_is_scored_once(window, context):
    # uniform logits cost log(VOCAB) per scored token
    result = _FakeLocalLM(window).score("abcdefghijk", context)

    assert result.num_tokens == 11
    assert result.total_nats == pytest.approx(11 * math.log(VOCAB))


@pytest.mark.parametrize("window", [3, 4, 64])
def test_logits_are_aligned_with_the_token_they_predict(window):
    predictable = _FakeLocalLM(window, _predicts_successor).score("bcdefgh", "a")
    unpredictable = _FakeLocalLM(window, _predicts_successor).score("hgfedcb", "a")

    assert predictable.total_nats == pytest.approx(0.0, abs=1e-2)
    assert unpredictable.total_nats > 1e4


def test_empty_target_scores_nothing():
    result = _FakeLocalLM(64).score("", "context")

    assert result.num_tokens == 0
    assert result.total_nats == 0.0


def test_context_fills_the_window():
    scorer = _FakeLocalLM(100)
    scorer.score("t" * 10, "c" * 500)

    assert scorer.windows == [(100, 90)]


def test_long_input_is_split_into_chunks(monkeypatch):
    monkeypatch.setattr(local_lm, "_CHUNK", 4)
    sizes = []

    def logits_for(ids):
        sizes.append(len(ids))
        return torch.zeros(len(ids), VOCAB)

    result = _FakeLocalLM(64, logits_for).score("t" * 5, "c" * 5)

    assert max(sizes) == 4
    assert result.total_nats == pytest.approx(5 * math.log(VOCAB))
