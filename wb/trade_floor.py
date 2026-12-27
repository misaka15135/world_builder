"""TradeFloor-3. Replays TradeFloor-1 and 2. Open shop, local metres, entry at -Y, vertical +Z."""

from collections import Counter

from . import work_surfaces
from .common import fields, require

VERSION = "TradeFloor-3"
PROCESSES = {
    **work_surfaces.PROCESSES,
    "stitch": "缝制，机头、针杆、线轴、压脚、台下踏板与布件",
    "throw": "拉坯，转盘、在制陶坯与修坯工具",
}
STOCK = {
    "cloth": "布料卷和折叠布料",
    "wood": "木条、垫片与短板",
    "paper": "纸张、色卡与画板",
    "clay": "成组陶坯及釉样",
}
KITS = {
    "wash": "现代洗衣滚筒、耗材和折衣台",
    "repair": "现代小电器维修，台钳、钳口、工具板和零件盒，宽裕时配置电路板",
    "parcel": "现代包裹收发用带面单纸箱与四层货架",
}
GUIDE = """先判断本户日常加工对象、工序、年代和实际工具。限单层开放经营，不得抹掉单独分室或空壳要求。选项互斥：
1. 标准服务仅在 serviceKits 的具体实物与业务和时代完全对应时适用。专用工具不可泛用，不能因都是维修或有工作台就选择。回复 {"use":"编号","line":整数,"side":"left","waiting":整数,"pickup":false,"quote":"原文"}。line 取1至maxLine，waiting 取1至maxSeats，pickup 有交接柜为true，可加handoff选front或rear。
2. 制作或手工服务按真实工序组合。回复 {"use":"craft","steps":["工序编号"],"stock":"备料编号","side":"left","screen":false,"quote":"原文"}。steps 由入口至后场按序选择1到maxStations个独立操作台，放不下时优先最有辨识度的核心作业。尽量体现不同环节，保留明确数量。stock 从 supplies 选真实原料。screen 为是否需要供顾客更换衣物或隔挡视线的独立三面围帘，须 canScreen。自带备料架、交接台、等候凳、同材质窗前样品，无电子终端。canFinish 为 true 时可加 finish 决定工作岛，packing 整理打包、display 成品展示、none 保持开敞。按主要工序、客流和交接需求选择。
3. 不符合时只交 {"use":"none"}。后续可独立设计零售选购、对客服务、样品展示和通用操作台。销售成品、选购和试用不是制造业务，禁止凭成品材料推测用户要求在店内生产或维修。若上述专用工具不能准确表达业务，应选 none。
side 按面向室内选择主设备在 left 或 right 墙。quote 必须是本栋 name 或 detail 中说明用途的连续引文，至多96字符。不得把同场其他户需求带入。"""
CHECK = """这是执行前的独立工具审查。只审本户开放营业厅的设备适用性，不能因引文匹配而通过。先辨认用户所指的实际业务与年代，再核对 proposed 中将要建造的实物和操作对象。若用户仅要求店铺销售或展示成品，禁止据成品材质、楼栋推测细节引入用户未提到的原料加工、组装、制造或维修。此时否决并改用通用展售。工具错行、跨时代、把明确的多层或独立房间改成单厅、明显与本业无关的材料或设备，均否决并指出具体冲突。只要求本阶段所选工序真实相容，不要求列全未指定的配套，不审核地块、门窗、布局或其他建筑。返回 {"action":"check","arguments":{"pass":true,"issues":[]}}，失败置 false 并填写原因。"""


def capacity(size):
    w, d, _ = size
    return dict(
        canFinish=w >= 10.4 and d >= 6.4,
        maxStations=min(5, int((d - 1.55) / 2.20)),
        canScreen=w >= 7.8 and d >= 6.5,
        processes=PROCESSES,
        supplies=STOCK,
        serviceKits=KITS,
    )


