"""Arrival-1. E chooses a threshold and fittings in surveyed public space.

Architecture-1 local ENU metres. Keep the entrance axis and cross passage free.
"""

from math import floor

from . import interiors
from .common import canonical, digest, fields, require, uid

VERSION = "Arrival-1"
ACCENTS = ("teal", "cobalt", "ochre", "wine", "copper", "jade", "slate", "indigo")
FRAMES = ("walnut", "oak", "steel", "bronze", "limestone", "iron", "maple")
KITS = ("bench", "writing", "notice", "plant", "folio")
GUIDE = """你负责本栋首层的进门过程。先看真实分室、时代、人员活动和外观。只设计公共入口与公共厅余量，不能变更分室、外轮廓、房间家具、交通与其他楼层。私人宅院、限制开放的车间、明确朴素不宜设置公共门厅或要求完全留空的建筑仅交 {"omit":true}。公共服务、办公接待、图书阅读、展览等场所请交以下完整方案。
只输出 JSON 对象，字段 portal、screen、frame、accent、span、lites、runner、stations、reason。先比较入口与房间的宽度、高度和使用人群。高厅考虑采光，低厅考虑连续雨檐。阅读和咨询空间重视私密与眩光控制，科技和生产用途考虑金属分格、工业标色和可见的服务流程。与墙面同色会影响辨认。
portal 取 lantern 高侧亮窗门廊、band 水平檐带、timber 梁架深门套。screen 取 fins 竖向遮阳、grid 细格、ribbon 宽窗。span 为连续檐带覆盖正面开间数，1或3或5且不超过现有开间。lites 为每窗分格数，整数2至5。frame 从 frames 选构架色，accent 从 accents 选醒目的导向色。runner 取 border 收边地毯、stripe 导向色带、bare 素地。传统场所不加电子设备，选 timber、木或古铜构架。
stations 为独立委托的物件数组，每项[空位序号,种类,正面朝向]。可用空位 pockets 每行是[序号,中心东米,中心北米]，仅限这些位置，每处至多一个，最多八个。南门位于 x=0，朝向 north/south/east/west 指人所面对的家具正面朝哪边。bench 三人候座，writing 填表台带文具，notice 导视牌，plant 绿植槽，folio 资料取阅架。按活动、采光与相邻功能布置，保持通行，避免一律靠同方向和重复铺满。已有房间接待台不要复造。无空位或确实需要留白时 stations 填 []。不能用门厅补齐分室缺项。reason 用1至160字简述依据。"""


def survey(size, plan, rooms):
    """A vacant half of the front row, with reserved entry and corridor removed."""
    front = [r for r in rooms if r.get("northDoor") and "entrySlots" not in r]
    if len(front) != 1:
        return []
    x0, y0, x1, y1 = front[0]["boundsM"]
    left, _, right, _ = interiors.space(size, plan["stairs"], plan["levels"])
    if x1 <= -0.89:
        left = max(left, 1.34)
    elif x0 >= 0.89:
        right = min(right, -1.34)
    else:
        return []
    right -= 0.13
    left += 0.13
    # Maximum body 2.04 x 0.86 in either orientation, with at least 0.84 m between neighbouring bodies.
    nx = min(4, floor((right - left) / 2.88))
    ny = min(2, floor((y1 - y0) / 3.12))
    return [
        [
            1 + j * nx + i,
            round(left + (right - left) * (i + 0.5) / nx, 4),
            round(y0 + (y1 - y0) * (j + 0.5) / ny, 4),
        ]
        for j in range(ny)
        for i in range(nx)
    ]


