"""PrecinctParts-1. WIR exteriors in local ENU metres, ground Z=0, front -Y.

Size includes all trim, flags and eaves. A gate has an open passage along Y.
Halls and wings reserve solid, measurable rectangular hosts for later room cuts.
"""

from math import cos, pi, sin
from typing import NamedTuple

from wb.common import require, vector
from wb.parametric.kit import Mesh, X, Y

from .building_parts import box, octagon, row


class _Palette(NamedTuple):
    wall: str
    trim: str
    roof: str
    accent: str


_STYLES = {
    "fortified": _Palette("stone", "limestone", "slate", "wine"),
    "cloister": _Palette("cream", "stone", "clay", "walnut"),
    "palace": _Palette("limestone", "ivory", "patina", "brass"),
    "campus": _Palette("mist", "white", "steel", "teal"),
}
_MINIMUM = {
    "gate": (9, 3, 7),
    "wall": (1, 0.6, 1.5),
    "tower": (4, 4, 7),
    "hall": (7, 7, 5.5),
    "wing": (7, 7, 5.5),
}


def section(size, style):
    """Return hall/wing eave elevation in metres and intended occupied storeys."""
    w, d, h = size
    rise = min(0.17 * h, 1.8) if style == "campus" else min(h * 0.31, min(w, d) * 0.48)
    eave = round(h - rise, 6)
    return eave, max(1, min(16, round((eave - 0.46) / 3.7)))


def _parapet(m, w, d, h, style, p):
    """Reserve height for a coping or two rows of merlons."""
    top = h - (min(0.93, h * 0.13) if style == "fortified" else min(0.38, h * 0.12))
    thickness = min(0.34, h * 0.08)
    box(m, p.trim, 0, 0, top - thickness, w, d, thickness)
    if style == "fortified":
        count = max(1, round(w / 1.76))
        depth = min(0.62, d * 0.42)
        for x in row(count, w):
            for sign in (-1, 1):
                pos = sign * (d - depth) * 0.5
                width = w / count * 0.57
                cap = min(0.14, (h - top) * 0.16)
                box(m, p.wall, x, pos, top, width, depth * 0.89, h - top - cap)
                box(m, p.trim, x, pos, h - cap, width * 1.08, depth, cap)
                box(
                    m,
                    p.wall,
                    x,
                    pos * 0.93,
                    top - thickness * 2.3,
                    width * 0.48,
                    depth * 0.94,
                    thickness * 1.3,
                )
    else:
        box(m, p.roof, 0, 0, top, w, d * 0.88, h - top)
    return top - thickness


def _wall(m, w, d, h, style, p):
    top = _parapet(m, w, d, h, style, p)
    box(m, p.trim, 0, 0, 0, w, d, 0.15 * top)
    n = max(1, round(w / 4.5))
    spacing = w / n
    for i in range(n + 1):
        width = min(0.52, 0.19 * spacing)
        x = (w - width) * (i / n - 0.5)
        box(m, p.wall, x, 0, 0.15 * top, width, d * 0.97, 0.85 * top)
        if style == "fortified" and 0 < i < n:
            box(m, "paving", x, 0, top * 0.15, width * 1.66, d, top * 0.21)
            box(m, p.trim, x, 0, top * 0.36, width * 1.86, d, min(top * 0.06, 0.17))
            box(m, p.trim, x, 0, top * 0.82, width * 1.20, d, min(top * 0.06, 0.17))
    if style == "campus":
        for x in row(max(2, round(w / 0.45)), w):
            box(m, p.roof, x, 0, 0.15 * top, 0.12, d * 0.24, 0.85 * top)
        box(m, p.accent, 0, 0, top * 0.8, w, d * 0.44, min(0.15, top * 0.12))
        return
    box(m, p.wall, 0, 0, top * 0.15, w, d * 0.74, top * 0.85)
    if style == "fortified":
        box(m, p.trim, 0, 0, top * 0.28, w, d * 0.81, min(0.20, top * 0.06))
        for x in row(n, w):
            for s in (-1, 1):
                y = s * d * 0.37
                slit = min(0.83, top * 0.31)
                box(m, "ink", x, y, top * 0.55, 0.14, 0.08, slit)
                box(
                    m,
                    "ink",
                    x,
                    y,
                    top * 0.55 + slit * 0.55,
                    0.36,
                    0.07,
                    min(slit * 0.18, 0.10),
                )
                box(
                    m,
                    p.trim,
                    x,
                    y,
                    top * 0.55 - min(0.12, top * 0.05),
                    0.57,
                    min(0.28, d * 0.23),
                    min(0.12, top * 0.05),
                )
    else:
        r = min(spacing * 0.30, top * 0.23)
        for x in row(n, w):
            for s in (-1, 1):
                y = s * d * 0.37
                m.arc(p.trim, (x, y, top * 0.61), r, r * 0.19, 0.12, n=10)
                for t in (-1, 1):
                    box(m, p.trim, x + t * r, y, top * 0.15, r * 0.19, 0.12, top * 0.46)


