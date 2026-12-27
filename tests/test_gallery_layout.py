"""Interior-2 public islands. Door-local ENU dimensions in metres."""

from collections import Counter
from itertools import combinations

import pytest

from wb import interior_design as design
from wb.room_relations import footprint


def hall(kits, *, north=False):
    main, *suite = kits
    return dict(
        boundsM=[-35.25, -22.186, -3.35, -7.32],
        northDoor=north,
        fixture=main,
        suite=suite,
        quantities=list(kits.values()),
        arrangement="paired",
        galleryLayout=True,
        activityBanks=True,
    )


def checked_rows(room):
    rows = design.placements(room, 16)
    a, b, d, e = room["boundsM"]
    w, h = d - a, e - b
    relative = [
        (k, x - a, e - y if room["northDoor"] else y - b, t) for k, x, y, t in rows
    ]
    assert Counter(r[0] for r in rows) == Counter(
        dict(zip([room["fixture"], *room["suite"]], room["quantities"], strict=True))
    )
    footprints = list(map(footprint, relative))
    assert design.accessible(w, h, footprints)
    for (l, f, r, t), _, _ in footprints:
        assert 0 < l < r < w and 0 < f < t < h
        assert r <= w / 2 - 0.9 or l >= w / 2 + 0.9
    for ((l, f, r, t), _, _), ((x, y, u, v), _, _) in combinations(footprints, 2):
        assert max(l - u, x - r, f - v, y - t) >= 0.89
    return relative


@pytest.mark.parametrize("north", [False, True])
def test_library_service_hall_moves_the_whole_queue_inside(north):
    room = hall(dict(reception=4, waitingBench=12), north=north)
    rows = checked_rows(room)
    assert {turn for k, _, _, turn in rows if k == "waitingBench"} == {2}
    assert {turn for k, _, _, turn in rows if k == "reception"} == {0}
    counters = [y for k, _, y, _ in rows if k == "reception"]
    benches = [y for k, _, y, _ in rows if k == "waitingBench"]
    assert min(counters) - max(benches) > 3 and max(counters) < 12
    assert len(set(benches)) >= 2
    assert all(2 < x < 30 for _, x, _, _ in rows)


@pytest.mark.parametrize(
    "kits",
    [
        dict(workbench=9, storageRack=3),
        dict(merchandiseRack=14, checkout=2),
        dict(retailAisle=8, checkout=2),
        dict(fitness=16),
        dict(archive=3, reading=13),
        dict(displayCase=12, waitingBench=4),
    ],
)
def test_mixed_equipment_keeps_full_envelopes_and_access(kits):
    checked_rows(hall(kits))


def test_legacy_wall_and_count_constraints_keep_their_existing_placements():
    room = hall(dict(reception=4, waitingBench=12), north=True)
    old = dict(room)
    del old["galleryLayout"]
    assert design.placements(old, 16)[0][1] == pytest.approx(-34.11)
    assert design.placements(old, 16) == design.placements(
        dict(room, galleryLayout=False), 16
    )
    for fields in (
        dict(anchors=[["reception", "west"]]),
        dict(singleRow=["waitingBench"]),
        dict(boundsM=[0, 0, 6, 6]),
        dict(entrySlots=[["reception", 2, 3, 1]]),
    ):
        assert design.placements(dict(room, **fields), 16) == design.placements(
            dict(old, **fields), 16
        )
    assert design.placements(room, 4) == design.placements(old, 4)
