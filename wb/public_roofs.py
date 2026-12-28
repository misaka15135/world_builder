"""PublicRoof-1. Local ENU metres, -Y front, +Z up.

Clerestories extend the top room through openings in the roof slab. There is
no extra occupied storey, drainage model or structural analysis. Sections are
reserved before interior planning and replayed exactly on subsequent edits.
"""

import re
from math import floor

from . import venue
from .common import fields, require

VERSION = "PublicRoof-1"
FORMS = {
    "work": "pavilion",
    "research": "sheds",
    "hall": "lantern",
    "housing": "ridges",
    "commons": "terrace",
    "sport": "span",
}
_ROOF_BRIEF = re.compile(
    r"屋顶|屋面|平顶|坡顶|山墙|女儿墙|天窗|屋脊|斜顶|退台|层高|净高|无装饰|简洁方盒"
    r"|roof|parapet|gable|clerestory|skylight|storey height|ceiling height",
    re.I,
)


def reserve(profile, item, text, plan, size, min_pitch):
    """Keep user-specified sections and established storey counts authoritative."""
    w, d, h = size
    if (
        min(w, d) < 7.5
        or w < 10
        or plan["trim"] == "none"
        or plan["roof"] == "battlement"
        or _ROOF_BRIEF.search(text)
    ):
        return
    role = profile["role"]
    ref = venue.for_item(item, "")
    height = max(3.25, min_pitch, 6.5 if role == "sport" else 0)
    if ref and ref["minM"][2] >= 5:
        height = max(height, ref["minM"][2])
    n = plan["levels"]
    target = {"span": 0.39, "terrace": 0.35, "ridges": 0.24}.get(FORMS[role], 0.29)
    rise = min(4.8, h * target, min(w, d) * 0.33, h - height * n)
    # The existing monitor furniture clearance assumes at least 1.08 m
    # above the ceiling within the central aperture.
    if rise < (1.9 if plan["roof"] == "monitor" else 1.35):
        return
    profile["roof"] = dict(
        version=VERSION,
        form=FORMS[role],
        source=plan["roof"],
        levels=n,
        hand=plan["stairs"],
        riseM=floor(rise * 1000) / 1000,
    )


def validate(spec):
    fields(spec, "version form source levels riseM hand")
    require(
        spec["version"] == VERSION
        and spec["hand"] in ("east", "west")
        and spec["form"] in FORMS.values()
        and spec["source"]
        in ("flat", "parapet", "gable", "crossGable", "hip", "lowHip", "monitor")
        and type(spec["levels"]) is int
        and 1 <= spec["levels"] <= 16
        and type(spec["riseM"]) in (int, float)
        and 1.35 <= spec["riseM"] <= 4.8,
        "公共屋顶分段参数无效",
    )


def active(profile, plan):
    spec = (profile or {}).get("roof")
    return bool(
        spec and spec["levels"] == plan["levels"] and spec["source"] == plan["roof"]
    )


def pitch(profile, plan, size, original):
    if not active(profile, plan):
        return original
    result = (size[2] - profile["roof"]["riseM"]) / plan["levels"]
    require(
        result >= 3.25 - 1e-7 and size[0] >= 10 and size[1] >= 7.5,
        "分段屋顶没有足够的净空",
    )
    return result


def _spans(c, form):
    """Disjoint roof spans, each (centre x, y, width, depth, relative height, cap)."""
    w, d, _ = c.size
    monitor = c.p["roof"] == "monitor"
    if form == "span":
        return [(0, 0, w * 0.88, d * 0.79, 1, "vault")]
    if form == "lantern":
        return [(0, 0, w * 0.64, d * 0.76, 1, "tier")]
    if form == "sheds":
        if w < 15:
            return [(0, 0, w * 0.70, d * 0.78, 1, "gable")]
        gap = 0.24 if monitor else 0.17
        outer = 0.45 - gap
        return [
            (-w * (gap + outer / 2), 0, w * outer, d * 0.69, 0.81, "gable"),
            (0, 0, w * gap * 2 - 0.24, d * 0.80, 1, "gable"),
            (w * (gap + outer / 2), 0, w * outer, d * 0.69, 0.81, "gable"),
        ]
    if form == "ridges" and not monitor:
        return [
            (-0.21 * w, 0, 0.56 * w - 0.65, d - 0.99, 1, "crossGable"),
            (0.285 * w, 0.04 * d, 0.39 * w - 0.57, 0.75 * d, 0.83, "gable"),
        ]
    if monitor:
        style = {"terrace": "hip", "ridges": "crossGable"}.get(form, "flat")
        return [(0, 0, w * 0.58, d * 0.77, 1, style)]
    if form == "terrace":
        return [(-0.14 * w, 0.045 * d, w * 0.56, d * 0.72, 1, "hip")]
    sign = 1 if c.public_profile["roof"]["hand"] == "east" else -1
    return [(0.14 * sign * w, 0, w * 0.54, d * 0.66, 1, "flat")]