def check(r, pockets, traditional, bays):
    if isinstance(r, dict) and set(r) == {"omit"} and r["omit"] is True:
        return {}
    fields(r, "portal screen frame accent span lites runner stations reason")
    require(
        r["portal"] in ("lantern", "band", "timber")
        and r["screen"] in ("fins", "grid", "ribbon"),
        "portal 仅 lantern、band、timber。screen 仅 fins、grid、ribbon",
    )
    require(
        r["frame"] in FRAMES and r["accent"] in ACCENTS,
        "从 frames 和 accents 各选一种颜色，不能交换",
    )
    require(
        not traditional
        or (
            r["portal"] == "timber"
            and r["frame"] in ("oak", "maple", "walnut", "bronze")
        ),
        "传统入口选 timber，frame 用 oak、maple、walnut 或 bronze",
    )
    require(
        type(r["span"]) is int
        and r["span"] in (1, 3, 5)
        and r["span"] <= bays
        and type(r["lites"]) is int
        and 2 <= r["lites"] <= 5,
        "span 为1、3或5且不超过开间，lites 为2至5整数",
    )
    require(
        r["runner"] in ("bare", "border", "stripe"),
        "runner 只选 bare、border 或 stripe",
    )
    require(
        isinstance(r["reason"], str) and 0 < len(r["reason"].strip()) <= 160,
        "reason 应为1至160字",
    )
    require(
        isinstance(r["stations"], list) and len(r["stations"]) <= len(pockets),
        "stations 数量不得超过 pockets，空位不足时少放或填 []",
    )
    used = set()
    for v in r["stations"]:
        require(
            isinstance(v, list)
            and len(v) == 3
            and type(v[0]) is int
            and 1 <= v[0] <= len(pockets)
            and v[0] not in used,
            "用 pockets 中互异的编号，每项三列",
        )
        require(
            v[1] in KITS and v[2] in ("south", "east", "north", "west"),
            "物件选 bench、writing、notice、plant、folio，朝向选 south、east、north、west",
        )
        used.add(v[0])
    return dict(r, version=VERSION, pockets=pockets, traditional=traditional)


def design(run, propose, parent, owner, text, item, p, study, floors, pitch):
    rooms = floors.get("level1", [])
    size = item["size"]
    if (
        not rooms
        or min(size[:2]) < 7
        or pitch < 3
        or (size[0] - 0.52) / p["bays"] < 2
        or not p["windows"]
        or not p["door"]
        or p["bays"] < 3
    ):
        return {}
    kits = {k for r in rooms for k in [r["fixture"], *r.get("suite", [])]}
    if not kits.intersection(
        {
            "reception",
            "checkout",
            "coffeeBar",
            "meeting",
            "archive",
            "reading",
            "lounge",
            "altar",
            "screen",
            "lab",
            "desk",
        }
    ):
        return {}
    task = run.part(parent, owner, "arrival", item["name"] + " · 主入口、导向与等候")
    pockets = survey(size, p, rooms)
    traditional = study.get("technology") == "traditional"

    def fallback(exc):
        run.warnings.append(
            item["name"] + " · 入口设计未通过，保留原开间 · " + str(exc)[:90]
        )
        return {}

    ctx = dict(
        intent=text,
        building=item["name"],
        sizeM=size,
        bays=p["bays"],
        pitchM=round(pitch, 3),
        floor=p["floor"],
        wall=p["wall"],
        technology=study.get("technology"),
        pockets=pockets,
        rooms=[
            dict(
                name=r["name"],
                boundsM=r["boundsM"],
                opening=r.get("opening"),
                kits=[r["fixture"], *r.get("suite", [])],
            )
            for r in rooms
        ],
        frames=FRAMES,
        accents=ACCENTS,
    )
    result = propose(
        run,
        "E",
        "delegate",
        GUIDE,
        ctx,
        lambda v: check(v, pockets, traditional, p["bays"]),
        task,
        alternative=fallback,
    )
    if result:
        result["setbackM"] = (
            0
            if any("entrySlots" in r for r in rooms)
            else round(
                max(
                    0,
                    min(
                        0.54,
                        min(r["boundsM"][1] for r in rooms)
                        + (size[1] - 1.16) / 2
                        - 1.1,
                    ),
                ),
                4,
            )
        )
    if (
        result
        and task.depth < 6
        and len(run.tasks) < 95
        and any("entrySlots" not in a for a in rooms)
    ):
        from . import arrival_route

        arrival_route.design(run, propose, task, text, item, p, result, rooms)
    run.log("arrival_design", task=task.id, input=ctx, result=result)
    run.deliver(
        task, task.brief(), {next(iter(task.scope)): digest(canonical(result))}, uid()
    )
    return result


def recess(c):
    return c.arrival.get("setbackM", 0)


