"""RoomAddition-1. A confirmed single freestanding addition to Compose-1.

Local right-handed ENU metres, local front -Y. Conservative footprint placement
keeps all existing poses and clearance regions fixed. No support stacking.
"""

import re
from copy import deepcopy
from dataclasses import dataclass
from math import pi

import numpy as np

from wb.common import canonical, digest, fields, number, require, uid, vector
from wb.finish_brief import check as check_finish
from wb.finish_brief import label
from wb.parametric.kit import EDIT_COLORS, surface
from wb.scene import Scene, empty_object, table, trs

from . import geometry, revision, surfaces

VERSION = "RoomAddition-1"
ADD = re.compile(
    r"增[设添加]|新[添增]|加[上一个张把盏盆]|添[置个一上]|放[个一张把盏盆]|摆[个一张把盏盆]|多[加摆放]|再[放来加摆添]|\b(?:add|place|put in|bring in)\b",
    re.I,
)
FACING = ("south", "east", "north", "west")
CATALOG = {
    "round_table": ("小圆桌", [0.78, 0.78, 0.74], "oak"),
    "work_table": ("工作桌", [1.36, 0.72, 0.75], "oak"),
    "wood_chair": ("木椅", [0.49, 0.47, 0.86], "oak"),
    "stool": ("木凳", [0.42, 0.42, 0.45], "maple"),
    "coffee_table": ("茶几", [1.10, 0.6, 0.42], "oak"),
    "loveseat": ("双人沙发", [1.78, 0.88, 0.87], "ivory"),
    "floor_lamp": ("落地灯", [0.46, 0.46, 1.68], "brass"),
    "plant": ("盆栽绿植", [0.60, 0.60, 1.18], "leaf"),
    "counter": ("柜台", [2.6, 0.80, 0.96], "walnut"),
    "espresso_counter": ("咖啡吧台", [2.8, 0.84, 1.53], "walnut"),
    "easel": ("画架", [0.75, 0.62, 1.64], "oak"),
    "studio_shelf": ("颜料架", [1.32, 0.39, 1.63], "birch"),
    "bookcase": ("书架", [1.2, 0.35, 1.67], "oak"),
    "single_bed": ("单人床", [1.03, 2.05, 1.09], "ash"),
    "double_bed": ("双人床", [1.66, 2.05, 1.09], "ash"),
    "nightstand": ("床头柜", [0.50, 0.43, 0.51], "oak"),
    "wardrobe": ("双开门衣柜", [1.62, 0.64, 2.22], "birch"),
}
GUIDE = """在已确认的室内新增一件独立落地物。原有物件、地面、通道、灯光设置都不动。仅交
{"tool":"floor_lamp","sizeM":[],"material":"brass","near":"","side":"any","region":"window","face":"auto","gapM":0.18,"problem":""}。
catalog 依次给出名称、默认宽深高米、主材。用实际匹配的工具。若未指定尺寸，sizeM 为空数组。颜色取 colors。near 为现有参照物编号，side 指相对它的 east、west、north、south、any，gapM 为物件边缘间距。未指定参照物时 near 留空，region 可填方位、window、center、corner、free，gapM 表示靠墙净距。face 为正面朝向或 auto。只在用户明确新增一种单件时执行。多件、非目录物件、桌面或墙面放置、组合要求及位置无法表达时只填写 problem，不得拿相似品代替。"""


def eligible(data, words):
    cfg = data["settings"]
    return (
        cfg.get("generator") == "Compose-1"
        and cfg.get("parametric", {}).get("plan", {}).get("environment") == "indoor"
        and revision.requested(words, ADD)
        and not revision.requested(words, revision._REMOVE)
    )


@dataclass(frozen=True)
class Addition:
    """Sealed in memory only, after local construction and scope verification."""

    target: str
    before: str
    after: str

    def verify(self, old, new, target):
        require(
            target == self.target == old["rootId"]
            and self.before == digest(canonical(old))
            and self.after == digest(canonical(new)),
            "新增物件越过确认范围",
        )


