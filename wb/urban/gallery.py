"""Gallery-1. Twin street buildings with upper walkways inside one urban lot."""

from math import floor

from wb.common import fields, require, uid
from wb.tasks import parallel

from .forms import Shapes

VERSION = "Gallery-1"
GUIDE = """你是该分区的立体街坊建筑师 E。只按 assigned 的功能、可用地块和邻区关系决定上层步行联系。地面为商铺与贯通巷道，上方为两座侧楼。按以下字段独立选型，只返回 JSON 对象。
context 为本区非连廊背景建筑的体量语言，tower 采用分区立面方案的逐层开窗、退台和冠部，适合现代高密与高层，wings 采用低层翼楼和坡顶组合，适合老街或低层院落。由分区用途和时代决定。
share 为本区适用地块中采用这种体量的建议百分比，0到35的整数。应优先给有连廊需求的居住或混合区，完全无关的区域取0。deck 是栏板 open、桁架 truss 或有顶 covered。level 表示从第几层跨出，2至6。upper 为住宅阳台 loggia、工业竖肋 fins 或 office 横向窗带。step 表示观察者从正面看哪一侧楼顶退低，left、right、none。bays 为每侧首层门面数1至3。不要臆造跨街或跨水路线。结合本区层数、通勤、遮雨与作业需要定桥高和构造。不要把所有分区做成统一样式。"""


def check(r):
    fields(r, "context share deck level upper step bays")
    require(
        all(
            type(r[k]) is int and lo <= r[k] <= hi
            for k, lo, hi in (("share", 0, 35), ("level", 2, 6), ("bays", 1, 3))
        )
        and r["context"] in ("tower", "wings")
        and r["deck"] in ("open", "truss", "covered")
        and r["upper"] in ("loggia", "fins", "office")
        and r["step"] in ("left", "right", "none"),
        "核对连廊覆盖、起始楼层、上下层构造",
    )
    return r


SITES = """你负责本分区通廊落位与抵达体验。根据各楼实测位置、规模、重点楼与通勤方向选择适合的跨廊位置和采光面。每个样点是一宗地上可拆为双翼的建筑，自身两翼横向连通，不跨相邻街道。plots 为[编号,中心东米,中心北米,可建宽米,深米,高米]。anchors 是[重点建筑名称,东米,北米]。输出 {"priority":[[编号,"ribbon","teal",3]],"reason":"落位与采光理由"}。按优先级给出 quota 个不同的候选，最多6个。第二列为两翼外端候廊的采光方式，ribbon 连续横窗，bay 窄窗加宽窗间墙，slats 深色竖向遮阳。第三列为导引色 teal、ochre、ivory、copper 四选一，最后一列是分格数2至6整数。关注不同朝向视线、分区标识及重复度。reason 只写一个30至90字的中文字符串，总述选择依据，不要分地块列出。"""


def check_sites(row, plots, quota):
    fields(row, "priority reason")
    reason = row["reason"]
    if (
        isinstance(reason, list)
        and len(reason) == quota
        and all(isinstance(t, str) and t.strip() for t in reason)
    ):
        reason = "。".join(reason)
    require(
        isinstance(reason, str) and 0 < len(reason.strip()) <= 600,
        "reason 用一个简短字符串概括落位依据，禁止空字符串、对象或超过600字",
    )
    priority = row["priority"]
    require(
        isinstance(priority, list) and len(priority) == quota,
        f"按优先级选择{quota}个不同地块",
    )
    result = []
    used = set()
    for v in priority:
        require(
            isinstance(v, list)
            and len(v) == 4
            and type(v[0]) is int
            and 1 <= v[0] <= len(plots)
            and v[0] not in used,
            "用不同的 plots 编号，每行四项",
        )
        no, window, accent, bays = v
        require(
            window in ("ribbon", "bay", "slats")
            and accent in ("teal", "ochre", "ivory", "copper")
            and type(bays) is int
            and 2 <= bays <= 6,
            "选择合法采光、导引色及2至6整数分格数",
        )
        used.add(no)
        result.append(
            dict(centerM=plots[no - 1][1:3], window=window, accent=accent, bays=bays)
        )
    return dict(version="GallerySites-1", reason=reason, choices=result)


def preference(r, x, y):
    for j, item in enumerate(r.get("siting", {}).get("choices", [])):
        if item["centerM"] == [x, y]:
            return j, item
    return 100, None


