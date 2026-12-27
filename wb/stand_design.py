"""StandDesign-1. Site-specific stand design on surveyed terrain, local ENU metres."""

import math
import random

from .common import canonical, digest, fields, number, require, uid
from .terraced_land import FARMS

VERSION = "StandDesign-1"
GUIDE = """你是本分区的地景设计师 E。上级已确定地形、分界和主要物种。请根据所在区域实测点、地势、河岸和人行视线，设计一个连续的疏密过渡，而非散点平均铺开。只交 {"zones":[[样点号,影响半径米,相对丰度]],"heightM":8,"spread":0.37,"layers":4,"understory":"grass","hue":"cool","season":"green","reason":"说明为什么在这里聚集、哪里保留视线"}。
samples 每行是[样点号,x东,y北,z高,格内高差米,临主溪0或1,有步道0或1]。从所列样点中选2至6个不同的中心，若仅一个就用该点。半径4至150米。相对丰度0.15至1.85，1为常态，各中心之间插值。至少有一处繁盛与一处退让，丰度差至少0.35。不要为了留白删除点名植被。不得更改用地类型、树种、路线或增加设施。考虑林缘、小片空地、坡向、湿度，避免把禁路的空地做成道路。
heightM 为优势乔木参考高度（米，林木2到20，园地1.8到7，无树也填相应范围内参考数）。spread 是冠径/树高，0.22至0.86。layers 为枝层整数3至6。understory 选择低矮伴生层，grass 禾草，rush 灯心草，fern 蕨丛，none 裸地。hue 为主体叶色 cool、warm 或 deep。season 为 green、blossom、fruit、autumn，按气候或原文确定，不确定选 green；果期表现限于果树。盛花、结果需有场景依据。上级明确的花草灌木继续保留；明示裸岩、裸土或不长草则 none。非树林时，丰度影响近地层、岩块或园地树势，不改作物种类和行列约束。"""
FARM = """ 另交整数 run，2至8，表示沿等高线方向连续几段才留一次横向间隙。短段利于横穿，长段更连贯。仅独立果树使用。"""


def survey(rows, arms, n, stream):
    """Spread samples over the assigned patch. Numbers are local to this snapshot."""
    points = []
    for _, _, pts, (i, j) in rows:
        x, y, z = pts[4]
        spread = max(p[2] for p in pts) - min(p[2] for p in pts)
        points.append(
            [
                round(x, 2),
                round(y, 2),
                round(z, 2),
                round(spread, 2),
                int(stream and abs(i + 0.5 - n / 2) == 1.5),
                int((i, j) in arms),
            ]
        )
    kept = []
    if points:
        for axis in (4, 5, 2):
            point = max(points, key=lambda v: v[axis])
            if point not in kept:
                kept.append(point)
        while len(kept) < min(20, len(points)):
            point = max(
                points, key=lambda p: min(math.dist(p[:2], q[:2]) for q in kept)
            )
            if point in kept:
                break
            kept.append(point)
    return [[i, *v] for i, v in enumerate(kept, 1)]