def _gate(m, w, d, h, style, p):
    top = _parapet(m, w, d, h, style, p)
    radius = min(w * 0.29, 4.5)
    spring = min(5.6, 4.66 + (h - 7) * 0.1)
    rise = 0 if style == "campus" else min(radius, (top - spring) * 0.65)
    crown = spring + rise + 0.35
    box(m, p.wall, 0, 0, crown, w, d - 0.48, top - crown)
    for s in (-1, 1):
        width = w / 2 - radius
        x = s * (radius + width / 2)
        box(m, p.wall, x, 0, 0, width, d - 0.48, crown)
        box(m, p.trim, x, 0, 0, width, d - 0.09, 0.56)
        box(m, p.trim, s * (radius + 0.16), 0, 0.56, 0.32, d - 0.14, spring - 0.56)
        box(m, p.trim, x, 0, spring - 0.21, width, d - 0.05, 0.21)
        for side in (-1, 1):
            y = side * (d / 2 - 0.24)
            box(m, p.accent, x, y, 1.18, min(width * 0.43, 1.3), 0.11, 2.73)
            box(m, "brass", x, y + side * 0.06, 1.18, 0.11, 0.055, 2.73)
            box(
                m,
                "ink",
                x,
                y,
                spring + 0.2,
                0.22,
                0.075,
                min(1.16, top - spring - 0.28),
            )
    if style == "campus":
        box(m, p.roof, 0, 0, spring, 2 * radius, d - 0.12, crown - spring)
        return

    # Each spandrel is a solid extruded over the passage. Wedge stones extend
    # to both faces and follow the same ellipse even on a shallow gateway.
    def point(i, extra):
        a = pi * (1 - i / 14)
        return (radius + extra) * cos(a), spring + (rise + extra) * sin(a)

    for i in range(14):
        left, right = point(i, 0), point(i + 1, 0)
        m.profile(
            p.wall, [left, right, (right[0], crown), (left[0], crown)], 0, d - 0.48
        )
        m.profile(
            p.trim if i % 2 else "paving",
            [left, right, point(i + 1, 0.31), point(i, 0.31)],
            0,
            d - 0.11,
        )
    if top - crown > 1.35:
        for x in row(max(3, round(w / 2.7)), w):
            for s in (-1, 1):
                box(
                    m,
                    "ink",
                    x,
                    s * (d / 2 - 0.24),
                    crown + 0.15,
                    0.4,
                    0.095,
                    min(1.6, top - crown - 0.29),
                )


def _pennant(m, x, y, base, h, length, color):
    box(m, "brass", x, y, base, 0.085, 0.085, h)
    m.profile(
        color,
        [(x, base + h * 0.33), (x + length, base + h * 0.65), (x, base + h * 0.97)],
        y,
        0.06,
    )


