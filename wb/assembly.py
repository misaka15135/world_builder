"""Assembly-1/2. Editable box assemblies in an ENU room. Metres, local +Y towards wall."""

from collections import Counter, defaultdict
from functools import partial

from wb import assembly_faces, assembly_layout
from wb.common import fields, number, require, vector
from wb.furnishing import existing_faces, reachable, use_face, wall_candidates
from wb.parametric.kit import COLORS, EDIT_COLORS

VERSION = "Assembly-2"
LEGACY = "Assembly-1"
PALETTE = (
    "limestone",
    "jade",
    "iron",
    "ebony",
    "brass",
    "ochre",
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
    for w, h in [(1.85, 1.25), (1.60, 0.9), (1.3, 0.65), (0.85, 0.58), (0.55, 0.45)]:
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


def face_of(row):
    return row[7] if len(row) == 10 else "top"


def check_mount(row, cell, previous):
    face = face_of(row)
    if row[1]:
        return assembly_faces.check_contact(cell, previous[row[1] - 1], face)
    require(face == "top" and abs(cell[2] - cell[5] / 2) <= 3e-6, "底部零件必须落地")
    return round(cell[3] * cell[4], 8)


def check_clear(index, part, previous):
    for j, other in enumerate(previous, 1):
        require(
            any(
                abs(part[k] - other[k]) >= (part[k + 3] + other[k + 3]) / 2 - 1e-6
                for k in (0, 1, 2)
            ),
            f"第{index}件与第{j}件重叠",
        )


def positions(parts, limit, version=None):
    require(isinstance(parts, list) and 3 <= len(parts) <= 24, "装配需要3至24个零件")
    if version is None:
        version = (
            VERSION if isinstance(parts[0], list) and len(parts[0]) == 10 else LEGACY
        )
    result = []
    for index, row in enumerate(parts, 1):
        require(
            isinstance(row, list) and len(row) == {VERSION: 10, LEGACY: 8}.get(version),
            "装配行与版本不符",
        )
        name, on, x, y, w, d, h = row[:7]
        color = row[-1]
        require(
            isinstance(name, str)
            and 0 < len(name.strip()) <= 24
            and isinstance(color, str)
            and color in EDIT_COLORS
            and type(on) is int
            and 0 <= on < index
            and number(x, -1, 1)
            and number(y, -1, 1)
            and all(number(v, 0.012, 1.95) for v in (w, d, h)),
            f"第{index}件的材料、尺寸或支承编号无效",
        )
        bottom = 0 if on == 0 else result[on - 1][2] + result[on - 1][5] / 2
        if version == VERSION:
            require(number(row[8], 0, 1.95), "部件中心高度无效")
            bottom = row[8] - h / 2
        part = (x, y, bottom + h / 2, w, d, h)
        require(
            abs(x) + w / 2 <= limit[0] / 2 + 1e-6
            and abs(y) + d / 2 <= limit[1] / 2 + 1e-6
            and bottom >= -1e-6
            and bottom + h <= limit[2] + 1e-6,
            f"第{index}件超出可用空间",
        )
        check_mount(row, part, result)
        check_clear(index, part, result)
        result.append(part)
    return result


def build(c, room, z, assembly):
    fields(assembly, "version name site parts")
    require(
        assembly["version"] in (LEGACY, VERSION)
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
        assembly["parts"],
        positions(assembly["parts"], site["limitM"], assembly["version"]),
    ):
        dx, dy = assembly_faces.turn(side, u, v)
        if side in ("west", "east"):
            w, d = d, w
        c.box("module", row[-1], x + dx, y + dy, z + h, w, d, t, 0.002)
        index.nodes[index.paths[-1]]["name"] = row[0]
    c.room_parts[room["id"]].extend(range(before, len(c.cells)))
    index.room = index.unit = None


def verify(c):
    """Recheck face contact after all overrides, including one selected leaf."""
    for level, rooms in c.subdivision.items():
        for room in rooms:
            for k, assembly in enumerate(room.get("assemblies", []), 1):
                floor = 0.16 + (int(level[5:]) - 1) * c.pitch
                cells = [
                    assembly_faces.local_cell(c.cells[i][3:9], assembly["site"], floor)
                    for i in c.index.members(room["id"] + f"/assembly{k}")
                ]
                require(len(cells) == len(assembly["parts"]), "零件数量变化")
                for i, (row, cell) in enumerate(zip(assembly["parts"], cells)):
                    check_mount(row, cell, cells)
                    if assembly["version"] == VERSION:
                        check_clear(i + 1, cell, cells[:i])
                        require(cell[2] - cell[5] / 2 >= -3e-6, "零件穿过地面")


REVIEW = """独立复核匿名实物。图片如有依次为门口原案、新案及新件近景。boxesM 每行为静态实心长方体的中心XYZ、三轴尺寸、材料，建筑局部东、北、上，米。localM 每行是从使用者看向墙面的横向中心、纵向中心、底高、宽、深、顶高，向右、向后为正，单位米。按实测坐标区分前后、左右、高低。没有曲面或可动结构。只交 {"decision":"adopt","reason":"直接可量的作用及限制","status":"uncertain"}。只有既有实物未受损且实测尺寸、朝向和外形对目标活动有可辨认的具体改善，才选 adopt。普通方块无法辨认用途时选 reject。status 独立评估整个活动，缺证或仅部分改善填 uncertain，确有直接依据才填 supported。"""
VERIFY = """忽略设计者意图和物件名称，独立审核新增实物。boxesM 是静态实心长方体的中心XYZ、三轴尺寸、材料，局部东、北、上，米。localM 每行是从使用者看向墙面的横向中心、纵向中心、底高、宽、深、顶高，向右、向后为正，单位米。按实测坐标区分前后、左右、高低。没有曲面或可动结构。仅交 pass 布尔和 issues 字符串数组。依据真实尺度与结构，判断是否为用户要求提供了可辨认的实际改善，不得猜测未见内容物。仅复核此组增量，核实尺寸、真实接触与使用面的可辨作用，不用该组证明无关分室，全楼另行复核。"""


IDENTIFY = """不提供房名和任务目标。仅凭这一组局部实物，交 {"observed":"外形、尺寸和最容易辨认的实物用途","unknown":"无法证明的属性"}，各限160字。每件均为静态实心长方体。localM 每行是横向中心、纵向中心、底高、宽、深、顶高，向右、向后为正，单位米，materials 为同序材料。不知道的写不确定。"""
EVIDENCE_RULE = """ 楼内首层地面在 Z=0.16 米，localM 的底高相对地面。supportOn 对每件实测接触父件，supportFaces 给出接触面、楼内朝向和包围盒接触面积（平方米），不证明承重或运动，编号从1起，0为地面。frontRectM 是本组正面0.9米深的平面范围，blockedBy 是其中侵入的低位实物组。 blind 是不知用途的独立观察。与原话不同时，核对实物中是否有可量的依据消除疑点。不得从所求功能推断不存在的形状和动作。若需要未见结构才能解释改善，必须否决。"""


def identify(run, task, step, detail, frame, oblique=None):
    if getattr(run, "approved_changes", None):
        return None
    images = [frame] if getattr(run.model, "vision", False) else None
    if images and oblique is not None:
        images.append(oblique)
    reply = run.ask(
        "Q",
        "assess",
        IDENTIFY,
        dict(localM=detail["localM"], materials=[b[-1] for b in detail["boxesM"]]),
        images=images,
    )
    fields(reply, "observed unknown")
    require(
        all(isinstance(v, str) and v.strip() and len(v) <= 300 for v in reply.values()),
        "独立实物辨认无效",
    )
    run.log(
        "assembly_blind",
        task=task.id,
        step=step,
        imageCount=len(images or []),
        result=reply,
    )
    return reply


def inspect_parts(c, asset, path, site):
    """Measure each bound mesh in building and visitor coordinates, without labels."""
    import numpy as np

    from wb import components

    spans = components.binding(c, asset.mesh)["spans"]
    xyz = np.asarray(asset.mesh["positions"]).reshape(-1, 3)
    indices = np.asarray(asset.mesh["indices"])
    boxes = []
    local = []
    x, y = site["centerM"]
    wall = site["wall"]
    for i in c.index.members(path):
        start, count = spans[c.index.paths[i]]
        points = xyz[indices[start : start + count]]
        low, high = points.min(0), points.max(0)
        center = (high + low) / 2
        size = high - low
        require(
            np.allclose([*center, *size], c.cells[i][3:9], atol=3e-6, rtol=0),
            "装配网格与配方不符",
        )
        boxes.append(
            [*center.round(6).tolist(), *size.round(6).tolist(), c.cells[i][2]]
        )
        a, b = center[0] - x, center[1] - y
        u, v = {"north": (a, b), "south": (-a, -b), "west": (b, -a), "east": (-b, a)}[
            wall
        ]
        w, d = size[:2] if wall in ("north", "south") else size[1::-1]
        local.append(
            [round(float(t), 6) for t in (u, v, low[2] - 0.16, w, d, high[2] - 0.16)]
        )
    return boxes, local


def detail_cameras(site, boxes):
    x, y = site["centerM"]
    dx, dy = {"north": (0, -1), "south": (0, 1), "west": (1, 0), "east": (-1, 0)}[
        site["wall"]
    ]
    distance = max(1.35, site["limitM"][1] / 2 + 0.9)
    camera = ([x + distance * dx, y + distance * dy, 1.48], [x, y, 1.09], 90)
    lateral = site["limitM"][0] * 0.45
    center = [
        (
            min(b[j] - b[j + 3] / 2 for b in boxes)
            + max(b[j] + b[j + 3] / 2 for b in boxes)
        )
        / 2
        for j in range(3)
    ]
    oblique = (
        [x + distance * dx - lateral * dy, y + distance * dy + lateral * dx, 1.3],
        center,
        106,
    )
    return dict(front=camera, oblique=oblique)


def closeup(run, task, built, path, site, step, multi=False):
    from wb import sight

    c, asset, slots, _ = built
    boxes, local = inspect_parts(c, asset, path, site)
    poses = detail_cameras(site, boxes)
    camera = poses["front"]
    pieces = sight.partition(c, asset, slots, path)
    view, frame = sight.measure(pieces, path, camera)
    evidence = dict(
        boxesM=boxes, localM=local, cameraMdeg=camera, widthPx=sight.WIDTH, **view
    )
    frames = dict(detail=frame)
    if multi:
        oblique = poses["oblique"]
        profile, frames["oblique"] = sight.measure(pieces, path, oblique)
        evidence["oblique"] = dict(cameraMdeg=oblique, **profile)
    if hasattr(run, "capture"):
        run.capture(f"sight-{task.id}-{step}", frames)
    run.log(
        "assembly_detail",
        task=task.id,
        step=step,
        path=path,
        assetHash=asset.id,
        **evidence,
    )
    return evidence, frame, frames.get("oblique")


def contact_evidence(path, wall, observation, detail, parts=None):
    """Measure contacts and a 0.90 m standing strip from packed room geometry."""
    groups = {r["path"]: r for r in observation["groups"]}
    target = groups[path]
    rect = (*target["minM"][:2], *target["maxM"][:2])
    face = use_face(rect, wall)
    blocked = [
        key
        for key, row in groups.items()
        if key != path
        and row["minM"][2] < 2.2
        and overlaps(face, (*row["minM"][:2], *row["maxM"][:2]))
    ]
    cells = detail["localM"]
    support = []
    faces = []
    measured = []
    if parts is not None:
        require(len(cells) == len(parts), "零件数量变化")
    for i, (x, y, z, w, d, high) in enumerate(cells):
        if parts is not None:
            row = parts[i]
            cell = (x, y, (z + high) / 2, w, d, high - z)
            area = check_mount(row, cell, measured)
            measured.append(cell)
            support.append([row[1]])
            faces.append(
                dict(
                    face=face_of(row),
                    normalBuilding=assembly_faces.normal(wall, face_of(row)),
                    areaM2=area,
                )
            )
            continue
        on = (
            [0]
            if abs(z) <= 3e-6
            else [
                j + 1
                for j, (a, b, _, u, v, top) in enumerate(cells[:i])
                if abs(z - top) <= 3e-6
                and abs(x - a) <= u / 2 + 3e-6
                and abs(y - b) <= v / 2 + 3e-6
            ]
        )
        require(on, "装配实测支承缺失")
        support.append(on)
    return dict(
        supportOn=support,
        supportFaces=faces,
        frontRectM=[round(t, 5) for t in face],
        blockedBy=blocked,
    )


def review_increment(run, task, step, data, images):
    """Retry a malformed response once. Never retry a valid rejection."""
    from wb.common import Invalid
    from wb.model import InvalidModelReply

    guide = REVIEW + EVIDENCE_RULE
    for turn in (1, 2):
        try:
            decision = run.ask("Q", "assess", guide, data, images=images)
        except InvalidModelReply as exc:
            if turn == 2:
                raise
            run.log("assembly_format", task=task.id, step=step, reason=str(exc))
            guide += " 上次未能解析，请只返回有效的 JSON 对象，理由限 160 字。"
            continue
        try:
            fields(decision, "decision reason status")
            require(
                decision["decision"] in ("adopt", "reject")
                and decision["status"] in ("uncertain", "supported")
                and isinstance(decision["reason"], str)
                and decision["reason"].strip(),
                "复核结论无效",
            )
            return decision
        except Invalid as exc:
            if turn == 2:
                raise
            run.log("assembly_format", task=task.id, step=step, reason=str(exc))
            guide += " 上次格式无效。仅提交 decision（adopt 或 reject）、reason（非空说明）、status（uncertain 或 supported）三个字段。"


def matches(parts, detail):
    if not len(parts) == len(detail["localM"]) == len(detail["boxesM"]):
        return False
    for row, local, box in zip(parts, detail["localM"], detail["boxesM"]):
        x, y, bottom, w, d, top = local
        if (
            (len(row) == 10 and abs(row[8] - (bottom + top) / 2) > 3e-6)
            or row[-1] != box[-1]
            or any(
                abs(a - b) > 3e-6 for a, b in zip(row[2:7], [x, y, w, d, top - bottom])
            )
        ):
            return False
    return True


def update_review(summary, rooms, gap, status, reason):
    from wb.floor_review import activities

    checks = [
        dict(row, activity=gap["activity"][:300], status=status, reason=reason[:300])
        if row["id"] == gap["id"]
        else row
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
    parts = proposal["parts"]
    positions(parts, site["limitM"])
    target["assemblies"] = [
        dict(
            version=VERSION if len(parts[0]) == 10 else LEGACY,
            site=site,
            name=proposal["name"],
            parts=parts,
        )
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
        public_profile=c.public_profile,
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
    checks = {r["id"]: r for r in summary["assessment"]["checks"]}
    target = summary["query"]["target"]
    priority = summary.get("supplement", {}).get("id")
    candidates = {}
    value = getattr(getattr(flow, "project", None), "value", None)
    for room in sorted(
        c.subdivision["level1"], key=lambda r: (r["id"] != target, r["id"] != priority)
    ):
        key = room["id"]
        if key != target and checks[key]["status"] == "supported":
            continue
        offers = sites(c, room)
        if not offers:
            run.log("assembly_unavailable", task=parent.id, room=key)
            continue
        candidates[key] = dict(sites=offers, reusable=reusable(value, offers))
        if len(candidates) >= 6:
            break
    if not candidates:
        return initial, summary
    task = run.part(parent, owner, "assemblyRevision", "首层 · 新设施试装")
    chosen = initial
    try:
        request = dict(
            ctx,
            query=summary["query"],
            checks=list(checks.values()),
            candidates=candidates,
        )
        route = run.ask("E", "propose", ROUTE, request, task)
        run.log(
            "assembly_route", task=task.id, choice=route, candidates=list(candidates)
        )
        if isinstance(route, dict) and set(route) == {"skip"}:
            return initial, summary
        fields(route, "id quote activity source reason")
        key = route["id"]
        require(
            all(isinstance(v, str) and len(v) <= 400 for v in route.values())
            and key in candidates
            and route["quote"].strip()
            and route["quote"] in ctx["intent"]
            and route["activity"].strip()
            and route["reason"].strip(),
            "选址必须引用原话并绑定实测房间",
        )
        option = candidates[key]
        source = route["source"]
        require(
            not source or any(k["id"] == source for k in option["reusable"]),
            "待复用组不在场地内",
        )
        gap = dict(checks[key], activity=route["activity"], quote=route["quote"])
        if not source and gap["status"] == "supported":
            reason = "建造代理指出实物缺口，独立复核前暂不认定满足 · " + route["reason"]
            summary = update_review(summary, ctx["rooms"], gap, "uncertain", reason)
            gap = dict(gap, status="uncertain", reason=reason[:300])
            run.log(
                "assembly_dispute",
                task=task.id,
                room=key,
                before=checks[key],
                after=gap,
            )
        if source:
            summary = update_review(
                summary, ctx["rooms"], gap, "uncertain", "指定装配尚未核对一致性"
            )
        chosen, summary = attempt(
            flow,
            task,
            ctx,
            initial,
            summary,
            option["sites"],
            gap,
            catalog=option["reusable"],
            source=source,
        )
        return chosen, summary
    finally:
        if run.active():
            run.deliver(
                task, task.brief(), {next(iter(task.scope)): chosen[1].id}, uid()
            )


ROUTE = """你是首层的建造代理，选择最需要试装的地点。根据用户原话、各室实物与 Q 的疑点独立判断，优先补足明确指定的实物和活动。通用柜台与特定内容物不同，不能只凭 Q 初步判定或房名猜测已完成。不要把自拟附加功能当作必需品。只交 {"id":"candidates中的房间编号","quote":"用户原话连续片段","activity":"原话支持的具体活动","source":"","reason":"选择此处的实物依据"}。如用户要求沿用项目实物，必须选用户指定的房间和其中匹配的 reusable 编号填入 source，普通场景留空。若无需或无法通过新增单组独立静态长方体装配改善，交 {"skip":"原因"}。"""


REUSE = """ reusable 是同一工程已确认且能放入当前场地的设施。parts 为名称、支承编号、中心横纵米数、宽深高米、可选的贴装面及中心高米、材料。用户要求沿用已有设施时优先复用匹配实物，交 {"reuse":"已有编号","wall":"可用墙面","purpose":"使用与接近方式"}，可在 walls 中另选位置和朝向。完整保留该组实际尺寸和材料，不能用其替代其他功能。"""


def reusable(value, offers):
    """Rebind current, confirmed geometry only. Do not pass scene text or source paths."""
    from wb import components
    from wb.common import Invalid

    catalog = []
    if value is None:
        return catalog
    for obj in value.data["objects"]:
        recipe = (obj.get("geometry") or {}).get("architecture") or {}
        rooms = (recipe.get("subdivision") or {}).get("level1", [])
        if not any(r.get("assemblies") for r in rooms):
            continue
        c = components.restore(recipe)
        for room in rooms:
            for i, kit in enumerate(room.get("assemblies", []), 1):
                path = room["id"] + f"/assembly{i}"
                boxes, local = inspect_parts(
                    c, value.assets[obj["assetRef"]], path, kit["site"]
                )
                parts = [
                    [
                        row[0],
                        row[1],
                        x,
                        y,
                        w,
                        d,
                        round(top - bottom, 6),
                        *(
                            [face_of(row), round((bottom + top) / 2, 6)]
                            if len(row) == 10
                            else []
                        ),
                        box[-1],
                    ]
                    for row, box, (x, y, bottom, w, d, top) in zip(
                        kit["parts"], boxes, local
                    )
                ]
                walls = []
                for site in offers:
                    try:
                        rebuilt = positions(parts, site["limitM"])
                    except Invalid:
                        continue
                    if all(
                        abs(p[2] - p[5] / 2 - b[2]) < 3e-6
                        for p, b in zip(rebuilt, local)
                    ):
                        walls.append(site["wall"])
                if walls:
                    catalog.append(
                        dict(
                            id=f"group{len(catalog) + 1}",
                            name=kit["name"],
                            parts=parts,
                            walls=walls,
                        )
                    )
                    if len(catalog) >= 3:
                        return catalog
    return catalog


def remaining_sites(kit, offers, previous):
    return [s for s in offers if s["wall"] != previous and s["wall"] in kit["walls"]]


def attempt(
    flow,
    task,
    ctx,
    initial,
    summary,
    offers,
    gap,
    *,
    catalog=(),
    source="",
    inspection=None,
):
    from wb import architecture, assembly_draft, draft_observation, sight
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
    staged = bool(
        inspection and not source and getattr(run.model, "assembly_drafts", False)
    )
    drafts = None
    guide = assembly_draft.CORE if staged else assembly_layout.DESIGN
    if inspection:
        brief["existing"] = inspection["proof"]
        guide += " 依据旧组实测，保留已有成果。只补缺失部分。若近检已足够支撑活动，放弃试装。"
    if staged:
        criteria = assembly_draft.criteria(run, task, ctx["intent"], gap)
        inspection = dict(inspection, criteria=criteria)
        brief["criteria"] = criteria
    if source:
        guide += REUSE
        brief["reusable"] = [k for k in catalog if k["id"] == source]
    run.log("assembly_request", task=task.id, version=VERSION, **brief)
    tried = set()
    resume = None
    frozen = None
    for step in (1, 2):
        if resume is not None:
            proposal = resume
            run.log(
                "assembly_resume",
                task=task.id,
                step=step,
                baseStep=step - 1,
                proposal=proposal,
            )
        else:
            proposal = run.ask("E", "propose", guide, brief, task)
        resume = None
        run.log("assembly_proposal", task=task.id, step=step, proposal=proposal)
        if isinstance(proposal, dict) and set(proposal) == {"skip"}:
            break
        try:
            if (
                isinstance(proposal, dict)
                and "purpose" not in proposal
                and gap.get("quote")
            ):
                # The routing E already specified an activity bound to a user quote.
                proposal = dict(proposal, purpose=gap["activity"][:240])
            reuse = isinstance(proposal, dict) and "reuse" in proposal
            fields(
                proposal, "reuse wall purpose" if reuse else "name wall mounts purpose"
            )
            site = next(
                (s for s in brief["sites"] if s["wall"] == proposal["wall"]), None
            )
            require(site, "必须选择可用场地")
            require(
                not source or (reuse and source == proposal["reuse"]),
                "必须沿用指定的实物组",
            )
            if reuse:
                require(source, "未选择复用来源")
                kit = next((k for k in catalog if k["id"] == proposal["reuse"]), None)
                require(kit and site["wall"] in kit["walls"], "复用对象或场地不符")
                parts = kit["parts"]
                name = kit["name"]
                run.log(
                    "assembly_reuse",
                    task=task.id,
                    step=step,
                    source=kit["id"],
                    wall=site["wall"],
                )
            elif staged:
                if drafts is None:
                    drafts = assembly_draft.Drafts(site, brief["materials"])

                preview = partial(
                    draft_observation.preview,
                    flow,
                    task,
                    initial,
                    offers,
                    site,
                    proposal,
                    brief,
                )
                selected = assembly_draft.draft(
                    run,
                    task,
                    step,
                    brief,
                    proposal,
                    site,
                    drafts,
                    preview=preview
                    if step == 1 and getattr(run.model, "draft_observation", False)
                    else None,
                )
                if selected is None:
                    break
                proposal, parts = selected
                name = proposal["name"]
                resume = proposal
            else:
                name = proposal["name"]
                parts = assembly_layout.prepare(run, task, step, brief, proposal, site)
            positions(parts, site["limitM"])
            recipe = dict(
                name=name,
                wall=proposal["wall"],
                parts=parts,
                purpose=proposal["purpose"],
            )
            run.log(
                "assembly_resolved", task=task.id, step=step, site=site, parts=parts
            )
            c = design_trial(initial[0], key, offers, recipe)
            built = (c, *architecture.realize(c, flow.builder, run.active))
            require(built[1].id not in tried, "试案与已核查网格重复")
            tried.add(built[1].id)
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
            if str(exc).startswith(("拒绝", "动作未获授权", "鉴权", "访问被拒")):
                raise
            if staged and drafts is not None and not drafts.states:
                drafts = None
            if isinstance(exc, assembly_layout.Unresolved) and step == 1:
                resume = exc.proposal
                brief = dict(brief, resumeMounts=True)
            else:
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
        detail, frame, oblique = closeup(
            run, task, built, path, site, step, len(parts[0]) == 10
        )
        contacts = contact_evidence(path, site["wall"], after, detail, parts)
        run.log(
            "assembly_contact",
            task=task.id,
            step=step,
            path=path,
            assetHash=built[1].id,
            **contacts,
        )
        detail.update(contacts)
        differences = None
        if step == 1 and drafts is not None and drafts.preview:
            frames_before, measured = drafts.preview
            differences = draft_observation.compare(
                run,
                task,
                built,
                path,
                frames_before,
                measured["draft"],
                drafts.last_trial,
                step=1,
            )
        if frozen is not None:
            differences = draft_observation.compare(
                run,
                task,
                built,
                path,
                frozen,
                brief["observation"]["draft"],
                drafts.last_trial,
            )
            if not any(row["changedPx"] for row in differences.values()):
                run.log(
                    "assembly_rejected",
                    task=task.id,
                    step=step,
                    reason="同机位目标像素无变化，停止重复送审",
                )
                break
        if source:
            require(matches(parts, detail), "复用后组件相对位置、材料或尺寸改变")
            run.log(
                "assembly_match",
                task=task.id,
                source=source,
                path=path,
                parts=len(parts),
            )
        data = dict(
            intent=ctx["intent"],
            roomId=key,
            reusedAsMeasured=bool(source),
            blind=identify(run, task, step, detail, frame, oblique),
            activity=gap["activity"],
            before=before,
            after=after,
            path=path,
            detail=detail,
            wall=proposal["wall"],
        )
        guard = None
        if inspection:
            from . import fixture_review

            if differences is not None:
                data["sameViews"] = {k: v["changedPx"] for k, v in differences.items()}
            data["existing"] = fixture_review.compact(inspection["proof"])
            guard = fixture_review.verify_addition(
                run, task, step, initial, built, data, inspection, frame
            )
            data["fieldCheck"] = guard
        decision = review_increment(
            run,
            task,
            step,
            data,
            (frames + images + [frame]) if frames and images else None,
        )
        verify = VERIFY + EVIDENCE_RULE
        if inspection:
            verify += " 核对 existing 旧物与增量，若重复已有功能、缺使用面、站位、明确要求的动线/入口可见性或损失邻区通行，必须否决。fieldCheck.verified 必须为真。仅室内使用不要求入口看见。"
        verdict = run.ask("F", "check", verify, data)
        fields(verdict, "pass issues")
        adopted = (
            decision["decision"] == "adopt"
            and (not staged or decision["status"] == "supported")
            and verdict.get("pass") is True
            and verdict["issues"] == []
            and not detail["blockedBy"]
            and detail["visiblePx"] > 100
            and (
                guard["verified"]
                if guard is not None
                else after["visiblePx"].get(path, 0) > 100
            )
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
            if guard is not None:
                revised.update(
                    {
                        k: guard[k]
                        for k in (
                            "activityEvidence",
                            "access",
                            "stationView",
                            "views",
                            "query",
                        )
                        if k in guard
                    }
                )
            return built, dict(
                revised,
                addition=dict(
                    path=path,
                    detail=detail,
                    observed=after,
                    reusedAsMeasured=bool(source),
                    **(
                        dict(features=guard["features"], blind=data["blind"])
                        if staged
                        else {}
                    ),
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
                requiredPxExclusive=100 if guard is None else None,
                fieldCheck=guard,
                blind=data["blind"],
                detail=detail,
            ),
        )
        if step == 1 and staged and getattr(run.model, "draft_observation", False):
            frozen, brief["observation"] = draft_observation.inspect(
                run,
                task,
                built,
                data,
                dict(decision=decision, verdict=verdict),
                drafts.last_trial,
                proposal["mounts"],
            )
        if source:
            alternatives = remaining_sites(kit, offers, site["wall"])
            if not alternatives:
                break
            brief["sites"] = alternatives
            brief["reusable"] = [dict(kit, walls=[s["wall"] for s in alternatives])]
    if source:
        summary = update_review(
            summary, ctx["rooms"], gap, "uncertain", "指定组试装未采纳，保留原稿"
        )
    run.log("assembly_rollback", task=task.id, room=key, retainedHash=initial[1].id)
    return initial, summary
