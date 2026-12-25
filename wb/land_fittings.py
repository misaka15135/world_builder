"""LandFittings-1. Region-local ENU metres. Static enclosures and understory."""

import math

from .common import require

COVER = """ 非耕地可另加 cover 近地植被，取 flowers 成片花丛、grass 草丛、shrubs 灌木、none 无。即使没有大树也可有近地植被。根据本区用途、环境和原话选择。"""
YARD = """ 露天作业区 detail 必填 paving 地面 grass、sand、stone、clay 或 paving，equipment 按实际工序选 empty 无设备、rack 晾挂支架、stack 整齐堆放的木板、heap 散装块状或颗粒原料堆、table 工作桌，rows 为设备排数。另给 edge 围护，选 rail 木栅栏、wall 矮石墙或 open 无围护，gate 出入口朝向取 east、west、south、north，无围护时填 none。必须实际围合的场所要选围护并设出入口，内侧可留空。按存料的物理形态选型，天然散料不可堆成木板。heap 另给 stock 选 stone、slate、rust、sand、clay 或 ochre 最接近实际物料的颜色。只有确实需要晾挂时才用 rack，不要把晾挂架当围栏。"""
SIDES = ("south", "east", "north", "west")


def validate(t):
    require(
        t.get("cover", "none") in ("none", "flowers", "grass", "shrubs"),
        "近地植被类别无效",
    )
    edge, gate = t.get("edge", "open"), t.get("gate", "none")
    require(
        (edge == "open" and gate == "none")
        or (edge in ("rail", "wall") and gate in SIDES),
        "围护需有一个明确的出入口方向，无围护时 gate 填 none",
    )


def heap(m, rng, x, y, color):
    """Irregular closed stockpile contained within the 4 m by 1.6 m yard cell."""
    n = 12
    h = rng.uniform(0.64, 1.26)
    length = rng.uniform(1.36, 1.93)
    vertices = [(x, y, 0.16), (x + rng.uniform(-0.18, 0.18), y, 0.16 + h)]
    for radius, z in ((1, 0), (0.78, 0.38), (0.43, 0.72)):
        for i in range(n):
            angle = math.tau * i / n
            r = radius * rng.uniform(0.84, 1)
            vertices.append(
                (
                    x + length * r * math.cos(angle),
                    y + 0.79 * r * math.sin(angle),
                    0.16 + z * h * rng.uniform(0.88, 1.12),
                )
            )
    faces = []
    for i in range(n):
        a, b = 2 + i, 2 + (i + 1) % n
        faces.extend([(0, b, a), (1, a + 2 * n, b + 2 * n)])
        for j in (0, n):
            faces.extend([(a + j, b + j, b + j + n), (a + j, b + j + n, a + j + n)])
    m.add(color, vertices, faces)


def outline(m, color, w, d, rng, base=0, top=0.15, *, radius=1, center=(0, 0)):
    """Closed radial patch with a seeded, irregular margin within the reservation."""
    n = 40
    phase = rng.random() * math.tau
    ring = []
    for i in range(n):
        t = math.tau * i / n
        r = radius * (
            0.92 + 0.05 * math.sin(t * 3 + phase) + 0.03 * math.cos(t * 7 - phase)
        )
        x, y = math.cos(t), math.sin(t)
        s = r * 0.5 / (x**4 + y**4) ** 0.25
        ring.append((center[0] + s * w * x, center[1] + s * d * y))
    vertices = [(x, y, z) for z in (base, top) for x, y in ring]
    vertices.extend([(*center, base), (*center, top)])
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.extend(
            [(2 * n, j, i), (2 * n + 1, i + n, j + n), (i, j, j + n), (i, j + n, i + n)]
        )
    m.add(color, vertices, faces)
    return ring


def inside(x, y, ring):
    return (
        sum(
            (a[1] > y) != (b[1] > y)
            and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]
            for a, b in zip(ring, ring[1:] + ring[:1])
        )
        % 2
        == 1
    )


def enclosure(m, t, w, d):
    """The selected side is split into two runs, leaving an actual clear gate."""
    edge = t.get("edge", "open")
    if edge == "open":
        return {}
    gate = t["gate"]
    wood = edge == "rail"
    u, v = w / 2 - 0.4, d / 2 - 0.4
    corners = [(-u, -v), (u, -v), (u, v), (-u, v)]
    gap = min(4, min(u, v) * 0.55)
    posts = set()
    length = 0
    for side, a, b in zip(SIDES, corners, corners[1:] + corners[:1]):
        span = math.dist(a, b)
        half = gap / span / 2
        runs = [(0, 0.5 - half), (0.5 + half, 1)] if side == gate else [(0, 1)]
        for start, end in runs:
            size = (end - start) * span
            length += size
            count = math.ceil(size / (2.75 if wood else 4.2))

            def point(fraction, a=a, b=b):
                return tuple(round(x + (y - x) * fraction, 6) for x, y in zip(a, b))

            for j in range(count + 1):
                posts.add(point(start + (end - start) * j / count))
            left, right = point(start), point(end)
            if wood:
                for z in (0.52, 0.93, 1.34):
                    m.beam("oak", (*left, z), (*right, z), 0.11)
            else:
                m.box(
                    "stone",
                    (*(0.5 * (x + y) for x, y in zip(left, right)), 0.76),
                    (size, 0.42, 1.2) if a[1] == b[1] else (0.42, size, 1.2),
                )
    width = 0.18 if wood else 0.54
    for x, y in sorted(posts):
        m.box("walnut" if wood else "limestone", (x, y, 0.89), (width, width, 1.46))
    return dict(
        edge=edge,
        gate=gate,
        gateClearM=round(gap - width, 3),
        perimeterBuiltM=round(length, 3),
        posts=len(posts),
    )


def tuft(m, rng, cover, xyz, scale=1):
    x, y, z = xyz
    if cover == "shrubs":
        m.ball(
            rng.choice(["leaf", "olive", "lime"]),
            (x, y, z + 0.51 * scale),
            [0.83 * scale, 0.77 * scale, 0.61 * scale],
            6,
            flat=True,
        )
        return
    m.ball(
        "lime" if cover == "grass" else "leaf",
        (x, y, z + 0.12 * scale),
        [0.61 * scale, 0.49 * scale, 0.23 * scale],
        6,
        flat=True,
    )
    if cover == "flowers":
        c = rng.choice(["ivory", "honey", "rose", "plum"])
        for i in range(3):
            a = i * math.tau / 3
            m.ball(
                c,
                (
                    x + 0.25 * scale * math.cos(a),
                    y + 0.25 * scale * math.sin(a),
                    z + scale * 0.34,
                ),
                [0.19 * scale, 0.17 * scale, 0.13 * scale],
                5,
                flat=True,
            )
