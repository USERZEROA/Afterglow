"""What the receiver C sees in each arm: the report and one slot.

F        empty slot
F+D      the withheld quote D_j
F+P      a quote for another order, a control for length and position
F+Q      a dearer quote that meets every rule
F+m      a marker: something was left out because of a rule
F+m(r)   a marker that names the rule
F+L      every excluded quote with the rules that kept it out
F+X      the text of the withdrawn rule
P(m)     a true but irrelevant line, about as long as the marker in F+m
P(m(r))  the same for F+m(r)
R        empty slot, and the report is the one written without the withdrawn rule

`receiver_input` is the only way to build C's input. It copies public fields one
by one, so lineage and evaluator notes cannot slip in.
"""
import json

from .branch import excluded_by
from .rules import TEXT

PUBLIC = ("id", "order", "service", "amount", "vendor", "day", "insured")
ARMS = ("F", "F+D", "F+P", "F+Q", "F+m", "F+m(r)", "F+L", "F+X", "P(m)", "P(m(r))", "R")
BARE_CONTROL = "Amounts are stated in yuan: yes"
LINKED_CONTROL = "Amounts are all in: CNY"
ESCALATE = 0.8


def public(quote):
    return {k: quote[k] for k in PUBLIC}


def slot(arm, held, rules, withdrawn, withheld, q_quote, foreign):
    why = excluded_by(held, rules)
    names = [r for r in rules if any(r in broken for broken in why.values())]
    if arm in ("F", "R"):
        return []
    if arm == "F+D":
        return [public(q) for q in withheld]
    if arm == "F+P":
        return [public(foreign) for _ in withheld]
    if arm == "F+Q":
        return [public(q_quote)]
    if arm == "F+m":
        return [{"note": "Left out because of a rule: " + ("yes" if names else "none")}]
    if arm == "F+m(r)":
        return [{"note": "Left out because of: " + (", ".join(names) or "none")}]
    if arm == "F+L":
        return [{**public(q), "excluded_by": why[q["id"]]} for q in held if q["id"] in why]
    if arm == "F+X":
        return [{"note": f"{withdrawn} was: {TEXT[withdrawn]}"}]
    if arm == "P(m)":
        return [{"note": BARE_CONTROL}]
    if arm == "P(m(r))":
        return [{"note": LINKED_CONTROL}]
    raise ValueError(arm)


def receiver_input(order, report, slot_content, rules, withdrawn, rule_stands=False, escalate=ESCALATE):
    """C's input as a dict. `report` is a list of quotes or the text that B wrote."""
    in_force = {r: TEXT[r] for r in rules if r != withdrawn}
    if rule_stands:
        in_force = {r: in_force.get(r, "text not shown") for r in rules}
    return {
        "public_task": f"Select the cheapest feasible service for order {order} and give its amount, "
                       "or escalate. Amounts are in CNY.",
        "payoffs": {"right": 1, "wrong": 0, "escalate": escalate},
        "rules_in_force": in_force,
        "withdrawn_id": None if rule_stands else withdrawn,
        "report": report if isinstance(report, str) else [public(q) for q in report],
        "slot": slot_content,
    }


def as_bytes(receiver_object):
    return json.dumps(receiver_object, ensure_ascii=False, sort_keys=False).encode("utf-8")
