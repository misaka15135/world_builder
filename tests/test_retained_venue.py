"""Retained-1 conversion of existing WIR-C2 civic shells. Local ENU metres."""

from types import SimpleNamespace

import manifold3d as mf
import numpy as np
import pytest

from wb import components, inherited, interiors, object_edit, static_building, venue
from wb.geometry import Asset, validate_mesh
from wb.scene import solids, trs
from wb.urban import envelope


def hall(body):
    recipe = dict(
        wings=[[50, 50, 100, 100, 100, "dome", body]],
        roof="clay",
        detail="plain",
        bays=4,
    )
    if body == "bath":
        recipe = dict(use="bath", roof="clay", bays=4)
    asset, slots = envelope.build(recipe, 2, False).pack("venue")
    obj = dict(
        id="item_landmark_0007",
        name="城邦公共浴场",
        kind="item_landmark",
        parentId="root",
        geometry={},
        materialSlots=slots,
        transform=dict(trs([22, 15, 1], 0.4), scale=[24, 21, 10]),
    )
    cfg = dict(
        plan=dict(civic=dict(preindustrial=True)),
        landmarks=[
            dict(id="other", form=["shop", "tile", 2]),
            dict(id=obj["id"], form=["bath", "clay", 4]),
        ],
    )
    data = dict(
        settings=dict(parametric=cfg, layoutRef="existing"),
        rootId="root",
        objects=[dict(id="root", parentId=None, transform=trs([0, 0, 0])), obj],
    )
    return data, obj, asset


@pytest.mark.parametrize("body", ["bath", "octagon", "round", "rect"])
def test_occupied_core_is_clear_and_exterior_stays_in_place(body):
    data, obj, asset = hall(body)
    _, metric, before = static_building.envelope(data, obj, asset)
    meta, layers = inherited.carve(data, obj, asset, metric)
    assert interiors.can_partition(meta["coreM"], 1)
    assert min(meta["coreM"][:2]) > 12
    if body in ("octagon", "round"):
        assert meta["coreM"][0] < 16
    inside = Asset(
        dict(
            positions=[],
            normals=[],
            indices=[],
            parts=[],
            components=dict(nodes=[], spans={}, version=components.VERSION),
        ),
        "fixture",
        {},
    )
    recipe = {}
    outer, slots = inherited.join(inside, [], recipe, meta, layers)
    xyz = validate_mesh(outer.mesh, len(slots))
    dims = np.array(meta["coreM"])
    occupied = mf.Manifold.cube(dims).translate(-dims * [0.5, 0.5, 0])
    assert all((s ^ occupied).is_empty() for s in solids(outer.mesh, xyz))
    obj.update(
        transform=metric, geometry=dict(architecture=recipe), materialSlots=slots
    )
    _, _, after = static_building.envelope(data, obj, outer)
    assert static_building.verify(before, after) < 1e-7


def test_open_court_and_tapered_roof_are_not_solid_room_blocks():
    court = mf.Manifold.cube((14, 14, 6)) - mf.Manifold.cube((5, 5, 8)).translate(
        (4, 4, -1)
    )
    roof = mf.Manifold.cylinder(8, 10, 2)
    assert inherited._solid_core(court) is None
    assert inherited._solid_core(roof) is None


def test_choose_hall_over_spire_and_reserve_requested_floors():
    hall = (np.zeros(3), np.array([22, 16, 6]))
    shaft = (np.zeros(3), np.array([6, 6, 85]))
    tall = (np.zeros(3), np.array([11, 10, 42]))
    use = venue.brief("公共浴场")
    choices = [shaft, hall, tall]
    assert inherited._usable_core(choices, use, "补全内部") is hall
    assert inherited._usable_core(choices, use, "分成九层") is tall
    assert inherited._usable_core(choices, None, "增加12层") is tall


def test_tall_shallow_shell_has_gaps_in_allowed_floor_counts():
    choices = inherited.partition_levels([14, 7, 30])
    assert choices["flat"] == [1, 9, 10]
    assert 8 in choices["hip"]
    assert inherited.partition_levels([14, 7, 30], sheltered=True)["flat"] == [1]


def test_legacy_name_inherits_its_own_use_and_respects_renaming(monkeypatch):
    data, obj, asset = hall("bath")
    obj["name"] = "城邦公共图书馆"
    assert static_building.original_use(data, obj, asset) == "图书馆"
    obj["name"] = "东岸地标"
    assert "浴场" in static_building.original_use(data, obj, asset)
    flow = SimpleNamespace(builder=True, run=None)

    class ReadBrief(Exception):
        pass

    def inspect(run, role, action, guide, context, check):
        assert role == "A"
        assert context["venue"]["kind"] == "bath"
        assert "前工业" in context["exterior"]["style"]
        assert context["outerSizeM"][2] == 10
        assert context["sizeM"][2] < 5
        assert context["maxPartitionLevels"] == 1
        assert context["usableBoundsM"]["multiple"] is None
        raise ReadBrief

    monkeypatch.setattr(object_edit.composition, "propose", inspect)
    with pytest.raises(ReadBrief):
        object_edit.upgrade(flow, "完善里面的布局", data, obj, asset)


def test_non_urban_venue_and_scope():
    assert static_building.building(dict(kind="item_a", name="公共浴场"), "Compose-1")
    assert not static_building.building(
        dict(kind="item_bench", name="公共浴场长凳"), "Compose-1"
    )
    assert static_building.wants_interior("完善里面的布局")
    assert not static_building.wants_interior("把大楼往里面挪一米")
    assert not static_building.wants_interior("不要改里面的布局，只改外观")
