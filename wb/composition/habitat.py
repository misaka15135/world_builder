"""Habitat-1 · static external pressure modules and service yards, ENU metres."""

from math import ceil, cos, pi, sin, tau

import numpy as np

from wb.common import fields, require
from wb.parametric.kit import Mesh, World
from wb.review import review
from wb.scene import points, world

from .flow import propose

VERSION = "Habitat-1"
ROOMS = ("hab", "lab", "dome")
TYPES = ROOMS + ("solar", "pad", "mine", "tank", "relay")
GUIDE = """按用户要求为相连的密封舱群选择外部模块。返回 {"name":"名称","surface":"gray","columns":3,"items":[{"name":"舱名","type":"hab","count":3}],"problem":""}。
hab 生活舱、lab 研究或控制舱、dome 农业穹顶均接入密封网络，总计至少2个。solar 太阳能阵列、pad 着陆场、mine 钻采设备、tank 储罐、relay 通信塔均独立放在外围，不占舱间通道。名称体现实际用途。同类可按需重复或拆分，逐一覆盖所有明确设施，勿硬加无关设施。每项1至12件，最多16项共36件。columns 每排2至6个，surface 地表 gray、snow、sand、stone、rust。舱宽16米，中心距26米，单层外观，自动扩展平地。仅支持这些模块，明确要求的其他尺寸、设施或方位无法满足时在 problem 写明。"""


def check(p):
    fields(p, "name surface columns items problem")
    require(p["problem"] == "", str(p["problem"])[:300] or "请说明无法满足的条件")
    require(
        p["surface"] in ("gray", "snow", "sand", "stone", "rust")
        and type(p["columns"]) is int
        and 2 <= p["columns"] <= 6,
        "检查地表与每排舱数",
    )
    require(
        isinstance(p["items"], list) and 1 <= len(p["items"]) <= 16, "请列出1到16组设施"
    )
    for row in [p, *p["items"]]:
        if row is not p:
            fields(row, "name type count")
            require(
                row["type"] in TYPES
                and type(row["count"]) is int
                and 1 <= row["count"] <= 12,
                "检查模块类型和数量",
            )
        require(
            isinstance(row["name"], str) and 1 <= len(row["name"].strip()) <= 60,
            "设施名称应为1到60字",
        )
    require(sum(a["count"] for a in p["items"]) <= 36, "场地最多36件设施")
    require(
        sum(a["count"] for a in p["items"] if a["type"] in ROOMS) >= 2,
        "密封网络至少需两个舱",
    )
    return p


