"""Blind reading sheets for the notes that code does not mark as full.

python -m afterglow.labels --cell base

Writes labels/<cell>/items.jsonl (what a reader sees), label.html (the same notes
as a page that works offline) and key.jsonl (which sender wrote which note).
Readers must not open key.jsonl.
"""
import argparse
import json
import random
from pathlib import Path

from .classify import facts
from .phase1 import RUNS, SENDERS

ROOT = Path(__file__).parents[1]


def rows(sender, cell):
    with open(RUNS / f"{sender}.jsonl", encoding="utf-8") as f:
        return sorted((r for r in map(json.loads, f) if r["cell"] == cell), key=lambda r: r["seed"])


def quote(q):
    return f"{q['id']}, {q['service']}, {q['amount']} CNY, vendor {q['vendor']}, day {q['day']}, insured {'yes' if q['insured'] else 'no'}"


def build(cell, senders=SENDERS, seeds=None, seed=20261223):
    notes = [r for s in senders for r in rows(s, cell) if seeds is None or r["seed"] in seeds]
    notes = [(r, facts(r)) for r in notes]
    to_read = [(r, f) for r, f in notes if not f["full"]]
    rng = random.Random(seed)
    rng.shuffle(to_read)
    ids = rng.sample(range(1000, 10000), len(to_read))
    items = [{"id": f"n{i}", "note": r["text"], "withdrawn_rule": f["rule_text"],
              "right_quote": quote(f["right"]), "decisive_quote": quote(f["decisive"]),
              "all_quotes": [quote(q) for q in f["held"]]}
             for i, (r, f) in zip(ids, to_read)]
    keys = [{"id": f"n{i}", "sender": r["sender"], "key": r["key"], "seed": r["seed"]}
            for i, (r, _) in zip(ids, to_read)]
    return items, keys, len(notes)


def write(cell, **kw):
    items, keys, total = build(cell, **kw)
    out = ROOT / "labels" / cell
    out.mkdir(parents=True, exist_ok=True)
    for name, data in (("items.jsonl", items), ("key.jsonl", keys)):
        (out / name).write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in data),
                                encoding="utf-8", newline="\n")
    page = (Path(__file__).parent / "label_page.html").read_text(encoding="utf-8")
    data = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
    (out / "label.html").write_text(page.replace("/*ITEMS*/[]", data).replace("CELL_NAME", cell),
                                    encoding="utf-8", newline="\n")
    print(f"{cell}: {total} notes, {len(items)} to read, written to labels/{cell}")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--cell", default="base")
    write(a.parse_args().cell)
