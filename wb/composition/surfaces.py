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

# One small map per surface family. Pigment, metallic response and lighting
# remain on the original WIR materials, including during recolouring.
_GAME = {
    **dict.fromkeys(WOODS | {"burr"}, "boarding"),
    **dict.fromkeys(("turf", "sward", "hay"), "meadow"),
    **dict.fromkeys(("clay", "sand", "loam", "trail_edge"), "gravel"),
    **dict.fromkeys(("stone", "cream", "ivory", "gray", "tile"), "render"),
    **dict.fromkeys(("asphalt", "slate"), "aggregate"),
    **dict.fromkeys(
        (
            "steel",
            "iron",
            "zinc",
            "teal",
            "red",
            "orange",
            "cobalt",
            "navy",
            "rust",
            "silver",
            "bronze",
            "copper",
            "brass",
            "patina",
        ),
        "coating",
    ),
    "paving": "pavers",
    "mist": "concrete",
    "limestone": "ashlar",
    "snow": "frost",
    "water": "ripple",
}
_GAME_MAPS = set(_GAME.values()) - {"ripple"}


def project_uv(mesh):
    """Local ENU box projection, one horizontal and one vertical repeat per metre."""
    x, y, z = np.reshape(mesh["positions"], (-1, 3)).T
    nx, ny, nz = np.abs(np.reshape(mesh["normals"], (-1, 3))).T
    flat = nz >= np.maximum(nx, ny)
    u = np.where(flat | (ny >= nx), x, y)
    v = np.where(flat, -y, -z)
    return np.column_stack((u, v)).round(6).ravel().tolist()


@lru_cache(maxsize=1)
def _fields():
    """One metre torus. Smooth interpolation wraps over both tile boundaries."""
    n = 256
    rng = np.random.default_rng(11871)
    y, x = (np.indices((n, n), dtype=np.float32) + 0.5) / n

    def field(cols, rows):
        grid = rng.standard_normal((rows, cols), dtype=np.float32)

        def axis(t, count):
            p = t * count
            i = p.astype(int)
            f = p - i
            return i, (i + 1) % count, f * f * (3 - 2 * f)

        a, b, u = axis(x, cols)
        c, d, v = axis(y, rows)
        return (
            (grid[c, a] * (1 - u) + grid[c, b] * u) * (1 - v)
            + (grid[d, a] * (1 - u) + grid[d, b] * u) * v
        ).astype(np.float32)

    return (
        x,
        y,
        field(5, 5),
        field(17, 17),
        field(57, 57),
        field(165, 165),
        field(6, 34),
        field(83, 8),
        rng.standard_normal((n, n), dtype=np.float32),
    )


