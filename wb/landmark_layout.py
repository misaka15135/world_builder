"""Landmark-1. Floor-specific public programmes and circulation. Local ENU m."""

import re
from collections import Counter
from math import ceil

from . import landmark
from .interior_design import SIZES
from .venue_layout import _room

# Complements describe a shared activity. A cinema can occur in a standalone
# theatre, a university, a cultural centre or a retail destination.
_PAIRS = {
    "cinemaScreen": "audienceBank",
    "proscenium": "audienceBank",
    "chalkboard": "desk",
    "retailAisle": "checkout",
    "garmentRail": "boutiqueDisplay",
    "boothDining": "foodCounter",
    "coffeeBar": "pair",
    "archive": "reading",
    "reception": "waitingBench",
    "ticketBooth": "waitingBench",
    "reading": "archive",
    "examBed": "divider",
    "bed": "locker",
    "billiardTable": "waitingBench",
    "displayCase": "waitingBench",
    "boutiqueDisplay": "reception",
    "lab": "workbench",
    "storageRack": "workbench",
}
_SERVICE = {
    "retailAisle": ("生鲜与日用", "merchandiseRack"),
    "boothDining": ("备餐厨房", "kitchen"),
    "garmentRail": ("试衣与等候", "changingBench"),
    "cinemaScreen": ("售票与候场", "ticketBooth"),
    "proscenium": ("候场前厅", "waitingBench"),
    "reading": ("借阅服务", "reception"),
    "displayCase": ("展览导览", "reception"),
    "examBed": ("患者候诊", "waitingBench"),
    "bed": ("楼层服务", "reception"),
    "storageRack": ("收发清点", "workbench"),
}
_SMALL = {"retailAisle": "merchandiseRack", "audienceBank": "audienceRow"}
_FOCUS = {"cinemaScreen", "proscenium", "chalkboard"}
_FINISH = ("oak", "walnut", "limestone", "marble")


def profile(study, text, floors, level):
    source = study.get("landmark")
    if not source or level > len(source["floors"]):
        return None
    if study.get("journey") or any(
        r["level"] == level
        for key in ("capacity", "requirements")
        for r in study.get(key, [])
    ):
        return None
    floor = source["floors"][level - 1]
    label = floor.get("quote") or floors[level - 1]["name"]
    if re.search(
        r"不要|不设|不放|不用|无须|禁止|只设|只放|仅设|留空|空房|(?:[\d一二三四五六七八九十两]+)\s*(?:间|张|组|台|排|座位|人|套|件|家)",
        label,
    ):
        return None
    acts = [dict(a) for a in floor["activities"]] or landmark.activities(label)
    if not acts:
        acts = [
            dict(name=label, use=label, kit=k, areaM2=300)
            for k in study.get("activityKits", {}).get("level" + str(level), [])[:1]
        ]
    if not acts:
        return None
    for word in study.get("districtRooms", ()):
        if word not in label:
            continue
        for act in acts:
            if act["name"] in word:
                act["name"] = word
                break
    for space in study.get("spaces", []):
        if space["level"] != level:
            continue
        match = next(
            (
                a
                for a in acts
                if a["name"] in space["name"] or space["name"] in a["name"]
            ),
            None,
        )
        if not match or space.get("count", 1) > 1:
            return None
        # Keep an exact match for the first requested space. An uncounted
        # open department may span several contiguous bays on a large floor.
        match.update(
            name=space["name"],
            separate=space["separate"],
            named=space["separate"] or "count" in space,
        )
    return dict(
        kind="landmark",
        activities=acts,
        anchors=[a["kit"] for a in acts],
        section=study.get("section"),
        levels=source["levels"],
        technology=study["technology"],
    )


def gallery(bounds, study):
    a, b, d, e = bounds
    if not (study or {}).get("landmark") or min(d - a, e - b) < 22:
        return 1.8, 1.8
    return round(min(7.2, max(3.6, (e - b) * 0.095)), 2), round(
        min(8.4, max(4.2, (d - a) * 0.095)), 2
    )


