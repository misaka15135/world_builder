"""MapBuildings-1. Hipped ridge and shaded flat terraces, ENU metres."""

from .building_parts import box, row


def hip(m, w, d, z, v, cover, timber):
    a, b = w / 2 - 0.23, d / 2 - 0.23
    ridge = a * (0.48, 0.64, 0.55)[v]
    rise = b * (0.49, 0.41, 0.53)[v]
    z += 0.16
    vertices = [
        (-a, -b, z),
        (a, -b, z),
        (a, b, z),
        (-a, b, z),
        (-ridge, 0, z + rise),
        (ridge, 0, z + rise),
    ]
    faces = [
        (0, 2, 1),
        (0, 3, 2),
        (0, 1, 5),
        (0, 5, 4),
        (1, 2, 5),
        (2, 3, 4),
        (2, 4, 5),
        (3, 0, 4),
    ]
    m.add(cover, vertices, faces)
    box(m, timber, 0, 0, z - 0.16, 2 * a, 2 * b, 0.18)
    box(m, cover, 0, 0, z + rise - 0.06, 2 * ridge + 0.81, 0.29, 0.31)
    for corner, peak in enumerate((4, 5, 5, 4)):
        m.beam(timber, vertices[corner], vertices[peak], 0.21)
    for sign in (-1, 1):
        for x in row(11, 2 * ridge):
            m.beam(cover, (x, sign * b, z + 0.025), (x, 0, z + rise + 0.025), 0.116)
        # Upturned timber finials at opposite ridge ends.
        m.beam(
            timber,
            (sign * ridge, 0, z + rise + 0.09),
            (sign * (ridge + 0.65), 0, z + rise + 0.55),
            0.22,
        )


def terrace(m, w, d, y, z, v, wall, timber):
    # Low coping walls and a partial timber shade leave the roof open.
    for s in (-1, 1):
        box(m, wall, 0, y + s * (d / 2 - 0.14), z, w, 0.28, 0.74)
        box(m, wall, s * (w / 2 - 0.14), y, z, 0.28, d - 0.56, 0.74)
        box(m, "stone", 0, y + s * (d / 2 - 0.14), z + 0.74, w + 0.09, 0.4, 0.11)
        box(m, "stone", s * (w / 2 - 0.14), y, z + 0.74, 0.4, d - 0.8, 0.11)
    x = w * (-0.20, 0.17, 0)[v]
    length = w * 0.44
    t = y + d * 0.15
    for s in (-1, 1):
        for side in (-1, 1):
            box(m, timber, x + side * length / 2, t + s * 1.6, z, 0.18, 0.18, 2.41)
        box(m, timber, x, t + s * 1.6, z + 2.36, length + 0.57, 0.18, 0.18)
    for u in row(9, length + 0.29, x):
        box(m, "oak", u, t, z + 2.51, 0.29, 3.92, 0.12)
