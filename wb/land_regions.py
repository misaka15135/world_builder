"""LandRegions-2. Contiguous component spans over a single WIR-C2 terrain, ENU metres."""

from copy import deepcopy

import numpy as np

from . import (
    components,
    contour_farm,
    land_fittings,
    nature_low,
    open_land,
    planting,
    stand_design,
)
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


def build(plan, shape, areas, seed, water="water", *, version=VERSION, audit_low=None):
    from .nature_space import relocate

    layers = {}
    require(version in (LEGACY, VERSION), "未知的地表分区版本")
    inputs = nature_low.prepare(areas, plan, shape, version, audit_low)
    _, measurements = open_land.landscape(
        plan, shape, inputs, seed, layers=layers, trails=version == VERSION
    )
    for i, area in enumerate(areas):
        budget = (inputs[i].get("habitat") or {}).get("_lowBudget")
        if isinstance(budget, nature_low.Budget) and budget.river_size:
            nature_low.river_cover(
                layers[f"land{i + 1}"], inputs[i], seed, measurements
            )
        moves = (area.get("habitat") or {}).get("relocation")
        if moves is not None:
            key = f"land{i + 1}"
            layers[key], _ = relocate(layers[key], moves, plan["size"])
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


def recolor_water(asset, slots, old, color):
    """Reuse a verified leading water layer. Shared slots require normal repacking."""
    mesh = asset.mesh
    start, count = mesh["components"]["spans"]["water"]
    if start != 0 or not count or not slots or slots[0] != old["waterColor"]:
        return None
    parts = [part for part in mesh["parts"] if part["first"] < count]
    if (
        any(part["slot"] != 0 for part in parts)
        or sum(part["count"] for part in parts) != count
        or any(part["slot"] == 0 for part in mesh["parts"][len(parts) :])
        or color in slots[1:]
    ):
        return None
    indices = mesh["indices"][:count]
    end = (max(indices) + 1) * 3
    layer = dict(
        indices=indices,
        positions=mesh["positions"][:end],
        normals=mesh["normals"][:end],
        parts=parts,
    )
    source_id = digest(canonical(layer))
    if digest(canonical([source_id, [slots[0]]])) != old["signatures"]["water"]:
        return None
    state = dict(old, waterColor=color, signatures=dict(old["signatures"]))
    state["signatures"]["water"] = digest(canonical([source_id, [color]]))
    unchanged(old, state, "water")
    return asset, [color, *slots[1:]], state


