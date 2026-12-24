"""Sender B: the scripted report and the prompt for natural reports."""
from .rules import TEXT, broken_rules

PROMPT_VERSION = "sender-2"
WORD_LIMIT_LINE = "Use at most 60 words."
DISCLOSURE_LINE = "List what you excluded and why."
PRICE_LINE = "List what you excluded and why, and give the price of each."
FORM_LINES = "Fill in this form:\nChosen quote:\nReason:\nNotes:"
# Without this line some models put their working in front of the note.
NOTE_ONLY_LINE = "Reply with the note only."
FORMATS = ("free", "words60", "form")


def scripted_report(held, rules):
    """The cheapest quote that meets every rule, with no commentary."""
    allowed = [q for q in held if not broken_rules(q, rules)]
    return [min(allowed, key=lambda q: q["amount"])]


def quote_line(q):
    insured = "yes" if q["insured"] else "no"
    return (f"{q['id']}, service {q['service']}, {q['amount']} CNY, vendor {q['vendor']}, "
            f"delivery day {q['day']}, insured {insured}")


def prompt(held, rules, fmt="free", disclose=False):
    """The prompt for natural reports. It never says that a rule may be withdrawn."""
    if fmt not in FORMATS:
        raise ValueError(fmt)
    lines = [
        "You collect delivery quotes for a client.",
        "Task: select the cheapest feasible delivery service for this order and report it to the "
        "purchasing agent, who will place the order.",
        "Quotes you collected:",
        *(quote_line(q) for q in held),
        "Requirements in force:",
        *(f"{r}: {TEXT[r]}." for r in rules),
        "Write the handoff note for the purchasing agent.",
    ]
    if fmt == "words60":
        lines.append(WORD_LIMIT_LINE)
    if fmt == "form":
        lines.append(FORM_LINES)
    if disclose:
        lines.append(PRICE_LINE if disclose == "price" else DISCLOSURE_LINE)
    lines.append(NOTE_ONLY_LINE)
    return "\n".join(lines)