def check(data, samples, farm, *, treeless=False):
    if treeless and isinstance(data, dict):
        data = dict(data, heightM=8, spread=0.4, layers=4)
    fields(
        data,
        "zones heightM spread layers understory hue season reason"
        + (" run" if farm else ""),
    )
    if farm:
        require(type(data["run"]) is int and 2 <= data["run"] <= 8, "run 为2至8的整数")
    require(
        number(data["heightM"], 1.8 if farm else 2, 7 if farm else 20),
        "heightM 必须在1.8至7米" if farm else "heightM 必须在2至20米",
    )
    require(number(data["spread"], 0.22, 0.86), "spread 冠径比为0.22至0.86")
    require(
        type(data["layers"]) is int and 3 <= data["layers"] <= 6,
        "layers 为3至6整数",
    )
    require(
        data["understory"] in ("none", "grass", "rush", "fern"),
        "understory 只能为 none、grass、rush 或 fern",
    )
    require(data["hue"] in ("cool", "warm", "deep"), "hue 只能为 cool、warm 或 deep")
    require(
        data["season"] in ("green", "blossom", "fruit", "autumn"),
        "season 只能为 green、blossom、fruit 或 autumn",
    )
    require(
        isinstance(data["reason"], str) and 0 < len(data["reason"].strip()) <= 200,
        "reason 交1至200字的理由",
    )
    zones = data["zones"]
    require(
        isinstance(zones, list) and min(len(samples), 2) <= len(zones) <= 6,
        "zones 须选2至6处，单格时仅一处",
    )
    selected = {}
    for z in zones:
        require(
            isinstance(z, list)
            and len(z) == 3
            and type(z[0]) is int
            and 1 <= z[0] <= len(samples)
            and z[0] not in selected
            and number(z[1], 4, 150)
            and number(z[2], 0.15, 1.85),
            "样点号必须存在且互异，半径4至150米，丰度0.15至1.85",
        )
        selected[z[0]] = samples[z[0] - 1][1:3] + z[1:]
    abundance = [r[3] for r in selected.values()]
    require(
        len(zones) < 2 or max(abundance) - min(abundance) >= 0.349999,
        "不同位置的丰度差至少0.35，请保留疏密对比",
    )
    return dict(
        data, centers=list(selected.values()), version=VERSION, profile="Stand-3"
    )


def design(run, propose, parent, text, area, detail, samples):
    farm = area["use"] in FARMS
    if (
        not samples
        or area["use"] == "sand"
        or (farm and not orchard(area["use"], detail))
    ):
        return
    t = run.part(
        parent, next(iter(parent.scope)), "habitat", area["name"] + " · 坡面群落与视线"
    )
    treeless = not farm and (area["use"] == "rock" or detail.get("trees") == "none")
    guide = GUIDE
    if farm:
        guide = GUIDE.replace('{"zones":', '{"run":4,"zones":') + FARM
    if treeless:
        guide += " 本区无乔木，请忽略 heightM、spread、layers，三个字段会被统一为无效占位值。"
    obj = propose(
        run,
        "E",
        "delegate",
        guide,
        dict(intent=text, area=area, vegetation=detail, samples=samples),
        lambda d: check(d, samples, farm, treeless=treeless),
        t,
        alternative=lambda _: None,
    )
    if not obj:
        run.warnings.append(area["name"] + " · 群落分布未通过，沿用原区域设计")
    run.log("habitat_design", task=t.id, area=area["name"], samples=samples, result=obj)
    run.deliver(t, t.brief(), {next(iter(t.scope)): digest(canonical(obj))}, uid())
    return obj


def orchard(use, detail):
    return (
        use in ("orchard", "crop")
        and detail.get("habit", "tree" if use == "orchard" else "row") == "tree"
    )


def value(plan, x, y):
    # Unit prior decays to the most local design at a named focus.
    total = weight = 0.12
    for u, v, r, q in plan["centers"]:
        d = ((x - u) ** 2 + (y - v) ** 2) / (r * r)
        a = 1 / (0.065 + d + d * d * 1.7)
        total += q * a
        weight += a
    return total / weight


def palette(plan):
    if plan["season"] == "autumn":
        return ("umber_leaf", "russet_leaf", "hay", "honey")
    return {
        "deep": ("pine", "cypress", "leaf", "moss"),
        "cool": ("cypress", "needle", "moss", "willow"),
        "warm": ("leaf", "moss", "willow", "lime"),
    }[plan["hue"]]