def site_position(layout, size, region, gap):
    from .flow import KeepExisting

    w, d, h = layout.data["settings"]["sizeM"]
    u, v, t = size
    if u > w or v > d or t > h:
        raise KeepExisting("新增物件超过当前房间尺寸，请缩小物件。")
    boxes = [a[:, :2] for a in layout.bounds.values() if a[0, 2] < t and a[1, 2] > 0]
    boxes.extend(
        np.array([r["minM"][:2], r["maxM"][:2]])
        for r in layout.data["constraints"]
        if r["minM"][2] < t
    )
    half = np.array([u, v]) / 2
    extent = np.array([w, d])
    lo, hi = half + 0.025, extent - half - 0.025
    middle = extent * 0.5
    axes = []
    for i in (0, 1):
        values = {middle[i], lo[i], hi[i]}
        for a, b in boxes:
            values.update((a[i] - half[i] - 0.12, b[i] + half[i] + 0.12))
        axes.append([x for x in values if lo[i] <= x <= hi[i]])
    candidates = []
    if region in FACING:
        axis = 0 if region in ("west", "east") else 1
        distance = half[axis] + gap
        axes[axis] = [
            distance if region in ("south", "west") else extent[axis] - distance
        ]
    if region == "corner":
        axes = [[half[i] + gap, extent[i] - half[i] - gap] for i in range(2)]
    for x in sorted(axes[0], key=lambda v: (abs(v - middle[0]), v))[:48]:
        for y in sorted(axes[1], key=lambda v: (abs(v - middle[1]), v))[:48]:
            center = np.array([x, y])
            if np.any(center < half) or np.any(center + half > extent):
                continue
            if region == "center" and (np.abs(center - middle) > extent * 0.2).any():
                continue
            if any(
                (
                    np.minimum(center + half, b) - np.maximum(center - half, a) > 1e-7
                ).all()
                for a, b in boxes
            ):
                continue
            # Prefer the middle of the requested wall. Free additions use
            # available perimeter space before occupying the centre.
            bias = 0 if region != "free" else 3 * min(x, w - x, y, d - y)
            candidates.append((bias + float(np.linalg.norm(center - middle)), x, y))
    if not candidates:
        raise KeepExisting(
            "指定区域没有可用的落地空间。请换一侧或缩小物件，现有陈设已保留。"
        )
    _, x, y = min(candidates)
    return [round(float(x), 7), round(float(y), 7), 0]


