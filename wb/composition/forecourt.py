"""Forecourt-1. Static entrance bays outside linked buildings on a level site, metres."""

from math import cos, sin

from wb.common import fields, require
from wb.parametric.kit import Mesh

from .courts import planting

VERSION = "Forecourt-1"
GUIDE = """你是场地设计师 B。只做连廊两侧地面层入口的铺装、遮阳与休憩小品。按楼栋用途逐一选型，与高处桥跨和入口尺度协调，桥下中心必须保持空旷。只返回 {"surface":"stone","entries":[["楼id","portico","round","bronze"]]}。每栋端楼一行，按 assigned 键，用 [楼id,入口,树种,金属饰面]。入口 portico 架空雨棚与座椅、shade 单侧格栅廊架与座椅、court 仅座椅、paved 仅铺装、clear 保持原状。树种 round、pine、palm、none。饰面 steel、bronze、slate、iron。铺装 surface 取 paving、slate、stone。明确仅需两楼与连廊、禁止布置、场地另有用途或题材不适合时一律 clear 和 none。"""


def check(row, keys):
    fields(row, "surface entries")
    require(
        row["surface"] in ("stone", "paving", "slate")
        and isinstance(row["entries"], list),
        "核对前场铺装与分楼入口",
    )
    versions = {}
    for v in row["entries"]:
        require(isinstance(v, list) and len(v) == 4, "每项依次为楼id、入口、树种和饰面")
        k, kind, tree, metal = v
        require(
            k in keys
            and k not in versions
            and kind in ("portico", "shade", "court", "paved", "clear")
            and tree in ("none", "round", "pine", "palm")
            and metal in ("steel", "bronze", "slate", "iron"),
            "应从可选项中逐栋选择",
        )
        if kind in ("paved", "clear"):
            tree = "none"
        versions[k] = dict(kind=kind, tree=tree, metal=metal)
    require(versions.keys() == keys.keys(), "各栋须各有一项")
    return dict(version=VERSION, surface=row["surface"], entries=versions)


def design(run, text, linked, specs, propose):
    cfg, p, pos = linked
    axis = cfg["axis"]
    assigned = {k: specs[k] for row in cfg["rows"] for k in row[::2]}
    k = next(iter(assigned))
    front = (pos[k][0][1] if axis == "x" else p["size"][0] - pos[k][0][0]) - specs[k][
        "size"
    ][1] / 2
    if front < 6 or p["size"][2] < 5:
        return None
    return propose(
        run,
        "B",
        "propose",
        GUIDE,
        dict(intent=text, assigned=assigned, bridges=cfg["bridges"]),
        lambda row: check(row, assigned),
        alternative=lambda _: None,
    )


def apron(width, style, surface):
    """Local Y=0 is the facade line. Keep an open centre at least 2.4 m wide."""
    mesh = Mesh()
    metal = style["metal"]
    kind = style["kind"]

    def box(c, x, y, z, w, d, h):
        mesh.box(c, [x, y, z + h / 2], [w, d, h])

    edge = width * 0.5 - 0.35
    tone = "stone" if surface == "slate" else "slate"
    for i in range(6):
        for j in range(5):
            x = edge * (2 * i - 5) / 6
            box(
                surface if i not in (0, 5) or j % 3 else tone,
                x,
                -0.55 - j,
                0,
                edge / 3 - 0.015,
                0.986,
                0.028,
            )
    for sign in (-1, 1):
        box(tone, sign * 1.22, -2.55, 0.028, 0.09, 4.95, 0.012)
        if kind == "paved":
            continue
        seat = sign * min(edge - 0.98, 3.64)
        for offset in (-0.71, 0.71):
            box(metal, seat + offset, -3.55, 0.028, 0.11, 0.50, 0.38)
        for j in range(4):
            box("oak", seat, -3.78 + 0.15 * j, 0.408, 1.76, 0.132, 0.07)
        for j in (-1, 1):
            box(metal, seat + j * 0.71, -3.237, 0.028, 0.075, 0.065, 0.88)
        for z in (0.62, 0.79):
            box("oak", seat, -3.32, z, 1.76, 0.084, 0.12)
    if kind in ("portico", "shade"):
        length = min(edge * 1.74, 7.6)
        center = 0
        if kind == "shade":
            length = min(edge - 1.7, 6.4)
            center = -(edge + 1.55) / 2
        for s in (-1, 1):
            x = center + s * (length * 0.5 - 0.18)
            for y in (-0.42, -2.70):
                box("stone", x, y, 0.028, 0.30, 0.30, 0.28)
                box(metal, x, y, 0.308, 0.15, 0.15, 2.81)
            box(metal, x, -1.56, 3.118, 0.17, 2.72, 0.15)
        if kind == "portico":
            box(metal, center, -1.56, 3.268, length, 2.93, 0.16)
            box("brass", center, -3.048, 3.29, length, 0.046, 0.052)
            box("stone", center, -1.56, 3.428, length - 0.2, 2.75, 0.072)
            for s in (-1, 1):
                box(
                    "opal", center + s * length * 0.24, -1.56, 3.213, 0.135, 2.45, 0.055
                )
        else:
            for j in range(14):
                box("oak", center, -0.18 - j * 0.21, 3.268, length, 0.102, 0.22)
    return mesh


def add(world, network, positions, specs):
    cfg = network.get("forecourt")
    if not cfg:
        return
    root = world.group("entry_courts", "楼前空间")
    for i, (key, style) in enumerate(cfg["entries"].items()):
        if style["kind"] == "clear":
            continue
        width, depth, _ = specs[key]["size"]
        x, y, _, yaw = positions[key][0]

        def place(k, m, dx, dy, name, kind, x=x, y=y, yaw=yaw, depth=depth):
            dy -= depth / 2
            world.define(k, m)
            world.put(
                k,
                [
                    x + dx * cos(yaw) - dy * sin(yaw),
                    y + dy * cos(yaw) + dx * sin(yaw),
                    0.028 if kind == "court_tree" else 0,
                ],
                root,
                yaw=yaw,
                kind=kind,
                name=name,
            )

        place(
            "court_" + str(i),
            apron(width, style, cfg["surface"]),
            0,
            0,
            specs[key]["name"] + " 前场",
            "entry_court",
        )
        if style["tree"] != "none" and width >= 15:
            for side in (-1, 1):
                dx = side * (width / 2 - 1.62)
                if side < 0 and style["kind"] == "shade":
                    continue
                place(
                    f"tree_{i}_{'w' if side < 0 else 'e'}",
                    planting(style["tree"], 2.4 + 0.2 * ((i + side) % 3)),
                    dx,
                    -1.73,
                    "树池",
                    "court_tree",
                )