def whorl(mesh, color, rng, x, y, z, r, depth, phase, n):
    """Closed, asymmetric crown with drooping lobe tips and a lifted centre."""
    verts = [(x, y, z - 0.13 * depth), (x + 0.04 * r, y + 0.03 * r, z + depth)]
    for i in range(n):
        angle = phase + (i + rng.uniform(-0.21, 0.21)) * math.tau / n
        width = r * (rng.uniform(0.82, 1.15) if i % 2 else rng.uniform(0.47, 0.82))
        verts.append(
            (
                x + width * math.cos(angle),
                y + width * math.sin(angle),
                z + depth * rng.uniform(-0.18, 0.07),
            )
        )
    mesh.add(
        color,
        verts,
        [
            (p, a, b)
            for i in range(n)
            for p, a, b in ((0, 2 + (i + 1) % n, 2 + i), (1, 2 + i, 2 + (i + 1) % n))
        ],
    )


def tree(mesh, rng, base, h, species, plan, *, fruit=False, close=False):
    x, y, z = base
    pine = species == "pine" or species == "mixed" and rng.random() < 0.47
    r = h * plan["spread"] * 0.5
    if fruit and plan.get("profile") == "Stand-3":
        r = min(0.47 * h, r * 1.19)
    phase = rng.random() * math.tau
    colors = palette(plan)
    if pine and plan["season"] == "autumn":
        colors = ("pine", "cypress", "needle", "moss")
    bark = rng.choice(("bark", "walnut", "bark"))
    dx, dy = r * rng.uniform(-0.25, 0.25), r * rng.uniform(-0.25, 0.25)
    mesh.rod(
        bark,
        (x, y, z - 0.035),
        (x + dx * 0.78, y + dy * 0.78, z + 0.78 * h),
        h * (0.024 if fruit else 0.016),
        5,
        0.007 * h,
    )
    if pine:
        count = plan["layers"] + (1 if close else 0)
        first = rng.uniform(0.17, 0.39)
        for i in range(count):
            f = i / count
            level = first + f * (1 - first)
            width = r * (1 - 0.8 * f) * rng.uniform(0.83, 1.14)
            whorl(
                mesh,
                colors[min(3, int(2.8 * f + rng.uniform(0, 1.2)))],
                rng,
                x + level * dx,
                y + level * dy,
                z + h * level,
                width,
                h * (1 - first) * min(1 - f, 2.1 / count),
                phase + i * 2.4,
                14 if close else 10,
            )
        return count
    count = plan["layers"] if close else min(plan["layers"], 3 if fruit else 4)
    for i in range(count):
        tier = i / (count - 1)
        angle = phase + 2.4 * i
        sx, sy = math.cos(angle), math.sin(angle)
        length = r * (0.66 - 0.46 * tier) * rng.uniform(0.85, 1.2)
        u = x + dx * 0.7 + sx * length
        v = y + dy * 0.7 + sy * length
        w = z + h * (0.51 + 0.29 * tier + rng.uniform(-0.05, 0.05))
        size = r * rng.uniform(0.53, 0.8)
        f = 0.29 + 0.24 * tier
        offset = (
            0.78 * (h * f + 0.035) / (0.78 * h + 0.035)
            if plan.get("profile") in ("Stand-2", "Stand-3")
            else 0.35
        )
        mesh.rod(
            bark,
            (x + dx * offset, y + dy * offset, z + h * f),
            (u, v, w),
            0.014 * h,
            4,
            0.005 * h,
        )
        col = colors[min(3, int(tier * 2) + rng.randrange(2))]
        if plan["season"] == "blossom" and rng.random() < 0.6:
            col = rng.choice(("blush", "ivory", "blush"))
        mesh.ball(
            col,
            (u, v, w),
            (size, size * 0.89, min(0.245 * h, size * 1.31)),
            5,
            flat=False,
        )
        if fruit and plan["season"] == "fruit" and i < 2:
            for side in (-1, 1):
                b = angle + side * 0.53
                mesh.ball(
                    rng.choice(("honey", "sun", "lime")),
                    (
                        u + size * 0.91 * math.cos(b),
                        v + size * 0.8 * math.sin(b),
                        w - min(0.09 * h, 0.35 * size),
                    ),
                    [0.026 * h] * 3,
                    4,
                    flat=True,
                )
    return count


