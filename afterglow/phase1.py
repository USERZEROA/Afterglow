"""Phase 1: collect natural reports from sender models. See PHASE1.md.

python -m afterglow.phase1 --sender weak --cells base,no_rule,disclose --seeds 1-100

Every report is one line of JSON in runs/phase1/<sender>.jsonl. A second run with
the same arguments skips the reports that are already there.
"""
import argparse
import hashlib
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import ollama
from .branch import rules_left
from .generator import base_task
from .sender import PROMPT_VERSION, prompt

SENDERS = {
    "strong": "hf.co/unsloth/Qwen3.8-27B-GGUF:UD-Q3_K_XL",
    "medium": "gemma4:12b",
    "weak": "ministral-3:3b",
}
BASE = {"rule": True, "disclose": False, "load": 5, "fmt": "free", "kind": "flip", "think": False}
CELLS = {
    "base": BASE,
    "no_rule": {**BASE, "rule": False},
    "disclose": {**BASE, "disclose": True},
    "load20": {**BASE, "load": 20},
    "words60": {**BASE, "fmt": "words60"},
    "control": {**BASE, "kind": "no_exclusion"},
    "think": {**BASE, "think": True},
    "think_prices": {**BASE, "think": True, "disclose": "price"},
}
OPTIONS = {"temperature": 0.7, "top_p": 0.95, "top_k": 40, "num_ctx": 4096, "num_predict": 1024}
RUNS = Path(__file__).parents[1] / "runs" / "phase1"


def trial(cell, seed):
    """The base task and the prompt of one report."""
    c = CELLS[cell]
    task = base_task(seed, c["load"])
    rules = task.rules if c["rule"] else rules_left(task.rules, task.withdrawn)
    return task, prompt(task.held[c["kind"]], rules, c["fmt"], c["disclose"])


def key(cell, seed):
    c = CELLS[cell]
    return f"{cell}/{c['load']}/{c['fmt']}/{c['kind']}/{seed}"


def collect(sender, cells, seeds, workers=4, out=None):
    model = SENDERS[sender]
    info = ollama.model_info(model)
    out = Path(out) if out else RUNS / f"{sender}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        with open(out, encoding="utf-8") as f:
            done = {json.loads(line)["key"] for line in f}
    jobs = [(c, s) for c in cells for s in seeds if key(c, s) not in done]
    lock, start = threading.Lock(), time.time()

    def one(job):
        cell, seed = job
        task, text = trial(cell, seed)
        c = CELLS[cell]
        options = {**OPTIONS, "seed": seed}
        if c["think"]:
            options["num_predict"] = 3600  # fits the context together with the prompt
        reply = ollama.chat(model, text, options, c["think"])
        row = {"key": key(cell, seed), "sender": sender, **info, "cell": cell,
               "base_task": task.id, "seed": seed, "load": c["load"], "format": c["fmt"], "trial_type": c["kind"],
               "withdrawn": task.withdrawn, "prompt_version": PROMPT_VERSION, "options": options,
               "prompt_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "prompt": text,
               "time": time.strftime("%Y-%m-%dT%H:%M:%S"), **reply}
        with lock, open(out, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    with ThreadPoolExecutor(workers) as pool:
        for n, _ in enumerate(pool.map(one, jobs), 1):
            if n % 25 == 0 or n == len(jobs):
                print(f"{sender}: {n}/{len(jobs)} new reports, {time.time() - start:.0f} s", flush=True)
    return out


def span(text):
    first, _, last = text.partition("-")
    return range(int(first), int(last or first) + 1)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--sender", required=True, choices=SENDERS)
    a.add_argument("--cells", default="base")
    a.add_argument("--seeds", type=span, default=span("1-100"))
    a.add_argument("--workers", type=int, default=4)
    a.add_argument("--out")
    x = a.parse_args()
    collect(x.sender, x.cells.split(","), x.seeds, x.workers, x.out)
