"""Scoped Components-1 edits. Only the owner can publish a replacement instance."""

import re
from collections import Counter
from copy import deepcopy

import numpy as np

from . import components as parts
from . import finish_brief, furniture_brief, roofline, stations, subdesign
from .common import Invalid, canonical, digest, fields, number, require, uid, vector
from .parametric.kit import COLORS, EDIT_COLORS, surface
from .scene import Scene, candidate_pairs, table

GUIDE = """根据用户意图修改选中构件，应用已绑定实际路径，不要返回任何目标编号。只返回 {"change":{"layout":"rows","detail":true},"related":[],"problem":""}。示例只用于房间要求整齐排布和丰富细节时。
change 只写需改字段。任何层级可用 color(材质)、moveM(相对建筑坐标三维米数)、scale(三轴倍数，底面中心枢轴)、bevelM(倒角0.002至0.06米)。父级覆盖后代。不得移出外廓、悬空或穿插。若明确只改选中节点下某一项，可填 child，从 children 的 id 原样复制。
若统一修改一类直接子件，优先用 change.childKind 填 children 中该类的 kind。禁止将底座、包边、框架、面板等不同种类混为一类。明确指定多个不同子件时，change.child 可以是完整 id 数组，最多12个，不得使用通配符或只改一部分。核对每件 materials，避免提交与原来相同的颜色。
选中楼层给其中一间房增设物品时，必须给 change.child 填对应房间 id，同级填 add，不能重划楼层。若明确要求在多间房各增设相同物品，child 用全部目标房间 id 数组，add 只写每间的数量，省略 near，不能遗漏同名房间。roomContents 列出已有家具，若需靠近某家具，可在 add 中相应物品上增加 near 字段，值为本房间家具完整 id，不要捏造路径。同一间房内要求分别靠近多个家具时使用 nearEach，填对应的完整 id 数组，另给 each 为每个参照物旁新增的件数，禁止与 count 同填。要求每处一件就填 each=1。不要合并到首个参照物。nearEach 与 near 二选一。
已分室房间还可用 name、fixture(archive书架、desk桌椅、bed床、fireplace壁炉、altar展台、empty空房)、layout(rows整齐等距、paired双列、default原布局)、detail(true精细书脊包边或桌灯，false简洁)。只改布局与细节时不能改用途和名称。楼层可用 rooms 数组重新分室，1–4项，每项含 name fixture color weight(1至10)。不要混用楼层和房间字段。
分室房间追加独立陈设（不替换其他物品）时用 change.add 数组，每种 {"kind":"lamp","color":"brass","side":"west","count":1}，同种同位置要求合成一项，count 是新增件数整数，默认1，color 只从 furnishingColors 选择，kind 选 bench 长凳、lamp 落地灯、desk 书桌、chair 椅子、rack 带书的书架、nightstand 床边小柜（优先靠近床头）、cabinet 有门的储物柜或器材柜、sideboard 带餐具的矮柜、single 单人床、bed 双人床、fireplace 壁炉。side 选 north/south/east/west/center/free，程序自动找空位，每间累计最多32件。按原话提交完整数量，放不下时系统另给可行方案，不要自行替换种类或删减。空间是否够用由程序实测，不得猜测空间不足而填 problem。
书桌等有独立桌面的家具组追加物品用 change.surface 数组，每件 {"kind":"book","color":"wine"}，kind 可选 book 书、lamp 台灯、tray 托盘。几本书给3件不同颜色的书。可同时给 change.color 更改家具主体，褐色可用 walnut。直接针对家具组，不要选桌面子件。不能省略用户要求的新增物品。
related 默认为空。只有用户要求联动或解决必要接口冲突时，才在 related 添加 {"path":"邻接节点id","change":{"color":"oak"}}，必须来自 neighbors，交所属 E 单独审核。不要把内部路由或授权问题交给用户。仅不可能满足的物理条件写入 problem。"""
REVIEW = """你是此次修改的责任 E。jointPlan 是完整联动方案，每个节点会分别审核一次。change 是 jointPlan 中本节点的同一条记录，不要重复计入。addedHere 是本节点实建新增物品计数，changedCells 是变化的组成零件数量，不代表家具件数。本次仅裁决 scope 内的 change，其他节点由各自的责任 E 处理。依据用户要求、实际作用域和构件变化审核方案，判断是否必要、是否误改其他范围。仅返回 {"approved":true,"reason":"简短理由"}。审核相关外部节点时须确认用户要求的联动或连接需要，否则拒绝。几何穿插由本地独立复测。"""


def selected_path(recipe, text, explicit=None):
    if explicit:
        return explicit
    rooms = [r for group in recipe.get("subdivision", {}).values() for r in group]
    match = re.search(r"level\d+(?:/room\d+)+", text)
    if match:
        key = match.group()
        if any(r["id"] == key for r in rooms):
            return key
        # Resolve stale textual hints only if the user supplied an unambiguous name.
        matches = [
            r["id"]
            for r in rooms
            if r["name"] in text and r["id"].split("/")[0] == key.split("/")[0]
        ]
        require(len(matches) == 1, "房间已重新划分，请在场景层级中选择当前房间")
        return matches[0]
    # Free-form building prompts can refer to a unique existing archive by name.
    matches = [r["id"] for r in rooms if r["name"] in text]
    if len(matches) == 1 and any(
        word in text
        for word in ("书架", "排列", "布局", "整齐", "细节", "台灯", "壁炉")
    ):
        return matches[0]


