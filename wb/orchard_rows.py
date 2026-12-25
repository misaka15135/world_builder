"""OrchardRows-1. Join bench segments along contours while retaining plot borders."""

import random
from collections import Counter
from math import ceil, dist

from . import stand_design
from .terraced_land import length, sampler, slab


def allocate(rows, run):
    """Each run has common levels, lateral toes and channels at every shared end."""
    chains = []
    for _, _, pts, (i, j) in sorted(rows, key=lambda row: row[3]):
        key = (i, j)
        height = pts[4][2]
        if (
            not chains
            or (i, j - 1) not in chains[-1]
            or len(chains[-1]) >= run
            or any(abs(p[4][2] - height) > 1.45 for p in chains[-1].values())
        ):
            chains.append({})
        chains[-1][key] = pts
    out = {}
    for chain in chains:
        w = min(dist(p[j][:2], p[j + 2][:2]) for p in chain.values() for j in (0, 3, 6))
        d = min(dist(p[1][:2], p[7][:2]) for p in chain.values())
        rise = max(abs(p[3][2] - p[5][2]) for p in chain.values())
        n = min(3, max(1, int(w / 6)), max(1, ceil(rise / 2.8)))
        maps = [sampler(p) for p in chain.values()]
        levels = [
            sum(at((i + 0.5) / n, 0.5)[2] for at in maps) / len(maps) for i in range(n)
        ]
        for j, key in enumerate(chain):
            out[key] = (j == 0, j == len(chain) - 1, w, d, levels)
    return out


def build(m, rng, points, area, plant, segment, abundance):
    first, last, w, d, levels = segment
    plan, t = area["habitat"], area["detail"]
    at = sampler(points)
    n = len(levels)
    path = t["path"]
    irrigation = t.get("irrigation", False)
    stats = Counter(terraces=n, orchardRuns=int(first), joinedEnds=int(not first))
    if path:
        stats["pathCells"] = 1
    margin = min(0.15, (0.91 if path else 0.42) * n / w)
    lip = min(0.16, (0.91 if path else 0.34) / d)
    front = lip if first else 0
    back = 1 - lip if last else 1
    us = sorted(
        {
            0,
            0.5,
            1,
            *(s for i in range(n) for s in ((i + margin) / n, (i + 1 - margin) / n)),
        }
    )
    vs = sorted({0, front, 0.5, back, 1})

    def bed(u, v):
        x, y, z = at(u, v)
        if u in (0, 1) or (first and v == 0) or (last and v == 1):
            return x, y, z
        if n == 2 and u == 0.5:
            return x, y, sum(levels) / 2
        return x, y, levels[int(n * u)]

    slab(m, "sand" if path else "olive", bed, us, vs, 0, None)
    for i, z in enumerate(levels):
        lo = (i + margin) / n
        hi = (i + 1 - margin) / n
        width = hi - lo

        def strip(color, u, v, h, bottom=0, lo=lo, width=width, z=z):
            slab(
                m,
                color,
                at,
                (lo + width * u, lo + width * v),
                (front, 0.5, back),
                z + bottom,
                z + h,
            )

        soil = "turf" if plan["understory"] != "none" else "loam"
        strip(soil, 0, 1, 0.08)
        strip("olive", 0, 0.033, 0.264, 0.08)
        strip("olive", 0.967, 1, 0.212, 0.08)
        if irrigation:
            strip("water", 0.033, 0.112, 0.129, 0.08)
            strip("loam", 0.112, 0.136, 0.198, 0.08)
            stats["channelLengthM"] += length(at, lo + 0.073 * width, None, front, back)
        start = 0.146 if irrigation else 0.045
        usable = 0.952 - start
        cols = min(max(1, round(t["rows"] / n)), max(1, int(w * width * usable / 3.55)))
        rows = max(1, min(7, int(d / 3.75)))
        species = t["trees"] if t["trees"] != "none" else "broad"
        spacing = min(w * width * usable / cols, d * (back - front) / rows)
        for c in range(cols):
            mid = start + usable * (c + 0.5) / cols
            half = usable * 0.14 / cols
            strip(
                "loam" if soil == "turf" else "burr",
                mid - half,
                mid + half,
                0.102,
                0.08,
            )
            for q in range(rows):
                u = lo + width * (mid + usable * rng.uniform(-0.045, 0.045) / cols)
                v = front + (back - front) * (q + rng.uniform(0.41, 0.59)) / rows
                x, y, _ = at(u, v)
                h = min(
                    plan["heightM"] * (0.76 + 0.24 * abundance),
                    spacing * 0.93 / plan["spread"],
                ) * rng.uniform(0.8, 1.05)
                crown = rng
                if plan.get("profile") == "Stand-3":
                    crown = random.Random(rng.getrandbits(48))
                    if plan["understory"] != "none" and spacing > 1.6:
                        foot = random.Random(f"{x}:{y}:row")
                        side = foot.choice((-1, 1))
                        for j in range(2):
                            px, py, _ = at(
                                lo
                                + width
                                * (
                                    mid
                                    + side * usable * foot.uniform(0.24, 0.36) / cols
                                ),
                                v,
                            )
                            stand_design.grass(
                                m,
                                foot,
                                (px, py, z + 0.08),
                                plan["understory"],
                                foot.uniform(0.17, 0.34),
                            )
                            stats["understoryClumps"] += 1
                if species == "palm":
                    plant(m, crown, x, y, z + 0.102, h, species)
                else:
                    stats["crownGroups"] += stand_design.tree(
                        m, crown, (x, y, z + 0.102), h, species, plan, fruit=True
                    )
                stats["trees"] += 1
    return stats, levels
