"""ArrivalRoute-1. Ground-floor sight lines and directional furniture. ENU metres."""

import math

from .common import canonical, digest, fields, require, uid
from .roofline import monitor_clearance, suspension

VERSION = "ArrivalRoute-1"
DIRECTIONS = {"north": (0, 1), "south": (0, -1), "west": (-1, 0), "east": (1, 0)}
GUIDE = """你是进门后的导向设计师，使用实建分室和上一位设计师的摆放 proposal 来检查进门视线。按 intent 选主要对客房间，优先让人看见接待或等候所在，不突出库房。只交 JSON 对象，字段 destination、wall、ceiling、edge、turns、reason。
destination 从 rooms 选一个房间编号整数，wall 从 walls 的编号选合适的墙面作真实楼层示意图。walls 行是[序号,墙中心东米,墙面北米,净宽米,偏离入口方向的角度]，空数组时 wall 填0。优先能在进门时看见的墙面，角度越小越正。ceiling 选 bars 条形吊灯、boxes 方形吊灯、none 不装。传统时代只能用 none。edge 为沿内廊导向的处理，gallery 画框与腰线、timber 木护墙、simple 仅踢脚与色带。考虑主用途、照明、材料和风格，避免给所有房间同样的装饰。
turns 为调整独立物件朝向的数组，可空。proposal 各行含 slot 和目前的 facing、toDoor。toDoor 为朝向入口观察者的方向分量，正数越大越容易从入口看到正面。导视牌 notice 和资料架 folio 尤其应朝来人，turns 的每项为[slot,新正面朝向]，朝向取 north、south、east、west。不能增减或移动家具。reason 用1至160字说明如何让第一次到访者找到目的地。"""


def wall_sites(rooms, eye):
    spans = []
    for room in rooms:
        if (
            room.get("northDoor")
            or "entrySlots" in room
            or room.get("opening") == "open"
        ):
            continue
        a, b, d, _ = room["boundsM"]
        x = (a + d) / 2
        half = 1.2 if room.get("opening") == "wide" else 0.52
        for lo, hi in [(a + 0.09, x - half - 0.16), (x + half + 0.62, d - 0.09)]:
            width = min(2.16, hi - lo)
            if width < 0.84:
                continue
            center = max(lo + width / 2, min(0, hi - width / 2))
            angle = math.degrees(math.atan2(abs(center), b - eye))
            spans.append(
                [len(spans) + 1, round(center, 5), b, round(width, 5), round(angle, 1)]
            )
    return spans


def orientations(r, eye):
    result = []
    for slot, kind, face in r["stations"]:
        _, x, y = r["pockets"][slot - 1]
        dist = math.hypot(x, y - eye)
        toward = {
            k: round((-x * u + (eye - y) * v) / dist, 2)
            for k, (u, v) in DIRECTIONS.items()
        }
        result.append(
            dict(
                slot=slot,
                kit=kind,
                centerM=[x, y],
                facing=face,
                toDoor=toward[face],
                options=toward,
            )
        )
    return result


def exhibits(rooms):
    slots = []
    for room in rooms:
        if not room.get("northDoor"):
            continue
        a, b, d, e = room["boundsM"]
        if abs((d if d < 0 else a) - (-0.9 if d < 0 else 0.9)) > 0.005:
            continue
        slots.append(
            dict(
                room=room["name"],
                side="west" if d < 0 else "east",
                count=max(1, min(3, int((e - b - 0.18) / 1.61))),
            )
        )
    return slots


def artwork(panels, count):
    require(
        isinstance(panels, list) and len(panels) == count,
        f"panels 需要恰好{count}幅，每幅由6个字符串组成",
    )
    seen = set()
    for k, p in enumerate(panels, 1):
        require(
            isinstance(p, list)
            and len(p) == 6
            and all(
                isinstance(row, str) and len(row) == 6 and set(row) <= set(".abcd")
                for row in p
            ),
            f"第{k}幅需要6行，每行正好6个字符",
        )
        key = "".join(p)
        require(
            "." in key and len(set(key)) >= 3 and key not in seen,
            f"第{k}幅要有留白、两种颜色且不重复",
        )
        seen.add(key)


def check(data, walls, rooms, r):
    fields(data, "destination wall ceiling edge turns reason")
    require(
        type(data["destination"]) is int and 1 <= data["destination"] <= len(rooms),
        "destination 只能是 rooms 的整数编号",
    )
    require(
        type(data["wall"]) is int
        and (1 <= data["wall"] <= len(walls) if walls else data["wall"] == 0),
        "墙面编号必须在 walls 中，没有位置填0",
    )
    require(
        data["edge"] in ("gallery", "timber", "simple")
        and data["ceiling"] in ("bars", "boxes", "none"),
        "edge 选 gallery、timber、simple，ceiling 选 bars、boxes、none",
    )
    require(not r["traditional"] or data["ceiling"] == "none", "传统时代不装电灯")
    require(
        isinstance(data["turns"], list) and len(data["turns"]) <= len(r["stations"]),
        "turns 为数组，只能调整已有物件的朝向",
    )
    require(
        isinstance(data["reason"], str) and 0 < len(data["reason"].strip()) <= 160,
        "reason 交1至160字",
    )
    pool = {v[0] for v in r["stations"]}
    for row in data["turns"]:
        require(
            isinstance(row, list)
            and len(row) == 2
            and type(row[0]) is int
            and row[0] in pool
            and isinstance(row[1], str)
            and row[1] in DIRECTIONS,
            "turns 每行写一个不同的已有 slot 和朝向",
        )
        pool.remove(row[0])
    return dict(
        data,
        version=VERSION,
        wallM=walls[data["wall"] - 1] if walls else None,
        rooms=[v["id"] for v in rooms],
    )