def module(key):
    m = Mesh()
    if key in ROOMS:
        stripe = dict(hab="orange", lab="blue", dome="jade")[key]
        m.box("slate", (0, 0, 0.5), (13, 13, 1))
        m.box("white", (0, 0, 3), (14, 14, 4.6))
        m.box(stripe, (0, 0, 4.88), (14.14, 14.14, 0.36))
        for i in range(4):
            x, y = round(cos(i * pi / 2)), round(sin(i * pi / 2))
            for start, end, color, r in [(7, 7.7, "steel", 2), (7.7, 8, "orange", 1.8)]:
                m.rod(
                    color, (start * x, start * y, 2.8), (end * x, end * y, 2.8), r, 16
                )
            for q in (-5.45, -3.45, 3.45, 5.45):
                m.box(
                    "midglass",
                    (7 * x - q * y, 7 * y + q * x, 3),
                    (1.56, 0.22, 1.42),
                    i * pi / 2 + pi / 2,
                )
                m.box(
                    "steel",
                    (6.86 * x - (q + 0.91) * y, 6.86 * y + (q + 0.91) * x, 2.66),
                    (0.53, 0.16, 5.32),
                    i * pi / 2,
                )
        if key == "dome":
            # Radial greenhouse panels with external meridians.
            rings = [
                (7.85 * cos(j * pi / 16), 7.85 * sin(j * pi / 16)) for j in range(8)
            ] + [(0.22, 7.85)]
            m.turn("green_glass", (0, 0, 5.3), rings, 32)
            for i in range(16):
                angle = i * tau / 16
                path = [(r * cos(angle), r * sin(angle), z + 5.3) for r, z in rings]
                for a, b in zip(path, path[1:]):
                    m.rod("silver", a, b, 0.102, 6)
            m.rod("ivory", (0, 0, 13), (0, 0, 13.46), 0.89, 16)
        else:
            m.box("silver", (0, 0, 5.44), (14.24, 14.24, 0.28))
            for x in (-4.7, 0, 4.7):
                m.rod("white", (x, -6.9, 5.53), (x, 6.9, 5.53), 2.2, 16)
                for y in (-6, -2, 2, 6):
                    m.rod(stripe, (x, y, 5.53), (x, y + 0.25, 5.53), 2.26, 16)
            if key == "lab":
                m.rod("steel", (0, 0, 7.4), (0, 0, 8.3), 2.3, 16)
                m.ball("white", (0, 0, 8.3), 2.26, 16, flat=True)
                m.rod("iron", (4.7, 4, 7), (4.7, 4, 12), 0.13)
                m.ball("orange", (4.7, 4, 12), 0.33)
    elif key == "solar":
        for y in (-5, 0, 5):
            for x in (-6, 6):
                m.box("slate", (x, y, 1.2), (0.45, 0.45, 2.4))
            m.box("silver", (0, y, 2.4), (18, 4, 0.27))
            for i in range(12):
                for sign in (-1, 1):
                    m.box(
                        "blue" if i % 3 else "midglass",
                        ((i - 5.5) * 1.49, y + sign * 0.98, 2.57),
                        (1.41, 1.85, 0.1),
                    )
    elif key == "pad":
        m.rod("slate", (0, 0, 0), (0, 0, 0.45), 11, 32)
        m.arc("white", (0, 0, 0.5), 8, 0.56, 0.08, angle=tau, n=48, axis=(0, 0, 1))
        for x in (-2.4, 2.4):
            m.box("orange", (x, 0, 0.5), (1, 8, 0.1))
        m.box("orange", (0, 0, 0.5), (4, 1, 0.1))
        for i in range(12):
            a = i * tau / 12
            m.box("gold", (10 * cos(a), 10 * sin(a), 0.56), (0.6, 1, 0.22), a)
    elif key == "mine":
        m.box("slate", (0, 0, 0.61), (13, 12, 1.22))
        for s in (-1, 1):
            for t in (-1, 1):
                m.beam("orange", (s * 5, t * 5, 1.2), (s * 1.5, t * 1.5, 13), 0.53)
        for i in range(5):
            m.box("gold", (0, 0, 3 + i * 2.5), (10 - i * 1.5, 10 - i * 1.5, 0.3))
        m.rod("iron", (0, 0, 1), (0, 0, 14.5), 0.74)
    elif key == "tank":
        for x in (-3, 3):
            m.turn("silver", (x, 0, 0), [(2.4, 0), (2.4, 8), (1.6, 9), (0.66, 9.4)], 20)
            m.rod("orange", (x, 0, 5), (x, 0, 5.6), 2.44, 20)
    else:
        m.rod("steel", (0, 0, 0), (0, 0, 8), 1.82, top=0.6)
        m.turn(
            "white",
            (0, 0, 7.7),
            [(0.75, 0), (5, 2.4), (5, 2.66), (0.74, 1.1)],
            24,
            axis=(0.4, -0.45, 1),
        )
        m.rod("orange", (0, 0, 7.7), (2, -2.25, 12.7), 0.19)
    return m


def tunnel():
    m = Mesh()
    m.rod("white", (-5, 0, 2.8), (5, 0, 2.8), 1.66, 16)
    for i in range(-4, 5):
        x = i * 1.21
        m.rod(
            "orange" if abs(i) == 4 else "steel",
            (x - 0.16, 0, 2.8),
            (x + 0.16, 0, 2.8),
            1.8,
            16,
        )
    for x in (-3.63, 3.63):
        m.box("slate", (x, 0, 0.62), (0.68, 2.64, 1.24))
    return m


