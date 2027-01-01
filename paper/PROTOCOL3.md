# Protocol: which kind of packing costs effort?

Fixed before the readings below. The second study packed code with every fold at once, and found
that it raises effort. An exploratory run suggested that ordinary folds account for little of it. Here
each of the other kinds is applied alone.

## Programs

The 60 functions of the second study, in their original and simplified versions. `folds.py` packs each with one kind
of fold until none is left:

| Kind | Example | Versions | Functions | Statements kept |
| --- | --- | --- | --- | --- |
| named | `f((x := a))` | 67 | 41 | 0.90 |
| joined | `x, y = a, b` | 80 | 47 | 0.90 |
| branched | `f(a) if c else None` | 82 | 48 | 0.81 |

Assignments inside a branch become assignment expressions when the branch does. Versions that a kind does not
change are left out. Every version returns the recorded results.

## Readings

As before: Haiku five times, Sonnet three times, the same question and settings. The unpacked versions are not
read again: their readings from the second study are the baseline.

## Predictions

1. Turning branches into expressions raises effort.
2. Assignment expressions raise effort.

For each function we average the log ratio of effort over its versions. A prediction holds if the 95% bootstrap interval
over functions excludes no effect, for both readers. We make no prediction for joined assignments. We also report
medians, and the number of functions in which effort rises. The kinds remove different numbers of
statements, so we don't rank them by their cost per fold.
