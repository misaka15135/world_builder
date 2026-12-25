"""LandRegions-2. Contiguous component spans over a single WIR-C2 terrain, ENU metres."""

from copy import deepcopy

import numpy as np

from . import components, open_land
from .common import canonical, digest, fields, require, uid
from .geometry import Asset
from .parametric.kit import surface
from .scene import Scene, table

VERSION = "LandRegions-2"
LEGACY = "LandRegions-1"
WATER = ("water", "teal", "navy", "blue")
EDIT = """只修改所选地表分区。已确认的地形、河岸、面积、边界和其他区域均固定。只能修改本区用途 use 和内部设计 detail。保留未指定属性。返回 {"use":"类别","detail":{},"problem":""}。如果仅能完成部分要求，把具体缺口写入 problem，并提供可行部分供用户选择。不能添加建筑、车辆、桥或改变全局地貌。"""


class Surface:
    """Pack each region independently. Mesh-1 uses a single material table."""

    def __init__(self, layers, state):
        self.layers = layers
        self.state = state

    def pack(self, tag, namespace):
        mesh = dict(positions=[], normals=[], indices=[], parts=[])
        slots = []
        nodes = []
        spans = {}
        signatures = {}
        for key, layer in self.layers.items():
            source, materials = layer.pack(key, namespace)
            if key == "water":
                name = "主水面"
                materials = [self.state["waterColor"]]
            else:
                name = self.state["areas"][int(key[4:]) - 1]["name"]
            signatures[key] = digest(canonical([source.id, materials]))
            nodes.append(dict(id=key, parentId=None, name=name, kind="landRegion"))
            local = source.mesh
            first = len(mesh["indices"])
            offset = len(mesh["positions"]) // 3
            mesh["positions"].extend(local["positions"])
            mesh["normals"].extend(local["normals"])
            mesh["indices"].extend(i + offset for i in local["indices"])
            spans[key] = [first, len(local["indices"])]
            for part in local["parts"]:
                color = materials[part["slot"]]
                if color not in slots:
                    slots.append(color)
                mesh["parts"].append(
                    dict(part, first=first + part["first"], slot=slots.index(color))
                )
        tree = dict(version=components.VERSION, nodes=nodes, spans=spans)
        components.validate(tree, len(mesh["indices"]))
        mesh["components"] = tree
        self.state["signatures"] = signatures
        size = np.ptp(np.reshape(mesh["positions"], (-1, 3)), axis=0).round(6).tolist()
        return Asset(mesh, namespace + "." + tag, dict(size=size)), slots


def build(plan, shape, areas, seed, water="water", *, version=VERSION):
    layers = {}
    require(version in (LEGACY, VERSION), "未知的地表分区版本")
    _, measurements = open_land.landscape(
        plan, shape, areas, seed, layers=layers, trails=version == VERSION
    )
    order = (["water"] if "water" in layers else []) + [
        f"land{i + 1}" for i in range(len(areas))
    ]
    state = dict(
        version=version, areas=areas, measurements=measurements, waterColor=water
    )
    return Surface({k: layers[k] for k in order}, state), state


def unchanged(prior, new, path):
    a, b = prior["signatures"], new["signatures"]
    require(
        a.keys() == b.keys() and all(b[k] == a[k] for k in a if k != path),
        "其他分区发生变化，取消本次编辑",
    )
    require(a[path] != b[path], "修改未产生可见变化，请调整本区的实际种植、行数或材质")


def edit(flow, text, data, obj, path):
    from .composition.flow import propose

    run = flow.run
    old = obj["geometry"]["landRegions"]
    source = data["settings"]["parametric"]
    nodes = table(flow.assets[obj["assetRef"]].mesh["components"]["nodes"])
    require(
        old["version"] in (LEGACY, VERSION)
        and path in nodes
        and path in old["signatures"],
        "请选择有效地表区域",
    )
    index = None if path == "water" else int(path[4:]) - 1
    target = obj["id"]
    task = run.delegate(
        None,
        "局部景观 · " + nodes[path]["name"],
        [target],
        data["settings"]["layoutRef"],
    )
    current = (
        old["areas"][index] if index is not None else dict(color=old["waterColor"])
    )

    def check(row):
        areas = deepcopy(old["areas"])
        water = old["waterColor"]
        fields(row, "color problem" if index is None else "use detail problem")
        require(
            isinstance(row["problem"], str) and len(row["problem"]) <= 180,
            "请简述未实现项",
        )
        if index is None:
            water = row["color"]
            require(water in WATER, "仅支持调整主水面色调")
            after = dict(color=water)
        else:
            require(
                row["use"] in open_land.USES and row["use"] != "yard",
                "选择一种允许的地表用途",
            )
            detail = open_land.check_detail(row["detail"])
            after = areas[index] = dict(current, use=row["use"], detail=detail)
        require(after != current, "本区设计没有变化")
        model, state = build(
            source["plan"],
            source["shape"],
            areas,
            source["seed"],
            water,
            version=old["version"],
        )
        asset, colors = model.pack("terrain", "openland")
        unchanged(old, state, path)
        return asset, colors, state, after, row["problem"]

    guide = (
        '只改主水面材质，返回 {"color":"water","problem":""}。color 可选 water、teal、navy、blue。无法调整河道位置和宽度，未实现项列入 problem。'
        if index is None
        else EDIT + open_land.FIELDS + open_land.DETAIL
    )
    asset, slots, state, after, problem = propose(
        run,
        "E",
        "build",
        guide,
        dict(intent=text, selected=nodes[path], current=current),
        check,
        task,
        recovery_title="E · 局部景观",
    )
    if problem:
        answer = run.alternative(
            "区域仅能完成部分要求",
            problem,
            dict(partial="保留用地边界，审阅可实施的部分", cancel="保持原场景"),
        )
        require(answer == "partial", "已保留原场景")
        run.warnings.append(problem)
    require(
        flow.confirm(
            dict(target=target, scope=nodes[path]["name"], before=current, after=after)
        ),
        "修改已取消",
    )
    flow.assets[asset.id] = asset
    obj.update(assetRef=asset.id, materialSlots=slots)
    obj["geometry"]["landRegions"] = state
    known = table(data["materials"])
    data["materials"].extend(surface(s) for s in slots if s not in known)
    flow.component_evidence = dict(
        landRegion=path, original=current, actual=after, otherRegionsUnchanged=True
    )
    run.deliver(task, task.brief(), {target: asset.id}, uid())
    return Scene(data, flow.assets), True
