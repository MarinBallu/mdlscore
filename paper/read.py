"""Ask a Claude model about each program, and record what it answers and spends.

Usage: read.py programs.json readings.jsonl model readings [workers]
Running it again only adds what is missing.
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor

PROMPT = "What does this Python program print? Reply with just what it prints.\n\n```python\n{code}```\n"


def lines(text):
    """The lines that aren't blank, without markdown or surrounding spaces."""
    return [line for line in (line.strip().strip("`*").strip() for line in text.splitlines()) if line]


def matches(reply, answer):
    """Whether a reply ends with the answer. Models sometimes reason before answering."""
    expected = lines(answer)
    return lines(reply)[-len(expected):] == expected


def ask(prompt, model):
    """Claude Code without tools, in an empty directory."""
    command = ["claude", "-p", "--model", model, "--tools", "", "--output-format", "json"]
    with tempfile.TemporaryDirectory() as directory:
        run = subprocess.run(command, input=prompt, capture_output=True, text=True, cwd=directory, timeout=600)
    reply = json.loads(run.stdout)
    if reply["is_error"]:
        raise RuntimeError(reply.get("result"))
    return reply


def record(program, reading, reply):
    usage, answer = reply["usage"], (reply.get("result") or "").strip()
    return {
        "id": program["id"],
        "reading": reading,
        "model": next(iter(reply["modelUsage"])),
        "output_tokens": usage["output_tokens"],
        "thinking_tokens": usage.get("output_tokens_details", {}).get("thinking_tokens"),
        "input_tokens": sum(usage[k] for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")),
        "answer": answer,
        "correct": matches(answer, program["answer"]),
        "stop": reply["stop_reason"],
        "usd": reply["total_cost_usd"],
    }


def main(programs, out, model, readings, workers=8):
    programs = json.load(open(programs))
    done = {(r["id"], r["reading"]) for r in map(json.loads, open(out))} if os.path.exists(out) else set()
    todo = [(p, k) for k in range(int(readings)) for p in programs if (p["id"], k) not in done]
    lock = threading.Lock()

    def read(job):
        program, reading = job
        try:
            row = record(program, reading, ask(program.get("prompt") or PROMPT.format(**program), model))
        except Exception as error:
            print("failed", program["id"], reading, type(error).__name__, str(error)[:150], flush=True)
            return
        with lock, open(out, "a") as file:
            file.write(json.dumps(row) + "\n")

    with ThreadPoolExecutor(int(workers)) as pool:
        list(pool.map(read, todo))
    print("done", len(todo))


if __name__ == "__main__":
    main(*sys.argv[1:])