def bay(c, panel, point, span, step, u, door, i):
    """South elevation. v=0 is outer wall, -0.32 the original inner face."""
    r = c.arrival
    wall, frame, accent = c.p["wall"], r["frame"], r["accent"]
    light = "brass" if r["traditional"] else "work_light"
    pitch = c.pitch
    head = min(pitch - 0.57, 2.62 if r["portal"] == "timber" else 2.94)
    header = head + 0.25
    depth = recess(c) if door else 0
    width = min(step * 0.66, 2.8) if door else min(step * 0.74, 3.65)
    sill = 0.16 if door else 0.79
    top = head if door else head - 0.08
    tool = "door" if door else "window"
    c.counts[tool] += 1
    c.tools.add(tool)
    for fraction in (-0.23, 0.23):
        line = u + width * fraction
        z = sill + 0.36 * (top - sill)
        # Avoid testing a mullion in a multi-light opening.
        if not door:
            line = u + (-1 if fraction < 0 else 1) * width * (0.5 - 0.5 / r["lites"])
        c.rays.append(
            [tool, point(line, span + 0.30, z), point(line, span - 0.36 - depth, z)]
        )
    # Separate base slab under the recessed entrance and continuous upper wall.
    if door:
        panel("threshold", frame, u, -0.16, 0.08, step, 0.32, 0.16)
    else:
        panel("wall", wall, u, -0.16, sill / 2, step, 0.32, sill)
        panel("plinth", frame, u, 0.045, 0.21, step - 0.025, 0.09, 0.42)
        panel("sill", frame, u, 0.096, sill - 0.065, width + 0.17, 0.192, 0.13)
    jamb = (step - width) / 2
    for s in (-1, 1):
        x = u + s * (step + width) / 4
        panel(
            "jamb", wall, x, -depth - 0.16, (sill + head) / 2, jamb, 0.32, head - sill
        )
        if door and depth > 0:
            panel(
                "reveal",
                frame,
                u + s * (step / 2 - 0.05),
                -depth / 2,
                (sill + head) / 2,
                0.1,
                depth,
                head - sill,
            )
        if door:
            panel(
                "doorcase",
                frame,
                u + s * (width / 2 + 0.049),
                0.09 - depth,
                (sill + head) / 2,
                0.098,
                0.18,
                head - sill,
            )
            panel(
                "guideLine",
                light,
                u + s * (width / 2 + 0.049),
                0.189 - depth,
                (sill + head) / 2,
                0.028,
                0.018,
                head - sill - 0.12,
            )
            panel(
                "pier",
                accent,
                u + s * (step / 2 - 0.096),
                0.105,
                (sill + head) / 2,
                0.178,
                0.21,
                head - sill,
            )
        elif r["screen"] == "fins":
            panel(
                "fin",
                frame,
                u + s * (width / 2 + 0.077),
                0.118,
                (sill + head) / 2,
                0.082,
                0.236,
                head - sill,
            )
    if not door:
        panel("lintel", frame, u, -0.16, (top + head) / 2, width, 0.32, head - top)
        per = width / r["lites"]
        for k in range(1, r["lites"]):
            panel(
                "mullion",
                frame,
                u - width / 2 + per * k,
                -0.108,
                (top + sill) / 2,
                0.048,
                0.084,
                top - sill,
            )
        for k in range(2 if r["screen"] == "grid" else 1):
            panel(
                "mullion",
                frame,
                u,
                -0.037,
                sill + (0.74 - 0.43 * k) * (top - sill),
                width,
                0.058,
                0.054,
            )
    active = abs(i - c.p["bays"] // 2) <= r["span"] // 2
    ledge = 0.254 if active else 0.075
    panel(
        "canopy",
        frame,
        u,
        (ledge - 0.32 - depth) / 2,
        (head + header) / 2,
        step,
        ledge + 0.32 + depth,
        header - head,
    )
    if active:
        panel(
            "fascia", accent, u, ledge + 0.003, head + 0.15, step - 0.015, 0.006, 0.13
        )
    if door:
        panel(
            "guideLine",
            light,
            u,
            0.065 - depth,
            head - 0.029,
            width - 0.12,
            0.085,
            0.058,
        )
    high = pitch - header
    fan = high >= 0.87 and r["portal"] == "lantern"
    if fan:
        # A real clear opening over the canopy. Side piers take the head.
        cap = min(1.62, high - 0.22)
        for s in (-1, 1):
            panel(
                "jamb",
                wall,
                u + s * (step + width) / 4,
                -0.16,
                header + cap / 2,
                jamb,
                0.32,
                cap,
            )
        for k in range(1, r["lites"]):
            panel(
                "transomBar",
                frame,
                u - width / 2 + width * k / r["lites"],
                -0.12,
                header + cap / 2,
                0.058,
                0.15,
                cap,
            )
        panel("wall", wall, u, -0.16, header + (high + cap) / 2, step, 0.32, high - cap)
        c.counts["fanlights"] += 1
    else:
        panel("wall", wall, u, -0.16, header + high / 2, step, 0.32, high)
        if active:
            n = r["lites"] if r["portal"] == "timber" else 2
            for k in range(n):
                panel(
                    "frieze",
                    frame,
                    u,
                    0.04,
                    header + high * (k + 1) / (n + 1),
                    step - 0.035,
                    0.08,
                    min(0.105, 0.44 * high / n),
                )
    if door:
        c.counts["entryPortal"] += 1


def furnishing(c, kit, x, y, direction, r):
    """The largest envelope, including the seat arms, is 2.04 x 0.86 m."""
    turns = ("south", "east", "north", "west").index(direction)
    frame, accent = r["frame"], r["accent"]
    light = "paper" if r["traditional"] else "opal"

    def block(tool, color, u, v, z, w, d, h):
        for _ in range(turns):
            u, v = -v, u
            w, d = d, w
        c.box(tool, color, x + u, y + v, 0.16 + z + h / 2, w, d, h, 0.009)

    if kit == "bench":
        for s in (-1, 1):
            block("leg", frame, s * 0.77, 0, 0, 0.095, 0.61, 0.33)
            block("foot", frame, s * 0.77, 0, 0.33, 0.17, 0.69, 0.03)
        block("seatSupport", frame, 0, 0, 0.36, 2.04, 0.69, 0.065)
        for i in (-1, 0, 1):
            block("seatPad", accent, i * 0.63, -0.063, 0.425, 0.605, 0.55, 0.105)
            block("seatBack", accent, i * 0.63, 0.279, 0.425, 0.605, 0.115, 0.535)
            block("seatRail", frame, i * 0.63, 0.279, 0.96, 0.605, 0.115, 0.045)
        for s in (-1, 1):
            block("armPanel", frame, s * 0.982, 0, 0.425, 0.068, 0.56, 0.215)
        c.counts["waitingPlaces"] += 3
    if kit == "notice":
        block("noticeBase", frame, 0, 0, 0, 1.27, 0.58, 0.088)
        for s in (-1, 1):
            block("noticePost", frame, s * 0.483, 0, 0.088, 0.058, 0.08, 0.642)
        block("noticeBoard", frame, 0, 0, 0.73, 1.32, 0.11, 1.20)
        block("noticeFace", light, 0, -0.062, 0.8, 1.19, 0.014, 1.06)
        for j in range(4):
            block(
                "indexMark", accent, -0.42, -0.074, 0.93 + j * 0.22, 0.146, 0.01, 0.135
            )
            block(
                "indexMark",
                frame,
                -0.07 + 0.06 * (j % 3),
                -0.074,
                0.963 + j * 0.22,
                0.38 + 0.12 * (j % 3),
                0.01,
                0.039,
            )
        block("noticeCap", accent, 0, 0, 1.93, 1.39, 0.16, 0.072)
    if kit == "writing":
        for s in (-1, 1):
            block("deskEnd", frame, s * 0.77, 0, 0, 0.084, 0.72, 0.96)
        block("deskApron", accent, 0, 0.275, 0.38, 1.456, 0.075, 0.58)
        block("writingTop", "oak", 0, 0, 0.96, 1.82, 0.86, 0.078)
        block("ledge", frame, 0, 0.39, 1.038, 1.82, 0.08, 0.19)
        for s in (-1, 1):
            block("pad", accent, s * 0.4, -0.054, 1.038, 0.59, 0.52, 0.02)
            block("formStack", "paper", s * 0.4, -0.054, 1.058, 0.22, 0.32, 0.026)
            block(
                "pencil", "walnut", s * 0.4 + 0.155, -0.08, 1.058, 0.012, 0.176, 0.012
            )
        block("penPot", frame, 0, 0.18, 1.038, 0.115, 0.11, 0.14)
        for i in (-1, 0, 1):
            block(
                "pencil", "ochre", i * 0.031, 0.18, 1.178, 0.012, 0.012, 0.09 + i * 0.02
            )
    if kit == "folio":
        block("shelfBase", frame, 0, 0, 0, 1.19, 0.52, 0.12)
        block("shelfBack", frame, 0, 0.19, 0.12, 1.06, 0.08, 1.44)
        for s in (-1, 1):
            block("shelfSide", frame, s * 0.566, 0, 0.12, 0.072, 0.48, 1.44)
        for j in range(4):
            z = 0.12 + j * 0.36
            block("shelf", frame, 0, -0.045, z, 1.06, 0.39, 0.04)
            block("shelfLip", accent, 0, -0.21, z + 0.04, 1.06, 0.06, 0.095)
            for k in range(4):
                block(
                    "pamphlet",
                    ("paper", accent, "cream", "burr")[(k + j) % 4],
                    (k - 1.5) * 0.25,
                    0,
                    z + 0.04,
                    0.215,
                    0.23,
                    0.22 + 0.032 * ((k + j) % 3),
                )
    if kit == "plant":
        block("planter", frame, 0, 0, 0, 1.48, 0.67, 0.49)
        block("soil", "walnut", 0, 0, 0.49, 1.36, 0.56, 0.04)
        for i in range(5):
            h = 0.14 + 0.07 * (i % 3)
            block("plantStem", "bark", (i - 2) * 0.269, 0, 0.53, 0.036, 0.036, h)
            block(
                "leafCluster",
                ("pine", "leaf", "willow")[i % 3],
                (i - 2) * 0.269,
                0,
                0.53 + h,
                0.255,
                0.52,
                0.41 + h,
            )


def furnish(c, rooms):
    r = c.arrival
    index = c.index
    root = index.group("level1/foyer", "公共入口", c.layer, "foyer")
    index.room = root
    index.unit = index.group(root + "/route", "门内引导", root, "entryRoute")
    front = -c.y
    w = min(1.42, 0.66 * (2 * c.w / c.p["bays"]) - 0.14)
    start = front + recess(c) + 0.04
    end = (
        min([v["boundsM"][1] for v in rooms if "entrySlots" not in v] + [front + 1.65])
        - 0.12
    )
    if r["runner"] != "bare" and end - start > 0.48:
        mid = (end + start) / 2
        c.box("entryMat", r["frame"], 0, mid, 0.165, w, end - start, 0.01)
        for side in (-1, 1):
            c.box(
                "floorLine",
                r["accent"],
                side * (w / 2 - 0.092),
                mid,
                0.172,
                0.079,
                end - start - 0.06,
                0.004,
            )
        if r["runner"] == "border":
            for s in (-1, 1):
                c.box(
                    "floorLine",
                    r["accent"],
                    0,
                    mid + s * ((end - start) / 2 - 0.079),
                    0.172,
                    w - 0.29,
                    0.067,
                    0.004,
                )
    for j, room in enumerate(rooms):
        if room.get("opening", "door") == "open" or "entrySlots" in room:
            continue
        # Engraved colour codes sit against the passage face of the partition.
        a, b, d, e = room["boundsM"]
        center = (a + d) / 2
        sign = 1 if room.get("northDoor") else -1
        y = e if sign == 1 else b
        gap = 2.4 if room.get("opening") == "wide" else 1.04
        if (d - a - gap) / 2 < 0.61:
            continue
        x = center + gap / 2 + 0.36
        c.box("roomPlate", r["accent"], x, y + sign * 0.023, 1.71, 0.395, 0.046, 0.34)
        for i in range(j + 1):
            c.box(
                "roomCode",
                "ivory",
                x + (i - j / 2) * 0.052,
                y + sign * 0.05,
                1.71,
                0.023,
                0.008,
                0.14,
            )
        c.counts["roomPlates"] += 1
    if r.get("route"):
        from . import arrival_route

        index.unit = index.group(
            root + "/orientation", "访客导向与灯带", root, "orientation"
        )
        arrival_route.passage(c, rooms)
    valid = survey(c.size, c.p, rooms)
    for slot, kit, direction in r["stations"]:
        require(
            1 <= slot <= len(valid) and valid[slot - 1] == r["pockets"][slot - 1],
            "分室变化后门厅空位已失效",
        )
        _, x, y = valid[slot - 1]
        index.unit = index.group(
            f"{root}/station{slot}",
            {
                "writing": "填表台",
                "plant": "绿植槽",
                "notice": "导视牌",
                "bench": "等候座",
                "folio": "资料架",
            }[kit]
            + str(slot),
            root,
            kit,
        )
        furnishing(c, kit, x, y, direction, r)
        c.counts["foyerStations"] += 1
    index.unit = None
    index.room = None


def evidence(c):
    return dict(
        version=VERSION,
        portal=c.arrival["portal"],
        setbackM=round(recess(c), 4),
        stations=c.counts["foyerStations"],
        seats=c.counts["waitingPlaces"],
        roomPlates=c.counts["roomPlates"],
        fanlights=c.counts["fanlights"],
        floorMaps=c.counts["floorMaps"],
        passageLights=c.counts["passageLights"],
        elements=sum(path.startswith("level1/foyer/") for path in c.index.paths),
        limits="静态开口与标记，未模拟门扇、玻璃、客流或实际照度",
    )