def _plate(c, tool, color, x, y, w, d, z, height, opening):
    """Horizontal plate split around one true, optionally offset opening."""
    cx, cy, sx, sy = opening
    for sign in (-1, 1):
        a = (d - sy) / 2 + sign * (y - cy)
        b = (w - sx) / 2 + sign * (x - cx)
        c.box(tool, color, x, y + sign * (d - a) / 2, z + height / 2, w, a, height)
        c.box(tool, color, x + sign * (w - b) / 2, cy, z + height / 2, b, sy, height)


def _drum(c, opening, low, high):
    """Unobstructed high windows on all four sides with measured sight lines."""
    x, y, w, d = opening
    trim = c.p["accent"]
    _plate(c, "curb", c.p["wall"], x, y, w + 0.38, d + 0.38, low, 0.16, opening)
    bottom = low + 0.16
    height = high - bottom
    for across, a, b in ((True, w, d), (False, d, w)):
        n = max(2, min(16, round(a / 1.84)))
        for side in (-1, 1):

            def point(u, v, along=across):
                return (x + u, y + v) if along else (x + v, y + u)

            for i in range(n + 1):
                u = (a + 0.18) * (i / n - 0.5)
                if across or 0 < i < n:
                    c.box(
                        "roofPost",
                        trim,
                        *point(u, side * (b / 2 + 0.09)),
                        bottom + height / 2,
                        0.16,
                        0.16,
                        height,
                    )
                if i:
                    mid = u - (a + 0.18) / (2 * n)
                    ray_z = bottom + height * 0.56
                    c.rays.append(
                        [
                            "clerestory",
                            (*point(mid, side * (b / 2 + 0.23)), ray_z),
                            (*point(mid, side * (b / 2 - 0.08)), ray_z),
                        ]
                    )
                    c.counts["clerestory"] += 1
    c.rays.append(["roofOpening", (x, y, low - 0.25), (x, y, high - 0.015)])
    c.counts["roofOpening"] += 1


def _cap(c, span, opening, deck, top):
    x, y, w, d, _, kind = span
    trim, finish = c.p["accent"], c.p["roofColor"]
    rise = top - deck
    if kind == "tier" and rise >= 1.48:
        upper = (x, y, w * 0.58, d * 0.57)
        ledge = deck + rise * 0.51
        _drum(c, opening, deck, ledge)
        _plate(c, "roofCap", finish, x, y, w, d, ledge, 0.17, upper)
        _drum(c, upper, ledge + 0.17, top - 0.23)
        c.box("roofCap", trim, x, y, top - 0.17, upper[2] + 0.93, upper[3] + 0.93, 0.12)
        c.box(
            "roofCap", finish, x, y, top - 0.055, upper[2] + 0.86, upper[3] + 0.86, 0.11
        )
        return

    if kind == "flat":
        base = top - 0.28
    elif kind == "vault":
        base = deck + rise * 0.47
    else:
        base = deck + rise * 0.55
    if c.p["roof"] == "monitor" and abs(x) < 0.001:
        base = max(base, deck + 0.86)
    _drum(c, opening, deck, base)
    c.box("beam", trim, x, y, base + 0.064, w, d, 0.128)
    bottom = base + 0.128
    if kind == "flat":
        c.box(
            "roofCap",
            finish,
            x,
            y,
            (top + bottom) / 2,
            w - 0.10,
            d - 0.10,
            top - bottom,
            0.014,
        )
    elif kind == "vault":
        # Transverse ribs are separate solids sharing the folded roof section.
        n = min(11, max(3, round(w / 4)))
        length = w / n
        for i in range(n):
            pos = x - w / 2 + i * length
            for a, b, col, z in (
                (0, 0.16, trim, top),
                (0.16, length, finish, top - 0.084),
            ):
                c.box(
                    "crossGable",
                    col,
                    pos + (a + b) / 2,
                    y,
                    (bottom + z) / 2,
                    b - a,
                    d,
                    z - bottom,
                    0.005,
                    0.34,
                )
    else:
        style = "hip" if kind == "tier" else kind
        taper = 0.48 if style == "hip" else 0.075
        c.box(style, finish, x, y, (bottom + top) / 2, w, d, top - bottom, 0.012, taper)


