"""RoomHandoff-1, generic two-room transfer. Local ENU m, WIR-C2."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_floor_review import floor
from wb import (
    access,
    architecture,
    assembly,
    components,
    floor_review,
    geometry,
    handoff,
    interiors,
    shelf_stock,
)
from wb.common import Invalid, canonical

MAIN = "level1/room1"
AUX = "level1/room2"
POINT = MAIN + "/reading1/top1"
BAY = AUX + "/archive1"
SAMPLE = dict(
    source=MAIN + "/reading1/folio1", sizeM=[0.32, 0.24, 0.025], material="ivory"
)
PAIR = dict(
    main=MAIN, aux=AUX, mainQuote="甲", auxQuote="乙", link="两地取还", gap="无法取用"
)
OFFER = dict(samples=[3], point=1, widthM=0.6, reason="保留通道")
ORDER = dict(stance="counter", widthM=0.75, places=[2], reason="保证两端留空")


def test_assignment_is_between_real_rooms_and_quotes():
    handoff.pair(PAIR, "甲与乙", [MAIN, AUX])
    for fields in [dict(aux=MAIN), dict(mainQuote="丙"), dict(main="none")]:
        with pytest.raises(Invalid):
            handoff.pair(dict(PAIR, **fields), "甲与乙", [MAIN, AUX])


def test_agent_selects_alternate_width_and_real_samples_only():
    samples, point = handoff.contract(OFFER, {"3": SAMPLE}, {"1": dict(path=POINT)})
    assert point == POINT and samples == {"3": SAMPLE}
    locations = {"2": dict(path=BAY)}
    selected = handoff.places(ORDER, locations, OFFER)
    proposal = handoff.allocate(
        dict(rows=[[2, 3, 3, 2, 3, 1]], take=3, reason="有意靠右"), selected, ORDER
    )
    result = handoff.schedule(proposal, OFFER, samples, {BAY})
    units = shelf_stock.cells(result[BAY]["rows"])
    assert len(units) == 6 and all(unit[1] > 0 for unit in units)
    assert result[BAY]["rows"][0]["source"] == SAMPLE["source"]
    with pytest.raises(Invalid):
        handoff.places(dict(ORDER, stance="accept"), locations, OFFER)
    with pytest.raises(Invalid):
        handoff.schedule(proposal, OFFER, {}, {BAY})
    with pytest.raises(Invalid):
        handoff.schedule(dict(proposal, take=4), OFFER, samples, {BAY})
    with pytest.raises(Invalid):
        handoff.schedule(proposal, OFFER, samples, set())
    with pytest.raises(Invalid):
        handoff.allocate(
            dict(rows=[[1, 3, 3, 2, 3, 1]], take=3, reason="越界"), selected, ORDER
        )


@pytest.mark.parametrize(
    "patch",
    [
        dict(across=5),
        dict(layers=9),
        dict(shelf=True),
        dict(shelf=5),
        dict(sizeM=[0.7, 0.50, 0.04]),
        dict(material="other"),
        dict(offset=1.1),
        dict(layers=0),
    ],
)
def test_extents_are_not_clamped(patch):
    row = dict(SAMPLE, shelf=2, across=2, layers=3, offset=0)
    with pytest.raises(Invalid):
        shelf_stock.cells([dict(row, **patch)])
    with pytest.raises(Invalid):
        shelf_stock.cells([row, row])


@pytest.fixture(scope="module")
def example():
    if not geometry.detect():
        pytest.skip("Blender required")
    template = floor()
    study = dict(technology="modern", spaces=[], requirements=[])
    rooms = interiors.divide(
        1,
        "J",
        dict(
            level=1,
            north=[
                ["甲", 4, "teal", "paired", ["reading"], [1], "door"],
                ["乙", 4, "maple", "perimeter", ["archive"], [1], "door"],
            ],
            south=[],
        ),
        interiors.space(template.size, "east", 1),
        study,
    )
    c = architecture.Construction(
        template.p, template.size, subdivision={"level1": rooms}
    ).make()
    builder = geometry.BlenderBuilder(geometry.detect())
    return (c, *architecture.realize(c, builder, lambda: True)), builder, study


def test_explicit_requests_and_confirmed_groups_locked(example):
    built, _, study = example
    assert BAY in handoff.inventory(built, PAIR, study, None)[2]
    assert BAY not in handoff.inventory(built, PAIR, study, BAY)[2]
    protected = dict(study, requirements=[dict(level=1, kit="archive", room="乙")])
    assert BAY not in handoff.inventory(built, PAIR, protected, None)[2]


@pytest.mark.parametrize("side", [None, "east"])
def test_mesh_scale_support_access_and_scope(example, side):
    built, builder, study = example
    c = built[0]
    original = canonical(c.subdivision)
    room = c.subdivision["level1"][1]
    site = next((r for r in assembly.sites(c, room) if r["wall"] == side), None)
    path = AUX + "/exchangeRack1" if side else BAY
    stock = {
        path: dict(
            version=shelf_stock.VERSION,
            rows=[dict(SAMPLE, shelf=3, across=3, layers=2, offset=0)],
        )
    }
    trial, diff = handoff.construct(c, AUX, stock, site)
    assert diff and all(components.within(k, path) for k in diff)
    assert canonical(c.subdivision) == original
    after = (trial, *architecture.realize(trial, builder, lambda: True))
    floor_review.check_trial(built, after, study, added=[path] if side else [])
    facts, selected = handoff.verify_stock(after, stock, path + "/shelf3")
    assert len(selected) == facts[0]["count"] == 6
    assert access.fronts(trial)[path] == ("west" if side else access.fronts(c)[path])
    bad = deepcopy(stock)
    bad[path]["rows"][0]["material"] = "oak"
    with pytest.raises(Invalid):
        handoff.verify_stock(after, bad, path + "/shelf3")
    trace = handoff.travel(after, POINT, path + "/shelf3", 0.60)
    if trace["verified"]:
        assert (
            trace["pathM"][0] == trace["collect"]["standingM"]
            and trace["pathM"][-1] == trace["receive"]["standingM"]
        )
        view = handoff.station(
            SimpleNamespace(), SimpleNamespace(), after, trace, selected
        )
        assert view["primaryPx"] <= view["projectedPx"]
    else:
        assert (
            trace["receive"]["status"] != "reached"
            or trace["collect"]["status"] != "reached"
        )
    assert not handoff.travel(after, path + "/shelf2", path + "/shelf3", 0.60)[
        "verified"
    ]


def test_single_line_adjustment_requires_explicit_choice_and_preserves_other_bays():
    response = dict(
        rows=[
            [2, 1, 3, 4, 8, 0],
            [2, 2, 3, 3, 8, 0],
            [2, 3, 3, 2, 6, 0],
            [1, 2, 3, 1, 4, 0],
        ],
        take=1,
        reason="按层",
    )
    before = deepcopy(response)
    options = handoff.adjustments(response)
    assert options and all(
        o["after"] <= 64 < o["before"] and o["line"] != 4 for o in options
    )
    assert handoff.adjustments(dict(response, rows=response["rows"][1:])) == []
    with pytest.raises(Invalid):
        handoff.reduce_order(response, options, dict(pick=0, reason="不选"))
    reduced = handoff.reduce_order(response, options, dict(pick=2, reason="减一处"))
    assert response == before and len(reduced["rows"]) == len(response["rows"])
    assert sum(a != b for a, b in zip(reduced["rows"], response["rows"])) == 1
    assert not handoff.adjustments(reduced)


def test_no_private_shortcut_or_room_substitution(example):
    built, _, _ = example
    with pytest.raises(Invalid):
        handoff.travel(built, POINT, BAY + "/shelf99", 0.60)
    with pytest.raises(Invalid):
        handoff.construct(
            built[0],
            AUX,
            {},
            dict(wall="north", centerM=[0, 0], limitM=[1.85, 1.25, 1.95]),
        )
    rejected = SimpleNamespace(run=SimpleNamespace(approved_changes=["保留当前修改"]))
    unchanged = handoff.review(rejected, None, "", "", "", built, {"keep": True}, [])
    assert unchanged[0] is built and unchanged[1] == {"keep": True}


def test_pickup_survives_sorted_recipe_and_rejects_unloaded_surface(monkeypatch):
    """The first shelf in JSON need not be the one agreed at negotiation."""
    a, b = AUX + "/a1", AUX + "/b1"
    sample = SAMPLE["source"]
    paths = [sample, a + "/stockUnit1", b + "/stockUnit1"]
    c = SimpleNamespace(
        index=SimpleNamespace(paths=paths), cells=[[None, None, "ivory"] for _ in paths]
    )
    boxes = {sample: [0, 0, 0, 0.32, 0.24, 0.025]}
    for k, group in enumerate((a, b)):
        boxes[group + "/shelf2"] = [k, 0, 0.4, k + 0.5, 0.4, 0.5]
        boxes[group + "/stockUnit1"] = [k, 0, 0.5, k + 0.32, 0.24, 0.525]
    monkeypatch.setattr(access, "geometry", lambda *_: boxes)
    rack = dict(rows=[dict(SAMPLE, shelf=2, across=1, layers=1, offset=0)])
    for stock in ({b: rack, a: rack}, {a: rack, b: rack}):
        _, chosen = handoff.verify_stock((c, None), stock, b + "/shelf2")
        assert chosen == [b + "/stockUnit1"]
        with pytest.raises(Invalid):
            handoff.verify_stock((c, None), stock, b + "/shelf1")


def test_partial_shared_run_not_counted_as_a_return_to_the_entry():
    a = [[0, -4], [0, -3], [2, -3]]
    b = [[0, -4], [0, 1], [-1, 1]]
    path = [[2, -3], [0, -3], [0, 1], [-1, 1]]
    assert handoff.join_legs(a, b) == path
    assert handoff.join_legs(b, a) == path[::-1]
    assert a[0] == b[0] == [0, -4]
    with pytest.raises(Invalid):
        handoff.join_legs(a, b[1:])
