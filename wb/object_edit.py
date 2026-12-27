"""Single instance edits. Protected public interfaces remain fixed."""

from math import atan2, radians

from . import finish_brief, part_finish
from .common import Invalid, fields, number, require, uid, vector
from .composition import flow as composition
from .composition import grain, revision
from .parametric.kit import EDIT_COLORS, surface
from .scene import Scene, table, trs

GUIDE = """只改指定实例。返回 current 完整字段，保留 tool、parameters、fixedDrop 和未指定属性。color为主材质，secondary为其他材质完整有序列表。position是局部绝对坐标，z不变。turnDeg为绕Z轴的相对角度（逆时针为正），resize是等比倍数0.25到4。仅canMove时可移动旋转缩放。仅当canRemodel为真且用户要求重新设计构造细节时置remodel=true，由E单独重建，其他属性不动。不能满足时写明problem。"""


def edit(flow, text, data, o, a):
    run = flow.run
    target = o["id"]
    movable = o["kind"] not in (
        "floor",
        "wall",
        "ceiling",
        "river",
        "hillside",
        "road",
        "bridge",
        "landing",
        "ferry",
        "approach",
    )
    from . import group_edit, static_building

    can_fit = not static_building.protects_interior(text) and static_building.building(
        o, data["settings"].get("generator"), text
    )
    interior_guide = (
        ' 如果用户意图是给所选建筑增设室内空间、陈设或分层用途，单独返回 {"fitInterior":"逐字摘录要求室内改造的原文"}。'
        "这是保留外壳、另行确认的室内设计能力，与 canRemodel 无关。不适用于室外附属物、外观或仅移动对象。"
        if can_fit
        else ""
    )

    source = data["settings"].get("parametric", {})
    form = (
        group_edit.source(source, o, a)
        if o["kind"] in ("item_tower", "item_landmark") or "envelope" in o["geometry"]
        else None
    )
    exterior_guide = (
        """
选中了一栋具有翼楼配方的建筑。当修改建筑外观时仅返回 {"exterior":["shape"]}，只列用户要求改变的属性。shape 仅屋顶造型，roof 仅屋顶材质，main 墙色，trim 饰线颜色，window 窗色，detail 立面构造，bays 开间数，heightFactor 普通楼房高度倍数，blade 只改水轮所有叶斗或风车帆布材质，保留轮辐、主轴和外墙。未要求的字段严禁加入。若只要求整体变换则沿用 current 格式。
"""
        if form
        else ""
    )
    if form and form["recipe"].get("version") == "Farmstead-1":
        can_fit = False
        interior_guide = ""
        exterior_guide += ' 这是有专用内部的建筑，禁止替换内部。改变每侧畜栏、料斗或旅店客房开间数时返回 {"exterior":["bays"]}，与该房间配套的隔栏、床或饲槽同步调整。保留门口、主体大小和侧向。只支持 bays、main、trim、roof 及已有窗玻璃的 window。'
    key = o["kind"].removeprefix("item_")
    ops = o["geometry"].get("program", source.get("programs", {}).get(key))
    parts = (
        part_finish.menu([o], {o["assetRef"]: a})
        if not form and o.get("assetRef")
        else {}
    )
    if parts and revision.independent(data, o) and revision.part_removal(text, parts):
        raise composition.KeepExisting(
            "已保留完整物件。当前家具可单独改部件材质，暂不支持拆除部件。"
        )
    if o["geometry"].get("partColors"):
        ops = None
    tr = o["transform"]
    spatial_guide, spatial = (
        revision.nearby(data, flow.assets, o, text)
        if revision.spatial_request(data, o, text)
        else ("", {})
    )
    base = dict(
        tool=a.tool,
        parameters=a.parameters,
        color=o["materialSlots"][0],
        secondary=o["materialSlots"][1:],
        position=tr["translationM"],
        turnDeg=0,
        resize=1,
        remodel=False,
        fixedDrop=True,
        problem="",
    )

    def check(p):
        if spatial and ("place" in p or "copy" in p or "remove" in p):
            answer = {k: v for k, v in p.items() if k != "problem" or v}
            require(len(answer) == 1, "增减实例或按参照物移动须单独执行")
            action, request = next(iter(answer.items()))
            require(
                action == "place" or action in spatial["allowedMembership"],
                "未明确要求增减实例",
            )
            if action == "remove":
                require(
                    isinstance(request, str)
                    and request in text
                    and revision.requested(request, revision._REMOVE),
                    "请摘录明确移除所选整件的用户原文",
                )
                return revision.Change.propose(data, o, action)
            position, relation = revision.Layout(data, flow.assets, o).solve(
                request, action == "copy"
            )
            if action == "copy":
                return revision.Change.propose(data, o, action, position, relation)
            require(position != base["position"], "所选物件已在这一位置")
            return dict(base, position=position, relation=relation)
        if parts and "finishes" in p:
            return part_finish.check(text, p, parts)
        if can_fit and set(p) == {"fitInterior"}:
            quote = p["fitInterior"]
            require(
                isinstance(quote, str) and quote.strip() and quote in text,
                "室内改造须提供用户原文",
            )
            return p
        if form and set(p) == {"exterior"}:
            return group_edit.scope(
                dict(kinds={o["kind"]: p["exterior"]}, problem=""), {o["kind"]: [o]}
            )
        if set(p) == {"current"}:
            p = p["current"]
        require(isinstance(p, dict), "修改需要对象参数")
        p = {**base, **p}
        fields(p, " ".join(base))
        require(p["problem"] == "", "无法修改 " + str(p["problem"])[:240])
        require(
            p["parameters"] == a.parameters
            and p["tool"] == a.tool
            and p["fixedDrop"] is True
            and number(p["turnDeg"], -360, 360)
            and number(p["resize"], 0.25, 4)
            and vector(p["position"])
            and p["position"][2] == base["position"][2]
            and isinstance(p["secondary"], list)
            and len(p["secondary"]) == len(base["secondary"])
            and all(
                isinstance(c, str) and (c in EDIT_COLORS or c == old)
                for c, old in zip([p["color"], *p["secondary"]], o["materialSlots"])
            )
            and (
                movable
                or all(p[k] == base[k] for k in ("position", "turnDeg", "resize"))
            )
            and type(p["remodel"]) is bool
            and (
                not p["remodel"]
                or isinstance(ops, list)
                and all(p[k] == base[k] for k in p if k != "remodel")
            ),
            f"保持原工具、参数与高度，secondary 必须恰有 {len(base['secondary'])} 项。仅改单个部位请用 finishes。"
            if parts
            else "参数越界，公共路线只允许换材质，重建构造须单独执行",
        )
        finish_brief.check(
            text,
            [
                c
                for c, old in zip([p["color"], *p["secondary"]], o["materialSlots"])
                if c != old
            ],
        )
        if p == base:
            finish_brief.unchanged(text, o["materialSlots"])
        require(p != base, "无实际变化")
        return p

    plan = composition.propose(
        run,
        "A",
        "propose",
        GUIDE
        + spatial_guide
        + exterior_guide
        + interior_guide
        + finish_brief.GUIDE
        + (part_finish.GUIDE if parts else "")
        + (
            " 本项为固定场地，只调整对应色槽。按 surfaces 列出的实际部位和材料定位。地板只改表层，保留下面的基层；水体只改水面，保留波纹；墙面注意保留窗格与装饰线。"
            if not movable
            else ""
        ),
        dict(
            intent=text,
            target=target,
            current=base,
            **spatial,
            exteriorForm=form,
            **finish_brief.context(text, o["materialSlots"]),
            name=o["name"],
            canMove=movable,
            canRemodel=isinstance(ops, list),
            **({"parts": parts} if parts else {}),
            surfaces=[
                dict(
                    slot=i,
                    finish=c,
                    parts=list(
                        dict.fromkeys(
                            p["name"]
                            for p in getattr(a, "mesh", {}).get("parts", [])
                            if p["slot"] == i
                        )
                    )[:18],
                )
                for i, c in enumerate(o["materialSlots"])
            ][:32],
            transform=tr,
            sizeM=data["settings"]["sizeM"],
        ),
        check,
        recovery_title="A · 修改所选对象",
    )
    if isinstance(plan, revision.Change):
        return plan.execute(flow, data, o)
    if "finishes" in plan:
        return part_finish.apply(flow, data, o, [o], parts, plan["finishes"])
    if "fitInterior" in plan:
        return upgrade(flow, text, data, o, a)
    if "kinds" in plan:
        return group_edit.edit(flow, text, data, o, {o["kind"]: [o]}, plan["kinds"])
    relation = plan.pop("relation", None)
    dirty = [k for k in base if plan[k] != base[k]]
    require(
        flow.confirm(
            dict(
                target=target,
                name=o["name"],
                before={k: base[k] for k in dirty},
                after={k: plan[k] for k in dirty},
                scope="仅修改当前实例，保留同源实例",
                **({"relation": relation} if relation else {}),
            )
        ),
        "修改已取消",
    )
    task = run.delegate(
        None, "局部调整 " + target, [target], data["settings"]["layoutRef"]
    )
    if plan["remodel"]:
        spec = next(it for it in source["plan"]["items"] if it["id"] == key)
        specs = {key: dict(spec, count=1)}
        program, shapes = composition.propose(
            run,
            "E",
            "build",
            composition.BUILD
            + " 只修改这个实例，保留关键特征和外廓，按 intent 修改原程序。",
            dict(
                intent=text, specs=specs, previousProgram=ops, required=spec["features"]
            ),
            lambda r: composition.compile_group(r, specs, run.check),
            task,
        )
        new, slots = shapes[key]
        require(new.id != a.id, "重建未产生实际变化")
        flow.assets[new.id] = new
        o.update(assetRef=new.id, geometry=dict(type="instance", program=program[key]))
    else:
        answer = run.ask(
            "E",
            "build",
            '复核单对象范围，只返回 {"object_id":"所选编号","tool":"原工具","parameters":{...}}，逐项复制 after.parameters。',
            dict(
                target=target, after=plan, original=base, read_only=data["constraints"]
            ),
            task,
        )
        require(
            answer == dict(object_id=target, tool=a.tool, parameters=a.parameters),
            "目标或参数越界",
        )
        slots = [plan["color"], *plan["secondary"]]
        if o["kind"] == "floor" and "uv0" in a.mesh:
            for part in a.mesh["parts"]:
                if part["name"] == "木地板":
                    slot = part["slot"]
                    slots[slot] = grain.boards(slots[slot])
        tr["translationM"] = plan["position"]
        if relation:
            flow.component_evidence = dict(
                relation=relation,
                previousPositionM=base["position"],
                positionM=plan["position"],
                onlyPositionChanged=True,
            )
        if plan["turnDeg"]:
            yaw = 2 * atan2(*tr["rotationXyzw"][2:]) + radians(plan["turnDeg"])
            tr["rotationXyzw"] = trs(plan["position"], yaw)["rotationXyzw"]
        tr["scale"] = [v * plan["resize"] for v in tr["scale"]]
    o["materialSlots"] = slots
    known = table(data["materials"])
    data["materials"].extend(surface(c) for c in sorted(set(slots) - known.keys()))
    run.deliver(task, task.brief(), {target: o["assetRef"]}, uid())
    return grain.bind(Scene(data, flow.assets)), True


