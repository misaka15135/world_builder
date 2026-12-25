"""LandRegions-2. Static, cell-local walking surfaces and wet hollows in ENU metres."""

from collections import defaultdict, deque
from math import cos, dist, sin, tau

from .terraced_land import neighbors, sampler, slab


def grade(a, b):
    return abs(a[2] - b[2]) / max(dist(a[:2], b[:2]), 1e-6)


def connected(seed, cells, limit):
    parent = {seed: None}
    pending = deque([seed])
    while pending:
        here = pending.popleft()
        for other in neighbors(here):
            if other in cells and other not in parent:
                edge = 4 + (other[0] - here[0]) + 3 * (other[1] - here[1])
                middle = cells[here][edge]
                if (
                    max(grade(cells[here][4], middle), grade(middle, cells[other][4]))
                    > limit
                ):
                    continue
                parent[other] = here
                pending.append(other)
    return parent


def route(cells):
    """Choose a long continuous walk inside the largest connected part of a region."""
    group = {}
    for limit in (0.14, 0.22, 0.34):
        remaining = set(cells)
        while remaining:
            reached = connected(min(remaining), {k: cells[k] for k in remaining}, limit)
            remaining.difference_update(reached)
            if len(reached) > len(group):
                group = reached
        if len(group) >= min(6, len(cells)):
            break
    if not group:
        return {}, {}
    start = next(reversed(group))
    parent = connected(start, {k: cells[k] for k in group}, limit)
    node = next(reversed(parent))
    arms = defaultdict(set)
    # Connect shared edge midpoints through each cell centre. A one-cell
    # region still gets a walk, bounded by the two edges of that cell.
    while parent[node] is not None:
        other = parent[node]
        di, dj = other[0] - node[0], other[1] - node[1]
        arms[node].add(4 + di + 3 * dj)
        arms[other].add(4 - di - 3 * dj)
        node = other
    if not arms:
        pts = cells[node]
        arms[node].update(
            min(
                ((1, 7), (3, 5)),
                key=lambda row: max(grade(pts[4], pts[i]) for i in row),
            )
        )
    edges = [(cells[k][4], cells[k][i]) for k, row in arms.items() for i in row]
    return arms, dict(
        trailCells=len(arms),
        trailSegments=len(edges),
        trailLengthM=round(sum(dist(a, b) for a, b in edges), 3),
        maxTrailGrade=round(max(grade(a, b) for a, b in edges), 3),
    )


def walk(mesh, base, points, arms, *, edged=False):
    """Cut the path into the surface instead of laying a beam over a hillside."""
    at = sampler(points)
    across = dist(points[3][:2], points[5][:2])
    along = dist(points[1][:2], points[7][:2])

    def knots(length):
        pad = min(0.22, 0.92 / length)
        return ((0, 0.5 - pad), (0.5 - pad, 0.5, 0.5 + pad), (0.5 + pad, 1))

    us, vs = knots(across), knots(along)
    for i in range(3):
        for j in range(3):
            arm = 4 + i - 1 + (j - 1) * 3
            color = (
                ("ochre" if base == "sand" else "sand")
                if arm == 4 or arm in arms
                else base
            )
            if edged and arm in arms and arm != 4:
                a, mid, b = us[i] if i == 1 else vs[j]
                knots = (a, a + (mid - a) * 0.24, mid, b - (b - mid) * 0.24, b)
                for k in range(4):
                    strip = knots[k : k + 2]
                    slab(
                        mesh,
                        "trail_edge" if k in (0, 3) else color,
                        at,
                        strip if i == 1 else us[i],
                        vs[j] if i == 1 else strip,
                        0,
                        None,
                    )
            else:
                slab(mesh, color, at, us[i], vs[j], 0, None)


def marsh(mesh, points, rng):
    """Small level pools, with a sloping rim that meets the surrounding land."""
    at = sampler(points)
    level = points[4][2]
    cuts = (0, 0.10, 0.5, 0.90, 1)

    def bed(u, v):
        x, y, z = at(u, v)
        return x, y, z if u in (0, 1) or v in (0, 1) else level

    slab(mesh, "olive", bed, cuts, cuts, 0, None)
    # Independent scalloped pool silhouettes. Use explicit centre fans so
    # recesses along the waterline do not cut across the opposite shore.
    n = 16
    u, v = rng.uniform(0.45, 0.55), rng.uniform(0.45, 0.55)
    rx, ry = rng.uniform(0.2, 0.34), rng.uniform(0.2, 0.34)
    shore = []
    for i in range(n):
        angle = tau * i / n
        f = rng.uniform(0.67, 1)
        shore.append((u + rx * f * cos(angle), v + ry * f * sin(angle)))
    vertices = [
        (*at(x, y)[:2], z) for z in (level, level + 0.06) for x, y in [*shore, (u, v)]
    ]
    faces = []
    for i in range(n):
        j = (i + 1) % n
        a, b = i + n + 1, j + n + 1
        faces.extend(((n, j, i), (2 * n + 1, a, b), (i, j, b), (i, b, a)))
    mesh.add("water", vertices, faces)
    span = min(dist(points[1][:2], points[7][:2]), dist(points[3][:2], points[5][:2]))
    for q, s in shore[::4]:
        x, y, _ = at(0.23 * u + 0.77 * q, 0.23 * v + 0.77 * s)
        r = min(0.09, span * 0.012)
        for side in (-1, 0, 1):
            h = min(0.95, span * 0.23) * rng.uniform(0.54, 1.0)
            mesh.box(
                "lime" if side else "olive",
                (x + side * r * 1.6, y, level + 0.06 + h / 2),
                (r, r, h),
            )
    return dict(pools=1, reedClumps=4)
