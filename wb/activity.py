"""Activity-1. Ground a requested view in actual use surfaces, WIR-C2 ENU metres."""

from collections import defaultdict

import numpy as np

from . import components, sight
from .common import Invalid, canonical, fields, require

VERSION = "Activity-1"
PLAN = """你负责在看到设计稿前确定活动验收依据。只看 intent 和用户确认的要求。仅当原话明确要求从入口或门外看见某项活动、实物或内容，才选择最重要的一项。一般入口朝向、场所用途、室内操作和观看内容不等于入口视线要求。没有明确入口视线要求时只交 {"quote":""}。
否则交 {"quote":"含观察关系和目标的原话连续片段","activity":"只写目标处的使用者及实际动作或内容物，不写入口、视线或位置","observer":"观察者所处位置和方向","alternatives":["直接实物与接触面，不写视线和位置","另一种可替代方案"],"auxiliary":["不能证明该活动的邻物或附属物"],"assumptions":["推断而非原话的做法"]}。每个列表最多三项，不强制凑数。分别识别使用者和服务提供者，区分操作对象与支撑或标识物。若明确点名了内容物，不得只看外壳。只有引文是本次用户硬要求，不能把一种推断做法升级为必选。"""
BIND = """你是质量代理。根据用户明确的观察要求和实建零件，选能直接证明主要活动的实物。优先用户点名的内容和实际使用者操作的部分。room 和 path 从 inventory 复制。不要用同室邻物、服务者的工位、支架、照明或附属摆件代替使用者需要的实物。根据位置判断工作区与公共区，不凭房名认定。
只交 {"room":"房间id","path":"核心实物组path","core":["用于辨认活动的构件类型"],"surface":"使用或取放接触面所属的构件类型","tool":"scan","reason":"为何能证明用户活动，使用者从哪里接近"}。core 首项必须是动作主体或被观察内容本身，其他项只能是同一实物的辨认部位，不能放入相邻设备。core 只填该组 kinds 中直接可辨认的必要类型，最多三种，同一物件可有多个必要部位。surface 只填同组一种实际构件类型。tool 为 scan 进门正看及转头、forward 进门仅正看、threshold 门外。无直接实物时只交 {"room":"房间id","missing":"缺少哪些直接证据"}。"""
BLIND = """根据这一组匿名构件识别设备、各方使用者和各自接触面。只交一个字符串字段 observed，描述具体构造、相对位置、使用关系和疑点，限 200 字。boundsM 为局部最小XYZ、最大XYZ，单位米。"""
AUDIT = """你负责判断是否选对了要测的对象。只交 {"eligible":true,"reason":"实际使用者、动作与核心零件、使用面的关系"}。只核实实际动作能否由选中的核心构件和使用面直接支持。blind 是不知需求时对一组实物的辨认。实物可以支持多种动作，不要求辨认用词相同。若只供另一方使用、需要改造才能使用、缺少点名内容或核心混入别的设施，必须判 false。standingStrips 仅量整组外围。此步骤不评位置和可见性，后续单独测量。"""
SCOPE = """ activityEvidence 中 hard 仅含用户原句。design 是可替换的设计推断，不能强制指定方案。visiblePx 和 projectedPx 只针对 corePaths，corePx 分列每种必要构件，primaryPx 只计首要内容，surfacePx 只计使用面所属构件，groupPx 仅供比较。不可把整组、同室或邻物的像素当作核心证据。"""


def log(run, task, event, **kw):
    run.log("activity_" + event, task=task.id, version=VERSION, **kw)


def short(value):
    return isinstance(value, str) and 0 < len(value.strip()) <= 500


