"""SurfaceMap-1. Static WIR-C2 sRGB albedo, repeats per local metre, UV0.

Dominant-axis projection is intended for native hard surfaces. Curves can
show seams. External glTF materials, existing maps and shared materials in
a previously committed scene are not modified.
"""

from collections import defaultdict
from functools import lru_cache
from io import BytesIO

import numpy as np
from PIL import Image

from wb.common import digest
from wb.project import Texture

VERSION = "SurfaceMap-1"
WOODS = {"oak", "maple", "ash", "birch", "walnut", "mahogany", "ebony", "cherry"}
STONE = {"marble", "black_marble"}


def project_uv(mesh):
    """Local ENU box projection, one horizontal and one vertical repeat per metre."""
    x, y, z = np.reshape(mesh["positions"], (-1, 3)).T
    nx, ny, nz = np.abs(np.reshape(mesh["normals"], (-1, 3))).T
    flat = nz >= np.maximum(nx, ny)
    u = np.where(flat | (ny >= nx), x, y)
    v = np.where(flat, -y, -z)
    return np.column_stack((u, v)).round(6).ravel().tolist()


@lru_cache(maxsize=8)
def pattern(kind):
    """Deterministic seamless scalar modulation in sRGB. No external imagery."""
    n = 512
    rng = np.random.default_rng(740)
    b, a = np.mgrid[:n, :n]
    x, y = (a + 0.5) / n, (b + 0.5) / n
    u, v = 2 * np.pi * x, 2 * np.pi * y
    grain = rng.normal(0, 3, (n, n))
    if kind == "brick":
        # Stretcher bond. Four 250 mm brick lengths per metre,
        # 12 rows vertically with an approximately 9 mm recessed mortar line.
        row = np.floor(12 * y).astype(int)
        horizontal = 4 * x + 0.5 * (row % 2)
        col = np.floor(horizontal).astype(int) % 4
        dx = np.minimum(horizontal % 1, 1 - horizontal % 1) * 0.25
        dy = np.minimum(12 * y % 1, 1 - 12 * y % 1) / 12
        edge = np.minimum(dx, dy) + grain * 0.00014
        gain = rng.uniform(211, 252, (12, 4))[row, col]
        face = gain + 3 * np.sin(3 * u + 7 * v) + grain * 1.8
        mortar = np.clip((0.0055 - edge) / 0.002, 0, 1)
        value = face * (1 - mortar) + (137 + grain) * mortar
        value += 12 * ((edge > 0.0055) & (edge < 0.007) & (12 * y % 1 < 0.5))
    elif kind in ("granite", "grass", "ripple"):
        # Periodic grains at several scales. A single shared map per family
        # leaves the response to colour edits and lamplight with the material.
        field = np.zeros_like(grain)
        for cells, weight in ((7, 3), (18, 4), (42, 5), (130, 6)):
            samples = rng.normal(0, weight, (cells, cells))
            px, py = x * cells, y * cells
            dx, dy = px % 1, py % 1
            ix, iy = px.astype(int), py.astype(int)
            jx, jy = (ix + 1) % cells, (iy + 1) % cells
            field += (samples[iy, ix] * (1 - dx) + samples[iy, jx] * dx) * (1 - dy) + (
                samples[jy, ix] * (1 - dx) + samples[jy, jx] * dx
            ) * dy
        if kind == "granite":
            value = 241 + field * 0.85 + grain * 2.7 - 17 * (grain < -5.5)
        elif kind == "grass":
            blades = np.sin(86 * u + 15 * v + field * 0.85)
            value = 224 + field * 1.95 + grain * 4.2 + blades * 15
        else:
            waves = np.sin(
                u * 3 + v * 7 + 0.85 * np.sin(u * 2 - v * 4)
            ) + 0.45 * np.sin(2 * u - 13 * v)
            value = 229 + 12 * waves + 10 * np.sin(u * 5 + v * 18 + waves) + field * 0.5
    elif kind == "wood":
        wave = (
            2 * np.sin(2 * u + 3 * v)
            + 0.7 * np.sin(u - 11 * v)
            + 0.34 * np.sin(5 * u - v)
        )
        pores = (0.5 + 0.5 * np.sin(70 * v + wave)) ** 4
        grainline = 6 * np.sin(25 * v + wave * 0.42) + 4 * np.sin(113 * v + wave)
        value = 243 + grain + grainline - 19 * pores
    else:
        swirl = (
            0.52 * np.sin(2 * u + v)
            + 0.16 * np.sin(7 * u - 4 * v)
            + 0.045 * np.cos(23 * v + 11 * u)
        )
        vein = np.abs(np.sin(2 * u + v + swirl + 0.07 * np.sin(39 * u + 11 * v)))
        threads = np.exp(-vein * 43) + 0.23 * np.exp(-vein * 8)
        body = 5 * np.cos(8 * v + 3 * u) + 3 * np.sin(8 * u + swirl) + 0.48 * grain
        value = (
            211 + body + 57 * threads
            if kind == "black_marble"
            else 248 + body - 67 * threads
        )
    buf = BytesIO()
    Image.fromarray(np.clip(value, 0, 255).astype(np.uint8)).convert("RGB").save(
        buf, format="PNG"
    )
    return buf.getvalue()


def bind(value, previous=None):
    """Attach a map only to a new material with compatible users."""
    data = value.data
    cfg = data["settings"]
    if cfg.get("generator") != "Compose-1":
        return
    plan = cfg.get("parametric", {}).get("plan", {})
    indoor = plan.get("environment") == "indoor"
    old = {m["id"] for m in previous["materials"]} if previous else set()
    users = defaultdict(set)
    for o in data["objects"]:
        if not o.get("assetRef"):
            continue
        for key in (*o["materialSlots"], *o["geometry"].get("partColors", {}).values()):
            users[key].add(o["assetRef"])
    for row in data["materials"]:
        key = row["id"]
        if (
            key in old
            or not users[key]
            or "baseColorTextureId" in row
            or "externalPbr" in row
        ):
            continue
        base = key.removeprefix("light_").removeprefix("dark_")
        outdoor = bool(plan.get("publicSpace"))
        kind = "wood" if (indoor or outdoor) and base in WOODS else base
        if outdoor:
            kind = {
                "turf": "grass",
                "paving": "granite",
                "stone": "granite",
                "limestone": "granite",
                "water": "ripple",
            }.get(kind, kind)
        if kind not in STONE | {"brick", "wood"} and not (
            outdoor and kind in ("granite", "ripple", "grass")
        ):
            continue
        assets = [value.assets[ref] for ref in users[key]]
        if any(
            "uv0" not in a.mesh
            or "externalRef" in a.mesh
            or not a.tool.startswith("compose.")
            for a in assets
        ):
            continue
        payload = pattern(kind)
        uid = digest(payload)
        value.assets[uid] = Texture(
            payload,
            dict(
                id=uid,
                path="assets/" + uid + ".png",
                bytes=len(payload),
                mediaType="image/png",
                version=VERSION,
                units="px",
                axes="UV0",
                conversion="identity",
                source=dict(
                    tool="compose." + kind + "_albedo",
                    version=VERSION,
                    repeatM=[1, 1],
                    limits="静态底色贴图，按局部米投影。曲面可能有接缝，不含凹凸与位移。",
                ),
            ),
        )
        row["baseColorTextureId"] = uid