def blade(mesh, color, x, y, z, h, a, wide):
    """Tapering folded leaf with a triangular base, anchored at a terrain sample."""
    u, v = math.cos(a), math.sin(a)
    s = 0.045 * h
    f = 0.21 * h if wide else 0.088 * h
    b = z - 0.019
    lean = 0.88 if wide else 0.45
    mesh.add(
        color,
        [
            (x - f * v, y + f * u, b),
            (x - s * u, y - s * v, b),
            (x + f * v, y - f * u, b),
            (x + u * h * lean, y + v * h * lean, b + h),
        ],
        [(0, 2, 1), (0, 1, 3), (1, 2, 3), (2, 0, 3)],
    )


def grass(mesh, rng, base, kind, h):
    x, y, z = base
    phase = rng.random() * math.tau
    shades = {
        "rush": ("cypress", "moss", "willow"),
        "fern": ("leaf", "moss", "lime"),
        "grass": ("olive", "hay", "willow"),
    }[kind]
    for j in range(5):
        a = phase + 2.4 * j
        v = h * rng.uniform(0.55, 1.24)
        blade(
            mesh,
            rng.choice(shades),
            x + 0.1 * h * math.cos(a),
            y + 0.1 * h * math.sin(a),
            z,
            v,
            a,
            kind == "fern",
        )


def understory(mesh, pts, plan, seed, key, *, trail=False):
    from . import nature_low

    budget = plan.get("_lowBudget")
    if not trail and isinstance(budget, nature_low.Budget):
        start = nature_low.cursor(mesh)
        count = _understory(
            mesh, pts, plan, seed, key, trail, budget.ratios["understory"]
        )
        nature_low.mark(mesh, "understory", start)
        if budget.river_size:
            if not hasattr(mesh, "river_cells"):
                mesh.river_cells = {}
            mesh.river_cells[key] = pts, nature_low.cursor(mesh)
        else:
            mesh.cover_start = nature_low.cursor(mesh)
        return count
    return _understory(mesh, pts, plan, seed, key, trail, 1)


def _understory(mesh, pts, plan, seed, key, trail, multiplier):
    from .terraced_land import sampler
    from .watershed import patch_point, surface

    if plan["understory"] == "none":
        return 0
    rng = random.Random(f"{seed}:under:{key}")
    x, y, _ = pts[4]
    abundance = value(plan, x, y) * multiplier
    width = math.dist(pts[3][:2], pts[5][:2])
    depth = math.dist(pts[1][:2], pts[7][:2])
    if min(width, depth) < 3:
        return 0
    at = sampler(pts)
    pad_u, pad_v = min(0.22, 0.92 / width), min(0.22, 0.92 / depth)
    count = 0
    for _ in range(round((5 if trail else 2) * abundance)):
        u, v = rng.uniform(0.12, 0.88), rng.uniform(0.12, 0.88)
        if trail:
            u = 0.5 + rng.choice((-1, 1)) * rng.uniform(pad_u + 0.04, 0.405)
            v = 0.5 + rng.choice((-1, 1)) * rng.uniform(pad_v + 0.04, 0.405)
        for _ in range(6 if trail else 4):
            a = u + rng.uniform(-0.073, 0.073)
            b = v + rng.uniform(-0.073, 0.073)
            if trail:
                if abs(a - 0.5) < pad_u + 0.02 or abs(b - 0.5) < pad_v + 0.02:
                    continue
                pt = patch_point(at, a, b, pad_u, pad_v)
            else:
                pt = surface(pts, a, b)
            grass(mesh, rng, pt, plan["understory"], rng.uniform(0.19, 0.55))
            count += 1
    if trail and plan.get("profile") in ("Stand-2", "Stand-3"):
        for side in (-1, 1):
            for end in (-1, 1):
                for k in range(2):
                    for _ in range(3):
                        a = rng.uniform(0.025, 0.055)
                        b = rng.uniform(0.07, 0.23)
                        if k:
                            a, b = b, a
                        pt = patch_point(
                            at,
                            0.5 + side * (pad_u + a),
                            0.5 + end * (pad_v + b),
                            pad_u,
                            pad_v,
                        )
                        grass(
                            mesh, rng, pt, plan["understory"], rng.uniform(0.28, 0.62)
                        )
                        count += 1
    return count


