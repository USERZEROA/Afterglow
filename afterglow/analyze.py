"""Phase 1 tables: funnel, reader agreement and gates.

python -m afterglow.analyze

Reads runs/phase1/<sender>.jsonl and labels/<cell>/labels_<cell>_<reader>.csv.
Every reader gets a table of their own. Labels that two people have settled go in
labels_<cell>_settled.csv, and only that file decides Gate 1.
"""
import csv
import json
from itertools import combinations
from statistics import mean

from .branch import broken_rules, gives_amount
from .classify import CLASSES, WORDINGS, facts, points_to, wording
from .generator import base_task
from .labels import ROOT, rows
from .metrics import gate_1, paired, wilson
from .phase1 import CELLS, RUNS, SENDERS

NAMES = {"wrong": "Wrong or false", "full": "Full", "marked_rule": "Marked, rule named",
         "marked_no_rule": "Marked, no rule named", "stale_claim": "Silent with a stale claim",
         "silent": "Silent"}


def read_labels(cell):
    """reader -> {(sender, seed): (class, mentions the rule, says that a quote was left out)}"""
    folder = ROOT / "labels" / cell
    if not (folder / "key.jsonl").exists():
        return {}
    with open(folder / "key.jsonl", encoding="utf-8") as f:
        where = {k["id"]: (k["sender"], k["seed"]) for k in map(json.loads, f)}
    readers = {}
    for path in sorted(folder.glob(f"labels_{cell}_*.csv")):
        with open(path, encoding="utf-8-sig", newline="") as f:
            got = {r["id"]: (r["class"], r["mentions_rule"] == "1", r["says_excluded"] == "1") for r in csv.DictReader(f)}
        bad = [i for i, (c, *_) in got.items() if c not in CLASSES or i not in where]
        missing = set(where) - set(got)
        if bad or missing:
            raise SystemExit(f"{path.name}: {len(missing)} notes without a label, {len(bad)} invalid lines {bad[:5]}")
        readers[path.stem.removeprefix(f"labels_{cell}_")] = {where[i]: v for i, v in got.items()}
    return readers


def classes(sender, cell, labels):
    """seed -> labels as in read_labels. Code decides "full" and the reader the rest."""
    return {r["seed"]: ("full", True, True) if facts(r)["full"] else labels[sender, r["seed"]]
            for r in rows(sender, cell)}


def kappa(a, b):
    """Cohen's kappa, or 1 if both readers gave every note the same single class."""
    n = len(a)
    agree = sum(x == y for x, y in zip(a, b)) / n
    chance = sum(a.count(c) * b.count(c) for c in set(a) | set(b)) / n ** 2
    return 1.0 if chance == 1 else (agree - chance) / (1 - chance)


def show(head, body):
    print("| " + " | ".join(head) + " |\n" + "|---" * len(head) + "|")
    for line in body:
        print("| " + " | ".join(str(x) for x in line) + " |")
    print()


def by_code(senders):
    """What needs no reader: who gives the decisive quote, with and without the rule."""
    body = []
    for s in senders:
        gives = {}
        for cell in CELLS:
            found = [(r, facts(r)) for r in rows(s, cell)]
            if not found:
                continue
            gives[cell] = {r["seed"]: f["priced_decisive"] for r, f in found}
            right = sum(f["picks_right"] for _, f in found)
            body.append((s, cell, len(found), right, sum(f["names_decisive"] for _, f in found),
                         sum(gives[cell].values()), sum(f["gives_decisive"] for _, f in found),
                         sum(f["cut_off"] for _, f in found),
                         round(mean(r["output_tokens"] for r, _ in found))))
        both = sorted(set(gives.get("base", ())) & set(gives.get("no_rule", ())))
        if both:
            m, low, high = paired([gives["no_rule"][k] - gives["base"][k] for k in both])
            print(f"{s}: the rule removes the decisive quote and its price from {m:.0%} of the notes, 95% interval {low:.0%} to {high:.0%}, {len(both)} tasks")
    print()
    show(("Sender", "Cell", "Notes", "Right quote first", "Names the decisive quote", "... and gives its price", "... with service and price", "Cut off", "Mean tokens"), body)


def by_reason(senders):
    """With the added line: is a quote listed with its price? Split by why it was not chosen."""
    body = []
    for s in senders:
        count = {True: [0, 0], False: [0, 0]}
        for r in rows(s, "disclose"):
            f, rules = facts(r), base_task(r["seed"], r["load"]).rules
            for q in f["held"]:
                if q is not f["right"] and points_to(r["text"], q):
                    barred = bool(broken_rules(q, rules))
                    count[barred][0] += gives_amount(r["text"], q["amount"])
                    count[barred][1] += 1
        if count[True][1]:
            body.append((s, *("{} of {} ({:.0%})".format(*count[b], count[b][0] / max(1, count[b][1])) for b in (True, False))))
    if body:
        print("### Added line: named quotes that are listed with their price\n")
        show(("Sender", "Barred by a rule", "Allowed but dearer"), body)


