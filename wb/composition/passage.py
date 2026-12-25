"""Passage-1. Bank ownership and static river transport on Compose-1 strips (ENU, m)."""

import re

import numpy as np

from wb.common import fields, number, require, uid
from wb.parametric.kit import Mesh

VERSION = "Passage-1"
GUIDE = """ 有明确河岸分工或内河渡运时，选 landscape=true，增加 riverService={"axis":"x","ferries":1,"banks":{"原型id":"north"}}。axis 是河流走向，x 东西流对应北岸 north 与南岸 south，y 南北流对应西岸 west 与东岸 east。banks 逐一列出有明确岸别的陆上原型，必须与 region 一致，没有限定时填空对象。同类分两岸时按岸分别列原型。ferries 为横渡线路数0至4，无渡运填0。每线含左右各一座栈台和一艘静态渡船，由跨区代理建造，严禁在 items 重列渡船、渡点或其栈台。渡点不等于桥。传统内河聚落中的 building 可另加 use 字段。若用途匹配且用户没指定特殊分室，优先为双层客店、畜舍和仓房采用以下实建内部，不要用住宅代替。hostelry 两层有廊旅舍，含接待、公共餐桌、炉火、楼梯与多间客房，宽深高至少12×10×8米。byre 通风马牛舍，含宽门、中央通道、隔栏与饲槽，至少10×9×5米。hayloft 干草仓、granary 谷仓，带高处装料口，均至少9×9×6.5米。其余原型、含特殊分室要求、明确不同形制或现代建筑省略 use。"""
SIDES = dict(x=("south", "north"), y=("west", "east"))
FERRY = re.compile(r"渡运|渡点|渡船|轮渡|摆渡|过河船|\bferr(?:y|ies)\b", re.I)


def compatible(plan, item):
    return (
        plan.get("riverService")
        and item["features"] == {"building": 1}
        and item["mount"] == "floor"
    )


def assign(run, p, text, propose):
    """A reviews the executable interior options before any plan is confirmed."""
    from wb.urban import farmstead

    if not p.get("riverService") or "historic" not in (
        (run.intent or {}).get("traits") or {}
    ):
        return p
    candidates = {}
    for row in p["items"]:
        if not compatible(p, row) or row.get("use"):
            continue
        uses = [
            k
            for k, minimum in farmstead.MINIMUM.items()
            if all(a >= b for a, b in zip(row["size"], minimum, strict=True))
        ]
        if uses:
            candidates[row["id"]] = dict(row, available=["standard", *uses])
    if not candidates:
        return p

    def check(r):
        require(
            isinstance(r, dict)
            and r.keys() == candidates.keys()
            and all(v in candidates[k]["available"] for k, v in r.items()),
            "每个 id 必须选择其 available 中的一项",
        )
        return r

    choice = propose(
        run,
        "A",
        "propose",
        '逐栋选择能建成的方案，直接返回 {"原型id":"英文选项"}。每个原型必须从 available 选，不得省略。普通住宅、用户另定特殊分室或与下述功能不符选 standard。传统旅宿优先 hostelry 两层客房门廊接待餐厅，马牛舍优先 byre 分栏饲喂和中央宽门，草料库选 hayloft，谷物仓选 granary，均有装料门。',
        dict(intent=text, buildings=candidates),
        check,
        recovery_title="A · 匹配建筑用途",
        default=("保留通用建筑设计", dict.fromkeys(candidates, "standard")),
    )
    run.log("use_assignment", selected=choice)
    return dict(
        p,
        items=[
            dict(it, use=choice[it["id"]])
            if choice.get(it["id"], "standard") != "standard"
            else it
            for it in p["items"]
        ],
    )


