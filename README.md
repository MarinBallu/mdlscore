# mdlscore

**How does the way code is written change what it costs a language model to understand?**

This repository holds a small experiment and the tool it tested.

## The experiment

We rewrote 40 functions from 17 open-source Python packages in six equivalent styles, and had
two Claude models say what each version prints. Compared with the original code:

| Style | Tokens to read | Tokens to work it out (Haiku / Sonnet) |
| --- | --- | --- |
| Clear | 1.16× | 0.85× / 0.85× |
| Meaningless names | 1.00× | 1.13× / 1.31× |
| Short | 0.48× | 1.13× / 1.48× |
| Packed into few statements | 0.76× | 1.41× / 1.44× |
| Wordy | 4.2× | 1.08× / 1.03× |

- **Short code is quicker to read but takes more thinking.** At usual prices, where a written
  token costs five read ones, short code costs about the same as the original. Clear code is the
  cheapest style on average.
- **Counting tokens is enough to predict the total.** We expected the bits that `mdlscore`
  measures to do better. They did on generated puzzles, but not reliably on real functions.
- **Nothing we tried predicts the thinking well**, though it does differ between versions.

Some of these differences are within noise. Read the [paper](paper/paper.pdf) for the
intervals and limits, or the [data and scripts](paper).

## The tool

```
$ mdlscore
-177 bits, +97 tokens since HEAD
```

`mdlscore` measures how many bits a small language model needs to describe the code you
changed, given the rest of your codebase. Fewer bits means the code is more predictable. It runs
locally, so your code never leaves your machine.

**Treat it as a research tool, not a quality check.** On real functions, bits predicted what
code costs a model no better than its token count. On real commits, they couldn't tell edits
described as clarifying from ordinary ones of about the same length.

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