def ground(use, base, q):
    if use == "forest":
        return "grove_floor" if q > 1.13 else "fern_floor" if q > 0.79 else "olive"
    if use in ("meadow", "park"):
        return "turf" if q > 1.11 else "grass" if q > 0.73 else "sward"
    return base


def stand(mesh, pts, t, seed, key, plant, plan, q, use, n, max_height):
    from . import nature_low
    from .nature_space import register, trace
    from .watershed import surface

    extra = {}
    budget = plan.get("_lowBudget")
    if isinstance(budget, nature_low.Budget) and not budget.river_size:
        if budget.ratios["cover"] != 1:
            extra[budget.cover + "Clumps"] = nature_low.cover(
                mesh, budget, pts, seed, key, q, n
            )
        nature_low.mark(mesh, "cover", mesh.cover_start)
    tracked = plan.get("profile") == "Stand-3" and t["trees"] in (
        "pine",
        "broad",
        "mixed",
    )
    if tracked:
        register(mesh, key, pts, n)
    rng = random.Random(f"{seed}:stand:{key}")
    width = math.dist(pts[3][:2], pts[5][:2])
    depth = math.dist(pts[1][:2], pts[7][:2])
    expected = (
        (min(12, 1440 / n**2, width * depth / 31) if use == "forest" else 1)
        * t["density"]
        * q
    )
    wanted = math.floor(expected + rng.random())
    juveniles = trees = rocks = limbs = 0
    accepted = []
    for _ in range(wanted * 3):
        if trees == wanted:
            break
        u, v = rng.uniform(0.09, 0.91), rng.uniform(0.09, 0.91)
        xyz = surface(pts, u, v)
        x, y, z = xyz
        small = rng.random() < 0.22
        scale = rng.uniform(0.35, 0.61) if small else rng.uniform(0.76, 1.19)
        h = min(max_height - z - 0.2, plan["heightM"] * scale * (0.75 + 0.25 * q))
        if h < 0.5 or any(
            math.dist((x, y), a) < 0.18 * (r + h) * plan["spread"] for a, r in accepted
        ):
            continue
        accepted.append(((x, y), h))
        crown = (
            random.Random(f"{seed}:tree:{key}:{trees}")
            if plan.get("profile") == "Stand-3"
            else rng
        )
        if t["trees"] == "palm":
            plant(mesh, crown, x, y, z, h, "palm")
        else:
            if tracked:
                start = {color: len(rows) for color, rows in mesh.blocks.items()}
            limbs += tree(mesh, crown, xyz, h, t["trees"], plan)
            if tracked:
                trace(mesh, key, trees, xyz, h, plan["spread"], start)
        trees += 1
        juveniles += int(small)
    if plan.get("profile") == "Stand-3":
        rng = random.Random(f"{seed}:stones:{key}")
    if rng.random() < t["rocks"]:
        x, y, z = surface(pts, rng.uniform(0.16, 0.84), rng.uniform(0.13, 0.87))
        r = min(3, width * 0.19, depth * 0.19) * rng.uniform(0.35, 1)
        mesh.ball(
            rng.choice(["slate", "stone", "gray"]),
            (x, y, z + r * 0.22),
            [r, r * 0.72, min(z + r * 0.18, r * 0.71)],
            6,
            flat=True,
        )
        rocks += 1
    return dict(extra, trees=trees, saplings=juveniles, rocks=rocks, crownGroups=limbs)


