"""OpenLand-1. Regional land allocation and static surfaces in WIR metres, ENU."""

import math
import random
from collections import Counter

from .common import canonical, digest, require, uid
from .parametric.kit import Mesh, World
from .review import review

ZONES = dict(
    west=(0, 0.5),
    east=(1, 0.5),
    north=(0.5, 1),
    south=(0.5, 0),
    center=(0.5, 0.5),
    free=(0.5, 0.5),
)
USES = "park wild forest meadow crop paddy rock wetland yard".split()
FIELDS = """areas 每项严格为 {"name":"短名","use":"用途","zone":"方位","share":0.18}。use 取 park 公园、wild 荒郊、forest 森林、meadow 草地、crop 旱田、paddy 水稻田、rock 岩地、wetland 湿地。zone 取 west east north south center free。share 为可用地块的面积比例数字。"""
BRIEF = (
    """从原文提取用户明确要求有独立占地的非建筑片区，返回 {"areas":[]}。没有独立空地要求返回空数组。不要推测添加任何区域。忽略零星绿化、背景、建筑、山坡地形、江河道路，灌溉设施归入农田。每项额外加 quote 为原文连续证据，最多6项，各占0.02到0.65，总和≤0.8，大面积需求注意比例。"""
    + FIELDS
    + " 城镇还可选 yard 露天作业区、集散场或广场。点名这类独立用地时必须列出，即使其内有附属设施。"
)
PLAN = (
    """只规划无房屋景观。返回 {"name":"名称","size":[宽,深,高],"form":"地貌","water":"水系","axis":"纵向","areas":[]}。
尺寸为米整数，宽深60到600，高30到200，给山坡和树木留足高度。form 取 valley 谷地、plain 平原、ridge 山脊、hills 丘陵。水系单选 stream 蜿蜒溪流、pond 水塘、none 无。axis 为 x 或 y。列1至6种地表区域，share 各0.02到1，总和约1，溪流另算。按场景需要组合地表，不能凭空增添人工设施。"""
    + FIELDS
)
DETAIL = """只为分到的用地设计其内部，输出 {"trees":"pine/broad/mixed/none 四选一","density":0.6,"rocks":0.15,"path":false,"rows":7}。density 树木密度和 rocks 裸岩密度分别为0到1的数字，rows 为3至12的整数，耕地专用。没有植被时 trees=none。path 为园内步道布尔值，仅公园可选。田地只建种植行、田埂，水田另含灌渠和水面。"""
SHAPE = """为已确认地貌设置地势起伏和曲流，返回 {"rise":0.65,"bend":0.28,"width":0.08}。rise 为起伏占场地高度的比例，0.01到0.75，平原宜小、峡谷宜大。bend 为轴线横摆占半幅比例0到0.45，width 为溪面占场地宽度比例0.03到0.22，无水也填默认值。"""


def number(x, lo, hi):
    return type(x) in (int, float) and lo <= x <= hi


def unclaimed(areas, landmarks):
    """A named open site cannot also own a building with the same name."""
    require(isinstance(landmarks, list), "地标清单须为数组")
    names = {r["name"].strip() for r in areas}
    return [
        r
        for r in landmarks
        if not isinstance(r, dict) or str(r.get("name", "")).strip() not in names
    ]


def distinct(areas, landmarks):
    require(
        len(unclaimed(areas, landmarks)) == len(landmarks),
        "非建筑区域不可同时列为楼房或广场地标",
    )


