"""Seating-1. Check static door-local clearances in metres, +Z up."""

from collections import Counter
from copy import deepcopy
from itertools import combinations

import pytest
import shapely as sh

from wb import interior_design, seating, seating_layout
from wb.room_relations import FORWARD, footprint


def _room(w, h, name="普通教室", north=False, **units):
    units = units or dict(chalkboard=1, desk=6)
    first, *rest = units
    return dict(
        id="level1/room1",
        name=name,
        boundsM=[-3, 4, w - 3, h + 4],
        northDoor=north,
        fixture=first,
        suite=rest,
        quantities=list(units.values()),
        arrangement="paired",
        placement="Interior-2",
    )


def _refine(room, text="根据用途设计", **study):
    return seating_layout.refine(
        {"level1": [room]}, {"technology": "modern", **study}, text
    )


def _check(room):
    a, b, c, d = room["boundsM"]
    w, h = c - a, d - b
    poses = interior_design.placements(room, 16)
    assert len(poses) == sum(room["quantities"]) <= 16
    local = [
        (k, x - a, d - y if room["northDoor"] else y - b, turn)
        for k, x, y, turn in poses
    ]
    rects = list(map(footprint, local))
    assert interior_design.accessible(w, h, rects)
    entrance = sh.box(w / 2 - 0.695, 0, w / 2 + 0.695, 1.19)
    boxes = [sh.box(*r) for r, _, _ in rects]
    assert all(sh.box(0, 0, w, h).contains(box) for box in boxes)
    assert all(box.disjoint(entrance) for box in boxes)
    assert all(x.disjoint(y) for x, y in combinations(boxes, 2))
    return local


@pytest.mark.parametrize("north", [False, True])
@pytest.mark.parametrize(
    "w,h", [(8, 10), (10, 8), (9, 9), (10, 10), (12, 10), (13, 10)]
)
def test_front_clearance_view_and_individual_access(w, h, north):
    room = _room(w, h, north=north)
    (change,) = _refine(room)
    assert 30 <= change["seats"] <= 45
    board, *desks = _check(room)
    assert board[0] == "chalkboard"
    board_rect = sh.box(*footprint(board)[0])
    dx, dy = FORWARD[board[-1]]
    for kind, x, y, turn in desks:
        assert kind in ("studyBank", "studyRow")
        assert FORWARD[turn] == (-dx, -dy)
        assert dx * (x - board[1]) + dy * (y - board[2]) > 0
        assert sh.box(*footprint((kind, x, y, turn))[0]).distance(board_rect) > 1.279
    assert sum(seating.PLACES[k] for k, *_ in desks) == change["seats"]
    assert not _refine(room)


@pytest.mark.parametrize(
    "name,units,key",
    [
        ("培训课堂", dict(meeting=2, locker=1), "studyBank"),
        ("会议讨论区", dict(meeting=1), "readingRow"),
        ("阅览区", dict(reading=2, archive=3), "readingRow"),
        ("就餐大厅", dict(dining=2, foodCounter=2), "diningRow"),
    ],
)
def test_shared_uses_keep_surrounding_services(name, units, key):
    room = _room(12, 10, name=name, north=True, **units)
    room["relations"] = [["meeting", "near", "locker", ""]]
    (change,) = _refine(room)
    assert change["seats"] > change["previousSeats"]
    assert "relations" not in room
    actual = Counter(k for k, *_ in _check(room))
    assert actual[key] > 0
    assert all(actual[k] == n for k, n in units.items() if k in seating_layout.SUPPORT)
    assert _check(room)[:4] == [
        (k, x + 3, 14 - y, turn)
        for k, x, y, turn in interior_design.placements(room, 4)
    ]


@pytest.mark.parametrize(
    "locked",
    [
        dict(capacity=[{"kit": "desk", "groups": 6}]),
        dict(stations={"poses": []}),
        dict(anchors=[["desk", "west"]]),
        dict(relations=[["desk", "face", "chalkboard", "课桌面向黑板"]]),
        dict(singleRow=["desk"]),
        dict(technology="traditional"),
    ],
)
def test_preserve_verified_positions_and_explicit_constraints(locked):
    room = dict(_room(12, 10), **locked)
    before = deepcopy(room)
    assert not _refine(room)
    assert room == before


def test_unrelated_uses_sparse_requirements_and_small_rooms_are_not_upgraded():
    assert not _refine(_room(8, 10, name="教师备课办公室", desk=1))
    assert not _refine(_room(5, 5))
    assert not _refine(_room(8, 10), "只放一张长桌")
    assert not _refine(_room(8, 10), "给教室留空")
    assert not _refine(_room(12, 10), requirements=[dict(level=1, kit="desk", count=2)])
    assert not _refine(_room(12, 10), venue={"kind": "home"})


def test_row_access_cannot_be_claimed_if_one_side_is_blocked():
    area = [footprint(("readingRow", 4, 5.9, 0)), footprint(("locker", 4, 7.5, 0))]
    assert interior_design.accessible(8, 8, area[:1])
    assert not interior_design.accessible(8, 8, area)


def test_full_class_gets_a_teaching_wall_without_losing_places():
    room = _room(9, 9, studyRow=15)
    (change,) = _refine(room)
    assert change["seats"] == change["previousSeats"] == 30
    assert _check(room)[0][0] == "chalkboard"


def test_support_rooms_never_inherit_the_main_halls_activities():
    room = _room(14, 12, "器材储藏与准备", desk=1, storageRack=3)
    room["purpose"] = "普通教室"
    assert not _refine(room)
    room["name"] = "主厅"
    assert _refine(room)
    room = _room(10, 12, "开放工位与资料查阅", desk=7, reading=1)
    assert not _refine(room)
