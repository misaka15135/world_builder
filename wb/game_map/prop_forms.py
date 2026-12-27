"""MapProps-1 primitives. Closed faceted profiles, local ENU metres."""

from math import cos, sin, tau

import numpy as np

SIDES = (-1, 1)


def loft(m, color, rings):
    """Join equal convex or radial cross-sections wound towards the last ring."""
    n = len(rings[0])
    verts = np.vstack(rings)
    faces = []
    for level in range(len(rings) - 1):
        start = level * n
        for j in range(n):
            a, b = start + j, start + (j + 1) % n
            faces.extend(((a, b, b + n), (a, b + n, a + n)))
    end = len(verts) - n
    verts = np.vstack([verts, verts[:n].mean(0), verts[end:].mean(0)])
    for j in range(n):
        k = (j + 1) % n
        faces.extend(((end + n, k, j), (end + n + 1, end + j, end + k)))
    m.add(color, verts, faces)


def chamfer(m, color, levels):
    """Eight-corner horizontal sections [west,east,half depth,Z,corner cut]."""
    rings = []
    for a, b, d, z, t in levels:
        rings.append(
            [
                (a + t, -d, z),
                (b - t, -d, z),
                (b, -d + t, z),
                (b, d - t, z),
                (b - t, d, z),
                (a + t, d, z),
                (a, d - t, z),
                (a, -d + t, z),
            ]
        )
    loft(m, color, rings)


def ring(cx, cy, z, radius, count, angle=0, aspect=1):
    return [
        (
            cx + radius * cos(angle + tau * j / count),
            cy + radius * aspect * sin(angle + tau * j / count),
            z,
        )
        for j in range(count)
    ]