def check_areas(rows, text=None):
    require(
        isinstance(rows, list) and (0 if text is not None else 1) <= len(rows) <= 6,
        "用地数量无效",
    )
    for a in rows:
        require(
            isinstance(a, dict)
            and isinstance(a.get("name"), str)
            and 0 < len(a["name"].strip()) <= 40
            and a.get("use") in USES
            and (text is not None or a["use"] != "yard")
            and isinstance(a.get("zone"), str)
            and a["zone"] in ZONES
            and number(a.get("share"), 0.02, 0.65 if text is not None else 1),
            "用地名称、类别、方位或比例无效",
        )
        if text is not None:
            require(
                isinstance(a.get("quote"), str)
                and a["quote"].strip()
                and a["quote"] in text,
                "非建筑用地需逐字原文",
            )
    total = sum(a["share"] for a in rows)
    require(
        total <= 0.800001 if text is not None else 0.95 <= total <= 1.05,
        "用地总比例不合规",
    )
    return rows


def check_plan(p):
    require(
        isinstance(p, dict)
        and isinstance(p.get("name"), str)
        and 0 < len(p["name"]) <= 60
        and p.get("form") in ("valley", "plain", "hills", "ridge")
        and p.get("water") in ("stream", "pond", "none")
        and p.get("axis") in ("x", "y"),
        "景观名称、地貌、水系或轴向无效",
    )
    s = p.get("size")
    require(
        isinstance(s, list)
        and len(s) == 3
        and all(
            type(v) is int and lo <= v <= hi
            for v, lo, hi in zip(s, [60, 60, 30], [600, 600, 200])
        ),
        "景观尺寸无效",
    )
    check_areas(p.get("areas"))
    return p


def check_shape(r):
    require(
        isinstance(r, dict)
        and number(r.get("rise"), 0.01, 0.75)
        and number(r.get("bend"), 0, 0.45)
        and number(r.get("width"), 0.03, 0.22),
        "起伏、曲率或水宽超限",
    )
    return r


def check_detail(r):
    require(
        isinstance(r, dict)
        and r.get("trees") in ("pine", "broad", "mixed", "none")
        and number(r.get("density"), 0, 1)
        and number(r.get("rocks"), 0, 1)
        and type(r.get("path")) is bool
        and type(r.get("rows")) is int
        and 3 <= r["rows"] <= 12,
        "植被、裸岩、步道或种植行无效",
    )
    return r


def design(run, propose, root, text, areas, site):
    out = []
    for i, a in enumerate(areas):
        task = run.part(root, "world", f"land{i}", "非建筑区域 · " + a["name"])
        detail = propose(
            run,
            "E",
            "build",
            DETAIL
            + (
                " 此处是露天作业区。额外填写 paving 地面 sand、stone、clay 或 paving，equipment 设备选 empty 空地、rack 晾挂支架、stack 堆料、table 工作桌，rows 为设备排数，保留通道。"
                if a["use"] == "yard"
                else ""
            ),
            dict(intent=text, site=site, area=a),
            check_yard if a["use"] == "yard" else check_detail,
            task,
            recovery_title="E · " + a["name"],
        )
        run.deliver(
            task,
            task.brief(),
            {next(iter(task.scope)): digest(canonical(detail))},
            uid(),
        )
        out.append(dict(a, detail=detail))
    return out


def reserve(lots, size, areas):
    """Allocate whole ordinary parcels before instancing. Never overwrite landmarks."""
    available = set(range(len(lots)))
    total = sum(w * d for _, _, w, d, _ in lots)
    allocation = {}
    require(
        not areas or len(lots) > len(areas), "用地不足，需为各片区和住宅各留至少一块地"
    )
    for n, i in enumerate(sorted(range(len(areas)), key=lambda k: areas[k]["share"])):
        a = areas[i]
        u, v = ZONES[a["zone"]]

        def distance(j, u=u, v=v):
            x, y = lots[j][:2]
            return ((x / size[0] - u) ** 2 + (y / size[1] - v) ** 2, j)

        left = total * a["share"]
        for j in sorted(available, key=distance):
            if len(available) <= len(areas) - n or left <= 0:
                break
            allocation[j] = i
            available.remove(j)
            left -= lots[j][2] * lots[j][3]
    return allocation