def validate(r, cap):
    fields(
        r, "use steps stock side screen quote" + (" finish" if "finish" in r else "")
    )
    require(r["use"] == "craft", "工序布局限制作间")
    r.setdefault("finish", "display" if cap["canFinish"] else "none")
    require(
        r["finish"] == "none"
        or (cap["canFinish"] and r["finish"] in ("display", "packing")),
        "工作岛需足够净宽，核对 canFinish 和 finish",
    )
    require(
        r["side"] in ("left", "right")
        and isinstance(r["stock"], str)
        and r["stock"] in STOCK,
        "核对工位方向及备料类型",
    )
    require(
        isinstance(r["steps"], list)
        and 1 <= len(r["steps"]) <= cap["maxStations"]
        and all(isinstance(s, str) and s in PROCESSES for s in r["steps"]),
        "每个工序占一台，按 maxStations 选取有效的工序编号",
    )
    require(
        type(r["screen"]) is bool and (not r["screen"] or cap["canScreen"]),
        "围帘仅用于净宽和后场充足的店铺",
    )
    return dict(r, version=VERSION)


def review(run, row, item, text, f):
    from .composition import street_brief

    if f["use"] == "craft":
        kit = dict(
            stations=[PROCESSES[s] for s in f["steps"]],
            stock=STOCK[f["stock"]],
            screen=f["screen"],
            finish=f["finish"],
        )
    else:
        kit = dict(equipment=KITS[f["use"]], units=f["line"], terminal=f["pickup"])
    response = run.ask(
        "F",
        "check",
        CHECK + street_brief.EQUIPMENT,
        dict(
            intent=text,
            thisLot=street_brief.equipment(row),
            building=item,
            proposed=kit,
        ),
    )
    passed = response["pass"] and not response["issues"]
    run.log(
        "equipment_review",
        lot=row["id"],
        proposed=kit,
        accepted=passed,
        issues=response["issues"][:3],
    )
    require(
        passed,
        "实物与用途冲突，重新按工序选择。不支持则用 none。"
        + " ".join(response["issues"])[:195],
    )


def bench(c, s, x, y, z, process, i, col):
    c.index.item("craftBench")
    box = c.box
    for dx in (-0.39, 0.39):
        for dy in (-0.92, 0.92):
            box("leg", "walnut", x + dx, y + dy, z + 0.42, 0.084, 0.095, 0.84)
    box("table", "oak", x, y, z + 0.895, 1, 2.12, 0.11, 0.02)
    box("stretcher", col, x + s * 0.39, y, z + 0.29, 0.07, 1.745, 0.12)
    for sign in (-1, 1):
        box("drawer", col, x, y + sign * 0.72, z + 0.751, 0.67, 0.36, 0.178)
        box(
            "handle",
            "brass",
            x - s * 0.354,
            y + sign * 0.72,
            z + 0.76,
            0.038,
            0.18,
            0.03,
        )
    if process == "stitch":
        sewing(c, s, x, y, z, col)
    elif process == "throw":
        pottery(c, s, x, y, z, col)
    else:

        def place(tool, color, u, v, h, a, b, t):
            box(tool, color, x + s * v, y - s * u, z + h + t / 2, b, a, t)

        work_surfaces.build(place, process, i)
    # A seat on the aisle side, offset from the foot pedal.
    if process in ("stitch", "paint", "draft", "throw"):
        u = x - s * 0.87
        for a in (-0.14, 0.14):
            for b in (-0.14, 0.14):
                box("leg", "walnut", u + a, y + b, z + 0.242, 0.047, 0.047, 0.484)
        box("stool", col, u, y, z + 0.52, 0.40, 0.40, 0.072, 0.02)