ART = """为走廊设计一组原创镶嵌画。exhibits 给出相邻房间与每侧幅数，按展位次序创作与用途、当地景物或活动有关的不同图形。只交 panels 字段，值为 count 个字符串组成的一维数组。每个字符串为一张6行6列图，行与行用斜杠 / 分隔，每行正好6字符，从左向右，从上到下。每格仅用 0 留白、1 导向色、2 靛灰、3 赤铜、4 鼠尾草绿。每幅都有留白和至少两种非空颜色。单幅格式示意 "000000/001100/011110/002200/002200/000000"。不得照用示意图。"""


def decode_panels(data, count):
    fields(data, "panels")
    raw = data["panels"]
    require(
        isinstance(raw, list)
        and len(raw) == count
        and all(isinstance(s, str) and set(s) <= set("01234/") for s in raw),
        f"需要{count}个字符串，每幅用0到4和斜杠",
    )
    panels = [s.translate(str.maketrans("01234", ".abcd")).split("/") for s in raw]
    artwork(panels, count)
    return panels


def design(run, propose, parent, text, item, p, r, rooms):
    own = next(iter(parent.scope))
    task = run.part(parent, own, "wayfinding", item["name"] + " · 访客视线和抵达")
    eye = -(item["size"][1] - 1.16) / 2 + 0.9
    walls = wall_sites(rooms, eye)
    available = [room for room in rooms if "entrySlots" not in room]
    proposal = orientations(r, eye)
    ctx = dict(
        intent=text,
        building=item["name"],
        portal=r["portal"],
        frame=r["frame"],
        floor=p["floor"],
        traditional=r["traditional"],
        proposal=proposal,
        accent=r["accent"],
        exhibits=exhibits(available),
        walls=walls,
        rooms=[
            [j + 1, room["name"], room["boundsM"]] for j, room in enumerate(available)
        ],
    )
    route = propose(
        run,
        "E",
        "delegate",
        GUIDE,
        ctx,
        lambda row: check(row, walls, available, r),
        task,
        alternative=lambda _: None,
    )
    if route:
        if route["edge"] == "gallery" and ctx["exhibits"]:
            count = sum(a["count"] for a in ctx["exhibits"])
            brief = dict(
                intent=text,
                building=item["name"],
                exhibits=ctx["exhibits"],
                accent=r["accent"],
                count=count,
            )
            panels = propose(
                run,
                "E",
                "delegate",
                ART,
                brief,
                lambda row: decode_panels(row, count),
                task,
                alternative=lambda _: None,
            )
            run.log("arrival_art", task=task.id, input=brief, result=panels)
            if panels:
                route["panels"] = panels
            else:
                route["edge"] = "simple"
                run.warnings.append(item["name"] + " · 展画未通过，保留走道腰线与导览")
        turns = dict(route["turns"])
        r["stations"] = [
            [k, kind, turns.get(k, face)] for k, kind, face in r["stations"]
        ]
        r["route"] = route
    else:
        run.warnings.append(item["name"] + " · 未取得有效的门内导向方案，保留入口布置")
    run.log(
        "arrival_route",
        task=task.id,
        input=ctx,
        result=route,
        actual=orientations(r, eye),
    )
    run.deliver(
        task, task.brief(), {next(iter(task.scope)): digest(canonical(route))}, uid()
    )


def directory(c, route, rooms):
    _, x, y, width, _ = route["wallM"]
    r = c.arrival
    frame, accent = r["frame"], r["accent"]
    c.box("mapFrame", frame, x, y - 0.036, 1.61, width, 0.072, 1.24)
    c.box("mapGround", "linen", x, y - 0.08, 1.61, width - 0.086, 0.016, 1.14)
    c.box("mapHeader", accent, x, y - 0.094, 2.047, width - 0.14, 0.012, 0.157)
    # The marked destination and the route use the same surveyed local axes.
    scale = min((width - 0.18) / c.size[0], 0.79 / c.size[1])
    for j, room in enumerate(rooms, 1):
        a, b, d, e = room["boundsM"]
        c.box(
            "mapRoom",
            accent if j == route["destination"] else frame,
            x + (a + d) * scale / 2,
            y - 0.095,
            1.535 + (b + e) * scale / 2,
            max(0.006, (d - a) * scale * 0.94),
            0.014,
            max(0.006, (e - b) * scale * 0.94),
            0.001,
        )
    c.box("mapEntry", "wine", x, y - 0.11, 1.111, 0.074, 0.02, 0.049)
    c.counts["floorMaps"] += 1


