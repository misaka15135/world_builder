"""Atrium-1. Static, paired escalators and gallery guards, WIR-C2 local ENU m.

The caller supplies a continuous ground slab, centred openings on upper
floors, and at least 2.5 m of circulation on each side. The geometric checks
cover static access and headroom, not moving machinery or egress ratings.
"""

from math import ceil, isfinite

from .common import require
from .landmark_skin import STYLES

VERSION = "Atrium-1"
TREAD = 1.04
SKIRT = 0.16
LANE = TREAD + 2 * SKIRT
GUARD = 0.16
SLAB = 0.16
HEAD = 2.1

_LABELS = {
    "escalatorStep": "金属梯级",
    "stepEdge": "梯级前缘",
    "stepPlate": "踏板",
    "skirtPanel": "侧裙板",
    "riseBar": "斜扶手",
    "fallBar": "斜扶手",
    "entryDeck": "接驳平台",
    "deckGirder": "接驳平台边梁",
    "deckLight": "平台下照明带",
    "entryPlate": "梳齿板",
    "directionMark": "行进箭头",
    "flatRail": "平台扶手",
    "guardShoe": "栏杆基座",
    "guardCap": "栏杆压顶",
    "guardPier": "栏杆立柱",
    "glazing": "玻璃护板",
    "moduleVertical": "树干",
    "stockBulb": "树冠",
    "gardenSeat": "围合座面",
    "gardenBench": "座凳底座",
    "gardenCurb": "树池边框",
    "gardenSoil": "种植面",
}


def fits(pitch, width, depth):
    """The inclined run and two 1.6 m minimum transitions must fit the opening."""
    return (
        all(type(v) in (int, float) and isfinite(v) for v in (pitch, width, depth))
        and pitch >= 3.2
        and depth >= 8
        and width >= max(12, 1.8 * pitch + 3.2) - 1e-6
    )


def _box(c, tool, color, x, y, bottom, w, d, h):
    c.box(tool, color, x, y, bottom + h / 2, w, d, h, 0)
    node = c.index.nodes[c.index.paths[-1]]
    node["name"] = _LABELS[tool] + " " + node["name"].rsplit(" ", 1)[-1]


def _probe(c, x, y, top):
    c.rays.append(["headroom", (x, y, top + 0.005), (x, y, top + HEAD)])


def _loop(c, j, width, depth):
    # Sample both sides of a 1.40 m clear route, plus its centre. The two
    # landings meet this loop at x = ±(width / 2 + 1.1), not inside the void.
    for offset in (0.4, 1.1, 1.8):
        x, y = width / 2 + offset, depth / 2 + offset
        for h in (0.14, 1.02, HEAD):
            z = j * c.pitch + SLAB + h
            for sign in (-1, 1):
                c.rays.append(["headroom", (-x, sign * y, z), (x, sign * y, z)])
                c.rays.append(["headroom", (sign * x, -y, z), (sign * x, y, z)])


def _guard(c, x, y, level, length, along_x, metal):
    """Solid glass sections meet each stanchion, with a continuous cap and shoe."""
    if length <= 0.001:
        return

    def section(tool, color, s, z, span, thickness, h):
        a, b, dx, dy = (
            (x + s, y, span, thickness) if along_x else (x, y + s, thickness, span)
        )
        _box(c, tool, color, a, b, level + z, dx, dy, h)

    section("guardShoe", metal, 0, 0, length, GUARD, 0.14)
    section("guardCap", metal, 0, 1.08, length, 0.102, 0.08)
    n = ceil(length / 1.95)
    stride = (length - 0.052) / n
    for i in range(n + 1):
        u = (i - n / 2) * stride
        section("guardPier", metal, u, 0.14, 0.052, 0.07, 0.94)
        if i < n:
            section(
                "glazing",
                "display_glass",
                u + stride / 2,
                0.14,
                stride - 0.052,
                0.025,
                0.94,
            )
    c.counts["atriumGuards"] += 1


