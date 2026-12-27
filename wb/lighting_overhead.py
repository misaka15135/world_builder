"""LightingOverhead-1. Isolated Mesh-1 vertical samples, local ENU metres."""

import numpy as np

from . import components
from .common import canonical, digest, require, vector
from .parametric.kit import EDIT_COLORS, surface

VERSION = "LightingOverhead-1"


def _vertical(tri, xy):
    """Z intersections with a vertical line. Skip zero XY area faces."""
    a = tri[:, 0]
    u, v = tri[:, 1] - a, tri[:, 2] - a
    x, y = (xy - a[:, :2]).T
    det = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
    ok = np.abs(det) > 1e-12
    denom = np.where(ok, det, 1)
    s = (x * v[:, 1] - y * v[:, 0]) / denom
    t = (y * u[:, 0] - x * u[:, 1]) / denom
    inside = ok & (s >= -1e-9) & (t >= -1e-9) & (s + t <= 1 + 1e-9)
    return np.where(inside, a[:, 2] + s * u[:, 2] + t * v[:, 2], np.nan)


def _samples(mesh, targets, emitters):
    spans = mesh["components"]["spans"]
    tri = np.reshape(mesh["positions"], (-1, 3))[np.reshape(mesh["indices"], (-1, 3))]
    leaves = {k: slice(i // 3, (i + n) // 3) for k, (i, n) in spans.items()}
    samples = {path: [] for path in targets}
    for key, lamp in emitters.items():
        vertices = tri[leaves[key]].reshape(-1, 3)
        xy = (vertices.min(axis=0)[:2] + vertices.max(axis=0)[:2]) / 2
        z = _vertical(tri, xy)
        hits = z[leaves[key]]
        lamp["xyM"] = xy.tolist()
        lamp["bottomM"] = float(np.nanmin(hits)) if np.isfinite(hits).any() else None
        if lamp["bottomM"] is None:
            continue
        for path in targets:
            heights = z[leaves[path]]
            if not np.isfinite(heights).any():
                continue
            top = float(np.nanmax(heights))
            gap = lamp["bottomM"] - top
            if gap <= 1e-6:
                continue
            blocked = (z > top + 1e-6) & (z < lamp["bottomM"] - 1e-6)
            samples[path].append(
                dict(
                    emitter=key,
                    surfaceM=top,
                    gapM=gap,
                    blockers=[
                        k for k, section in leaves.items() if blocked[section].any()
                    ],
                )
            )
    return samples


def measure(built, targets, *, materials=None):
    """Read actual geometry and emission. The caller supplies the target leaf paths."""
    c, asset, slots, _ = built
    require(
        digest(canonical(asset.mesh)) == asset.id and set(slots) <= EDIT_COLORS,
        "需要未变的纯色实物和材质槽",
    )
    bound = components.attach(c, asset)
    mesh = bound.mesh
    require(
        ("components" not in asset.mesh or asset.id == bound.id)
        and all(
            0 <= p["slot"] < len(slots) and p["name"].endswith("/" + slots[p["slot"]])
            for p in mesh["parts"]
        ),
        "构件绑定或材质槽已变",
    )
    require(
        isinstance(targets, (list, tuple))
        and targets
        and all(isinstance(k, str) and k in c.index.paths for k in targets)
        and len(set(targets)) == len(targets),
        "需要明确且不重复的目标叶件",
    )
    if materials is None:
        palette = {k: surface(k) for k in slots}
    else:
        palette = {m["id"]: m for m in materials}
        require(
            len(palette) == len(materials) and set(slots) <= palette.keys(),
            "源材质缺失或重复",
        )
    emission = {k: palette[k].get("emissive", [0, 0, 0]) for k in slots}
    require(
        all(
            vector(rgb) and min(rgb) >= 0 and max(rgb) <= 1 for rgb in emission.values()
        ),
        "发光必须为线性 RGB",
    )
    emitters = {
        path: dict(material=cell[2], emissive=emission[cell[2]])
        for path, cell in zip(c.index.paths, c.cells)
        if any(emission[cell[2]])
    }
    return dict(
        version=VERSION,
        inputAsset=asset.id,
        sourceAsset=bound.id,
        materials="WIR" if materials is not None else "kit",
        materialHash=digest(canonical([palette[k] for k in slots])),
        units="building local ENU m, linear RGB 0..1",
        emitters=emitters,
        targets=_samples(mesh, targets, emitters),
        limits="发光叶包围盒中心竖线与目标实物的交点，blockers 为中间遮挡叶。仅本建筑。无命中不能推断无灯，命中不能证明照度、可读、用途或需要增设灯具。",
    )