def _tower(m, w, d, h, style, p):
    r = min(w, d) / 2
    octagon(m, p.trim, 0, 0, 0, w, d, 0.51, r * 0.37)
    if style == "campus":
        box(m, p.wall, 0, 0, 0.51, w * 0.62, d * 0.62, h * 0.7 - 0.51)
        box(m, p.accent, 0, 0, h * 0.7, w, d, h * 0.05)
        box(m, "midglass", 0, 0, h * 0.75, w * 0.91, d * 0.91, h * 0.2)
        box(m, p.roof, 0, 0, h * 0.95, w, d, h * 0.05)
        for x in row(max(3, round(w / 2)), w):
            box(m, p.trim, x, 0, h * 0.75, 0.14, d * 0.95, h * 0.2)
        return
    top = h * 0.65
    m.turn(
        p.wall,
        (0, 0, 0),
        [
            (r * 0.94, 0.48),
            (r * 0.84, top * 0.29),
            (r * 0.84, top * 0.84),
            (r * 0.98, top * 0.9),
            (r * 0.98, top),
        ],
        16,
    )
    # Buttresses reach the ends of adjoining wall panels, closing the gaps
    # between the round shaft and the rectangular lot boundaries.
    for i in range(4):
        a = i * pi / 2
        reach = (w if i % 2 else d) / 2
        depth = reach - r * 0.72
        x, y = (reach - depth / 2) * sin(a), -(reach - depth / 2) * cos(a)
        m.box(
            p.wall, (x, y, top * 0.40 + 0.255), (r * 0.46, depth, top * 0.80 - 0.51), a
        )
        for f in (0.27, 0.78):
            m.box(p.trim, (x, y, top * f), (r * 0.53, depth, 0.19), a)
    for z, rad in ((top * 0.31, r * 0.88), (top * 0.91, r), (top - 0.16, r)):
        m.turn(p.trim, (0, 0, z), [(rad, 0), (rad, 0.16)], 16)
    count = max(1, round(top * 0.48 / 3.4))
    for i in range(8):
        a = pi * (i + 0.5) / 4
        for z in row(count, top * 0.46, top * 0.58):
            m.box(
                "ink",
                (r * 0.84 * sin(a), -r * 0.84 * cos(a), z),
                (
                    0.24 if style == "fortified" else r * 0.31,
                    0.16,
                    min(top * 0.25, 1.52),
                ),
                a,
            )
        m.box(
            p.trim,
            (r * 0.86 * sin(a), -r * 0.86 * cos(a), top * 0.84),
            (r * 0.21, r * 0.22, top * 0.13),
            a,
        )
    profile = [(r, 0), (r * 0.82, h * 0.032), (0.09, h * 0.25)]
    if style == "palace":
        profile = [
            (r, 0),
            (r * 0.98, h * 0.10),
            (r * 0.75, h * 0.18),
            (r * 0.4, h * 0.213),
            (0.12, h * 0.25),
        ]
    m.turn(p.roof, (0, 0, top), profile, 16)
    if style == "fortified":
        _pennant(m, 0, 0, h * 0.9, h * 0.1, min(0.94 * r, h * 0.16), p.accent)
    else:
        m.turn(p.accent, (0, 0, h * 0.9), [(0.14, 0), (0.04, h * 0.10)], 8)


def _bartizans(m, w, d, eave, rise, p):
    """Capped towers step above a lower pitched roof at all four corners."""
    radius = min(w * 0.132, d * 0.166, rise * 0.415)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (w / 2 - radius), sy * (d / 2 - radius)
            shaft = rise * (0.46 if sy < 0 else 0.55)
            m.turn(
                p.wall,
                (x, y, eave - 0.1),
                [
                    (radius * 0.93, 0),
                    (radius * 0.89, shaft * 0.8),
                    (radius * 0.98, shaft * 0.88),
                    (radius * 0.98, shaft + 0.1),
                ],
                16,
            )
            for z in (shaft * 0.22, shaft * 0.89):
                m.turn(
                    p.trim,
                    (x, y, eave + z),
                    [(radius * 0.93, 0), (radius * 0.99, min(0.24, shaft * 0.09))],
                    16,
                )
            m.turn(
                p.roof,
                (x, y, eave + shaft),
                [(radius, 0), (radius * 0.77, rise * 0.074), (0.055, rise * 0.43)],
                16,
            )
            for i in range(8):
                a = pi * i / 4
                m.box(
                    "ink",
                    (
                        x + 0.91 * radius * sin(a),
                        y - 0.91 * radius * cos(a),
                        eave + shaft * 0.54,
                    ),
                    (radius * 0.16, min(0.14, radius * 0.16), min(1.85, shaft * 0.4)),
                    a,
                )


