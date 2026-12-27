"""OpenLand-1. Regional land allocation and static surfaces in WIR metres, ENU."""

import math
import random
from collections import Counter

from . import contour_farm, land_fittings, planting, shore_land, stand_design, watershed
from .common import canonical, digest, require, uid
from .parametric.kit import COLORS, Mesh, World, rot
from .review import review
from .terraced_land import FARMS, slab, terrace, trail_evidence

ZONES = dict(
    west=(0, 0.5),
    east=(1, 0.5),
    north=(0.5, 1),
    south=(0.5, 0),
    center=(0.5, 0.5),
    free=(0.5, 0.5),
)
USES = "park wild forest meadow crop paddy orchard rock wetland sand yard".split()
FIELDS = """areas 每项严格为 {"name":"短名","use":"用途","zone":"方位","share":0.18}。use 取 park 公园、wild 荒郊、forest 自然林、meadow 草地、crop 行作旱田、paddy 水稻田、orchard 成行园艺植物（包括藤架、果树和灌木）、sand 沙地沙丘、rock 岩地、wetland 湿地。zone 取 west east north south center free。share 为可用地块的面积比例数字。"""
BRIEF = (
    """从原文提取用户明确要求有独立占地的非建筑片区，返回 {"areas":[]}。没有独立空地要求返回空数组。不要推测添加任何区域。忽略零星绿化、未指定背景、建筑、山坡地形、江河道路。已说明材质或植被的成片周边地表也要单列，灌溉设施归入农田。每项额外加 quote 为原文连续证据，最多6项，各占0.02到0.65，总和≤0.8，大面积需求注意比例。"""
    + FIELDS
    + " 城镇还可选 yard 露天作业区、带围栏的独立场地、集散场或广场。生产性空地即使位于树林、山坡或荒郊也归 yard，不能当成 wild 或 forest 长满树木。点名这类独立用地时必须列出，即使其内有附属设施。与建筑邻接或环绕住房的独立农林草地也应单列，不能把整片自然用地和其中的小设施合成一个作业场。"
)
PLAN = (
    """只规划无房屋景观。返回 {"name":"名称","size":[宽,深,高],"form":"地貌","water":"水系","axis":"纵向","areas":[]}。
尺寸为米整数，宽深60到600，高30到200，给山坡和树木留足高度。form 取 valley 谷地、plain 平原、ridge 山脊、hills 丘陵。水系单选 stream 蜿蜒溪流、pond 水塘、none 无。axis 为 x 或 y。列1至6种地表区域，share 各0.02到1，总和约1，溪流另算。按场景需要组合地表，不能凭空增添人工设施。"""
    + FIELDS
)
DETAIL = """只为分到的用地设计其内部，输出 {"trees":"pine/broad/mixed/palm/none 五选一","density":0.6,"rocks":0.15,"path":false,"rows":7}。density 树木密度和 rocks 裸岩密度分别为0到1的数字，rows 为3至12的整数，耕地专用。没有植被时 trees=none。独立乔木果园必须选树种，palm 为棕榈类。path 为步道布尔值，公园、耕地或果园可选，若要求田间道路请在涉及的每块田园填 true。田地和果园可增加 irrigation 布尔值表示明渠，水田始终有灌渠和水面。田间明渠不需要生成外海或大河。"""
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


OWNERSHIP = """独立检查场地边界和用途。只返回 {"buildings":[],"coast":""}。yards 是暂列为露天作业地的候选，逐一核对活动是否依赖有顶棚的建筑、车间或可进入的构筑物。此类必须逐字抄写候选 name 到 buildings，转给建筑设计。只有明确露天、空地、堆放或晾晒的区域保留为用地。不要把区域内的可选配套当成必需建筑。若原文另有明确海岸或大型湖岸要求，coast 摘录相应连续原文。普通河流两岸、捕鱼产业、渡口和桥头方位均不是开阔岸线的证据，无则空串。"""


OWNERSHIP += ' 对每个请求转成建筑的候选，另给依据列表 covers，每项 {"name":"候选名","quote":"只描述该对象的原文","reason":"该对象自身必须有屋盖或可进入室内的理由"}。若只是与建筑并列、邻接、共用场地或属于同一生产流程，不足以转为建筑，留在 limits。场地名称和邻接建筑均不能作为屋盖证据。未转交时 covers 为空数组。'
OWNERSHIP += ' 对每块保留的露天作业地，另加全局字段 limits，格式 [{"name":"原名称","areaM2":目标面积平方米}]，没有则空数组。结合住户数、工作人数和室外活动尺度给出整数 225 至 50000，不得把整片背景地形当成单个活动场。'


