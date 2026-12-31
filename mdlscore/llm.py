"""A complexity model that asks a small language model, run locally."""
from __future__ import annotations

from functools import cache
from math import log

import torch
from torch.nn.functional import cross_entropy
from transformers import AutoModelForCausalLM, AutoTokenizer
from transformers.utils import logging

NAME = "Qwen/Qwen2.5-Coder-0.5B"
CONTEXT = 512  # tokens of context to read: more is slower
CHUNK = 512  # tokens per forward pass: more needs more memory
IGNORE = -100


@cache
def _load():
    logging.disable_progress_bar()
    device = torch.accelerator.current_accelerator(check_available=True) or "cpu"
    model = AutoModelForCausalLM.from_pretrained(NAME).to(device).eval()
    return AutoTokenizer.from_pretrained(NAME), model


@torch.inference_mode()
def bits(text: str, context: str) -> float:
    if not text:
        return 0.0
    tokenizer, model = _load()

    def encode(text: str) -> list[int]:
        return tokenizer.encode(text, add_special_tokens=False, verbose=False)

    # Cutting the characters first avoids tokenizing a whole repository.
    known = [tokenizer.eos_token_id, *encode(context[-10 * CONTEXT :])[-CONTEXT:]]
    ids = torch.tensor(known + encode(text), device=model.device)
    window = model.config.max_position_embeddings
    if len(ids) > window:
        raise ValueError(f"the change is too large for the model ({len(ids)} > {window} tokens)")
    targets = ids[1:].clone()
    targets[: len(known) - 1] = IGNORE

    nats, cache = 0.0, None
    for chunk, target in zip(ids[:-1].split(CHUNK), targets.split(CHUNK)):
        out = model(chunk[None], cache=cache, use_cache=True)
        cache = out.cache
        nats += cross_entropy(
            out.logits[0].float(), target, ignore_index=IGNORE, reduction="sum"
        ).item()
    return nats / log(2)