def hall(run, task, k, item, text, propose):
    from wb.urban import farmstead

    limits = farmstead.constraints(item)

    def check(reply):
        require(
            isinstance(reply, dict)
            and reply.get("wall")
            in ("oak", "walnut", "maple", "brick", "clay", "cream", "stone")
            and reply.get("timber") in ("oak", "walnut", "maple", "burr")
            and reply["wall"] != reply["timber"],
            "须选择不同的主体和构架材料",
        )
        recipe = farmstead.design(
            {a: b for a, b in reply.items() if a not in ("wall", "timber")}, item
        )
        return dict(recipe, wall=reply["wall"], timber=reply["timber"])

    r = propose(
        run,
        "E",
        "build",
        farmstead.BRIEF
        + " 另加两个字段，wall 选 oak、walnut、maple、brick、clay、cream、stone，timber 柱与线脚选 oak、walnut、maple、burr。注意材质对比，二者不能相同。",
        dict(intent=text, building=item, limits=limits),
        check,
        task,
        recovery_title="E · " + item["name"],
    )
    mesh, slots = farmstead.build(r).pack("shape_" + k, "compose")
    colors = dict(
        farmstead.palette(r),
        wall=r["wall"],
        trim=r["timber"],
        window="glass",
        pane="midglass",
    )
    form = dict(
        recipe=r,
        levels=2 if r["use"] == "hostelry" else 1,
        mirror=0,
        budget=3000000,
        measuredParts=farmstead.tally(mesh.mesh),
    )
    return dict(
        version=farmstead.VERSION, envelope=form, evidence=dict(tools=[item["use"]])
    ), (mesh, [colors.get(c, c) for c in slots])


def requested(text):
    positive = re.sub(
        r"(?:禁止|不设|不要|没有|无需|取消|无|no |without )(?:任何|设置|修建)?(?:渡运|渡点|渡船|轮渡|摆渡|ferr(?:y|ies))",
        "",
        text,
        flags=re.I,
    )
    return bool(FERRY.search(positive))


def applies(text, intent):
    return bool(
        (intent or {}).get("scope") in ("site", "district")
        and (
            requested(text)
            or re.search(
                r"[东南西北]岸|(?:north|east|south|west)(?:ern)? bank", text, re.I
            )
            or any(a["mode"] == "water" for a in intent.get("links", []))
        )
    )


def brief(p, text):
    service = p.get("riverService")
    if requested(text) and re.search(
        r"河|溪|运河|两岸|两边|river|canal|stream", text, re.I
    ):
        require(
            service and service.get("ferries"),
            "内河渡运应在 riverService 中声明渡线数，不得当作陆地物体",
        )
    if not service:
        return
    for direction, name in zip(
        "东西南北", ("east", "west", "south", "north"), strict=True
    ):
        if direction + "岸" in text:
            require(name in SIDES[service["axis"]], "河道轴与指定岸别矛盾，请核对 axis")
    if service["ferries"]:
        require(
            not any(
                FERRY.search(a["name"]) and "building" not in a["features"]
                for a in p["items"]
            ),
            "渡线已含船和渡点，请检查是否重复列入 items",
        )


def validate(p, specs):
    service = p["riverService"]
    fields(service, "axis ferries banks")
    axis, n, banks = service["axis"], service["ferries"], service["banks"]
    require(
        p.get("landscape")
        and axis in ("x", "y")
        and isinstance(banks, dict)
        and type(n) is int
        and 0 <= n <= 4,
        "riverService 仅支持河道地形，axis 为 x 或 y，ferries 为0至4",
    )
    require(
        all(
            k in specs and side in SIDES[axis] and specs[k]["region"] == side
            for k, side in banks.items()
        ),
        "banks 应对应原型 id、河道方向与 region",
    )
    require(
        all(k in banks for k, a in specs.items() if a["region"] in SIDES[axis]),
        "请在 banks 中包含全部沿河法向分区的原型",
    )
    require(not n or p["size"][int(axis == "x")] >= 30, "场地宽度不足以布置渡点")


def site(p, t):
    if service := p.get("riverService"):
        cross = p["size"][int(t["axis"] == "x")]
        if service["ferries"]:
            require(
                cross * min(t["center"], 100 - t["center"]) / 100 - t["waterM"] / 2
                >= 5.7 + (0.12 * cross if t["reliefM"] else 0),
                "栈台候渡区与边坡重叠，请将河道移向中间或减小河宽",
            )
        require(t["axis"] == service["axis"], "流向与确认的 riverService.axis 不符")
        require(
            t["waterM"] >= (6 if service["ferries"] else 3),
            "须保留河道，有渡运时河宽至少 6 米",
        )