def _shield(m, x, y, z, w, h, p):
    """Shield with a gilded lozenge, facing -Y."""
    m.profile(
        p.accent,
        [
            (x, z),
            (x + w / 2, z + h * 0.32),
            (x + w / 2, z + h),
            (x - w / 2, z + h),
            (x - w / 2, z + h * 0.32),
        ],
        y,
        0.070,
    )
    m.profile(
        "brass",
        [
            (x, z + h * 0.15),
            (x + 0.3 * w, z + h * 0.58),
            (x, z + h * 0.91),
            (x - 0.3 * w, z + h * 0.58),
        ],
        y - 0.045,
        0.054,
    )


def _fort_bays(span):
    return max(3, 2 * round((span / 5.95 - 1) / 2) + 1)


def _fort_portal(m, span, y, eave, main, p):
    """Broad masonry arch and heraldry frame a retained human-scale doorway."""
    radius = min(span * 0.20, eave * 0.23, 2.46 if main else 1.73)
    spring = min(3.55 if main else 2.86, eave * 0.56)
    breadth = radius * 0.28
    # Dark recess behind the arch. The entrance cut passes through the backing.
    box(m, "mahogany", 0, y - 0.036, 0.16, radius * 2, 0.124, spring - 0.16)
    m.profile(
        "walnut",
        [
            (radius * cos(pi * i / 12), spring + radius * sin(pi * i / 12))
            for i in range(13)
        ],
        y - 0.066,
        0.154,
    )
    m.arc(p.trim, (0, y - 0.24, spring), radius, breadth, 0.60, n=16)
    for s in (-1, 1):
        x = s * radius
        box(m, p.trim, x, y - 0.24, 0, breadth, 0.60, spring)
        for z in (0, spring - 0.31):
            box(m, "paving", x, y - 0.27, z, breadth + 0.24, 0.64, 0.31)
        if main and eave > 8 and span > 13:
            # Long banners emphasise the entrance bay across storeys. Their
            # brackets are embedded in the wall rather than hung in space.
            offset = s * span / (2 * _fort_bays(span))
            top = eave * 0.89
            width = min(1.7, span * 0.091)
            height = min(eave * 0.47, 12.6)
            box(m, "brass", offset, y - 0.26, top, width + 0.35, 0.59, 0.16)
            box(m, p.accent, offset, y - 0.48, top - height, width, 0.061, height)
            box(
                m, "brass", offset, y - 0.52, top - height, width, 0.034, height * 0.045
            )
            box(
                m,
                "brass",
                offset,
                y - 0.52,
                top - height * 0.78,
                width * 0.15,
                0.04,
                height * 0.68,
            )
            box(
                m,
                "brass",
                offset,
                y - 0.52,
                top - height * 0.39,
                width * 0.83,
                0.04,
                0.25,
            )
    crest_height = min(radius * 0.77, spring * 0.57)
    _shield(
        m,
        0,
        y - 0.515,
        spring + radius - crest_height * 0.48,
        radius * 0.59,
        crest_height,
        p,
    )


