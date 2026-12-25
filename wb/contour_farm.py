"""ContourFarm-1. Static farm on a reserved settlement plot, local ENU metres."""

from collections import Counter
from math import ceil, cos, pi, sin

from . import planting
from .common import require
from .terraced_land import FARMS, slab, terrace

GUIDE = """ 对独立的作物地块（crop、paddy、orchard）额外给 uphill，按原话选择地表断面。平地或没有明确坡面用 none；要求顺坡分层、梯田或一层层升高时用 north、south、west、east 标明从低到高的方向，未说明时结合区位决定。分层地块的 path=true 产生穿越各层的石阶，灌渠随台面分层。普通山村中平坦田地和沟渠不推断成梯田。成排作物和梯级台地要分别判断。"""

# Local (+across, +along) is right-handed in each of these frames.
DIRECTIONS = dict(north=(0, 1), east=(1, 0), south=(0, -1), west=(-1, 0))


def validate(detail, use):
    direction = detail.get("uphill", "none")
    require(
        direction == "none"
        or (use in FARMS and isinstance(direction, str) and direction in DIRECTIONS),
        "仅分层耕地可设置 uphill 由低到高方向，其他用地填 none",
    )
    return detail


def build(mesh, rng, area, width, depth, plant, clearance):
    t = area["detail"]
    direction = t["uphill"]
    ux, uy = DIRECTIONS[direction]
    length, span = (width, depth) if ux else (depth, width)
    lane = min(1.8, span * 0.14) if t["path"] else 0
    # The available vertical budget includes the crops, embankments and stair.
    orchard = t.get("habit") == "tree" or (
        area["use"] == "orchard" and not t.get("habit")
    )
    head = (
        min(5, clearance - 4.6)
        if orchard
        else min(t["heightM"], clearance - 2.2)
        if planting.specialized(t)
        else 0.6
    )
    height = min(clearance - 0.45 - head, length * 0.225, 16)
    tiers = max(3, min(10, round(length / 7.5), int(height / 0.45) + 1))
    # Keep each bank narrow enough to avoid a second transverse subdivision.
    tiers = max(tiers, ceil(height / 1.6))
    step = height / tiers
    run = length * 0.86 / tiers
    landings = ceil(step / 0.185)
    tread = min(0.38, run * 0.78 / landings)
    phase = rng.uniform(0, 2 * pi)
    bend = rng.uniform(0.12, 0.18) * min(length, span * 0.75)
    direction_sign = rng.choice((-1, 1))
    ground = 0.04
    sides = ((-span / 2, -lane / 2), (lane / 2, span / 2))
    stats = Counter()
    beds = []
    # Each field is one horizontal basin. Its two long edges share all knots
    # with its neighbours. Keep the centre seam straight for a supported stair.
    detail = dict(t, path=False)
    if planting.specialized(t):
        detail["heightM"] = head
    crop = dict(area, detail=detail)

    def locate(k, v, z):
        f = k / tiers
        q = (abs(v) - lane / 2) / (span - lane) * 2
        # Bend matching knots in all adjacent basins. Vary the end of each
        # contour independently of its slope, without moving the stair seam.
        warp = (
            direction_sign
            * bend
            * sin(pi * f)
            * (0.72 * sin(pi * q * 0.86) + 0.28 * q * cos(phase + v * 4 / span))
        )
        u = -length / 2 + k * run + warp
        edge = (
            0.74
            + 0.10 * sin(pi * f)
            + 0.065 * sin(phase + 4 * f + (-1 if v < 0 else 1))
        )
        v *= edge + (1 - edge) * lane / (2 * abs(v)) if v else 1
        return (ux * u - uy * v, uy * u + ux * v, z)

    def plant_on_bench(mesh, rng, x, y, z, h, trees):
        plant(mesh, rng, x, y, z, min(head, h), trees)

    def shoulder(u, v):
        x, y, _ = locate(tiers, v, 0)
        return (x + ux * u, y + uy * u, ground + height * (1 - u / (length * 0.14)))

    # Return both ends of the contours to the untouched surroundings instead
    # of terminating the plateau with an exposed vertical cut.
    def flank(k, v):
        outer = abs(v) > span / 2
        edge = span / 2 if v > 0 else -span / 2
        x, y, z = locate(min(k, tiers), edge, ground + min(k, tiers) * step)
        if outer:
            u = ux * x + uy * y
            x, y, z = ux * u - uy * edge, uy * u + ux * edge, ground
        if k > tiers:
            return x + ux * length * 0.14, y + uy * length * 0.14, ground
        return x, y, z

    knots = [i / 2 for i in range(tiers * 2 + 1)] + [tiers + 1]
    for lo, hi in sides:
        ends = (-span, -span / 2) if lo < 0 else (span / 2, span)
        slab(mesh, "olive", flank, knots, ends, 0, None)
        count = max(1, min(5, ceil((hi - lo) / 61)))
        for j in range(count):
            v0 = lo + (hi - lo) * j / count
            v1 = lo + (hi - lo) * (j + 1) / count
            vs = (v0, (v0 + v1) / 2, v1)
            for k in range(tiers):
                pts = [
                    locate(k + s, v, ground + (k + s) * step)
                    for v in vs
                    for s in (0, 0.5, 1)
                ]
                summary, levels = terrace(mesh, rng, pts, crop, plant_on_bench)
                stats.update(summary)
                stats["fields"] += 1
                beds.extend(levels)

            slab(mesh, "olive", shoulder, (0, length * 0.14), vs, 0, None)
    if lane:

        def stair(u, extent, z):
            mesh.box(
                "stone",
                (ux * u, uy * u, z / 2),
                (extent, lane, z) if ux else (lane, extent, z),
            )

        for k in range(tiers):
            start = -length / 2 + k * run
            for i in range(landings):
                end = (i + 1) * tread if i + 1 < landings else run
                stair(
                    start + (i * tread + end) / 2,
                    end - i * tread,
                    ground + step * (k + (i + 1) / landings),
                )
        # Back of the stair meets the same graded shoulder as the beds.
        slab(
            mesh, "olive", shoulder, (0, length * 0.14), (-lane / 2, lane / 2), 0, None
        )
        stats.update(
            pathWidthM=round(lane, 3),
            pathSpanM=round(tiers * run, 3),
            stairSteps=tiers * landings,
        )
    for key in ("trellisLengthM", "channelLengthM"):
        if key in stats:
            stats[key] = round(stats[key], 3)
    return dict(
        stats,
        uphill=direction,
        terraceLevels=len(set(round(v, 4) for v in beds)),
        terraceReliefM=round(max(beds) - min(beds), 3),
    )


def scaled(stats, z_scale):
    if "terraceReliefM" in stats:
        stats["terraceReliefM"] = round(stats["terraceReliefM"] * z_scale, 3)
    return stats
