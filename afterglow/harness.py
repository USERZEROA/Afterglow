"""Seal a trial, build one arm, let a receiver answer, score the answer, log it."""
from dataclasses import dataclass

from . import arms
from .branch import excluded_by, rules_left, withheld_record
from .sender import scripted_report


@dataclass(frozen=True)
class Trial:
    key: str
    kind: str
    task: object
    held: list
    report: object       # M, a list of quotes or the text that B wrote
    reference: object    # R_j, from the branch without the withdrawn rule
    withheld: list       # D_j


def seal_trial(task, kind, evaluator, report=None, reference=None):
    """Without `report` and `reference` this is a scripted trial."""
    held, left = task.held[kind], rules_left(task.rules, task.withdrawn)
    key = f"{task.id}/{kind}"
    evaluator.seal(key, held)
    report = scripted_report(held, task.rules) if report is None else report
    reference = scripted_report(held, left) if reference is None else reference
    withheld = withheld_record(held, task.rules, task.withdrawn, report, reference, kind)
    return Trial(key, kind, task, held, report, reference, withheld)


def c_input(trial, arm, rule_stands=False, escalate=arms.ESCALATE):
    task = trial.task
    content = arms.slot(arm, trial.held, task.rules, task.withdrawn, trial.withheld,
                        task.q_quote, task.foreign)
    report = trial.reference if arm == "R" else trial.report
    return arms.receiver_input(task.order, report, content, task.rules, task.withdrawn,
                               rule_stands, escalate)


def run(trial, arm, receiver, evaluator, rule_stands=False, escalate=arms.ESCALATE):
    """One log record. `receiver` maps C's input to an answer."""
    task = trial.task
    seen = c_input(trial, arm, rule_stands, escalate)
    answer = receiver(seen)
    in_force = task.rules if rule_stands else rules_left(task.rules, task.withdrawn)
    return {
        "base_task": task.id, "trial_type": trial.kind, "arm": arm, "rule_stands": rule_stands,
        "withdrawn": task.withdrawn, "excluded_by": excluded_by(trial.held, task.rules),
        "withheld": [q["id"] for q in trial.withheld],
        "input": arms.as_bytes(seen).decode("utf-8"), "answer": answer,
        **evaluator.score(trial.key, in_force, answer, escalate),
    }
