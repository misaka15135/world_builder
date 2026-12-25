"""Assembly-1. Editable box assemblies in an ENU room. Metres, local +Y towards wall."""

from collections import Counter, defaultdict

from wb.common import fields, number, require, vector
from wb.furnishing import existing_faces, reachable, use_face, wall_candidates
from wb.parametric.kit import COLORS

VERSION = "Assembly-1"
PALETTE = (
    "oak",
    "walnut",
    "maple",
    "bronze",
    "copper",
    "steel",
    "slate",
    "ivory",
    "paper",
    "wine",
    "teal",
    "cobalt",
    "sage",
    "linen",
)
MATERIALS = tuple(k for k in PALETTE if k in COLORS)


def overlaps(one, two, margin=0):
    return all(
        min(one[i + 2], two[i + 2]) - max(one[i], two[i]) > 1e-6 - margin
        for i in (0, 1)
    )


def sites(c, room):
    """One accessible bay per direction. Conservatively reserve existing use faces."""
    if "entrySlots" in room or room.get("assemblies") or room.get("extras"):
        return []
    groups = defaultdict(list)
    for i in c.room_parts[room["id"]]:
        key = c.index.paths[i][len(room["id"]) + 1 :].split("/")[0]
        cell = c.cells[i]
        if key != "fittings" and cell[5] - cell[8] / 2 < 2.2:
            groups[key].append(cell)
    boxes = [
        tuple(min(t[k] - t[k + 3] / 2 for t in rows) for k in (3, 4))
        + tuple(max(t[k] + t[k + 3] / 2 for t in rows) for k in (3, 4))
        for rows in groups.values()
    ]
    faces = existing_faces(room, groups)
    reserved = [use_face(boxes[i], wall) for i, wall in faces.items()]
    a, b, d, e = room["boundsM"]
    mid = (a + d) / 2
    landing = e - 1.5 if room.get("northDoor") else b
    reserved.append((mid - 0.75, landing, mid + 0.75, landing + 1.5))
    found = {}
    for w, h in [(1.3, 0.65), (0.85, 0.58), (0.55, 0.45)]:
        for x, y, dx, dy, side in wall_candidates(room, (w, h), "assembly"):
            if side in found:
                continue
            rect = (x - dx / 2, y - dy / 2, x + dx / 2, y + dy / 2)
            face = use_face(rect, side)
            if (
                face[0] < a + 0.14
                or face[2] > d - 0.14
                or face[1] < b + 0.14
                or face[3] > e - 0.14
            ):
                continue
            if any(overlaps(rect, r, 0.14) for r in boxes + reserved) or any(
                overlaps(face, r) for r in boxes
            ):
                continue
            if reachable(room, [*boxes, rect], side, faces):
                found[side] = dict(
                    wall=side, centerM=[round(x, 5), round(y, 5)], limitM=[w, h, 1.95]
                )
    return list(found.values())


def check_contact(part, base):
    x, y, z, w, d, h = part
    a, b, t, dx, dy, dz = base
    require(
        abs(z - h / 2 - t - dz / 2) <= 3e-6
        and abs(x - a) <= dx / 2 + 1e-6
        and abs(y - b) <= dy / 2 + 1e-6,
        "部件中心须在支承面内并贴合",
    )


def positions(parts, limit):
    require(isinstance(parts, list) and 3 <= len(parts) <= 24, "装配需要3至24个零件")
    result = []
    for index, row in enumerate(parts, 1):
        require(
            isinstance(row, list) and len(row) == 8,
            "每件须填名称、支承序号、横纵偏移、宽深高和材料",
        )
        name, on, x, y, w, d, h, color = row
        require(
            isinstance(name, str)
            and 0 < len(name.strip()) <= 24
            and color in MATERIALS
            and type(on) is int
            and 0 <= on < index
            and number(x, -1, 1)
            and number(y, -1, 1)
            and all(number(v, 0.012, 1.95) for v in (w, d, h)),
            f"第{index}件的材料、尺寸或支承编号无效",
        )
        bottom = 0 if on == 0 else result[on - 1][2] + result[on - 1][5] / 2
        part = (x, y, bottom + h / 2, w, d, h)
        require(
            abs(x) + w / 2 <= limit[0] / 2 + 1e-6
            and abs(y) + d / 2 <= limit[1] / 2 + 1e-6
            and bottom + h <= limit[2] + 1e-6,
            f"第{index}件超出可用空间",
        )
        if on:
            check_contact(part, result[on - 1])
        for j, other in enumerate(result, 1):
            require(
                any(
                    abs(part[k] - other[k]) >= (part[k + 3] + other[k + 3]) / 2 - 1e-6
                    for k in (0, 1, 2)
                ),
                f"第{index}件与第{j}件重叠",
            )
        result.append(part)
    return result


