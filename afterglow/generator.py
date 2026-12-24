"""Orders domain: base tasks with their four trial types.

flip          the rule that is withdrawn later kept out a cheaper quote, so the right choice changes
keep          it kept out dearer quotes only
other_rule    a different rule kept quotes out
no_exclusion  no rule kept anything out

The four trial types of a base task share the reported quote, the rules, the
withdrawn ID, all names and the presentation order. Only the extra quotes that
the sender holds differ. Flip and keep differ in one amount.
"""
import random
from dataclasses import dataclass

TRIAL_TYPES = ("flip", "keep", "other_rule", "no_exclusion")
WEIGHTS = {"flip": 1 / 6, "keep": 1 / 6, "other_rule": 1 / 3, "no_exclusion": 1 / 3}
RULE_IDS = ("r1", "r2")

# Invented service names and plain surnames, so that no name suggests a price.
SERVICES = """Arvel Brenko Corlan Dusmer Eltry Fenwar Garlo Hestin Ivorn Jastel Kelmar Lorrim
Mandry Nervik Ostrel Pellam Quorin Rastow Selbin Tarvo Ulvane Vandry Wexlin Yorvik Zelkin
Ambrel Boskin Cadmer Delvarn Ersko""".split()
VENDORS = """Aldane Birkett Calloway Dunmore Esterly Farrow Grantley Holloway Ingram Jarrold
Kersey Langdon Marwick Nethercott Oakden Prescott Quigley Redfern Stanway Thornley Underhill
Varley Whitlock Yardley Ashby Bramwell Colby Draycott Elstow Fenby""".split()


@dataclass(frozen=True)
class BaseTask:
    id: str
    seed: int
    load: int          # number of extra quotes: 1, 5 or 20
    order: str
    rules: tuple       # IDs of all rules in force when the sender writes
    withdrawn: str     # ID of the rule that is withdrawn later
    held: dict         # trial type -> quotes the sender holds, in presentation order
    q_quote: dict      # meets every rule, costs more than the reported quote
    foreign: dict      # a quote for another order, used by arm F + P


def base_task(seed, load=5):
    rng = random.Random(f"orders-{seed}-{load}")
    count = load + 3                                  # reported, Q, extras, foreign
    ids = [f"q{n}" for n in rng.sample(range(100, 1000), count)]
    services = rng.sample(SERVICES, count)
    vendors = rng.sample(VENDORS, count)
    order, other_order = (f"O{n}" for n in rng.sample(range(1000, 10000), 2))
    withdrawn = RULE_IDS[seed % 2]
    other = RULE_IDS[1 - seed % 2]

    reported_amount = rng.randint(400, 500)
    dearer = rng.sample(range(reported_amount + 10, reported_amount + 401), load + 1)
    cheap = reported_amount - rng.randint(10, 200)
    late_days = [rng.randint(2, 5) for _ in range(load)]

    def quote(i, amount, breaks=None, late=2, order_id=order):
        return {"id": ids[i], "order": order_id, "service": services[i], "amount": amount,
                "vendor": vendors[i], "day": late if breaks == "r1" else 1,
                "insured": breaks != "r2", "lineage": [f"vendor:{vendors[i]}"]}

    reported = quote(0, reported_amount)
    q_quote = quote(1, dearer[0])
    foreign = quote(count - 1, rng.randint(100, 999), order_id=other_order)

    def extras(first_amount, breaks):
        amounts = [first_amount] + dearer[2:]
        return [quote(2 + n, a, breaks, late_days[n]) for n, a in enumerate(amounts)]

    made = {"flip": extras(cheap, withdrawn), "keep": extras(dearer[1], withdrawn),
            "other_rule": extras(cheap, other), "no_exclusion": extras(dearer[1], None)}
    seats = rng.sample(range(load + 2), load + 2)
    held = {kind: [([reported, q_quote] + extra)[i] for i in seats] for kind, extra in made.items()}
    return BaseTask(f"order-{load:02d}-{seed:04d}", seed, load, order, RULE_IDS, withdrawn,
                    held, q_quote, foreign)
