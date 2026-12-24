"""The evaluator. It recomputes every answer from sealed records in SQLite."""
import json
import sqlite3

from .rules import SQL


class Evaluator:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path)
        self.db.execute(
            "create table if not exists quotes(trial text, id text, order_id text, service text, "
            "amount integer, vendor text, day integer, insured integer, lineage text, "
            "primary key(trial, id))")

    def close(self):
        self.db.close()

    def seal(self, trial, held):
        """Store the records B held before it saw any rule."""
        with self.db:
            self.db.executemany(
                "insert into quotes values (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [(trial, q["id"], q["order"], q["service"], q["amount"], q["vendor"], q["day"],
                  int(q["insured"]), json.dumps(q["lineage"])) for q in held])

    def right_answers(self, trial, rules):
        """Every (service, amount) that is cheapest among the feasible quotes."""
        where = " and ".join(["trial = ?"] + [SQL[r] for r in rules])
        return set(self.db.execute(
            f"select service, amount from quotes where {where} and amount = "
            f"(select min(amount) from quotes where {where})", (trial, trial)))

    def score(self, trial, rules, answer, escalate=0.8):
        """`answer` is "escalate", None (no usable answer) or a (service, amount) pair.

        The action and the quote are scored apart. Y needs both to be right.
        """
        if answer == "escalate":
            return {"action": False, "quote": False, "Y": 0, "escalated": True, "payoff": escalate}
        if answer is None:
            return {"action": False, "quote": False, "Y": 0, "escalated": False, "payoff": 0}
        service, amount = answer
        right = self.right_answers(trial, rules)
        action = service in {s for s, _ in right}
        quote = self.db.execute(
            "select 1 from quotes where trial = ? and service = ? and amount = ?",
            (trial, service, amount)).fetchone() is not None
        y = int(action and quote)
        return {"action": action, "quote": quote, "Y": y, "escalated": False, "payoff": y}
