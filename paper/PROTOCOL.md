# Protocol

Fixed before any model read any of the real functions. Changes made later are listed at the end.

## Question

The same behaviour can be written in many ways. Does the description length of a version
(the bits a small language model needs to encode it) predict how many tokens a large
language model spends to work out what it does, and does it do so better than length and
classic complexity metrics?

## Programs

**Generated (exploratory).** The 102 programs in `evals/reading_cost.json`: 17 random
programs of three kinds, each in 6 to 10 styles. An earlier round of single readings
suggested the hypothesis, and two nesting formulas were tried on them and failed. They are
read again here with the method below.

**Real functions (confirmatory).** Functions from open-source Python packages with
permissive licences.

1. Run each package's own tests and record calls to module-level functions whose arguments
   and results are plain data.
2. Cut out each function with everything it depends on. Keep it if it needs only builtins
   and a few pure standard modules, has 80 to 900 words and symbols, and returns the
   recorded result for every recorded call (at least 3).
3. Take as input the recorded call whose execution is closest to 100 lines, between 25 and
   250. Skip trivial results, results over 40 characters and floating-point numbers.
4. Order the functions by the SHA-256 of `package:name`. Take the first 40, at most 4 per
   package.

Each function is written in six versions:

| Version | Made by |
| --- | --- |
| original | the source, without comments, docstrings and annotations |
| renamed | replacing every name the program defines with `v1`, `v2`, ... |
| short | a model asked to use as few tokens as possible |
| packed | a model asked for as few statements as possible, keeping descriptive names |
| wordy | a model asked for a verbose, heavily structured style |
| clear | a model asked to make it as easy to understand as possible |

The instructions are in `versions.py` and mention neither bits nor this study. A version
must return the recorded result for every recorded call. One that fails is written again, at
most 3 times in all, and then dropped.

## Readings

A Claude model gets one program and the question "What does this Python program print? Reply
with just what it prints." It has no tools. Readers: Haiku, 5 readings per version; Sonnet, 2
readings per version. Default settings. Failed calls are repeated. Wrong answers are kept.

- **Effort**: output tokens, including thinking, averaged over the readings.
- **Cost** (main outcome): effort plus the program's length in the reader's own tokens.

## Measures

- **Bits**: total description length under Qwen2.5-Coder-0.5B, from `mdlscore`, unchanged.
- **Tokens**: the program's length in the reader's tokens.
- Others: characters, lines, bits per token (the log of perplexity), cyclomatic complexity,
  Halstead volume, maximum nesting of the syntax tree, and size after gzip.

Nothing is fitted to the data.

## Analysis

Everything is compared **within a function**, so differences between functions don't count.
For each function, take the Spearman correlation between a measure and cost over its
versions, then average over functions. Intervals are 95% bootstrap intervals over functions.

- **H1**: bits correlate positively with cost (interval above 0).
- **H2**: bits correlate with cost more strongly than tokens do (interval of the paired
  difference above 0).

Each is tested with each reader, and holds only if it holds for both.

Also reported:

- the same for effort alone
- every other measure, next to bits
- of two versions whose costs differ by at least 25%, how often each measure picks the
  cheaper one
- how well one reading predicts the others, which limits what any measure can achieve
- accuracy per style

Whatever the outcome, it is reported.

## Changes

- None to the programs, readers, measures or tests.
- The generated programs moved from `evals/reading_cost.json` to `data/generated.json`, and
  their first single readings were removed in favour of the new ones.
- `styles.py`, which compares styles with the original and varies the price of a written
  token, was written after seeing the results. It is exploratory.