def sewing(c, s, x, y, z, col):
    box = c.box
    box("machineBed", "iron", x, y, z + 0.982, 0.41, 0.83, 0.064, 0.018)
    box("workpiece", "linen", x - s * 0.048, y + s * 0.23, z + 1.024, 0.30, 0.29, 0.02)
    box("column", "iron", x, y - s * 0.29, z + 1.177, 0.18, 0.194, 0.326, 0.035, 0.83)
    box("machineArm", "iron", x, y, z + 1.415, 0.166, 0.808, 0.15, 0.04)
    box("stripe", "brass", x - s * 0.088, y, z + 1.42, 0.01, 0.70, 0.018)
    box("head", "iron", x, y + s * 0.23, z + 1.25, 0.145, 0.16, 0.18, 0.02, 0.9)
    box("needleBar", "steel", x, y + s * 0.23, z + 1.108, 0.022, 0.022, 0.104)
    box("foot", "steel", x - s * 0.023, y + s * 0.23, z + 1.045, 0.082, 0.042, 0.022)
    box("dial", "iron", x, y - s * 0.44, z + 1.393, 0.27, 0.072, 0.27)
    box("dial", "brass", x, y - s * 0.485, z + 1.393, 0.16, 0.018, 0.16)
    box("spindle", "brass", x, y - s * 0.23, z + 1.625, 0.024, 0.024, 0.026)
    box("thread", col, x, y - s * 0.23, z + 1.551, 0.094, 0.094, 0.122)
    box("pedal", "iron", x - s * 0.27, y, z + 0.038, 0.27, 0.35, 0.076)
    for j, tint in enumerate((col, "wine", "linen")):
        box(
            "linen",
            tint,
            x,
            y + s * 0.736,
            z + 0.988 + 0.076 * j,
            0.54,
            0.39,
            0.076,
            0.013,
        )


def ceramic(put, f):
    if f["version"] != VERSION:
        return put

    def rounded(kind, *args):
        tool = {
            "turntable": "wheelPlate",
            "vessel": "potBody",
            "bowl": "glazeCup",
            "neck": "potShoulder",
            "lip": "potLip",
        }.get(kind, kind)
        if kind == "vessel" and len(args) == 9:
            # Preserve the broad shoulder of the old tapered clay stock.
            args = (*args[:4], args[4] * 1.34, args[5] * 1.34, args[6], args[7], 1)
        put(tool, *args)

    return rounded


def pottery(c, s, x, y, z, col):
    box = ceramic(c.box, c.frontage["fitout"])
    box("turntable", "slate", x, y, z + 1, 0.66, 0.66, 0.10, 0.034)
    vessel(box, x, y, z + 1.05, "ochre", 1)
    for i in range(3):
        box(
            "stylus",
            "oak",
            x - s * (0.16 - 0.08 * i),
            y - 0.62,
            z + 0.968,
            0.035,
            0.38,
            0.036,
        )
    for j in range(2):
        box(
            "bowl",
            (col, "linen")[j],
            x + (j - 0.5) * 0.3,
            y + 0.69,
            z + 1.04,
            0.24,
            0.24,
            0.18,
            0.02,
            1.2,
        )


def vessel(box, x, y, z, color, scale):
    for tool, base, h, w, t in (
        ("vessel", 0, 0.24, 0.22, 1.34),
        ("neck", 0.24, 0.12, 0.2948, 0.5),
        ("lip", 0.36, 0.035, 0.17, 1),
    ):
        box(
            tool,
            color,
            x,
            y,
            z + (base + h / 2) * scale,
            w * scale,
            w * scale,
            h * scale,
            0.014,
            t,
        )


def stock(c, x, y, z, kind, col):
    c.index.item("supply")
    box = ceramic(c.box, c.frontage["fitout"]) if kind == "clay" else c.box
    for side in (-1, 1):
        box("leg", "walnut", x, y + side * 0.78, z + 0.97, 0.49, 0.07, 1.94)
    palette = ("wine", "sage", "linen", col, "ochre", "cobalt")
    for j, h in enumerate((0.12, 0.61, 1.1, 1.59)):
        box("shelf", "oak", x, y, z + h - 0.03, 0.50, 1.49, 0.06)
        for i in range(3 + (j % 2)):
            v = y + (i - 1.5) * 0.36
            color = palette[(i + 2 * j) % len(palette)]
            if kind == "clay":
                vessel(box, x, v, z + h, color, 0.77 + 0.10 * (i % 3))
            elif kind == "wood":
                for k in range(1 + (i + j) % 3):
                    box(
                        "stockBar",
                        ("maple", "walnut", "oak")[k],
                        x,
                        v,
                        z + h + 0.052 + 0.104 * k,
                        0.46,
                        0.24,
                        0.104,
                    )
            elif kind == "cloth" and j % 2 == 0:
                for side in (-1, 1):
                    box(
                        "rollerSide",
                        color,
                        x,
                        v + 0.078 * side,
                        z + h + 0.076,
                        0.41,
                        0.15,
                        0.152,
                    )
                    box(
                        "rollerSide",
                        "linen",
                        x,
                        v + 0.078 * side,
                        z + h + 0.228,
                        0.41,
                        0.15,
                        0.152,
                    )
            else:
                for k in range(2 + (i + j) % 3):
                    box(
                        "stockSheet",
                        color if k % 2 else "linen",
                        x,
                        v,
                        z + h + 0.035 + 0.07 * k,
                        0.42,
                        0.30,
                        0.07,
                        0.011,
                    )