def eligible(w, d, h):
    return w >= 13 and d >= 9 and h >= 10


def design(run, root, ds, lots, styles, program, text, propose, *, buildings=()):
    anchors = [[a["name"], x, y] for _, x, y, _, _, _, a, _ in buildings if a]

    def decide(i):
        task = run.part(
            root, "world", "gallery" + str(i), ds[i]["name"] + " · 分区楼间联系"
        )
        rows = [v[2:4] for v in lots if v[-1] == i]

        def defer(exc):
            run.log("gallery_deferred", district=i, reason=str(exc)[:160])
            return None

        r = propose(
            run,
            "E",
            "propose",
            GUIDE,
            dict(
                intent=text,
                quote=program["gallery"],
                assigned=ds[i],
                facade=styles[i],
                plots=len(rows),
                largestLotsM=sorted(rows, key=lambda x: -x[0] * x[1])[:5],
                neighbors=[d["name"] for d in ds if d != ds[i]],
            ),
            check,
            task,
            alternative=defer,
        )
        if (
            r
            and r["share"]
            and getattr(getattr(run, "model", None), "gallery_design", False)
        ):
            rows = [
                [x, y, w, d, h]
                for k, x, y, w, d, h, a, _ in buildings
                if k == i and not a and eligible(w, d, h)
            ]
            if rows:
                t = run.part(
                    task,
                    next(iter(task.scope)),
                    "siting",
                    ds[i]["name"] + " · 连廊地块与抵达面",
                )
                quota = min(len(rows), 6, max(1, round(r["share"] * len(rows) / 100)))
                rows.sort(key=lambda row: -row[2] * row[3])
                plots = [[j + 1, *row] for j, row in enumerate(rows[:30])]
                result = propose(
                    run,
                    "E",
                    "delegate",
                    SITES,
                    dict(
                        intent=text,
                        assigned=ds[i],
                        scheme=r,
                        plots=plots,
                        anchors=anchors,
                        quota=quota,
                    ),
                    lambda v: check_sites(v, plots, quota),
                    t,
                    alternative=defer,
                )
                run.log(
                    "gallery_sites",
                    task=t.id,
                    district=i,
                    plots=plots,
                    quota=quota,
                    result=result,
                )
                run.deliver(t, t.brief(), {next(iter(t.scope)): result}, uid())
                if result:
                    r = dict(r, siting=result)
                else:
                    run.warnings.append(
                        ds[i]["name"] + " · 连廊落位未通过，按适配面积分配"
                    )
        run.deliver(task, task.brief(), {next(iter(task.scope)): r}, uid())
        return r

    return parallel(decide, range(len(ds)))


def select(buildings, plans, count):
    """Reserve E priorities, then large plots, then distribute through the active districts."""
    choices = {}
    for j, (i, x, y, w, d, h, a, _) in enumerate(buildings):
        r = plans[i]
        if not a and r and r["share"] and eligible(w, d, h):
            choices.setdefault(i, []).append((-preference(r, x, y)[0], w * d, j))
    quotas = {
        i: min(6, max(1, round(plans[i]["share"] * len(rows) / 100)))
        for i, rows in choices.items()
    }
    pool = sorted(
        (rank if count or rank < quotas[i] else 1000, -plans[i]["share"], -area, j)
        for i, rows in choices.items()
        for rank, (_, area, j) in enumerate(sorted(rows, reverse=True))
    )
    return {j for rank, _, _, j in pool[: count or 18] if rank < 1000}


def dimensions(r, w, d, h):
    if w < 11 or d < 7 or h < 9:
        return None
    levels = max(2, min(18, floor(h / 3.3)))
    deck = min(r["level"] - 1, max(1, floor(0.65 * levels)))
    return dict(
        levels=levels,
        deckLevel=deck + 1,
        deckM=round(h * 0.9 * deck / levels, 3),
        clearSpanM=round(w * 0.28, 3),
        widthM=round(min(3.4, d * 0.25), 3),
        portalM=[round(min(3.4, d * 0.25) - 0.35, 3), 2.14],
        landingDepthM=round(w * 0.34 - 0.18, 4),
    )


