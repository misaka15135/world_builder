"""C2.37, WIR-C2, local ENU metres. Static forms and component edits only."""

from copy import deepcopy

import numpy as np
import pytest

from tests.test_furniture_brief import need, setup, space
from wb import components, floor_load, open_land
from wb import furniture_brief as brief
from wb.common import Invalid
from wb.component_edit import edit_measurements, preflight
from wb.contour_farm import DIRECTIONS, scaled
from wb.geometry import validate_mesh
from wb.inherited import raised_chambers
from wb.scene import solids
from wb.urban import envelope, section


@pytest.mark.parametrize("stairs", ["east", "west"])
@pytest.mark.parametrize("reverse", [False, True])
def test_multiple_entry_kits_reserve_the_landing(stairs, reverse):
    t = "门口有一座柜台和一个书架，后部三个工作台"
    front = [
        dict(kit=k, quote=t[:11], count=1, door=True) for k in ("archive", "reception")
    ]
    if reverse:
        front.reverse()
    raw = dict(
        fixed="", front=front, rear=[dict(kit="workbench", quote=t[-6:], count=3)]
    )
    hint = floor_load.estimate(floor_load.load(raw, t))
    assert hint["atEntrance"] == dict(archive=1, reception=1)
    rows = [need(r["kit"], "entrance") for r in front]
    plan = setup(rows, size=(hint["widthM"], hint["depthM"], 8), stairs=stairs)
    c = components.restore(plan)
    preflight(c)
    assert all(r["passed"] for r in brief.measure(c, rows))
    left, right = plan["subdivision"]["level1"][-1]["entrySlots"]
    assert left[1] * right[1] < 0
    assert not floor_load.estimate(floor_load.load(dict(raw, fixed=t[:3]), t))
    raw["rear"][0]["door"] = True
    with pytest.raises(Invalid):
        floor_load.load(raw, t)


def test_reservation_preserves_specific_scope():
    rows = [need("archive", "any")]
    proposed = [dict(kit="archive", count=1, quote=rows[0]["quote"])]
    for change in (
        dict(room="门厅"),
        dict(anchor="west"),
        dict(level=2),
        dict(band="rear"),
        dict(quote="其他"),
        dict(count=2),
    ):
        test = [dict(rows[0], **change)]
        brief.apply_reservations(test, proposed)
        assert test[0]["anchor"] != "entrance"
    ambiguous = rows + deepcopy(rows)
    brief.apply_reservations(ambiguous, proposed)
    assert all(r["anchor"] == "any" for r in ambiguous)
    brief.apply_reservations(rows, proposed)
    assert rows[0]["anchor"] == "entrance"


def test_omit_only_unrequested_duplicate_room():
    rows = [need("reception", "entrance")]
    study = dict(requirements=rows)
    entry = dict(entrySlots=[["reception", 2, -4, 2]])
    spec = dict(
        level=1, north=[space("阅览", "reading")], south=[space("接待", "reception")]
    )
    assert brief.omit_reserved_rooms(spec, entry, study, "")["south"] == []
    assert brief.omit_reserved_rooms(spec, entry, study, "接待") == spec
    assert (
        brief.omit_reserved_rooms(
            spec, entry, dict(study, spaces=[dict(name="接待")]), ""
        )
        == spec
    )
    assert brief.omit_reserved_rooms(spec, None, study, "") == spec
    room = dict(fixture="reception", suite=[], quantities=[1])
    assert brief.entry_duplicates(study, [room, entry], 1) == dict(reception=1)
    rows.append(need("reception", "any", "问询处"))
    assert not brief.entry_duplicates(study, [room, entry], 1)


def test_edit_shows_new_solids_and_only_unchanged_prior_failures():
    recipe = setup([])
    a = components.restore(recipe)
    recipe["subdivision"]["level1"][0]["extras"] = [
        dict(kind="lamp", side="free", color="brass")
    ]
    b = components.restore(recipe)
    before = dict(
        furnitureChecks=[dict(passed=False, total=1), dict(passed=True, total=2)]
    )
    after = dict(
        furnitureChecks=[*before["furnitureChecks"], dict(passed=False, total=3)]
    )
    evidence = edit_measurements(a, b, before, after, components.difference(a, b))
    assert [v["result"]["total"] for v in evidence["unchangedFailures"]] == [1]
    assert [v["kind"] for v in evidence["addedUnits"]] == ["lamp"]
    assert all(v["before"] is None for v in evidence["sampleFinishes"])