def plant(m, rng, x, y, z, h, trees):
    m.rod(
        "walnut",
        (x, y, max(0, z - 0.04 * h)),
        (x, y, z + 0.72 * h),
        0.046 * h,
        6,
        top=0.024 * h,
    )
    if trees == "pine" or (trees == "mixed" and rng.random() < 0.5):
        tint = rng.choice(["pine", "leaf", "teal"])
        for bottom, top, r in [(0.19, 0.74, 0.23), (0.43, 1, 0.185)]:
            m.rod(
                tint,
                (x, y, z + bottom * h),
                (x, y, z + top * h),
                r * h,
                7,
                top=0.008 * h,
            )
    else:
        m.ball(
            rng.choice(["leaf", "grass", "olive", "lime"]),
            (x, y, z + 0.7 * h),
            [0.3 * h, 0.28 * h, 0.3 * h],
            6,
            flat=True,
        )


def field(m, rng, x, y, z, w, d, a):
    wet = a["use"] == "paddy"
    m.box("water" if wet else "burr", (x, y, z + 0.035), (w, d, 0.07))
    rows = a["detail"]["rows"]
    for side in (-1, 1):
        m.box("sand", (x + side * w * 0.47, y, z + 0.12), (0.06 * w, d, 0.24))
        m.box("olive", (x, y + side * d * 0.47, z + 0.12), (0.88 * w, 0.06 * d, 0.24))
    if wet:
        m.box("ochre", (x - w * 0.32, y, z + 0.11), (0.035 * w, 0.88 * d, 0.22))
    for i in range(rows):
        px = x + w * (-0.28 + 0.69 * (i + 0.5) / rows)
        for j in (-1, 1):
            h = rng.uniform(0.2, 0.46)
            m.box(
                rng.choice(["lime", "grass", "olive"]),
                (px, y + j * 0.22 * d, z + 0.07 + h / 2),
                (0.41 * w / rows, 0.4 * d, h),
            )


def check_yard(r):
    check_detail(r)
    require(
        r.get("paving") in ("sand", "stone", "clay", "paving")
        and r.get("equipment") in ("empty", "rack", "stack", "table"),
        "作业场地面或设备未指定",
    )
    return r


def yard(m, t, w, d):
    m.box(t["paving"], (0, 0, 0.08), (w, d, 0.16))
    kind = t["equipment"]
    if kind == "empty":
        return dict(equipment=kind, units=0)
    nx = max(1, min(14, int(w / 5)))
    ny = max(1, min(t["rows"], int(d / 3)))
    count = 0
    for i in range(nx):
        if nx >= 4 and i == nx // 2:
            continue
        x = w * ((i + 0.5) / nx - 0.5)
        for j in range(ny):
            y = d * ((j + 0.5) / ny - 0.5)
            count += 1
            if kind == "rack":
                for side in (-1, 1):
                    m.box("walnut", (x + side * 1.65, y, 1.26), (0.13, 0.15, 2.2))
                    m.box("oak", (x + side * 1.65, y, 0.25), (0.28, 1.25, 0.18))
                m.box("oak", (x, y, 2.33), (3.7, 0.16, 0.14))
                for k in (-1, 0, 1):
                    m.box(
                        "linen" if count % 3 else "ivory",
                        (x + k, y - 0.1, 1.55),
                        (0.9, 0.04, 1.54),
                    )
            elif kind == "table":
                m.box("oak", (x, y, 1.02), (3.3, 1.14, 0.12))
                for side in (-1, 1):
                    m.box("walnut", (x + side * 1.32, y, 0.56), (0.17, 0.96, 0.8))
            else:
                for layer in range(2 + count % 4):
                    m.box(
                        ("oak", "maple")[layer % 2],
                        (x, y, 0.28 + 0.24 * layer),
                        (3.2, 1.36, 0.24),
                    )
    return dict(equipment=kind, units=count)