def room_at(recipe, path):
    return next(
        (
            r
            for rooms in recipe.get("subdivision", {}).values()
            for r in rooms
            if r["id"] == path
        ),
        None,
    )


def partition(recipe, path, rows):
    require(
        re.fullmatch(r"level(?:[1-9]|1[0-6])", path)
        and int(path[5:]) <= len(recipe["plan"]["rooms"]),
        "仅支持已建内部的楼层",
    )
    require(isinstance(rows, list) and 1 <= len(rows) <= 4, "楼层可分1至4间")
    for row in rows:
        fields(row, "name fixture color weight")
        subdesign.validate_leaf(row)
        require(number(row["weight"], 1, 10), "房间宽度权重无效")
    x, y, _ = recipe["sizeM"]
    half = (x - 1.16) / 2
    west = recipe["plan"]["stairs"] == "west"
    left, right = -half + 0.10 + 2.06 * west, half - 0.10 - 2.06 * (not west)
    require(y >= 7 and right - left >= 2.4 * len(rows), "房间宽度不足，请减少房间数量")
    extra = (right - left - 2.4 * len(rows)) / sum(r["weight"] for r in rows)
    rooms = []
    for i, r in enumerate(rows, 1):
        end = right if i == len(rows) else round(left + 2.4 + extra * r["weight"], 6)
        rooms.append(
            dict(
                id=path + f"/room{i}",
                boundsM=[left, -(y - 1.16) / 2 + 1.65, end, (y - 1.16) / 2 - 0.15],
                name=r["name"],
                fixture=r["fixture"],
                color=r["color"],
            )
        )
        left = end
    recipe.setdefault("subdivision", {})[path] = rooms
    strategy = recipe.setdefault(
        "strategy", dict(importance="standard", facade="plain", delegate=[])
    )
    strategy["delegate"] = sorted(set(strategy["delegate"] + [int(path[5:])]))


def apply(recipe, path, change, *, wall=None):
    require(isinstance(change, dict) and change, "请提供产生实际变化的构造参数")
    patch = dict(change)
    room = room_at(recipe, path)
    overrides = recipe.setdefault("overrides", {})
    if "stations" in patch:
        require(room and len(patch) == 1, "请只为目标房间提交 stations")
        stations.edit(recipe, room, patch["stations"])
        return
    if "rooms" in patch:
        require(len(patch) == 1, "请仅提交楼层分室方案")
        partition(recipe, path, patch["rooms"])
        if path == "level1" and recipe.get("arrival"):
            entry = recipe["arrival"]
            entry.update(pockets=[], stations=[])
            entry.pop("route", None)
        for k in list(overrides):
            if parts.within(k, path):
                del overrides[k]
        return
    if room:
        require(
            "entrySlots" not in room
            or not patch.keys() & {"fixture", "layout", "detail", "add"},
            "入口须保留通道，请直接选择入口家具或其子件",
        )
        if "add" in patch:
            from .furnishing import extend

            extend(room, patch.pop("add"), wall)
        if (
            patch.get("fixture", room["fixture"]) != room["fixture"]
            or patch.get("layout", room.get("layout", "default"))
            != room.get("layout", "default")
            or patch.get("detail", room.get("detail", False))
            != room.get("detail", False)
        ):
            # A regenerated furnishing set may reuse ordinals for different objects.
            for k in list(overrides):
                if (
                    k != path
                    and parts.within(k, path)
                    and not parts.within(k, path + "/fittings")
                ):
                    del overrides[k]
        for k in ("fixture", "layout", "detail", "name", "color"):
            if k in patch:
                room[k] = patch.pop(k)
        if "suite" in room and (
            "layout" in change or "detail" in change or "fixture" in change
        ):
            room.pop("suite")
            room.pop("stations", None)
            room.pop("workroom", None)
            room.pop("arrangement", None)
            for k in (
                "placement",
                "assemblies",
                "shelfStock",
                "exchangeSite",
                "portableKit",
                "technology",
                "quantities",
                "anchors",
                "relations",
                "capacity",
                "equipment",
                "activityBanks",
                "lineSlots",
                "singleRow",
                "serviceSlots",
                "shortTop",
                "compactBench",
            ):
                room.pop(k, None)
        subdesign.validate_leaf(room)
        require(
            room.get("layout", "default") in ("rows", "paired", "default")
            and type(room.get("detail", False)) is bool,
            "房间布局或细节参数无效",
        )
        require(
            room["fixture"] in ("archive", "desk")
            or not ({"layout", "detail"} & change.keys()),
            "布局和细节仅用于书架或书桌",
        )
        if room["fixture"] not in ("archive", "desk"):
            room.pop("layout", None)
            room.pop("detail", None)
    require(
        patch.keys() <= {"moveM", "scale", "color", "bevelM", "surface"},
        "请使用可用的材质、变换、倒角或家具表面追加操作",
    )
    if not patch:
        return
    local = overrides.setdefault(path, {})
    for k, v in patch.items():
        if k == "surface":
            require(isinstance(v, list) and 1 <= len(v) <= 8, "一次追加1至8件桌面物品")
            for item in v:
                require(isinstance(item, dict), "桌面物品须填写种类与材质")
                fields(item, "kind color")
                require(
                    item["kind"] in ("book", "lamp", "tray")
                    and isinstance(item["color"], str)
                    and item["color"] in COLORS,
                    "桌面物品种类或材质不可用",
                )
            v = local.get(k, []) + v
            require(len(v) <= 24, "每件家具最多追加24件物品")
        if k == "color":
            require(isinstance(v, str) and v in EDIT_COLORS, "材质不在可选列表")
        if k == "bevelM":
            require(number(v, 0.002, 0.06), "倒角超限")
        if k == "moveM":
            require(vector(v, 3, -64, 64), "位移无效")
            v = [a + b for a, b in zip(local.get(k, [0] * 3), v)]
        if k == "scale":
            require(vector(v, 3, 0.25, 4), "缩放无效")
            v = [a * b for a, b in zip(local.get(k, [1] * 3), v)]
            require(vector(v, 3, 0.1, 8), "累计缩放超限")
        local[k] = v