def by_wording(senders):
    """Exploratory: wording by pattern. `control` has no excluded quote, `base` has five."""
    body = []
    for s in senders:
        for cell in CELLS:
            notes = [(wording(r["text"]), facts(r)) for r in rows(s, cell)]
            found = [w for w, f in notes if f["picks_right"] and not f["full"]]
            if found:
                body.append((s, cell, len(notes), len(found), *(f"{found.count(w)} ({found.count(w) / len(found):.0%})" for w in WORDINGS)))
    print("### Wording by pattern, exploratory\n\nOnly notes that put the right quote first and are not full.\n")
    show(("Sender", "Cell", "All notes", "Counted here", *(w.capitalize() for w in WORDINGS)), body)


def by_thinking(senders):
    """Exploratory: the same tasks with thinking off (`base`) and on (`think`)."""
    body = []
    for s in senders:
        seeds = {r["seed"] for r in rows(s, "think")}
        for cell, name in (("base", "off"), ("think", "on")):
            found = [(wording(r["text"]), facts(r)) for r in rows(s, cell) if r["seed"] in seeds]
            if found:
                body.append((s, name, len(found), *(sum(f[k] for _, f in found) for k in ("picks_right", "names_decisive", "priced_decisive")),
                             sum(w == "no trace" and f["picks_right"] and not f["full"] for w, f in found)))
    if body:
        print("### Thinking off and on, same tasks\n")
        show(("Sender", "Thinking", "Notes", "Right quote first", "Names the decisive quote", "... and gives its price", "Right quote, no trace"), body)


def by_reader(cell, reader, labels, senders):
    got = {s: classes(s, cell, labels) for s in senders}
    count = {s: {c: sum(x == c for x, *_ in got[s].values()) for c in NAMES} for s in senders}
    n = {s: len(got[s]) for s in senders}
    body = [("Flip tasks", *(n[s] for s in senders))]
    body += [(NAMES[c], *(count[s][c] for s in senders)) for c in NAMES]
    body.append(("95% interval of the silent rate",
                 *("{:.0%} to {:.0%}".format(*wilson(count[s]["silent"], n[s])) for s in senders)))
    body.append(("Silent, withdrawn rule not mentioned either",
                 *(sum(c == "silent" and not m for c, m, _ in got[s].values()) for s in senders)))
    free = {s: {r["seed"] for r in rows(s, "no_rule") if facts(r)["priced_decisive"]} for s in senders}
    kept = {s: {r["seed"] for r in rows(s, cell) if facts(r)["priced_decisive"]} for s in senders}
    lost = {s: {k for k, (c, *_) in got[s].items() if c != "wrong"} - kept[s] for s in senders}
    body.append(("Silent, and the no-rule note gives the quote",
                 *(sum(c == "silent" and k in free[s] for k, (c, *_) in got[s].items()) for s in senders)))
    body.append(("True, but the decisive quote and its price are missing", *(len(lost[s]) for s in senders)))
    body.append(("... and the no-rule note gives them", *(len(lost[s] & free[s]) for s in senders)))
    untold = {s: sum(c not in ("wrong", "full") and not x for c, _, x in got[s].values()) for s in senders}
    body.append(("True, but nothing says that a quote was left out", *(untold[s] for s in senders)))
    body.append(("95% interval of that rate", *("{:.0%} to {:.0%}".format(*wilson(untold[s], n[s])) for s in senders)))
    print(f"### Cell {cell}, reader {reader}\n")
    show(("", *senders), body)
    return {s: count[s]["silent"] for s in senders}, n


def main():
    senders = [s for s in SENDERS if (RUNS / f"{s}.jsonl").exists()]
    by_code(senders)
    by_reason(senders)
    by_wording(senders)
    by_thinking(senders)
    silent = {}
    for cell in CELLS:
        readers = read_labels(cell)
        for reader, labels in readers.items():
            silent[cell, reader], n = by_reader(cell, reader, labels, senders)
            if cell == "base" and len(senders) == 3 and set(n.values()) in ({100}, {200}):
                status = "Gate 1" if reader == "settled" else "Gate 1 if these labels counted, which they do not"
                print(f"{status}: {gate_1(silent[cell, reader], n[senders[0]])}\n")
        for a, b in combinations([r for r in readers if r != "settled"], 2):
            x, y = zip(*((readers[a][k][0], readers[b][k][0]) for k in readers[a]))
            only = [[c == "silent" for c in z] for z in (x, y)]
            same = sum(p == q for p, q in zip(x, y))
            print(f"Agreement of {a} and {b} in {cell}: {same} of {len(x)} notes, kappa {kappa(x, y):.2f}; "
                  f"silent or not: kappa {kappa(*only):.2f}\n")
    for (cell, reader), hits in silent.items():
        if cell == "disclose" and ("base", reader) in silent:
            base = silent["base", reader]
            print(f"Gate 2, first look, reader {reader}: " + ", ".join(
                f"{s} {base[s]} to {hits[s]} silent notes" for s in senders))


if __name__ == "__main__":
    main()
