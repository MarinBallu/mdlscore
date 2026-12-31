# mdlscore

**Did your change make the code simpler to describe?**

```
$ mdlscore
-38 bits, +0 tokens since HEAD
```

> **An experiment, not a quality check.** On real commits the score couldn't tell
> clarifying edits from ordinary ones. See [the results](#what-the-numbers-can-and-cant-tell-you).

`mdlscore` measures how many bits a language model needs to describe the code you
changed, given the rest of your codebase. Fewer bits means the code is more predictable.
That can come from clearer names, plainer code or reusing what already exists, but it
isn't proof of any of them.

It runs locally, so your code never leaves your machine.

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

## What the numbers can and can't tell you

**Read bits and tokens together.** We compared pairs of equivalent code where one
version is clearly better (`python evals/known_pairs.py`). The better one had:

| Improvement | fewer bits | fewer tokens |
| --- | --- | --- |
| Descriptive names instead of misleading ones | 5/5 | 0/5 |
| Plain code instead of a clever one-liner | 5/5 | 1/5 |
| Calling an existing helper instead of rewriting it | 3/4 | 4/4 |
| Merging duplicated code into a helper | **0/5** | 5/5 |

**Bits don't reward removing duplication.** Once the model has seen some code, a copy
of it is almost free. An agent told only to minimise bits would copy and paste.

**It didn't work on real commits.** Those pairs are small, hand-written examples. We also
took 112 commits from 12 Python projects whose messages mention renaming, simplifying or
clarifying, and which barely changed the code's length. Bits fell in 61 of them, and in 54
of 112 other commits of the same size, so the score couldn't tell the two apart. Ignoring
small changes in the score didn't help. Commit messages are only a rough guide to
quality, but so far there's no evidence that the score can judge real edits.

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
  it got only 5 of the 19 comparisons above right, where the default gets 13.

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