def plan(run, task, text, *, interior=False):
    enabled = getattr(run.model, "access_review", False)
    guide = PLAN
    if enabled:
        guide = """仅根据原话及用户确认条件提取最重要的一项从入口或共享通道看见、走到或两者都要求的目标。没有明确到达或可见要求时只交 {"quote":""}。
否则必须交 {"quote":"原文中从起点至目标的完整连续片段","accessOnly":true,"activity":"目标处谁做什么","observer":"起点、路线或视点","alternatives":["可替换的直接实物与使用面"],"auxiliary":["辅助物"],"assumptions":["自行推断的安排"]}。accessOnly 是必填布尔值。原话要求走到、接近或沿途通行而未明确要求看见，填 true。原话明确要求入口可见，填 false。若两者都要求，引用同时覆盖二者。不要把到达推断为入口可见。只有引文是硬要求。区分使用者、服务者与辅助物，不用外壳证明内容。"""
    if getattr(run.model, "journey_review", False):
        guide += ' 只有明确要求行走或观察时才提取活动。仅指定分区方位、入口左右、靠门设置某物时只交 {"quote":""}。'
    if interior:
        guide += ' 本次只核对首层室内的明确活动目标。入口与室外街道、前场的衔接由街区代理实测。只有室外衔接要求时返回 {"quote":""}。'
    reply = run.ask("A", "propose", guide, dict(intent=text))
    if (
        enabled
        and isinstance(reply, dict)
        and reply.get("quote") == ""
        and set(reply)
        <= set(
            "quote accessOnly activity observer alternatives auxiliary assumptions".split()
        )
        and all(v in ("", [], None) for k, v in reply.items() if k != "accessOnly")
        and type(reply.get("accessOnly", False)) is bool
    ):
        if len(reply) > 1:
            log(run, task, "empty_fields", fields=sorted(reply))
        reply = {"quote": ""}
    if reply == {"quote": ""}:
        log(run, task, "scope", hard=None)
        return None
    require(isinstance(reply, dict), "活动分析回执无效")
    reply = dict(reply)
    if enabled and "accessOnly" not in reply:
        scope = run.ask(
            "A",
            "propose",
            '只交 {"viewQuote":"用户明确要求从入口看见目标的原句"}。仅有行走到达要求、没有要求看见时填空字符串。',
            dict(intent=text, quote=reply.get("quote")),
        )
        fields(scope, "viewQuote")
        require(
            isinstance(scope["viewQuote"], str) and scope["viewQuote"] in text,
            "观察要求未绑定原话",
        )
        reply["accessOnly"] = not scope["viewQuote"]
    access_only = reply.pop("accessOnly", False) if enabled else False
    require(type(access_only) is bool, "到达要求无效")
    fields(reply, "quote activity observer alternatives auxiliary assumptions")
    require(
        all(short(reply[k]) for k in ("quote", "activity", "observer"))
        and reply["quote"] in text,
        "活动要求必须绑定用户原文",
    )
    for k in ("alternatives", "auxiliary", "assumptions"):
        if short(reply[k]):
            reply[k] = [reply[k]]
        require(
            isinstance(reply[k], list)
            and len(reply[k]) <= 8
            and all(map(short, reply[k])),
            "活动依据列表无效",
        )
    require(reply["alternatives"], "活动需有直接实物依据")
    spec = dict(
        hard=reply["quote"], design={k: v for k, v in reply.items() if k != "quote"}
    )
    if access_only:
        spec["accessOnly"] = True
    log(run, task, "scope", **spec)
    return spec


def physical(c, asset, rooms):
    """Read actual bounds from the packed mesh. Room geometry and part IDs stay linked."""
    xyz = np.asarray(asset.mesh["positions"]).reshape(-1, 3)
    indices = np.asarray(asset.mesh["indices"])
    spans = components.binding(c, asset.mesh)["spans"]
    catalog = {}
    for room in rooms:
        for unit in room["groups"]:
            key = unit["path"]
            by_kind = defaultdict(list)
            for i in c.index.members(key):
                path = c.index.paths[i]
                start, count = spans[path]
                points = xyz[indices[start : start + count]]
                low, high = points.min(0), points.max(0)
                by_kind[c.cells[i][1]].append(
                    dict(path=path, boxM=np.round([*low, *high], 5).tolist())
                )
            if by_kind:
                catalog[key] = dict(room=room["id"], kinds=dict(by_kind))
    return catalog


def extent(rows):
    boxes = np.array([p["boxM"] for p in rows])
    return [*boxes[:, :3].min(0).tolist(), *boxes[:, 3:].max(0).tolist()]


def inventory(catalog, rooms):
    result = []
    for room in rooms:
        groups = []
        for unit in room["groups"]:
            key = unit["path"]
            if key not in catalog:
                continue
            kinds = catalog[key]["kinds"]
            groups.append(
                dict(
                    path=key,
                    boxM=extent([p for rows in kinds.values() for p in rows]),
                    kinds={k: len(v) for k, v in kinds.items()},
                )
            )
        result.append(
            dict(
                id=room["id"],
                name=room["name"],
                boundsM=room["boundsM"],
                opening=room["opening"],
                groups=groups,
            )
        )
    return result


