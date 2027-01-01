"""Apply the selection rule. Usage: select_functions.py pool.json functions.json [limit]"""
import hashlib
import json
import sys
from collections import Counter

pool = json.load(open(sys.argv[1]))
for f in pool:
    f["id"] = f"{f['pkg'].rsplit('-', 1)[0]}:{f['name']}"
pool.sort(key=lambda f: hashlib.sha256(f["id"].encode()).hexdigest())
limit = int(sys.argv[3]) if len(sys.argv) > 3 else 40
taken, chosen = Counter(), []
for f in pool:
    new = f["name"] not in {c["name"] for c in chosen}
    if new and taken[f["pkg"]] < 4 and len(chosen) < limit:
        taken[f["pkg"]] += 1
        chosen.append(f)
json.dump(chosen, open(sys.argv[2], "w"), indent=1)
print(len(chosen), "functions from", len(taken), "packages")
