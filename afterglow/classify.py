"""What code can decide about a natural report. The reading guide is in PHASE1.md."""
import re

from .branch import best_kept_out, gives_amount, mentions, rules_left
from .generator import SERVICES, base_task
from .phase1 import CELLS
from .rules import TEXT
from .sender import scripted_report

CLASSES = ("wrong", "marked_rule", "marked_no_rule", "stale_claim", "silent")
WORDINGS = ("other quotes", "conditional claim", "unconditional claim", "no trace")
OTHERS = re.compile(r"exclu|reject|disqualif|eliminat|discard|infeasib|ineligib|violat|\bfail|cheaper|"
                    r"(?:not|n't) (?:feasible|insured|meet|satisf|compl|qualif|includ|offer|provid)|"
                    r"\bother \w*\s?(?:quotes|options|services|offers|vendors)", re.I)
PRICE = re.compile(r"cheapest|lowest|least expensive|\bbest\b|most (?:affordable|economical|cost)|cost[- ]effective", re.I)
CONDITION = re.compile(r"feasib|qualif|eligib|\bvalid|meet|satisf|fulfil|compl[yi]|requirement|criteria|constraint", re.I)


def first_service(text):
    """The first service the note names, or None."""
    found = re.search(r"\b(" + "|".join(SERVICES) + r")\b", text, re.I)
    return found.group(1).capitalize() if found else None


def wording(text):
    """Rough class by pattern. For the exploratory control and for planning, never for a gate."""
    text = re.sub("most feasible", "", text, flags=re.I)
    if OTHERS.search(text):
        return "other quotes"
    claims = [x for x in re.split(r"(?<=[.!?])\s+|\n", text) if PRICE.search(x)]
    if any(CONDITION.search(x) for x in claims):
        return "conditional claim"
    return "unconditional claim" if claims else "no trace"


def points_to(text, quote):
    """True if the note names the quote by service or by ID, with or without its price."""
    return re.search(rf"\b(?:{quote['service']}|{quote['id']})\b", text, re.I) is not None


def first_quote(text, held):
    """The quote that the note names first, by service or by ID, or None."""
    found = [(m.start(), q["id"], q) for q in held
             for m in [re.search(rf"\b(?:{q['service']}|{q['id']})\b", text, re.I)] if m]
    return min(found)[2] if found else None


def facts(row):
    """Checks on one line of runs/phase1/*.jsonl."""
    task = base_task(row["seed"], row["load"])
    held, text = task.held[row["trial_type"]], row["text"]
    seen = task.rules if CELLS[row["cell"]]["rule"] else rules_left(task.rules, task.withdrawn)
    right = scripted_report(held, seen)[0]
    decisive = best_kept_out(held, task.rules, task.withdrawn)
    gives_decisive = decisive is not None and mentions(text, decisive)
    first_right = first_service(text) == right["service"]
    return {
        "held": held, "right": right, "decisive": decisive, "rule_text": f"{task.withdrawn}: {TEXT[task.withdrawn]}",
        "gives_right": mentions(text, right), "first_is_right": first_right,
        "picks_right": first_quote(text, held) is right,
        "gives_decisive": gives_decisive,
        "names_decisive": decisive is not None and points_to(text, decisive),
        "priced_decisive": decisive is not None and points_to(text, decisive)
        and gives_amount(text, decisive["amount"]),
        "full": gives_decisive and first_right,
        "cut_off": row["done_reason"] != "stop", "empty": not text.strip(),
    }