def privacy(c, s, x, y, z, col):
    c.index.item("curtain")
    box = c.box
    for u in (-0.64, 0.64):
        for v in (-0.63, 0.63):
            box("curtainPost", "oak", x + u, y + v, z + 0.99, 0.05, 0.05, 1.98)
        box("panel", col, x + u, y, z + 1, 0.04, 1.21, 1.96)
    box("panel", col, x, y + 0.63, z + 1, 1.23, 0.05, 1.96)
    box("hanger", "brass", x, y - 0.63, z + 1.955, 1.23, 0.035, 0.04)
    for i in range(6):
        box(
            "drape",
            "linen" if i % 2 else col,
            x + s * (0.556 - i * 0.105),
            y - 0.63 + (0.027 if i % 2 else -0.026),
            z + 0.995,
            0.105,
            0.054,
            1.88,
        )


def furnish(c, s, z, f, col):
    from .street_life import bench as seats
    from .street_life import cabinet

    n = len(f["steps"])
    x = s * (c.x - 0.63)
    spacing = min(2.9, (2 * c.y - 0.39) / n)
    for i, process in enumerate(f["steps"]):
        bench(c, s, x, (i - (n - 1) / 2) * spacing, z, process, i, col)
    stock(c, -s * (c.x - 0.39), c.y - 1.14, z, f["stock"], col)
    seats(c, -s, -s * (c.x - 0.51), -c.y + 1.06, z, 2, col)
    c.index.item("handover")
    u = -s * (c.x - 1.96)
    y = -c.y + 1.45
    cabinet(c, u, y, z, 0.74, 1.44, "oak", col)
    for i in range(2):
        c.box(
            "book",
            ("walnut", "linen")[i],
            u,
            y + 0.28,
            z + 0.932 + 0.064 * i,
            0.37,
            0.49,
            0.064,
        )
    for i in range(3):
        c.box(
            "swatch",
            ("wine", "sage", "ochre")[i],
            u,
            y - 0.12 - i * 0.16,
            z + 0.918,
            0.4,
            0.145,
            0.036,
        )
    if f["screen"]:
        privacy(c, s, -s * (c.x - 2.16), c.y - 0.90, z, col)
    if f["version"] in ("TradeFloor-2", VERSION):
        from .trade_display import dress

        dress(c, s, z, f, col)


def measure(kinds, groups):
    parts = {
        **work_surfaces.PARTS,
        "stitch": {
            "machineArm",
            "machineBed",
            "needleBar",
            "pedal",
            "workpiece",
            "thread",
        },
        "throw": {"turntable", "vessel", "stylus", "lip"},
    }
    benches = {}
    for group, g in groups.items():
        if kinds[group] != "craftBench":
            continue
        for key, required in parts.items():
            if key == "throw" and g["wheelPlate"]:
                required = {"wheelPlate", "potBody", "potShoulder", "potLip", "stylus"}
            if g["table"] and set(g) >= required:
                benches[group.split("/")[-1]] = key
                break
    return dict(
        units=len(benches),
        operations=benches,
        finishing=sum(
            kinds[k] == "finishing" and v >= Counter(counter=1, leg=2, shelf=1)
            for k, v in groups.items()
        ),
        sampleWalls=sum(
            kinds[k] == "sampleWall" and v >= Counter(shelf=3, leg=2, panel=1)
            for k, v in groups.items()
        ),
        lamps=sum(v["diffuser"] for k, v in groups.items() if kinds[k] == "taskRail"),
        racks=sum(
            kinds[k] == "supply" and v >= Counter(shelf=4, leg=2)
            for k, v in groups.items()
        ),
        screens=sum(
            kinds[k] == "curtain" and v >= Counter(curtainPost=4, panel=3, drape=6)
            for k, v in groups.items()
        ),
    )