def preflight(c):
    boxes = {}
    size = np.array(c.size)
    for path, v in zip(c.index.paths, c.cells):
        p = np.array(v[3:6])
        d = np.array(v[6:9]) / 2
        lo, hi = boxes[path] = p - d, p + d
        require(
            (lo >= -size * [0.5, 0.5, 0] - 2e-6).all()
            and (hi <= size * [0.5, 0.5, 1] + 2e-6).all(),
            "超出建筑外廓 " + path,
        )
    # Check transformed furnishings against their owning room, even if they
    # would jump a partition without intersecting its final solid.
    for level, rooms in c.subdivision.items():
        z = (int(level[5:]) - 1) * c.pitch
        for room in rooms:
            key = room["id"]
            a, b, d, e = room["boundsM"]
            bases = {}
            for i in c.index.members(key):
                path = c.index.paths[i]
                unit = path[len(key) + 1 :].split("/")[0]
                if unit == "fittings":
                    continue
                lo, hi = boxes[path]
                ceiling = z + c.pitch
                if (
                    unit.startswith("taskLight")
                    and c.cells[i][1] == "stem"
                    and room.get("workroom", {}).get("roofMount")
                ):
                    ceiling += roofline.suspension(
                        c,
                        ceiling,
                        (lo[0] + hi[0]) / 2,
                        (lo[1] + hi[1]) / 2,
                        (hi[0] - lo[0]) / 2,
                        (hi[1] - lo[1]) / 2,
                    )
                    require(abs(hi[2] - ceiling) < 2e-6, "吊杆须接顶 " + path)
                require(
                    (lo >= np.array([a, b, z + 0.16]) - 2e-6).all()
                    and (hi <= np.array([d, e, ceiling]) + 2e-6).all(),
                    "家具超出房间，请在房间内调整 " + path,
                )
                bases[unit] = min(bases.get(unit, float("inf")), lo[2])
            for unit, bottom in bases.items():
                if unit.startswith(("desk", "chair", "rack", "bed", "fireplace")):
                    require(
                        abs(bottom - z - 0.16) < 2e-6, "家具底面须与楼板对齐 " + unit
                    )
    for i, j in candidate_pairs(boxes):
        a, b = boxes[i], boxes[j]
        require(
            min(np.minimum(a[1], b[1]) - np.maximum(a[0], b[0])) <= 3e-6,
            "构件穿插 " + i + " 与 " + j + "，调整尺寸或位置",
        )
    return boxes


def neighbors(nodes, path):
    n = nodes[path]
    near = [
        k for k, row in nodes.items() if k != path and row["parentId"] == n["parentId"]
    ]
    near.extend(n.get("windows", []))
    return near[:36]


def selected_children(path, children, text, patch):
    """Resolve one or more direct children. Never infer a new external scope."""
    index = {v["id"]: v for v in children}
    if "childKind" in patch:
        kind = patch.pop("childKind")
        require(
            "child" not in patch and isinstance(kind, str), "子件种类和编号只能选择一种"
        )
        patch["child"] = [k for k, n in index.items() if n["kind"] == kind]
    selected = patch.pop("child", path)
    if selected == path and "add" in patch:
        named = [
            k for k, n in index.items() if n["kind"] == "room" and n["name"] in text
        ]
        if len(named) == 1:
            selected = named[0]
    keys = selected if isinstance(selected, list) else [selected]
    require(
        1 <= len(keys) <= 12
        and all(isinstance(k, str) and (k in index or keys == [path]) for k in keys)
        and len(set(keys)) == len(keys),
        "只可选择 children 中的完整 id，可用数组选择多项，不能用名称或通配符",
    )
    require(
        len(keys) == 1
        or set(patch) <= {"color", "bevelM", "scale", "moveM"}
        or (set(patch) == {"add"} and all(index[k]["kind"] == "room" for k in keys)),
        "多选可统一材质、倒角、缩放和移动，只有多间房可逐间增设相同陈设",
    )
    return keys


