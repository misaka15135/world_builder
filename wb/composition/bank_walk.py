"""BankWalk-1. Static access strips between waiting pads and nominal frontages."""

import math

import shapely as sh

from wb.parametric.kit import Mesh
from wb.urban.civil import extrude

from . import landscape


def build(world, p, specs, positions, allowed):
    if not allowed or not p.get("ferryAt") or sum(map(len, positions.values())) > 80:
        return
    w, d, _, mid, half, bank, edge = landscape.bands(p)
    swap = p["terrain"]["axis"] == "x"
    # Use the same local frame as Landscape-1, with X across the stream.
    objects = []
    gates = []
    for k, rows in positions.items():
        width, depth, _ = specs[k]["size"]
        for j, (x, y, z, a) in enumerate(rows, 1):
            u, v = (depth, width) if round(a * 2 / math.pi) % 2 else (width, depth)
            dx, dy = math.sin(a), -math.cos(a)
            if swap:
                x, y, u, v, dx, dy = y, x, v, u, dy, dx
            objects.append(sh.box(x - u / 2, y - v / 2, x + u / 2, y + v / 2))
            if z == 0 and "building" in specs[k]["features"]:
                gates.append(
                    (
                        f"item_{k}_{j:04}",
                        (x + dx * (depth / 2 + 0.71), y + dy * (depth / 2 + 0.71)),
                    )
                )
    if not gates:
        return
    obstacles = sh.union_all(objects)
    pads = []
    starts = []
    for at in p["ferryAt"]:
        for s in (-1, 1):
            x = mid + s * half
            y = d * at / 100
            pads.append(sh.box(x + s * 2.7, y - 2.85, x + s * 5.47, y + 2.85))
            starts.append((x + s * 6.08, y))
    exclusions = [obstacles, *pads, sh.box(mid - bank, 0, mid + bank, d)]
    for r in p["routes"]:
        y = d * r["at"] / 100
        v = r["widthM"] / 2
        exclusions.append(sh.box(0, y - v, w, y + v))
    allowed = sh.box(edge + 0.05, 0.05, w - edge - 0.05, d - 0.05).difference(
        sh.union_all(exclusions)
    )
    inset = allowed.buffer(-0.574, quad_segs=2)
    sh.prepare(inset)
    strips = []
    branches = []
    records = []
    missing = []
    for key, (x, y) in gates:
        candidates = []
        for u, v in starts:
            if (x - mid) * (u - mid) <= 0:
                continue
            s = 1 if x > mid else -1
            for turns in (
                [],
                [(u + s * 0.93, y)],
                [(x, v)],
                [(u + s * 0.75, v), (u + s * 0.75, y)],
                [(u - s * 0.025, y)],
            ):
                line = sh.LineString([(u, v), *turns, (x, y)])
                if line.length > 0.18 and sh.covers(inset, line):
                    candidates.append((line.length + len(turns) * 0.45, line))
        # Reuse an existing approach where a short spur can reach the next gate.
        for path in branches:
            here = sh.Point(x, y)
            joint = path.interpolate(path.project(here))
            spur = sh.LineString([joint, here])
            if spur.length > 0.22 and sh.covers(inset, spur):
                candidates.append((spur.length * 1.16 + 0.25, spur))
        if not candidates:
            missing.append(key)
            continue
        _, line = min(candidates, key=lambda pair: pair[0])
        if len(line.coords) == 2 and line.length > 8:
            start, end = map(sh.Point, line.coords)
            tangent = (end.x - start.x, end.y - start.y)
            wave = min(1.48, line.length * 0.073)
            for offset in (wave, -wave):
                pts = []
                for t, weight in ((0, 0), (0.25, 0.48), (0.5, 1), (0.75, 0.63), (1, 0)):
                    point = line.interpolate(t, normalized=True)
                    pts.append(
                        (
                            point.x - tangent[1] * offset * weight / line.length,
                            point.y + tangent[0] * offset * weight / line.length,
                        )
                    )
                curved = sh.LineString(pts)
                if sh.covers(inset, curved):
                    line = curved
                    break
        branches.append(line)
        strips.append(line.buffer(0.565, quad_segs=4))
        records.append(
            dict(
                id=key,
                lengthM=round(line.length, 3),
                centerM=[list(xy[::-1] if swap else xy) for xy in line.coords],
            )
        )
    if not strips:
        return dict(version="BankWalk-1", reached=[], missing=missing)
    # Merge forks before extrusion to keep their walking surfaces coplanar.
    patch = (
        sh.union_all(strips)
        .buffer(0.19, quad_segs=3)
        .buffer(-0.19, quad_segs=3)
        .intersection(allowed.buffer(-0.01))
    )
    mesh = Mesh()
    extrude(mesh, "sand" if p["groundCover"] != "sand" else "ochre", patch, 0, 0.018)
    ident = landscape.put(world, p, mesh, "approach", "候渡步径")
    return dict(version="BankWalk-1", id=ident, reached=records, missing=missing)
