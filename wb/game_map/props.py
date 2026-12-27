"""MapProps-1. Original static street furniture, scenery and vehicles.

Right-handed local ENU in metres, Z=0 at contact, XY origin at footprint centre.
Equipment faces -Y, vehicles travel along +X. No rigging, collision or animation.
"""

import numpy as np

from wb.common import require
from wb.parametric.kit import Mesh

SIZES = {
    "pine": (5, 5, 11),
    "oak": (8, 7.5, 8.6),
    "palm": (6, 6, 9),
    "scrub": (2.2, 1.55, 1.3),
    "cactus": (2.4, 1.2, 4.8),
    "rock": (3.6, 2.9, 2.2),
    "spire": (32, 27, 48),
    "wagon": (4.6, 2.25, 2.9),
    "windmill": (5.8, 4, 12.2),
    "fence": (4, 0.28, 1.45),
    "container": (6.06, 2.44, 2.59),
    "crane": (40, 16, 34),
    "boat": (10.6, 3.8, 4),
    "car": (4.6, 1.95, 1.55),
    "truck": (8.6, 2.6, 3.55),
    "neonCar": (4.8, 2, 1.32),
    "lamp": (0.45, 1.95, 6.4),
    "neonLamp": (0.6, 1.45, 5.6),
    "signal": (0.62, 0.66, 4.5),
    "stall": (3.8, 2.7, 2.85),
    "bench": (2.05, 0.78, 0.95),
    "utility": (3.2, 0.65, 8.4),
    "billboard": (8, 1.55, 7.3),
    "waterTower": (6, 6, 13),
    "cargo": (3.8, 2.5, 2.6),
}


def prop(kind: str, variant: int) -> tuple[Mesh, list[float]]:
    """Return an independently editable prototype with fixed measured extents."""
    require(kind in SIZES and type(variant) is int, "地图道具或变体编号无效")
    if kind in ("pine", "oak", "palm", "scrub", "cactus", "rock", "spire"):
        from .prop_nature import BUILD
    elif kind in ("car", "truck", "neonCar", "boat", "wagon"):
        from .prop_transport import BUILD
    elif kind in ("waterTower", "crane", "cargo", "windmill", "container", "fence"):
        from .prop_industry import BUILD
    else:
        from .prop_street import BUILD
    m = Mesh()
    BUILD[kind](m, variant)
    size = np.asarray(SIZES[kind], float)
    xyz = np.vstack([v for group in m.blocks.values() for v, _, _ in group])
    low, high = xyz.min(0), xyz.max(0)
    origin = (low + high) / 2
    origin[2] = low[2]
    scale = size / (high - low)
    # Preserve exact footprint promises for the site solver after shaping
    # asymmetric crowns, jibs and hulls. Transform normals by inverse transpose.
    for group in m.blocks.values():
        for v, _, normals in group:
            v[:] = np.round((v - origin) * scale, 6)
            normals /= scale
            normals /= np.linalg.norm(normals, axis=1)[:, None]
    return m, size.tolist()
