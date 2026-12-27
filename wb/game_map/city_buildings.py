"""MapBuildings-1. Waterfront offices, housing and transit. ENU metres."""

from math import cos, pi, sin

from wb.parametric.kit import X, rot

from .building_parts import (
    ACCENTS,
    box,
    cable,
    emblem,
    entrance,
    fan,
    octagon,
    roof,
    row,
)


def tower(m, w, d, v, neon=False):
    frame = ("silver", "limestone", "zinc")[v] if not neon else "obsidian"
    edge = ACCENTS["tower"][v] if not neon else "steel"
    glass = ("steel", "glass", "cobalt")[v] if not neon else "midglass"
    lit = ("neon_cyan", "neon_rose", "neon_mint")[v] if neon else "warm_window"
    stripe = ACCENTS["neonTower"][v] if neon else "sky"
    shadow = "asphalt" if neon else "slate"
    cy, podium = 1.04, 5.42
    street = cy - (d - 3.05) / 2
    box(m, shadow, 0, 0, 0, w, d, 0.18)
    octagon(m, glass, 0, cy, 0.18, w - 1, d - 3.05, 4.76, 1.34)
    for x in row(7, w - 3.1):
        if abs(x) > 0.01:
            box(m, frame, x, street - 0.09, 0.18, 0.34, 0.45, 4.76)
        box(m, edge, x, 2 * cy - street + 0.055, 0.18, 0.18, 0.14, 4.76)
    for s in (-1, 1):
        for y in row(5, d - 5.6, cy):
            box(m, frame, s * (w / 2 - 0.45), y, 0.18, 0.22, 0.36, 4.76)
        box(m, stripe, s * w * 0.287, street - 0.2, 3.42, w * 0.255, 0.12, 0.14)
    entrance(m, 0, street, 0.18, 4.3, 3.08, "ink", stripe, edge)
    box(m, frame, 0, street - 1.14, 3.74, w * 0.47, 2.34, 0.27)
    box(m, lit, 0, street - 2.33, 3.78, w * 0.43, 0.06, 0.125)
    for s in (-1, 1):
        m.beam(
            edge,
            (s * w * 0.21, street - 0.5, 0.18),
            (s * w * 0.176, street - 1.89, 3.74),
            0.22,
        )
    octagon(m, shadow, 0, cy, 4.94, w - 0.42, d - 2.42, 0.48, 1.57)

    # Each tier uses a clipped curtain wall, slender slab edges and continuous
    # vertical fins. Moving the core between tiers gives different silhouettes.
    added = 4 if neon else 0
    tiers = (
        [(11 + added, 0.84, 0.78, -0.026), (3, 0.62, 0.62, -0.073)],
        [(15 + added, 0.82, 0.79, 0.04), (5, 0.57, 0.65, 0.125)],
        [(11 + added, 0.86, 0.8, 0), (8, 0.70, 0.68, 0), (5, 0.52, 0.54, 0.03)],
    )[v]
    z = podium
    pitch = 3.46
    for k, (floors, fw, fd, shift) in enumerate(tiers):
        a, b = w * fw, d * fd
        x = w * shift
        front = cy - b / 2
        height = floors * pitch
        cut = min(2.2, a * 0.1)
        octagon(m, glass, x, cy, z, a, b, height, cut)
        for i in range(floors):
            t = z + i * pitch
            mid = i % 4 == 0
            octagon(
                m,
                stripe if neon and mid else shadow if i % 3 else frame,
                x,
                cy,
                t,
                a + 0.23,
                b + 0.23,
                0.34 if mid else 0.22,
                cut,
            )
            u = ((i * 7 + v * 2 + k) % 5 - 2) * (a - 2 * cut) / 5
            # Offset illuminated offices break the rhythm across every face.
            box(
                m,
                lit if i % 4 == 1 or neon and i % 3 == 0 else stripe,
                x + u,
                front - 0.046,
                t + 0.94,
                (a - 2 * cut) * 0.157,
                0.107,
                1.47,
            )
            if i % 3 == 0:
                box(
                    m,
                    lit if neon or i % 2 == 0 else stripe,
                    x - u,
                    cy + b / 2 + 0.036,
                    t + 0.81,
                    (a - 2 * cut) * 0.16,
                    0.095,
                    1.57,
                )
            elif i % 3 == 1 or k == 0:
                side = -1 if (i + v) % 2 else 1
                box(
                    m,
                    lit if i % 4 == 2 else stripe,
                    x + side * (a / 2 + 0.04),
                    cy + (b * 0.145 if i % 4 else -b * 0.145),
                    t + 0.78,
                    0.102,
                    b * 0.22,
                    1.61,
                )
        for s in (-1, 1):
            for u in row(6 - k, a - 2 * cut, x):
                box(m, edge, u, cy + s * (b / 2 + 0.15), z, 0.14, 0.34, height)
            for u in row(4 if k == 0 else 3, b - 2 * cut, cy):
                box(m, frame, x + s * (a / 2 + 0.123), u, z, 0.28, 0.24, height)
            # Wrap a contrasting vertical pier around each chamfered corner.
            for t in (-1, 1):
                m.box(
                    edge if not neon else lit,
                    (
                        x + s * (a - cut + 0.12) / 2,
                        cy + t * (b - cut + 0.12) / 2,
                        z + height / 2,
                    ),
                    (0.43, 0.28, height),
                    s * t * pi / 4,
                )
        if k == 0:
            side = -1 if v != 1 else 1
            spine = x + side * (a / 2 - cut - 0.45)
            box(m, frame, spine, front - 0.34, z, 1.49, 0.76, height + 1.65)
            box(m, stripe, spine, front - 0.744, z + 0.15, 0.19, 0.07, height + 1.08)
            if neon:
                q = z + height * 0.45
                box(m, "ink", spine, front - 0.82, q - 5.8, 2.37, 0.57, 11.6)
                for i in range(4):
                    emblem(
                        m,
                        spine,
                        front - 1.105,
                        q - 3.7 + i * 2.47,
                        0.86,
                        lit if i % 2 else stripe,
                        (i + v) % 3,
                    )
        z += height
        octagon(m, frame, x, cy, z - 0.04, a + 0.49, b + 0.49, 0.39, cut)
        z += 0.35
    # Skyline details belong to their own footprints, never to neighbouring lots.
    if v == 0:
        box(m, shadow, x, cy, z, a * 0.67, b * 0.6, 1.19)
        for s in (-1, 1):
            fan(m, x + s * 2.13, cy, z + 1.19, frame, "ink", 1.29)
    elif v == 1:
        box(m, shadow, x, cy, z, a * 0.83, b * 0.75, 1.84)
        for s in (-1, 1):
            y = cy + s * b * 0.35
            m.profile(
                frame,
                [
                    (x - a * 0.44, z + 1.84),
                    (x + a * 0.44, z + 1.84),
                    (x + a * 0.44, z + 7.72),
                    (x - a * 0.44, z + 2.36),
                ],
                y,
                0.51,
            )
            m.beam(
                lit,
                (x - a * 0.44, y, z + 2.37),
                (x + a * 0.44, y, z + 7.73),
                0.17,
                0.55,
            )
        for i in range(4):
            box(
                m,
                edge,
                x + a * (0.06 + 0.085 * i),
                cy,
                z + 1.84,
                0.19,
                b * 0.70,
                3.46 + i * 0.49,
            )
    else:
        for i in range(3):
            octagon(
                m,
                shadow if i % 2 else edge,
                x,
                cy,
                z,
                a * (0.78 - i * 0.16),
                b * (0.78 - i * 0.16),
                2.28,
                0.84,
            )
            z += 2.28
        m.rod(frame, (x, cy, z), (x, cy, z + 8.5), 0.31, 8, 0.105)
        m.rod(lit, (x, cy, z + 8.5), (x, cy, z + 9.04), 0.135, 8)
    if neon:
        x0 = x - a * (0.16 if v == 2 else 0.36)
        m.rod(edge, (x0, cy, z), (x0, cy, z + 9.7), 0.166, 8, 0.087)
        m.rod(stripe, (x0, cy, z + 9.7), (x0, cy, z + 10.6), 0.131, 8)
        for i in range(3):
            box(m, edge, x0, cy, z + 6.7 + i * 0.89, 2.78 - i * 0.48, 0.12, 0.14)
        cable(m, lit, (x0, cy, z + 6.83), (x + a * 0.14, cy, z), 1.45, 6, 0.066)


