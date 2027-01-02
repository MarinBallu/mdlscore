"""Ask a local model about each program, and record what it answers and spends.

Usage: read_open.py programs.json readings.jsonl port minutes style [style ...]
Needs a server with an OpenAI-style interface, such as llama-server. It starts no reading after the given minutes, but
finishes those it has started. Running it again only adds what is missing.
"""
import json
import os
import random
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.request import ProxyHandler, Request, build_opener

from read import PROMPT, matches

SETTINGS = {"max_tokens": 6000, "temperature": 0.6, "top_p": 0.95, "top_k": 20, "seed": 0}
WORKERS = 16


def ask(prompt, port):
    body = {"messages": [{"role": "user", "content": prompt}], **SETTINGS}
    request = Request(f"http://localhost:{port}/v1/chat/completions", json.dumps(body).encode(),
                      {"Content-Type": "application/json"})
    with build_opener(ProxyHandler({})).open(request, timeout=7200) as response:
        return json.load(response)


def record(program, reply):
    choice, usage = reply["choices"][0], reply["usage"]
    answer = choice["message"]["content"].strip()
    return {
        "id": program["id"],
        "reading": 0,
        "model": reply["model"],
        "output_tokens": usage["completion_tokens"],
        "input_tokens": usage["prompt_tokens"],
        "answer": answer,
        "correct": matches(answer, program["answer"]),
        "stop": choice["finish_reason"],
    }


def shuffled(programs, styles):
    """The chosen versions, function by function, in a random order that is always the same."""
    groups = sorted({p["group"] for p in programs if p["id"] != "empty"})
    random.Random(0).shuffle(groups)
    chosen = [p for p in programs if p["id"] == "empty" or p.get("style") in styles]
    return sorted(chosen, key=lambda p: -1 if p["id"] == "empty" else groups.index(p["group"]))


def main(programs, out, port, minutes, *styles):
    end = time.time() + 60 * float(minutes)
    done = {json.loads(line)["id"] for line in open(out)} if os.path.exists(out) else set()
    todo = [p for p in shuffled(json.load(open(programs)), styles) if p["id"] not in done]
    lock = threading.Lock()

    def read(program):
        if time.time() > end:
            return
        try:
            row = record(program, ask(PROMPT.format(**program), port))
        except Exception as error:
            print("failed", program["id"], type(error).__name__, str(error)[:150], flush=True)
            return
        with lock, open(out, "a") as file:
            file.write(json.dumps(row) + "\n")

    with ThreadPoolExecutor(WORKERS) as pool:
        list(pool.map(read, todo))


if __name__ == "__main__":
    main(*sys.argv[1:])
