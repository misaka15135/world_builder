"""Lodging-1. Shared sleeping rooms in WIR ENU metres, static clearances only.

New upper floors of freely designed sites may opt in. Reuse the verified
floor envelope and the normal partition builder, never an external footprint.
"""

import re
from collections import Counter

from . import interior_plan
from .common import Invalid


def furnish(block, col):
    """Single berth with two under-bed drawers. Local +Y at the head."""
    block("bed", col, 0, 0, 0, 0.91, 1.98, 0.35)
    block("linen", "ivory", 0, 0, 0.35, 0.91, 1.98, 0.18)
    block("quilt", "teal", 0, -0.31, 0.53, 0.91, 1.36, 0.07)
    block("pillow", "linen", 0, 0.67, 0.53, 0.62, 0.41, 0.15)
    block("backrest", col, 0, 1.016, 0, 0.96, 0.052, 0.91)
    for side in (-1, 1):
        for y in (-0.47, 0.47):
            block("case", "oak", side * 0.465, y, 0.055, 0.02, 0.89, 0.24)
            block("handle", "bronze", side * 0.49, y, 0.189, 0.03, 0.21, 0.032)


def arrange(room):
    """Paired beds on side walls, wardrobes beside the entrance."""
    from .interior_design import accessible
    from .room_relations import footprint

    counts = Counter()
    for kind, n in zip([room["fixture"], *room["suite"]], room.get("quantities", ())):
        counts[kind] += n
    a, b, c, d = room["boundsM"]
    width, depth = c - a, d - b
    if counts.keys() != {"singleBed", "locker"} or counts["locker"] != 2:
        return []
    n = counts["singleBed"]
    if n not in (2, 4, 6) or width < 5.78 or depth < 0.98 + n // 2 * 1.79:
        return []
    grid = [("locker", x, 0.51, 2) for x in (1.16, width - 1.16)]
    for i in range(n // 2):
        y = depth - 0.67 - i * (depth - 1.02) / (n // 2)
        grid.extend([("singleBed", 1.22, y, 1), ("singleBed", width - 1.22, y, -1)])
    if not accessible(width, depth, list(map(footprint, grid))):
        return []
    return [(k, a + x, d - y if room["northDoor"] else b + y, t) for k, x, y, t in grid]


def _propose(rooms, study, item, p, level):
    from . import interiors
    from .interior_design import SIZES

    sleeping, other = [], []
    for r in rooms:
        if any(
            key in r
            for key in (
                "entrySlots",
                "stations",
                "capacity",
                "equipment",
                "lineSlots",
                "serviceSlots",
                "singleRow",
                "workroom",
                "anchors",
                "relations",
            )
        ):
            return
        kinds = [r["fixture"], *r["suite"]]
        if set(kinds) & {"bed", "singleBed"}:
            if set(kinds) - {"bed", "singleBed", "locker"}:
                return
            sleeping.append(r)
        else:
            span = sum((SIZES[k][0] + 0.62) * n for k, n in zip(kinds, r["quantities"]))
            other.append(
                [
                    r["name"],
                    min(10, max(2, round(span / 2))),
                    r["color"],
                    r["arrangement"],
                    kinds,
                    r["quantities"],
                    r["opening"],
                ]
            )
    if len(sleeping) != 1:
        return
    raw = sleeping[0]
    a = min(r["boundsM"][0] for r in rooms)
    b = min(r["boundsM"][1] for r in rooms)
    c = max(r["boundsM"][2] for r in rooms)
    d = max(r["boundsM"][3] for r in rooms)
    width, depth = c - a, d - b
    cols = min(6, int(width / 5.81))
    berths = 6 if depth >= 14.58 else 4
    if cols < 2 or depth < 10.99 or len(other) > 6:
        return
    prior = Counter(k for k, *_ in interiors.groups(raw, 16))
    beds = prior["bed"] + prior["singleBed"]

    def bay(i):
        return [
            raw["name"][:25] + f" {i + 1:02}",
            3,
            raw["color"],
            "paired",
            ["singleBed", "locker"],
            [berths, 2],
            "door",
        ]

    for front in range(min(cols, 12 - cols) - len(other), -1, -1):
        if not (front or other) or (front + cols) * berths <= beds:
            continue
        spec = dict(
            level=level,
            north=[bay(i) for i in range(cols)],
            south=[bay(cols + i) for i in range(front)] + other,
            northShare=0.5,
        )
        try:
            trial = interiors.divide(level, raw["purpose"], spec, [a, b, c, d], study)
        except Invalid:
            continue
        interior_plan.mark(trial, [a, b, c, d], item, p)
        for r in trial:
            if r["fixture"] == "singleBed":
                if not arrange(r):
                    break
            elif interiors.missing_groups(r, [k for k, *_ in interiors.groups(r, 16)]):
                break
        else:
            return trial, dict(
                version="Lodging-1",
                level=level,
                before=beds,
                beds=(front + cols) * berths,
                bedrooms=front + cols,
                aisleM=1.8,
            )


def refine(batch, study, text, item, p):
    """Replace a single oversized dormitory only on unrestricted new sites."""
    changes = []
    if (
        not item.get("siteOverview")
        or item.get("retainedExterior")
        or item.get("infill")
        or (study.get("venue") or {}).get("kind") != "dorm"
        or study.get("technology") != "modern"
        or any(
            study.get(key)
            for key in (
                "spaces",
                "capacity",
                "requirements",
                "journey",
                "unsupported",
                "section",
                "landmark",
            )
        )
        or interior_plan.PROTECT.search(text)
        or interior_plan.RESTRICTED.search(text)
        or re.search(
            r"单人|双人|床位|上下铺|保留|分间|床铺|\d+\s*(?:床|名|位)|beds?|bunks?|rooms?",
            text,
            re.I,
        )
    ):
        return changes
    for tag, rooms in batch.items():
        level = int(tag[5:])
        if level < 2:
            continue
        if attempt := _propose(rooms, study, item, p, level):
            batch[tag], change = attempt
            changes.append(change)
    return changes