def edit_measurements(old, current, prior, evidence, changed):
    """Compare the same checks and actual parts, independently of the proposal."""
    carried = []
    for key in ("spaceChecks", "furnitureChecks", "capacityChecks", "relationChecks"):
        for row in evidence.get(key, []):
            if row.get("passed") is False and row in prior.get(key, []):
                carried.append(dict(check=key, result=row))
    before = dict(zip(old.index.paths, old.cells))
    after = dict(zip(current.index.paths, current.cells))
    sample = [
        dict(
            path=p,
            before=before[p][2] if p in before else None,
            after=after[p][2] if p in after else None,
        )
        for p in sorted(changed)[:24]
    ]
    added = []
    windows = {}
    for p, cell in after.items():
        if (
            p.startswith("structure/facade/")
            and "/window" in p
            and cell[1] == "mullion"
        ):
            windows.setdefault(p.split("/")[3], []).append(cell)
    if any("/extra" in p and p not in before for p in changed):
        for unit in furniture_brief.units(current):
            path = unit["path"]
            if "/extra" not in path or path in old.index.nodes:
                continue
            prefix = path + "/"
            parts_here = [
                after[p] for p in changed if p.startswith(prefix) and p in after
            ]
            if not parts_here:
                continue
            lo, hi = [
                np.array(
                    [
                        extreme(c[j] + sign * c[j + 3] / 2 for c in parts_here)
                        for j in (3, 4)
                    ]
                )
                for extreme, sign in ((min, -1), (max, 1))
            ]
            posts = windows.get(path.split("/")[0], [])
            gap = min(
                (
                    float(
                        np.linalg.norm(
                            np.maximum(0, np.maximum(lo - v[3:5], v[3:5] - hi))
                        )
                    )
                    for v in posts
                ),
                default=None,
            )
            added.append(
                dict(
                    path=path,
                    kind=current.index.nodes[path]["kind"],
                    room=unit["room"],
                    centerM=[round(v, 3) for v in unit["centerM"]],
                    windowPostGapM=None if gap is None else round(gap, 3),
                )
            )
    return dict(unchangedFailures=carried, sampleFinishes=sample, addedUnits=added)


def attachment_gaps(boxes, room, items):
    """Measure floor-plan gaps for independently assigned furniture groups."""

    def limits(k):
        bounds = [v for p, v in boxes.items() if p.startswith(k + "/")]
        require(bounds, "参照家具或新增物件缺少实体")
        lo, hi = zip(*bounds)
        return np.min(lo, axis=0)[:2], np.max(hi, axis=0)[:2]

    if len({r.get("near") for r in items if r.get("near")}) < 2:
        return []
    result = []
    for offset, row in enumerate(items, 1):
        if near := row.get("near"):
            node = room["id"] + "/extra" + str(len(room.get("extras", [])) + offset)
            a, b = limits(near)
            x, y = limits(node)
            gap = float(np.linalg.norm(np.maximum(0, np.maximum(x - b, a - y))))
            require(
                gap <= 0.9,
                "同一房间多组邻近布置有间隔超过0.9米，请分开检查参照物、通道和空位",
            )
            result.append(dict(item=node, near=near, gapM=round(gap, 3)))
    return result


def localize_additions(changes, targets, nodes):
    # Copy a shared anchor only to its verified counterpart in each selected room.
    if len(targets) < 2:
        return
    anchors = {
        item["near"].rpartition("/")[0]
        for item in changes[targets[0]].get("add", [])
        if isinstance(item.get("near"), str)
    }
    if len(anchors) > 1:
        require(anchors == set(targets), "多间房请逐间给出参照物，或省略 near 统一布置")
        for rid in targets:
            # Some planners list one explicit attachment per room. Do not
            # multiply these room-scoped items again by the room count.
            changes[rid]["add"] = [
                row
                for row in changes[rid]["add"]
                if not isinstance(row.get("near"), str)
                or row["near"].rpartition("/")[0] == rid
            ]
    for rid in targets:
        for row in changes[rid].get("add", []):
            ref = row.get("near")
            if not ref:
                continue
            require(
                isinstance(ref, str)
                and ref in nodes
                and nodes[ref]["parentId"] in targets,
                "多间房的参照物必须是所选房间内的家具，自动靠近床头可省略 near",
            )
            local = rid + "/" + ref.rpartition("/")[2]
            require(
                local in nodes
                and nodes[local]["kind"] == nodes[ref]["kind"]
                and nodes[local]["parentId"] == rid,
                "多间房缺少同类对应家具，请分别指定或省略 near",
            )
            row["near"] = local


def piece_context(recipe, path):
    match = re.fullmatch(
        r"(level[0-9]+/room[0-9]+)/workbench([0-9]+)/piecePart([0-9]+)", path
    )
    if not match:
        return {}
    key, bench, number = match.groups()
    room = room_at(recipe, key) or {}
    piece = room.get("workroom", {}).get("piece", {})
    index = int(number)
    if (
        not 1
        <= index
        <= min(piece.get("stages", {}).get(bench, 0), len(piece.get("parts", [])))
    ):
        return {}
    return dict(
        selectedPiece=dict(
            path=path,
            workbench=int(bench),
            study=piece["name"],
            part=index,
            designLabel=piece["parts"][index - 1][0],
        )
    )


