"""Usage: analyse.py programs.json measures.json readings.jsonl [readings.jsonl ...]"""
import json
import random
import sys
from collections import defaultdict
from itertools import combinations
from statistics import fmean as mean

MEASURES = ("bits", "tokens", "characters", "lines", "gzip", "halstead", "cyclomatic", "nesting",
            "bits per token")
GAP = 1.25
BOOTSTRAPS = 10_000


def clean(answer):
    return answer.strip().strip("`*").strip()


def ranks(values):
    ordered = sorted(values)
    return [ordered.index(v) + (ordered.count(v) - 1) / 2 for v in values]


def spearman(a, b):
    a, b = ranks(a), ranks(b)
    ma, mb = mean(a), mean(b)
    spread = (sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** 0.5
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / spread if spread else 0.0


def interval(groups, statistic=mean):
    """The statistic, and its 95% bootstrap interval over groups."""
    rng = random.Random(0)
    draws = sorted(statistic(rng.choices(groups, k=len(groups))) for _ in range(BOOTSTRAPS))
    return statistic(groups), draws[int(0.025 * BOOTSTRAPS)], draws[int(0.975 * BOOTSTRAPS) - 1]


def load(programs, measures, readings):
    """One row per program, grouped by puzzle or function."""
    overhead = {r["id"]: r["input_tokens"] for r in readings}.pop("empty")
    by_program = defaultdict(list)
    for r in readings:
        by_program[r["id"]].append(r)
    groups = defaultdict(list)
    for p in programs:
        rs = by_program[p["id"]]
        tokens = rs[0]["input_tokens"] - overhead
        effort = mean(r["output_tokens"] for r in rs)
        groups[p["group"]].append({
            **measures[p["id"]], "style": p["style"], "tokens": tokens, "effort": effort,
            "cost": tokens + effort, "readings": [r["output_tokens"] for r in rs],
            "correct": mean(clean(r["answer"]) == clean(p["answer"]) for r in rs),
        })
    return list(groups.values())


def correlations(groups, measure, outcome):
    return [spearman([v[measure] for v in g], [v[outcome] for v in g]) for g in groups]


def picks(groups, measure):
    """For each group, whether the measure picks the cheaper of each pair of versions."""
    return [
        [(a[measure] < b[measure]) == (a["cost"] < b["cost"])
         for a, b in combinations(g, 2)
         if max(a["cost"], b["cost"]) >= GAP * min(a["cost"], b["cost"])]
        for g in groups
    ]


def share(lists):
    flat = [x for xs in lists for x in xs]
    return mean(flat) if flat else float("nan")


def report(groups):
    def show(numbers):
        return "{:6.2f} [{:5.2f}, {:5.2f}]".format(*numbers)

    print(f"{len(groups)} groups, {sum(map(len, groups))} versions")
    bits = correlations(groups, "bits", "cost")
    print(f"{'':16}{'cost':>21}{'effort':>21}{'picks cheaper':>21}{'bits minus this':>21}")
    for m in MEASURES:
        cost = correlations(groups, m, "cost")
        print(f"{m:16}", show(interval(cost)), show(interval(correlations(groups, m, "effort"))),
              show(interval(picks(groups, m), share)),
              show(interval([a - b for a, b in zip(bits, cost)])))
    if min(len(v["readings"]) for g in groups for v in g) > 1:
        again = [spearman([v["readings"][0] for v in g], [mean(v["readings"][1:]) for v in g])
                 for g in groups]
        print(f"{'one reading':16}", " " * 21, show(interval(again)))
    print(f"\n{'style':12}{'versions':>9}{'tokens':>8}{'effort':>8}{'bits':>7}{'correct':>9}"
          f"{'cost vs group mean':>20}")
    styles = defaultdict(list)
    for g in groups:
        average = mean(v["cost"] for v in g)
        for v in g:
            styles[v["style"]].append({**v, "relative": v["cost"] / average})
    for style, vs in sorted(styles.items(), key=lambda s: mean(v["relative"] for v in s[1])):
        print(f"{style:12}{len(vs):9}" + "".join(
            f"{mean(v[k] for v in vs):{w}}" for k, w in
            (("tokens", "8.0f"), ("effort", "8.0f"), ("bits", "7.0f"), ("correct", "9.0%"),
             ("relative", "20.2f"))))


if __name__ == "__main__":
    programs, measures = (json.load(open(path)) for path in sys.argv[1:3])
    for path in sys.argv[3:]:
        readings = [json.loads(line) for line in open(path)]
        print(f"\n== {path}: {readings[0]['model']}")
        report(load(programs, measures, readings))
