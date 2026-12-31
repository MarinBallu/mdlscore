"""The LLM against real transformers/torch objects: first a tiny random model built in
memory, then the real default model, which is skipped offline except in CI."""
import os
from math import log

import pytest
import torch
from tokenizers import Tokenizer
from tokenizers.models import WordLevel
from tokenizers.pre_tokenizers import WhitespaceSplit
from transformers import GPT2Config, GPT2LMHeadModel, PreTrainedTokenizerFast

from mdlscore import llm


@pytest.fixture
def tiny(monkeypatch):
    words = ["[UNK]", "[EOS]", *"abcdefgh"]
    words = Tokenizer(WordLevel({w: i for i, w in enumerate(words)}, unk_token="[UNK]"))
    words.pre_tokenizer = WhitespaceSplit()
    tokenizer = PreTrainedTokenizerFast(tokenizer_object=words, eos_token="[EOS]")
    torch.manual_seed(0)
    config = GPT2Config(vocab_size=10, n_positions=64, n_embd=32, n_layer=2, n_head=2)
    model = GPT2LMHeadModel(config).eval()
    monkeypatch.setattr(llm, "_load", lambda: (tokenizer, model))
    return tokenizer, model


def test_empty_text_is_free():
    assert llm.bits("", "context") == 0


@pytest.mark.parametrize("chunk", [1, 3, 512])
def test_matches_token_by_token_probabilities(tiny, monkeypatch, chunk):
    monkeypatch.setattr(llm, "CHUNK", chunk)
    tokenizer, model = tiny
    ids = [tokenizer.eos_token_id, *tokenizer.encode("a b c d e f g")]
    with torch.no_grad():
        logs = model(torch.tensor([ids])).logits[0].log_softmax(-1)
    expected = -sum(logs[i - 1, ids[i]].item() for i in range(4, 8)) / log(2)

    assert llm.bits("d e f g", "a b c ") == pytest.approx(expected, rel=1e-4)


def test_long_context_keeps_its_end(tiny, monkeypatch):
    monkeypatch.setattr(llm, "CONTEXT", 2)

    assert llm.bits("d e", "a a a a b c ") == pytest.approx(llm.bits("d e", "b c "))
    assert llm.bits("d e", "a a a a b c ") != pytest.approx(llm.bits("d e", "c b "))


def test_too_large_a_change_is_an_error(tiny):
    with pytest.raises(ValueError, match="too large"):
        llm.bits("a " * 64, "")


@pytest.fixture
def real():
    try:
        llm._load()
    except OSError as exc:
        if os.environ.get("CI"):
            raise
        pytest.skip(f"could not load the default model: {exc}")


def test_real_model_prefers_a_sensible_name(real):
    code = "def mean(values):\n    total = sum(values)\n    return total / len(values)\n"

    assert llm.bits(code, "") < llm.bits(code.replace("total", "bucket"), "")