def _zone(activity, index, area, level, scale, modern):
    kit = activity["kit"]
    if not modern:
        kit = {
            "coffeeBar": "pair",
            "screen": "desk",
            "fitness": "garden",
            "checkout": "reception",
        }.get(kit, kit)
    if area < 115:
        kit = _SMALL.get(kit, kit)
    title = activity["name"][:26]
    if index and not activity.get("named"):
        title += f" · {index + 1}区"
    other = _PAIRS.get(kit)
    if not modern and other == "checkout":
        other = "reception"
    if kit in _FOCUS:
        if area < 340 and other == "audienceBank":
            other = "audienceRow"
        fixtures = {kit: 1, other: min(14, max(2, 2 * int(area / 55)))}
    else:
        cell = max(13, (SIZES[kit][0] + 1.75) * (SIZES[kit][1] + 1.65))
        count = min(scale, max(1, int(area / cell)))
        if kit in (
            "ticketBooth",
            "coffeeBar",
            "reception",
            "kitchen",
            "chalkboard",
            "meeting",
            "washroom",
        ):
            count = min(count, 4)
        fixtures = {kit: count}
        if (
            other == "waitingBench"
            and kit in ("reception", "ticketBooth")
            and area >= 120
        ):
            fixtures[other] = min(16 - count, max(2, int(area / 42)))
        elif other and area >= 54:
            fixtures[other] = min(
                16 - count,
                max(
                    1,
                    count
                    // (
                        3
                        if kit in ("archive", "garmentRail", "reading", "coffeeBar")
                        else 5
                    ),
                ),
            )
    private = kit in (
        "bed",
        "washroom",
        "kitchen",
        "examBed",
        "storageRack",
        "lab",
    ) or activity.get("separate")
    opening = (
        "door"
        if private
        else "wide"
        if kit in _FOCUS or kit == "billiardTable"
        else "open"
    )
    return _room(
        title,
        max(1, min(10, round(area / 85, 2))),
        _FINISH[(index + level) % len(_FINISH)],
        "paired",
        opening,
        **fixtures,
    )


