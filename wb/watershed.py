"""Watershed-2. Stream-relative terrain and habitat placement in ENU metres."""

import math
import random

from .common import require
from .terraced_land import FARMS

VERSION = "Watershed-2"
BASE = "Watershed-1"
GUIDE = """ axis 为河道或谷底延伸方向。两岸按北坡与南坡分区时，河谷东西延伸用 x，东坡与西坡分区则用 y。纵向的上游、下游与横向的坡面不可混淆。若原话指定河流走向则优先原话。"""
SHAPE = """ stream 场地另加 bankAreas 数组，列出确需接触主溪岸线的陆地区域完整名称。按原话选择，勿将所有地区视为滨水。没有临水分区时提交空数组。"""


def bind(p, shape):
    if p["water"] != "stream":
        return shape
    names = {r["name"] for r in p["areas"]}
    banks = shape.get("bankAreas", [])
    require(
        isinstance(banks, list)
        and all(isinstance(v, str) and v in names for v in banks)
        and len(set(banks)) == len(banks),
        "bankAreas 须为沿溪分区完整名称的数组，不允许重名",
    )
    return dict(shape, bankAreas=banks, watershed=VERSION, groundDetail="Reach-3")


def grade(p, shape, u, v, phase, noise, slope):
    """Give the stream a floodplain and temper crossfall near cultivated strips."""
    h = p["size"][2]
    across = p["size"][int(p["axis"] == "x")]
    band = shape["width"]
    distance = max(0, (abs(u) - band) / (1 - band))
    rise = shape["rise"] * h
    farmland = any(a["use"] in FARMS for a in p["areas"])
    if p["form"] == "plain":
        return rise * slope * min(1, distance * 4)
    if farmland:
        # Adjacent benches share heights along each contour. Blend out the
        # steep oscillations which would otherwise form sawtooth end walls.
        rise = min(rise, across * 0.102, p["size"][int(p["axis"] == "y")] * 0.158)
        modulation = 0.89 + 0.045 * math.sin(4 * v + phase + 2 * u) + 0.075 * noise
        return rise * distance**1.24 * modulation
    rise = min(rise, across * 0.29)
    if p["form"] == "valley":
        return rise * distance**1.37 * (0.61 + 0.42 * noise)
    return rise * (0.46 * distance**1.2 + 0.54 * slope * min(1, distance * 2.2))


def cost(row, n, area, swap, bank, reach=False):
    """Prefer coherent strips on the requested side, even on a winding reach."""
    _, _, pts, (i, j) = row
    side = ("north", "south") if swap else ("west", "east")
    zone = area["zone"]
    wrong = zone in side and zone != side[int(i >= n / 2)]
    along = ("west", "east") if swap else ("south", "north")
    if reach and zone in along:
        wrong = zone != along[int(j >= n / 2)]
    gap = abs(i + 0.5 - n / 2) - 1.5
    if bank:
        return 6 * wrong + 2.8 * gap
    return 3 * wrong + (0.64 if gap == 0 and area["use"] in FARMS else 0)


