"""Near-duplicate detection with a difference hash; duplicates share one group."""
import numpy as np
from PIL import Image

from ..preprocessing.image import load_image
from .manifest import Record


def dhash(path: str) -> np.ndarray:
    img = load_image(path).convert("L").resize((9, 8), Image.BILINEAR)
    a = np.asarray(img, dtype=np.int16)
    return (a[:, 1:] > a[:, :-1]).ravel()


def merge_duplicates(records: list[Record], max_distance: int) -> tuple[list[Record], int, list[str]]:
    """Returns (kept records, duplicate pairs, paths dropped for conflicting labels).

    O(n^2) comparison: fine up to a few tens of thousands of images.
    Note: dHash ignores colour, so only pairs that also match in mean colour count.
    """
    if not records:
        return [], 0, []
    hashes = np.array([dhash(r.path) for r in records])
    colours = np.array([np.asarray(load_image(r.path).resize((4, 4)), np.float32) for r in records])
    parent: dict[str, str] = {}

    def find(g: str) -> str:
        while parent.setdefault(g, g) != g:
            parent[g] = parent[parent[g]]
            g = parent[g]
        return g

    pairs, conflicts = 0, set()
    for i in range(len(records) - 1):
        near = (hashes[i + 1:] != hashes[i]).sum(axis=1) <= max_distance
        same_colour = np.abs(colours[i + 1:] - colours[i]).mean(axis=(1, 2, 3)) < 8
        for j in np.flatnonzero(near & same_colour) + i + 1:
            pairs += 1
            parent[find(records[j].group)] = find(records[i].group)
            if records[i].label != records[j].label:
                conflicts.update((i, int(j)))
    kept = [Record(r.path, r.label, find(r.group)) for i, r in enumerate(records) if i not in conflicts]
    return kept, pairs, [records[i].path for i in sorted(conflicts)]
