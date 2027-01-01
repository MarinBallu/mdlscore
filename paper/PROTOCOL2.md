# Protocol of the second study

Written on 1 January 2027, before any function of this study was chosen, rewritten or read.

## Why

In the first study, versions written by a model to be *clear* and versions *packed* into few
statements had the same amount of code, yet packed ones took 1.7 times the effort. Two reviews
found weaknesses: clear versions also had comments added, the model that packed the code also
changed how it computes, and the effect of short code was confined to easy functions. We had
also tested our hypothesis about bits at a price of one read token for one written token,
where the usual price is five.

A pilot on the 40 functions of the first study, with Haiku only, suggested predictions 1 to 3.
The first study's data suggested prediction 4. This study tests them on new functions.

## Programs

Functions come from packages that the first study did not use, harvested and filtered with
the same scripts and rules. They are taken in the order of the SHA-256 of their names, with at
most four from one package and no two with the same name. Each has six versions:

| Version | How it is made |
| --- | --- |
| original | the source without comments, docstrings or annotations |
| original spread | a script gives each intermediate value its own statement |
| original packed | a script folds the same operations into fewer statements |
| simplified commented | Claude Sonnet rewrites the original "to be as easy to understand as possible" |
| simplified | the same without its comments and docstrings |
| simplified packed | the script packs the simplified version |

All but *simplified commented* have the same uniform layout. Every version must return the
recorded result of every recorded call. A function is left out if that fails, or if packing
removes less than a tenth of the statements of the original or of the simplified version. We
keep the first 60 that remain, or all of them if there are fewer.

## Tasks

**Output.** The model is asked what the program prints, as in the first study. Haiku reads each
version five times, and Sonnet three times.

**Repair.** A script plants one bug in the original: a swapped operator, or a number off by
one. It takes the first bug, in a fixed shuffled order, that gives a wrong result on at most
half of the recorded calls. The same script then packs or spreads the buggy program, keeping
what it returns on every recorded call. The model sees the program and one wrong result,
and replies with one replacement. A repair is correct if every recorded call then gives the
right result. Haiku tries each version five times, and Sonnet three times.

*Effort* is the number of output tokens. A reply's last line is its answer.

## Predictions

Each holds if the 95% bootstrap interval over functions excludes no effect, in the predicted
direction, for **both** readers. Effects are geometric means of ratios of effort.

1. **Packing raises effort**: packed over unpacked, averaged over original and simplified.
2. **Simplifying lowers effort**: simplified over original.
3. **Spreading raises effort too**: original spread over original. With 1, this means that
   ordinary code lies at a sweet spot between two extremes.
4. **Bits beat tokens at the usual price**: with a written token costing five read ones, the mean
   rank correlation with cost over the six versions is higher for bits than for length.
5. **Packing raises the effort of repair**: packed over unpacked buggy program.

`effects.py` computes them all. We also report, without a prediction: comments, accuracy,
length, medians, ratios of totals, the easier and harder halves, and the other measures. An
open model may be added as a third reader, depending on speed. It would be reported separately.

Whatever the outcome, it is reported. Changes made later are listed below.

## Changes

- Added after seeing Sonnet's results, and exploratory: `ordinary.py` packs with ordinary folds
  only, without assignment expressions or other unusual constructs, to see whether these explain
  the effect of packing.
- The rule "a reply's last line is its answer" could never match six functions whose answer has
  several lines. A reply is now right if it ends with the answer, line by line, ignoring blank
  lines and surrounding spaces. This changes accuracy only.