def build(c, room, z, assembly):
    fields(assembly, "version name site parts")
    require(
        assembly["version"] == VERSION
        and isinstance(assembly["name"], str)
        and 0 < len(assembly["name"].strip()) <= 32,
        "装配版本或名称无效",
    )
    site = assembly["site"]
    fields(site, "centerM wall limitM")
    require(
        site["wall"] in ("west", "east", "north", "south")
        and vector(site["centerM"], 2)
        and vector(site["limitM"], 3, 0.012, 1.95),
        "装配场地无效",
    )
    x, y = site["centerM"]
    a, b, d, e = room["boundsM"]
    w, h = site["limitM"][:2]
    if site["wall"] in ("west", "east"):
        w, h = h, w
    require(
        a <= x - w / 2 and x + w / 2 <= d and b <= y - h / 2 and y + h / 2 <= e,
        "预留越出房间",
    )
    side = site["wall"]
    before = len(c.cells)
    index = c.index
    index.start_room(room)
    index.unit = index.numbered(room["id"], "assembly", assembly["name"])
    for row, (u, v, h, w, d, t) in zip(
        assembly["parts"], positions(assembly["parts"], site["limitM"])
    ):
        dx, dy = {"north": (u, v), "south": (-u, -v), "west": (-v, u), "east": (v, -u)}[
            side
        ]
        if side in ("west", "east"):
            w, d = d, w
        c.box("module", row[-1], x + dx, y + dy, z + h, w, d, t, 0.002)
        index.nodes[index.paths[-1]]["name"] = row[0]
    c.room_parts[room["id"]].extend(range(before, len(c.cells)))
    index.room = index.unit = None


def verify(c):
    """Recheck vertical support after all overrides, including one selected leaf."""
    for level, rooms in c.subdivision.items():
        for room in rooms:
            for k, assembly in enumerate(room.get("assemblies", []), 1):
                cells = [
                    c.cells[i][3:9]
                    for i in c.index.members(room["id"] + f"/assembly{k}")
                ]
                require(len(cells) == len(assembly["parts"]), "零件数量变化")
                for row, cell in zip(assembly["parts"], cells):
                    if row[1]:
                        check_contact(cell, cells[row[1] - 1])
                    else:
                        require(
                            abs(
                                cell[2]
                                - cell[5] / 2
                                - 0.16
                                - (int(level[5:]) - 1) * c.pitch
                            )
                            < 3e-6,
                            "底部零件必须落地",
                        )


def resolve(rows, limit):
    """Allocate sibling columns across the support. A sole child may overhang."""
    require(isinstance(rows, list) and 3 <= len(rows) <= 24, "需要3至24件")
    children = defaultdict(list)
    for i, row in enumerate(rows, 1):
        require(isinstance(row, list) and len(row) == 6, "每件填六项")
        name, on, w, d, h, color = row
        require(
            type(on) is int
            and 0 <= on < i
            and number(w, 0.01, 1)
            and number(d, 0.01, 1)
            and number(h, 0.012, 1.95),
            f"第{i}件的支承、比例或高度有误",
        )
        children[on].append(i)
    result = []
    spans = {0: (0, limit[0])}
    for i, (name, on, w, d, h, color) in enumerate(rows, 1):
        center, span = spans[on]
        count = len(children[on])
        if count > 1:
            span = min(span, result[on - 1][4]) / count if on else span / count
            center += (children[on].index(i) - (count - 1) / 2) * span
        spans[i] = (center, span)
        result.append(
            [
                name,
                on,
                round(center, 6),
                0,
                round(w * span, 6),
                round(d * limit[1], 6),
                h,
                color,
            ]
        )
    positions(result, limit)
    return result