def mesh(r, w, d, h, dim):
    """Build in metric dimensions, pack in the same unit frame as Urban-1."""
    m = Shapes()
    n = dim["levels"]
    top = h * 0.9
    pitch = top / n
    half = 0.14 * w

    def box(c, x, y, z, a, b, t):
        m.block(c, x / w, y / d, (z + t / 2) / h, a / w, b / d, t / h)

    # The two shop rows flank a through alley, with no full-width solid podium.
    for side in (-1, 1):
        reduced = r["step"] == ("left" if side < 0 else "right")
        floors = max(dim["deckLevel"], round(n * 0.77)) if reduced else n
        height = floors * pitch
        width = w * 0.34
        x = side * (half + width / 2)
        depth = 0.80 * d
        # Keep the transfer floor hollow. Above and below it the background
        # building stays solid. Both lobbies and the deck share the same datum.
        landing = dim["deckM"]
        door, head = dim["portalM"]
        clearance = 2.56
        box("wall", x, 0, 0, width, depth, landing)
        box(
            "wall",
            x,
            0,
            landing + clearance,
            width,
            depth,
            height - landing - clearance,
        )
        sun = dim.get("arrival")
        outside = side * (half + width - 0.09)
        if sun:
            accent = sun["accent"]
            box("wall", outside, 0, landing, 0.18, depth, 1.05)
            box(accent, outside, 0, landing + 1.05, 0.18, depth, 0.075)
            box("wall", outside, 0, landing + 2.32, 0.18, depth, clearance - 2.32)
            for j in range(sun["bays"] + 1):
                gap = (depth - 0.36) / sun["bays"]
                u = (j - sun["bays"] / 2) * gap
                thickness = 0.3 * gap if sun["window"] == "bay" else 0.115
                thickness = min(thickness, depth - 2 * abs(u))
                box("steel", outside, u, landing + 1.125, 0.18, thickness, 1.195)
                if sun["window"] == "slats":
                    box(
                        accent,
                        outside + side * 0.18,
                        u,
                        landing + 1.06,
                        0.18,
                        0.09,
                        1.32,
                    )
            for dy in (-1, 1):
                box(
                    "work_light",
                    x,
                    dy * depth * 0.21,
                    landing + 2.49,
                    width * 0.62,
                    0.15,
                    0.07,
                )
                box(
                    accent,
                    side * (half + 0.195),
                    dy * (door + 0.18) / 2,
                    landing,
                    0.03,
                    0.18,
                    head,
                )
        else:
            box("wall", outside, 0, landing, 0.18, depth, clearance)
        for dy in (-1, 1):
            box(
                "wall",
                side * (half + 0.09),
                dy * (depth + door) / 4,
                landing,
                0.18,
                (depth - door) / 2,
                clearance,
            )
            box(
                "wall",
                x,
                dy * (depth / 2 - 0.09),
                landing,
                width - 0.36,
                0.18,
                clearance,
            )
        box(
            "wall",
            side * (half + 0.09),
            0,
            landing + head,
            0.18,
            door,
            clearance - head,
        )
        # A handrail and a bench mark the waiting area, clear of the portal.
        for dy in (-1, 1):
            box(
                "iron",
                side * (half + width - 0.25),
                dy * depth * 0.30,
                landing + 0.98,
                0.14,
                depth * 0.30,
                0.095,
            )
            for hinge in (-1, 1):
                box(
                    "steel",
                    x + hinge * width * 0.18,
                    dy * (depth * 0.5 - 0.50),
                    landing,
                    0.10,
                    0.42,
                    0.39,
                )
            box(
                "steel",
                x,
                dy * (depth * 0.5 - 0.50),
                landing + 0.39,
                width * 0.47,
                0.51,
                0.10,
            )
        for sign in (-1, 1):
            front = sign * depth / 2
            per = width / r["bays"]
            for j in range(r["bays"]):
                u = x + per * (j + 0.5 - r["bays"] / 2)
                box(
                    "pane",
                    u,
                    front + sign * 0.032,
                    0.12,
                    per * 0.92,
                    0.064,
                    pitch * 0.64,
                )
                box(
                    "shop",
                    u,
                    front + sign * 0.065,
                    0.78 * pitch,
                    per * 0.94,
                    0.13,
                    pitch * 0.13,
                )
                box(
                    "steel",
                    u,
                    front + sign * 0.28,
                    pitch * 0.69,
                    per * 0.97,
                    0.56,
                    0.12,
                )
                box(
                    "trim",
                    u - 0.25 * per,
                    front + sign * 0.11,
                    0.12,
                    0.06,
                    0.09,
                    pitch * 0.63,
                )
            for k in range(1, floors):
                box(
                    "window" if (k + side) % 4 == 0 else "pane",
                    x,
                    front + sign * 0.036,
                    k * pitch + 0.22 * pitch,
                    0.9 * width,
                    0.072,
                    0.56 * pitch,
                )
                if r["upper"] == "loggia":
                    y = sign * (depth / 2 + d * 0.044)
                    box("steel", x, y, k * pitch, width * 0.94, d * 0.088, 0.14)
                    box(
                        "iron",
                        x,
                        sign * (depth / 2 + d * 0.083),
                        k * pitch + 0.14,
                        width * 0.94,
                        0.07,
                        0.85,
                    )
                else:
                    box(
                        "steel",
                        x,
                        front + sign * 0.095,
                        k * pitch,
                        width * 0.96,
                        0.19,
                        0.17,
                    )
            for j in (-1, 0, 1):
                box(
                    "trim",
                    x + j * width * 0.46,
                    front + sign * 0.096,
                    pitch,
                    0.12,
                    0.13,
                    height - pitch,
                )
            if r["upper"] == "fins":
                for k in (-1, 1):
                    box(
                        "steel",
                        x + width * 0.24 * k,
                        front + sign * 0.27,
                        pitch,
                        0.14,
                        0.54,
                        height - pitch,
                    )
        for dy in (-1, 1):
            box(
                "steel",
                side * (half - 0.07),
                dy * (door + 0.12) / 2,
                landing,
                0.14,
                0.12,
                2.14,
            )
        box(
            sun["accent"] if sun else "shop",
            side * (half - 0.07),
            0,
            landing + 2.14,
            0.14,
            door + 0.24,
            0.16,
        )
        for j in range(1, floors):
            for dy in (-1, 1):
                box(
                    "pane",
                    side * (half - 0.035),
                    dy * depth * 0.35,
                    (j + 0.24) * pitch,
                    0.07,
                    depth * 0.20,
                    pitch * 0.48,
                )
            if sun and j + 1 == dim["deckLevel"]:
                continue
            box(
                "pane",
                side * (half + width + 0.035),
                0,
                (j + 0.2) * pitch,
                0.07,
                depth * 0.75,
                pitch * 0.56,
            )
        box("steel", x, 0, height, width + 0.28, depth + 0.2, 0.23)
        box("iron", x, 0, height + 0.23, width * 0.52, depth * 0.55, h * 0.10 - 0.23)
        for dy in (-0.13, 0.13):
            box(
                "stone",
                x,
                dy * depth,
                height + 0.23,
                width * 0.72,
                depth * 0.13,
                h * 0.047,
            )
    z = dim["deckM"]
    walk = dim["widthM"]
    box("steel", 0, 0, z - 0.26, half * 2, walk, 0.26)
    for s in (-1, 1):
        y = s * (walk / 2 - 0.07)
        box("iron", 0, y, z, half * 2, 0.11, 0.72)
        box("sign", 0, y, z + 0.72, half * 2, 0.12, 0.12)
        box("steel", 0, y, z + 1.03, half * 2, 0.1, 0.10)
        posts = max(3, round(2 * half / 1.7))
        tall = r["deck"] != "open"
        for j in range(posts + 1):
            u = (2 * j / posts - 1) * (half - 0.085)
            box("steel", u, y, z + 0.84, 0.12, 0.12, 1.73 if tall else 0.19)
        if r["deck"] == "truss":
            import numpy as np

            from wb.parametric.kit import Mesh

            braces = Mesh()
            for j in range(posts):
                x0 = (2 * j / posts - 1) * (half - 0.085)
                x1 = (2 * (j + 1) / posts - 1) * (half - 0.085)
                braces.beam(
                    "steel",
                    [x0, y, z + (2.52 if j % 2 else 1.12)],
                    [x1, y, z + (1.12 if j % 2 else 2.52)],
                    0.11,
                )
            scale = np.array([w, d, h])
            for vertices, faces, normals in braces.blocks["steel"]:
                normal = normals * scale
                m.blocks["steel"].append(
                    (
                        vertices / scale,
                        faces,
                        normal / np.linalg.norm(normal, axis=1, keepdims=True),
                    )
                )
    if r["deck"] != "open":
        box("steel", 0, 0, z + 2.57, 2 * half, walk, 0.19)
        if dim.get("arrival"):
            for dy in (-1, 1):
                box(
                    "work_light",
                    0,
                    dy * walk * 0.32,
                    z + 2.51,
                    half * 1.78,
                    0.075,
                    0.06,
                )
    return m