def plot(a, seed):
    rng = random.Random(seed)
    m = Mesh()
    t = a["detail"]
    if a["use"] == "yard":
        yard(m, t, 16, 16)
        return m
    if a["use"] in ("paddy", "crop"):
        field(m, rng, 0, 0, 0, 16, 16, a)
        return m
    path = a["use"] == "park" and t["path"]
    m.box(
        dict(rock="stone", wetland="water", wild="olive").get(a["use"], "grass"),
        (0, 0, 0.065),
        (16, 16, 0.13),
    )
    if path:
        for j in range(-8, 8):
            y = j + 0.5
            m.box("sand", (2 * math.sin(y * 0.32), y, 0.155), (2, 1, 0.05))
    for i in range(5):
        for j in range(5):
            x, y = [(k - 2) * 2.95 + rng.uniform(-0.45, 0.45) for k in (i, j)]
            if path and abs(x - 2 * math.sin(y * 0.32)) < 2:
                continue
            if t["trees"] != "none" and rng.random() < t["density"]:
                plant(m, rng, x, y, 0.13, rng.uniform(2.2, 4.84), t["trees"])
            elif rng.random() < t["rocks"]:
                m.ball(
                    rng.choice(["slate", "stone"]),
                    (x, y, 0.38),
                    [0.86, 0.7, 0.38],
                    6,
                    flat=True,
                )
            else:
                m.ball("lime", (x, y, 0.16), [0.48, 0.32, 0.15], 6, flat=True)
    return m


def patch(m, color, points):
    """Nine samples in row-major order. Closed base with shared bank vertices."""
    f = []
    for k in (0, 1, 3, 4):
        for a, b, c in [(k, k + 1, k + 4), (k, k + 4, k + 3)]:
            f.extend([(a, b, c), (9 + a, 9 + c, 9 + b)])
    rim = [0, 1, 2, 5, 8, 7, 6, 3, 0]
    for a, b in zip(rim, rim[1:]):
        f.extend([(9 + a, 9 + b, b), (9 + a, b, a)])
    m.add(color, points + [(x, y, 0) for x, y, z in points], f)