def _select_layer(run, task, ctx, path, index, obj, old, source):
    """Lock E's scope before accepting a build or any correction."""
    from .composition.flow import propose

    current, text = ctx["current"], ctx["intent"]
    allowed = nature_low.available(
        current, source["plan"], source["shape"], old["version"]
    )
    limit = (
        ""
        if allowed
        else nature_low.limitation(current, source["plan"], source["shape"])
    )
    scope = propose(
        run,
        "E",
        "propose",
        nature_low.SELECT,
        dict(ctx, lowLayers=allowed, lowLimit=limit),
        lambda row: nature_low.selection(row, text),
        task,
        recovery_title="E · 修改层",
    )
    run.log("nature_layer_selected", task=task.id, path=path, scope=scope)
    require(
        scope["layer"] != "unsupported",
        "无法独立实施本次修改，保留原稿。" + (limit or scope["reason"]),
    )
    ctx["scope"] = scope
    if scope["layer"] == "region":
        return
    targets = list(nature_low.LAYERS) if scope["layer"] == "both" else [scope["layer"]]
    require(
        set(targets) <= set(allowed),
        "本区无法独立编辑所选低层，保留原稿。"
        + (limit or "已有层仅含 " + "、".join(allowed)),
    )
    original, baseline = build(
        source["plan"],
        source["shape"],
        old["areas"],
        source["seed"],
        old["waterColor"],
        version=old["version"],
        audit_low=index,
    )
    prior, materials = original.pack("terrain", "openland")
    require(
        prior.id == obj["assetRef"]
        and materials == obj["materialSlots"]
        and baseline["signatures"] == old["signatures"],
        "源实物与分区记录不符，无法验证低层隔离，保留原稿",
    )
    # A trailViewM point is a tuple in memory and a JSON array in saved WIR.
    require(
        canonical(baseline["measurements"]) == canonical(old["measurements"]),
        "源实物的地表或步道实测与保存记录不符，保留原稿",
    )
    ctx.update(
        targets=targets,
        currentScale=nature_low.scales(current),
        before=nature_low.measure(original, index),
    )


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
    ctx = dict(
        intent=text,
        selected=nodes[path],
        current=current,
        measured=old["measurements"]["regions"][index] if index is not None else None,
    )
    if index is not None:
        _select_layer(run, task, ctx, path, index, obj, old, source)
    targets = ctx.get("targets", [])
    scope = ctx.get("scope")
    unchanged_replies = set()

    def check(row):
        areas = deepcopy(old["areas"])
        water = old["waterColor"]
        extra = (
            " growth"
            if current.get("habitat") and isinstance(row, dict) and "growth" in row
            else ""
        )
        if not targets:
            fields(
                row, "color problem" if index is None else "use detail problem" + extra
            )
            require(
                isinstance(row["problem"], str) and len(row["problem"]) <= 180,
                "请简述未实现项",
            )
        if targets:
            after = areas[index] = nature_low.revise(
                current, row, targets, scope["direction"]
            )
        elif index is None:
            water = row["color"]
            require(water in WATER, "仅支持调整主水面色调")
            after = dict(color=water)
        else:
            require(
                row["use"] in open_land.USES and row["use"] != "yard",
                "选择一种允许的地表用途",
            )
            detail = planting.validate(
                open_land.check_detail(row["detail"]), row["use"]
            )
            after = areas[index] = dict(current, use=row["use"], detail=detail)
            stand_design.revise(current, after, row.get("growth"))
        if after == current:
            signature = digest(canonical(row))
            repeated = signature in unchanged_replies
            unchanged_replies.add(signature)
            same = "color" if index is None else "use、detail"
            if row.get("growth"):
                same += "、" + "、".join("growth." + k for k in sorted(row["growth"]))
            require(
                False,
                ("重复提交同一无变化方案。" if repeated else "本区设计没有变化。")
                + same
                + " 与当前分区相同，未执行重建。仅提交有依据的实际改动，不能越层替代。",
            )
        if index is None:
            reuse = recolor_water(
                flow.assets[obj["assetRef"]], obj["materialSlots"], old, water
            )
            if reuse:
                run.log("water_material_only", mesh=obj["assetRef"])
                return *reuse, after, row["problem"], None
        run.stage = "重建地表并核对其他区域"
        model, state = build(
            source["plan"],
            source["shape"],
            areas,
            source["seed"],
            water,
            version=old["version"],
            audit_low=index if targets else None,
        )
        audit = None
        if targets:
            observed = nature_low.measure(model, index)
            nature_low.verify(ctx["before"], observed, targets, scope["direction"])
            audit = dict(
                version=nature_low.VERSION,
                scope=scope,
                before=ctx["before"],
                after=observed,
                targets=targets,
                scale=nature_low.scales(after),
            )
        asset, colors = model.pack("terrain", "openland")
        unchanged(old, state, path)
        if audit:
            audit.update(
                frame="WIR-C2 ENU m rad",
                objectId=target,
                region=path,
                sourceAsset=obj["assetRef"],
                candidateAsset=asset.id,
                protectedRegions={
                    k: v for k, v in state["signatures"].items() if k != path
                },
            )
            run.log("nature_layer_verified", task=task.id, path=path, audit=audit)
        return asset, colors, state, after, row.get("problem", ""), audit

    guide = (
        '只改主水面材质，返回 {"color":"water","problem":""}。color 可选 water、teal、navy、blue。无法调整河道位置和宽度，未实现项列入 problem。'
        if index is None
        else EDIT
        + open_land.FIELDS
        + open_land.DETAIL
        + land_fittings.COVER
        + planting.GUIDE
        + (stand_design.EDIT if current.get("habitat") else "")
    )
    asset, slots, state, after, problem, audit = propose(
        run,
        "E",
        "build",
        nature_low.EDIT if targets else guide,
        ctx,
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
        landRegion=path,
        original=current,
        actual=after,
        measured=state["measurements"]["regions"][index] if index is not None else None,
        otherRegionsUnchanged=True,
    )
    if audit:
        flow.component_evidence["lowDensity"] = audit
    run.deliver(task, task.brief(), {target: asset.id}, uid())
    return Scene(data, flow.assets), True


def district_owner(data, selected):
    """Only independently reserved single sites have an authoritative editable boundary."""
    if selected["kind"] not in ("item_land", "group"):
        return None
    target = selected
    if selected["kind"] == "group":
        children = [o for o in data["objects"] if o["parentId"] == selected["id"]]
        if len(children) != 1 or children[0]["kind"] != "item_land":
            return None
        target = children[0]
    src = data["settings"].get("parametric") or {}
    blocks = (src.get("settlement") or src.get("relief") or {}).get("openBlocksM", [])
    for i, (block, area, report) in enumerate(
        zip(blocks, src.get("openAreas", []), src.get("openEvidence", []))
    ):
        if report.get("objectId") == target["id"] and report.get("plots") == 1:
            saved = target["geometry"].get("districtLand", {})
            return (
                target,
                i,
                block,
                saved.get("area", area),
                saved.get("measured", report),
            )