def signed(p, k, low, high):
    service = p.get("riverService")
    if not service or k not in service["banks"]:
        return True
    t = p["terrain"]
    j = int(t["axis"] == "x")
    mid = p["size"][j] * t["center"] / 100
    margin = t["waterM"] / 2 + 1.5 - 1e-6
    return (
        mid - high[j] if service["banks"][k] == SIDES[t["axis"]][0] else low[j] - mid
    ) >= margin


def stations(run, p, text, propose):
    n = p.get("riverService", {}).get("ferries", 0)
    if not n:
        return []
    axis = p["terrain"]["axis"]
    length = p["size"][int(axis == "y")]

    def check(reply):
        fields(reply, "at")
        values = reply["at"]
        require(
            isinstance(values, list)
            and len(values) == n
            and all(number(a, 10, 90) for a in values),
            "每条渡线给一个10至90的纵向百分数",
        )
        used = [(r["at"] * length / 100, r["widthM"] / 2) for r in p["routes"]]
        for a in values:
            y = a * length / 100
            require(
                min(y, length - y) >= 3
                and all(abs(y - b) >= radius + 3.1 for b, radius in used),
                "每侧预留3米候渡区，不能重叠道路或其他渡线",
            )
            used.append((y, 3))
        return sorted(values)

    return propose(
        run,
        "D",
        "propose",
        '依据两岸目的地、已占道路和实际尺寸，选择渡点沿河轴的百分数位置，返回 {"at":[50]}。每条渡线一个，10至90，每侧留3米。',
        dict(intent=text, plan=p),
        check,
        recovery_title="D · 渡运选址",
        default=(
            "沿河等距分配渡点",
            dict(at=[(i + 1) * 100 / (n + 1) for i in range(n)]),
        ),
    )


def reserve(w, p):
    rows = []
    for j, _ in enumerate(p.get("ferryAt", []), 1):
        ids = {}
        for k, label in (("landing", "两岸候渡栈台"), ("ferry", "渡船")):
            key = f"{k}_{j}"
            w.define(key, None)
            ids[k] = w.put(key, [0, 0, 0], "site", kind=k, name=f"{label} {j}")
        rows.append(ids)
    return rows


def design(r):
    fields(r, "deck trim lengthM beamM side shelter")
    require(
        r["deck"] in ("oak", "walnut", "maple")
        and r["trim"] in ("iron", "brass", "copper", "walnut")
        and number(r["lengthM"], 3.2, 8)
        and number(r["beamM"], 1.6, 2.4)
        and r["side"] in ("low", "high")
        and type(r["shelter"]) is bool,
        "请核对船长、船宽、材料和候渡棚开关",
    )
    return r


