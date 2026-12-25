"""Independent wing sections. Unit bounds in local ENU, scaled with the instance."""

import math

import numpy as np

from . import section
from .forms import Shapes

BODIES = ("rect", "round", "octagon", "portico", "terrace")
ALL_BODIES = (*BODIES, *section.BODIES)
CURVED = ("vault", "shell")


def profile(recipe):
    """Sample nominal mass heights, independently of paint and model scale."""
    grid = np.arange(1, 100, 2)
    x, y = np.meshgrid(grid, grid)
    heights = np.zeros_like(x, dtype=float)
    plain = np.zeros_like(heights)
    for cx, cy, w, d, h, roof, *body in recipe["wings"]:
        u, v = (x - cx) / (w / 2), (y - cy) / (d / 2)
        inside = (np.abs(u) <= 1) & (np.abs(v) <= 1)
        if body and body[0] in ("round", "octagon", "flue", "taper", "kiln"):
            inside &= u * u + v * v <= 1
        if not body and roof in ("flat", "hip", "gable"):
            plain[inside] = np.maximum(plain[inside], h)
        heights[inside] = np.maximum(heights[inside], h)
    return heights, heights > plain


def similarity(a, b):
    """Plan volume overlap plus front and side silhouettes, including reflections."""
    if not ("wings" in a and "wings" in b):
        return 0.0
    h1, _ = profile(a)
    h2, _ = profile(b)

    def overlap(left, right):
        return float(
            np.minimum(left, right).sum() / max(1, np.maximum(left, right).sum())
        )

    def score(other):
        return 0.5 * overlap(h1, other) + sum(
            0.25 * overlap(h1.max(axis), other.max(axis)) for axis in (0, 1)
        )

    return max(score(h2), score(h2[:, ::-1]))


def main_form(recipe):
    """The largest nominal wing by footprint and height, independent of finish."""
    if not recipe.get("wings"):
        return None
    wing = max(recipe["wings"], key=lambda a: a[2] * a[3] * a[4])
    return (wing[6] if len(wing) == 7 else "rect", wing[5])


def repeated_form(recipe, peers):
    form = main_form(recipe)
    return (
        form is not None
        and len({name for name, other in peers if main_form(other) == form}) >= 2
    )


def silhouette(rows):
    """Approximate exposed massing, ignoring finishes and fully enclosed wings."""
    if not rows:
        return "空方案会退化为普通楼房，请按该栋用途设计主体"
    if "wings" not in rows[0]:
        return ""
    heights, feature = profile(rows[0])
    used = heights > 0
    if feature.mean() >= 0.04 or used.mean() < 0.84 or (heights >= 86).mean() < 0.80:
        return ""
    return "主楼几乎覆盖全部轮廓，附翼可能被遮住。请依据用途重组高低跨、庭院退让或通透入口，勿只更换屋顶色"


def drum(m, top, levels, sides, detail):
    """A radial wall with a plinth, cornice, recessed glazing and vertical reveals."""
    m.turn("wall", (0, 0, 0), [(0.45, 0), (0.45, top)], sides)
    m.turn("trim", (0, 0, 0), [(0.49, 0), (0.49, top * 0.055)], sides)
    m.turn("trim", (0, 0, top * 0.92), [(0.45, 0), (0.495, top * 0.08)], sides)
    for j in range(1, levels):
        m.turn(
            "trim", (0, 0, top * j / levels), [(0.466, 0), (0.466, top * 0.018)], sides
        )
    spacing = math.tau / sides
    radius = 0.45 * math.cos(spacing / 2)
    width = 0.9 * math.sin(spacing / 2)
    for i in range(sides):
        yaw = spacing * (i + 0.5)
        c, s = math.cos(yaw), math.sin(yaw)
        for j in range(levels):
            pitch = top / levels
            m.box(
                "window",
                (c * (radius + 0.004), s * (radius + 0.004), (j + 0.51) * pitch),
                (0.014, width * (0.86 if detail == "bands" else 0.54), pitch * 0.55),
                yaw,
            )
        if detail != "plain":
            angle = spacing * i
            m.box(
                "trim",
                (0.45 * math.cos(angle), 0.45 * math.sin(angle), top * 0.5),
                (0.03, min(width * 0.14, 0.052), top * 0.92),
                angle,
            )


def portico(m, top, bays):
    """Open colonnade. No solid box behind the columns."""
    for i in range(3):
        m.block(
            "trim",
            0,
            0,
            top * (0.02 + 0.04 * i),
            1 - i * 0.046,
            1 - i * 0.046,
            top * 0.04,
        )
    radius = 0.115 / bays
    for side in (-1, 1):
        for x in np.linspace(-0.376, 0.376, bays + 1):
            m.turn(
                "wall",
                (x, side * 0.35, 0),
                [
                    (radius * 1.38, top * 0.12),
                    (radius * 1.38, top * 0.18),
                    (radius, top * 0.21),
                    (radius * 0.83, top * 0.80),
                    (radius * 1.48, top * 0.85),
                    (radius * 1.48, top * 0.89),
                ],
                10,
            )
    m.block("wall", 0, 0, top * 0.93, 0.96, 0.96, top * 0.08)
    m.block("trim", 0, 0, top * 0.985, 1, 1, top * 0.03)


def terraces(m, top, tiers):
    for j in range(tiers):
        w = 1 - 0.39 * j / (tiers - 1)
        pitch = top / tiers
        z = j * pitch
        m.block("wall", 0, 0, z + pitch * 0.49, w * 0.9, w * 0.9, pitch * 0.98)
        m.block("window", 0, 0, z + pitch * 0.56, w * 0.915, w * 0.915, pitch * 0.47)
        m.block("trim", 0, 0, z + pitch * 0.94, w, w, pitch * 0.12)
        for side in (-1, 1):
            for x in (-0.39, 0.39):
                m.block(
                    "wall",
                    w * x,
                    w * side * 0.456,
                    z + pitch * 0.45,
                    w * 0.055,
                    w * 0.025,
                    pitch * 0.9,
                )
    return 0.61


