"""Score text with a local, open-weight causal LM (teacher-forced cross-entropy).

This is the baseline backend: no API key, no network at score time beyond the
one-off model download. Any causal LM on the Hugging Face Hub works via
`model_name`; the default is a small open code model.
"""
from __future__ import annotations

import torch
from torch.nn.functional import cross_entropy
from transformers import AutoModelForCausalLM, AutoTokenizer

from ..scorer import ScoreResult, Scorer

DEFAULT_MODEL = "Qwen/Qwen2.5-Coder-0.5B"

# Tokens per forward pass. Logits take (tokens x vocabulary) floats, so running a
# whole 32k-token window at once would need tens of GB.
_CHUNK = 512
_IGNORE = -100


class LocalLMScorer(Scorer):
    def __init__(
        self,
        model_name: str = DEFAULT_MODEL,
        device: str = "cpu",
        max_context_tokens: int | None = None,
    ):
        self.device = device
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForCausalLM.from_pretrained(model_name).to(device).eval()
        self.window = max_context_tokens or getattr(
            self.model.config, "max_position_embeddings", 2048
        )
        # Stands before the text so that its first token is predicted from something.
        self.start_id = self.tokenizer.bos_token_id
        if self.start_id is None:
            self.start_id = self.tokenizer.eos_token_id
        if self.start_id is None:
            raise ValueError(f"{model_name}: tokenizer has no BOS or EOS token")

    def _encode(self, text: str) -> list[int]:
        # verbose=False: text longer than the window is expected, and handled below
        return self.tokenizer.encode(text, add_special_tokens=False, verbose=False)

    @torch.no_grad()
    def _nats(self, ids: list[int], start: int) -> float:
        """Sum of -log p(token) over ids[start:], each given all of `ids` before it."""
        inputs = torch.tensor([ids[:-1]], device=self.device)
        labels = torch.tensor(ids[1:], device=self.device)
        labels[: start - 1] = _IGNORE
        total, cache = 0.0, None
        for chunk, chunk_labels in zip(inputs.split(_CHUNK, dim=1), labels.split(_CHUNK)):
            out = self.model(chunk, cache=cache, use_cache=True)
            cache = out.cache
            total += cross_entropy(
                out.logits[0].float(), chunk_labels, ignore_index=_IGNORE, reduction="sum"
            ).item()
        return total

    def score(self, target_text: str, context_text: str = "") -> ScoreResult:
        target_ids = self._encode(target_text)
        ids = [self.start_id, *self._encode(context_text), *target_ids]

        total_nats = 0.0
        pos = len(ids) - len(target_ids)
        while pos < len(ids):
            # Reach back as far as the window allows if the rest of the target fits
            # in it; otherwise advance, keeping half a window of left-context.
            begin = max(0, min(len(ids) - self.window, pos - self.window // 2))
            end = min(begin + self.window, len(ids))
            total_nats += self._nats(ids[begin:end], pos - begin)
            pos = end

        return ScoreResult(num_tokens=len(target_ids), total_nats=total_nats)