def group(flow, text, data, obj):
    """Separate parent poses from scoped instance edits."""
    import numpy as np

    from . import group_edit
    from .scene import matrix

    run = flow.run
    target = obj["id"]
    children = [o for o in data["objects"] if o["parentId"] == target]
    require(
        target.startswith("group_")
        and obj["parentId"] == data["rootId"]
        and children
        and all(c["kind"].startswith("item_") and c["assetRef"] for c in children),
        "只能移动独立原型组",
    )
    tr = obj["transform"]
    groups = group_edit.families(children)
    parts = part_finish.menu(children, flow.assets)
    centre = np.mean([c["transform"]["translationM"] for c in children], axis=0)
    centre[2] = 0

    def check(r):
        if parts and "finishes" in r:
            return part_finish.check(text, r, parts)
        if "kinds" in r:
            return group_edit.group_scope(r, groups, text)
        fields(r, "moveM turnDeg problem")
        require(
            r["problem"] == ""
            and vector(r["moveM"], 2)
            and number(r["turnDeg"], -360, 360)
            and (any(r["moveM"]) or r["turnDeg"] % 360),
            "请指定这组实例的平面位移或转角",
        )
        return r

    plan = composition.propose(
        run,
        "A",
        "propose",
        group_edit.SCOPE + (part_finish.GUIDE if parts else ""),
        dict(
            intent=text,
            target=target,
            name=obj["name"],
            count=len(children),
            **(dict(parts=parts, **finish_brief.context(text)) if parts else {}),
            families={
                k: dict(
                    count=len(rows),
                    example=rows[0]["name"],
                    names=list(dict.fromkeys(r["name"] for r in rows))[:10],
                )
                for k, rows in groups.items()
            },
            transform=tr,
        ),
        check,
        recovery_title="A · 选择需要修改的组内成员",
    )
    if "finishes" in plan:
        return part_finish.apply(flow, data, obj, children, parts, plan["finishes"])
    if "kinds" in plan:
        return group_edit.edit(flow, text, data, obj, groups, plan["kinds"])
    task = run.delegate(
        None, "原型组变换 " + target, [target], data["settings"]["layoutRef"]
    )
    approval = run.ask(
        "E",
        "propose",
        '审核本组移动范围，返回 {"approved":true}。不得改变组外实例。',
        dict(intent=text, after=plan, descendants=[c["id"] for c in children]),
        task,
    )
    require(approval == {"approved": True}, "负责该组的 E 未通过变换")
    require(
        flow.confirm(
            dict(
                target=target,
                after=plan,
                scope=f"组内 {len(children)} 个实例随组变换，保持局部坐标",
            )
        ),
        "修改已取消",
    )
    yaw = 2 * atan2(*tr["rotationXyzw"][2:]) + radians(plan["turnDeg"])
    after = trs([0, 0, 0], yaw)
    after["translationM"] = (
        matrix(tr)[:3, :] @ np.r_[centre, 1]
        - matrix(after)[:3, :3] @ centre
        + [*plan["moveM"], 0]
    ).tolist()
    obj["transform"] = after
    run.deliver(task, task.brief(), {target: after}, uid())
    flow.component_evidence = dict(
        group=target, descendants=len(children), transform=after
    )
    return Scene(data, flow.assets), True


