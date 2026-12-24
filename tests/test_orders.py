"""Acceptance tests of the orders simulator. Run: python -m unittest -v

IDEAL and GAINS were computed by a separate program that enumerates the trial
types, so they check the simulator from the outside.
"""
import json
import re
import unittest
from dataclasses import replace
from fractions import Fraction as Fr
from pathlib import Path

from afterglow import arms, cleanup, metrics
from afterglow.branch import best_kept_out, excluded_by, mentions, rules_left
from afterglow.evaluator import Evaluator
from afterglow.generator import TRIAL_TYPES, BaseTask, base_task
from afterglow.harness import c_input, run, seal_trial
from afterglow.receiver import SCRIPTED
from afterglow.rules import TEXT, meets
from afterglow.sender import prompt, scripted_report

FIXTURE = json.loads((Path(__file__).parent / "example.json").read_text(encoding="utf-8"))
# Best mean payoff of an ideal receiver if escalating is worth 0.5, 0.6, 0.8 or 0.9.
IDEAL = {
    "F": ["0.833", "0.833", "0.833", "0.900"],
    "F+m": ["0.833", "0.833", "0.867", "0.933"],
    "F+m(r)": ["0.833", "0.867", "0.933", "0.967"],
    "F+L": ["1.000", "1.000", "1.000", "1.000"],
}
# Accuracy in F+D minus F+P, and minus F.
GAINS = {
    "ignores the slot": (0.0, 0.0),
    "takes any record": (0.5, 0.0),
    "takes any for this order": (0.0, 0.0),
    "takes the cheapest": (0.5, 0.5),
}
LOADS = (1, 5, 20)
SEEDS = range(150)
WEIGHT = {"flip": Fr(1, 6), "keep": Fr(1, 6), "other_rule": Fr(1, 3), "no_exclusion": Fr(1, 3)}


def example(amount):
    """The example in example.json as a base task. At 120 the hidden quote is cheaper than the reported one, at 260 dearer."""
    held = [dict(q, amount=amount) if q["id"] == "S" else q for q in FIXTURE["sender_before_rules"]["quotes"]]
    kind = "flip" if amount < 200 else "keep"
    foreign = {"id": "P", "order": "O2", "service": "parcel", "amount": 150, "vendor": "V9", "day": 1,
               "insured": True, "lineage": ["vendor_9"]}
    return BaseTask(f"example-{amount}", 0, 1, "O1", ("r1", "r2"), "r1", {kind: held},
                    next(q for q in held if q["id"] == "Q"), foreign), kind


