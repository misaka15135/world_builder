"""Lodging-1. Verify clearances and authorisation in local WIR ENU metres."""

from copy import deepcopy
from itertools import combinations

import pytest
import shapely as sh

from wb import interior_design, interiors, lodging_layout
from wb.room_relations import footprint


def _trial(
    width=29.55, depth=11.01, level=2, text="设计一座青年营地", auto=True, **context
):
    study = dict(technology="modern", venue={"kind": "dorm"})
    plan = dict(levels=4, stairs="east", windows=True)
    proposal = dict(
        level=level,
        north=[
            ["住宿区", 7, "oak", "paired", ["bed", "locker"], [6, 4], "door"],
            ["盥洗间", 3, "oak", "perimeter", ["washroom"], [2], "door"],
            ["洗衣间", 2, "oak", "perimeter", ["washroom"], [1], "door"],
        ],
        south=[],
    )
    original = interiors.divide(
        level, "住宿与盥洗", proposal, [-16, -5, width - 16, depth - 5], study
    )
    tag = f"level{level}"
    batch = {tag: deepcopy(original)}
    changes = lodging_layout.refine(
        batch, dict(study, **context), text, dict(siteOverview=auto), plan
    )
    return original, batch[tag], changes


@pytest.mark.parametrize("width,depth,count", [(29.55, 11.01, 4), (23.9, 14.7, 6)])
def test_berth_rooms_are_independent_and_keep_corridors_and_support_uses(
    width, depth, count
):
    _, rooms, changes = _trial(width, depth)
    (change,) = changes
    assert change["beds"] == count * change["bedrooms"] > change["before"]
    assert len(rooms) <= 12
    assert [(r["name"], r["quantities"]) for r in rooms[-2:]] == [
        ("盥洗间", [2]),
        ("洗衣间", [1]),
    ]
    gap = min(r["boundsM"][1] for r in rooms if not r["northDoor"]) - max(
        r["boundsM"][3] for r in rooms if r["northDoor"]
    )
    assert gap == pytest.approx(1.8)
    for room in rooms[:-2]:
        assert room["opening"] == "door"
        a, b, c, d = room["boundsM"]
        rows = interiors.groups(room, 16)
        assert len(rows) == count + 2
        boxes = [
            footprint((k, x - a, d - y if room["northDoor"] else y - b, t))
            for k, x, y, t in rows
        ]
        assert interior_design.accessible(c - a, d - b, boxes)
        rects = [sh.box(*xy) for xy, _, _ in boxes]
        aisle = sh.box((c - a) / 2 - 0.6, 0, (c - a) / 2 + 0.6, d - b)
        assert all(r.disjoint(aisle) for r in rects)
        assert all(r.disjoint(s) for r, s in combinations(rects, 2))
        assert all(sh.box(0, 0, c - a, d - b).contains(r) for r in rects)


@pytest.mark.parametrize(
    "args",
    [
        dict(auto=False),
        dict(level=1),
        dict(depth=9.6),
        dict(venue={"kind": "home"}),
        dict(text="请保留原有寝室"),
        dict(text="分成三间寝室"),
        dict(text="设两张床"),
        dict(text="宿舍采用上下铺"),
        dict(spaces=[dict(level=2, name="宿舍")]),
        dict(capacity=[dict(level=2, kit="bed")]),
        dict(requirements=[dict(level=2, kit="locker")]),
    ],
)
def test_never_repartition_pinned_or_unsuitable_floors(args):
    original, rooms, changes = _trial(**args)
    assert not changes
    assert original == rooms