def add(flow, text, data):
    from .flow import KeepExisting, propose

    if not eligible(data, text):
        raise KeepExisting("请指定要增添的一件落地家具，或从层级中选中已有物件。")
    base = deepcopy(data)
    cfg = data["settings"]
    root = data["rootId"]
    run = flow.run
    window = cfg["parametric"].get("site", {}).get("window", "none")
    layout = revision.Layout(data, flow.assets, None)
    rows = layout.context(text)
    allowed = {r["id"] for r in rows}

    def check(p):
        if isinstance(p.get("problem"), str) and p["problem"].strip():
            raise KeepExisting(p["problem"][:220])
        fields(p, "tool sizeM material near side region face gapM problem")
        tool = p["tool"]
        require(
            p["problem"] == "" and tool in CATALOG and p["material"] in EDIT_COLORS,
            "请选择目录中的单件及主材",
        )
        size = p["sizeM"] if p["sizeM"] != [] else CATALOG[tool][1]
        require(
            vector(size, 3, 0.01, 1000) and number(p["gapM"], 0, 8),
            "请使用米制宽深高和非负间距",
        )
        require(
            p["near"] in allowed | {""}
            and p["side"] in (*FACING, "any")
            and p["region"] in (*FACING, "free", "window", "center", "corner")
            and p["face"] in (*FACING, "auto"),
            "请核对当前场内物件编号和方位",
        )
        check_finish(text, [p["material"]])
        return dict(p, sizeM=size)

    p = propose(
        run,
        "A",
        "propose",
        GUIDE,
        dict(
            intent=text,
            catalog=CATALOG,
            colors=sorted(EDIT_COLORS),
            roomSizeM=cfg["sizeM"],
            windowWall=window,
            existing=rows,
        ),
        check,
        recovery_title="选择新增物件",
    )
    tool = p["tool"]
    material = p["material"]
    size = p["sizeM"]
    name = CATALOG[tool][0]
    region = p["region"]
    if region == "window":
        if window not in FACING:
            raise KeepExisting("这间房没有可定位的窗户，请指定墙边或邻近物件。")
        region = window
    face = p["face"]
    if face == "auto":
        face = FACING[(FACING.index(region) + 2) % 4] if region in FACING else "south"
    yaw = FACING.index(face) * pi / 2
    span = size if face in ("north", "south") else [size[1], size[0], size[2]]
    taken = table(data["objects"])
    index = 1
    while True:
        key = f"extra_{tool}_{index:02d}"
        parent = "group_" + key
        kind = "item_" + key
        member = kind + "_0001"
        if parent not in taken and member not in taken and kind not in cfg["counts"]:
            break
        index += 1
    relation = None
    if p["near"]:
        center = [*(np.asarray(cfg["sizeM"][:2]) * 0.5).tolist(), 0]
        layout.obj = empty_object(member, name, kind, parent, center)
        half = np.array([span[0], span[1], 0]) * 0.5
        layout.bounds[member] = np.stack(
            (center - half, center + half + [0, 0, span[2]])
        )
        pos, relation = layout.solve({k: p[k] for k in ("near", "side", "gapM")}, False)
    else:
        pos = site_position(layout, span, region, p["gapM"])
    require(
        flow.confirm(
            dict(
                target=root,
                name=name,
                scope="新增一件落地物件，原有对象和通道不动",
                after=dict(
                    add=name,
                    size=size,
                    color=label(material),
                    position=pos,
                    facing={
                        "south": "朝南",
                        "north": "朝北",
                        "west": "朝西",
                        "east": "朝东",
                    }[face],
                ),
                relation=relation,
            )
        ),
        "修改已取消",
    )
    task = run.delegate(None, "新增 " + name, [parent, member], cfg["layoutRef"])
    program = [[tool, material, 50, 50, 50, 100, 100, 100]]
    shape, slots = geometry.assemble(program, size, {tool: 1}).pack(
        "shape_" + key, "compose"
    )
    group = empty_object(parent, name, "group", root, [0, 0, 0])
    obj = empty_object(member, name, kind, parent, pos)
    obj.update(
        assetRef=shape.id,
        materialSlots=slots,
        transform=trs(pos, yaw),
        geometry=dict(
            type="instance",
            addition=dict(
                version=VERSION,
                tool=tool,
                sizeM=size,
                program=program,
                units="m",
                axes="ENU",
                limits="独立落地物件，不含挂接和行为",
            ),
        ),
    )
    data["objects"].extend((group, obj))
    cfg["counts"][kind] = 1
    known = table(data["materials"])
    data["materials"].extend(surface(c) for c in sorted(set(slots) - known.keys()))
    flow.assets[shape.id] = shape
    value = Scene(data, flow.assets)
    surfaces.bind(value, base)
    value.membership = Addition(root, digest(canonical(base)), digest(canonical(data)))
    run.deliver(
        task, task.brief(), {parent: digest(canonical(group)), member: shape.id}, uid()
    )
    flow.component_evidence = dict(
        version=VERSION,
        operation="add",
        member=member,
        name=name,
        sizeM=size,
        locationM=pos,
        material=material,
        relation=relation,
        otherInstancesUnchanged=True,
    )
    run.log("membership", **flow.component_evidence)
    return value, True
