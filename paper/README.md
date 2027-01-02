# Simplify, Don't Pack

[Paper](paper.pdf) · Protocols, each fixed before its data was collected: [first study](PROTOCOL.md), [main](PROTOCOL2.md), [folds](PROTOCOL3.md), [layout](PROTOCOL4.md), [open model](PROTOCOL5.md)

Recompute the paper's numbers from the recorded readings. Only the figure needs a package,
`matplotlib`:

```
python effects.py data/twins.json data/twins_haiku.jsonl data/twins_measures.json    # predictions 1 to 4
python effects.py data/twins.json data/twins_sonnet.jsonl data/twins_measures.json
python effects.py data/bugs.json data/bugs_haiku.jsonl      # prediction 5
python effects.py data/bugs.json data/bugs_sonnet.jsonl
python folds_effects.py                                     # each kind of fold, and the measures
python layout_effects.py data/layout.json data/layout_haiku.jsonl     # crowded lines or dense expressions?
python layout_effects.py data/layout.json data/layout_sonnet.jsonl
python open_effects.py data/layout.json data/layout_qwen.jsonl        # the open model
python details.py                                           # what simplifying changes, and other checks
python operations.py data/twins.json                        # operations and statements
python first_study.py                                       # the first study
python figure.py
```

Repeat the later studies:

| Step | Script |
| --- | --- |
| Record calls from a package's tests | `harvest.sh`, with `callcap.py` |
| Turn functions into standalone programs | `slice.py` |
| Choose the functions | `select_functions.py` |
| Simplify them with a model, then pack and spread them | `twins.py`, with `pack.py` |
| Plant bugs, and judge the fixes | `bugs.py` |
| Pack with one kind of fold at a time | `folds.py` |
| Crowd the lines without changing the syntax tree | `compact.py` |
| Compute the measures (needs `mdlscore`) | `measures.py` |
| Ask a Claude model about each program | `read.py` |
| Ask a local model | `read_open.py` |

`twins.py` and `read.py` call the `claude` command line tool, which needs an account. The Claude
readings of these studies cost about $24 at list prices.

The first study asked a model to write all the versions, with `versions.py`, and is analysed by
`analyse.py`. Its files in `data/` start with `real`, and those of an earlier trial on random
programs with `generated`.

The functions in `data/` come from the packages listed in `data/functions.json` and
`data/functions2.json`, under the licences in `data/licenses/`. `data/harvested.txt` lists every
package whose tests were run.
