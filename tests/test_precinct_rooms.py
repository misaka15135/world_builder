"""Precinct-1 instance binding, scaled room cuts and daylight. ENU metres."""

from copy import deepcopy

import numpy as np
import pytest

from wb import daylight, inherited, retrofit, static_building
from wb.common import Invalid
from wb.game_map.precinct_parts import build, section
from wb.scene import trs


def _scene(kind="hall", style="fortified"):
    size = [30, 17, 20]
    tag = "precinct" + kind.title()
    asset, slots = build(kind, size, style).pack(tag + "_1", "game")
    label = "主楼" if kind == "hall" else "侧翼厅"
    part = dict(kind=kind, name=label, sizeM=size, centerM=[29, 38], yaw=0)
    record = dict(
        version="Precinct-1", sizeM=[69, 80, 23], style=style, courts=1, parts=[part]
    )
    cfg = dict(version="GameMap-1", zones={"zone3": dict(precinct=record)})
    parent = dict(
        id="group_zone3", parentId=None, transform=trs([12, 35, 2], np.pi / 2)
    )
    obj = dict(
        id="target",
        name="改名后",
        kind="item_" + tag,
        geometry={"type": "instance"},
        assetRef=asset.id,
        materialSlots=slots,
        transform=trs([10, 20, 0]),
        parentId=parent["id"],
    )
    data = dict(
        rootId=parent["id"],
        objects=[parent, obj],
        settings=dict(generator="GameMap-1", parametric=cfg),
    )
    return data, obj, asset, part


@pytest.mark.parametrize("style", ["fortified", "palace", "cloister", "campus"])
@pytest.mark.parametrize("kind", ["hall", "wing"])
def test_scaled_cuts_keep_shape_and_follow_actual_windows(style, kind):
    data, obj, asset, part = _scene(kind, style)
    assert static_building.building(obj, "GameMap-1")
    scale = [1.03, 0.86, 1.06]
    obj["transform"]["scale"] = scale
    survey = inherited.survey(data, obj, asset, scale)
    eave, n = section(part["sizeM"], style)
    assert survey["coreM"] == pytest.approx(
        [
            (30 - 1.2) * scale[0] - 0.28,
            (17 - 1.2) * scale[1] - 0.28,
            eave * scale[2] - 0.18,
        ]
    )
    assert survey["recommended"] == n
    assert survey["entrance"]
    text = "保留外观，完善室内"
    faces = []
    meta, layers = inherited.carve(data, obj, asset, {}, text, survey_faces=faces)
    room = meta["infill"]
    assert room["use"] == part["name"] and room["selected"] == n
    room["daylight"] = daylight.schedule(faces, room, text)
    assert set(room["daylight"]["facades"]) == set(daylight.SIDES)
    assert min(room["daylight"]["glazedBays"].values()) >= n
    cuts = daylight.layout(faces, room, {}, {"positions": [], "indices": []})
    assert all(
        any(c["originalBay"] and c["level"] == i for c in cuts) for i in range(1, n + 1)
    )
    _, layers = inherited.carve(data, obj, asset, {}, text, windows=cuts)
    vertices = np.concatenate([np.array(layer[1]).reshape(-1, 3) for layer in layers])
    assert np.ptp(vertices, axis=0) == pytest.approx(
        np.array(part["sizeM"]) * scale, abs=1e-5
    )


def test_retrofit_reuses_only_selected_actual_storeys_and_respects_seal():
    data, obj, asset, part = _scene()
    full = retrofit.map_room(data, obj, asset, [1, 1, 1])
    lower = retrofit.map_room(data, obj, asset, [1, 1, 1], "一层改成接待厅，不开门")
    assert lower["selected"] == 1 and not lower["entrance"]
    assert lower["coreM"][2] == pytest.approx(full["coreM"][2] / full["recommended"])
    with pytest.raises(Invalid):
        retrofit.map_room(data, obj, asset, [1, 1, 1], "安排十六层")


@pytest.mark.parametrize("kind", ["wall", "gate", "tower"])
def test_outdoor_parts_are_never_offered(kind):
    data, obj, asset, _ = _scene(kind)
    assert not static_building.building(obj, "GameMap-1")
    assert retrofit.map_room(data, obj, asset, [1, 1, 1]) is None


def test_uses_actual_zone_size_style_and_geometry_hash():
    data, obj, asset, part = _scene()
    for change in [
        dict(parentId="group_zone2"),
        dict(kind="item_precinctWing"),
        dict(assetRef="missing"),
        dict(geometry={"external": True}),
    ]:
        assert retrofit.map_room(data, {**obj, **change}, asset, [1, 1, 1]) is None
    changed = deepcopy(data)
    changed["settings"]["parametric"]["zones"]["zone3"]["precinct"]["style"] = "palace"
    assert retrofit.map_room(changed, obj, asset, [1, 1, 1]) is None
    part["sizeM"][1] += 1
    assert retrofit.map_room(data, obj, asset, [1, 1, 1]) is None
    part["sizeM"][1] -= 1
    asset.mesh["positions"][7] += 0.2
    assert retrofit.map_room(data, obj, asset, [1, 1, 1]) is None


def test_repeated_wing_prototypes_keep_the_selected_original_role():
    data, obj, asset, part = _scene("wing", "cloister")
    zone = data["settings"]["parametric"]["zones"]["zone3"]
    zone["name"] = "山顶修道院"
    zone["precinct"]["parts"] = [dict(part, name="西藏书楼"), dict(part, name="东客舍")]
    data["settings"]["mapProgram"] = dict(
        court=dict(role="zone3", parts=["other", "target"])
    )
    room = retrofit.map_room(data, obj, asset, [1, 1, 1])
    assert room["use"] == "山顶修道院 · 东客舍"
