# mdlscore

**Shorter code is cheaper for a language model to read. Is it cheaper to understand?**

This repository holds an experiment and the tool it tested.

## The experiment

We took 60 real Python functions, changed how they are written but not what they return, and
had two Claude models work out what each version prints.

| Change | Tokens to read | Bits to describe | Tokens to work it out (Haiku / Sonnet) |
| --- | --- | --- | --- |
| **Simplify** | 0.89× | 0.88× | **0.79× / 0.78×** |
| **Pack** the same steps into fewer statements | 0.95× | 1.14× | **1.45× / 1.48×** |
| Spread them over more statements | 1.28× | 1.30× | 1.09× / 1.07× |
| Add comments | 1.39× | 1.66× | 1.04× / 1.00× |

- **Simplify, don't pack.** Both make code shorter, but packed code takes almost half as much
  thinking again. Accuracy hardly changes, so the cost is easy to miss. Simplifying saves a fifth on average,
  and about a tenth for the typical function.
- **Ordinary shortcuts are cheap.** Inlining a value used once saves tokens and costs little
  thought.
- **Dense expressions are not.** An `if` statement rewritten as `f(a) if c else None` saves no tokens and
  costs 39% and 46% more thought. Crowding the same lines without changing the expressions
  (`if c: f(a); g(b)`) costs only 8% and 7%.
- **Bits see what token counts miss.** They rise when code is packed, so they predict cost
  better than token counts do. But they pick the cheaper of two versions only about two times in three.

These are short functions, easy questions and two models from one family. The [paper](paper/paper.pdf) has the
intervals and limits, and [`paper/`](paper) the data and scripts.

## The tool

```
$ mdlscore
-177 bits, +97 tokens since HEAD
```

`mdlscore` measures how many bits a small language model needs to describe the code you
changed, given the rest of your codebase. Fewer bits means the code is more predictable. It runs
locally, so your code never leaves your machine.

**Treat it as a hint, not a quality check.** In the experiment, bits rose when code was golfed
and fell when it was simplified. But they also rise with useful comments, and on real commits they
couldn't tell edits described as clarifying from ordinary ones of about the same length.

### Install

```
pip install git+https://github.com/MarinBallu/mdlscore
```

This installs PyTorch, and the first run downloads a 1 GB model.

### Use

```
mdlscore                  # uncommitted changes
mdlscore main             # everything since main
mdlscore main src tests   # only these paths
```

### What the number rewards

**Bits don't reward removing duplication.** Once the model has seen some code, a copy of it
is almost free, so an agent told only to minimise bits would copy and paste. Read bits and
tokens together. On hand-written pairs
(`python evals/known_pairs.py`), the better version had:

| Improvement | fewer bits | fewer tokens |
| --- | --- | --- |
| Descriptive names instead of misleading ones | 5/5 | 0/5 |
| Plain code instead of a clever one-liner | 5/5 | 1/5 |
| Calling an existing helper instead of rewriting it | 3/4 | 4/4 |
| Merging duplicated code into a helper | **0/5** | 5/5 |

Comments cost bits too: don't delete useful ones to improve the number.

### Models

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