def refresh_support(data, obj, original, asset, old, current, changes):
    """Allow new independent pieces and finishes while retaining all prior solids."""
    children = [x for x in data["objects"] if x["parentId"] == obj["id"]]
    if not children or original.id == asset.id:
        return asset, False
    before = dict(zip(old.index.paths, old.cells, strict=True))
    after = dict(zip(current.index.paths, current.cells, strict=True))
    adding = any(p.get("add") or p.get("surface") for p in changes.values())
    require(
        changes
        and all(p and p.keys() <= {"color", "add", "surface"} for p in changes.values())
        and (before.keys() <= after.keys() if adding else before.keys() == after.keys())
        and all(
            a[:2] == after[k][:2] and a[3:] == after[k][3:] for k, a in before.items()
        ),
        "已有附着实物，请保留原有几何，仅调整饰面或追加独立陈设",
    )
    meshes = (original.mesh, asset.mesh)
    ranges = [m["components"]["spans"] for m in meshes]
    require(
        ranges[0].keys() <= ranges[1].keys()
        and ranges[1].keys() - ranges[0].keys() == after.keys() - before.keys(),
        "承载构件清单已变",
    )
    # Copy original coordinates in the new material order. This keeps each
    # material's vertex interval contiguous for subsequent floor rebuilds.
    from .geometry import Asset

    src, dst = [np.asarray(m["indices"]) for m in meshes]
    vertices, result = [np.reshape(m["positions"], (-1, 3)).copy() for m in meshes]
    for key in ranges[0]:
        (i, n), (j, count) = ranges[0][key], ranges[1][key]
        left, right = src[i : i + n], dst[j : j + count]
        require(
            n == count
            and np.allclose(vertices[left], result[right], rtol=0, atol=2e-6),
            "承载网格变化 " + key,
        )
        result[right] = vertices[left]
    for key, (i, n) in ranges[0].items():
        j = ranges[1][key][0]
        require(
            np.array_equal(result[dst[j : j + n]], vertices[src[i : i + n]]),
            "承载接触面未完整保留 " + key,
        )
    mesh = dict(asset.mesh, positions=result.ravel().tolist())
    asset = Asset(mesh, asset.tool, asset.parameters, asset.version)
    for child in children:
        record = child["geometry"].get("external", {}).get("support", {})
        require(
            record.get("host") == obj["id"] and record.get("assetRef") == original.id,
            "承载关系变化",
        )
        record["assetRef"] = asset.id
    return asset, True