def inlay(c, panel, u, sign, accent):
    colors = {"a": accent, "b": "slate", "c": "copper", "d": "sage"}
    for k, row in enumerate(panel):
        i = 0
        while i < 6:
            end = i + 1
            while end < 6 and row[end] == row[i]:
                end += 1
            if row[i] != ".":
                c.box(
                    "displayInlay",
                    colors[row[i]],
                    sign * 0.785,
                    u - sign * ((i + end) / 2 - 3) * 0.118,
                    1.754 + (2.5 - k) * 0.126,
                    0.010,
                    (end - i) * 0.118 - 0.004,
                    0.122,
                    0.002,
                )
            i = end


def passage(c, rows):
    r = c.arrival
    route = r["route"]
    frame, accent = r["frame"], r["accent"]
    rooms = [a for a in rows if "entrySlots" not in a]
    require([a["id"] for a in rooms] == route["rooms"], "分区变化后须重审门厅导向")
    if route.get("wallM"):
        walls = wall_sites(rooms, -(c.size[1] - 1.16) / 2 + 0.9)
        require(
            route["wallM"] in walls and route["wallM"][0] == route["wall"],
            "导览图墙面已改变",
        )
        directory(c, route, rooms)
    panels = route.get("panels")
    if panels is not None:
        artwork(
            panels,
            sum(slot["count"] for slot in exhibits(rooms))
            if route["edge"] == "gallery"
            else 0,
        )
    art = iter(panels or [])
    low = -c.y + 1.65
    high = min((a["boundsM"][1] for a in rooms if not a.get("northDoor")), default=low)
    for room in rooms:
        if not room.get("northDoor"):
            continue
        a, b, d, e = room["boundsM"]
        sign = -1 if d < 0 else 1
        if abs((d if d < 0 else a) - sign * 0.9) > 0.005:
            continue
        y = (b + e) / 2
        length = e - b - 0.18
        for z, h, color in ((0.264, 0.208, frame), (1.045, 0.083, accent)):
            c.box("passageRail", color, sign * 0.829, y, z, 0.042, length, h)
        if route["edge"] == "timber":
            n = max(2, min(20, int(length / 0.34)))
            for i in range(n):
                c.box(
                    "dado",
                    frame,
                    sign * 0.838,
                    y + ((i + 0.5) / n - 0.5) * length,
                    0.685,
                    0.024,
                    length / n - 0.018,
                    0.632,
                )
        if route["edge"] == "gallery":
            n = max(1, min(3 if panels is not None else 6, int(length / 1.61)))
            for i in range(n):
                u = y + ((i + 0.5) / n - 0.5) * length
                c.box(
                    "displayFrame", frame, sign * 0.827, u, 1.754, 0.046, 0.862, 0.934
                )
                c.box(
                    "displayGround",
                    "ivory",
                    sign * 0.797,
                    u,
                    1.754,
                    0.014,
                    0.779,
                    0.852,
                )
                if panels is not None:
                    inlay(c, next(art), u, sign, accent)
                    continue
                for j in range(4):
                    h = 0.15 + 0.107 * ((i + j * 3) % 5)
                    c.box(
                        "displayInlay",
                        ("slate", "copper", accent, "sage")[j],
                        sign * 0.785,
                        u + (j - 1.5) * 0.163,
                        1.432 + h / 2,
                        0.010,
                        0.138,
                        h,
                    )
    if high - low > 2.3 and r["runner"] != "bare":
        for side in (-1, 1):
            c.box(
                "routeInlay",
                accent,
                side * 0.562,
                (low + high) / 2,
                0.164,
                0.043,
                high - low - 0.28,
                0.008,
            )
    if route["ceiling"] == "none":
        return
    n = max(1, min(5, round((high - low) / 2.55)))
    extent = max(0, high - low - 1.1)
    for i in range(n):
        y = min(low, high) - 0.52 + extent * (i + 0.5) / n
        if any("entrySlots" in r for r in rows) and y < low:
            continue
        z = min(3.32, c.pitch - 0.25)
        if (
            c.p["roof"] == "monitor"
            and c.p["levels"] == 1
            and abs(abs(y) - c.size[1] * 0.29) < 0.055
        ):
            continue
        top = c.pitch + monitor_clearance(c, c.pitch, 0.24, abs(y) + 0.02)
        for sign in (-1, 1):
            if getattr(c, "wings", None) or (
                getattr(c, "public_profile", None) or {}
            ).get("roof"):
                top = c.pitch + suspension(c, c.pitch, sign * 0.184, y, 0.0135, 0.0135)
            c.box(
                "guideRod", frame, sign * 0.184, y, (z + top) / 2, 0.027, 0.027, top - z
            )
        width, depth = (1.32, 0.22) if route["ceiling"] == "bars" else (0.61, 0.55)
        c.box("guideTray", frame, 0, y, z - 0.052, width, depth, 0.104)
        c.box(
            "guideLamp",
            "work_light",
            0,
            y,
            z - 0.129,
            width - 0.066,
            depth - 0.06,
            0.05,
        )
        c.counts["passageLights"] += 1