def layout(p):
    rooms, yard = [], []
    for row in p["items"]:
        (rooms if row["type"] in ROOMS else yard).extend([row] * row["count"])
    cols = min(p["columns"], max(len(rooms), len(yard)))
    rows = ceil(len(rooms) / cols)
    size = [26 * cols + 6, 26 * (rows + ceil(len(yard) / cols)) + 6, 16]
    return size, cols, rooms, yard


def assemble(p):
    size, cols, rooms, yard = layout(p)
    w = World(p["name"], size, "密封舱群 · 静态外观，不含内部通行或气密模拟")
    w.namespace = "compose"
    ground = Mesh()
    ground.box(p["surface"], (size[0] / 2, size[1] / 2, -0.45), (*size[:2], 0.9))
    w.define("ground", ground)
    w.put("ground", (0, 0, 0), "world", kind="floor", name="地表")
    for key in TYPES:
        w.define(key, lambda key=key: module(key))
    w.define("tube", tunnel)
    links = []
    ids = []
    for i, row in enumerate(rooms + yard):
        k = row["type"]
        index = i if i < len(rooms) else i + (-len(rooms)) % cols
        j, x = divmod(index, cols)
        a, b = 16 + x * 26, 16 + j * 26
        ident = w.put(k, (a, b, 0), "world", name=row["name"], kind="item_" + k)
        if i >= len(rooms):
            continue
        ids.append(ident)
        for enabled, step, dx, dy, angle in [
            (x, 1, 13, 0, 0),
            (j, cols, 0, 13, pi / 2),
        ]:
            if enabled:
                tube = w.put(
                    "tube",
                    (a - dx, b - dy, 0),
                    "world",
                    yaw=angle,
                    name="舱间密封廊",
                    kind="item_tube",
                )
                links.append([ids[i - step], tube, ident])
    scene = w.scene()
    scene.data["settings"].update(
        generator=VERSION,
        layoutRef=VERSION,
        parametric=dict(version=VERSION, plan=p, links=links),
    )
    return scene


def inspect(scene):
    data = scene.data
    net = data["settings"]["parametric"]
    mats = world(data)
    # A flush coupling must share all 16 rim vertices, in world coordinates.
    rims = {}
    nodes = set()
    for o in data["objects"]:
        kind = o["kind"]
        if kind not in {"item_" + k for k in (*ROOMS, "tube")}:
            continue
        key = o["id"]
        if kind != "item_tube":
            nodes.add(key)
        mesh = scene.assets[o["assetRef"]].mesh
        verts = points(mats[key], np.reshape(mesh["positions"], (-1, 3)))
        rims[key] = set(map(tuple, verts.round(5)))
    used = set()
    for a, t, b in net["links"]:
        require(
            a in nodes
            and b in nodes
            and a != b
            and t in rims
            and t not in nodes | used
            and all(len(rims[t] & rims[k]) >= 16 for k in (a, b)),
            "密封廊与舱体未正确对接",
        )
        used.add(t)
    reached = set(sorted(nodes)[:1])
    for _ in nodes:
        for a, t, b in net["links"]:
            if a in reached or b in reached:
                reached.update((a, b))
    require(
        len(nodes) >= 2 and reached == nodes and nodes | used == rims.keys(),
        "密封舱群未全部连通",
    )
    return dict(
        connectedModules=len(nodes), joinedTubes=len(used), interfaces=len(used) * 2
    )


def generate(flow, text):
    run = flow.run
    plan = propose(
        run,
        "A",
        "propose",
        GUIDE,
        dict(intent=text, links=run.intent["links"]),
        check,
        recovery_title="A · 密封舱与配套设施",
    )

    def summary(p):
        return dict(
            kind="habitat",
            size=layout(p)[0],
            name=p["name"],
            description={
                "连接方式": "全体生活舱、研究舱和穹顶以密封廊相连，外围设备独立。仅外观。",
                "设施": "、".join(
                    a["name"] + " × " + str(a["count"]) for a in p["items"]
                ),
            },
        )

    plan, _ = review(flow, text, plan, summary, check)
    scene = assemble(plan)
    run.check()
    run.log("assembly", version=VERSION, **inspect(scene))
    return scene, True
