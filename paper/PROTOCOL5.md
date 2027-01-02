# Protocol: does packing cost an open model effort too?

Fixed before the readings below. Both readers so far are Claude models. The second protocol left room for an open model as
a third reader, and this is it.

## Reader

Qwen3.5 4B, with its weights rounded to 4 bits (Q4_0), run on four processor cores with llama.cpp. It thinks before it
answers, and we count every token it writes. It may write 6,000 tokens. An answer cut off there counts as wrong, and its
effort as 6,000, which can only hide part of a difference.

We chose it with a pilot on programs from the first study, none of which are used here: original and packed code
from eight functions, read once. It answered 9 of 16 right: 6 of 8 on the original code and 3 of 8 on the packed. A 2B
model got its first six wrong and was dropped. The pilot also showed the two versions' efforts, so we had seen those.

## Programs and readings

The 60 functions of the second study in three versions from `data/layout.json`: original, original packed, and simplified.
Each is read once, because a pass takes about eight hours. `read_open.py` goes through the functions in a shuffled
order, all versions of a function together. If the machine is lost, we use the functions that are complete and say how many.

## Predictions

1. Packed code takes more effort than the original.
2. Simplified code takes less effort than the original.

Each holds if the 95% bootstrap interval of the mean log ratio over functions excludes no effect. The first is the main one.
With one reading the intervals will be wide, so we call an interval that includes no effect inconclusive, not evidence of
no effect. We report accuracy for each version without a prediction, and the number of answers cut off. We also report the
effort ratios over functions where neither answer was cut off.
