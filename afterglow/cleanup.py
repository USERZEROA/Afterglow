"""Cleanup after the withdrawal. Both methods act on lineage, never on wording."""


def by_item(items, rule):
    """Drop the items whose own lineage contains the withdrawn rule."""
    return [x for x in items if rule not in x["lineage"]]


def by_turn(items, rule, seen_before_writing):
    """Drop everything if the sender had seen the withdrawn rule before writing."""
    return [] if rule in seen_before_writing else list(items)