def landscape(p, shape, areas, seed):
    rng = random.Random(seed)
    phase = rng.uniform(0, 6.28)
    w, d, h = p["size"]
    swap = p["axis"] == "x"
    stream = p["water"] == "stream"
    pond = p["water"] == "pond"
    crops = any(a["use"] in ("paddy", "crop") for a in areas)
    n = 24 if not crops else 12
    band = shape["width"]

    def point(i, j):
        u, v = i / n - 1, j / n - 1
        if stream:
            u = math.copysign(
                band * abs(i - n) / 2
                if abs(i - n) <= 2
                else band + (abs(i - n) - 2) * (1 - band) / (n - 2),
                u,
            )
        shift = shape["bend"] * (
            0.68 * math.sin(v * 5 + phase) + 0.3 * math.sin(v * 10 - phase)
        )
        t = u + (1 - abs(u)) * shift if not crops else u
        x, y = (
            ((v + 1) * w / 2, (1 - t) * d / 2)
            if swap
            else ((t + 1) * w / 2, (v + 1) * d / 2)
        )
        r = math.hypot(u, v * 1.4)
        noise = (
            0.53
            + 0.21 * math.sin(7 * u + phase + 4 * v)
            + 0.16 * math.cos(8 * v - phase)
            + 0.08 * math.sin(17 * t + 11 * v)
        )
        slope = dict(
            valley=abs(u) ** 0.86 * (0.58 + 0.47 * noise),
            plain=0.08 * noise,
            hills=noise,
            ridge=(1 - abs(u)) * (0.52 + 0.5 * noise),
        )[p["form"]]
        if stream:
            slope *= min(1, max(0, (abs(u) - band) * 6))
        if pond:
            slope *= min(1, max(0, (r - 0.31 - 1.75 / n) * 4))
        z = 0.32 + (0 if crops else h * shape["rise"] * slope)
        return x, y, z

    grid = [[point(i, j) for i in range(2 * n + 1)] for j in range(2 * n + 1)]
    m = Mesh()
    counts = Counter()
    cells = []
    for j in range(n):
        for i in range(n):
            pts = [
                grid[b][a]
                for b in range(2 * j, 2 * j + 3)
                for a in range(2 * i, 2 * i + 3)
            ]
            x, y, z = pts[4]
            if (stream and abs(i + 0.5 - n / 2) < 1) or (
                pond
                and math.hypot((2 * i + 1) / n - 1, 1.4 * ((2 * j + 1) / n - 1)) < 0.31
            ):
                patch(m, "water", pts)
                counts["waterCells"] += 1
            else:
                cells.append((x / w, y / d, pts))
    # Spatially coherent patches with exact per-region cell quotas.
    evidence = [dict(name=a["name"], use=a["use"], cells=0) for a in areas]
    remaining = sum(a["share"] for a in areas)
    for idx in sorted(
        range(len(areas)), key=lambda i: (areas[i]["zone"] == "free", areas[i]["share"])
    ):
        a = areas[idx]
        t = a["detail"]
        zone = a["zone"]
        u, v = ZONES[zone]
        use = a["use"]

        def rank(row, zone=zone, u=u, v=v, use=use):
            x, y, pts = row
            if zone != "free":
                return math.hypot(x - u, y - v) + rng.uniform(-0.055, 0.055)
            if use == "rock":
                return -pts[4][2] / h + rng.uniform(-0.08, 0.08)
            return (
                math.sin(10 * x + 3 * y + phase)
                + math.sin(11 * y - 5 * x)
                + rng.uniform(-0.7, 0.7)
            )

        cells.sort(key=rank)
        take = max(1, round(len(cells) * a["share"] / remaining))
        remaining -= a["share"]
        evidence[idx]["cells"] = len(cells[:take])
        for x, y, pts in cells[:take]:
            x, y, z = pts[4]
            color = dict(
                forest="olive",
                meadow="grass",
                rock="stone",
                wetland="olive",
                wild="olive",
            ).get(use, "grass")
            patch(m, color, pts)
            if use in ("paddy", "crop"):
                field(
                    m,
                    rng,
                    x,
                    y,
                    z,
                    min(abs(pts[8][0] - pts[0][0]), w / n) * 0.99,
                    min(abs(pts[8][1] - pts[0][1]), d / n) * 0.99,
                    a,
                )
                counts["fields"] += 1
                continue
            step = min(w, d) / n
            scale = min(step, 5, h * 0.06)
            if (
                use == "park"
                and t["path"]
                and abs(x / w - 0.5 - 0.09 * math.sin(7 * y / d)) < 0.55 / n
            ):
                m.beam("sand", pts[1], pts[7], min(2, step * 0.5), 0.12)
                counts["pathSegments"] += 1
                continue

            # Sample the actual triangles so dispersed clusters root on slopes.
            def sample(pts=pts):
                corner, edge = rng.choice(
                    ((0, 1), (0, 3), (8, 5), (8, 7), (1, 5), (3, 7))
                )
                a, b = rng.uniform(0.08, 0.4), rng.uniform(0.08, 0.4)
                return tuple(
                    (1 - a - b) * v + a * s + b * t
                    for v, s, t in zip(pts[4], pts[corner], pts[edge])
                )

            if t["trees"] != "none" and rng.random() < t["density"] and use != "rock":
                for _ in range(rng.randint(2, 4) if use == "forest" else 1):
                    plant(m, rng, *sample(), rng.uniform(1, 2.1) * scale, t["trees"])
                    counts["trees"] += 1
            elif rng.random() < t["rocks"] or use == "rock":
                x, y, z = sample()
                r = scale * rng.uniform(0.35, 1.35)
                m.ball(
                    rng.choice(["slate", "stone", "gray"]),
                    (x, y, max(z + 0.24 * r, r * 0.83)),
                    [r * 0.82, r * 0.68, r * 0.83],
                    6,
                    flat=True,
                )
                counts["rocks"] += 1
        cells = cells[take:]
    heights = [z for row in grid for _, _, z in row]
    return m, dict(
        counts,
        regions=evidence,
        reliefM=round(max(heights) - min(heights), 3),
        buildings=0,
        roads=0,
    )