def models(mid, half, y, r):
    # Across the stream is local X. At each shore the 1.5 m revetment
    # descends from grade 0 to the river bed. Water surface is -0.35 m.
    landing = Mesh()
    boat = Mesh()
    deck, trim = r["deck"], r["trim"]
    beam = r["beamM"]
    bottom = -0.34998
    for side in (-1, 1):

        def b(c, x, t, z, w, d, h, side=side):
            landing.box(c, (mid + side * (half + x), y + t, z), (w, d, h))

        for j in range(16):
            b(deck, -0.72 + (j + 0.5) * 0.2, 0, 0.115, 0.191, 2.86, 0.09)
        for s in (-1, 1):
            t = s * 1.29
            b("walnut", 0.88, t, 0.043, 3.2, 0.13, 0.086)
            for x in (-0.46, 1.13, 2.32):
                z = bottom if x < 0 else -0.15 if x < 1.5 else 0
                b(deck, x, t, (z + 1.06) / 2, 0.125, 0.125, 1.06 - z)
                b(trim, x, t, 1.016, 0.15, 0.15, 0.067)
            for z in (0.56, 0.94):
                b(deck, 1.16, t, z, 2.41, 0.08, 0.078)
        # Two broad steps, waiting pad and a bench beside the access lane.
        b("stone", 2.66, 0, 0.043, 0.36, 2.62, 0.086)
        b("sand", 4.15, 0, 0.012, 2.62, 5.58, 0.024)
        b(deck, 4.10, 1.94, 0.46, 1.96, 0.49, 0.095)
        for s in (-1, 1):
            b("walnut", 4.1 + s * 0.76, 1.94, 0.232, 0.11, 0.39, 0.414)
            b(
                deck,
                4.1 + s * 0.96,
                2.31,
                1.19 if r["shelter"] else 0.53,
                0.115,
                0.115,
                2.34 if r["shelter"] else 1.02,
            )
        b(deck, 4.1, 2.27, 0.82, 2.04, 0.08, 0.24)
        if r["shelter"]:
            for s in (-1, 1):
                b(deck, 4.1 + s * 0.96, 1.31, 1.19, 0.115, 0.115, 2.34)
            for j in range(9):
                b("slate", 4.1 + (j - 4) * 0.27, 1.8, 2.42, 0.265, 1.58, 0.13)
            b(trim, 4.1, 1.31, 2.3, 2.12, 0.09, 0.098)
    length = min(r["lengthM"], 2 * half - 1.98)
    sign = 1 if r["side"] == "high" else -1
    x = mid + sign * (half - 0.89 - length / 2)

    def hull(c, dx, t, z, w, d, h):
        boat.box(c, (x + dx, y + t, bottom + z), (w, d, h))

    hull("walnut", 0, 0, 0.094, length * 0.91, beam * 0.8, 0.188)
    hull(deck, 0, 0, 0.265, length, beam, 0.176)
    for j in range(9):
        hull("oak", 0, (j - 4) * beam / 9, 0.38, length - 0.04, beam / 9 - 0.009, 0.054)
    for s in (-1, 1):
        t = s * (beam / 2 - 0.057)
        hull(deck, 0, t, 0.55, length, 0.114, 0.31)
        for i in (-1, 0, 1):
            hull(trim, length * i * 0.446, t, 0.79, 0.067, 0.068, 0.45)
        hull(deck, 0, t, 1.04, length * 0.92, 0.074, 0.076)
        hull("walnut", 0, t * 0.79, 0.67, length * 0.63, 0.26, 0.08)
        for i in (-1, 1):
            hull("walnut", length * i * 0.24, t * 0.79, 0.55, 0.07, 0.23, 0.29)
    hull(trim, -sign * (length / 2 - 0.05), 0, 0.664, 0.092, beam - 0.16, 0.49)
    # The near lip stops short of the jetty, leaving a small visible joint.
    hull(deck, sign * (length / 2 + 0.038), 0, 0.432, 0.224, beam * 0.6, 0.064)
    return landing, boat, length


def build(run, root, w, p, text, propose, rows):
    from . import landscape

    if not rows:
        return
    scope = [v for row in rows for v in row.values()]
    task = run.delegate(root, "两岸渡运与候渡空间", scope, root.layout)
    style = propose(
        run,
        "E",
        "build",
        '给定河宽和两岸活动，设计静态平底渡船、栈台与等候区。只给 {"deck":"oak","trim":"iron","lengthM":5,"beamM":2,"side":"low","shelter":true}。木材 oak/walnut/maple，金属或嵌条 iron/brass/copper/walnut。船长3.2至8米，受水宽裁短，宽1.6至2.4米。靠岸 side 取 low 西岸或南岸、high 东岸或北岸。shelter 为是否用候渡棚。',
        dict(intent=text, plan=p),
        design,
        task,
        recovery_title="E · 两岸渡运",
        default=(
            "木质候渡台与静态渡船",
            dict(deck="oak", trim="iron", lengthM=5, beamM=2, side="low", shelter=True),
        ),
    )
    _, d, _, mid, half, _, _ = landscape.bands(p)
    changes = {}
    records = []
    for at, ids in zip(p["ferryAt"], rows, strict=True):
        landing, boat, length = models(mid, half, d * at / 100, style)
        for k, m in (("landing", landing), ("ferry", boat)):
            key = w.specs[ids[k]][1]
            pair = w.ready[key] = landscape.pack(p, m, key, w.namespace)
            changes[ids[k]] = pair[0].id
        records.append(dict(ids, at=at, lengthM=length))
    run.deliver(task, task.brief(), changes, uid())
    return dict(version=VERSION, style=style, crossings=records, waterlineM=-0.35)


