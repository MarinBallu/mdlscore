# Short Code, Long Thoughts

[Paper](paper.pdf) · [Protocol](PROTOCOL.md), fixed before the real functions were read

Recompute every number and figure from the recorded readings:

```
pip install matplotlib
python analyse.py data/real.json data/real_measures.json data/real_haiku.jsonl data/real_sonnet.jsonl
python analyse.py data/generated.json data/generated_measures.json data/generated_haiku.jsonl data/generated_sonnet.jsonl
python styles.py
```

Repeat the experiment:

| Step | Script |
| --- | --- |
| Record calls from a package's tests | `harvest.sh` (uses `callcap.py`) |
| Turn functions into standalone programs | `slice.py` |
| Choose 40 functions | `select_functions.py` |
| Write the six versions of each | `versions.py` |
| Compute the measures (needs `mdlscore`) | `measures.py` |
| Ask a model what each program prints | `read.py` |

`versions.py` and `read.py` call the `claude` command line tool, which needs an account. All
readings cost about $8 at list prices.

The functions in `data/` come from the packages listed in `data/functions.json`, under the
licences in `data/licenses/`.
