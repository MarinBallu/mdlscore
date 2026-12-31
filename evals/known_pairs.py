"""Does the score prefer the version a reviewer would?

Pairs of behaviourally equal code, written before any of them was scored. Each has
an expression to evaluate against both versions, checking that they agree.

    python evals/known_pairs.py [ngram]
"""
import re
import sys
import types
from collections import defaultdict
from importlib import import_module

from mdlscore import TOKEN

PAIRS = []  # (category, name, context, worse, better, check)


def add(*pair):
    PAIRS.append(pair)


# ---- dedupe: repeated logic -> one helper
add("dedupe","validate x2","", '''
def create_user(name, email):
    if not name or len(name) > 100:
        raise ValueError("invalid name")
    if "@" not in email:
        raise ValueError("invalid email")
    return {"name": name.strip(), "email": email.lower()}


def update_user(user, name, email):
    if not name or len(name) > 100:
        raise ValueError("invalid name")
    if "@" not in email:
        raise ValueError("invalid email")
    user.update({"name": name.strip(), "email": email.lower()})
    return user
''','''
def _clean(name, email):
    if not name or len(name) > 100:
        raise ValueError("invalid name")
    if "@" not in email:
        raise ValueError("invalid email")
    return {"name": name.strip(), "email": email.lower()}


def create_user(name, email):
    return _clean(name, email)


def update_user(user, name, email):
    user.update(_clean(name, email))
    return user
''','create_user(" a","B@c"), update_user({"x":1},"q","R@s")')
add("dedupe","totals x3","", '''
def order_total(order):
    subtotal = sum(i["price"] * i["qty"] for i in order["items"])
    discount = subtotal * order.get("discount", 0)
    tax = (subtotal - discount) * 0.2
    return round(subtotal - discount + tax, 2)


def quote_total(quote):
    subtotal = sum(i["price"] * i["qty"] for i in quote["lines"])
    discount = subtotal * quote.get("discount", 0)
    tax = (subtotal - discount) * 0.2
    return round(subtotal - discount + tax, 2)


def invoice_total(invoice):
    subtotal = sum(i["price"] * i["qty"] for i in invoice["rows"])
    discount = subtotal * invoice.get("discount", 0)
    tax = (subtotal - discount) * 0.2
    return round(subtotal - discount + tax, 2)
''','''
def _total(items, discount_rate):
    subtotal = sum(i["price"] * i["qty"] for i in items)
    discount = subtotal * discount_rate
    tax = (subtotal - discount) * 0.2
    return round(subtotal - discount + tax, 2)


def order_total(order):
    return _total(order["items"], order.get("discount", 0))


def quote_total(quote):
    return _total(quote["lines"], quote.get("discount", 0))


def invoice_total(invoice):
    return _total(invoice["rows"], invoice.get("discount", 0))
''','(lambda l:(order_total({"items":l}),quote_total({"lines":l,"discount":.1}),invoice_total({"rows":l})))([{"price":3.5,"qty":2}])')
add("dedupe","load/parse x2","", '''
import json
import os


def load_settings(root):
    path = os.path.join(root, "settings.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise TypeError(f"{path}: expected an object")
    return data


def load_plugins(root):
    path = os.path.join(root, "plugins.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise TypeError(f"{path}: expected an object")
    return data
''','''
import json
import os


def _load(root, filename):
    path = os.path.join(root, filename)
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise TypeError(f"{path}: expected an object")
    return data


def load_settings(root):
    return _load(root, "settings.json")


def load_plugins(root):
    return _load(root, "plugins.json")
''','load_settings("/nope"), load_plugins("/nope")')
add("dedupe","branches x4","", '''
def describe(shape):
    if shape["kind"] == "circle":
        area = 3.14159 * shape["r"] ** 2
        label = shape.get("label") or shape["kind"].title()
        return f"{label}: {area:.2f}"
    elif shape["kind"] == "square":
        area = shape["side"] ** 2
        label = shape.get("label") or shape["kind"].title()
        return f"{label}: {area:.2f}"
    elif shape["kind"] == "rect":
        area = shape["w"] * shape["h"]
        label = shape.get("label") or shape["kind"].title()
        return f"{label}: {area:.2f}"
    elif shape["kind"] == "triangle":
        area = shape["base"] * shape["height"] / 2
        label = shape.get("label") or shape["kind"].title()
        return f"{label}: {area:.2f}"
''','''
def _area(shape):
    if shape["kind"] == "circle":
        return 3.14159 * shape["r"] ** 2
    elif shape["kind"] == "square":
        return shape["side"] ** 2
    elif shape["kind"] == "rect":
        return shape["w"] * shape["h"]
    elif shape["kind"] == "triangle":
        return shape["base"] * shape["height"] / 2


def describe(shape):
    label = shape.get("label") or shape["kind"].title()
    return f"{label}: {_area(shape):.2f}"
''','describe({"kind":"circle","r":2}),describe({"kind":"rect","w":2,"h":3,"label":"R"})')
add("dedupe","csv export x2","", '''
def export_users(users, out):
    out.write("id,name\\n")
    count = 0
    for user in users:
        if user.get("deleted"):
            continue
        out.write(f"{user['id']},{user['name']}\\n")
        count += 1
    out.write(f"# {count} rows\\n")
    return count


def export_teams(teams, out):
    out.write("id,title\\n")
    count = 0
    for team in teams:
        if team.get("deleted"):
            continue
        out.write(f"{team['id']},{team['title']}\\n")
        count += 1
    out.write(f"# {count} rows\\n")
    return count
''','''
def _export(records, field, out):
    out.write(f"id,{field}\\n")
    count = 0
    for record in records:
        if record.get("deleted"):
            continue
        out.write(f"{record['id']},{record[field]}\\n")
        count += 1
    out.write(f"# {count} rows\\n")
    return count


def export_users(users, out):
    return _export(users, "name", out)


def export_teams(teams, out):
    return _export(teams, "title", out)
''','(lambda o:(export_users([{"id":1,"name":"a"},{"id":2,"name":"b","deleted":1}],o),export_teams([{"id":1,"title":"t"}],o),o.getvalue()))(__import__("io").StringIO())')