def verify(cfg, objs, vertices):
    source = cfg["parametric"]
    p = source["plan"]
    service = p["riverService"]
    t = p["terrain"]
    site(p, t)
    for k in service["banks"]:
        for o in objs.values():
            if o["kind"] == "item_" + k:
                v = vertices[o["id"]]
                require(signed(p, k, v.min(0), v.max(0)), f"{k} 位于错误河岸")
    report = source.get("passage") or {}
    rows = report.get("crossings", [])
    require(len(rows) == service["ferries"], "渡线数量不符")
    if not rows:
        return
    cross = int(t["axis"] == "x")
    along = 1 - cross
    water = [vertices[k] for k, o in objs.items() if o["kind"] == "river"]
    require(len(water) == 1, "渡线缺少贯通河道")
    v = water[0]
    a, b = v[:, cross].min(), v[:, cross].max()
    level = v[:, 2].max()
    for kind in ("landing", "ferry"):
        ids = {k for k, o in objs.items() if o["kind"] == kind}
        require(
            len(ids) == len(rows) and ids == {r[kind] for r in rows}, "渡运构件不完整"
        )
    for r in rows:
        y = p["size"][along] * r["at"] / 100
        boat = vertices[r["ferry"]]
        lo, hi = boat.min(0), boat.max(0)
        require(
            a <= lo[cross]
            and hi[cross] <= b
            and abs(lo[2] - level) < 0.001
            and lo[along] < y < hi[along]
            and v[:, along].min() <= lo[along] < hi[along] <= v[:, along].max(),
            "渡船须位于实测水面及指定渡线",
        )
        landing = vertices[r["landing"]]
        gaps = []
        for side in (-1, 1):
            edge = a if side < 0 else b
            part = landing[side * (landing[:, cross] - (a + b) / 2) > 0]
            require(len(part) > 0, "渡线缺少一端")
            x = side * (part[:, cross] - edge)
            require(
                x.min() < 0
                and x.max() > 1.5
                and np.min(part[:, along]) < y < np.max(part[:, along]),
                "两侧栈台均需横跨水陆",
            )
            gaps.append(
                side * (edge - (lo[cross] if side < 0 else hi[cross])) + x.min()
            )
        require(-0.01 <= min(gaps) <= 0.28, "船与靠岸栈台脱开")


def revetment(mesh, p):
    """Small clusters anchored on the dry part of Landscape-1's 1:1.25 apron."""
    from random import Random

    from .landscape import bands

    style = p["terrain"].get("bankCover", "clear")
    if style == "clear":
        return
    _, length, _, mid, half, _, _ = bands(p)
    rng = Random(p["terrain"].get("bankProfile", {}).get("seed", 0))
    reserved = [
        (length * r["at"] / 100, r["widthM"] / 2 + 0.58) for r in p["routes"]
    ] + [(length * at / 100, 3.28) for at in p.get("ferryAt", [])]
    for sign in (-1, 1):
        y = rng.uniform(0.7, 4)
        for _ in range(170):
            if y >= length - 0.55:
                break
            steps = rng.randint(5, 18)
            for j in range(steps):
                yy = y + j * 0.26 + rng.uniform(-0.13, 0.13)
                if yy > length - 0.42 or any(abs(yy - a) < b for a, b in reserved):
                    continue
                u = rng.uniform(1.12, 1.31)
                x = mid + sign * (half + u)
                z = (u - 1.5) * 0.8
                r = rng.uniform(0.095, 0.18)
                mesh.ball(
                    rng.choice(["slate", "gray", "stone", "sand"]),
                    (x, yy, z + 0.026),
                    [r, r * 1.27, r * 0.78],
                    5,
                    flat=True,
                )
                if style == "rush" and rng.random() < 0.59:
                    for _ in range(rng.randint(2, 5)):
                        yy2 = yy + rng.uniform(-0.16, 0.16)
                        h = rng.uniform(0.4, 1.38)
                        mesh.rod(
                            rng.choice(["olive", "grass", "leaf"]),
                            (x, yy2, z - 0.035),
                            (x + sign * rng.uniform(-0.14, 0.11), yy2 + 0.025, z + h),
                            0.042,
                            5,
                            0.009,
                        )
            y += steps * 0.26 + rng.uniform(0.53, 5.4)
