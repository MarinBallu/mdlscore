# mdlscore

Score code's description length under a code LM, conditioned on context:

    Σ −log p(token | context, preceding tokens)

This is a proxy for Kolmogorov complexity: how many bits it takes a model to
describe code, *given what already exists* around it. Lower means more
predictable. It's meant as a signal an agent can check after an edit: did this
change make the codebase simpler to describe?

## Install

```
pip install -e .
```

Requires `torch` and `transformers` (the `local-lm` backend runs a real,
open-weight causal LM locally — no API key, but the first run downloads
model weights).

## Usage

Score your uncommitted changes, or everything since a revision:

```
mdlscore diff src/
mdlscore diff src/ --since main
```

This prints the change in bits (negative is simpler) and in tokens. All changed
files under the given paths are scored together, given the unchanged ones, so
code moved between files mostly cancels out. The totals it shows start at the
first changed line.

Score a single file:

```
mdlscore file path/to/file.py --context src/ shared/utils.py
```

- `--context PATH [PATH ...]` (`file` only) — files/directories to condition on
  (walked recursively; binaries, hidden files and noise directories like
  `node_modules` and `__pycache__` are skipped). The scored file is left out, so
  it's fine to pass the directory it lives in.
- `--model NAME` — override the default model for the `local-lm` backend
  (any causal LM on the Hugging Face Hub).
- `--unit {bits,nats}` — default `bits`.
- `--json` — machine-readable output, for driving an agent loop.

If the context doesn't fit in the model's window, only its end is used.

## What the score can and can't tell you

Read bits and tokens together. On pairs of equivalent code where one version is
clearly better (`python evals/known_pairs.py`), the better one had:

| Improvement | fewer bits | fewer tokens |
| --- | --- | --- |
| Descriptive names instead of misleading ones | 5/5 | 1/5 |
| Plain code instead of a clever one-liner | 5/5 | 1/5 |
| Calling an existing helper instead of rewriting it | 3/4 | 4/4 |
| Merging duplicated code into a helper | **0/5** | 5/5 |

**Bits don't reward removing duplication.** Once the model has seen a block of
code, a copy of it is almost free, while a new helper and its calls are not. An
agent told only to minimise bits would be pushed towards copy-paste. If bits and
tokens move in opposite directions, don't trust either on its own.

These are small, hand-written examples run with the default model, so treat them
as a rough guide.

## As a library

```python
from mdlscore import score_change, score_file

change = score_change(["src/"], since="main")
change.after.total_bits - change.before.total_bits

score_file("path/to/file.py", context_paths=["src/"]).total_bits
```

## Backends

`local-lm` (`mdlscore/backends/local_lm.py`) is the only backend today: it
computes real teacher-forced cross-entropy under a local Hugging Face causal
LM, with sliding-window context truncation for files/context that don't fit
the model's window in one pass.

Scoring is defined by the `Scorer` interface in `mdlscore/scorer.py` —
`score(target_text, context_text) -> ScoreResult` — so an alternative backend
(a compression-based proxy, an API-based scorer) is a drop-in.

## Development

```
pip install -e ".[dev]"
pytest
```

`tests/test_local_lm_offline.py` runs the real `transformers`/`torch`
plumbing against a tiny, randomly-initialized GPT-2 built entirely in
memory (only the network boundary, `from_pretrained`, is faked), so it
exercises the real API on every run without needing network access.

`tests/test_local_lm_integration.py` additionally downloads the
default model from the Hub and checks that relevant context lowers the score.
It skips if the model can't be loaded, except in CI
(`.github/workflows/tests.yml`), where that is a failure.