def bind(selection, catalog):
    fields(selection, "room path core surface tool reason")
    path = selection["path"]
    require(
        short(path) and path in catalog and catalog[path]["room"] == selection["room"],
        "目标与房间不符",
    )
    require(
        selection["tool"] in ("forward", "scan", "threshold")
        and short(selection["reason"]),
        "观察选择无效",
    )
    kinds = catalog[path]["kinds"]
    core = selection["core"]
    surface = selection["surface"]
    require(
        isinstance(core, list)
        and 1 <= len(core) <= 3
        and all(short(k) and k in kinds for k in core)
        and len(set(core)) == len(core)
        and short(surface)
        and surface in kinds,
        "核心和使用面须来自同一实物组",
    )
    return dict(
        path=path,
        room=selection["room"],
        core=core,
        surface=surface,
        primaryPaths=[p["path"] for p in kinds[core[0]]],
        corePaths=[p["path"] for k in core for p in kinds[k]],
        surfacePaths=[p["path"] for p in kinds[surface]],
    )


def clearance(room, catalog, target):
    """Whole-group horizontal standing strips, 0.60 m. Exclude overhead equipment."""
    boxes = {}
    for key, g in catalog.items():
        if g["room"] != room["id"]:
            continue
        rows = [p for parts in g["kinds"].values() for p in parts if p["boxM"][2] < 2.2]
        if rows:
            boxes[key] = extent(rows)
    if target not in boxes:
        return {}
    x, y, _, u, v, _ = boxes[target]
    a, b, d, e = room["boundsM"]
    strips = {
        "west": [x - 0.6, y, x, v],
        "east": [u, y, u + 0.6, v],
        "south": [x, y - 0.6, u, y],
        "north": [x, v, u, v + 0.6],
    }
    return {
        side: dict(
            rectM=[round(t, 5) for t in rect],
            inside=rect[0] >= a and rect[1] >= b and rect[2] <= d and rect[3] <= e,
            blockers=[
                k
                for k, (l, f, _, r, t, _) in boxes.items()
                if k != target
                and min(r, rect[2]) - max(l, rect[0]) > 1e-5
                and min(t, rect[3]) - max(f, rect[1]) > 1e-5
            ],
        )
        for side, rect in strips.items()
    }


def masks(focus):
    return (
        {k: focus["physical"][k] for k in ("corePaths", "surfacePaths", "primaryPaths")}
        if focus
        else None
    )


def evidence(room, catalog, binding):
    key = binding["path"]
    kinds = catalog[key]["kinds"]
    surfaces = kinds[binding["surface"]]
    return dict(
        binding,
        roomBoundsM=room["boundsM"],
        opening=room["opening"],
        surfaceBoxesM=[p["boxM"] for p in surfaces[:8]],
        surfaceCount=len(surfaces),
        components={k: dict(count=len(v), boundsM=extent(v)) for k, v in kinds.items()},
        standingStrips=clearance(room, catalog, key),
    )


def exact(room, catalog, selection):
    """Resolve a measured subset without promoting every module of the same kind."""
    path = selection["path"]
    require(path in catalog and catalog[path]["room"] == room["id"], "旧物绑定跨房间")
    kinds = catalog[path]["kinds"]
    leaves = {
        row["path"]: (kind, row["boxM"]) for kind, rows in kinds.items() for row in rows
    }
    masks = {k: selection[k] for k in ("corePaths", "primaryPaths", "surfacePaths")}
    require(
        all(
            isinstance(paths, list)
            and paths
            and len(set(paths)) == len(paths)
            and all(p in leaves for p in paths)
            for paths in masks.values()
        )
        and set(masks["primaryPaths"]) <= set(masks["corePaths"]),
        "使用面或辨认部件失效",
    )
    surface = masks["surfacePaths"]
    binding = dict(
        path=path,
        room=room["id"],
        core=list(dict.fromkeys(leaves[p][0] for p in masks["corePaths"])),
        surface=leaves[surface[0]][0],
        **masks,
    )
    result = evidence(room, catalog, binding)
    result.update(
        surfaceBoxesM=[leaves[p][1] for p in surface], surfaceCount=len(surface)
    )
    return result