def finish_part(flow, text, data, obj, asset, path):
    from .components import mesh_tree, within

    tree = mesh_tree(asset.mesh)
    nodes = table(tree["nodes"])
    require(path in nodes, "所选部件已变化")
    spans = [str(start) for k, (start, _) in tree["spans"].items() if within(k, path)]
    target = obj["id"]
    task = flow.run.delegate(
        None, "部件饰面 " + nodes[path]["name"], [target], data["settings"]["layoutRef"]
    )
    colors = obj["geometry"].setdefault("partColors", {})
    current = {
        str(p["first"]): colors.get(str(p["first"]), obj["materialSlots"][p["slot"]])
        for p in asset.mesh["parts"]
        if str(p["first"]) in spans
    }

    def check(r):
        fields(r, "color problem")
        require(
            r["problem"] == ""
            and isinstance(r["color"], str)
            and r["color"] in EDIT_COLORS,
            "此类网格部件支持独立修改材质",
        )
        finish_brief.check(text, [r["color"]])
        finish_brief.unchanged(
            text, [k.removeprefix("boards_") for k in current.values()]
        )
        require(any(k != r["color"] for k in current.values()), "材质没有变化")
        return r["color"]

    color = composition.propose(
        flow.run,
        "E",
        "build",
        '仅修改所选部件的材质，返回 {"color":"brass","problem":""}，从 colors 选择。不能满足时填写 problem。',
        dict(
            intent=text,
            part=nodes[path],
            before=sorted(set(current.values())),
            **finish_brief.context(text, current.values()),
        ),
        check,
        task,
    )
    require(
        flow.confirm(
            dict(
                target=target,
                scope=nodes[path]["name"],
                before=sorted(set(current.values())),
                after=color,
            )
        ),
        "修改已取消",
    )
    if grain.set_board(data, obj, asset.mesh, spans, color):
        for key in spans:
            colors.pop(key, None)
        if not colors:
            obj["geometry"].pop("partColors")
    else:
        colors.update(dict.fromkeys(spans, color))
        if color not in table(data["materials"]):
            data["materials"].append(surface(color))
    flow.component_evidence = dict(
        path=path, material=color, spans=len(spans), geometryUnchanged=True
    )
    flow.run.deliver(task, task.brief(), {target: asset.id}, uid())
    return grain.bind(Scene(data, flow.assets)), True