GUIDE = """你负责补足场所的实际用途。只在用户意图允许且能改善活动时，自行设计一种可辨认的静态设施。原有实物已充分支持活动或新增无益时只交 {"skip":"原因"}。不许移走或重命名原有物件，不添加标牌冒充功能。
使用装配工具交 {"name":"物件名","wall":"选择一个可用墙名","stack":[["部件名",0,0.95,0.8,0.1,"材料名"],...],"purpose":"简述动作空间与改善"}。sites 每项是实测空地，选其中一项，limitM 是其最大宽、深、高，单位米。3至24个静态长方体，无旋转、曲面或动画能力。每行6项，依次为名称、支承序号、占分栏宽度比例、占场地深度比例、高度米、材料。比例取0.1至1，材料取 materials。序号从1起，支承0为地板，否则填前面某件的序号，系统将本件放在它顶面。共用支承的零件从左到右自动等分支承面，各自形成独立分栏，不能跨栏搭接；只有一个子件时居中且可宽于支承物，最大为所在栏宽。每条支承链累计高度不超过场地高度。尽量简洁，用比例、层次与材料体现具体功能，不能仅凭名称假设存在特殊形状。"""
REVIEW = """独立复核匿名实物。图片如有依次为门口原案、新案及新件近景。boxesM 每行为静态实心长方体的中心XYZ、三轴尺寸、材料，建筑局部东、北、上，米。没有曲面或可动结构。只交 {"decision":"adopt","reason":"直接可量的作用及限制","status":"uncertain"}。只有既有实物未受损且实测尺寸、朝向和外形对目标活动有可辨认的具体改善，才选 adopt。普通方块无法辨认用途时选 reject。status 独立评估整个活动，缺证或仅部分改善填 uncertain，确有直接依据才填 supported。"""
VERIFY = """忽略设计者意图和物件名称，独立审核新增实物。boxesM 是静态实心长方体的中心XYZ、三轴尺寸、材料，局部东、北、上，米。没有曲面或可动结构。仅交 pass 布尔和 issues 字符串数组。依据真实尺度与结构，判断是否为用户要求提供了可辨认的实际改善，不得猜测未见内容物。仅复核增量。"""


def closeup(run, task, built, path, site, step):
    from wb import sight

    c, asset, slots, _ = built
    x, y = site["centerM"]
    dx, dy = {"north": (0, -1), "south": (0, 1), "west": (1, 0), "east": (-1, 0)}[
        site["wall"]
    ]
    camera = ([x + 1.35 * dx, y + 1.35 * dy, 1.48], [x, y, 1.09], 90)
    pieces = sight.partition(c, asset, slots, path)
    view, frame = sight.measure(pieces, path, camera)
    boxes = [[*c.cells[i][3:9], c.cells[i][2]] for i in c.index.members(path)]
    evidence = dict(boxesM=boxes, cameraMdeg=camera, widthPx=sight.WIDTH, **view)
    if hasattr(run, "capture"):
        run.capture(f"sight-{task.id}-{step}", dict(detail=frame))
    run.log(
        "assembly_detail",
        task=task.id,
        step=step,
        path=path,
        assetHash=asset.id,
        **evidence,
    )
    return evidence, frame


def update_review(summary, rooms, gap, status, reason):
    from wb.floor_review import activities

    checks = [
        dict(row, status=status, reason=reason[:300]) if row["id"] == gap["id"] else row
        for row in summary["assessment"]["checks"]
    ]
    return dict(summary, assessment=activities(dict(checks=checks), rooms))


def design_trial(c, key, offers, proposal):
    from copy import deepcopy

    from wb import architecture, components

    fields(proposal, "name wall parts purpose")
    site = next((s for s in offers if s["wall"] == proposal["wall"]), None)
    require(
        site
        and isinstance(proposal["purpose"], str)
        and 0 < len(proposal["purpose"]) <= 240,
        "只能选择已测空地并说明用途",
    )
    floors = deepcopy(c.subdivision)
    target = next(r for r in floors["level1"] if r["id"] == key)
    target["assemblies"] = [
        dict(version=VERSION, site=site, name=proposal["name"], parts=proposal["parts"])
    ]
    trial = architecture.Construction(
        c.p,
        c.size,
        c.clearance,
        c.fittings,
        floors,
        c.motif,
        {},
        c.elevation,
        dict(c.repeat_limits),
        entry_design=c.arrival,
        street_front=c.frontage,
    ).make()
    path = key + "/assembly1"
    diff = components.difference(c, trial)
    require(
        diff and all(components.within(k, path) for k in diff), "试装越过选定实物组"
    )
    return trial


def improve(flow, parent, owner, ctx, initial, summary):
    """At most one new group on the ground floor. Never mutate the original."""
    from wb.common import uid

    run = flow.run
    c = initial[0]
    if parent.depth >= 6 or len(run.tasks) >= 96:
        return initial, summary
    gaps = {
        r["id"]: r
        for r in summary["assessment"]["checks"]
        if r["status"] != "supported"
    }
    priority = summary.get("supplement", {}).get("id")
    if not gaps:
        # An initial check can miss a mismatch. Only revisit Q's chosen room.
        gaps = {
            r["id"]: r
            for r in summary["assessment"]["checks"]
            if r["id"] == summary["query"]["target"]
        }
    for room in sorted(c.subdivision["level1"], key=lambda r: r["id"] != priority):
        key = room["id"]
        if key not in gaps:
            continue
        offers = sites(c, room)
        if not offers:
            run.log("assembly_unavailable", task=parent.id, room=key)
            continue
        task = run.part(
            parent, owner, "assemblyRevision", room["name"] + " · 新设施试装"
        )
        chosen = initial
        try:
            chosen, summary = attempt(
                flow, task, ctx, initial, summary, offers, gaps[key]
            )
        finally:
            if run.active():
                run.deliver(
                    task, task.brief(), {next(iter(task.scope)): chosen[1].id}, uid()
                )
        return chosen, summary
    return initial, summary


