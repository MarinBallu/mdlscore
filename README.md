# mdlscore

**Did your change make the code easier for an LLM to work with?**

```
$ mdlscore
-177 bits, +97 tokens since HEAD
```

Shorter code is cheaper to read, until it gets so dense that the model has to puzzle it
out. Token counts miss that. `mdlscore` measures how many bits a small language model needs
to describe the code you changed, given the rest of your codebase. Fewer bits is better.

It runs locally in seconds, so your code never leaves your machine.

## Install

```
pip install git+https://github.com/MarinBallu/mdlscore
```

This installs PyTorch, and the first run downloads a 1 GB model.

## Use

```
mdlscore                  # uncommitted changes
mdlscore main             # everything since main
mdlscore main src tests   # only these paths
```

## Does it work?

We wrote the same programs in different styles, from wordy classes to golfed one-liners,
and asked a small Claude model what each one prints. The cost of a version is the tokens in
it plus the tokens the model wrote to get its answer. Given two versions where one costs at
least 25% more, how often does each measure pick the cheaper one?

| Programs | bits | tokens |
| --- | --- | --- |
| Decision rules | 45/48 | 41/48 |
| Event processing | 33/34 | 14/34 |
| Data pipelines | 108/139 | 53/139 |

The cheapest versions kept each step simple: one per line, nested `if` blocks, small methods.
Short names and short lines were fine. Packing steps together wasn't: a 30-step pipeline in
one expression cost 6 to 8 times as much as the same steps on separate lines.

The programs and measured costs are in `evals/reading_cost.json`, and
`python evals/reading_cost.py` scores them again.

**What this doesn't show:**

- These are small generated Python programs, each read once by one model. Working out what
  code prints isn't the same as changing it.
- Small differences mean little. Look for clear drops.
- On real commits, the score couldn't tell edits described as clarifying from ordinary ones
  of about the same length (61 of 112 improved, against 54 of 112).

**Bits don't reward removing duplication.** Once the model has seen some code, a copy of it
is almost free, so an agent told only to minimise bits would copy and paste. Read bits and
tokens together: if both fall, the change is probably good. On hand-written pairs
(`python evals/known_pairs.py`), the better version had:

| Improvement | fewer bits | fewer tokens |
| --- | --- | --- |
| Descriptive names instead of misleading ones | 5/5 | 0/5 |
| Plain code instead of a clever one-liner | 5/5 | 1/5 |
| Calling an existing helper instead of rewriting it | 3/4 | 4/4 |
| Merging duplicated code into a helper | **0/5** | 5/5 |

Comments cost bits too: don't delete useful ones to improve the number.

## Models

A complexity model is a function: the bits needed to describe `text` to someone who has
just read `context`.

```python
def bits(text: str, context: str) -> float: ...
```

- `--model llm` (default) runs
  [Qwen2.5-Coder-0.5B](https://huggingface.co/Qwen/Qwen2.5-Coder-0.5B). Small changes take
  seconds. To stay fast it reads only the last 512 tokens of the context, mostly the
  files you changed, so it won't notice that you rewrote a helper from another file.
- `--model ngram` learns from your repository alone, in a second or two. **Experimental:**
  it got only 5 of the 19 hand-written pairs right, where the default gets 13.

You can also pass your own:

```python
from mdlscore import compare

bits, tokens = compare(my_model, since="main")  # None if nothing changed
```

## Development

```
pip install -e ".[dev]"
pytest
```

One test uses the real model. It's skipped if the model can't be downloaded, except in CI.
