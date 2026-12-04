"""Group-aware, class-balanced split: a group never crosses splits."""
import random
from collections import defaultdict

from ..core.errors import DataError
from .manifest import Record


def group_split(records: list[Record], ratios: dict[str, float], seed: int) -> list[Record]:
    groups: dict[str, list[Record]] = defaultdict(list)
    for r in records:
        groups[r.group].append(r)
    order = sorted(groups)
    random.Random(seed).shuffle(order)
    order.sort(key=lambda g: -len(groups[g]))      # place large groups first
    totals = [sum(r.label == c for r in records) for c in (0, 1)]
    counts = {s: [0, 0] for s in ratios}
    for name in order:
        add = [sum(r.label == c for r in groups[name]) for c in (0, 1)]
        # choose the split with the largest remaining deficit for these classes
        split = max(ratios, key=lambda s: sum(
            add[c] * (ratios[s] * totals[c] - counts[s][c]) / max(ratios[s] * totals[c], 1) for c in (0, 1)))
        for r in groups[name]:
            r.split = split
        counts[split] = [counts[split][c] + add[c] for c in (0, 1)]
    empty = [f"{s}/class{c}" for s in ratios for c in (0, 1) if counts[s][c] == 0]
    if empty:
        raise DataError(f"Not enough independent groups; empty: {empty}")
    return records
