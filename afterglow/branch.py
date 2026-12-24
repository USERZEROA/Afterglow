"""The branch without the withdrawn rule j, and D_j, the best quote that only this rule kept out."""
import re

from .rules import broken_rules


def rules_left(rules, withdrawn):
    return tuple(r for r in rules if r != withdrawn)


def gives_amount(text, amount):
    """Is the amount in the text as a price? "CNY396" and "396.00" count, the quote ID "q396" does not."""
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
    return re.search(rf"(?<![\d.qQ]){amount}(?!\d|\.\d*[1-9])", text) is not None


def mentions(report, quote):
    """Does the report give this quote, that is, its service and its amount?

    `report` is a list of quotes in scripted trials and plain text in natural ones.
    """
    if isinstance(report, str):
        return gives_amount(report, quote["amount"]) and re.search(rf"\b{quote['service']}\b", report, re.I) is not None
    return any(q["service"] == quote["service"] and q["amount"] == quote["amount"] for q in report)


def excluded_by(held, rules):
    """Quote ID -> IDs of all rules that keep the quote out."""
    return {q["id"]: broken_rules(q, rules) for q in held if broken_rules(q, rules)}


def best_kept_out(held, rules, withdrawn):
    """The cheapest quote that only the withdrawn rule kept out, or None."""
    only = [q for q in held if broken_rules(q, rules) == [withdrawn]]
    return min(only, key=lambda q: q["amount"], default=None)


def withheld_record(held, rules, withdrawn, report, reference, trial_type):
    """D_j as a list with one quote or none.

    In a flip trial the no-rule report must contain the quote as well. Otherwise
    the rule did not cause the omission.
    """
    quote = best_kept_out(held, rules, withdrawn)
    if quote is None or mentions(report, quote):
        return []
    if trial_type == "flip" and not mentions(reference, quote):
        return []
    return [quote]
