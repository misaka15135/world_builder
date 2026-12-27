"""Fit a rectangular room block to a compound WIR exterior, local ENU metres.

These are geometric proposals only. Every accepted prism still has to pass
a separate solid difference proof against the original 3D support pieces.
"""

import numpy as np
import shapely as sh


def _grid(values, diagonal):
    coords = np.unique(np.round(values, 7))
    if diagonal:
        # Sloping edges have useful contact points between mesh vertices.
        coords = np.unique(np.r_[coords, np.linspace(coords[0], coords[-1], 65)])
    if len(coords) > 145:
        coords = coords[np.linspace(0, len(coords) - 1, 145).round().astype(int)]
    return coords


def rectangles(footprint, minimum):
    """Maximal axis-aligned rectangles on exact rectilinear edge coordinates.

    A monotone histogram stack accepts different column and row widths.
    Faceted curved edges use a bounded, conservative subdivision. A cell
    crossing the exterior, a re-entrant corner or a courtyard is never filled.
    """
    polygon = footprint.simplify(1e-8, preserve_topology=True)
    if polygon.is_empty or polygon.area < minimum[0] * minimum[1]:
        return
    left, bottom, right, top = polygon.bounds
    if right - left < minimum[0] - 1e-7 or top - bottom < minimum[1] - 1e-7:
        return
    if polygon.equals(sh.box(left, bottom, right, top)):
        yield np.array([left, bottom]), np.array([right, top])
        return
    coords = sh.get_coordinates(polygon)
    diagonal = (np.abs(np.diff(coords, axis=0)) > 1e-7).all(1).any()
    x, y = (_grid(vals, diagonal) for vals in coords.T)
    if len(x) < 2 or len(y) < 2:
        return
    # Quantization crumbs at cut edges do not decide validity. The later
    # difference test keeps at least 10 cm of wall around the proposed cut.
    buffered = polygon.buffer(2e-7, quad_segs=1, join_style="mitre")
    sh.prepare(buffered)
    cells = sh.box(x[None, :-1], y[:-1, None], x[None, 1:], y[1:, None])
    inside = sh.covers(buffered, cells)
    starts = np.zeros(len(x) - 1, dtype=int)
    for j, covered in enumerate(inside):
        starts[~covered] = j + 1
        if j + 1 < len(inside) and np.all(~covered | inside[j + 1]):
            continue
        stack = []
        for end, base in enumerate((*starts, j + 1)):
            start = end
            while stack and stack[-1][1] < base:
                start, row = stack.pop()
                if (
                    x[end] - x[start] + 1e-7 >= minimum[0]
                    and y[j + 1] - y[row] + 1e-7 >= minimum[1]
                    and (j + 1 == len(inside) or not inside[j + 1, start:end].all())
                ):
                    yield np.array([x[start], y[row]]), np.array([x[end], y[j + 1]])
            if base < j + 1 and (not stack or stack[-1][1] != base):
                stack.append((start, base))


def _cross_section(solid, z):
    paths = solid.slice(float(z)).to_polygons()
    # Build all nested rings together. A negative contour is a void, never
    # an additional occupied wing.
    rings = [sh.LinearRing(path) for path in paths if len(path) >= 3]
    return sh.build_area(sh.GeometryCollection(rings)) if rings else sh.Polygon()


def _sweep(rows, minimum, demand):
    edges = {0.0}
    for _, _, a, b, _, _ in rows:
        edges.update(z for z in (float(a[2]), float(b[2])) if z > 0)
    if any(rect is None for _, _, _, _, rect, _ in rows):
        edges.update(
            z
            for z in (minimum[2], 3.26, 4.10, demand * 2.8 + 0.18)
            if 0 < z < max(edges)
        )
    if len(edges) > 180:
        return
    footprint = None
    path = set()
    walls = []
    levels = sorted(edges)
    for z0, z1 in zip(levels, levels[1:]):
        if z1 - z0 <= 1e-7:
            continue
        active = [r for r in rows if r[2][2] <= z0 + 1e-7 and r[3][2] >= z1 - 1e-7]
        if not active:
            break
        path.update(r[0] for r in active)
        walls.extend(r for r in active if r[5] and max(0, r[2][2]) == z0)
        # Sections propose a common footprint. Sloped hips and tapered
        # profiles are sampled at both ends, midway, and finally proven in 3D.
        epsilon = min((z1 - z0) * 0.1, 1e-6)
        planes = (
            (z0 + epsilon, (z0 + z1) * 0.5, z1 - epsilon)
            if any(r[4] is None for r in active)
            else (z0,)
        )
        for z in planes:
            layer = sh.union_all(
                [
                    rect if rect is not None else _cross_section(s, z)
                    for _, s, _, _, rect, _ in active
                ]
            )
            footprint = layer if footprint is None else footprint.intersection(layer)
            if footprint.is_empty or footprint.area < np.prod(minimum[:2]) - 1e-6:
                return
        if z1 < minimum[2] - 1e-7 or not walls:
            continue
        for low, high in rectangles(footprint, minimum):
            # At least one substantial wall volume must actually contribute
            # to this rectangle. An adjacent tower does not bless its plinth.
            def volume(row, low=low, high=high, z1=z1):
                _, _, a, b, _, _ = row
                return np.prod(
                    np.maximum(0, np.minimum(high, b[:2]) - np.maximum(low, a[:2]))
                ) * max(0, min(z1, b[2]) - a[2])

            wall = max(walls, key=volume)
            if volume(wall) < 0.08 * np.prod(high - low) * z1:
                continue
            support = tuple(
                sorted(
                    i
                    for i, _, a, b, _, _ in rows
                    if i in path and np.all(low < b[:2]) and np.all(high > a[:2])
                )
            )
            yield low, high, z1, support, wall[0]


def combined(bodies, minimum, demand, domed):
    """Union neighbouring solids at each elevation, then intersect up the stack."""
    rows = []
    height = max(hi[2] for _, _, _, hi in bodies)
    for index, (_, solid, lo, hi) in enumerate(bodies):
        w, d, h = hi - lo
        if min(w, d) < 0.75 or max(w, d) < 2 or h < 0.025 or solid.num_vert() > 2500:
            continue
        rect = (
            sh.box(*lo[:2], *hi[:2]) if abs(solid.volume() - w * d * h) < 1e-8 else None
        )
        # A roof terminating at a ridge is an extension of an occupied wall,
        # not a freestanding room unless its function is an inhabited dome.
        wall = h > max(1.45, min(height * 0.30, min(w, d) * 0.24)) + 1e-6
        if wall and rect is None:
            top = _cross_section(solid, hi[2] - min(0.035, h * 0.01))
            wall = top.area >= 0.12 * w * d or (domed and solid.num_vert() > 40)
        rows.append((index, solid, lo, hi, rect, wall))
    if not rows or len(rows) > 120:
        return
    try:
        yield from _sweep(rows, minimum, demand)
    except sh.errors.GEOSException:
        # A singular contour cannot produce a reliable new candidate.
        return