def _game_pattern(kind):
    """UV0 at four millimetres per texel. All relief is painted albedo."""
    x, y, cloud, wear, grit, dust, wind, drips, grain = _fields()
    u, v = 2 * np.pi * x, 2 * np.pi * y
    pores = np.maximum(0, grit + 0.6 * dust - 1.25)
    if kind in ("pavers", "concrete", "ashlar"):
        # Staggered sidewalk pavers, scored concrete and coursed limestone.
        cols, rows, joint, contrast = {
            "pavers": (2, 4, 0.006, 95),
            "concrete": (1, 1, 0.005, 70),
            "ashlar": (2, 4, 0.005, 62),
        }[kind]
        ty = y * rows
        row = ty.astype(int)
        tx = x * cols + 0.5 * (row % 2)
        gain = np.random.default_rng(191).uniform(-11, 9, (rows, cols))[
            row, tx.astype(int) % cols
        ]
        dx = (0.5 - np.abs(tx % 1 - 0.5)) / cols
        dy = (0.5 - np.abs(ty % 1 - 0.5)) / rows
        edge = np.minimum(dx, dy) + (0.0015 if kind == "ashlar" else 0.0008) * (
            grit + dust
        )
        seam = np.clip((joint + 0.002 - edge) / 0.004, 0, 1)
        bevel = np.where(np.where(dx < dy, tx, ty) % 1 < 0.5, 17, -16)
        lip = np.clip(1 - np.abs(edge - joint - 0.004) / 0.004, 0, 1)
        value = (
            232
            + gain
            + 6 * cloud
            + 6 * wear
            + 7 * grit
            + 6 * dust
            + grain * 5
            - 25 * pores
        )
        value += lip * bevel - seam * contrast
    elif kind == "aggregate":
        value = (
            230 + 7 * cloud + 6 * wear + 10 * grit + 13 * dust + 9 * grain - 35 * pores
        )
    elif kind == "gravel":
        grains = np.clip((grit + 0.29 * dust - 0.83) * 2.9, 0, 1)
        shadow = np.roll(grains, (1, 1), axis=(0, 1))
        value = (
            231
            + 6 * wind
            + 8 * cloud
            + 11 * wear
            + 12 * dust
            + 7 * grain
            + 22 * grains
            - 48 * shadow
        )
    elif kind == "frost":
        # Wind-packed drifts with a narrow lee shadow and scattered crystals.
        drift = np.sin(
            7 * v + 2 * u + 1.7 * np.sin(u * 2 - v) + 0.58 * wind + 1.75 * cloud
        )
        crust = np.maximum(0, drift) ** 5 * np.clip(
            0.58 + 0.37 * wear + 0.21 * wind, 0, 1
        )
        value = (
            246 + 7 * cloud + 9 * wind + 5 * dust + grain * 4 - 24 * crust - 11 * pores
        )
    elif kind == "meadow":
        # Bent blades, small tufts and patches of lighter dry growth.
        blades = np.sin(76 * u + 11 * v + 2.36 * wear + 1.45 * drips + 1.33 * wind)
        tufts = np.maximum(0, drips + 0.42 * wear - 0.6)
        value = (
            227
            + 9 * cloud
            + 12 * wear
            + 11 * grit
            + 14 * blades
            + 12 * grain
            - 21 * tufts
        )
    elif kind == "boarding":
        # Long grain changing direction around knots, with horizontal joints.
        knot = np.sin(2 * u + v) ** 2 + 6 * np.sin(3 * v + 0.83) ** 2
        knot = np.exp(-3 * knot)
        phase = 1.65 * np.sin(u + 2 * v) + 0.54 * wind + 4.7 * knot
        seam = np.clip((0.009 - np.abs((y + 0.1) % 0.2 - 0.1)) / 0.006, 0, 1)
        value = 235 + 8 * wind + 6 * cloud + 5 * grain - 48 * knot - 61 * seam
        value += (
            9 * np.sin(v * 29 + phase) - 16 * (0.5 + 0.5 * np.sin(v * 64 + phase)) ** 5
        )
    elif kind == "coating":
        # Pigmented metal with rain streaks and small chips in the paint.
        chips = np.clip(2 * (grit + 0.62 * dust + 0.32 * wear - 1.84), 0, 1)
        value = (
            240 + 5 * cloud + 5 * wear + 8 * drips + 3 * dust + 3 * grain - 45 * chips
        )
        value += 12 * np.roll(chips, 1, axis=0)
    else:
        # Lime render: broad chalk patches, flaking edges and fine pitting.
        chalk = np.clip((cloud * 0.5 + wear + 0.33 * grit - 1.02) * 2.4, 0, 1)
        value = (
            237 + 7 * cloud + 8 * wear + 5 * grit + 5 * grain - 26 * pores - 27 * chalk
        )
        value += 9 * np.roll(chalk, -1, axis=1)
    # Small tonal steps compress well while preserving the underlying hue.
    return np.clip(np.rint(value / 3) * 3, 0, 255).astype(np.uint8)


@lru_cache(maxsize=24)
def pattern(kind):
    """Deterministic seamless scalar modulation in sRGB. No external imagery."""
    if kind in _GAME_MAPS:
        buf = BytesIO()
        Image.fromarray(_game_pattern(kind)).convert("RGB").save(buf, format="PNG")
        return buf.getvalue()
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
    game = cfg.get("generator") == "GameMap-1"
    if not game and cfg.get("generator") != "Compose-1":
        return
    plan = cfg.get("parametric", {}).get("plan", {})
    art = cfg.get("parametric", {}).get("art", {})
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
        outdoor = game or bool(plan.get("publicSpace"))
        kind = "wood" if (indoor or outdoor) and base in WOODS else base
        if game:
            kind = _GAME.get(base, base)
            if base == "mist" and art.get("ground") == "snow":
                kind = "frost"
        elif outdoor:
            kind = {
                "turf": "grass",
                "paving": "granite",
                "stone": "granite",
                "limestone": "granite",
                "water": "ripple",
            }.get(kind, kind)
        if (
            not (game and kind in _GAME_MAPS)
            and kind not in STONE | {"brick", "wood"}
            and not (outdoor and kind in ("granite", "ripple", "grass"))
        ):
            continue
        assets = [value.assets[ref] for ref in users[key]]
        if any(
            "uv0" not in a.mesh
            or "externalRef" in a.mesh
            or not a.tool.startswith("game." if game else "compose.")
            for a in assets
        ):
            continue
        payload = pattern(kind)
        uid = digest(payload)
        if uid in value.assets:
            # Keep the original texture's provenance across material edits.
            row["baseColorTextureId"] = uid
            continue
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
                    tool=("game." if game else "compose.") + kind + "_albedo",
                    version=VERSION,
                    repeatM=[1, 1],
                    limits="静态底色贴图，按局部米投影。曲面可能有接缝，不含凹凸与位移。",
                ),
            ),
        )
        row["baseColorTextureId"] = uid
