# Protocol: crowded lines or dense expressions?

Fixed before the readings below. Packing puts more on each line, and also moves control flow and
assignments into expressions. Which of the two costs effort? Here we crowd the lines without touching the
expressions.

## Programs

The 60 functions of the second study, in six versions (`data/layout.json`): the original and the simplified code, each
as it is, packed, and *compact*. `compact.py` puts neighbouring simple statements on one line, and a
condition or loop on the same line as its body:

```python
if segment == '.': continue
elif output: output.pop()
```

Compact code has exactly the same syntax tree as the code it comes from. It keeps 63% of the lines, and packed
code 69%. Every version returns the recorded results.

## Readings

Haiku five times and Sonnet three times, with the same question and settings as before. All versions are read
again, side by side, because readings taken at different times can differ. Earlier readings of the same programs are not
used.

## Predictions

1. Packed code takes more effort than compact code.
2. Packed code takes more effort than unpacked code, as in the second study.

For each function we average the log ratio of effort over its two bases. A prediction holds if the 95% bootstrap interval
over functions excludes no effect, for both readers. We don't predict that compact layout costs
nothing. We report its effect, and call it small only if the interval stays below 1.10 for both readers. We also report
medians and the number of functions in which effort rises.