def _service(c, form, base, rise):
    """A recessed plant bank or an open terrace shade beside the main volume."""
    w, d, _ = c.size
    sign = 1 if form == "terrace" or c.public_profile["roof"]["hand"] == "west" else -1
    x = sign * w * 0.30
    width, depth = w * 0.22, d * 0.49
    if c.p["roof"] == "monitor":
        x, width = sign * w * 0.37, w * 0.128
    h = rise * 0.68
    trim, finish = c.p["accent"], c.p["roofColor"]
    if form == "terrace":
        for side in (-1, 1):
            for j in (-1, 0, 1):
                c.box(
                    "post",
                    trim,
                    x + side * (width / 2 - 0.16),
                    j * (depth / 2 - 0.16),
                    base + h / 2,
                    0.17,
                    0.17,
                    h,
                )
            c.box(
                "beam",
                trim,
                x + side * (width / 2 - 0.16),
                0,
                base + h + 0.07,
                0.19,
                depth,
                0.14,
            )
        n = min(18, max(5, round(depth / 0.62)))
        for i in range(n):
            c.box(
                "joist",
                trim,
                x,
                depth * ((i + 0.5) / n - 0.5),
                base + h + 0.20,
                width,
                0.21,
                0.12,
            )
    else:
        c.box("curb", c.p["wall"], x, 0, base + h / 2, width, depth, h)
        c.box(
            "roofCap", finish, x, 0, base + h + 0.06, width + 0.22, depth + 0.22, 0.12
        )
        for i in range(4):
            c.box(
                "grille",
                "steel",
                x,
                -depth / 2 - 0.065,
                base + h * (i + 1) / 5,
                width * 0.8,
                0.13,
                h * 0.09,
            )


def _section(c, start, key, name):
    """Keep a whole span selectable while preserving its individual parts."""
    index = c.index
    group = index.group("structure/roof/" + key, name, kind="roofSection")
    for i in range(start, len(index.paths)):
        node = index.nodes.pop(index.paths[i])
        index.paths[i] = index.numbered(group, node["kind"])


def build(c, z):
    form = c.public_profile["roof"]["form"]
    w, d, top = c.size
    deck = z + 0.28
    spans = _spans(c, form)
    for i, span in enumerate(spans):
        x, y, sx, sy, relative, _ = span
        opening = (x, y, sx - 0.94, sy - 0.94)
        for inset, dz, thickness, material in (
            (0.09, 0, 0.12, c.p["accent"]),
            (0, 0.12, 0.16, c.p["roofColor"]),
        ):
            left = (
                -w / 2 + inset
                if not i
                else (spans[i - 1][0] + spans[i - 1][2] / 2 + x - sx / 2) / 2
            )
            right = (
                w / 2 - inset
                if i == len(spans) - 1
                else (spans[i + 1][0] - spans[i + 1][2] / 2 + x + sx / 2) / 2
            )
            _plate(
                c,
                "cornice",
                material,
                (left + right) / 2,
                0,
                right - left,
                d - inset * 2,
                z + dz,
                thickness,
                opening,
            )
        start = len(c.cells)
        _cap(c, span, opening, deck, deck + (top - deck) * relative)
        label = {
            "lantern": "退台高窗厅",
            "ridges": "坡顶",
            "pavilion": "高窗亭",
            "sheds": "采光跨",
            "span": "大跨折顶",
            "terrace": "退台厅",
        }[form]
        _section(
            c,
            start,
            "span" + str(i + 1),
            label + (" " + str(i + 1) if len(spans) > 1 else ""),
        )
    if form in ("terrace", "pavilion"):
        start = len(c.cells)
        _service(c, form, deck, top - deck)
        _section(c, start, "service", "遮阳廊架" if form == "terrace" else "设备机房")
    if c.p["roof"] == "parapet":
        for tool, material, gap, dz, thickness in (
            ("parapet", c.p["wall"], 0.34, 0, 0.34),
            ("coping", c.p["accent"], 0.26, 0.34, 0.082),
        ):
            _plate(
                c,
                tool,
                material,
                0,
                0,
                w - gap,
                d - gap,
                deck + dz,
                thickness,
                (0, 0, w - 0.72, d - 0.72),
            )