def focus(evidence, rows, n, swap):
    if not rows:
        return
    heights = [pts[4][2] for _, _, pts, _ in rows]
    aim = rows[min(len(rows) - 1, len(rows) // 4)][2][4]
    shore = [row for row in rows if abs(row[3][0] + 0.5 - n / 2) == 1.5]
    evidence.update(
        focusM=[round(t, 4) for t in aim],
        streamCells=len(shore),
        centerRiseM=round(max(heights) - min(heights), 4),
        sideCells={
            name: sum(int((row[3][0] >= n / 2) == i) for row in rows)
            for i, name in enumerate(("north", "south") if swap else ("west", "east"))
        },
    )


def surface(pts, u, v):
    """Interpolate the same diagonal split as the rendered terrain."""
    i, j = int(u >= 0.5), int(v >= 0.5)
    index = i + 3 * j
    x, y = 2 * u - i, 2 * v - j
    return tuple(
        (1 - max(x, y)) * a + abs(x - y) * b + min(x, y) * c
        for a, b, c in zip(
            pts[index], pts[index + (1 if x >= y else 3)], pts[index + 4], strict=True
        )
    )


def rock_face(mesh, rng, pts):
    """Elongated, layered outcrops with a smaller toe of broken stone."""
    span = min(math.dist(pts[3][:2], pts[5][:2]), math.dist(pts[1][:2], pts[7][:2]))
    s = min(3.2, span * 0.17)
    a = rng.uniform(0.28, 0.72)
    tint = rng.choice(("stone", "gray", "slate"))
    n = rng.randint(3, 6)
    for j in range(n):
        t = (j + 0.5) / n
        x, y, z = surface(pts, a + 0.13 * math.sin(5 * t), 0.14 + 0.72 * t)
        r = s * (0.38 + 0.57 * math.sin(math.pi * t)) * rng.uniform(0.76, 1.22)
        mesh.ball(
            tint if j % 3 else "stone",
            (x, y, z + r * 0.29),
            (r * 1.11, r * 0.83, min(r * 0.62, z + r * 0.28)),
            6,
            flat=True,
        )
        x, y, z = surface(pts, max(0.08, a - 0.22), 0.1 + 0.78 * t)
        mesh.ball(
            tint,
            (x, y, z + r * 0.06),
            (r * 0.34, r * 0.25, min(r * 0.21, z + r * 0.05)),
            5,
            flat=True,
        )
    return 2 * n


def fringe(mesh, pts, key, n, seed, use, detail):
    """Build actual small shore clusters on a limited fraction of each reach."""
    if abs(key[0] + 0.5 - n / 2) != 1.5:
        return {}
    rng = random.Random(f"{seed}:fringe:{key}")
    lower = key[0] >= n / 2
    along = math.dist(pts[1][:2], pts[7][:2])
    across = math.dist(pts[3][:2], pts[5][:2])
    radius = min(0.51, 0.095 * across, 0.085 * along)
    pebbles = shoots = 0
    for _ in range(max(1, min(4, int(along / 5)))):
        v = rng.uniform(0.13, 0.87)
        reed = (
            use not in ("rock", "sand")
            and (use == "wetland" or detail.get("cover", "none") != "none")
            and rng.random() < 0.62
        )
        for _ in range(rng.randint(3, 6)):
            t = rng.uniform(0.055, 0.21)
            x, y, z = surface(
                pts, t if lower else 1 - t, v + rng.uniform(-0.098, 0.098)
            )
            if reed:
                h = rng.uniform(0.35, 1.08)
                mesh.rod(
                    rng.choice(["olive", "leaf", "lime"]),
                    (x, y, z - 0.026),
                    (x + rng.uniform(-0.12, 0.12), y, z + h),
                    radius * 0.17,
                    5,
                    radius * 0.026,
                )
                shoots += 1
            else:
                r = radius * rng.uniform(0.25, 1.12)
                mesh.ball(
                    rng.choice(("stone", "gray", "slate", "sand")),
                    (x, y, z + r * 0.13),
                    (r, r * 0.74, r * 0.48),
                    5,
                    flat=True,
                )
                pebbles += 1
    return dict(shoreStems=shoots, shoreStones=pebbles)


def verge(mesh, pts, t, seed, key, plant):
    """Keep an open corridor. Plant the adjacent corners, never the path centre."""
    if t["trees"] == "none" or t["density"] <= 0:
        return 0
    from .terraced_land import sampler

    at = sampler(pts)
    rng = random.Random(f"{seed}:walk:{key}")
    width = math.dist(pts[3][:2], pts[5][:2])
    depth = math.dist(pts[1][:2], pts[7][:2])
    span = min(width, depth)
    total = 0
    if span < 6:
        return 0
    for a in (-1, 1):
        for b in (-1, 1):
            if rng.random() > min(1, 0.34 + t["density"]):
                continue
            u = 0.5 + a * rng.uniform(0.245, 0.365)
            v = 0.5 + b * rng.uniform(0.245, 0.365)
            x, y, z = at(u, v)
            h = min(span * 0.53, rng.uniform(4, 9))
            plant(mesh, rng, x, y, z, h, t["trees"])
            total += 1
    return total


def grove(mesh, rng, x, y, z, height, species, fallback):
    """Shape seed-grown crowns with separate trunks, branch whorls and leaders."""
    if species not in ("broad", "mixed", "pine"):
        return fallback(mesh, rng, x, y, z, height, species)
    pine = species == "pine" or (species == "mixed" and rng.random() < 0.51)
    h = height * rng.uniform(0.95, 1.13)
    phase = rng.random() * math.tau

    def pos(dx, dy, dz):
        return (x + dx * h, y + dy * h, z + dz * h)

    mesh.rod("walnut", (x, y, z - 0.035), pos(0.009, 0, 0.73), h * 0.026, 7, h * 0.012)
    if pine:
        color = rng.choice(["leaf", "pine", "pine"])
        for i in range(4):
            a = phase + i * 2.4
            r = (0.235 - 0.033 * i) * rng.uniform(0.79, 1.14)
            dx, dy = 0.035 * math.cos(a), 0.035 * math.sin(a)
            mesh.rod(
                color if i < 3 else "leaf",
                pos(dx, dy, 0.24 + 0.145 * i),
                pos(dx * 0.35, dy * 0.35, 0.61 + 0.135 * i),
                r * h,
                7,
                0.006 * h,
            )
    else:
        green = rng.choice(["leaf", "grass", "olive"])
        for i in range(3):
            a = phase + i * math.tau / 3
            dx, dy = 0.165 * math.cos(a), 0.165 * math.sin(a)
            mid = rng.uniform(0.52, 0.72)
            mesh.rod(
                "walnut",
                pos(0, 0, mid - 0.24),
                pos(dx, dy, mid),
                0.015 * h,
                5,
                0.008 * h,
            )
            mesh.ball(
                green, pos(dx, dy, mid), [h * 0.177, h * 0.175, h * 0.221], 5, flat=True
            )
        mesh.ball(
            rng.choice(["lime", green, "leaf"]),
            pos(0.022, 0.02, 0.775),
            [h * 0.22, h * 0.222, h * 0.228],
            6,
            flat=True,
        )


def trail_points(pts, key, seed):
    """Move one interior knot. Every neighbour keeps its shared edge."""
    rng = random.Random(f"{seed}:knot:{key}")
    out = list(pts)
    out[4] = surface(pts, rng.uniform(0.368, 0.632), rng.uniform(0.368, 0.632))
    return out


def patch_point(at, u, v, pad_u, pad_v):
    """Match the triangular split of a path's four outer verge patches."""
    i, j = int(u > 0.5), int(v > 0.5)
    left, right = (0.5 + pad_u, 1) if i else (0, 0.5 - pad_u)
    bottom, top = (0.5 + pad_v, 1) if j else (0, 0.5 - pad_v)
    x, y = (u - left) / (right - left), (v - bottom) / (top - bottom)
    return tuple(
        (1 - max(x, y)) * a + abs(x - y) * b + min(x, y) * c
        for a, b, c in zip(
            at(left, bottom),
            at(right, bottom) if x > y else at(left, top),
            at(right, top),
            strict=True,
        )
    )


def understory(mesh, pts, t, seed, key, plant, *, overstory=grove):
    from .land_fittings import tuft
    from .terraced_land import sampler

    at = sampler(pts)
    rng = random.Random(f"{seed}:woods:{key}")
    width = math.dist(pts[3][:2], pts[5][:2])
    depth = math.dist(pts[1][:2], pts[7][:2])
    span = min(width, depth)
    counts = dict(trailTrees=0, trees=0, vergeClumps=0)
    if span < 6:
        return counts

    def site(u, v):
        return patch_point(at, u, v, min(0.22, 0.92 / width), min(0.22, 0.92 / depth))

    for a in (-1, 1):
        for b in (-1, 1):
            if (
                t["trees"] != "none"
                and t["density"] > 0
                and rng.random() < 0.33 + t["density"]
            ):
                for j in range(2 if span > 11 else 1):
                    u = 0.5 + a * rng.uniform(0.202, 0.315)
                    v = 0.5 + b * (0.195 + 0.186 * j + rng.uniform(-0.02, 0.03))
                    h = min(span * 0.51, rng.uniform(5.5, 10))
                    overstory(mesh, rng, *site(u, v), h, t["trees"], plant)
                    counts["trees"] += 1
                    counts["trailTrees"] += 1
            if t.get("cover", "none") != "none":
                low = random.Random(f"{seed}:floor:{key}:{a}:{b}")
                for _ in range(min(10, int(span * 0.63))):
                    u = 0.5 + a * low.uniform(0.92 / width + 0.05, 0.405)
                    v = 0.5 + b * low.uniform(0.92 / depth + 0.05, 0.41)
                    anchor = site(u, v)
                    tuft(
                        mesh,
                        low,
                        t["cover"],
                        anchor,
                        min(span * 0.085, low.uniform(0.38, 1.18)),
                    )
                    counts["vergeClumps"] += 1
    return counts


def ledge(mesh, rng, pts):
    """Stratified rock with a broken scarp, lower talus and exposed bedding."""
    across = math.dist(pts[3][:2], pts[5][:2])
    along = math.dist(pts[1][:2], pts[7][:2])
    tint = rng.choice(("stone", "gray", "slate"))
    count = 0
    for _ in range(rng.choices([0, 1, 2], [0.13, 0.63, 0.24])[0]):
        center = rng.uniform(0.28, 0.72)
        run = rng.uniform(0.25, 0.73)
        width = min(0.225, 3.8 / across) * rng.uniform(0.44, 1.0)
        length = min(0.24, 7 / along) * rng.uniform(0.51, 1.0)
        rise = min(3.6, width * across * rng.uniform(0.79, 1.6))
        ring = []
        for i in range(8):
            theta = (i + 0.4) * math.tau / 8
            r = rng.uniform(0.68, 1.04)
            u = center + width * math.cos(theta) * r
            v = run + length * math.sin(theta) * r
            ring.append((u, v))
        vertices = []
        for j, ratio in enumerate((1, 0.87, 0.58)):
            for u, v in ring:
                x, y, z = surface(
                    pts, center + ratio * (u - center), run + ratio * (v - run)
                )
                z = (
                    max(0.025, z - 0.42 * rise)
                    if not j
                    else z
                    + rise * ((0.5 if j == 1 else 0.92) + rng.uniform(-0.11, 0.08))
                )
                vertices.append((x, y, z))
        faces = []
        for i in range(8):
            b = (i + 1) % 8
            for a in (0, 8):
                faces.extend([(a + i, a + b, a + b + 8), (a + i, a + b + 8, a + i + 8)])
            if 0 < i < 7:
                faces.extend([(0, b, i), (16, i + 16, b + 16)])
        mesh.add(tint, vertices, faces)
        count += 1
    for _ in range(rng.randint(2, 8)):
        x, y, z = surface(pts, rng.uniform(0.1, 0.9), rng.uniform(0.09, 0.91))
        r = min(across, along, 10) * rng.uniform(0.035, 0.132)
        mesh.ball(
            rng.choice([tint, "slate", "gray"]),
            (x, y, z + r * 0.17),
            [r * 0.83, r * 0.62, min(z + 0.1 * r, 0.71 * r)],
            5,
            flat=True,
        )
        count += 1
    return count


def preserve(cells, n, swap, take, later, remaining):
    """Do not spend the last eligible bank cells of a later region if avoidable."""
    from collections import Counter

    capacity = Counter()
    demand = Counter()

    def zones(row):
        i, j = row[3]
        return (("north", "south") if swap else ("west", "east"))[int(i >= n / 2)], (
            ("west", "east") if swap else ("south", "north")
        )[int(j >= n / 2)]

    for row in cells:
        capacity.update(zones(row))
    left = len(cells) - take
    for area in later:
        count = max(1, round(left * area["share"] / remaining))
        demand[area["zone"]] += count
        remaining -= area["share"]
        left -= count
    keep = []
    reserve = []
    for row in cells:
        tags = zones(row)
        if len(keep) < take and all(capacity[t] > demand[t] for t in tags):
            keep.append(row)
            capacity.subtract(tags)
        else:
            reserve.append(row)
    cells[:] = keep + reserve


def allocate(cells, n, swap, take, zone, later, remaining):
    """Reach-3. Keep jointly feasible half-plane quotas, then prefer local rank."""
    from collections import Counter, defaultdict, deque

    across, along = ("west", "east"), ("south", "north")
    if swap:
        across, along = along[::-1], across
    pools = defaultdict(deque)
    for index, row in enumerate(cells):
        i, j = row[3]
        key = across[int(i >= n / 2)], along[int(j >= n / 2)]
        pools[key].append(index)

    demand = Counter()
    left = len(cells) - take
    for area in later:
        count = max(1, round(left * area["share"] / remaining))
        demand[area["zone"]] += count
        remaining -= area["share"]
        left -= count
    demand[zone] += take

    # Any set containing opposite sides reaches every cell. Only single sides
    # and perpendicular pairs can therefore have a shortage (Hall's condition).
    groups = [(s,) for s in across + along] + [(a, b) for a in across for b in along]
    capacity = {
        g: sum(len(q) for pair, q in pools.items() if set(pair).intersection(g))
        for g in groups
    }
    selected = []
    for _ in range(take):
        demand[zone] -= 1
        deficits = {g: sum(demand[s] for s in g) - capacity[g] for g in groups}

        def loss(pair, deficits=deficits):
            miss = zone not in pair and zone in across + along
            short = [
                max(0, d + int(any(s in pair for s in g))) for g, d in deficits.items()
            ]
            return (
                sum(short[:2]) + int(miss and zone in across),
                max(short) + int(miss),
                pools[pair][0],
            )

        key = min((k for k, q in pools.items() if q), key=loss)
        selected.append(pools[key].popleft())
        for g in groups:
            if any(s in key for s in g):
                capacity[g] -= 1
    used = set(selected)
    cells[:] = [cells[i] for i in selected] + [
        v for i, v in enumerate(cells) if i not in used
    ]
