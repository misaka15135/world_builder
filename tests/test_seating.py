"""Seating-1. WIR ownership and measured limits of static seats in local ENU metres."""

from copy import deepcopy

import pytest

from tests.test_architecture import BASE
from wb import components, fixture_stock, furniture_brief, interiors, occupancy, seating
from wb.architecture import realize
from wb.component_edit import apply, preflight
from wb.composition.measured import summarize_buildings
from wb.geometry import BlenderBuilder, detect

COUNTS = dict(studyRow=4, studyBank=8, readingRow=8, diningRow=12)


def test_review_summary_distinguishes_measured_zero_and_unknown_capacity():
    groups = dict(studyBank=2, desk=1)
    levels = dict(
        level1=dict(
            groups=groups, seats=9, seatsByKit=dict(studyBank=8, desk=1), spaces=[]
        ),
        level2=dict(groups=dict(locker=2), seats=0, seatsByKit={}),
        level3=dict(groups=groups),
    )
    before = deepcopy(levels)
    evidence = dict(buildings=dict(site=dict(measured=dict(interiorLevels=levels))))
    summarize_buildings(evidence)
    records = evidence["buildings"]["site"]["measured"]["interiorLevels"]
    assert before == levels
    assert "spaces" not in records["level1"]
    assert records["level1"]["seats"] == 9
    assert records["level1"]["seatsByKit"] == dict(studyBank=8, desk=1)
    assert records["level2"]["seats"] == 0
    assert "seats" not in records["level3"]


def _recipe(kinds=COUNTS):
    size = [26, 18, 4.5]
    rows = [
        [f"分区{i}", 6, "oak", "axial", [k], [2], "wide"]
        for i, k in enumerate(kinds, 1)
    ]
    rooms = interiors.divide(
        1,
        "多功能厅",
        dict(level=1, north=rows[:2], south=rows[2:]),
        interiors.space(size, "east", 1),
        dict(technology="modern"),
    )
    return dict(
        plan=dict(BASE, levels=1, roof="flat", rooms=["hall"]),
        sizeM=size,
        subdivision=dict(level1=rooms),
    )


@pytest.mark.parametrize("kind,places", seating.PLACES.items())
def test_desks_have_individual_seats_facing_their_work_surface(kind, places):
    cells = []
    seating.furnish(lambda *cell: cells.append(cell), kind, "oak")
    seats = [v for v in cells if v[0] == "seat"]
    backs = [v for v in cells if v[0] == "seatBack"]
    tops = [v for v in cells if v[0] == "top"]
    assert len(seats) == len(backs) == places
    independent = kind in ("studyRow", "studyBank")
    assert len(tops) == (places if independent else 1)
    for seat, back in zip(seats, backs, strict=True):
        x, y = seat[2:4]
        assert back[2] == x
        assert (back[3] - y) * (tops[0][3] - y) < 0
        if independent:
            assert back[3] > y
            assert any(t[2] == x for t in tops)
    tools = [v[0] for v in cells]
    assert tools.count("mealTray" if kind == "diningRow" else "folio") == places
    assert tools.count("shade") == (2 if kind == "readingRow" else 0)


def test_measurement_counts_only_actual_components_in_the_matching_room():
    recipe = _recipe()
    c = components.restore(recipe)
    preflight(c)
    proof = interiors.audit(c)["level1"]
    assert proof["seats"] == 32 and proof["seatsByKit"] == COUNTS
    for i, (room, (kind, n)) in enumerate(
        zip(proof["spaces"], COUNTS.items(), strict=True), 1
    ):
        assert room["roomId"] == f"level1/room{i}"
        assert room["seatsByKit"] == {kind: n} and room["seats"] == n
    needs = [
        dict(level=1, room=f"分区{i}", kit=k, unit="people", amount=n)
        for i, (k, n) in enumerate(COUNTS.items(), 1)
    ]
    units = list(furniture_brief.units(c))
    assert all(r["passed"] for r in occupancy.audit(c, needs, units))
    # Simulate one missing seat in an otherwise present, named group.
    idx = c.index.paths.index("level1/room2/studyBank1/seat3")
    c.cells[idx][1] = "frame"
    reduced = interiors.audit(c)["level1"]
    assert reduced["groups"] == proof["groups"]
    assert reduced["seats"] == 31 and reduced["spaces"][1]["seats"] == 7
    assert not occupancy.audit(c, needs, units)[1]["passed"]


def test_legacy_stock_and_native_seat_surfaces_are_not_double_counted():
    kits = ["waitingBench", "audienceRow", "audienceBank", "examBed"]
    recipe = _recipe(kits)
    native = components.restore(recipe)
    preflight(native)
    assert native.cells == components.restore(deepcopy(recipe)).cells
    kinds = {"waitingBench": 6, "audienceRow": 8, "audienceBank": 16}
    assert interiors.audit(native)["level1"]["seatsByKit"] == kinds
    # The original library uses seatPad without seat, and rows of wooden slats.
    stock = fixture_stock.select(kits)
    for i, kit in enumerate(kits, 1):
        stock[kit]["slots"] = [f"level1/room{i}/{kit}{n}" for n in (1, 2)]
    built = components.restore(dict(recipe, fixtureStock=stock))
    preflight(built)
    assert built.stock_used == {k: 2 for k in kits}
    assert interiors.audit(built)["level1"]["seatsByKit"] == kinds
    needs = [
        dict(level=1, room="", kit=k, unit="people", amount=n) for k, n in kinds.items()
    ]
    units = list(furniture_brief.units(built))
    assert all(r["passed"] for r in occupancy.audit(built, needs, units))


def test_manual_extras_and_existing_seats_but_no_standing_workstations():
    recipe = _recipe(["desk", "reading", "dining", "lab"])
    additions = [
        dict(kind="chair", color="oak", side="west"),
        dict(kind="bench", color="oak", side="east"),
    ]
    apply(recipe, "level1/room4", dict(add=additions))
    c = components.restore(recipe)
    preflight(c)
    assert interiors.audit(c)["level1"]["seatsByKit"] == dict(
        desk=2, reading=12, dining=8, chair=1, bench=2
    )


def test_group_edits_are_local_and_replayable():
    recipe = _recipe()
    before = components.restore(recipe)
    target = "level1/room1/studyRow1"
    apply(recipe, target, dict(color="blue"))
    after = components.restore(recipe)
    preflight(after)
    changed = components.difference(before, after)
    assert changed and all(p.startswith(target + "/") for p in changed)
    assert after.cells == components.restore(deepcopy(recipe)).cells
    assert interiors.audit(after)["level1"]["seatsByKit"] == COUNTS


@pytest.mark.skipif(not detect(), reason="requires Blender")
def test_native_groups_own_their_seat_triangles():
    c = components.restore(_recipe())
    asset, _, report = realize(c, BlenderBuilder(detect()), lambda: True)
    assert not report["blocked"] and not report["overlaps"]
    assert report["interiorLevels"]["level1"]["seatsByKit"] == COUNTS
    tree = components.binding(c, asset.mesh)
    components.validate(tree, len(asset.mesh["indices"]))
    for i, k in enumerate(COUNTS, 1):
        for group in (1, 2):
            for n in range(1, seating.PLACES[k] + 1):
                assert f"level1/room{i}/{k}{group}/seat{n}" in tree["spans"]