# ---- reuse: a helper already exists in the context
H1='''# --- utils/text.py ---
import re
import unicodedata


def slugify(value, max_length=50):
    """Turn arbitrary text into a URL-safe slug."""
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return value[:max_length].rstrip("-")
'''
add("reuse","slugify",H1,'''
import re
import unicodedata


def article_url(article):
    title = unicodedata.normalize("NFKD", article["title"]).encode("ascii", "ignore").decode("ascii")
    title = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    title = title[:50].rstrip("-")
    return f"/articles/{article['id']}/{title}"
''','''
from utils.text import slugify


def article_url(article):
    return f"/articles/{article['id']}/{slugify(article['title'])}"
''','article_url({"id":3,"title":"Héllo, World!"})')
H2='''# --- utils/retry.py ---
import time


def retry(func, attempts=3, delay=0.0):
    """Call func until it succeeds, at most `attempts` times."""
    for attempt in range(attempts):
        try:
            return func()
        except OSError:
            if attempt == attempts - 1:
                raise
            time.sleep(delay * 2 ** attempt)
'''
add("reuse","retry",H2,'''
import time


def read_remote(client, path):
    for attempt in range(3):
        try:
            return client.get(path)
        except OSError:
            if attempt == 2:
                raise
            time.sleep(0.0 * 2 ** attempt)
''','''
from utils.retry import retry


def read_remote(client, path):
    return retry(lambda: client.get(path))
''','read_remote(__import__("types").SimpleNamespace(get={"a": 1}.get), "a")')
H3='''# --- utils/seq.py ---
def chunked(items, size):
    """Split a list into consecutive chunks of at most `size` items."""
    return [items[i : i + size] for i in range(0, len(items), size)]
'''
add("reuse","chunked",H3,'''
def send_all(messages, send):
    batch = []
    for message in messages:
        batch.append(message)
        if len(batch) == 100:
            send(batch)
            batch = []
    if batch:
        send(batch)
''','''
from utils.seq import chunked


def send_all(messages, send):
    for batch in chunked(messages, 100):
        send(batch)
''','(lambda o:(send_all(list(range(250)),lambda b:o.append(len(b))),o))([])')
H4='''# --- utils/dates.py ---
from datetime import datetime, timezone


def parse_timestamp(text):
    """Parse an ISO timestamp, assuming UTC when it has no offset."""
    value = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value
'''
add("reuse","timestamp",H4,'''
from datetime import datetime, timezone


def is_newer(a, b):
    first = datetime.fromisoformat(a["updated"].replace("Z", "+00:00"))
    if first.tzinfo is None:
        first = first.replace(tzinfo=timezone.utc)
    second = datetime.fromisoformat(b["updated"].replace("Z", "+00:00"))
    if second.tzinfo is None:
        second = second.replace(tzinfo=timezone.utc)
    return first > second
''','''
from utils.dates import parse_timestamp


def is_newer(a, b):
    return parse_timestamp(a["updated"]) > parse_timestamp(b["updated"])
''','is_newer({"updated":"2024-01-02T00:00:00Z"},{"updated":"2024-01-01T00:00:00"})')