def _guards(c, j, width, depth, escalators, metal):
    z = j * c.pitch + SLAB
    portals = []
    if escalators:
        # The pair arriving from below and the departing pair share the same
        # end of the void. Their transverse footprints are always disjoint.
        for flight in (j - 1, j):
            if flight < c.p["levels"] - 1:
                mid = (1 if flight % 2 == 0 else -1) * depth / 4
                portals.append((mid - LANE, mid + LANE))
    for side in (-1, 1):
        _guard(c, 0, side * (depth + GUARD) / 2, z, width + 2 * GUARD, True, metal)
        x = side * (width + GUARD) / 2
        openings = sorted(portals) if side == (1 if j % 2 else -1) else []
        start = -depth / 2
        for end, after in [*openings, (depth / 2, depth / 2)]:
            _guard(c, x, (start + end) / 2, z, end - start, False, metal)
            start = after


def _landing(c, x, y, level, length, end, direction, ground, metal):
    # At grade, a thin cover rests on the uncut floor. Raised platforms
    # extend the upper slab flush into the void from its vertical edge.
    top = level + (0.016 if ground else 0)
    base = level if ground else level - SLAB
    _box(c, "entryDeck", "steel", x, y, base, length, LANE, top - base)
    if not ground:
        _box(c, "deckLight", "opal", x, y, base - 0.034, length - 0.34, 0.126, 0.034)
    for s in (-1, 1):
        v = y + s * (TREAD + SKIRT) / 2
        if not ground:
            _box(c, "deckGirder", metal, x, v, base - 0.246, length, SKIRT, 0.246)
        _box(c, "skirtPanel", metal, x, v, top, length, SKIRT, 0.12)
        sections = ceil(length / 1.8)
        panel = (length - 0.04 * (sections - 1)) / sections
        for i in range(sections):
            u = x - length / 2 + i * (panel + 0.04)
            _box(
                c,
                "glazing",
                "display_glass",
                u + panel / 2,
                v,
                top + 0.12,
                panel,
                0.032,
                0.88,
            )
            if i:
                _box(c, "guardPier", metal, u - 0.02, v, top + 0.12, 0.04, 0.056, 0.88)
        _box(c, "flatRail", "ink", x, v, top + 1, length, 0.132, 0.075)
    for i in range(3):
        u = x - end * (length / 2 - 0.045 - i * 0.056)
        _box(
            c,
            "entryPlate",
            "brass" if i == 0 else "silver",
            u,
            y,
            top,
            0.032,
            TREAD,
            0.004,
        )
    # The two lanes are intentionally identical in slope but carry opposite
    # markings at both ends. Each arrow is built from non-overlapping inlays.
    origin = x + end * (length / 2 - 0.66)
    for dx, w, span in (
        (-0.105, 0.21, 0.105),
        (0.045, 0.09, 0.43),
        (0.135, 0.09, 0.274),
        (0.225, 0.09, 0.118),
    ):
        _box(
            c,
            "directionMark",
            "neon_mint" if direction != end else "sun",
            origin + direction * dx,
            y,
            top,
            w,
            span,
            0.003,
        )
    _probe(c, x, y, top)
    for h in (0.18, HEAD):
        c.rays.append(
            [
                "headroom",
                (x - end * (length / 2 - 0.04), y, top + h),
                (x + end * (length / 2 + 1.1), y, top + h),
            ]
        )


