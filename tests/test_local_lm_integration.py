"""End-to-end check against the real default model. Skips if the model can't be
loaded (e.g. no network access), except in CI, where a skip would hide that the
tool doesn't work."""
import os

import pytest

from mdlscore.backends.local_lm import LocalLMScorer

TARGET = "def add(a, b):\n    return a + b\n"


@pytest.fixture(scope="module")
def scorer():
    try:
        return LocalLMScorer(max_context_tokens=512)
    except OSError as exc:
        if os.environ.get("CI"):
            raise
        pytest.skip(f"could not load the default model: {exc}")


def test_scoring_a_real_file_returns_a_positive_score(scorer):
    result = scorer.score(TARGET, "# a tiny arithmetic library\n")

    assert result.num_tokens > 0
    assert result.total_nats > 0


def test_code_already_in_the_context_is_cheaper(scorer):
    bare = scorer.score(TARGET)
    repeated = scorer.score(TARGET, TARGET * 5)

    assert repeated.num_tokens == bare.num_tokens
    assert repeated.total_nats < bare.total_nats / 2
