"""MapBuildings-1. Static WIR exteriors, ENU metres, street front -Y, ground Z=0."""

from functools import partial

import numpy as np

from wb.common import require
from wb.parametric.kit import Mesh

from . import city_buildings, frontier_buildings, historic_buildings, street_buildings
from .building_parts import ACCENTS
from .streetscape import TRADITIONAL

# Width and depth include all awnings, eaves, boardwalks and equipment.
FOOTPRINTS = {
    "tower": ((22, 19), (26, 21), (22, 22)),
    "apartment": ((18, 13), (22, 14), (17, 15)),
    "shop": ((10, 8), (13, 9), (11, 9)),
    "warehouse": ((22, 16), (25, 18), (23, 16)),
    "neonTower": ((23, 20), (27, 22), (23, 22)),
    "neonBlock": ((15, 11), (19, 13), (16, 12)),
    "market": ((5, 4), (6, 4), (5, 5)),
    "station": ((24, 14), (28, 16), (26, 15)),
    "saloon": ((10, 9), (13, 10), (11, 9)),
    "cabin": ((8, 7), (9, 8), (8, 8)),
    "barn": ((11, 13), (14, 15), (12, 14)),
    "mine": ((14, 12), (16, 13), (15, 12)),
    "guildHouse": ((8, 12), (10, 13), (9, 14)),
    "guildShop": ((9, 13), (11, 14), (10, 12)),
    "guildHall": ((12, 15), (15, 17), (13, 16)),
    "croft": ((8, 10), (10, 12), (9, 11)),
    "terraceHouse": ((10, 12), (12, 14), (11, 13)),
    "eaveHouse": ((12, 13), (15, 14), (13, 12)),
}

_BUILDERS = {
    "tower": city_buildings.tower,
    "apartment": city_buildings.apartment,
    "shop": street_buildings.shop,
    "warehouse": street_buildings.warehouse,
    "neonTower": partial(city_buildings.tower, neon=True),
    "neonBlock": street_buildings.neon_block,
    "market": street_buildings.market,
    "station": city_buildings.station,
    "saloon": frontier_buildings.saloon,
    "cabin": frontier_buildings.cabin,
    "barn": frontier_buildings.barn,
    "mine": frontier_buildings.mine,
    **{k: partial(historic_buildings.front, kind=k) for k in TRADITIONAL},
}


def building(kind: str, variant: int) -> tuple[Mesh, list[float]]:
    """Build a fresh prototype and its exact [X,Y,Z] extent in metres."""
    require(isinstance(kind, str) and kind in FOOTPRINTS, "未知地图建筑类型")
    require(type(variant) is int and 0 <= variant < 3, "地图建筑变体须为 0、1 或 2")
    w, d = FOOTPRINTS[kind][variant]
    m = Mesh()
    _BUILDERS[kind](m, w, d, variant)
    points = np.vstack([p for blocks in m.blocks.values() for p, _, _ in blocks])
    require(ACCENTS[kind][variant] in m.blocks, "地图建筑缺少指定主色")
    require(
        np.array_equal(points.min(0), [-w / 2, -d / 2, 0])
        and np.array_equal(points.max(0)[:2], [w / 2, d / 2]),
        "地图建筑越过地块边界",
    )
    return m, [w, d, float(points[:, 2].max())]