def _pair(c, group, j, width, depth, metal):
    pitch = c.pitch
    z = j * pitch + SLAB
    sign = 1 if j % 2 == 0 else -1
    run = pitch * 1.8
    n = 2 * ceil(pitch / 0.39)
    rise, going = pitch / n, run / n
    length = (width - run) / 2
    for lane, name in ((-1, "上行"), (1, "下行")):
        kind = "escalatorUp" if lane < 0 else "escalatorDown"
        c.index.unit = c.index.group(
            group + "/" + kind, f"{j + 1}F ↔ {j + 2}F · {name}扶梯", group, kind
        )
        y = sign * (depth / 4 + lane * LANE / 2)
        for end in (-1, 1):
            edge = sign * end
            _landing(
                c,
                edge * (width + run) / 4,
                y,
                z if end < 0 else z + pitch,
                length,
                edge,
                -sign * lane,
                end < 0 and not j,
                metal,
            )
        for i in range(n):
            x = sign * ((i + 0.5) * going - run / 2)
            top = z + rise * (i + 1)
            bottom = max(z - SLAB, top - 0.49)
            # No walk-under pocket with inadequate head clearance at grade.
            if not j and bottom < z + HEAD + 0.15:
                bottom = z
            _box(
                c,
                "escalatorStep",
                "slate",
                x,
                y,
                bottom,
                going,
                TREAD,
                top - bottom - 0.022,
            )
            _box(
                c,
                "stepEdge",
                "sun",
                x - sign * (going - 0.036) / 2,
                y,
                top - 0.022,
                0.036,
                TREAD,
                0.022,
            )
            _box(
                c,
                "stepPlate",
                "silver",
                x + sign * 0.018,
                y,
                top - 0.022,
                going - 0.036,
                TREAD,
                0.022,
            )
            for s in (-1, 1):
                inner = y + s * TREAD / 2
                _box(
                    c,
                    "skirtPanel",
                    metal,
                    x,
                    inner + s * SKIRT / 2,
                    bottom,
                    going,
                    SKIRT,
                    top + 0.12 - bottom,
                )
                _box(
                    c,
                    "glazing",
                    "display_glass",
                    x,
                    inner + s * 0.112,
                    top + 0.12,
                    going,
                    0.032,
                    0.82,
                )
                if i % 2 == 0:
                    # The existing diagonal profile has flat ends at 9.2%
                    # of its height. Adjacent end faces meet at full depth.
                    _box(
                        c,
                        "riseBar" if sign > 0 else "fallBar",
                        "ink",
                        x + sign * going / 2,
                        inner + s * 0.052,
                        z + i * rise + 1,
                        2 * going,
                        0.088,
                        2 * rise / 0.908,
                    )
            for offset in (-0.39, 0, 0.39):
                _probe(c, x, y + offset, top)
        c.counts["escalators"] += 1


def _garden(c, width, depth, metal):
    """Two tree seats flank the entrance axis without crossing the side aisles."""
    if min(width, depth) < 5.5 or width < 9:
        return
    for side in (-1, 1):
        x = side * width / 4
        for sign in (-1, 1):
            for name, col, z, dx, w, d, h in (
                ("gardenCurb", metal, 0, 0.64, 0.12, 1.40, 0.58),
                ("gardenBench", "slate", 0, 0.94, 0.42, 1.32, 0.39),
                ("gardenSeat", "oak", 0.39, 0.96, 0.52, 1.40, 0.075),
            ):
                _box(c, name, col, x + sign * dx, 0, SLAB + z, w, d, h)
                _box(
                    c,
                    name,
                    col,
                    x,
                    sign * dx,
                    SLAB + z,
                    d - (0.24 if not z else 0),
                    w,
                    h,
                )
        _box(c, "gardenSoil", "walnut", x, 0, SLAB, 1.16, 1.16, 0.48)
        _box(c, "moduleVertical", "walnut", x, 0, SLAB + 0.48, 0.21, 0.21, 1.57)
        _box(c, "stockBulb", "pine", x, 0, SLAB + 2.05, 2.2, 2.1, 0.94)
        _box(c, "stockBulb", "sage", x, 0, SLAB + 2.99, 1.54, 1.51, 0.83)


def build(c, j, width, depth, escalators=True):
    """Build one storey after its slab, with j the zero-based storey number."""
    require(0 <= j < c.p["levels"] and c.layer == f"level{j + 1}", "中庭所属层无效")
    require(
        fits(c.pitch, width, depth) if escalators else min(width, depth) >= 2,
        "中庭净宽或扶梯接驳平台不足",
    )
    metal = STYLES.get(c.landmark_facade, STYLES["civic"]).metal
    _loop(c, j, width, depth)
    if not j and (not escalators or c.p["levels"] < 2) and (depth < 5.5 or width < 9):
        return
    parent = c.index.group(c.layer + "/atrium", "中庭", c.layer, "atrium")
    saved = c.index.unit
    try:
        if j:
            c.index.unit = c.index.group(
                parent + "/guards", "回廊护栏", parent, "guards"
            )
            _guards(c, j, width, depth, escalators, metal)
        if escalators and j + 1 < c.p["levels"]:
            _pair(c, parent, j, width, depth, metal)
        elif not j:
            c.index.unit = c.index.group(
                parent + "/garden", "树池与围椅", parent, "garden"
            )
            _garden(c, width, depth, metal)
    finally:
        c.index.unit = saved