def refresh(built, previous):
    """Re-measure the same group and same leaves in the candidate's coordinate frame."""
    c, asset = built[:2]
    rooms = sight.inventory(c)
    old = previous["physical"]
    room = next((r for r in rooms if r["id"] == old["room"]), None)
    require(room is not None, "试建后活动房间缺失")
    catalog = physical(c, asset, [room])
    measured = previous["selection"].get("exact")
    bound = (
        exact(room, catalog, previous["selection"])
        if measured
        else bind(previous["selection"], catalog)
    )
    require(
        all(
            old[k] == bound[k]
            for k in ("path", "room", "corePaths", "primaryPaths", "surfacePaths")
        ),
        "返工改变核心实物或使用面绑定",
    )
    return dict(
        previous, physical=bound if measured else evidence(room, catalog, bound)
    )


def choose(run, task, initial, ctx, spec):
    rooms = ctx["rooms"]
    catalog = physical(*initial[:2], rooms)
    data = dict(
        intent=ctx["intent"], activity=spec, inventory=inventory(catalog, rooms)
    )
    if ctx.get("layoutQuestion"):
        data["layoutQuestion"] = ctx["layoutQuestion"]
    require(len(canonical(data)) < 25000, "活动实物清单超出预算")
    images = None
    recognized = {}
    reason = "缺少活动证据"
    for step in (1, 2):
        selected = run.ask("Q", "assess", BIND, data, images=images)
        log(
            run,
            task,
            "selection",
            step=step,
            selection=selected,
            imageCount=len(images or []),
        )
        key = selected.get("room") if isinstance(selected, dict) else None
        room = next((r for r in rooms if r["id"] == key), None)
        require(room is not None, "选择必须绑定首层房间")
        if "missing" in selected:
            fields(selected, "room missing")
            require(short(selected["missing"]), "缺少实物依据说明")
            reason = selected["missing"]
        else:
            try:
                binding = bind(selected, catalog)
            except Invalid as exc:
                reason = str(exc)
            else:
                seen = evidence(room, catalog, binding)
                log(
                    run,
                    task,
                    "binding",
                    assetHash=initial[1].id,
                    step=step,
                    physical=seen,
                )
                path = selected["path"]
                if path not in recognized and not getattr(
                    run, "approved_changes", None
                ):
                    blind = run.ask(
                        "Q", "assess", BLIND, dict(components=seen["components"])
                    )
                    fields(blind, "observed")
                    require(short(blind["observed"]), "活动盲辨无效")
                    recognized[path] = blind
                    log(run, task, "blind", path=path, result=blind)
                audit = run.ask(
                    "Q",
                    "assess",
                    AUDIT,
                    dict(
                        activity=spec["design"]["activity"],
                        alternatives=spec["design"]["alternatives"],
                        blind=recognized.get(path),
                        physical={
                            k: seen[k]
                            for k in (
                                "core",
                                "surface",
                                "components",
                                "surfaceBoxesM",
                                "surfaceCount",
                                "standingStrips",
                            )
                        },
                    ),
                )
                fields(audit, "eligible reason")
                require(
                    type(audit["eligible"]) is bool and short(audit["reason"]),
                    "实物资格核验无效",
                )
                log(run, task, "audit", step=step, result=audit)
                if audit["eligible"]:
                    query = dict(
                        tool=selected["tool"],
                        quote=spec["hard"],
                        target=selected["path"],
                        reason=selected["reason"],
                    )
                    return query, dict(
                        spec,
                        selection=selected,
                        physical=seen,
                        qualification=audit["reason"],
                        blind=recognized.get(path),
                    )
                reason = audit["reason"]
                # A rejected binding is diagnostic only. Keep its real masks for
                # the next selection, never promote raw pixels to a qualification.
                measured, _ = sight.observe(
                    run,
                    task,
                    *initial[:3],
                    path,
                    f"excluded{step}",
                    core=masks(dict(physical=seen)),
                )
                data = dict(data, excludedViews=measured, blind=recognized.get(path))
        if step == 1 and room["groups"]:
            actual = next(r for r in initial[0].subdivision["level1"] if r["id"] == key)
            tool = "dimensions" if "entrySlots" in actual else "doorway"
            observation, images = sight.room_probe(
                run, task, *initial[:3], room, tool, suffix="activity"
            )
            data = dict(
                data, previous=selected, problem=reason, observation=observation
            )
            log(run, task, "supplement", reason=reason, room=key, tool=tool)
        else:
            break
    log(run, task, "insufficient", room=key, reason=reason)
    return None, dict(spec, reason=reason, room=key)