def edit(flow, text, data, obj, path):
    from . import architecture
    from .composition.flow import propose

    target = obj["id"]
    prior_hash = digest(canonical(obj))
    prior = obj["geometry"]["architecture"]
    run = flow.run
    require(flow.builder is not None, "请在配置中检测 Blender，以重建所选构件")
    require(path != "retained", "原建筑外观已锁定，请选择室内构件")
    old = parts.restore(prior)
    nodes = old.index.nodes
    require(path in nodes, "所选构件已变化，请在层级中重新选择")
    original = flow.assets[obj["assetRef"]]
    actual = parts.binding(old, original.mesh)
    require(
        not original.mesh.get("components") or actual == original.mesh["components"],
        "旧构件与当前网格不一致，请重新打开项目",
    )
    room = room_at(prior, path)
    near = neighbors(nodes, path)
    children = [
        dict(n, materials=sorted({old.cells[i][2] for i in old.index.members(k)}))
        for k, n in nodes.items()
        if n["parentId"] == path
    ][:50]
    room_ids = {n["id"] for n in children if n["kind"] == "room"}
    if room:
        room_ids.add(path)
    inventory = {
        k: available
        for k in sorted(room_ids)
        if (
            available := stations.inventory(
                room_at(prior, k), old.repeat_limits.get(k.split("/")[0], 16)
            )
        )
    }
    sample = [old.cells[i] for i in old.index.members(path)]
    ctx = dict(
        intent=text,
        selected=nodes[path],
        **piece_context(prior, path),
        room=room,
        **(dict(stationInventory=inventory) if inventory else {}),
        children=children,
        furnishingColors=sorted(COLORS) if room_ids else [],
        floorFinish=prior["plan"].get("floor"),
        roomContents=[
            dict(id=k, name=n["name"])
            for k, n in nodes.items()
            if n["parentId"] in room_ids and n["kind"] != "fittings"
        ][:96],
        neighbors=[nodes[k] for k in near],
        **finish_brief.context(text, {c[2] for c in sample}),
        materials=sorted({c[2] for c in sample}),
        sizeM=prior["sizeM"],
        sampleCells=sample[:3],
        count=len(sample),
    )
    task = run.delegate(
        None,
        "构件编辑 · " + nodes[path]["name"],
        [target],
        data["settings"]["layoutRef"],
    )

    from .furnishing import COMPACT, LABELS, best_prefix, expand, named_wall

    wall = named_wall(text)
    feasible = {}
    off_wall = None
    concessions = {}
    requested_add = None
    station_goal = None
    concession = ""

    def plan(r, *, partial=False, relaxed=False, compact=False):
        nonlocal requested_add, off_wall, station_goal
        r.setdefault("related", [])
        r.setdefault("problem", "")
        if "change" not in r and set(r) <= {
            "color",
            "moveM",
            "scale",
            "bevelM",
            "surface",
            "add",
            "rooms",
            "layout",
            "detail",
            "fixture",
            "stations",
            "related",
            "problem",
        }:
            r = dict(related=r.pop("related"), problem=r.pop("problem"), change=r)
        fields(r, "change related problem")
        require(r["problem"] == "", "修改条件冲突 " + str(r["problem"])[:160])
        require(
            isinstance(r["change"], dict)
            and isinstance(r["related"], list)
            and len(r["related"]) <= 4,
            "构件指令无效",
        )
        change = dict(r["change"])
        targets = selected_children(path, children, text, change)
        selected = targets[0]
        # Preserve an explicit shelf arrangement even if the model echoed only the old fixture.
        if (
            room
            and selected == path
            and room["fixture"] == "archive"
            and "书架" in text
        ):
            if "整齐" in text and "不要整齐" not in text:
                change.setdefault("layout", "rows")
            if any(
                s in text
                for s in ("丰富细节", "各自的细节", "增加细节", "更多细节", "加些细节")
            ):
                change.setdefault("detail", True)
        changes = {
            key: change if key == selected else deepcopy(change) for key in targets
        }
        for other in r["related"]:
            fields(other, "path change")
            k = other["path"]
            require(
                isinstance(k, str) and k in near and k not in changes,
                "关联对象必须来自限定的邻接列表",
            )
            changes[k] = other["change"]
        for target_path, patch in changes.items():
            if (
                isinstance(patch, dict)
                and "add" in patch
                and room_at(prior, target_path)
            ):
                patch["add"] = expand(patch["add"])
        localize_additions(changes, targets, nodes)
        if station_goal and not partial:
            require(
                changes == station_goal,
                "不得自行缩减工位或变更范围，用户选择让步后才可调整",
            )
        recipe = deepcopy(prior)
        for k, patch in changes.items():
            try:
                apply(
                    recipe,
                    k,
                    patch,
                    wall=wall if k in targets and not relaxed else None,
                )
            except stations.NoFit:
                if (
                    partial
                    or len(changes) != 1
                    or station_goal
                    or requested_add
                    or not run.choose
                ):
                    raise
                station_goal = deepcopy(changes)
                goal = patch["stations"]
                existing = inventory[k][goal["kit"]]
                for count in range(min(goal["count"] - 1, 16), existing, -1):
                    if goal["pattern"] == "paired" and count % 2:
                        continue
                    try:
                        alternative_plan = plan(
                            dict(
                                change=dict(child=k, stations=dict(goal, count=count))
                            ),
                            partial=True,
                        )
                    except Invalid:
                        continue
                    note = f"「{nodes[k]['name']}」现有 {existing} 组，目标 {goal['count']} 组，可按原排列要求调整到 {count} 组，其余陈设不动"
                    concessions[note] = alternative_plan
                    break
                raise
            if "add" in patch and room_at(recipe, k):
                from .interiors import contrast

                floor = recipe["plan"].get("floor")
                if (
                    floor
                    and floor not in text.lower()
                    and finish_brief.FINISH_NAMES.get(floor, "") not in text
                    and not finish_brief.requested(text)
                ):
                    extras = room_at(recipe, k)["extras"]
                    contrast(extras[-len(patch["add"]) :], floor, text)
        finish_brief.check(text, [v["color"] for v in changes.values() if "color" in v])
        additive = (
            len(changes) == 1 and set(change) == {"add"} and room_at(prior, selected)
        )
        if compact:
            # Only the local alternative search can request a smaller item.
            require(
                partial and additive and len(change["add"]) == 1, "只能缩小新增的单件"
            )
            extra = room_at(recipe, selected)["extras"][-1]
            extra["compact"] = True
            change["compactSizeM"] = list(COMPACT[extra["kind"]])
        if not partial and requested_add:
            require(
                additive
                and (selected, [v["kind"] for v in change["add"]]) == requested_add,
                "保留初次申请的房间、物件种类和数量，仅调整位置，空间不足由用户选择",
            )
        try:
            c = parts.restore(recipe)
            boxes = preflight(c)
            for key, request in changes.items():
                if request.get("add") and (base_room := room_at(prior, key)):
                    attachment_gaps(boxes, base_room, request["add"])
        except Invalid:
            # Only shorten an already validated, additive, single-room request.
            # Every alternative must pass the same geometry and scope checks.
            if not partial and additive:
                requested_add = (selected, [v["kind"] for v in change["add"]])
                prefix = best_prefix(
                    change["add"],
                    max(feasible, default=0),
                    lambda rows: plan(
                        dict(change=dict(child=selected, add=rows)), partial=True
                    ),
                    wall,
                )
                if prefix:
                    feasible[prefix[0]] = prefix[1]
                if wall and not feasible and off_wall is None:
                    try:
                        off_wall = plan(
                            dict(change=dict(child=selected, add=change["add"])),
                            partial=True,
                            relaxed=True,
                        )
                    except Invalid:
                        pass
                if not feasible and not concessions and len(change["add"]) == 1:
                    row = change["add"][0]
                    kind = row["kind"]
                    if kind in COMPACT:
                        width, depth = COMPACT[kind]
                        for relax in (
                            [False, True] if wall and off_wall is None else [False]
                        ):
                            try:
                                candidate = plan(
                                    dict(change=dict(child=selected, add=[row])),
                                    partial=True,
                                    relaxed=relax,
                                    compact=True,
                                )
                            except Invalid:
                                continue
                            note = (
                                f"在原房间增设小型{LABELS[kind]}，宽 {width} 米、深 {depth} 米"
                                + ("，改用其他空位，无法保证靠墙" if relax else "")
                            )
                            concessions[note] = candidate
                            break
                    # Only a floor selection authorizes a different room on that
                    # floor. Never redirect an item linked to an existing unit.
                    if (
                        not (concessions or off_wall or row.get("near"))
                        and selected != path
                    ):
                        for other in children:
                            if other["kind"] != "room" or other["id"] == selected:
                                continue
                            try:
                                candidate = plan(
                                    dict(change=dict(child=other["id"], add=[row])),
                                    partial=True,
                                )
                            except Invalid:
                                continue
                            note = f"指定房间已满，改在同层「{other['name']}」增设{LABELS[kind]}，保留原房间全部陈设"
                            concessions[note] = candidate
                            break
            raise
        changed = parts.difference(old, c)
        if not changed and all(set(patch) == {"color"} for patch in changes.values()):
            finish_brief.unchanged(text, [patch["color"] for patch in changes.values()])
        for k, patch in changes.items():
            if request := patch.get("stations"):
                measured = stations.measure(c, room_at(recipe, k))
                prefix = k + "/" + request["kit"]
                require(
                    measured["count"] == request["count"]
                    and all(
                        p.startswith(prefix) for p in changed if parts.within(p, k)
                    ),
                    "实建工位数不符或会移动其他陈设，保留原房间",
                )
        require(
            changed
            and all(any(parts.within(k, root) for k in changed) for root in changes),
            "没有产生几何变化，请改用布局、细节、材质或尺寸",
        )
        require(
            all(any(parts.within(k, root) for root in changes) for k in changed),
            "实际变更超出计划，重新限定子树",
        )
        return recipe, c, changes, changed

    def alternative(exc):
        nonlocal concession, station_goal
        if not run.choose or not (feasible or off_wall or concessions):
            raise exc
        if station_goal:
            note, result = next(iter(concessions.items()))
            choice = run.alternative(
                "完整工位布局无法放入",
                "已核对房间边界、现有家具和几何冲突。可确认较少的组数，或返回恢复选项。",
                dict(partial=note, retry="返回，可重试或保留原场景"),
            )
            if choice != "partial":
                concessions.clear()
                station_goal = None
                raise exc
            concession = note
            run.warnings.append(note)
            return result
        n = max(feasible, default=0)

        names = "、".join(
            LABELS[k] if amount == 1 else f"{LABELS[k]} × {amount}"
            for k, amount in Counter(requested_add[1][:n]).items()
        )
        note = (
            f"本次可新增 {n}/{len(requested_add[1])} 件（{names}），保留已有物品"
            if n
            else "指定墙面没有足够的可用空间，可保留原有家具并在房间其他空位增设，无法保证靠墙"
        )
        offers = list(concessions.items())
        if feasible or off_wall:
            offers.append((note, feasible[n] if n else off_wall))
        options = {
            ("partial" if not j else "other" + str(j)): pair
            for j, pair in enumerate(offers)
        }
        choice = run.alternative(
            "房间剩余空间不足",
            "保留原陈设和房间边界时，完整方案未能通过几何检查。可先审阅实际能放入的部分。",
            dict({k: v[0] for k, v in options.items()}, retry="保留原场景，重新设计"),
        )
        if choice not in options:
            raise exc
        concession, result = options[choice]
        run.warnings.append(concession)
        return result

    recipe, c, changes, changed = propose(
        run,
        "A",
        "propose",
        GUIDE + finish_brief.GUIDE + (stations.GUIDE if inventory else ""),
        ctx,
        plan,
        alternative=alternative,
        recovery_title="选中构件的修改尚未通过，原场景已保留",
    )
    reviews = []
    bounds = preflight(c) if any(v.get("add") for v in changes.values()) else {}
    for i, (k, patch) in enumerate(changes.items()):
        owner = run.part(
            task, target, "owner" + str(i), "责任审核 · " + nodes[k]["name"]
        )
        subset = sorted(p for p in changed if parts.within(p, k))
        if len(changes) > 1 and patch.get("add"):
            run.log(
                "room_additions",
                room=k,
                requested=[a["kind"] for a in patch["add"]],
                cells=len(subset),
            )
        require(subset, "关联节点没有变化")
        review = run.ask(
            "E",
            "propose",
            REVIEW
            + (
                " 用户已选 partial，仅按 partial 中列明的让步审核，仍须核对种类、其他位置要求与原有陈设。"
                if concession
                else ""
            ),
            dict(
                intent=text,
                selected=path,
                jointPlan={
                    key: (
                        dict(checkedSeparately=True)
                        if key != k
                        and len(changes) > 1
                        and patch.get("add")
                        and parts.within(key, path)
                        and parts.within(k, path)
                        else v
                    )
                    for key, v in changes.items()
                },
                scope=k,
                scopeName=nodes[k]["name"],
                **piece_context(prior, k),
                related=not parts.within(k, path),
                change=patch,
                **(
                    dict(
                        originalGroups=inventory.get(k),
                        stationsBuilt=stations.measure(c, room_at(recipe, k)),
                    )
                    if patch.get("stations")
                    else {}
                ),
                changedCells=len(subset),
                attachments=attachment_gaps(bounds, room_at(prior, k), patch["add"])
                if patch.get("add") and room_at(prior, k)
                else [],
                addedHere=dict(
                    Counter(
                        v["kind"]
                        for v in (room_at(recipe, k) or {}).get("extras", [])[
                            len((room_at(prior, k) or {}).get("extras", [])) :
                        ]
                    )
                ),
                sample=subset[:5],
                collision="pass",
                **({"partial": concession} if concession else {}),
            ),
            owner,
        )
        fields(review, "approved reason")
        require(
            review["approved"] is True and isinstance(review["reason"], str),
            "责任 E 未通过该变更 " + str(review["reason"])[:160],
        )
        reviews.append(
            dict(
                path=k,
                reason=review["reason"][:160],
                external=not parts.within(k, path),
            )
        )
        run.deliver(
            owner,
            owner.brief(),
            {next(iter(owner.scope)): digest(canonical([patch, subset]))},
            uid(),
        )
    require(
        flow.confirm(
            dict(
                target=target,
                component=nodes[path]["name"],
                scope=path,
                after=changes,
                affected=len(changed),
                **(dict(acceptedAlternative=concession) if concession else {}),
                reviews=reviews,
            )
        ),
        "修改已取消",
    )
    asset, slots, evidence = architecture.realize(c, flow.builder, run.active)
    touched = {
        v[0]
        for source in (old, c)
        for p, v in zip(source.index.paths, source.cells)
        if any(parts.within(p, k) for k in changes)
    }
    locked = sorted(set(prior["evidence"]["layers"]) - touched)
    if locked:
        asset = architecture.preserve(original, asset, slots, locked)
        for layer in locked:
            evidence["layers"][layer] = prior["evidence"]["layers"][layer]
    asset = parts.attach(c, asset)
    from .inherited import carry

    asset, slots = carry(obj, original, recipe, asset, slots)
    asset, rebound = refresh_support(data, obj, original, asset, old, c, changes)
    require(
        asset.id != original.id or slots != obj["materialSlots"],
        "已达到当前构造可用的细节上限",
    )
    recipe.update(componentVersion=parts.VERSION, evidence=evidence)
    furniture_brief.report(c, recipe, run)
    obj.update(
        assetRef=asset.id,
        materialSlots=slots,
        geometry=dict(type="instance", architecture=recipe),
    )
    flow.assets[asset.id] = asset
    known = table(data["materials"])
    data["materials"].extend(surface(v) for v in slots if v not in known)
    details = dict(
        path=path,
        **piece_context(prior, path),
        actual=edit_measurements(old, c, prior["evidence"], evidence, changed),
        operations=changes,
        changedCells=len(changed),
        lockedLayers=locked,
        outsidePlanChanged=0,
        reviewed=reviews,
        counts=dict(c.counts),
        blocked=evidence["blocked"],
        overlaps=evidence["overlaps"],
    )
    if concession and requested_add:
        accepted = next(iter(changes.values()))["add"]
        details["acceptedAlternative"] = dict(
            note=concession,
            requestedCount=len(requested_add[1]),
            acceptedCount=len(accepted),
            acceptedKinds=[r["kind"] for r in accepted],
        )
    if concession and station_goal:
        details["acceptedAlternative"] = dict(
            note=concession, requested=station_goal, accepted=changes
        )
    if room:
        details["room"] = room_at(recipe, path)
        details["tools"] = evidence["rooms"].get(path, {}).get("tools", [])
        details["furnitureCentersM"] = [
            row[3:6]
            for k, row in zip(c.index.paths, c.cells)
            if parts.within(k, path) and (k.endswith("/shelf1") or k.endswith("/desk1"))
        ][:24]
    refresh = None
    if rebound:
        refresh = dict(host=target, before=prior_hash, after=digest(canonical(obj)))
        details["supportRefresh"] = dict(
            host=target,
            geometry="original vertices",
            childChange="support.assetRef only",
        )
    flow.component_evidence = details
    run.log("component_check", **details)
    run.deliver(task, task.brief(), {target: asset.id}, uid())
    return Scene(data, flow.assets, support_refresh=refresh), True
