"""Apply the selection rule. Usage: select_functions.py pool.json functions.json [second]

With "second", apply the rule of the second study: no limit, and no two functions of one name.
"""
import hashlib
import json
import sys
from collections import Counter

second = len(sys.argv) > 3
limit = float("inf") if second else 40
pool = json.load(open(sys.argv[1]))
for f in pool:
    f["id"] = f"{f['pkg'].rsplit('-', 1)[0]}:{f['name']}"
pool.sort(key=lambda f: hashlib.sha256(f["id"].encode()).hexdigest())
taken, chosen = Counter(), []
for f in pool:
    repeated = second and f["name"] in {c["name"] for c in chosen}
    if taken[f["pkg"]] < 4 and len(chosen) < limit and not repeated:
        taken[f["pkg"]] += 1
        chosen.append(f)
json.dump(chosen, open(sys.argv[2], "w"), indent=1)
print(len(chosen), "functions from", len(taken), "packages")
