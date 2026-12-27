"""TrailProbe-1. Vertical first contacts above sampled WIR-C2 pavement, ENU m."""

import math
from collections import defaultdict

import numpy as np

from .common import canonical, digest
from .nature_trail import intersections

VERSION = "TrailProbe-1"
STEP = 0.30
OFFSETS = (0.0, -0.30, 0.30)


def grid(layers, lines, first):
    """Keep sub-micrometre source knots only where their mesh coordinates agree."""
    raw = {}
    for name in {name for name, _ in lines}:
        for pts in getattr(layers[name], "trail_stations", {}).values():
            for pt in pts:
                raw[name, tuple(np.round(pt, 6))] = pt
    points = defaultdict(list)
    max_step = 0
    for segment, (name, (start, _, end)) in enumerate(lines, first):
        a, b = (np.asarray(raw.get((name, tuple(p)), p)) for p in (start, end))
        length = math.dist(a[:2], b[:2])
        n = math.ceil(length / STEP)
        if not n:
            continue
        max_step = max(max_step, length / n)
        dx, dy = (b[:2] - a[:2]) / length
        mid = a + (b - a) * np.arange(n + 1)[:, None] / n
        for offset in OFFSETS:
            lane = np.round(mid + np.array([-dy, dx, 0]) * offset, 5)
            for i, xyz in enumerate(lane.tolist()):
                points[name, tuple(xyz)].append((segment, i, offset))
    return points, max_step


def geometry(layers):
    """Map face ranges back to original blocks, including off-camera trees."""
    owners, sizes, chunks = [], [], []
    for name, layer in layers.items():
        trees = {
            ref: prefix + key
            for attr, prefix in (("stand_trees", "stand/"), ("verge_trees", "verge/"))
            for key, tree in getattr(layer, attr, {}).items()
            for ref in tree.blocks
        }
        for color, blocks in layer.blocks.items():
            for index, (v, f, _) in enumerate(blocks):
                chunks.append(v[f])
                sizes.append(len(f))
                grounded = color in ("ochre", "sand") and v[:, 2].min() == 0
                owners.append((name, color, trees.get((color, index)), grounded))
    return np.concatenate(chunks), np.cumsum(sizes), owners


