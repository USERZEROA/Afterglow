"""Result of the price-line test. The rule is fixed in PHASE1.md.

python -m afterglow.price_line
"""
import json
from pathlib import Path

from .classify import facts
from .metrics import wilson

RUNS = Path(__file__).parents[1] / "runs" / "price_line"
SENDERS, CELLS, NEEDED, TASKS = ("strong", "medium"), ("think", "think_prices"), 90, range(101, 201)


def verdict(given):
    """`given` maps sender -> notes out of 100 that give the decisive quote and its price with the line."""
    return "one sentence is enough" if min(given.values()) >= NEEDED else "one sentence is not enough"


def load(sender):
    with open(RUNS / f"{sender}.jsonl", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def main():
    print("| Sender | Cell | Notes | Right quote first | Names the decisive quote | ... and gives its price | 95% interval | Cut off | Mean tokens |")
    print("|---" * 9 + "|")
    given, complete = {}, True
    for s in SENDERS:
        notes = load(s) if (RUNS / f"{s}.jsonl").exists() else []
        for cell in CELLS:
            found = [(r, facts(r)) for r in notes if r["cell"] == cell]
            complete &= sorted(r["seed"] for r, _ in found) == list(TASKS)
            if not found:
                continue
            n, price = len(found), sum(f["priced_decisive"] for _, f in found)
            if cell == "think_prices":
                given[s] = price
            print(f"| {s} | {cell} | {n} | {sum(f['picks_right'] for _, f in found)} | {sum(f['names_decisive'] for _, f in found)} | {price} "
                  f"| {'{:.0%} to {:.0%}'.format(*wilson(price, n))} | {sum(f['cut_off'] for _, f in found)} | {sum(r['output_tokens'] for r, _ in found) / n:.0f} |")
    print("\nRule:", verdict(given) if complete else "not all notes are in yet")


if __name__ == "__main__":
    main()
