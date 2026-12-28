"""MapChambers-1. WIR exterior and retained interior checks, local ENU metres."""

from functools import lru_cache
from types import SimpleNamespace

import numpy as np
import pytest

from wb import inherited, retrofit
from wb.common import Invalid
from wb.game_map import chambers
from wb.game_map.buildings import building
from wb.scene import trs

LEVELS = {
    "tower": (15, 21, 25),
    "neonTower": (19, 25, 29),
    "apartment": (5, 7, 9),
    "shop": (1, 2, 1),
    "neonBlock": (3, 5, 4),
    "station": (1, 1, 1),
    "warehouse": (1, 1, 1),
    "saloon": (2, 2, 2),
    "cabin": (1, 1, 1),
    "barn": (1, 1, 1),
    "guildHouse": (2, 3, 2),
    "guildShop": (2, 2, 3),
    "guildHall": (1, 2, 1),
    "croft": (1, 1, 1),
    "terraceHouse": (1, 3, 2),
    "eaveHouse": (1, 2, 2),
}


@lru_cache(None)
def template(kind, v):
    mesh, size = building(kind, v)
    asset, slots = mesh.pack(f"{kind}_{v}", "game")
    return asset, slots, size


def example(kind, v):
    asset, slots, size = template(kind, v)
    obj = dict(
        id="target",
        name=kind,
        kind="item_" + kind,
        parentId=None,
        geometry={"type": "instance"},
        transform=trs([0, 0, 0]),
        materialSlots=slots,
        assetRef=asset.id,
    )
    return obj, asset, size


@pytest.mark.parametrize("kind", LEVELS)
@pytest.mark.parametrize("v", range(3))
def test_main_volume_and_frontage_with_extreme_lot_scales(kind, v):
    obj, asset, size = example(kind, v)
    assert chambers.supports(obj, asset)
    row = chambers.measure({}, obj, asset)
    assert row["outerLevels"] == LEVELS[kind][v]
    assert row["use"] == chambers.original_use(obj, asset)
    assert row["frontXY"] == [0, -1]
    lo, hi = np.asarray(row["boundsM"])
    assert np.all(hi - lo < size)
    assert 0.1 < lo[2] < 0.5 and hi[2] < size[2]
    assert row["floorM"] >= row["baseM"]
    assert row["entrance"] and row["entranceDepthM"] > 0.3
    assert abs(row["doorX"]) + row["doorWidthM"] / 2 < (hi[0] - lo[0]) / 2 - 0.14
    # Parcel clamps must protect against low intensity, dense frontage and
    # tall marker towers before the street index is populated.
    for xy, height in ((0.48, 0.45), (0.48, 4), (1.45, 1.6), (1, 1)):
        scale, ratio = chambers.construction_scale(kind, v, xy, height)
        room = retrofit.map_room({}, obj, asset, [scale, scale, scale * ratio])
        assert room["entrance"] and room["doorWidthM"] >= 0.9
        assert room["recommended"] >= min(12, LEVELS[kind][v])
        assert room["coreM"][2] / room["recommended"] >= 2.8


@pytest.mark.parametrize("kind", ["mine", "market", "pine"])
def test_open_or_unknown_structure_is_not_assumed_to_be_rooms(kind):
    obj = dict(kind="item_" + kind)
    asset = SimpleNamespace(tool=f"game.{kind}_1")
    assert chambers.measure({}, obj, asset) is None
    assert chambers.construction_scale(kind, 1, 0.67, 1.7) == (0.67, 1.7)


def test_existing_cabin_matches_real_post_and_finish_height_without_rescaling():
    obj, asset, _ = example("cabin", 0)
    row = chambers.measure({}, obj, asset)
    assert row["doorX"] == pytest.approx(-1.01)
    assert row["baseM"] == pytest.approx(0.353)
    assert row["floorM"] == pytest.approx(0.45)
    assert np.ptp(row["boundsM"], axis=0) == pytest.approx([6.94, 4.44, 3.19])
    room = retrofit.map_room({}, obj, asset, [1, 1, 0.94])
    assert room["levels"] == [1] and 2.80 <= room["coreM"][2] < 2.85
    tiny = retrofit.map_room({}, obj, asset, [0.85, 0.85, 0.85])
    assert tiny["levels"] == []
    with pytest.raises(Invalid):
        retrofit.map_room({}, obj, asset, [0.85, 0.85, 0.85], "布置卧室")


def test_requested_storeys_match_physical_plates_and_keep_upper_tiers():
    obj, asset, size = example("tower", 2)
    floor = chambers.measure({}, obj, asset, "只装修首层")
    third = chambers.measure({}, obj, asset, "内部改为三层办公楼")
    assert floor["levels"] == 1 and floor["boundsM"][1][2] == pytest.approx(4.94)
    assert third["levels"] == third["suggestedLevels"] == 3
    assert third["boundsM"][1][2] == pytest.approx(5.42 + 2 * 3.46)
    assert third["boundsM"][1][2] < size[2] / 4
    assert third["entranceDepthM"] > floor["entranceDepthM"]


def test_entrance_uses_true_parent_heading_and_off_centre_gate():
    obj, asset, _ = example("warehouse", 0)
    obj["parentId"] = "group"
    obj["transform"]["scale"] = [0.9, 0.8, 1.1]
    parent = dict(id="group", transform=trs([55, 77, 12], np.pi / 2))
    parent["transform"]["scale"] = [2, 2, 2]
    row = chambers.measure(dict(objects=[parent, obj]), obj, asset)
    assert row["frontXY"] == pytest.approx([1, 0])
    assert row["doorX"] == pytest.approx(8 * 1.8)
    assert row["entranceDepthM"] == pytest.approx(0.565 * 1.6)
    # Precomputed scale avoids traversing thousands of unrelated instances.
    fast = chambers.measure({}, obj, asset, scale=[1.8, 1.6, 2.2])
    assert "frontXY" not in fast
    assert fast["boundsM"] == row["boundsM"]
    parent["parentId"] = "target"
    with pytest.raises(Invalid):
        chambers.measure(dict(objects=[parent, obj]), obj, asset)


@pytest.mark.parametrize(
    ("kind", "v"),
    [
        ("cabin", 2),
        ("station", 0),
        ("neonTower", 1),
        ("guildHouse", 1),
        ("guildShop", 2),
        ("guildHall", 0),
        ("croft", 0),
        ("eaveHouse", 2),
        ("terraceHouse", 1),
    ],
)
def test_cut_retains_full_exterior_dimensions_and_the_front_threshold(kind, v):
    obj, asset, size = example(kind, v)
    scene = dict(objects=[obj], rootId=obj["id"], settings={"generator": "GameMap-1"})
    metric = {}
    original = asset.data
    meta, layers = inherited.carve(scene, obj, asset, metric, "首层做接待")
    room = meta["infill"]
    xyz = np.concatenate([np.asarray(layer[1]).reshape(-1, 3) for layer in layers])
    assert np.ptp(xyz, axis=0) == pytest.approx(size, abs=1e-5)
    assert np.min(xyz[:, 2]) + room["originM"][2] == pytest.approx(0)
    door = np.asarray(room["doorM"])
    assert door[1, 2] - 0.16 == pytest.approx(2.25)
    assert np.mean(door[:, 0]) == pytest.approx(room["doorX"])
    assert asset.data == original