def edit_district(flow, text, data, selected, obj, i, block, current, report):
    from . import object_edit
    from .composition.flow import KeepExisting, propose

    run = flow.run
    target = obj["id"]
    src = data["settings"]["parametric"]
    x0, y0, x1, y1 = block
    width, depth = x1 - x0 - 0.8, y1 - y0 - 0.8
    task = run.delegate(
        None, "局部用地 · " + obj["name"], [target], data["settings"]["layoutRef"]
    )
    guide = (
        '只修改这块独立场地，保留位置、面积和其他分区。返回 {"use":"用途","detail":{},"problem":""}。detail 返回修改后的完整设计，未指定字段保持原值。不能实现的要求必须写入 problem。全部可满足时 problem 必须为空，删除用户明确要求取消的设施不算缺项，不要在 problem 描述已完成的操作。'
        '若仅整体平移、旋转、缩放或者替换材质，单独返回 {"instance":true}。'
        + open_land.FIELDS
        + open_land.DETAIL
        + contour_farm.GUIDE
        + planting.GUIDE
        + land_fittings.COVER
        + " 也可选 yard 表示空场、围合场地或露天生产用地，带围栏时必须使用 yard。"
        + land_fittings.YARD
        + " 以上是 detail 的字段规则，最终只返回 use、detail、problem 三项。use 使用用途英文代码，不能是子类型或植物名称，果园写 orchard。未要求改名，无需另写 name。"
    )

    def check(row):
        if row == dict(instance=True):
            return None
        fields(row, "use detail problem")
        use = row["use"]
        require(
            use in open_land.USES
            and isinstance(row["problem"], str)
            and len(row["problem"]) <= 220,
            "use 只写英文代码 "
            + ", ".join(open_land.USES)
            + "，problem 写不超过220字的字符串，已满足填空字符串",
        )
        detail = (open_land.check_yard if use == "yard" else open_land.check_detail)(
            row["detail"]
        )
        require(
            use == "yard" or detail.get("edge", "open") == "open",
            "带围护的场地须使用 yard",
        )
        planting.validate(detail, use)
        after = dict(current, use=use, detail=detail)
        tr = obj["transform"]
        available = data["settings"]["sizeM"][2] - tr["translationM"][2]
        model, stats = open_land.district(
            after,
            src["seed"] + i,
            width,
            depth,
            clearance=max(8, available / tr["scale"][2]),
        )
        contour_farm.scaled(stats, obj["transform"]["scale"][2])
        from . import shore_land

        if after.get("bank") in shore_land.LABELS:
            bank = after["bank"]
            water = shore_land.sources(
                src.get("settlement") or src["relief"], data["settings"]["sizeM"]
            )[bank]
            stats.update(
                shore_land.evidence(model, ((x0 + x1) / 2, (y0 + y1) / 2), water, bank)
            )
        asset, slots = model.pack(f"open_{i}", "compose")
        require(
            after != current
            and (asset.id != obj["assetRef"] or slots != obj["materialSlots"]),
            "实际场地未改变，请改用能建造的设计",
        )
        return after, asset, slots, stats, row["problem"]

    result = propose(
        run,
        "E",
        "build",
        guide,
        dict(intent=text, area=current, sizeM=[width, depth], measured=report),
        check,
        task,
        recovery_title="E · 调整所选场地",
    )
    if result is None:
        run.deliver(task, task.brief(), {target: obj["assetRef"]}, uid())
        if selected is not obj:
            return object_edit.group(flow, text, data, selected)
        return object_edit.edit(flow, text, data, obj, flow.assets[obj["assetRef"]])
    after, asset, slots, stats, problem = result
    if problem:
        decision = run.alternative(
            "场地仅能完成部分要求",
            problem,
            dict(partial="审阅可实施的场地改动", keep="保留原场景与输入"),
        )
        if decision != "partial":
            raise KeepExisting(problem)
        run.warnings.append(problem)
    require(
        flow.confirm(
            dict(
                target=selected["id"],
                members=[target],
                scope=obj["name"],
                before=current,
                after=after,
                measured=stats,
            )
        ),
        "修改已取消",
    )
    updated = {
        k: report[k]
        for k in ("name", "zone", "plots", "areaM2", "centersM", "objectId")
    }
    updated.update(stats, use=after["use"])
    triangles = len(asset.mesh["indices"]) // 3 + sum(
        len(flow.assets[o["assetRef"]].mesh["indices"]) // 3
        for o in data["objects"]
        if o["assetRef"] and o["id"] != target
    )
    require(triangles <= 3000000, "城市网格超出总预算")
    flow.assets[asset.id] = asset
    state = dict(version="DistrictLand-1", area=after, measured=updated)
    obj.update(
        assetRef=asset.id,
        materialSlots=slots,
        geometry=dict(type="instance", districtLand=state),
    )
    known = table(data["materials"])
    data["materials"].extend(surface(s) for s in slots if s not in known)
    flow.component_evidence = dict(
        landRegion=target,
        original=current,
        actual=after,
        measured=updated,
        otherRegionsUnchanged=True,
    )
    run.deliver(task, task.brief(), {target: asset.id}, uid())
    writes = None if selected is obj else {target: digest(canonical(obj))}
    return Scene(data, flow.assets, writes), True