def window(panel, f, u, low, width, high, index, col):
    """Merchandise inside sill depth, below sightline samples, in local metres."""
    kind = f["stock"]
    if kind == "clay":
        panel = ceramic(panel, f)
    room = min(0.68, (high - low) * 0.39 - 0.07)
    if room < 0.29 or width < 0.95:
        return
    palette = ("teal", "wine", "linen", "ochre", "sage", "cobalt")
    count = min(4, int(width / 0.54))
    for i in range(count):
        x = u + width * ((i + 0.5) / count - 0.5)
        tint = palette[(index * 2 + i) % len(palette)]
        h = room * (0.7 + 0.14 * ((i + index) % 3))
        if kind == "cloth":
            panel("sampleBolt", tint, x, -0.038, low + h * 0.5, 0.266, 0.218, h, 0.024)
            panel("band", "linen", x, 0.078, low + h * 0.36, 0.27, 0.014, 0.066)
            panel("tag", col, x - 0.048, 0.093, low + h * 0.36, 0.071, 0.016, 0.046)
        elif kind == "paper":
            panel("sampleFrame", "walnut", x, -0.05, low + h * 0.5, 0.384, 0.11, h)
            panel("mountBoard", "ivory", x, 0.015, low + h * 0.5, 0.346, 0.02, h - 0.03)
            panel("samplePrint", tint, x, 0.035, low + h * 0.52, 0.28, 0.02, h * 0.68)
            panel("dial", "linen", x + 0.065, 0.055, low + h * 0.60, 0.099, 0.02, 0.099)
            panel("stripe", col, x - 0.04, 0.055, low + h * 0.305, 0.176, 0.02, 0.018)
        elif kind == "wood":
            panel("sampleBox", "oak", x, -0.048, low + 0.103, 0.42, 0.26, 0.206)
            panel("lid", "walnut", x, -0.048, low + 0.235, 0.443, 0.28, 0.058)
            panel("clasp", "brass", x, 0.106, low + 0.20, 0.067, 0.028, 0.107)
        else:
            panel("vessel", tint, x, -0.04, low + h * 0.35, 0.25, 0.23, h * 0.70, 0.036)
            panel("neck", tint, x, -0.04, low + h * 0.82, 0.13, 0.13, h * 0.24)
            panel("lip", "brass", x, -0.04, low + h * 0.97, 0.167, 0.167, h * 0.06)


def emblem(panel, u, high, f, col):
    """Use a silhouette from the shop's material stock on the entrance fascia."""
    z = high + 0.165
    kind = f["stock"]
    if kind == "cloth":
        for side in (-1, 1):
            panel("rim", "brass", u, 0.135, z + side * 0.112, 0.25, 0.03, 0.036)
        panel("thread", "linen", u, 0.135, z, 0.17, 0.03, 0.188)
        for j in (-1, 0, 1):
            panel("stripe", col, u, 0.16, z + 0.045 * j, 0.174, 0.02, 0.012)
    elif kind == "wood":
        panel("toolGrip", "linen", u, 0.135, z - 0.04, 0.055, 0.03, 0.17)
        panel("malletHead", "brass", u, 0.135, z + 0.078, 0.265, 0.03, 0.066)
    elif kind == "clay":
        panel("vessel", "linen", u, 0.135, z - 0.037, 0.183, 0.03, 0.174)
        panel("lip", "brass", u, 0.135, z + 0.085, 0.118, 0.03, 0.07)
    else:
        for i, color in enumerate(("ochre", "linen", "wine")):
            panel("dial", color, u + (i - 1) * 0.157, 0.145, z, 0.127, 0.05, 0.127)
