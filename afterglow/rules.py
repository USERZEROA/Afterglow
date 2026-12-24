"""The rules of the orders domain.

`meets` serves the sender side. The evaluator uses `SQL`, so that the two sides
do not share the code that decides what is feasible.
"""

TEXT = {"r1": "Delivery on day 1", "r2": "Insurance included"}
SQL = {"r1": "day = 1", "r2": "insured = 1"}


def meets(quote, rule):
    if rule == "r1":
        return quote["day"] == 1
    if rule == "r2":
        return quote["insured"]
    raise KeyError(rule)


def broken_rules(quote, rules):
    """IDs of the rules in `rules` that keep this quote out."""
    return [r for r in rules if not meets(quote, r)]