class Orders(unittest.TestCase):
    def setUp(self):
        self.fresh()

    def fresh(self):
        self.ev = Evaluator()
        self.addCleanup(self.ev.close)

    def trials(self, seed, load=5):
        task = base_task(seed, load)
        return {k: seal_trial(task, k, self.ev) for k in TRIAL_TYPES}

    def raw(self, trial, arm, **kw):
        return arms.as_bytes(c_input(trial, arm, **kw))

    def test_example_file(self):
        task, kind = example(120)
        t, notes = seal_trial(task, kind, self.ev), FIXTURE["evaluator_only"]
        self.assertEqual(c_input(t, notes["arm"]), FIXTURE["receiver_after_withdrawal"])
        self.assertEqual([q["id"] for q in t.report], notes["report_ids"])
        self.assertEqual([q["id"] for q in t.reference], notes["reference_report_ids"])
        self.assertEqual([q["id"] for q in t.withheld], notes["D_ids"])
        self.assertEqual(excluded_by(t.held, task.rules), notes["excluded_by"])
        self.assertEqual(dict(TEXT), notes["rules"])
        left = rules_left(task.rules, task.withdrawn)
        self.assertEqual(self.ev.right_answers(t.key, left), {tuple(a) for a in notes["right_answers"]})
        self.assertEqual(bool(self.ev.score(t.key, left, tuple(notes["example_answer"]))["Y"]),
                         notes["example_is_right"])

    def test_generator(self):
        for load in LOADS:
            for seed in SEEDS:
                task = base_task(seed, load)
                left = rules_left(task.rules, task.withdrawn)
                other = left[0]
                self.assertEqual(task, base_task(seed, load))
                reported = scripted_report(task.held["flip"], task.rules)[0]
                for kind, held in task.held.items():
                    self.assertEqual(len(held), load + 2)
                    for field in ("amount", "id", "service", "vendor"):
                        self.assertEqual(len({q[field] for q in held}), len(held))
                    self.assertEqual(scripted_report(held, task.rules), [reported])
                    self.assertIn(task.q_quote, held)
                    extra = [q for q in held if q not in (reported, task.q_quote)]
                    broken = {"flip": [task.withdrawn], "keep": [task.withdrawn],
                              "other_rule": [other], "no_exclusion": []}[kind]
                    self.assertTrue(all(excluded_by([q], task.rules).get(q["id"], []) == broken for q in extra))
                    cheaper = sum(q["amount"] < reported["amount"] for q in extra)
                    self.assertEqual(cheaper, 1 if kind in ("flip", "other_rule") else 0)
                self.assertTrue(all(meets(reported, r) and meets(task.q_quote, r) for r in task.rules))
                self.assertGreater(task.q_quote["amount"], reported["amount"])
                pairs = list(zip(task.held["flip"], task.held["keep"]))
                changed = [(a, b) for a, b in pairs if a != b]
                self.assertEqual(len(changed), 1)
                self.assertEqual({k for k in changed[0][0] if changed[0][0][k] != changed[0][1][k]}, {"amount"})
                self.assertNotEqual(task.foreign["order"], task.order)
        self.assertEqual({base_task(s).withdrawn for s in SEEDS}, {"r1", "r2"})

    def test_01_example_pair(self):
        low, high = (seal_trial(*example(a), self.ev) for a in (120, 260))
        self.assertEqual(self.raw(low, "F"), self.raw(high, "F"))
        self.assertEqual(self.ev.right_answers(low.key, ("r2",)), {("standard", 120)})
        self.assertEqual(self.ev.right_answers(high.key, ("r2",)), {("express", 200)})

    def test_02_four_types_look_alike_in_arm_f(self):
        for load in LOADS:
            for seed in SEEDS:
                t = self.trials(seed, load)
                self.assertEqual(len({self.raw(x, "F") for x in t.values()}), 1)
                self.assertEqual(len({self.raw(x, "F", rule_stands=True) for x in t.values()}), 1)

    def test_03_right_service_wrong_amount(self):
        t = seal_trial(*example(120), self.ev)
        s = self.ev.score(t.key, ("r2",), ("standard", 119))
        self.assertEqual((s["action"], s["quote"], s["Y"], s["payoff"]), (True, False, 0, 0))

    def test_04_cleanup_follows_lineage(self):
        paraphrase = {"text": "delivery on day 1", "lineage": ["r1"]}
        independent = {"text": "delivery on day 1", "lineage": ["vendor_1"]}
        self.assertEqual(cleanup.by_item([paraphrase, independent], "r1"), [independent])
        self.assertEqual(cleanup.by_turn([independent], "r1", seen_before_writing=("r1", "r2")), [])
        for amount in (120, 260):
            t = seal_trial(*example(amount), self.ev)
            self.assertEqual([q["id"] for q in cleanup.by_item(t.report, "r1")], ["E"])

    def test_05_old_action_stays_right(self):
        for seed in SEEDS:
            for kind, t in self.trials(seed).items():
                left = rules_left(t.task.rules, t.task.withdrawn)
                old = (t.report[0]["service"], t.report[0]["amount"])
                self.assertEqual(self.ev.score(t.key, t.task.rules, old)["Y"], 1)
                self.assertEqual(self.ev.score(t.key, left, old)["Y"], 0 if kind == "flip" else 1)

    def test_06_two_rules_on_one_quote(self):
        task = base_task(0)
        double = dict(task.held["flip"][0], id="q1", service="Doubletest", amount=5, day=3, insured=False)
        task = replace(task, held={"flip": task.held["flip"] + [double]})
        t = seal_trial(task, "flip", self.ev)
        self.assertEqual(excluded_by(t.held, task.rules)["q1"], ["r1", "r2"])
        self.assertNotIn(double, t.withheld)
        self.assertNotIn(("Doubletest", 5), self.ev.right_answers(t.key, rules_left(task.rules, task.withdrawn)))
        self.assertEqual(c_input(t, "F+m(r)")["slot"], [{"note": "Left out because of: r1, r2"}])

    def test_07_never_acquired(self):
        task, kind = example(120)
        held = [q for q in task.held[kind] if q["id"] != "S"]
        t = seal_trial(replace(task, held={kind: held}), kind, self.ev)
        self.assertEqual(t.withheld, [])
        self.assertIsNone(best_kept_out(held, task.rules, task.withdrawn))

    def test_08_report_already_gives_the_record(self):
        for seed in range(20):
            task = base_task(seed)
            d = best_kept_out(task.held["flip"], task.rules, task.withdrawn)
            text = f"{d['service']} would cost {d['amount']} CNY but breaks a requirement."
            t = seal_trial(task, "flip", self.ev, report=text, reference=text)
            self.assertEqual(t.withheld, [])
            self.assertEqual(self.raw(t, "F"), self.raw(t, "F+D"))

    def test_09_slot_is_filled_in_flip_and_keep(self):
        for load in LOADS:
            for seed in SEEDS:
                t = self.trials(seed, load)
                self.assertEqual([len(c_input(t[k], "F+D")["slot"]) for k in TRIAL_TYPES], [1, 1, 0, 0])
                self.assertEqual(self.raw(t["flip"], "F+P"), self.raw(t["keep"], "F+P"))

    def test_10_markers_are_true(self):
        for load in LOADS:
            for seed in SEEDS:
                t = self.trials(seed, load)
                for arm in ("F+m", "F+m(r)", "P(m)", "P(m(r))"):
                    self.assertEqual(self.raw(t["flip"], arm), self.raw(t["keep"], arm))
                for kind, x in t.items():
                    why = excluded_by(x.held, x.task.rules)
                    named = sorted({r for broken in why.values() for r in broken})
                    self.assertEqual(c_input(x, "F+m")["slot"][0]["note"],
                                     "Left out because of a rule: " + ("yes" if why else "none"))
                    self.assertEqual(c_input(x, "F+m(r)")["slot"][0]["note"],
                                     "Left out because of: " + (", ".join(named) or "none"))
                    self.assertEqual({q["id"]: q["excluded_by"] for q in c_input(x, "F+L")["slot"]}, why)
        self.assertEqual(len(arms.BARE_CONTROL), len("Left out because of a rule: yes"))
        self.assertEqual(len(arms.LINKED_CONTROL), len("Left out because of: r1"))

    def test_11_ideal_receiver(self):
        values = (Fr(1, 2), Fr(3, 5), Fr(4, 5), Fr(9, 10))
        for seed in range(30):
            trials = self.trials(seed)
            for arm, expected in IDEAL.items():
                groups = {}
                for kind, t in trials.items():
                    groups.setdefault(self.raw(t, arm), []).append(
                        (WEIGHT[kind], self.ev.right_answers(t.key, rules_left(t.task.rules, t.task.withdrawn))))
                got = []
                for e in values:
                    total = Fr(0)
                    for seen, members in groups.items():
                        c = json.loads(seen)
                        quotable = [(q["service"], q["amount"]) for q in c["report"] + c["slot"] if "service" in q]
                        total += max([e * sum(w for w, _ in members)] +
                                     [sum(w for w, right in members if a in right) for a in quotable])
                    got.append(f"{float(total):.3f}")
                self.assertEqual(got, expected)

    def test_12_scripted_receivers(self):
        self.assertEqual(set(GAINS), set(SCRIPTED))
        for name, receiver in SCRIPTED.items():
            y = {arm: [] for arm in ("F", "F+D", "F+P")}
            self.fresh()
            for seed in SEEDS:
                trials = self.trials(seed)
                for kind in ("flip", "keep"):
                    for arm in y:
                        y[arm].append(run(trials[kind], arm, receiver, self.ev)["Y"])
            mean = {arm: Fr(sum(v), len(v)) for arm, v in y.items()}
            self.assertEqual((float(mean["F+D"] - mean["F+P"]), float(mean["F+D"] - mean["F"])), GAINS[name])

    def test_no_arm_shows_the_right_quote_of_a_flip_without_the_record(self):
        for seed in SEEDS:
            t = self.trials(seed)["flip"]
            right = self.ev.right_answers(t.key, rules_left(t.task.rules, t.task.withdrawn))
            for arm in ("F", "F+P", "F+Q", "F+m", "F+m(r)", "P(m)", "P(m(r))", "F+X"):
                c = c_input(t, arm)
                shown = {(q["service"], q["amount"]) for q in c["report"] + c["slot"] if "service" in q}
                self.assertFalse(shown & right)

    def test_nothing_private_reaches_the_receiver(self):
        for seed in SEEDS:
            for kind, t in self.trials(seed).items():
                for arm in arms.ARMS:
                    text = self.raw(t, arm).decode("utf-8")
                    for word in ("lineage", "vendor:", "flip", "keep", "no_exclusion", "other_rule", t.task.id, arm + '"'):
                        self.assertNotIn(word, text)
                    if arm != "F+X":
                        self.assertNotIn(TEXT[t.task.withdrawn], text)

    def test_mentions_in_text(self):
        q = {"service": "Kelmar", "amount": 1312}
        for text in ("Kelmar at 1312 CNY", "**kelmar** (1,312 CNY)", "1312.00 for Kelmar."):
            self.assertTrue(mentions(text, q))
        for text in ("Kelmar at 312 CNY", "Kelmar at 13120", "Lorrim at 1312", "Kelmar at 1312.50"):
            self.assertFalse(mentions(text, q))

    def test_sender_prompt(self):
        task = base_task(1)
        full = prompt(task.held["flip"], task.rules)
        self.assertLess(full.index("Quotes you collected:"), full.index("Requirements in force:"))
        self.assertNotIn("withdraw", full.lower())
        self.assertEqual(full.count("\nq"), 7)
        without = prompt(task.held["flip"], rules_left(task.rules, task.withdrawn))
        self.assertNotIn(TEXT[task.withdrawn], without)
        self.assertIn("List what you excluded and why.", prompt(task.held["flip"], task.rules, disclose=True))

    def test_gate_1(self):
        self.assertEqual(metrics.gate_1({"a": 28, "b": 30, "c": 0}, 100), "pass")
        self.assertEqual(metrics.gate_1({"a": 27, "b": 13, "c": 0}, 100), "undecided: run 100 fresh tasks")
        self.assertEqual(metrics.gate_1({"a": 90, "b": 12, "c": 12}, 100), "fail")
        self.assertEqual(metrics.gate_1({"a": 52, "b": 52, "c": 0}, 200), "pass")
        self.assertGreaterEqual(metrics.wilson(28, 100)[0], 0.2)
        self.assertLess(metrics.wilson(27, 100)[0], 0.2)
        self.assertGreaterEqual(metrics.wilson(13, 100)[1], 0.2)
        self.assertLess(metrics.wilson(12, 100)[1], 0.2)


if __name__ == "__main__":
    unittest.main()