def vertical(tri, low, high, ids, base, dz):
    """Batch parallel vertical rays, retaining the original face order for ties."""
    result = [None] * len(base)
    if not len(ids):
        return result
    direction = np.array([0.0, 0.0, np.sign(dz)])
    # Limit the candidate matrix when many overlapping blocks occupy one tile.
    batch = max(1, 500_000 // len(ids))
    lo, hi = low[:, ids], high[:, ids]
    for start in range(0, len(base), batch):
        x, y, z = base[start : start + batch, :, None].transpose(1, 0, 2)
        point, local = np.nonzero(
            (x >= lo[0])
            & (x <= hi[0])
            & (y >= lo[1])
            & (y <= hi[1])
            & (z + max(0, dz) >= lo[2])
            & (z + min(0, dz) <= hi[2])
        )
        if not len(point):
            continue
        point += start
        face = ids[local]
        distance, valid = intersections(tri[face], base[point], direction, abs(dz))
        for j in np.flatnonzero(valid):
            i = point[j]
            if result[i] is None or distance[j] < result[i][0]:
                result[i] = float(distance[j]), face[j]
    return result


def scan(layers, lines, height=2.0, *, first=0, capture=None):
    """Cast from real support faces. Unsupported offsets are never clear samples."""
    return _scan(layers, lines, height, first, capture)


def preview(layers, path, xy, top, height):
    """Sample a detached trial surface against unmodified scene obstacles."""
    lines = [(path, ((*a, 0), None, (*b, 0))) for a, b in zip(xy, xy[1:])]
    report = _scan(layers, lines, height, 0, None, trial=top)
    report["support"] = "trial"
    return report


def _scan(layers, lines, height, first, capture, trial=None):
    from .nature_path import segments

    points, step = grid(layers, lines, first)
    tri, ends, owners = geometry(layers)
    low, high = tri.min(axis=1).T.copy(), tri.max(axis=1).T.copy()
    surfaces = {}
    if trial is not None:
        lo, hi = trial.min(axis=1).T, trial.max(axis=1).T
        start = float(hi[2].max()) + 1
        support = np.arange(len(trial))
    for name in {name for name, _ in lines} if trial is None else ():
        paving = {}
        segments(layers[name], paving=paving)
        colors = {
            paving.get(tuple(map(tuple, line))) for path, line in lines if path == name
        }
        # Each region has one walk material. Missing or inconsistent edges
        # cannot be certified by nearby terrain of a different material.
        color = colors.pop() if len(colors) == 1 else None
        surfaces[name] = np.repeat(
            [o[3] and o[:2] == (name, color) for o in owners], np.diff(ends, prepend=0)
        ) & (low[2] > 0)

    tiles = defaultdict(list)
    for name, pos in points:
        tiles[name, math.floor(pos[0] / 8), math.floor(pos[1] / 8)].append(pos)
    rows = []
    records = defaultdict(list)
    unsupported = defaultdict(int)
    contacts = defaultdict(list)
    center = total = missing = 0
    for (name, x, y), coords in tiles.items():
        idx = np.flatnonzero(
            (high[0] >= x * 8)
            & (low[0] <= (x + 1) * 8)
            & (high[1] >= y * 8)
            & (low[1] <= (y + 1) * 8)
        )
        base = np.asarray(coords)
        if trial is None:
            support = idx[surfaces[name][idx]]
            floors = vertical(tri, low, high, support, base + [0, 0, 0.5], -1)
        else:
            base[:, 2] = start
            floors = vertical(trial, lo, hi, support, base, -start)
        for i, hit in enumerate(floors):
            if hit:
                base[i, 2] += (0.5 if trial is None else 0) - hit[0]
        above = vertical(tri, low, high, idx, base, height + 0.0002)
        for i, pos in enumerate(coords):
            refs = points[name, pos]
            xyz = base[i].tolist()
            owner = tree = distance = None
            if not floors[i]:
                missing += 1
                for segment, _, offset in refs:
                    unsupported[segment, offset] += 1
            elif above[i]:
                d, face = above[i]
                path, color, tree, _ = owners[np.searchsorted(ends, face, side="right")]
                owner = path + "/" + color
                distance = round(d, 5)
                total += 1
                center += int(any(offset == 0 for _, _, offset in refs))
                for segment, j, offset in refs:
                    contacts[segment, offset].append((distance, j, xyz, owner, tree))
            rows.append([name, refs, xyz, bool(floors[i]), distance, owner, tree])
            for segment, j, offset in refs:
                records[segment].append(
                    [j, offset, *xyz, bool(floors[i]), distance, owner, tree]
                )
    # One witness for the lowest first contact on each lane of each segment.
    witnesses = []
    for (segment, offset), values in sorted(contacts.items()):
        d, j, xyz, owner, tree = min(values, key=lambda v: v[:2])
        witnesses.append(
            [
                segment,
                j,
                d,
                offset,
                *np.round(xyz, 5).tolist(),
                owner,
                tree,
                len(values),
            ]
        )
    if capture:
        capture(rows)
    receipts = [
        [
            segment,
            digest(
                canonical(
                    [
                        VERSION,
                        height,
                        segment,
                        lines[segment - first][0],
                        sorted(records[segment]),
                    ]
                )
            ),
        ]
        for segment in sorted(records)
    ]
    witnessed = {k for k, _ in contacts} | {k for k, _ in unsupported}
    return dict(
        version=VERSION,
        status="partial" if missing else "sampled",
        passage="unverified",
        testedM=height,
        intervalM=STEP,
        maxStepM=round(step, 6),
        offsetsM=list(OFFSETS),
        probes=sum(map(len, points.values())),
        uniquePoints=len(points),
        unsupported=missing,
        missing=[[k, o, v] for (k, o), v in sorted(unsupported.items())],
        hitCount=total,
        centerHits=center,
        hits=witnesses,
        receipt=digest(canonical(receipts)),
        segmentReceipts=[r for r in receipts if len(lines) == 1 or r[0] in witnessed],
    )