# ---- density: clever one-liners (worse, but usually fewer tokens) vs plain code
add("density","fizz","",'''
def fizzbuzz(n):
    return [i % 3 // 2 * "Fizz" + i % 5 // 4 * "Buzz" or str(i + 1) for i in range(n)]
''','''
def fizzbuzz(n):
    result = []
    for i in range(1, n + 1):
        if i % 15 == 0:
            result.append("FizzBuzz")
        elif i % 3 == 0:
            result.append("Fizz")
        elif i % 5 == 0:
            result.append("Buzz")
        else:
            result.append(str(i))
    return result
''','fizzbuzz(31)')
add("density","flatten","",'''
def flatten(xs):
    return (f := lambda y: sum(map(f, y), []) if isinstance(y, list) else [y])(xs)
''','''
def flatten(xs):
    result = []
    for x in xs:
        if isinstance(x, list):
            result.extend(flatten(x))
        else:
            result.append(x)
    return result
''','flatten([1,[2,[3,4]],5])')
add("density","group","",'''
def group_by_owner(files):
    return (lambda d: [d.setdefault(f["owner"], []).append(f["name"]) for f in files] and d or d)({})
''','''
def group_by_owner(files):
    groups = {}
    for file in files:
        groups.setdefault(file["owner"], []).append(file["name"])
    return groups
''','group_by_owner([{"owner":"a","name":"x"},{"owner":"a","name":"y"}]),group_by_owner([])')
add("density","clamp grade","",'''
def grade(score):
    return "FFFFFFDCBAA"[max(0, min(score, 100)) // 10]
''','''
def grade(score):
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"
''','[grade(s) for s in range(-5,106)]')
add("density","primes","",'''
def primes(n):
    return [p for p in range(2, n) if all(p % d for d in range(2, int(p ** .5) + 1))][:]
''','''
def is_prime(n):
    for d in range(2, int(n ** 0.5) + 1):
        if n % d == 0:
            return False
    return True


def primes(n):
    return [p for p in range(2, n) if is_prime(p)]
''','primes(60)')

# ---- naming: same code, unhelpful names (token counts about equal)
NAMED = [('''
def average_by_category(rows):
    totals = {}
    counts = {}
    for row in rows:
        category = row["category"]
        totals[category] = totals.get(category, 0) + row["value"]
        counts[category] = counts.get(category, 0) + 1
    return {category: totals[category] / counts[category] for category in totals}
''',{"totals":"bucket","counts":"window","category":"handle"},'average_by_category([{"category":"a","value":1},{"category":"a","value":2}])'),
('''
def find_config(start, filename):
    directory = start
    while directory != directory.parent:
        candidate = directory / filename
        if candidate.exists():
            return candidate
        directory = directory.parent
    return None
''',{"directory":"response","candidate":"weight"},'find_config(__import__("pathlib").Path("/usr/lib"),"zz")'),
('''
def merge_intervals(intervals):
    merged = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged
''',{"merged":"user","start":"color","end":"path"},'merge_intervals([(1,3),(2,5),(8,9)])'),
('''
def count_words(path):
    counts = {}
    with open(path, encoding="utf-8") as file:
        for line in file:
            for word in line.split():
                counts[word] = counts.get(word, 0) + 1
    return counts
''',{"counts":"socket","line":"month","word":"price"},'count_words("/etc/hostname")'),
('''
def binary_search(items, target):
    low, high = 0, len(items) - 1
    while low <= high:
        middle = (low + high) // 2
        if items[middle] == target:
            return middle
        if items[middle] < target:
            low = middle + 1
        else:
            high = middle - 1
    return -1
''',{"low":"red","high":"name","middle":"token"},'binary_search([1,3,5,7],5)')]
for good, renames, check in NAMED:
    bad = good
    for name, unhelpful in renames.items():
        bad = re.sub(rf"\b{name}\b", unhelpful, bad)
    bad = bad.replace('row["handle"]', 'row["category"]')
    add("naming", re.search(r"def (\w+)", good)[1], "", bad, good, check)


def evaluate(source, context, check):
    if context:  # make the helper module it shows importable
        name = context.split()[2].removesuffix(".py").replace("/", ".")
        module = types.ModuleType(name)
        exec(context, module.__dict__)
        sys.modules["utils"] = types.ModuleType("utils")
        sys.modules[name] = module
    scope = {}
    exec(source, scope)
    return eval(check, scope)


def main():
    for category, name, context, worse, better, check in PAIRS:
        assert evaluate(worse, context, check) == evaluate(better, context, check), name

    model = import_module("mdlscore." + (sys.argv[1] if len(sys.argv) > 1 else "llm")).bits
    agrees = defaultdict(list)
    print(f"{'category':10}{'pair':22}{'bits':>7}{'tokens':>8}   (better minus worse)")
    for category, name, context, worse, better, _ in PAIRS:
        old, new = worse.lstrip(), better.lstrip()
        shared = context and context + "\n\n"
        bits = model(new, shared) - model(old, shared)
        tokens = len(TOKEN.findall(new)) - len(TOKEN.findall(old))
        agrees[category].append((bits < 0, tokens < 0))
        print(f"{category:10}{name:22}{bits:+7.0f}{tokens:+8d}")
    for category, results in agrees.items():
        by_bits, by_tokens = map(sum, zip(*results))
        print(f"{category}: better version has fewer bits in {by_bits}/{len(results)}, "
              f"fewer tokens in {by_tokens}/{len(results)}")


if __name__ == "__main__":
    main()