def ownership(reply, areas, traits, text, *, verify_cover=False):
    """Resolve overlapping assignments before committing any building list."""
    from .common import fields

    fields(
        reply,
        "buildings coast"
        + (" limits" if isinstance(reply, dict) and "limits" in reply else "")
        + (" covers" if isinstance(reply, dict) and "covers" in reply else ""),
    )
    names = reply["buildings"]
    by_name = {a["name"]: a for a in areas if a["use"] == "yard"}
    coast = reply["coast"]
    require(
        isinstance(names, list)
        and all(isinstance(n, str) and n in by_name for n in names)
        and len(names) == len(set(names)),
        "建筑转交清单只可使用原露天候选名称，不得重复",
    )
    require(
        isinstance(coast, str) and len(coast) <= 64 and coast in text,
        "开阔水岸必须摘录原文，内河不填",
    )
    if verify_cover or "covers" in reply:
        covers = reply.get("covers", [])
        require(
            isinstance(covers, list) and len(covers) == len(names),
            "只对自身必须有屋盖的场地逐项提交 covers 建筑依据，保留露天场地时 buildings 和 covers 均为空",
        )
        pending = set(names)
        for cover in covers:
            fields(cover, "name quote reason")
            name = cover["name"]
            require(
                isinstance(name, str)
                and name in pending
                and isinstance(cover["quote"], str)
                and bool(cover["quote"].strip())
                and cover["quote"] in text
                and (name not in text or name in cover["quote"])
                and isinstance(cover["reason"], str)
                and 4 <= len(cover["reason"].strip()) <= 180,
                "转交建筑需本对象的原话和独立室内依据，不得引用相邻设施",
            )
            pending.remove(name)
    revised = dict(traits)
    if "shore" in traits:
        if coast.strip():
            revised["shore"] = coast
        else:
            revised.pop("shore")
    moved = [
        dict(name=n, zone=by_name[n]["zone"], quote=by_name[n]["quote"]) for n in names
    ]
    limits = {}
    require(isinstance(reply.get("limits", []), list), "活动场地尺度应为列表")
    for row in reply.get("limits", []):
        fields(row, "name areaM2")
        key = row["name"]
        require(
            isinstance(key, str)
            and key in by_name
            and key not in names
            and key not in limits
            and type(row["areaM2"]) is int
            and 225 <= row["areaM2"] <= 50000,
            "请按保留的露天用地原名填写一次活动面积，单位平方米，225至50000",
        )
        limits[key] = row["areaM2"]
    return (
        [
            dict(a, targetM2=limits[a["name"]])
            if a["use"] == "yard" and a["name"] in limits
            else a
            for a in areas
            if a["name"] not in names or a["use"] != "yard"
        ],
        moved,
        revised,
    )