def attempt(flow, task, ctx, initial, summary, offers, gap):
    from wb import architecture, sight
    from wb.common import Invalid

    run = flow.run
    key = gap["id"]
    room = next(r for r in ctx["rooms"] if r["id"] == key)
    brief = dict(
        intent=ctx["intent"],
        room=room,
        gap=gap,
        sites=offers,
        materials=list(MATERIALS),
    )
    run.log("assembly_request", task=task.id, version=VERSION, **brief)
    for step in (1, 2):
        proposal = run.ask("E", "propose", GUIDE, brief, task)
        run.log("assembly_proposal", task=task.id, step=step, proposal=proposal)
        if isinstance(proposal, dict) and set(proposal) == {"skip"}:
            break
        try:
            fields(proposal, "name wall stack purpose")
            site = next((s for s in offers if s["wall"] == proposal["wall"]), None)
            require(site, "必须选择可用场地")
            parts = resolve(proposal["stack"], site["limitM"])
            recipe = dict(
                name=proposal["name"],
                wall=proposal["wall"],
                parts=parts,
                purpose=proposal["purpose"],
            )
            run.log(
                "assembly_resolved", task=task.id, step=step, site=site, parts=parts
            )
            c = design_trial(initial[0], key, offers, recipe)
            built = (c, *architecture.realize(c, flow.builder, run.active))
            require(
                all(
                    built[3]["layers"].get(k) == v
                    for k, v in initial[3]["layers"].items()
                    if k != "level1"
                ),
                "试装影响其他层",
            )
            require(
                all(r["unique"] for r in built[3]["interiorLevels"].values()),
                "楼层重复",
            )
        except Invalid as exc:
            run.check()
            brief = dict(brief, previous=proposal, error=str(exc)[:200])
            run.log("assembly_rejected", task=task.id, step=step, reason=str(exc)[:200])
            continue
        current = next(r for r in sight.inventory(c) if r["id"] == key)
        before, frames = sight.room_probe(
            run, task, *initial[:3], room, "doorway", suffix=f"{step}-before"
        )
        after, images = sight.room_probe(
            run, task, *built[:3], current, "doorway", suffix=f"{step}-after"
        )
        path = key + "/assembly1"
        detail, frame = closeup(run, task, built, path, site, step)
        data = dict(
            intent=ctx["intent"],
            activity=gap["activity"],
            before=before,
            after=after,
            path=path,
            detail=detail,
            wall=proposal["wall"],
        )
        decision = run.ask(
            "Q",
            "assess",
            REVIEW,
            data,
            images=(frames + images + [frame]) if frames and images else None,
        )
        fields(decision, "decision reason status")
        require(
            decision["decision"] in ("adopt", "reject")
            and decision["status"] in ("uncertain", "supported")
            and isinstance(decision["reason"], str)
            and decision["reason"].strip(),
            "复核结论无效",
        )
        verdict = run.ask("F", "check", VERIFY, data)
        fields(verdict, "pass issues")
        adopted = (
            decision["decision"] == "adopt"
            and verdict.get("pass") is True
            and verdict["issues"] == []
            and detail["visiblePx"] > 100
            and after["visiblePx"].get(path, 0) > 100
        )
        run.log(
            "assembly_comparison",
            task=task.id,
            step=step,
            decision=decision,
            verdict=verdict,
            adopted=adopted,
            fromHash=initial[1].id,
            toHash=built[1].id,
        )
        if adopted:
            revised = update_review(
                summary, ctx["rooms"], gap, decision["status"], decision["reason"]
            )
            return built, dict(
                revised,
                addition=dict(
                    path=path,
                    detail=detail,
                    observed=after,
                ),
                floorParts=[
                    dict(
                        r, parts=dict(Counter(c.cells[i][1] for i in c.room_parts[key]))
                    )
                    if r["id"] == key
                    else r
                    for r in summary["floorParts"]
                ],
            )
        brief = dict(
            brief,
            previous=proposal,
            error=dict(
                decision=decision,
                verdict=verdict,
                doorwayPx=after["visiblePx"].get(path, 0),
                detail=detail,
            ),
        )
    run.log("assembly_rollback", task=task.id, room=key, retainedHash=initial[1].id)
    return initial, summary
