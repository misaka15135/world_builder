"""FieldSurface-1. Fitted benches, rows and water in ENU metres, static WIR geometry."""

from collections import Counter
from functools import lru_cache
from math import ceil, dist

from . import planting

FARMS = ("paddy", "crop", "orchard")


def between(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def sampler(points):
    """Map unit-square coordinates to a bent cell, preserving all shared seam knots."""

    @lru_cache(maxsize=256)
    def sample(u, v):
        col, row = int(u >= 0.5), int(v >= 0.5)
        k = 3 * row + col
        x, y = 2 * u - col, 2 * v - row
        return between(
            between(points[k], points[k + 1], x),
            between(points[k + 3], points[k + 4], x),
            y,
        )

    return sample


@lru_cache(maxsize=128)
def triangles(w, d):
    """Closed rectangular lattice. Parameter axes preserve orientation for both river axes."""
    faces = []
    count = w * d
    for j in range(d - 1):
        for i in range(w - 1):
            a = j * w + i
            for l, m, n in ((a, a + 1, a + w + 1), (a, a + w + 1, a + w)):
                faces.extend([(l, m, n), (l + count, n + count, m + count)])
    rim = [
        *range(w),
        *range(2 * w - 1, count, w),
        *range(count - 2, count - w - 1, -1),
        *range(count - 2 * w, -1, -w),
    ]
    for a, b in zip(rim, rim[1:]):
        faces.extend([(a + count, b + count, b), (a + count, b, a)])
    return faces


def slab(mesh, color, at, us, vs, bottom, top):
    grid = [at(u, v) for v in vs for u in us]
    verts = [(x, y, z if top is None else top) for x, y, z in grid]
    mesh.add(
        color,
        verts + [(x, y, bottom) for x, y, _ in verts],
        triangles(len(us), len(vs)),
    )


def length(at, u, v, start, end):
    """Measure a polyline through the same halfway knot used for the mesh."""
    if u is not None:
        points = [at(u, t) for t in (start, 0.5, end)]
    else:
        points = [at(t, v) for t in (start, 0.5, end)]
    return sum(dist(a[:2], b[:2]) for a, b in zip(points, points[1:]))


def terrace(mesh, rng, points, area, plant):
    """Keep outer vertices on the terrain. Cut or fill only the inset strips."""
    at = sampler(points)
    detail = area["detail"]
    wet = area["use"] == "paddy"
    orchard = (
        detail.get("habit") == "tree"
        or area["use"] == "orchard"
        and detail.get("habit") != "row"
    )
    irrigate = wet or detail.get("irrigation", False)
    trail = detail["path"]
    across = min(dist(points[j][:2], points[j + 2][:2]) for j in (0, 3, 6))
    along = dist(points[1][:2], points[7][:2])
    rise = abs(points[3][2] - points[5][2])
    # Split a steep span into smaller level basins. A shared bank joins neighbours.
    n = min(3, max(1, int(across / 6)), max(1, ceil(rise / 2.8)))
    levels = [at((i + 0.5) / n, 0.5)[2] for i in range(n)]
    stats = Counter(terraces=n)
    margin = min(0.13, max(0.045, 0.95 * n / across)) if trail else 0.047
    lip = min(0.14, max(0.04, 0.95 / along)) if trail else 0.047
    us = sorted(
        {
            0.0,
            0.5,
            1.0,
            *(v for i in range(n) for v in ((i + margin) / n, (i + 1 - margin) / n)),
        }
    )
    vs = (0.0, lip, 0.5, 1 - lip, 1.0)

    def bed(u, v):
        x, y, z = at(u, v)
        if u in (0, 1) or v in (0, 1):
            return x, y, z
        # The middle sample on a bank is shared by both terrace faces.
        if n == 2 and u == 0.5:
            return x, y, sum(levels) * 0.5
        return x, y, levels[int(u * n)]

    slab(mesh, "sand" if trail else "olive", bed, us, vs, 0, None)
    if trail:
        stats["pathCells"] = 1
    for i, z in enumerate(levels):
        l, r = (i + margin) / n, (i + 1 - margin) / n
        front, back = lip, 1 - lip
        width, depth = r - l, back - front

        def strip(
            color, x0, x1, y0, y1, base, top, l=l, width=width, front=front, depth=depth
        ):
            u0, u1 = l + width * x0, l + width * x1
            v0, v1 = front + depth * y0, front + depth * y1
            slab(
                mesh,
                color,
                at,
                (u0, u1),
                (v0, 0.5, v1) if v0 < 0.5 < v1 else (v0, v1),
                base,
                top,
            )

        soil = "water" if wet else "burr"
        strip(soil, 0, 1, 0, 1, z, z + 0.08)
        # Bunds and the feeder are built on the same level as the basin.
        for x0 in (0, 0.964):
            strip("olive", x0, x0 + 0.036, 0, 1, z + 0.08, z + 0.24)
        for y0 in (0, 0.962):
            strip("olive", 0.036, 0.964, y0, y0 + 0.038, z + 0.08, z + 0.21)
        if irrigate:
            strip("water", 0.036, 0.114, 0.038, 0.962, z + 0.08, z + 0.123)
            strip("ochre", 0.114, 0.144, 0.038, 0.962, z + 0.08, z + 0.24)
            stats["channelLengthM"] += length(
                at, l + width * 0.075, None, front + depth * 0.038, back - depth * 0.038
            )
        start = 0.158 if irrigate else 0.045
        usable = 0.95 - start
        rows = max(1, round(detail["rows"] / n))
        if not wet and planting.specialized(detail):

            def locate(
                u,
                v,
                l=l,
                width=width,
                front=front,
                depth=depth,
                start=start,
                usable=usable,
                z=z,
            ):
                x, y, _ = at(
                    l + width * (start + usable * u), front + depth * (0.06 + 0.88 * v)
                )
                return x, y, z + 0.08

            stats.update(
                planting.rows(
                    mesh,
                    rng,
                    detail,
                    locate,
                    across * width * usable,
                    along * depth * 0.88,
                    rows,
                )
            )
        elif orchard:
            cols = min(rows, max(1, int(across / n / 4)))
            count = max(1, min(5, int(along / 4)))
            height = min(6, across * width * usable / cols, along * depth / count)
            species = detail["trees"] if detail["trees"] != "none" else "broad"
            for a in range(cols):
                for b in range(count):
                    x, y, _ = at(
                        l + width * (start + usable * (a + 0.5) / cols),
                        front + depth * (b + 0.5) / count,
                    )
                    plant(
                        mesh,
                        rng,
                        x,
                        y,
                        z + 0.08,
                        height * rng.uniform(0.7, 0.95),
                        species,
                    )
                    stats["trees"] += 1
        else:
            for j in range(rows):
                x0 = start + usable * (j + 0.17) / rows
                strip(
                    rng.choice(["lime", "grass", "olive"]),
                    x0,
                    x0 + 0.60 * usable / rows,
                    0.06,
                    0.94,
                    z + 0.08,
                    z + rng.uniform(0.27, 0.55),
                )
                stats["plantingRows"] += 1
    return stats, levels


def trail_evidence(cells, merged=()):
    """Count each shared path once. Point contacts are not walkable links."""
    edges = {}
    for points in cells.values():
        for i, j, k in ((0, 1, 2), (2, 5, 8), (6, 7, 8), (0, 3, 6)):
            if points[j] in merged:
                continue
            edges[points[j]] = dist(points[i], points[j]) + dist(points[j], points[k])
    groups = 0
    remaining = set(cells)
    while remaining:
        queue = [remaining.pop()]
        groups += 1
        while queue:
            p = queue.pop()
            for q in neighbors(p):
                if q in remaining:
                    remaining.remove(q)
                    queue.append(q)
    return dict(pathLengthM=round(sum(edges.values()), 3), pathGroups=groups)


def neighbors(p):
    i, j = p
    return ((i + 1, j), (i - 1, j), (i, j - 1), (i, j + 1))