@pytest.mark.parametrize("direction", list(DIRECTIONS))
def test_contours_are_level_and_rise_in_the_selected_direction(direction):
    t = dict(uphill=direction, rows=5, trees="none", path=True)
    m, stats = open_land.district(dict(use="paddy", detail=t), 42, 56, 68, clearance=22)
    asset, slots = m.pack("farm")
    solids(asset.mesh, validate_mesh(asset.mesh, len(slots)))
    beds = []
    for verts, _, _ in m.blocks["water"]:
        if np.isclose(np.ptp(verts[:, 2]), 0.08):
            beds.append(
                (verts[:, :2].mean(axis=0) @ DIRECTIONS[direction], verts[:, 2].max())
            )
    assert len(beds) == stats["fields"]
    heights = sorted({round(z, 5) for _, z in beds})
    assert len(heights) == stats["terraceLevels"] >= 3
    assert stats["terraceReliefM"] == pytest.approx(heights[-1] - heights[0], abs=0.001)
    assert max(beds)[1] > min(beds)[1]
    assert len(m.blocks["stone"]) == stats["stairSteps"]
    assert stats["channelLengthM"] > 0
    assert scaled(dict(stats), 0.5)["terraceReliefM"] == pytest.approx(
        stats["terraceReliefM"] * 0.5, abs=0.001
    )


@pytest.mark.parametrize("habit", ["tree", "bush", "cordon", "climber", "row"])
def test_terraces_fit_the_existing_envelope(habit):
    a = dict(
        use="orchard",
        detail=dict(
            uphill="west", rows=6, trees="broad", habit=habit, heightM=8, path=False
        ),
    )
    m, stats = open_land.district(a, 102, 45, 30)
    assert "stairSteps" not in stats
    for parts in m.blocks.values():
        for v, _, _ in parts:
            assert v[:, 2].min() >= -1e-6 and v[:, 2].max() <= 8
            assert np.all(np.abs(v[:, :2]) <= [22.501, 15.001])
    with pytest.raises(Invalid):
        open_land.district(dict(a, use="park"), 102, 45, 30)


@pytest.mark.parametrize("roof", ["gable", "hip", "swept"])
def test_vented_chamber_keeps_supports_under_overhang(roof):
    b = section.check(dict(body="vented", cap=roof, reason="干燥通风"))
    r = section.fallback(b)["variants"]
    section.enforce(r, b)
    m = envelope.build(r[0], 2, False)
    assert "window" not in m.blocks and len(m.blocks["stone"]) >= 8
    asset, slots = m.pack("dry")
    solids(asset.mesh, validate_mesh(asset.mesh, len(slots)))
    boxes = []
    for name in ("wall", "oak"):
        for v, _, _ in m.blocks[name]:
            bounds = np.array([v.min(axis=0), v.max(axis=0)]) * [12, 10, 8]
            if min((bounds[1] - bounds[0])[:2]) >= 4.28:
                boxes.append(bounds)
    assert len(raised_chambers(boxes)) == 1
    assert not raised_chambers(boxes[:1])
    with pytest.raises(Invalid):
        section.compatible("vented", "rim")


@pytest.mark.parametrize("kind", ["vented", "stilt"])
def test_raise_access_cannot_be_blocked_by_wings(kind):
    b = section.check(dict(body=kind, cap="gable", reason="架高"))
    r = section.fallback(b)["variants"]
    r[0]["wings"].append([50, 12, 32, 19, 33, "gable", "portico"])
    with pytest.raises(Invalid):
        section.enforce(r, b)
    r[0]["wings"][-1][0] = 14
    section.enforce(r, b)


def test_separate_rooms_use_the_door_before_layout():
    from wb import interiors

    spec = dict(level=1, north=[space("登记", "desk"), space("服务", "desk")], south=[])
    for item in spec["north"]:
        item[-1] = "wide"
    study = dict(
        technology="traditional",
        spaces=[dict(level=1, name="登记", separate=True, quote="登记")],
    )
    rooms = interiors.divide(1, "业务", spec, [-6, -3, 6, 3], study)
    assert [r["opening"] for r in rooms] == ["door", "wide"]
    assert brief.space_checks({"level1": rooms}, study["spaces"])[0]["passed"]


@pytest.mark.parametrize("kind", ["vented", "stilt"])
def test_room_block_starts_above_raised_deck(kind, monkeypatch):
    from wb import group_edit, inherited
    from wb.scene import trs
    from wb.static_building import envelope as measure

    params = section.fallback(dict(body=kind, cap="gable"))["variants"][0]
    asset, slots = envelope.build(params, 2, False).pack("raised")
    obj = dict(
        id="target",
        parentId="root",
        geometry={},
        materialSlots=slots,
        transform=dict(trs([12, 12, 0]), scale=[14, 12, 16]),
    )
    data = dict(
        settings={},
        rootId="root",
        objects=[dict(id="root", parentId=None, transform=trs([0, 0, 0])), obj],
    )
    monkeypatch.setattr(group_edit, "source", lambda *args: dict(recipe=params))
    _, metric, _ = measure(data, obj, asset)
    meta, _ = inherited.carve(data, obj, asset, metric)
    assert 2 < meta["raisedBaseM"] < 7
    assert metric["translationM"][2] == pytest.approx(meta["raisedBaseM"] + 0.04)
    assert meta["coreM"][2] + meta["raisedBaseM"] < 16