def apartment(m, w, d, v):
    wall = ("limestone", "brick", "mist")[v]
    trim = ACCENTS["apartment"][v]
    pane, rail = "glass", "steel"
    floors = [4, 6, 8][v]
    street = -d / 2 + 1.82
    back = d / 2 - 0.46
    y = (street + back) / 2
    a, b = w - 1, back - street
    z = 3.39
    box(m, "stone", 0, 0, 0, w, d, 0.14)
    box(m, "slate", 0, y, 0.14, a - 0.36, b - 0.36, z - 0.14)
    entrance(m, 0, street + 0.18, 0.14, 2.36, 2.68, "ink", "warm_window", trim)
    # A service entrance and clerestories face the quieter rear courtyard.
    box(m, trim, 0, back - 0.115, 0.14, 1.7, 0.18, 2.62)
    box(m, "ink", 0, back - 0.008, 0.14, 1.38, 0.097, 2.41)
    box(m, "stone", 0, back + 0.112, 2.76, 1.99, 0.625, 0.12)
    for s in (-1, 1):
        box(m, pane, s * w * 0.268, street + 0.11, 0.68, w * 0.266, 0.23, 2.09)
        box(m, pane, s * w * 0.268, back - 0.125, 0.97, w * 0.223, 0.18, 1.72)
        box(m, wall, s * w * 0.268, back - 0.043, 0.97, 0.14, 0.173, 1.72)
        box(m, pane, s * (a / 2 - 0.13), y, 1.34, 0.186, b * 0.58, 1.37)
        for q in (0.147, 0.39):
            box(m, wall, s * w * q, street - 0.31, 0.14, 0.38, 1.33, z - 0.14)
    h = floors * 3.04
    box(m, wall, 0, y, z, a, b, h)
    box(m, trim, 0, street - 0.22, z, 2.63, 0.6, h + 1.06)
    box(m, pane, 0, street - 0.58, z + 0.42, 1.86, 0.14, h + 0.29)
    for i in range(floors):
        t = z + i * 3.04
        box(m, "stone", 0, street - 0.63, t + 0.16, 2.24, 0.34, 0.19)
        # A continuous back facade with two bedroom ribbons and side returns.
        for s in (-1, 1):
            shade = "warm_window" if (i + v + s * 2) % 5 == 0 else pane
            x = s * w * 0.265
            box(m, shade, x, street - 0.054, t + 0.24, w * 0.294, 0.15, 2.27)
            box(m, wall, x, street - 0.15, t + 0.23, 0.14, 0.20, 2.39)
            box(
                m,
                pane if i % 3 or s < 0 else "warm_window",
                x,
                back + 0.045,
                t + 0.86,
                w * 0.231,
                0.14,
                1.55,
            )
            box(m, "stone", x, back + 0.124, t + 0.71, w * 0.25, 0.24, 0.15)
            box(m, pane, s * (a / 2 + 0.058), y, t + 0.77, 0.14, b * 0.63, 1.66)
            if v == 1 or (i + v + s // 2) % 3:
                box(m, "stone", x, street - 0.73, t, w * 0.335, 1.53, 0.18)
                box(m, rail, x, street - 1.421, t + 0.18, w * 0.33, 0.122, 0.89)
                box(m, trim, x, street - 1.42, t + 1.07, w * 0.337, 0.158, 0.082)
                box(
                    m,
                    trim,
                    x + s * (w * 0.165 - 0.077),
                    street - 0.73,
                    t + 0.18,
                    0.154,
                    1.29,
                    2.86,
                )
            else:
                box(m, trim, x, street - 0.28, t + 0.2, w * 0.32, 0.59, 0.19)
    for s in (-1, 1):
        for k in (-1, 1):
            box(m, trim, s * (a / 2 + 0.14), y + k * b * 0.158, z, 0.154, 0.28, h)
        box(m, trim, s * 0.43 * w, back + 0.12, z, 0.21, 0.28, h)
    z += h
    box(m, "stone", 0, y, z, a + 0.64, b + 0.64, 0.31)
    z += 0.31
    if v == 0:
        roof(m, 0, y, z, a + 0.58, b, 2.16, wall, trim, "slate", ribs=4)
        box(m, "slate", -w * 0.19, y + 2, z, 0.76, 0.83, 2.66)
    elif v == 1:
        box(m, wall, -w * 0.236, y, z, 4.86, 3.54, 2.39)
        box(m, "stone", -w * 0.236, y, z + 2.39, 5.13, 3.89, 0.22)
        for u in row(4, 7.54, 3.87):
            box(m, "slate", u, y, z, 0.12, 0.26, 0.87)
            m.box("ink", (u, y, z + 0.88), (1.78, 3.37, 0.14), rot(0.36, X))
            for t in (-0.5, 0.5):
                m.box(
                    rail, (u + t * 0.88, y, z + 0.96), (0.06, 3.37, 0.063), rot(0.36, X)
                )
    else:
        x = -w * 0.243
        box(m, "slate", x, y, z, 3.6, 3.6, 0.58)
        m.turn(
            trim,
            (x, y, z + 0.58),
            [(1.29, 0), (1.45, 0.24), (1.45, 2.36), (0.34, 2.86)],
            12,
        )
        for level in (0.95, 2.69):
            m.rod("stone", (x, y, z + level), (x, y, z + level + 0.089), 1.49, 12)
        fan(m, 3.4, y, z, "stone", "ink", 1.31)


def station(m, w, d, v):
    """Glazed concourse, columned porte-cochère and a ribbed train-shed roof."""
    wall = ("limestone", "silver", "mist")[v]
    roof_color = ("patina", "steel", "brick")[v]
    trim = ACCENTS["station"][v]
    z = 5.34
    front, back = -d / 2 + 3.2, d / 2 - 0.61
    y, b = (front + back) / 2, back - front
    box(m, "slate", 0, 0, 0, w, d, 0.18)
    box(m, "glass", 0, y, 0.18, w - 1.04, b, z - 0.18)
    for s in (-1, 1):
        for u in row(7, b, y):
            box(m, wall, s * (w / 2 - 0.5), u, 0.18, 0.39, 0.23, z - 0.18)
        for x in row(6, w * 0.94):
            box(m, wall, x, y + s * (b / 2 + 0.09), 0.18, 0.36, 0.42, z - 0.18)
        entrance(m, s * 2.82, front, 0.18, 3.04, 2.92, "ink", "sky", trim)
        for dx in (0.31, 0.451):
            x = s * w * dx
            box(m, wall, x, front - 2.38, 0.18, 0.4, 0.4, 3.1)
            for t in (-1, 1):
                m.beam(
                    trim,
                    (x, front - 2.38, 2.23),
                    (x + t * 0.93, front - 2.38, 3.49),
                    0.2,
                )
    box(m, roof_color, 0, front - 1.39, 3.32, w - 0.55, 3.18, 0.33)
    box(m, trim, 0, front - 3, 3.35, w - 0.47, 0.08, 0.17)
    box(m, "ink", 0, back + 0.102, 0.18, w * 0.52, 0.223, 3.23)
    for s in (-1, 1):
        box(m, "sky", s * w * 0.151, back + 0.244, 0.18, w * 0.172, 0.091, 2.98)
        box(m, trim, s * w * 0.151, back + 0.293, 0.18, 0.094, 0.059, 2.98)
    box(m, roof_color, 0, back + 0.242, 3.41, w * 0.59, 0.673, 0.22)
    box(m, wall, 0, y, z, w - 0.29, b + 0.82, 0.36)
    z += 0.36
    count = (1, 3, 2)[v]
    span = (w - 0.84) / count
    for x in row(count, w - 0.84):
        r = span * 0.5
        h = (3.48, 2.95, 4.55)[v]
        top = [(x + r * cos(i * pi / 10), z + h * sin(i * pi / 10)) for i in range(11)]
        m.profile(roof_color, top, y, b + 0.27)
        for s in (-1, 1):
            yy = y + s * (b / 2 + 0.176)
            m.profile("sky", top, yy, 0.076)
            for a, q in zip(top, top[1:]):
                m.beam(wall, (a[0], yy, a[1]), (q[0], yy, q[1]), 0.18, 0.175)
            for xx, zz in top[2:10:2]:
                box(m, wall, xx, yy + s * 0.075, z, 0.105, 0.106, zz - z)
        for xx, zz in top[2:10:2]:
            box(m, "sky", xx, y, zz - 0.07, 0.12, b + 0.25, 0.15)
    # In the double-vault station the clock sits above a separate end stair.
    x = (0, -span, w * 0.354)[v]
    h = (3.65, 4.85, 6.28)[v]
    box(m, wall, x, front - 0.64, 3.65, 3.51, 1.24, h)
    box(m, roof_color, x, front - 0.64, 3.65 + h, 3.87, 1.57, 0.37)
    clock = 3.65 + h - 1.71
    m.rod("ink", (x, front - 1.26, clock), (x, front - 1.49, clock), 1.22, 16)
    m.rod("warm_window", (x, front - 1.49, clock), (x, front - 1.58, clock), 1.085, 16)
    m.beam(
        "ink", (x, front - 1.61, clock), (x - 0.49, front - 1.61, clock + 0.36), 0.092
    )
    m.beam(
        "ink", (x, front - 1.61, clock), (x + 0.24, front - 1.61, clock + 0.86), 0.072
    )
    for angle in (0, pi / 2, pi, 3 * pi / 2):
        box(
            m,
            trim,
            x + 0.91 * sin(angle),
            front - 1.596,
            clock + 0.91 * cos(angle) - 0.072,
            0.144,
            0.046,
            0.144,
        )
