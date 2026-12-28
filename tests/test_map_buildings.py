"""GameMap-1 exterior prototypes, local ENU metres. No network or map assembly."""

import numpy as np
import pytest

from wb.common import Invalid
from wb.game_map.buildings import ACCENTS, FOOTPRINTS, building
from wb.geometry import validate_mesh
from wb.parametric.kit import COLORS, Mesh, World, surface
from wb.scene import solids

HEIGHTS = {
    "tower": (50, 112),
    "apartment": (16, 33),
    "shop": (4, 11),
    "warehouse": (8, 13),
    "neonTower": (65, 128),
    "neonBlock": (15, 29),
    "market": (3, 4.5),
    "station": (8, 12),
    "saloon": (7, 11),
    "cabin": (5, 8),
    "barn": (8, 14),
    "mine": (14, 22),
    "guildHouse": (9, 16),
    "guildShop": (9, 17),
    "guildHall": (8, 16),
    "croft": (6, 10),
    "terraceHouse": (5, 14),
    "eaveHouse": (6, 14),
}


def _assert_attached(parts, kind):
    """Follow real WIR solid contacts from the foundation to each small detail."""
    bodies = [piece for group in parts for piece in group.decompose()]
    bounds = np.array([piece.bounding_box() for piece in bodies])
    lo, hi = bounds[:, :3], bounds[:, 3:]
    w, d, h = (hi - lo).T
    # Only the exterior face is modelled. Doors, sales counters and the ore
    # cart must be on the south side so the parcel solver can turn them to the road.
    if kind == "mine":
        feature = (w > 1.2) & (d > 1.2) & (h > 0.5) & (hi[:, 2] < 2.1)
    elif kind == "market":
        feature = (w > 3) & (d > 0.6) & (lo[:, 2] < 0.4) & (hi[:, 2] > 0.9)
    else:
        feature = (w > 0.8) & (d < 0.4) & (lo[:, 2] < 0.55) & (hi[:, 2] > 2.35)
    assert (feature & (hi[:, 1] < 0)).any()
    reach = (lo[:, None] <= hi[None, :] + 1e-6).all(axis=2)
    candidates = reach & reach.T
    attached = lo[:, 2] < 1e-6
    queue = list(np.flatnonzero(attached))
    while queue:
        i = queue.pop()
        for j in np.flatnonzero(candidates[i] & ~attached):
            if bodies[i].min_gap(bodies[j], 0.01) <= 1e-5:
                attached[j] = True
                queue.append(j)
    assert attached.all(), bounds[~attached]


def test_complete_map_building_catalog():
    assert ACCENTS.keys() == FOOTPRINTS.keys() == HEIGHTS.keys()
    for kind in HEIGHTS:
        assert len(FOOTPRINTS[kind]) == len(ACCENTS[kind]) == 3
        assert len(set(FOOTPRINTS[kind])) == 3


@pytest.mark.parametrize("kind", HEIGHTS)
@pytest.mark.parametrize("variant", range(3))
def test_building_placement_materials_and_solids(kind, variant):
    mesh, size = building(kind, variant)
    assert isinstance(mesh, Mesh)
    asset, slots = mesh.pack(f"{kind}_{variant}", "game")
    data = asset.mesh
    xyz = validate_mesh(data, len(slots))
    width, depth = FOOTPRINTS[kind][variant]
    floor, ceiling = HEIGHTS[kind]
    assert size == asset.parameters["size"]
    assert np.array_equal(xyz.min(0), [-width / 2, -depth / 2, 0])
    assert np.array_equal(xyz.max(0), [width / 2, depth / 2, size[2]])
    assert floor < size[2] < ceiling
    assert 5 <= len(slots) <= 10 and set(slots) <= COLORS.keys()
    assert ACCENTS[kind][variant] in slots
    if kind in ("neonTower", "neonBlock", "market"):
        assert surface(ACCENTS[kind][variant])["emissive"]
    # Tall, setback skyline pieces have a separate allowance for their crowns.
    limit = 3500 if kind in ("tower", "neonTower") else 2500
    assert 500 <= len(data["indices"]) // 3 <= limit
    assert np.unique(xyz[:, 2]).size >= 24
    _assert_attached(solids(data, xyz), kind)


def test_placed_buildings_share_geometry_with_independent_accents():
    world = World("WIR", [50, 40, 30], "MapBuildings-1")
    world.namespace = "game"
    shop, _ = building("shop", 0)
    world.define("shop_0", shop)
    key = ACCENTS["shop"][0]
    world.put("shop_0", [8, 15, 0], "world", colors={key: "ochre"})
    world.put("shop_0", [24, 15, 0], "world", colors={key: "red"})
    scene = world.scene()
    a, b = scene.data["objects"][-2:]
    assert a["assetRef"] == b["assetRef"] and len(scene.assets) == 1
    slot = list(shop.blocks).index(key)
    assert (a["materialSlots"][slot], b["materialSlots"][slot]) == ("ochre", "red")


def test_rebuild_is_deterministic_and_independently_editable():
    a, _ = building("neonBlock", 2)
    b, _ = building("neonBlock", 2)
    assert a.buffers() == b.buffers()
    del a.blocks[ACCENTS["neonBlock"][2]]
    assert ACCENTS["neonBlock"][2] in b.blocks


@pytest.mark.parametrize(
    "kind,variant",
    [
        ("villa", 0),
        ("tower", -1),
        ("station", 3),
        ("market", True),
        ("shop", 1.0),
    ],
)
def test_unknown_buildings_and_variants_are_rejected(kind, variant):
    with pytest.raises(Invalid):
        building(kind, variant)