def verify_transfers(moved, landmarks):
    for item in moved:
        require(
            any(
                a["type"] == "building"
                and item["name"] in a["name"]
                and item["zone"] in ("free", a["zone"])
                for a in landmarks
            ),
            f"将有顶场所「{item['name']}」按原名及 {item['zone']} 方位列为 building，不能只铺空地",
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
            and a.get("bank", "none") in ("none", "river", "shore")
            and (text is not None or a.get("bank", "none") == "none")
            and (text is not None or a["use"] != "yard")
            and isinstance(a.get("zone"), str)
            and a["zone"] in ZONES
            and number(a.get("share"), 0.02, 0.65 if text is not None else 1)
            and (
                "targetM2" not in a
                or (
                    a["use"] == "yard"
                    and type(a["targetM2"]) is int
                    and 225 <= a["targetM2"] <= 50000
                )
            ),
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
    if isinstance(r, dict) and set(r) == {"detail"}:
        r = r["detail"]
    if isinstance(r, dict) and r.get("rows") in (None, 0):
        r = dict(r, rows=6)
    require(
        isinstance(r, dict)
        and r.get("trees") in ("pine", "broad", "mixed", "none", "palm")
        and type(r.get("irrigation", False)) is bool
        and number(r.get("density"), 0, 1)
        and number(r.get("rocks"), 0, 1)
        and type(r.get("path")) is bool
        and type(r.get("rows")) is int
        and 3 <= r["rows"] <= 12,
        "返回单层对象，必须有 trees（none、pine、broad、mixed、palm）、density 和 rocks（0到1）、path 布尔值、rows（3到12整数）",
    )
    land_fittings.validate(r)
    return r


def design(run, propose, root, text, areas, site, *, surveyed=None):
    out = []
    for i, a in enumerate(areas):
        task = run.part(root, "world", f"land{i}", "非建筑区域 · " + a["name"])
        detail = propose(
            run,
            "E",
            "build",
            DETAIL
            + (contour_farm.GUIDE if a["use"] in FARMS and "rise" not in site else "")
            + (planting.GUIDE if a["use"] in ("crop", "orchard") else "")
            + land_fittings.COVER
            + (
                " 仅在用户要求通行的目标分区设置 path=true，含林地和草甸。其余区默认 false。各分区可独立生成步道，不保证跨区相连。"
                if "rise" in site
                else ""
            )
            + (
                land_fittings.YARD
                + ' 全部字段放在同一层，不要嵌套。格式 {"trees":"none","density":0,"rocks":0,"path":false,"rows":4,"paving":"sand","equipment":"empty","edge":"open","gate":"none","cover":"none"}。按原话选择围护、开口和地面。'
                if a["use"] == "yard"
                else ""
            ),
            dict(intent=text, site=site, area=a, allAreas=areas),
            check_yard
            if a["use"] == "yard"
            else lambda r, use=a["use"]: contour_farm.validate(
                planting.validate(check_detail(r), use), use
            ),
            task,
            recovery_title="E · " + a["name"],
        )
        if isinstance(site, dict) and "trailAreas" in site and a["use"] not in FARMS:
            detail = dict(detail, path=a["name"] in site["trailAreas"])
        area = dict(a, detail=detail)
        area.pop("habitat", None)
        if surveyed:
            plan = stand_design.design(run, propose, task, text, a, detail, surveyed[i])
            if plan:
                area["habitat"] = plan
        run.deliver(
            task,
            task.brief(),
            {next(iter(task.scope)): digest(canonical(area if surveyed else detail))},
            uid(),
        )
        out.append(area)
    return out


def reserve(lots, size, areas, waters=None):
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

        def distance(j, u=u, v=v, water=(waters or {}).get(a.get("bank"))):
            x, y = lots[j][:2]
            penalty = (x / size[0] - u) ** 2 + (y / size[1] - v) ** 2
            if water is not None and not water.is_empty:
                import shapely as sh

                penalty += water.distance(sh.Point(x, y)) / 20
            return penalty, j

        left = min(total * a["share"], a.get("targetM2", total))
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
    if trees == "palm":
        for k in range(7):
            a = math.tau * k / 7
            dx, dy = math.cos(a) * h, math.sin(a) * h
            tip = 0.72 + 0.08 * (k % 3)
            m.ball(
                "pine" if k % 2 else "leaf",
                (x + dx * 0.155, y + dy * 0.155, z + tip * h),
                [0.195 * h, 0.055 * h, 0.034 * h],
                8,
                angle=rot(a) @ rot((0.72 - tip) * 4, (0, 1, 0)),
                flat=True,
            )
    elif trees == "pine" or (trees == "mixed" and rng.random() < 0.5):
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
    if not wet and planting.specialized(a["detail"]):
        return planting.rows(
            m,
            rng,
            a["detail"],
            lambda u, v: (x + (u - 0.5) * 0.86 * w, y + (v - 0.5) * 0.86 * d, z + 0.07),
            w * 0.86,
            d * 0.86,
            rows,
        )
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
    r = check_detail(r)
    require(
        r.get("paving") in ("grass", "sand", "stone", "clay", "paving")
        and r.get("equipment") in ("empty", "rack", "stack", "heap", "table"),
        "请在顶层填写 paving=grass/sand/stone/clay/paving，equipment=empty/rack/stack/heap/table，不要用其他设备代替围护。",
    )
    if r["equipment"] == "heap":
        require(
            r.get("stock") in ("stone", "slate", "rust", "sand", "clay", "ochre"),
            "散装材料 stock 仅可选 stone、slate、rust、sand、clay 或 ochre",
        )
    return r


def stock_bed(stock, paving):
    """Separate low-contrast supplies from the yard without recolouring either."""
    a, b = (bytes.fromhex(COLORS[v]) for v in (stock, paving))
    if math.dist(a, b) >= 62:
        return None
    return "slate" if sum(a) > 390 else "sand"


def yard(m, t, w, d, rng=None):
    m.box(t["paving"], (0, 0, 0.08), (w, d, 0.16))
    boundary = land_fittings.enclosure(m, t, w, d)
    kind = t["equipment"]
    if kind == "empty":
        cover = t.get("cover", "none")
        if t["paving"] == "grass" and cover != "none" and rng:
            for _ in range(min(220, int(w * d / 14))):
                x = rng.uniform(1.8 - w / 2, w / 2 - 1.8)
                y = rng.uniform(1.8 - d / 2, d / 2 - 1.8)
                if abs(x) < 2 or abs(y) < 2:
                    continue
                land_fittings.tuft(m, rng, cover, (x, y, 0.16))
                boundary[cover + "Clumps"] = boundary.get(cover + "Clumps", 0) + 1
        return dict(equipment=kind, units=0, **boundary)
    nx = max(1, min(14, int(w / 5)))
    ny = max(1, min(t["rows"], int(d / 3)))
    count = 0
    if kind == "heap" and rng is None:
        rng = random.Random(0)
    for i in range(nx):
        if nx >= 4 and i == nx // 2:
            continue
        x = w * ((i + 0.5) / nx - 0.5)
        for j in range(ny):
            y = d * ((j + 0.5) / ny - 0.5)
            if boundary:
                if abs(x) + 2.0 > w / 2 - 0.8 or abs(y) + 0.8 > d / 2 - 0.8:
                    continue
                if abs(x if t["gate"] in ("north", "south") else y) < 3.9:
                    continue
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
            elif kind == "heap":
                if bed := stock_bed(t["stock"], t["paving"]):
                    land_fittings.outline(
                        m,
                        bed,
                        min(4.42, w / nx * 0.93),
                        min(2.08, d / ny * 0.89),
                        rng,
                        0.16,
                        0.188,
                        center=(x, y),
                    )
                land_fittings.heap(m, rng, x, y, t["stock"])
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
    if kind == "heap":
        boundary["stock"] = t["stock"]
        if bed := stock_bed(t["stock"], t["paving"]):
            boundary["stockBed"] = bed
    return dict(equipment=kind, units=count, **boundary)


def sand_drift(m, rng, w, d):
    """A closed, gently rippled patch tapering to the reserved boundary."""
    phase = rng.uniform(0, math.tau)

    def drift(u, v):
        wave = math.sin(14 * u + 2 * math.sin(6 * v) + phase)
        z = 0.12 + min(3.6, min(w, d) * 0.13) * math.sin(math.pi * u) * math.sin(
            math.pi * v
        ) * (0.56 + 0.44 * wave)
        return (u - 0.5) * w, (v - 0.5) * d, z

    slab(
        m,
        "sand",
        drift,
        [i / 24 for i in range(25)],
        [j / 12 for j in range(13)],
        0,
        None,
    )
    return dict(sandAreaM2=round(w * d, 2))


def is_orchard(a):
    habit = a["detail"].get("habit")
    return (
        habit == "tree"
        or a["use"] == "orchard"
        and habit not in ("row", "bush", "cordon", "climber")
    )


def field_crossing(m, stats, w, width, channels, *, orchard=False):
    # Align with the internal row break, spanning the irrigation slots.
    base = 0.12 if orchard else 0
    if channels:
        pitch = w / channels
        cx = 0.13 * pitch if orchard else 0.04 * pitch
        half = min(pitch * 0.05, 0.5) if orchard else pitch * 0.04
        last = -w / 2
        for j in range(channels + 1):
            right = -w / 2 + j * pitch + cx - half if j < channels else w / 2
            if right - last > 0.05:
                m.box(
                    "stone",
                    ((last + right) / 2, 0, (base + 0.18) / 2),
                    (right - last, width, 0.18 - base),
                )
            last = right + 2 * half
        base = 0.18
    m.box(
        "sand" if not channels else "oak",
        (0, 0, (base + 0.25) / 2),
        (w, width, 0.25 - base),
    )
    stats.update(
        dict(
            pathSpanM=round(w, 3),
            pathOffsetM=0,
            pathWidthM=round(width, 3),
            crossedDitches=channels,
        )
    )


def orchard(m, rng, a, w, d):
    detail = a["detail"]
    species = detail["trees"] if detail["trees"] != "none" else "broad"
    nx = min(detail["rows"], max(1, int(w / 4)))
    path = min(2.35, d * 0.16) if detail["path"] else 0
    ny = min(14, max(2 if path else 1, int((d - path) / 4)))
    if path:
        ny -= ny % 2
    dx, dy = w / nx, (d - path) / ny
    h = min(6, dx, dy)
    m.box("sand" if species == "palm" else "olive", (0, 0, 0.06), (w, d, 0.12))
    stats = dict(trees=nx * ny, plantingRows=nx)
    for i in range(nx):
        x = (i + 0.5) * dx - w / 2
        if detail.get("irrigation"):
            m.box(
                "water",
                (x - dx * 0.37, -dy * 0.07, 0.15),
                (min(dx * 0.1, 1), d - 0.14 * dy, 0.06),
            )
        for j in range(ny):
            plant(
                m,
                rng,
                x,
                (j + 0.48) * dy - d / 2 + (path if j >= ny // 2 else 0),
                0.12,
                h * rng.uniform(0.78, 1.02),
                species,
            )
    if detail.get("irrigation"):
        m.box("water", (0, (d - dy * 0.14) / 2, 0.15), (w, dy * 0.14, 0.06))
        stats["channelLengthM"] = round(w + (d - 0.14 * dy) * nx, 3)
    if path:
        field_crossing(
            m, stats, w, path, nx if detail.get("irrigation") else 0, orchard=True
        )
    return stats


def plot(a, seed):
    rng = random.Random(seed)
    m = Mesh()
    t = a["detail"]
    if a["use"] == "yard":
        yard(m, t, 16, 16, rng)
        return m
    if is_orchard(a):
        orchard(m, rng, a, 16, 16)
        return m
    if a["use"] == "sand":
        sand_drift(m, rng, 16, 16)
        return m
    if a["use"] in FARMS:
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


def landscape(p, shape, areas, seed, *, layers=None, trails=True, survey=None):
    from . import land_trails, orchard_rows

    rng = random.Random(seed)
    phase = rng.uniform(0, 6.28)
    w, d, h = p["size"]
    swap = p["axis"] == "x"
    stream = p["water"] == "stream"
    pond = p["water"] == "pond"
    varied = stream and shape.get("watershed") == watershed.VERSION
    river = varied or stream and shape.get("watershed") == watershed.BASE
    banks = shape.get("bankAreas", []) if river else []
    reach = varied and shape.get("groundDetail") in ("Reach-1", "Reach-2", "Reach-3")
    # Freeze allocations against the approved plan across local region edits.
    layout = p.get("areas", areas)
    crops = any(a["use"] in FARMS for a in layout)
    n = 24 if not crops else 14 if river else 12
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
        t = u + (1 - abs(u)) * shift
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
        z = 0.32 + (
            watershed.grade(p, shape, u, v, phase, noise, slope)
            if river
            else h * shape["rise"] * slope
        )
        return x, y, z

    grid = [[point(i, j) for i in range(2 * n + 1)] for j in range(2 * n + 1)]
    m = Mesh()
    counts = Counter()
    path_cells = {}
    merged_edges = set()
    bench_levels = []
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
                cells.append((x / w, y / d, pts, (i, j)))
    # Spatially coherent patches with exact per-region cell quotas.
    if layers is not None and m.blocks:
        layers["water"] = m
    evidence = [dict(name=a["name"], use=a["use"], cells=0) for a in areas]
    remaining = sum(a["share"] for a in layout)
    allocator = rng
    order = sorted(
        range(len(layout)),
        key=lambda i: (
            layout[i]["name"] not in banks,
            reach and layout[i]["zone"] in ("free", "center"),
            reach and layout[i]["use"] not in FARMS,
            varied
            and layout[i]["zone"]
            not in (("north", "south") if swap else ("east", "west")),
            trails and layout[i]["use"] != "wetland",
            layout[i]["use"] not in FARMS,
            layout[i]["zone"] == "free",
            layout[i]["share"],
        ),
    )
    for rank_index, idx in enumerate(order):
        if layers is not None:
            layers[f"land{idx + 1}"] = m = Mesh()
        rng = random.Random(f"{seed}:region:{idx}")
        a = areas[idx]
        t = a["detail"]
        zone = a["zone"]
        u, v = ZONES[zone]
        use = a["use"]

        def rank(row, zone=zone, u=u, v=v, use=layout[idx]["use"]):
            x, y, pts, _ = row
            if trails and use == "wetland":
                slope = max(v[2] for v in pts) - min(v[2] for v in pts)
                return (
                    (pts[4][2] + slope) / h * 2.5
                    + math.hypot(x - u, y - v) * (0.16 if zone == "free" else 0.64)
                    + allocator.uniform(-0.04, 0.04)
                )
            if use in FARMS:
                # Keep low, gently sloping land together, respecting specified zones.
                heights = [pt[2] for pt in pts]
                rugged = (max(heights) - min(heights)) / h
                low = pts[4][2] / h
                return (
                    math.hypot(x - u, y - v) * (0.4 if zone == "free" else 1)
                    + 0.55 * rugged
                    + (0.6 if use == "paddy" else 0.18) * low
                    + allocator.uniform(-0.03, 0.03)
                )
            if zone != "free":
                return math.hypot(x - u, y - v) + allocator.uniform(-0.055, 0.055)
            if use == "rock":
                return -pts[4][2] / h + allocator.uniform(-0.08, 0.08)
            return (
                math.sin(10 * x + 3 * y + phase)
                + math.sin(11 * y - 5 * x)
                + allocator.uniform(-0.7, 0.7)
            )

        if river:

            def river_rank(row, rank=rank, idx=idx):
                return rank(row) + watershed.cost(
                    row, n, layout[idx], swap, layout[idx]["name"] in banks, reach
                )

            cells.sort(key=river_rank)
        else:
            cells.sort(key=rank)
        take = max(1, round(len(cells) * a["share"] / remaining))
        remaining -= a["share"]
        if reach and shape["groundDetail"] == "Reach-3":
            watershed.allocate(
                cells,
                n,
                swap,
                take,
                layout[idx]["zone"],
                [layout[i] for i in order[rank_index + 1 :]],
                remaining,
            )
        elif (
            reach and shape["groundDetail"] == "Reach-2" and rank_index + 1 < len(order)
        ):
            watershed.preserve(
                cells,
                n,
                swap,
                take,
                [layout[i] for i in order[rank_index + 1 :]],
                remaining,
            )
        evidence[idx]["cells"] = len(cells[:take])
        region_stats = Counter()
        if river:
            watershed.focus(evidence[idx], cells[:take], n, swap)
        arms = {}
        if trails and use not in FARMS and t["path"]:
            route_pts = {
                key: watershed.trail_points(pts, key, seed) if varied else pts
                for _, _, pts, key in cells[:take]
            }
            arms, report = land_trails.route(route_pts)
            if reach:
                interior = {
                    k: v for k, v in route_pts.items() if min(k) > 0 and max(k) < n - 1
                }
                if len(interior) >= 4:
                    inner, stats = land_trails.route(interior)
                    if stats.get("trailLengthM", 0) >= 0.43 * report.get(
                        "trailLengthM", 0
                    ) and stats.get("maxTrailGrade", 1) <= max(
                        0.16, report.get("maxTrailGrade", 0)
                    ):
                        arms, report = inner, stats
            region_stats.update(report)
            if river and arms:
                key = max(arms, key=lambda k: len(arms[k]))
                pts = route_pts[key]
                evidence[idx].update(trailViewM=[pts[4], pts[min(arms[key])]])
        if survey is not None:
            survey[idx] = stand_design.survey(cells[:take], arms, n, stream)
            cells = cells[take:]
            continue
        design_plan = (
            a.get("habitat")
            if shape.get("landDesign") in (stand_design.VERSION, "Habitat-1")
            else None
        )
        if design_plan:
            densities = [
                stand_design.value(design_plan, *p0[4][:2])
                for _, _, p0, _ in cells[:take]
            ]
            evidence[idx].update(
                abundanceRange=[round(min(densities), 3), round(max(densities), 3)],
                habitatFoci=len(design_plan["centers"]),
            )
        joined = (
            orchard_rows.allocate(cells[:take], design_plan["run"])
            if shape.get("fieldModel") == "OrchardRows-1"
            and design_plan
            and design_plan.get("run")
            and stand_design.orchard(use, t)
            else {}
        )
        for x, y, pts, key in cells[:take]:
            x, y, z = pts[4]
            abundance = stand_design.value(design_plan, x, y) if design_plan else 1
            if use in FARMS:
                if joined:
                    stats, levels = orchard_rows.build(
                        m, rng, pts, a, plant, joined[key], abundance
                    )
                else:
                    stats, levels = terrace(m, rng, pts, a, plant)
                if t["path"]:
                    path_cells[key] = pts
                    if joined and not joined[key][0]:
                        merged_edges.add(pts[1])
                counts["fields"] += 1
                region_stats.update(stats)
                bench_levels.extend(levels)
                continue
            color = dict(
                forest="olive",
                meadow="grass",
                rock="stone",
                wetland="olive",
                wild="olive",
                sand="sand",
            ).get(use, "grass")
            if design_plan:
                color = stand_design.ground(use, color, abundance)
            if key in arms:
                pts = route_pts[key]
                land_trails.walk(
                    m,
                    color,
                    pts,
                    arms[key],
                    edged=(design_plan or {}).get("profile") in ("Stand-2", "Stand-3"),
                )
                if design_plan:
                    region_stats.update(
                        stand_design.verge(
                            m, pts, t, seed, key, plant, design_plan, abundance
                        )
                    )
                elif varied:
                    region_stats.update(
                        watershed.understory(m, pts, t, seed, key, plant)
                    )
                elif river:
                    trees = watershed.verge(m, pts, t, seed, key, plant)
                    region_stats.update(dict(trees=trees, trailTrees=trees))
                continue
            if (
                trails
                and use == "wetland"
                and rng.random() < (0.28 * abundance if design_plan else 0.44)
            ):
                region_stats.update(land_trails.marsh(m, pts, rng))
                continue
            patch(m, color, pts)
            if design_plan:
                region_stats["understoryClumps"] += stand_design.understory(
                    m, pts, design_plan, seed, key
                )
            if river:
                region_stats.update(watershed.fringe(m, pts, key, n, seed, use, t))
                if use == "rock":
                    if design_plan and abundance > 1.15:
                        region_stats["rocks"] += watershed.ledge(m, rng, pts)
                    region_stats["rocks"] += (
                        watershed.ledge(m, rng, pts)
                        if reach
                        else watershed.rock_face(m, rng, pts)
                    )
                    continue
            step = min(w, d) / n
            scale = min(step, 5, h * 0.06)
            if (
                not trails
                and use == "park"
                and t["path"]
                and abs(x / w - 0.5 - 0.09 * math.sin(7 * y / d)) < 0.55 / n
            ):
                m.beam("sand", pts[1], pts[7], min(2, step * 0.5), 0.12)
                region_stats["pathSegments"] += 1
                continue

            # Sample the actual triangles so dispersed clusters root on slopes.
            def sample(pts=pts, rng=rng):
                i = rng.choice((0, 1, 3, 4))
                corner, edge = i + 4, rng.choice((i + 1, i + 3))
                a, b = rng.random(), rng.random()
                if a + b > 1:
                    a, b = 1 - a, 1 - b
                a, b = 0.08 + 0.76 * a, 0.08 + 0.76 * b
                return tuple(
                    (1 - a - b) * v + a * s + b * t
                    for v, s, t in zip(pts[i], pts[corner], pts[edge])
                )

            cover = t.get("cover", "none")
            if cover != "none":
                # Separate seed keeps the overstory fixed when editing the ground layer.
                low = random.Random(f"{seed}:cover:{idx}:{key}")
                for _ in range(round(abundance * min(6, 1 + int(step / 3)))):
                    anchor = sample(rng=low)
                    margin = min(anchor[0], w - anchor[0], anchor[1], d - anchor[1])
                    if margin < 0.4:
                        continue
                    land_fittings.tuft(
                        m, low, cover, anchor, min(1.4, margin, step * 0.22)
                    )
                    region_stats[cover + "Clumps"] += 1
            if (
                design_plan
                and use != "rock"
                and t["trees"] != "none"
                and t["density"] > 0
            ):
                region_stats.update(
                    stand_design.stand(
                        m, pts, t, seed, key, plant, design_plan, abundance, use, n, h
                    )
                )
                continue
            if t["trees"] != "none" and rng.random() < t["density"] and use != "rock":
                cluster = min(18, max(3, round(w * d / n**2 / 50)))
                for _ in range(
                    rng.randint(max(2, cluster // 2), cluster) if use == "forest" else 1
                ):
                    if varied and use == "forest":
                        watershed.grove(
                            m,
                            rng,
                            *sample(),
                            rng.uniform(1.3, 2.22) * scale,
                            t["trees"],
                            plant,
                        )
                    else:
                        plant(
                            m, rng, *sample(), rng.uniform(1, 2.1) * scale, t["trees"]
                        )
                    region_stats["trees"] += 1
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
                region_stats["rocks"] += 1
        if region_stats:
            if "channelLengthM" in region_stats:
                region_stats["channelLengthM"] = round(
                    region_stats["channelLengthM"], 3
                )
            evidence[idx].update(region_stats)
            counts.update(region_stats)
        cells = cells[take:]
    if bench_levels:
        counts.update(trail_evidence(path_cells, merged_edges))
        counts["terraceReliefM"] = round(max(bench_levels) - min(bench_levels), 3)
    if counts["trailLengthM"]:
        counts["trailLengthM"] = round(counts["trailLengthM"], 3)
        counts["maxTrailGrade"] = max(row.get("maxTrailGrade", 0) for row in evidence)
    if stream:
        counts["streamWanderM"] = round(
            max(row[n][int(swap)] for row in grid)
            - min(row[n][int(swap)] for row in grid),
            3,
        )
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
        PLAN
        + watershed.GUIDE
        + " 主河与湖水只用 water 表达。areas 仅包含陆地区域，不重复列出河湖。步道是区内活动，不要专为一条小路再占一块独立分区。",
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

    def shape_check(row):
        check_shape(row)
        if "trailAreas" in row:
            names = [a["name"] for a in p["areas"] if a["use"] not in FARMS]
            require(
                isinstance(row["trailAreas"], list)
                and all(x in names for x in row["trailAreas"]),
                "步道只能经过已确认的非农用地，使用分区完整名称",
            )
        row = watershed.bind(p, row)
        row.pop("landDesign", None)
        if getattr(getattr(run, "model", None), "habitat_design", False):
            row["landDesign"] = stand_design.VERSION
            row["fieldModel"] = "OrchardRows-1"
        return row

    shape = propose(
        run,
        "B",
        "propose",
        SHAPE
        + (watershed.SHAPE if p["water"] == "stream" else "")
        + " 另加 trailAreas 数组，按本次明确的散步、徒步或园路需求，只填经过的非农地表分区完整名称，严格遵守方位，未要求或禁路时填 []。农田、果园由分区 E 设计田间路，不列入。",
        dict(intent=text, plan=p),
        shape_check,
        recovery_title="B · 起伏与水系",
    )
    seed = run.site_seed
    ref = digest(canonical([p, shape, seed]))
    root = run.delegate(None, "地表与生境分区", ["world"], ref)
    surveyed = None
    if getattr(getattr(run, "model", None), "habitat_design", False):
        surveyed = {}
        samples = [
            dict(a, detail={"path": a["name"] in shape.get("trailAreas", [])})
            for a in p["areas"]
        ]
        landscape(p, shape, samples, seed, survey=surveyed)
    areas = design(run, propose, root, text, p["areas"], shape, surveyed=surveyed)
    from . import design_review

    areas, m, state = design_review.land(run, root, text, p, shape, areas, seed)
    measurements = state["measurements"]
    if shape.get("watershed"):
        for area, r in zip(areas, measurements["regions"], strict=True):
            if (
                area["zone"] in r["sideCells"]
                and r["sideCells"][area["zone"]] < r["cells"]
            ):
                run.warnings.append(
                    r["name"] + " · 部分地格越过主溪，未能全部落在指定一侧"
                )
            if r["name"] in shape.get("bankAreas", []) and not r.get("streamCells"):
                run.warnings.append(r["name"] + " · 预留用地未接触主溪")
            if r.get("maxTrailGrade", 0) > 0.22:
                run.warnings.append(
                    r["name"] + " · 步道中心线存在超过22%的坡段，未验证通行"
                )
    w = World(p["name"], p["size"], "室外 · 非建筑景观")
    w.namespace = "openland"
    w.define("terrain", m)
    floor = w.put(
        "terrain", [0, 0, 0], w.group("site", "地表区域"), name=p["name"], kind="floor"
    )
    scene = w.scene()
    w.specs[floor][0]["geometry"]["landRegions"] = state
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
        limits="静态地表，可选分区调整用途和种植，不支持单株编辑。田间路不保证坡度或跨水连通，沟渠无水力模拟",
    )
    if getattr(run.model, "nature_trials", False):
        from . import review_signals

        review_signals.trail(run, root, w.specs[floor][0], state, src)
    run.deliver(root, root.brief(), {"world": digest(canonical(src))}, uid())
    return scene, True


def blocks(space, p, waters=None):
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
    for idx in sorted(
        range(len(areas)),
        key=lambda i: (
            areas[i].get("bank") not in shore_land.LABELS,
            -areas[i]["share"],
        ),
    ):
        a = areas[idx]
        water = (waters or {}).get(a.get("bank"))
        waterfront = water is not None and not water.is_empty
        u, v = ZONES[a["zone"]]
        goal = min(a["share"] * total, a.get("targetM2", total))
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
        ratios = (span, span * 0.5, span * 2, 1)
        if waterfront:
            ratios += (0.25, 4, 0.16, 6.25)
        for ratio in ratios:
            for scale in (
                1,
                0.92,
                0.84,
                0.76,
                0.66,
                0.55,
                0.45,
                0.36,
                *((0.28, 0.2) if waterfront else ()),
            ):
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
                if waterfront:
                    proposal = shore_land.rank(
                        boxes, water, goal, penalty[order], options
                    )
                    if best is None or proposal[0] > best[0]:
                        best = proposal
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


def district(a, seed, w, d, *, clearance=8):
    """One continuous park path or a common head ditch feeding every field."""
    m = Mesh()
    rng = random.Random(seed)
    t = a["detail"]
    stats = Counter()
    contour_farm.validate(t, a["use"])
    if t.get("uphill", "none") != "none":
        return m, contour_farm.build(m, rng, a, w, d, plant, clearance)
    if a["use"] == "yard":
        return m, yard(m, t, w, d, rng)
    if is_orchard(a):
        return m, orchard(m, rng, a, w, d)
    if a["use"] == "sand":
        return m, sand_drift(m, rng, w, d)
    if a["use"] in FARMS:
        nx = max(1, min(9, int(w / 20)))
        ny = max(1, min(8, int(d / 30)))
        wet = a["use"] == "paddy" or t.get("irrigation", False)
        strip = min(2, d * 0.08) if wet else 0
        if wet:
            m.box("water", (0, (d - strip) / 2, 0.035), (w, strip, 0.07))

        path = min(1.8, d * 0.12) if t["path"] else 0
        if path:
            ny = max(2, ny)
            field_crossing(m, stats, w, path, nx if wet else 0)
        dx, dy = w / nx, (d - strip - path) / ny
        if wet:
            stats["channelLengthM"] = round(w + nx * (d - strip), 2)
        for i in range(nx):
            x = (i + 0.5) * dx - w / 2
            if wet:
                m.box(
                    "water",
                    (x - dx * 0.46, -strip / 2, 0.035),
                    (0.08 * dx, d - strip, 0.07),
                )
            for j in range(ny):
                if path:
                    south = j < ny // 2
                    row = j if south else j - ny // 2
                    dy = ((d - path) / 2 - (0 if south else strip)) / (
                        ny // 2 if south else ny - ny // 2
                    )
                    y = (-d / 2 if south else path / 2) + (row + 0.5) * dy
                else:
                    y = (j + 0.5) * dy - d / 2
                extra = field(
                    m,
                    rng,
                    x + dx * 0.04,
                    y,
                    0,
                    dx * 0.92,
                    dy,
                    a,
                )
                if extra:
                    stats.update(extra)
                stats["fields"] += 1
        if stats["trellisLengthM"]:
            stats["trellisLengthM"] = round(stats["trellisLengthM"], 3)
        return m, dict(stats)
    path = t["path"]
    color = dict(rock="stone", wild="olive", wetland="sage").get(a["use"], "grass")
    ring = None
    if path:
        m.box(color, (0, 0, 0.075), (w, d, 0.15))
    else:
        ring = land_fittings.outline(m, color, w, d, rng)
        stats["surfaceM2"] = round(
            abs(
                sum(
                    a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1])
                )
            )
            / 2,
            2,
        )
    pools = (
        land_fittings.marsh(m, rng, w, d, ring, stats) if a["use"] == "wetland" else []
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
        crosses = (
            ((-0.21 * d, 0.21 * d) if d >= 45 else (0,)) if a["use"] == "park" else ()
        )
        for cy in crosses:
            m.box("sand", (0, cy, 0.18), (w, width, 0.06))
        stats["crossings"] = len(crosses)
        if t["trees"] != "none" and a["use"] == "park":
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
        if ring and not land_fittings.inside(x, y, ring):
            continue
        if any(land_fittings.inside(x, y, pool) for pool in pools):
            continue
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
        elif t.get("cover", "none") != "none":
            land_fittings.tuft(m, rng, t["cover"], (x, y, 0.15), 1.2)
            stats[t["cover"] + "Clumps"] += 1
        else:
            m.ball("lime", (x, y, 0.2), [0.65, 0.54, 0.2], 6, flat=True)
    return m, dict(stats)
