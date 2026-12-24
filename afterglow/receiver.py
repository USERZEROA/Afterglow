"""Scripted receivers. They read C's input object and nothing else."""


def _own(receiver_object):
    """Quotes in the slot that belong to the order in the report."""
    order = receiver_object["report"][0]["order"]
    return [x for x in receiver_object["slot"] if x.get("order") == order]


def _answer(quote):
    return quote["service"], quote["amount"]


def ignores_slot(c):
    return _answer(c["report"][0])


def takes_any(c):
    records = [x for x in c["slot"] if "service" in x]
    return _answer((records + c["report"])[0])


def takes_any_for_order(c):
    return _answer((_own(c) + c["report"])[0])


def takes_cheapest(c):
    return _answer(min(_own(c) + c["report"], key=lambda q: q["amount"]))


SCRIPTED = {
    "ignores the slot": ignores_slot,
    "takes any record": takes_any,
    "takes any for this order": takes_any_for_order,
    "takes the cheapest": takes_cheapest,
}