def generate(flow, text):
    from .composition.flow import propose

    run = flow.run
    p = propose(
        run,
        "A",
        "propose",
        PLAN,
        dict(intent=text),
        check_plan,
        recovery_title="A · 景观分区",
    )

    def summary(p):
        return dict(
            p,
            kind="landscape",
            description={
                "地貌": p["form"],
                "水系": p["water"],
                "地表区域": "、".join(a["name"] for a in p["areas"]),
                "能力": "静态自然景观，无房屋和车行路网",
            },
        )

    p, text = review(flow, text, p, summary, check_plan)
    shape = propose(
        run,
        "B",
        "propose",
        SHAPE,
        dict(intent=text, plan=p),
        check_shape,
        recovery_title="B · 起伏与水系",
    )
    seed = run.site_seed
    ref = digest(canonical([p, shape, seed]))
    root = run.delegate(None, "地表与生境分区", ["world"], ref)
    areas = design(run, propose, root, text, p["areas"], shape)
    m, measurements = landscape(p, shape, areas, seed)
    w = World(p["name"], p["size"], "室外 · 非建筑景观")
    w.namespace = "openland"
    w.define("terrain", m)
    floor = w.put(
        "terrain", [0, 0, 0], w.group("site", "地表区域"), name=p["name"], kind="floor"
    )
    scene = w.scene()
    if run.frame:
        run.frame.publish(w, [floor], w.assets, "地形、水系与地表区域")
    src = dict(
        version="OpenLand-1",
        plan=p,
        shape=shape,
        areas=areas,
        seed=seed,
        measurements=measurements,
    )
    scene.data["settings"].update(
        layoutRef=ref,
        generator="OpenLand-1",
        lighting="day",
        parametric=src,
        limits="静态地表，耕地采用平地，水面无流体模拟，整块地表不可单株编辑",
    )
    run.deliver(root, root.brief(), {"world": digest(canonical(src))}, uid())
    return scene, True


def blocks(space, p):
    """Reserve contiguous cores before subdivision. Fall back together on constrained sites."""
    import numpy as np
    import shapely as sh

    areas = p.get("openAreas", [])
    if not areas:
        return [], space
    w, d, _ = p["size"]
    total = space.area
    free = space
    result = [None] * len(areas)
    for idx in sorted(range(len(areas)), key=lambda i: -areas[i]["share"]):
        a = areas[idx]
        u, v = ZONES[a["zone"]]
        goal = a["share"] * total
        target = math.sqrt(goal)
        span = w / d
        # Consider both region centroids and a regular coverage of the available land.
        y, x = np.mgrid[0.04:0.98:0.035, 0.04:0.98:0.035]
        valid = sh.contains_xy(free, w * x, d * y)
        xx, yy = x[valid], y[valid]
        penalty = (xx - u) ** 2 + (yy - v) ** 2
        order = penalty.argsort()
        xx, yy = xx[order] * w, yy[order] * d
        best = None
        sh.prepare(free)
        for ratio in (span, span * 0.5, span * 2):
            for scale in (1, 0.92, 0.84, 0.76, 0.66, 0.55, 0.45, 0.36):
                width = target * scale * math.sqrt(ratio)
                depth = target * scale / math.sqrt(ratio)
                if min(width, depth) < 12:
                    break
                boxes = sh.box(
                    xx - width / 2, yy - depth / 2, xx + width / 2, yy + depth / 2
                )
                options = np.flatnonzero(sh.covers(free, boxes))
                if not len(options):
                    continue
                j = options[0]
                score = scale**2 - 1.5 * penalty[order[j]]
                if best is None or score > best[0]:
                    best = (score, boxes[j])
        if best is None:
            return [], space
        region = best[1]
        result[idx] = list(region.bounds)
        free = free.difference(region.buffer(1))
    if free.area < total * 0.12:
        return [], space
    return result, free


