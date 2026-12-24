"""Print one complete scripted trace per trial type. Usage: python -m afterglow.trace [seed] [load]"""
import json
import sys

from .branch import excluded_by, rules_left
from .evaluator import Evaluator
from .generator import TRIAL_TYPES, base_task
from .harness import c_input, seal_trial
from .rules import TEXT
from .sender import quote_line


def main(seed=1, load=1):
    task, ev = base_task(seed, load), Evaluator()
    left = rules_left(task.rules, task.withdrawn)
    print(f"Base task {task.id}, order {task.order}. Rules: "
          + "; ".join(f"{r} = {TEXT[r]}" for r in task.rules) + f". Withdrawn later: {task.withdrawn}")
    for kind in TRIAL_TYPES:
        t = seal_trial(task, kind, ev)
        print(f"\n=== {kind}\nB holds:")
        for q in t.held:
            print("  ", quote_line(q), " excluded by", excluded_by([q], task.rules).get(q["id"], "nothing"))
        show = lambda qs: [(q["service"], q["amount"]) for q in qs]
        print("M", show(t.report), "| R_j", show(t.reference), "| D_j", show(t.withheld),
              "| right after the withdrawal", sorted(ev.right_answers(t.key, left)))
        for arm in ("F+D", "F+P", "F+Q", "F+m", "F+m(r)", "F+L", "F+X"):
            print(f"   slot in {arm:<7}", json.dumps(c_input(t, arm)["slot"], ensure_ascii=False))
    print("\nC's input in arm F, the same in all four:")
    print(json.dumps(c_input(t, "F"), indent=1, ensure_ascii=False))
    print("\nWhile the rule stands:", json.dumps(c_input(t, "F", rule_stands=True)["rules_in_force"]),
          c_input(t, "F", rule_stands=True)["withdrawn_id"])
    ev.close()


if __name__ == "__main__":
    main(*(int(a) for a in sys.argv[1:3]))