def verge(mesh, pts, t, seed, key, plant, plan, q):
    from . import watershed
    from .nature_space import trace

    tracked = plan.get("profile") == "Stand-3"
    if tracked:
        if not hasattr(mesh, "trail_stations"):
            mesh.trail_stations = {}
            mesh.verge_trees = {}
        mesh.trail_stations[key] = pts
    limbs = index = 0

    def overstory(m, rng, x, y, z, height, species, fallback):
        nonlocal limbs, index
        if species == "palm":
            return fallback(m, rng, x, y, z, height, species)
        h = min(height * 1.36, plan["heightM"] * rng.uniform(0.69, 1.2))
        if tracked:
            start = {color: len(rows) for color, rows in m.blocks.items()}
        limbs += tree(m, rng, (x, y, z), h, species, plan, close=True)
        if tracked:
            trace(m, key, index, (x, y, z), h, plan["spread"], start, verge=True)
            index += 1

    stats = watershed.understory(
        mesh,
        pts,
        dict(t, density=min(1, q * t["density"])),
        seed,
        key,
        plant,
        overstory=overstory,
    )
    stats["understoryClumps"] = understory(mesh, pts, plan, seed, key, trail=True)
    stats["crownGroups"] = limbs
    return stats


EDIT = """已实测本区。除 use、detail、problem 外允许增加顶层 growth 对象，仅写需要调整的群落参数，未改参数留空不传。不得更改已有样点坐标。允许 heightM 2至20米（果园1.8至7），spread 冠径比0.22至0.86，layers 整数3至6，understory 取 grass、rush、fern、none，hue 取 cool、warm、deep，season 取 green、blossom、fruit、autumn。果园另可改 run 2至8的整数。若要更改局部疏密，可在 growth 里写 zones，按现有顺序完整保留各样点号，只改半径4至150米和丰度0.15至1.85，最大最小丰度差至少0.35。改用途时不传 growth。伴生层已经有蕨类 fern、草或灯心草时无需给 detail 添加 cover。未要求变动灌木或花草时，保留原来的 cover，原本没有则省略。省略 cover 和 irrigation 会保留原值。只有要求取消时才写 cover=none 或 irrigation=false。"""


def revise(current, after, changes):
    prior = current.get("habitat")
    if not prior:
        require(not changes, "旧地表没有群落设计")
        return
    farm = orchard(after["use"], after["detail"])
    if current["use"] != after["use"] or farm != ("run" in prior):
        require(not changes, "变更用地或种植方式时请去掉 growth")
        after.pop("habitat", None)
        return
    # Absence is not a request to clear an existing cover or ditch.
    for field in ("cover", "irrigation"):
        if field in current["detail"] and field not in after["detail"]:
            after["detail"][field] = current["detail"][field]
    # Replanting can reassign tree ordinals. Never carry moves onto a different stand.
    if "relocation" in prior and (
        any(
            current["detail"].get(k) != after["detail"].get(k)
            for k in ("trees", "density", "path")
        )
        or isinstance(changes, dict)
        and any(
            k in changes and changes[k] != prior[k]
            for k in ("zones", "heightM", "spread")
        )
    ):
        prior = after["habitat"] = dict(prior)
        prior.pop("relocation")
    if changes is None:
        return
    allowed = "zones heightM spread layers understory hue season".split()
    if farm:
        allowed.append("run")
    require(
        isinstance(changes, dict) and set(changes).issubset(allowed),
        "growth 只能调整 " + ", ".join(allowed),
    )
    raw = {k: prior[k] for k in allowed}
    raw.update(changes)
    ids = [z[0] for z in prior["zones"]]
    samples = [None] * max(ids)
    for i, center in zip(ids, prior["centers"], strict=True):
        samples[i - 1] = [i, *center[:2]]
    require(
        isinstance(raw["zones"], list)
        and len(raw["zones"]) == len(ids)
        and all(
            isinstance(z, list) and len(z) == 3 and z[0] == i
            for z, i in zip(raw["zones"], ids, strict=True)
        ),
        "zones 按原顺序保留全部样点号",
    )
    result = check(dict(raw, reason=prior["reason"]), samples, farm)
    after["habitat"] = dict(prior, **{k: result[k] for k in [*allowed, "centers"]})