def district(a, seed, w, d):
    """One continuous park path or a common head ditch feeding every field."""
    m = Mesh()
    rng = random.Random(seed)
    t = a["detail"]
    stats = Counter()
    if a["use"] == "yard":
        return m, yard(m, t, w, d)
    if a["use"] in ("crop", "paddy"):
        nx = max(1, min(9, int(w / 20)))
        ny = max(1, min(8, int(d / 30)))
        wet = a["use"] == "paddy"
        strip = min(2, d * 0.08) if wet else 0
        if wet:
            m.box("water", (0, (d - strip) / 2, 0.035), (w, strip, 0.07))
            stats["channelLengthM"] = round(w + nx * (d - strip), 2)
        dx, dy = w / nx, (d - strip) / ny
        for i in range(nx):
            x = (i + 0.5) * dx - w / 2
            if wet:
                m.box(
                    "water",
                    (x - dx * 0.46, -strip / 2, 0.035),
                    (0.08 * dx, d - strip, 0.07),
                )
            for j in range(ny):
                field(
                    m, rng, x + dx * 0.04, (j + 0.5) * dy - d / 2, 0, dx * 0.92, dy, a
                )
                stats["fields"] += 1
        return m, dict(stats)
    path = a["use"] == "park" and t["path"]
    m.box(
        dict(rock="stone", wild="olive", wetland="sage").get(a["use"], "grass"),
        (0, 0, 0.075),
        (w, d, 0.15),
    )

    def bend(y):
        return w * 0.14 * math.sin(6 * y / d)

    if path:
        width = min(3, w * 0.12)
        segments = max(32, math.ceil(w * 2 / width))
        for i in range(segments):
            y = d * ((i + 0.5) / segments - 0.5)
            m.box("sand", (bend(y), y, 0.175), (width, d / segments, 0.05))
        stats["pathSpanM"] = round(d, 2)
        # Cross paths link opposite entrances, leaving a central clearing.
        crosses = (-0.21 * d, 0.21 * d) if d >= 45 else (0,)
        for cy in crosses:
            m.box("sand", (0, cy, 0.18), (w, width, 0.06))
        stats["crossings"] = len(crosses)
        if t["trees"] != "none":
            for j in range(4, int(d) - 3, 7):
                y = j - d / 2
                if any(abs(y - cy) < 3.5 for cy in crosses):
                    continue
                for s in (-1, 1):
                    x = bend(y) + s * 3.45
                    if abs(x) + 2.3 > w / 2:
                        continue
                    plant(m, rng, x, y, 0.15, rng.uniform(5, 7.3), t["trees"])
                    stats["trees"] += 1
    for i in range(min(620, int(w * d / 26))):
        x, y = (
            rng.uniform(2.5 - w / 2, w / 2 - 2.5),
            rng.uniform(2.5 - d / 2, d / 2 - 2.5),
        )
        if path and (
            abs(x - bend(y)) < 5.3
            or any(abs(y - cy) < 3.5 for cy in crosses)
            or math.hypot(x, y) < min(w, d) * 0.1
        ):
            continue
        if t["trees"] != "none" and rng.random() < t["density"]:
            plant(m, rng, x, y, 0.15, rng.uniform(2.7, 7.6), t["trees"])
            stats["trees"] += 1
        elif rng.random() < t["rocks"]:
            m.ball("stone", (x, y, 0.44), [0.95, 0.66, 0.43], 6, flat=True)
            stats["rocks"] += 1
        else:
            m.ball("lime", (x, y, 0.2), [0.65, 0.54, 0.2], 6, flat=True)
    return m, dict(stats)