def curved_roof(m, color, top, shell, bays, scale):
    """Closed longitudinal barrel, or a fan narrowing towards its low end."""

    def section(t, inset):
        width = 0.5 * (1 - 0.45 * t if shell else 1) * inset
        rise = (1 - top) * (1 - 0.72 * t if shell else 1) * inset
        return [
            (
                scale * width * math.cos(i * math.pi / 16),
                scale * (t - 0.5),
                top + rise * math.sin(i * math.pi / 16),
            )
            for i in range(17)
        ]

    def span(mat, a, b, inset):
        verts = section(a, inset) + section(b, inset)
        faces = []
        for i in range(1, 16):
            faces.extend([[0, i, i + 1], [17, 18 + i, 17 + i]])
        for i in range(17):
            j = (i + 1) % 17
            faces.extend([[i, i + 17, j + 17], [i, j + 17, j]])
        m.add(mat, verts, faces)

    # Inset both end caps behind the ribs to avoid coplanar, flickering faces.
    span(color, 0.011, 0.989, 0.96)
    for t in np.linspace(0, 0.978, bays + 1):
        span("trim", t, t + 0.022, 1)


def wing(model, origin, extent, kind, body, roof, detail, levels, bays):
    """Build locally so elliptical shafts, roof pitches and normals scale together."""
    m = Shapes()
    top = {
        "gable": 0.76,
        "hip": 0.75,
        "dome": 0.62,
        "spire": 0.59,
        "flat": 0.94,
        "vault": 0.58,
        "shell": 0.36,
        "saw": 0.71,
        "monitor": 0.70,
        "swept": 0.68,
        "tiered": 0.76,
        "rim": 1,
    }[kind]
    sides = 8 if body == "octagon" else 4 * bays
    scale = 1
    if body in ("furnace", "kiln"):
        from . import hearth

        if body == "kiln":
            hearth.kiln(m, roof, kind == "rim", bays)
        else:
            hearth.furnace(m, roof)
    elif body == "taper":
        scale = 0.67
        section.taper(m, top)
    elif body == "tower":
        scale = 0.72
        section.tower(m, top)
    elif body == "stilt":
        section.raised(m, top, bays)
    elif body == "vented":
        section.vented(m, top, bays)
    elif body in ("works", "lancet"):
        section.hall(m, body, top, bays)
    elif body in ("stage", "rake", "frame", "stalls"):
        section.open_span(m, body, top, bays)
    elif body in ("flue", "bell"):
        section.vertical(m, body, top)
    elif body in ("round", "octagon"):
        drum(m, top, levels, sides, detail)
    elif body == "portico":
        portico(m, top, bays)
    elif body == "terrace":
        scale = terraces(m, top, max(2, levels))
    else:
        m.block("wall", 0, 0, top / 2, 0.94, 0.94, top)
        for side in (-1, 1):
            m.block("window", 0, side * 0.472, top * 0.5, 0.86, 0.018, top * 0.81)
            for x in np.linspace(-0.44, 0.44, bays + 1):
                m.block("trim", x, side * 0.478, top * 0.5, 0.028, 0.024, top)
            for y in ((np.arange(bays) + 0.5) / bays - 0.5) * 0.9:
                m.block(
                    "window", side * 0.472, y, top * 0.5, 0.018, 0.6 / bays, top * 0.74
                )
    rise = 1 - top
    radius = 0.5 * scale
    if kind == "rim" or body == "kiln":
        pass  # The open annulus is part of the shaft.
    elif kind in ("saw", "monitor"):
        section.daylight(m, roof, top, bays, kind == "monitor")
    elif kind in ("swept", "tiered"):
        if kind == "tiered":
            section.eaves(m, roof, 0.48, 0.67, 1)
            m.block("wall", 0, 0, 0.675, 0.635, 0.61, 0.21)
            for side in (-1, 1):
                m.block("trim", 0, 0.312 * side, 0.665, 0.665, 0.026, 0.038)
            section.eaves(m, roof, top, 1, 0.89)
        else:
            section.eaves(m, roof, top, 1, 1)
    elif kind in CURVED:
        if body in ("round", "octagon"):
            # Transition from a radial drum to the rectangular spring line.
            m.block("trim", 0, 0, top - 0.012, 1, 1, 0.024)
        curved_roof(m, roof, top, kind == "shell", bays, scale)
    elif kind == "gable":
        m.profile(roof, [(-radius, top), (radius, top), (0, 1)], 0, scale)
    elif kind == "flat" and body not in ("round", "octagon", "taper"):
        m.block(roof, 0, 0, 1 - rise / 2, scale, scale, rise)
    else:
        profile = {
            "dome": [
                (1, 0),
                (0.98, 0.23),
                (0.86, 0.53),
                (0.61, 0.79),
                (0.24, 0.925),
                (0.16, 0.93),
                (0.16, 1),
            ],
            "spire": [(1, 0), (0.79, 0.12), (0.09, 0.94), (0.055, 1)],
            "hip": [(1, 0), (0.39, 1)],
            "flat": [(1, 0), (1, 1)],
        }[kind]
        m.turn(roof, (0, 0, top), [(radius * r, rise * z) for r, z in profile], sides)
    for material, blocks in m.blocks.items():
        for vertices, faces, normals in blocks:
            normals = normals / extent
            normals /= np.linalg.norm(normals, axis=1)[:, None]
            model.blocks[material].append(
                (np.round(vertices * extent + origin, 6), faces, normals)
            )