def upgrade(flow, text, data, obj, asset):
    """Convert one static building envelope only after explicit scope confirmation."""
    from . import architecture, daylight, inherited, landmark, static_building, venue

    size, metric, before = static_building.envelope(data, obj, asset)
    original = static_building.original_use(data, obj, asset)
    stored = static_building.landmark(data, obj)
    schedule = landmark.revise(stored, text, obj["name"])
    reference = venue.for_item(dict(name=obj["name"], detail=original), text)
    faces = []
    original_reference = reference
    try:
        meta, layers = inherited.carve(data, obj, asset, metric, text, reference, faces)
    except Invalid as exc:
        if not flow.run.choose:
            raise
        flow.run.alternative(
            "原建筑没有可用的室内净区",
            str(exc)[:280],
            dict(keep="保留原建筑和输入，返回调整要求"),
        )
        raise composition.KeepExisting(str(exc)) from exc
    plan = data["settings"].get("parametric", {}).get("plan", {})
    era = (
        "前工业时代，保留传统工艺与用具。"
        if plan.get("civic", {}).get("preindustrial")
        else ""
    )
    room = meta.get("infill")
    if room:
        room["daylight"] = daylight.schedule(faces, room, text)
        original = room["use"]
        reference = venue.for_item(dict(name=obj["name"], detail=original), text)
        if game := data["settings"].get("gameMap"):
            era = f"{game['name']} · {game['theme']} · {game['time']}。"
    meta["style"] = era + str(plan.get("style", ""))[:400]
    core = meta["coreM"]
    sheltered = meta.get("sheltered", False)
    choices = (
        dict(flat=room["levels"])
        if room
        else inherited.partition_levels(core, sheltered=sheltered)
    )
    max_levels = max((max(row) for row in choices.values()), default=0)
    require(max_levels, "实测净区放不下分室、入口和通道。请选更宽或更深的建筑。")
    require(
        not any(v["parentId"] == obj["id"] for v in data["objects"]),
        "请选中没有下挂实例的独立建筑",
    )
    require(
        room or min(size[:2]) >= 4 and size[2] >= 3.08,
        "原外廓不足以容纳内部，至少需要 4 × 4 × 3.08 米",
    )
    run = flow.run
    target = obj["id"]
    require(flow.builder is not None, "请先检测 Blender，以便重建设计")

    def check(r):
        fields(r, "brief")
        require(
            isinstance(r["brief"], str) and 1 <= len(r["brief"].strip()) <= 800,
            "brief 必须是 1 至 800 字的设计摘要。合并相同用途的连续楼层，省略尺寸复述和逐层家具清单。",
        )
        return r["brief"]

    scope = (
        f"保留原墙和屋顶，在净区 {' × '.join(f'{v:.2f}' for v in core)} 米内建造 {room['selected']} 层。"
        + ("打通原入口，保留门廊。" if room["entrance"] else "未开外门，按楼层剖视。")
        + (
            "对齐楼层与原窗带，按净空在可用墙面开窗并安装透明窗格。"
            if room["daylight"]["facades"]
            else "保留外墙，不开新窗。"
        )
        if room
        else (
            f"保留原有顶棚和柱架，在实测净区 {meta['coreM']} 米内增加单层分隔与陈设，不增加外墙。"
            if sheltered
            else f"保留这一实例的外观，在主楼内 {meta['coreM']} 米的空间建造可编辑楼层。按楼层查看，室内门窗不贯通原外墙。"
        )
    )
    brief = composition.propose(
        run,
        "A",
        "propose",
        (
            '仅返回 {"brief":"用不超过300字概括入口顺序、主次功能、靠窗活动、后勤和饰面"}。'
            "相同功能合并成标准层，写作第几到第几层，保留用户指定的例外。区分单户与多户，多户、多租户或多班组使用的建筑按层重复完整单元。不要逐层罗列家具或复述尺寸。沿用实测墙体与屋顶。"
            "根据 exterior.infill.daylight.facades 可用朝向、glazedBays 原窗带和层高规划采光，南为入口侧。"
            "长时间停留的活动优先占有外窗，高柜和后勤布置在内墙，不堵门。遮光、私密场所不强求通透。"
            "本次只建设一个实测连续净区。不能把外观中的侧翼、门廊、连廊写成额外可用房间，"
            "不可虚构窗的位置、楼梯以外的垂直交通或额外楼层。" + scope
            if room
            else '已测量选中的静态建筑，屋顶、翼楼、立面、原材质锁定，在主楼内设计与当地建筑风格和用途一致的室内。按 sizeM 的实际米制空间设计，1至16层，平顶预留0.28米，每层至少2.8米，不要超过可用层高。仅返回 {"brief":"用途、层数和继承当地特色的室内设计说明"}。必须保留原位置、朝向和外廓尺寸。简述用途、建议层数与风格，逐层布局交给 E。只可承诺真实门窗、楼板、直梯、分室及家具，不承诺电梯、管井、旧网格或穹顶。'
        )
        + " 单层与多层的可用净区见 usableBoundsM（西南东北）。partitionLevelsByRoof 按内部顶盖类型列出满足层高、直梯踏面与分室净区的可选层数，上限以内仍可能有缺口。若仅要求首层功能且多层净区局促，优先单层，避免楼梯挤占操作空间。用户指定层数时不得减少。"
        " 依据 selected、originalUse 和 venue 识别建筑用途，用户要求改作其他用途时遵从新用途。venue 的 minM、targetM 第三项是建议层高。结合实际净区说明主空间、配套设施和从入口到核心活动的顺序。紧凑场地允许小功能合设，勿把各件设施拆成独立房间。不要以原外廓或穹顶高度计算可用室内面积和层数。"
        " exterior.raisedBaseM 非空表示净区起点已经在架空层之上，此时上层仓室就是净区第一层。不要把下方保留的柱架当作室内楼层重复建造。",
        dict(
            intent=text,
            selected=obj["name"],
            originalUse=original,
            landmark=schedule,
            venue=reference,
            outerSizeM=size,
            sizeM=core,
            maxPartitionLevels=max_levels,
            partitionLevelsByRoof=choices,
            usableBoundsM=dict(
                single=architecture.interiors.space(
                    core, "east", 1, sheltered=sheltered, infill=bool(room)
                ),
                multiple=architecture.interiors.space(
                    core, "east", 2, infill=bool(room)
                )
                if max_levels > 1
                else None,
            ),
            exterior=meta,
            materials=obj["materialSlots"],
        ),
        check,
    )
    require(
        flow.confirm(
            dict(
                target=target,
                before="静态外观网格",
                after=brief,
                scope=scope,
                sizeM=size,
            )
        ),
        "修改已取消",
    )
    task = run.delegate(
        None, "静态建筑转为分层建筑", [target], data["settings"]["layoutRef"]
    )
    item = dict(
        id=target,
        name=obj["name"],
        count=1,
        size=meta["coreM"],
        detail=(f"原用途及设计依据：{original}。" if original else "")
        + brief
        + "。室内配色参考原材料 "
        + ", ".join(meta["materials"])
        + "。场景风格："
        + meta["style"],
        requireInterior=True,
        retainedExterior=True,
        **(
            dict(
                infill=True,
                infillLevels=room["selected"],
                entryXM=room.get("doorX"),
                daylight=room["daylight"],
            )
            if room
            else {}
        ),
        landmark=schedule,
        partitionLevelsByRoof=choices,
        **(dict(raisedBaseM=meta["raisedBaseM"]) if "raisedBaseM" in meta else {}),
        sheltered=meta.get("sheltered", False),
    )
    recipe, (new, slots) = architecture.design(
        flow,
        # Only the user's words may serve as evidence for furniture and capacity.
        text,
        item,
        task,
        composition.propose,
        owner=target,
    )
    require(recipe["plan"]["rooms"], "内部设计未交付")
    if room:
        from .retrofit import lining

        windows = daylight.layout(faces, room, recipe, new.mesh)
        if windows:
            _, layers = inherited.carve(
                data, obj, asset, metric, text, original_reference, windows=windows
            )
        room["windowsM"] = windows
        layers.extend(
            daylight.lining(recipe, room) if windows else lining(recipe, room)
        )
    new, slots = inherited.join(new, slots, recipe, meta, layers)
    if room:
        check = daylight.audit(new.mesh, slots, windows)
        room["windowCheck"] = check
        run.log("daylight", target=target, **check)
        if room["daylight"]["facades"] and check["clear"] != len(windows):
            run.warnings.append(
                f"{obj['name']} · 透景检查通过 {check['clear']}/{len(windows)} 扇，部分窗外有遮挡。"
            )
        if not windows and room["daylight"]["facades"]:
            run.warnings.append(
                f"{obj['name']} · 未找到不遮挡楼梯、分隔和陈设的窗位，保留封闭墙面。"
            )
    obj["transform"] = metric
    obj.update(
        assetRef=new.id,
        materialSlots=slots,
        geometry=dict(type="instance", architecture=recipe),
    )
    known = table(data["materials"])
    data["materials"].extend(surface(c) for c in slots if c not in known)
    _, _, after = static_building.envelope(data, obj, new)
    error = static_building.verify(before, after)
    flow.assets[new.id] = new
    run.deliver(task, task.brief(), {target: new.id}, uid())
    retention = dict(meta)
    if room:
        retention["infill"] = {k: v for k, v in room.items() if k != "windowsM"}
    flow.component_evidence = dict(
        upgrade=target,
        retained=retention,
        maxCornerErrorM=error,
        bottomCenterM=before[::2].mean(axis=0).tolist(),
        purpose=recipe.get("purpose"),
        rooms={
            k: [r["name"] for r in rooms] for k, rooms in recipe["subdivision"].items()
        },
        measured={
            k: v
            for k, v in recipe["evidence"].items()
            if k not in ("rooms", "layers", "counts")
        },
        scope="按已确认方案从外观网格转换为可编辑建筑，保留占地包围盒。",
        sizeM=size,
        counts=recipe["evidence"]["counts"],
    )
    run.log("static_rebuild", target=target, sizeM=size, maxCornerErrorM=error)
    return Scene(data, flow.assets), True