def _fort_elevation(m, span, depth, side, transverse, eave, levels, p, main):
    """Masonry bay groups with loopholes below and taller lancets above."""

    def facing(c, x, z, width, reach, height):
        y = side * (depth / 2 + reach / 2 - 0.037)
        if transverse:
            box(m, c, y, x, z, reach, width, height)
        else:
            box(m, c, x, y, z, width, reach, height)

    pitch = (eave - 0.18) / levels
    n = _fort_bays(span)
    step = span / n
    front = side < 0 and not transverse
    for i, x in enumerate(row(n, span)):
        center = i == n // 2
        for level in range(levels):
            if (
                front
                and center
                and level * pitch < min(eave * 0.84, 7.2 if main else 5.2)
            ):
                continue
            # Deep sills, narrow lower lights, paired upper windows and a
            # taller great-hall storey under the corbelled wall head.
            grand = level == levels - 1 or level == levels // 2 and levels >= 5
            pair = grand and step > 3.8
            height = min(pitch - 1.58, 2.58 if grand else 1.47 if level else 1.19)
            width = min(step * 0.48, 1.18 if grand else (0.95 if level else 0.88))
            base = level * pitch + 1.04
            for u in [x - width * 0.66, x + width * 0.66] if pair else [x]:
                facing("glass", u, base, width, 0.118, height)
                facing(p.trim, u, base - 0.15, width + 0.32, 0.33, 0.15)
                if grand:
                    facing("brass", u, base, 0.077, 0.155, height)
                    # The opening remains an uninterrupted pane below the arch.
                    path = [
                        (u + width * 0.5, base + height),
                        (u, base + height + 0.31),
                        (u - width * 0.5, base + height),
                    ]
                    if transverse:
                        path = [(-a, b) for a, b in reversed(path)]
                    m.profile(
                        "ink",
                        path,
                        side * (depth / 2 + 0.035),
                        0.135,
                        axis=X if transverse else Y,
                    )
                else:
                    facing("ink", u, base + height * 0.58, width + 0.32, 0.104, 0.115)
        # Buttress faces project 53 cm at the foot then step back in two lifts.
        for sign in [-1, 1] if i == n - 1 else [-1]:
            v = x + sign * (step / 2)
            width = min(step * 0.20, 0.95 if main else 0.67)
            v = max(-span / 2 + width / 2, min(span / 2 - width / 2, v))
            facing("paving", v, 0, width, 0.57, eave * 0.27)
            facing(p.trim, v, eave * 0.27, width * 0.79, 0.44, eave * 0.62)
            facing(p.trim, v, eave * 0.89, width * 1.18, 0.55, eave * 0.11)
    for level in sorted({min(1, levels - 1), levels // 2, levels - 1}):
        if level:
            z = level * pitch
            gap = min(3, span * 0.25) if front and z < 6.6 else 0
            for x, length in (
                [(s * (span / 2 + gap) / 2, span / 2 - gap) for s in (-1, 1)]
                if gap
                else [(0, span)]
            ):
                facing("walnut", x, z - 0.135, length, 0.16, 0.16)
                facing("paving", x, z + 0.025, length, 0.26, 0.23)
    if front:
        gap = min(span * 0.20, eave * 0.23, 2.46 if main else 1.73)
        for s in (-1, 1):
            facing("paving", s * (span / 2 + gap) / 2, 0, span / 2 - gap, 0.23, 0.65)
    else:
        facing("paving", 0, 0, span, 0.23, 0.65)
    facing("walnut", 0, eave - 0.41, span, 0.30, 0.18)
    count = max(3, round(span / 1.4))
    for x in row(count, span):
        facing(p.trim, x, eave - 0.77, 0.44, 0.50, 0.61)


def _keep_crown(m, w, d, eave, rise, p):
    """Elevated, crenellated lookout overlooking the front gable."""
    width, depth = w * 0.38, d * 0.36
    height = rise * 0.84
    cap = min(0.83, height * 0.18)
    box(m, p.wall, 0, 0, eave, width, depth, height - cap * 1.15)
    box(
        m,
        p.trim,
        0,
        0,
        eave + height - cap * 1.29,
        width + 0.3,
        depth + 0.3,
        cap * 0.29,
    )
    for side in (-1, 1):
        for axis, span, thick in ((True, width, depth), (False, depth, width)):
            count = max(2, round(span / 1.84))
            edge = side * (thick / 2 - 0.21)
            for x in row(count, span):
                if axis:
                    box(
                        m,
                        p.trim,
                        x,
                        edge,
                        eave + height - cap,
                        span / count * 0.54,
                        0.50,
                        cap,
                    )
                else:
                    box(
                        m,
                        p.trim,
                        edge,
                        x,
                        eave + height - cap,
                        0.50,
                        span / count * 0.54,
                        cap,
                    )
        for x in row(3, width):
            box(
                m,
                "ink",
                x,
                side * depth / 2,
                eave + height * 0.57,
                0.34,
                0.12,
                height * 0.19,
            )
    _pennant(
        m,
        0,
        0,
        eave + height - cap,
        rise - height + cap,
        min(width * 0.41, 4.5),
        p.accent,
    )


def _facade(m, span, depth, side, transverse, eave, levels, style, p):
    """Place fenestration and pilasters in a local street elevation."""

    def detail(c, x, z, width, reach, height):
        y = side * depth / 2
        if transverse:
            box(m, c, y, x, z, reach, width, height)
        else:
            box(m, c, x, y, z, width, reach, height)

    pitch = (eave - 0.18) / levels
    bays = max(3, 2 * round((span / 3.65 - 1) / 2) + 1)
    module = span / bays
    for i, x in enumerate(row(bays, span)):
        for level in range(levels):
            if level == 0 and side < 0 and not transverse and i == bays // 2:
                continue
            w = module * (0.86 if style == "campus" else 0.55)
            z = level * pitch + 1.02
            h = min(pitch - 1.58, 2.4)
            detail("glass", x, z, w, 0.112, h)
            detail(p.trim, x, z - 0.12, w + 0.24, 0.31, 0.12)
            detail(p.trim, x, z + h, w + 0.18, 0.21, 0.13)
            detail(p.accent, x, z, 0.075, 0.16, h)
        if i > 0:
            detail(
                p.trim, x - module / 2, 0, min(module * 0.12, 0.32), 0.32, eave - 0.2
            )
    for level in range(1, levels):
        detail(p.trim, 0, pitch * level, span, 0.25, 0.17)


def _hall(m, w, d, h, style, p, main):
    eave, levels = section((w, d, h), style)
    span, depth = w - 1.2, d - 1.2
    box(m, p.wall, 0, 0, 0, span, depth, eave)
    for side in (-1, 1):
        if style == "fortified":
            _fort_elevation(m, span, depth, side, False, eave, levels, p, main)
            _fort_elevation(m, depth, span, side, True, eave, levels, p, main)
        else:
            _facade(m, span, depth, side, False, eave, levels, style, p)
            _facade(m, depth, span, side, True, eave, levels, style, p)
    y = -depth / 2
    if style == "fortified":
        _fort_portal(m, span, y, eave, main, p)
    box(m, p.trim, 0, y - 0.32, 0, 2.44, 0.49, 0.066)
    box(m, p.trim, 0, y - 0.16, 0.066, 2.12, 0.38, 0.09)
    box(m, "midglass" if style == "campus" else "walnut", 0, y, 0.156, 1.47, 0.20, 2.23)
    for side in (-1, 1):
        box(m, p.trim, side * 0.86, y, 0.156, 0.24, 0.52, 2.23)
        box(m, "brass", side * 0.13, y - 0.11, 1.08, 0.055, 0.08, 0.35)
    box(m, p.accent, 0, y - 0.26, 2.386, 2.44, 0.68, 0.19)
    box(m, p.trim, 0, 0, eave - 0.22, w - 0.42, d - 0.42, 0.22)
    if style == "campus":
        box(m, p.roof, 0, 0, eave, w, d, 0.32)
        box(
            m,
            p.accent,
            0,
            0,
            eave + 0.32,
            w * (0.62 if main else 0.3),
            d * 0.52,
            h - eave - 0.32,
        )
        return
    fortress = style == "fortified"
    ridge = eave + (h - eave) * 0.53 if main and fortress else h
    path = [(-d / 2, eave), (d / 2, eave), (0, ridge)]
    if style == "palace":
        path = [
            (-d / 2, eave),
            (d / 2, eave),
            (d * 0.29, ridge - 0.22),
            (0, ridge),
            (-d * 0.29, ridge - 0.22),
        ]
    roof = "rust" if fortress and not main else p.roof
    m.profile(roof, path, 0, w - 0.24, axis=X)
    for side in (-1, 1):
        # The ridge is horizontal. The two gables close its exposed ends.
        m.profile(p.trim, path, side * (w / 2 - 0.079), 0.12, axis=X)
        m.profile(
            p.wall,
            [(-d * 0.41, eave), (d * 0.41, eave), (0, eave + (ridge - eave) * 0.84)],
            side * (w / 2 - 0.03),
            0.06,
            axis=X,
        )
    if main and fortress:
        _bartizans(m, w, d, eave, h - eave, p)
        _keep_crown(m, w, d, eave, h - eave, p)
    if main:
        # A projecting pediment marks the public entrance on the long face.
        half = min(w * 0.17, 5.4)
        apex = eave + (ridge - eave) * (0.93 if fortress else 0.58)
        m.profile(
            p.trim,
            [
                (-half, eave - 0.21),
                (half, eave - 0.21),
                (0, apex),
            ],
            -d * 0.25 + 0.08,
            d * 0.5 - 0.06,
        )
        box(m, p.accent, 0, y - 0.19, eave - 0.31, half * 2, 0.71, 0.1)
        if fortress:
            _shield(
                m,
                0,
                -d / 2 + 0.085,
                eave + 0.06 * (apex - eave),
                half * 0.78,
                (apex - eave) * 0.58,
                p,
            )
    elif fortress:
        # Break the long red-tiled service wing into individual dormers.
        count = max(1, round(w / 6))
        span = min(w / count * 0.52, 2.3)
        z = eave + (ridge - eave) * 0.30
        for x in row(count, w):
            box(m, p.trim, x, -d * 0.33, eave, span, d * 0.30, z - eave)
            box(
                m,
                "glass",
                x,
                -d * 0.48,
                eave + 0.18 * (z - eave),
                span * 0.55,
                0.08,
                (z - eave) * 0.68,
            )
            m.profile(
                p.roof,
                [
                    (x - span * 0.62, z),
                    (x + span * 0.62, z),
                    (x, z + (ridge - eave) * 0.24),
                ],
                -d * 0.32,
                d * 0.35,
            )
    for x in row(2, w * 1.3):
        box(m, "brick", x, d * 0.18, eave, 0.68, 0.76, (ridge - eave) * 0.91)
        box(
            m,
            p.trim,
            x,
            d * 0.18,
            eave + (ridge - eave) * 0.91 - 0.02,
            0.81,
            0.88,
            min(0.15, (ridge - eave) * 0.09) + 0.02,
        )


def build(kind, size, style) -> Mesh:
    """Build one closed exterior with the supplied total [X,Y,Z] extent in metres."""
    require(isinstance(kind, str) and kind in _MINIMUM, "未知院区构件")
    require(isinstance(style, str) and style in _STYLES, "未知院区样式")
    require(
        isinstance(size, (list, tuple))
        and vector(list(size), 3, 0.1, 1600)
        and all(v >= floor for v, floor in zip(size, _MINIMUM[kind])),
        "院区构件尺寸不合适",
    )
    m = Mesh()
    p = _STYLES[style]
    if kind in ("hall", "wing"):
        _hall(m, *size, style, p, kind == "hall")
    else:
        {"wall": _wall, "gate": _gate, "tower": _tower}[kind](m, *size, style, p)
    return m
