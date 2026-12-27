"""FacadeViews-1. Opaque construction boxes, building-local ENU m, HFOV degrees."""

from math import radians, tan

import numpy as np

from . import projection
from .common import canonical, digest, number, require
from .facade_screen import ROOT, TOOLS
from .parametric.kit import Mesh, surface
from .urban.observer import png

VERSION = "FacadeViews-1"
WIDTH = 480
LIMITS = (
    "仅壳体与屋顶构件包围盒，省略楼板、室内、场地和倒角。透空处天空色不能证明缺地。"
)


def openings(c):
    """Read physical sill/threshold and post bounds. Windows omit the door ordinal."""
    rows = {}
    for path, cell in zip(c.index.paths, c.cells):
        if not path.startswith(ROOT):
            continue
        name = path[len(ROOT) :].split("/")[0]
        tool = cell[1]
        row = rows.setdefault(name, {})
        if tool in ("sill", "threshold"):
            row.update(xM=cell[3], widthM=cell[6], lowM=round(cell[5] + cell[8] / 2, 6))
        elif tool == "shopPost":
            row["highM"] = round(cell[5] + cell[8] / 2, 6)
        elif tool == "canopy":
            row["highM"] = round(cell[5] - cell[8] / 2, 6)
    require("door1" in rows and len(rows) == c.p["bays"], "沿街开间不完整")
    return rows


def cameras(c, focus, angle):
    """The signed oblique angle is measured east from the south normal."""
    holes = openings(c)
    require(type(focus) is int and f"window{focus}" in holes, "选择现有焦点窗号")
    return poses_for(c, holes[f"window{focus}"]["xM"], angle)


def poses_for(c, x, angle):
    """Keep the same camera convention for a selected window or the door."""
    require(number(angle, -60, 60) and abs(angle) >= 20, "斜看角为正负20至60度")
    y = -c.d
    distance = max(3.0, c.size[0] * 0.66, min(c.size[2], 6) * 1.35)
    setback = max(3.6, abs(x) * 0.9)
    target = [x / 2, y, 1.65]
    return {
        "street": ([0, y - distance, 1.65], [0, y, min(3.0, c.pitch / 2)], 82),
        "oblique": (
            [x / 2 + setback * tan(radians(angle)), y - setback, 1.65],
            target,
            84,
        ),
        "entrance": ([0, y - 2.9, 1.65], [0, y, 1.55], 86),
    }


def observe(c, poses):
    """Measure projected voids with separate ID planes behind the wall, never in RGB."""
    cells = [v for v in c.cells if v[0] in ("shell", "roof")]
    cube = Mesh()
    cube.box("unit", [0, 0, 0], [1, 1, 1])
    v, f, _ = cube.blocks["unit"][0]
    xyz = np.array([cell[3:6] for cell in cells])
    dims = np.array([cell[6:9] for cell in cells])
    tri = (xyz[:, None, :] + dims[:, None, :] * v)[:, f]
    palette = {
        key: surface(key)["baseColor"][:3] for key in {cell[2] for cell in cells}
    }
    colors = np.repeat([palette[cell[2]] for cell in cells], len(f), axis=0)
    shaded = projection.shade(tri.reshape(-1, 3, 3), colors).reshape(
        len(cells), len(f), 3
    )
    blades = np.array(
        [
            cell[1] in TOOLS and path.startswith(ROOT + "window")
            for path, cell in zip(c.index.paths, c.cells)
            if cell[0] in ("shell", "roof")
        ]
    )
    pieces = [
        (name, tri[mask].reshape(-1, 3, 3), shaded[mask].reshape(-1, 3))
        for name, mask in (("shell", ~blades), ("screen", blades))
        if mask.any()
    ]
    targets = []
    for key, row in openings(c).items():
        bottom, top = row["lowM"], row["highM"]
        x, w = row["xM"], row["widthM"]
        y = -c.d + 0.321
        quad = np.array(
            [
                [x - w / 2, y, bottom],
                [x + w / 2, y, bottom],
                [x + w / 2, y, top],
                [x - w / 2, y, top],
            ]
        )
        targets.append((key, quad[[[0, 1, 2], [0, 2, 3]]], np.zeros((2, 3))))
    shots, frames = {}, {}
    for view, (eye, aim, fov) in poses.items():
        rgb, hits = projection.raster(pieces, eye, aim, WIDTH, fov)
        frames[view] = png(rgb)
        _, ids = projection.raster(pieces + targets, eye, aim, WIDTH, fov)
        counts = np.bincount(ids.ravel(), minlength=len(pieces) + len(targets) + 1)
        shots[view] = dict(
            imageHash=digest(frames[view]),
            screenPx=int((hits == 2).sum()),
            clearPx={
                t[0]: int(counts[i]) for i, t in enumerate(targets, len(pieces) + 1)
            },
        )
    return dict(
        version=VERSION,
        interiorStatus="pending",
        limits=LIMITS,
        shellHash=digest(canonical(cells)),
        widthPx=WIDTH,
        camerasMdeg=poses,
        views=shots,
    ), frames