def reference(profile, bounds, limits, level):
    a, b, d, e = bounds
    w, h = d - a, e - b
    activities = profile["activities"]
    from .landmark_section import ranges

    corridor, axis = gallery(bounds, {"landmark": True})
    if ring := ranges(profile.get("section")):
        corridor = 2 * ring
    if w < 9 or h < 7 or len(activities) > limits["maxRooms"]:
        return None
    double = limits["doubleRow"] and h >= 17 and w >= 20
    # Distribute each use between one or more bays. Large spans receive multiple
    # independent rooms; leave a clear public gallery and an axial approach.
    cap = min(limits["maxRooms"], max(2, min(12, ceil(w / 18) * (2 if double else 1))))
    if not double:
        cap = min(cap, limits["maxPerRow"])
    if cap < len(activities):
        return None
    qty = max(len(activities), min(cap, ceil(w * (h - corridor if ring else h) / 550)))
    units = [dict(z) for z in activities]
    if qty > len(units) + 1:
        for z in activities:
            if (support := _SERVICE.get(z["kit"])) and not any(
                x["kit"] == support[1] for x in units
            ):
                units.append(
                    dict(
                        name=support[0],
                        kit=support[1],
                        areaM2=min(480, z["areaM2"] * 0.33),
                        support=True,
                    )
                )
                break
    counts = [1] * len(units)
    while sum(counts) < qty:
        options = [
            i
            for i, z in enumerate(units)
            if not z.get("support")
            and not z.get("named")
            and z["kit"] not in ("reception", "ticketBooth", "washroom", "proscenium")
        ]
        if not options:
            break
        best = max(options, key=lambda i: units[i]["areaM2"] / counts[i])
        counts[best] += 1
    total = sum(x["areaM2"] for x in units)
    zones = []
    for z, num in zip(units, counts):
        for i in range(num):
            share = z["areaM2"] / num / total
            # Keep a viable span for smaller supporting activities.
            area = (
                (w - (axis if level == 1 and double else 0))
                * (h - (corridor if double else 0))
                * (0.40 / sum(counts) + 0.6 * share)
            )
            zones.append((z, i, area))
    if double and len(zones) > 1:
        zones.sort(key=lambda v: (v[0].get("support", False), v[2]), reverse=True)
        front = max(1, min(len(zones) // 2, limits["maxSouth"]))
        # On the ground floor the entry divides the two front wings.
        if level == 1 and len(zones) > 2:
            front = max(2, min(limits["maxSouth"], 2 * round(len(zones) / 4)))
            front = min(front, len(zones) - 1)
        front = max(front, len(zones) - limits["maxPerRow"])
        south, north = zones[:front], zones[front:]
    else:
        north, south = zones, []
    scale = max(5, min(13, int(430 / (max(1, profile["levels"]) * len(zones)))))

    def make(items):
        return [
            _zone(z, i, area, level, scale, profile["technology"] == "modern")
            for z, i, area in items
        ]

    share = sum(x[2] for x in north) / sum(x[2] for x in zones)
    return dict(
        level=level,
        north=make(north),
        south=make(south),
        northShare=round(min(0.63, max(0.43, share)), 3),
    )


def recognizable(profile, proposed, example):
    from .interior_design import placements

    placed = [placements(room, 16) for rooms in proposed.values() for room in rooms]
    baseline = Counter()
    for entry in example["north"] + example["south"]:
        baseline.update(dict(zip(entry[4], entry[5])))
    actual = Counter(k for group in placed for k, *_ in group)
    for kit in profile["anchors"]:
        if kit in baseline and actual[kit] < max(1, ceil(baseline[kit] * 0.40)):
            return False
        if kit in _FOCUS and kit in baseline:
            seats = {"desk"} if kit == "chalkboard" else {"audienceBank", "audienceRow"}
            if not any(
                any(k == kit for k, *_ in row)
                and any(k in seats and t == 2 for k, x, y, t in row)
                for row in placed
            ):
                return False
    return sum(actual.values()) >= min(24, ceil(sum(baseline.values()) * 0.32))


def connect(rooms):
    """Preserve enclosed units and join contiguous open departments."""
    for i, r in enumerate(rooms):
        a, b, d, e = r["boundsM"]
        if min(d - a, e - b) < 7:
            continue
        r["publicBay"] = True
        if i + 1 == len(rooms) or r["opening"] != "open":
            continue
        neighbor = rooms[i + 1]
        if neighbor["opening"] != "open" or neighbor["firstInRow"]:
            continue
        if r["fixture"] not in (
            "retailAisle",
            "merchandiseRack",
            "boothDining",
            "displayCase",
            "archive",
            "reading",
        ):
            continue
        if neighbor["fixture"] == r["fixture"]:
            r["sharedAisle"] = True


def finish(c, room, z):
    """Continuous level finish beneath the fittings, inlaid at public thresholds."""
    # These units are anchored to the structural slab, including when they
    # accompany a different fixture such as a classroom chalkboard.
    anchored = ("desk", "chair", "rack", "bed", "fireplace")
    if any(
        kind.startswith(anchored) for kind in (room["fixture"], *room.get("suite", ()))
    ):
        return 0
    if room.get("entrySlots") or room.get("extras") or room.get("workroom"):
        return 0
    a, b, d, e = room["boundsM"]
    w, h = d - a - 0.31, e - b - 0.31
    if min(w, h) < 4:
        return 0
    x, y = (a + d) / 2, (b + e) / 2
    use = room["fixture"]
    field, edge = {
        "retailAisle": ("mist", "teal"),
        "garmentRail": ("sand", "walnut"),
        "boothDining": ("oak", "brick"),
        "displayCase": ("ivory", "bronze"),
        "boutiqueDisplay": ("marble", "brass"),
        "billiardTable": ("walnut", "brass"),
        "cinemaScreen": ("navy", "brick"),
        "proscenium": ("walnut", "brick"),
        "reading": ("oak", "teal"),
        "examBed": ("mist", "patina"),
    }.get(use, ("limestone", room["color"]))
    thickness = 0.015

    def tile(tool, col, cx, cy, width, depth):
        c.box(tool, col, cx, cy, z + thickness / 2, width, depth, thickness)

    for mark in (-1, 1):
        tile("mosaicBorder", edge, x, y + mark * (h - 0.13) / 2, w, 0.13)
        tile("mosaicBorder", edge, x + mark * (w - 0.13) / 2, y, 0.13, h - 0.26)
    tile("pavingStone", field, x, y, w - 0.26, h - 0.26)
    return thickness
