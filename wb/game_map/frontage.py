"""Frontage siting with physical clearances. Static WIR-C2, ENU metres."""

import math

import shapely as sh

from wb.parametric.kit import Mesh
from wb.urban.civil import extrude

from .ground import band


def sites(f, role, desired, w, d, ratio):
    from .fabric import footprint

    n = f.net
    x, y = f.centres[role]
    waterfront = not n.water.is_empty and (
        f.zones[role].get("siting") == "water" or role == "port"
    )
    origin = sh.Point(x, y)
    toward = desired
    if waterfront:
        u, v = sh.shortest_line(origin, n.water).coords[-1]
        toward = math.atan2(v - y, u - x)
    offsets = (
        (0, 5, 11, 18, 26, 34, 44, 55, 66, 79, 93)
        if waterfront
        else (0, 9, 18, 32, 49, 67)
    )
    candidates = []
    inside = n.fly and n.fly["area"].covers(origin)
    for offset in offsets:
        for delta in (0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6, 7, -7, 8):
            theta = toward + delta * math.tau / 16
            radius = max(w, d) * 0.69 * ratio + n.width * 0.8 + 7 + offset
            u, v = x + math.cos(theta) * radius, y + math.sin(theta) * radius
            yaw = theta - math.pi / 2
            if f.zones[role]["anchor"] == "crane":
                yaw = -math.pi / 2
            box = footprint(u, v, w * ratio, d * ratio, yaw, 0.21)
            a, b, c, e = box
            if a < 0.04 or b < 0.04 or c > n.w - 0.04 or e > n.d - 0.04 or f.taken(box):
                continue
            line = sh.LineString([(x, y), (u, v)])
            if n.water.intersects(line):
                continue
            region = sh.box(*box)
            if n.reserved.intersects(region):
                continue
            # Preserve line of sight to earlier anchors, including shared squares.
            occupied = any(
                line.intersects(sh.box(*info["bounds"])) for info in f.units.values()
            )
            over = n.fly and not inside and n.fly["area"].crosses(line)
            penalty = (
                offset * 0.34
                + abs(delta) * 0.24
                + (75 if over else 0)
                + (230 if occupied else 0)
            )
            if waterfront:
                penalty += 4 * region.distance(n.water)
            band_index = n.slope_band(b, e)
            if band_index < 0:
                continue
            if band_index:
                penalty += 4 if n.precincts else 14
            if n.custom and not waterfront:
                # Keep the landmark readable against a real backdrop at map edges.
                penalty += (
                    max(0, 0.055 * min(n.w, n.d) - min(a, b, n.w - c, n.d - e)) * 0.36
                )
            candidates.append((penalty, radius, u, v, yaw, line))
    return sorted(candidates, key=lambda t: t[0])


def pave(f):
    """Connect each entrance to the street by a graded walk and apron."""
    n = f.net
    blockers = [sh.box(*info["bounds"]) for info in f.units.values()]
    for role, lot in n.precincts.items():
        from .terrace import court

        court(f, role)
        blockers.append(sh.box(*lot))
    if n.fly:
        blockers.append(n.fly["area"])
    excluded = sh.union_all(blockers + [n.water, n.roadbed]).buffer(0.048, quad_segs=1)
    walks = list(f.plazas)
    for r, stop in f.places.items():
        if r in n.precincts:
            x, y = stop["pointM"][:2]
            end = n.ramp[1] if n.ramp else n.precincts[r][1]
            walks.append(sh.box(x - 3.5, y, x + 3.5, end))
            continue
        info = f.units[f.sites[r]]
        a, b = stop["pointM"][:2], info["center"][:2]
        line = sh.LineString([a, b])
        wide = min(3.85, max(1.45, info["size"][0] * 0.14))
        apron = sh.box(*info["bounds"]).buffer(wide + 1.32, quad_segs=2)
        walks.extend([line.buffer(wide, quad_segs=2), apron])
    area = sh.union_all(walks).difference(excluded).intersection(n.bounds)
    if area.is_empty:
        return
    for i, (lo, hi) in enumerate(zip(n.levels, n.levels[1:])):
        shape = area.intersection(sh.box(0, lo, n.w, hi))
        if shape.is_empty:
            continue
        overlay = Mesh()
        mat = f.art.get(
            "trail", "loam" if n.wild else "stone" if f.neon else "limestone"
        )
        if n.historic:
            mat = f.art["surface"]
            if mat in ("asphalt", "iron", "steel", "turf", "sward"):
                mat = "paving"
        extrude(overlay, mat, shape, n.base, n.base + 0.018)
        band(overlay, n, lo, hi)
        for k, pieces in overlay.blocks.items():
            f.data.catalog[f"terrace{i}"].blocks[k].extend(pieces)
    trim = area.buffer(0.07)
    sh.prepare(trim)
    f.paths.append(trim)
