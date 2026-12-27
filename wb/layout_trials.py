"""LayoutTrials-8. Rehearse one room on independent first-floor cell models, ENU m."""

from collections import Counter
from copy import deepcopy
from math import hypot

import numpy as np

from . import (
    access,
    activity_space,
    components,
    interior_design,
    layout_coverage,
    layout_metrics,
    layout_scope,
    layout_space,
    layout_targets,
    projection,
    sight,
    stations,
    studio,
    use_routes,
    workroom,
)
from .common import Invalid, canonical, digest, fields, number, require
from .parametric.kit import Mesh, surface
from .room_relations import clear, footprint
from .scene import candidate_pairs
from .urban.observer import png

VERSION = "LayoutTrials-8"
WIDTH = 420
FACES = ("south", "east", "north", "west")
FOCUS = """你是空间设计负责人。正式建模前，从用户原话与场地找出最影响全室体验、尚不确定的一处活动组织问题。试排时只交 {"mode":"repair或layout","surface":"使用面叶件名","room":"房间id","kit":"可调整的一种家具键","index":1,"quote":"连续用户原文","activity":"使用者的动作","question":"需要实物对照的空间问题或拒绝理由"}。index 为这种家具从1起的观察对象序号，两稿查同一件。仅从 movable 选择。硬约束、已确认细节、显式方位和通行不可牺牲。"""
DRAFT = """你是全室布置设计师。针对负责人问题，自行设计两种能回答问题的结构方案并调用试建工具。返回 {"trials":[{"idea":"空间组织假设与预计观察差异","moves":[[[1,2],"shift",0,0,"north"]]}]}。trials 按 requested 顺序各一项。两稿都独立从同一 originalM 出发，不能在另一稿上叠加。允许一稿用空 moves 明确保留原组织作对照。不得仅互换序号、改名或微移。两稿间至少两组的朝向或位置明显不同，移动至少0.6米，注意对称实物转半圈可能完全相同。
每条 moves 是 [序号数组,操作,x,y,操作面]，未列序号不变，一件仅一次。shift 在原位加位移，place 为单件绝对中心，mirrorX 或 mirrorY 按房间中心左右或前后翻转中心和操作面再加位移。操作面 keep 随操作，或指定 south/north/east/west（人所在一侧，覆盖操作）。房间西南角为零，单位米，x东y北。originalM 每项为 [序号,x,y,操作面]。sizeM 是房间宽深，unitM 是向南时家具宽深，朝东西时对调。fixedM 是不可动外框。外缘离墙0.20米，距家具和门内禁区0.17米，正面另留0.86米操作空间。遵守中央净带、原话和确认的要求。尽量利用可行的轴向，狭窄时可在原位转向。不要移动其他家具、增减或更换工序。"""
OBSERVE = """独立观察一稿建筑构件包络投影。按图序分别写入口第一眼、去顶全室的活动组织、指定实物前方可达位置所见与局限。缺使用位图或未供图时仅据匿名测量，不能猜用途或声称看见。只交 {"entry":"", "room":"", "use":"", "risk":""}，每项限100字。简化投影不表示真实光照、细节或动态操作。"""
DECIDE = """你是设计负责人。结合原话、确认要求、两稿的实际位置、可见像素、通行和独立观察作选择。只交 {"choice":"A或B或base","advantage":"依据本稿观察和数据，说明胜处","cost":"另一稿的优势、代价或未解决问题"}。不得以试案数量、面积利用或可见像素单项替代判断。不能牺牲原要求和通行，证据不足可选base拒绝两案。入口与顶视固定，use从同件正面站位跟随。禁止将包络投影视作最终实景验收。"""


FOCUS += """ quote 只能逐字摘录 intent，不能摘录 confirmedDetail 或自行转述。先找人与之直接接触的使用面，挡路物只列作可能原因，不能代替活动目标。screen 是按实物朝向与入口步行网格抽查整组正面，false 表示需调查，不代表使用面已验证。先逐组核对原话所需的活动，尤其检查有未达正面的真实瓶颈。mode 选 repair 时，index 为受阻对象，从 surfaces[room][kit] 逐字选一个同类共有的实际使用面叶件名写入 surface。将实测所有同类叶件及室内连通，比较原位与一处动作对其他使用者的影响。勿选装饰、内容物或把组名当叶件。mode 选 layout 时也要选定同类使用面，比较整室至少两组的协作、朝向或通行。若受保护、需上级改变隔墙或无法保证硬约束，按下文另交 refer。位置为建筑局部 ENU 米。"""
FOCUS += layout_metrics.BRIEF + layout_coverage.GUIDE + layout_space.GUIDE
FOCUS += layout_targets.GUIDE
FOCUS += " 引用原话时保留实际覆盖范围与可见、取用等限定。goal 是待试的设计改善，用户要求将另行绑定到实物。"
DECIDE += " 仅决定是否保留本次局部改变。通行端点、核心物件、完整活动须分别判断。局部站位有净改善且无损时可以保留有待办的稿，列明尚缺实物和未达使用面，不能宣称整室通过。若其他代价更大或本处有疑点可拒绝。每稿的 actualChange 是实测变更，eastM 正东负西、northM 正北负南。只按真实位移说明，不猜列名和预期。空表表示原位。"
DRAFT += """ focus.index 仅是复查视点对应的物件，设计对象是整组。每个非空方案都要实际改变至少两件，单件动作不能代表全室方案。尽量让两个不同组织都有实测依据。freedom 列出每种单步 shift 在其余物件固定时逐件测得的自由度。每行是 [可用序号集合,"shift",dx,dy,操作面]。按设计意图自行选择序号子集与动作，可混合多行，组合后仍需复测。优先从可用自由度中组织整排或多组方案，不能把同一序号写入两行。如前次发生冲突，需改换动作或范围，已通过的稿在 accepted 中。"""


def choices(room, *, minimum=2):
    if layout_targets.restriction(room):
        return {}
    counts = Counter(s[0] for s in interior_design.placements(room, 16))
    return {
        k: n
        for k, n in counts.items()
        if n >= minimum and not layout_targets.restriction(room, k)
    }


def direction(room, turn):
    return FACES[2 - turn if room["northDoor"] and turn in (0, 2) else turn]


def supply(room):
    # Match Studio-1's conservative envelope for open racks. Never rewrite them.
    return [
        ("locker", x, y, 0) for _, x, y in room.get("workroom", {}).get("stores", [])
    ]


def fixed_content(room):
    return {
        p["support"].rpartition("/")[0]
        for p in room.get("portableKit", {}).get("placements", [])
    }


def brief(room, kind):
    a, b, d, e = room["boundsM"]
    w, h = d - a, e - b
    units, fixed = [], []
    for k, x, y, t in [*interior_design.placements(room, 16), *supply(room)]:
        if k == kind:
            units.append(
                [len(units) + 1, round(x - a, 5), round(y - b, 5), direction(room, t)]
            )
        else:
            fixed.append([round(v, 5) for v in footprint((k, x - a, y - b, t))[0]])
    return dict(
        sizeM=[w, h],
        unitM=interior_design.SIZES[kind],
        originalM=units,
        protectedIndices=[
            n for n, *_ in units if f"{room['id']}/{kind}{n}" in fixed_content(room)
        ],
        fixedM=fixed,
        deniedM=[
            w / 2 - 0.78,
            h - 1.55 if room["northDoor"] else 0,
            w / 2 + 0.78,
            h if room["northDoor"] else 1.55,
        ],
        centralClearM=1.2 if room.get("workroom", {}).get("passage") else 0,
        equipment=room.get("equipment"),
        groups=room.get("workroom", {}).get("groups"),
    )


def arrange(room, kind, moves):
    """Apply E's exact operations. No search, substitution or automatic nudges."""
    require(isinstance(moves, list) and len(moves) <= 16, "moves 为数组")
    if not moves:
        return
    a, b, d, e = room["boundsM"]
    w, h = d - a, e - b
    poses = [list(s) for s in interior_design.placements(room, 16)]
    before = deepcopy(poses)
    ids = [i for i, s in enumerate(poses) if s[0] == kind]
    used = set()
    for row in moves:
        require(isinstance(row, list) and len(row) == 5, "动作需五项")
        targets, op, dx, dy, face = row
        require(
            isinstance(targets, list)
            and 0 < len(targets) <= len(ids)
            and op in ("shift", "place", "mirrorX", "mirrorY")
            and (op != "place" or len(targets) == 1)
            and number(dx, -w, w)
            and number(dy, -h, h)
            and face in (*FACES, "keep"),
            "核对序号、操作、米数和操作面",
        )
        for n in targets:
            require(
                type(n) is int and 1 <= n <= len(ids) and n not in used,
                "序号越界或重复",
            )
            require(
                f"{room['id']}/{kind}{n}" not in fixed_content(room),
                "不得移动已核验内容的承载组",
            )
            used.add(n)
            i = ids[n - 1]
            _, x, y, t = poses[i]
            if op == "place":
                x, y = a, b
            elif op == "mirrorX":
                x = a + d - x
                if abs(t) == 1:
                    t = -t
            elif op == "mirrorY":
                y = b + e - y
                if t in (0, 2):
                    t = 2 - t
            if face != "keep":
                t = next(v for v in (0, 1, 2, -1) if direction(room, v) == face)
            poses[i] = [kind, x + dx, y + dy, t]
    local = [stations.local(room, s) for s in [*poses, *supply(room)]]
    blocks = [footprint(s) for s in local]
    # Do not impose a new desk clearance on an unrelated, already placed seat.
    # Keep its original envelope and check both directions against every move.
    changed = {i for i in ids if poses[i] != before[i]}
    conflicts = []
    for n, i in enumerate(ids, 1):
        l, f, r, t = rect = blocks[i][0]
        pad = studio.envelope(local[i])
        msg = f"第{n}件 "
        if i in changed and (
            min(l, f, w - r, h - t) < 0.19999
            or min(pad[0], pad[1], w - pad[2], h - pad[3]) < 0.13999
        ):
            conflicts.append(msg + "靠墙过近或操作面出界")
        if i in changed and not clear(rect, [(w / 2 - 0.78, 0, w / 2 + 0.78, 1.55)]):
            conflicts.append(msg + "侵入门口")
        require(
            i not in changed
            or not room.get("workroom", {}).get("passage")
            or r <= w / 2 - 0.6
            or l >= w / 2 + 0.6,
            msg + "侵入中央净带",
        )
        for j, (other, k, _) in enumerate(blocks):
            if i != j and (i in changed or j in changed):
                label = str(ids.index(j) + 1) if j in ids else k
                if not clear(pad, [other]):
                    conflicts.append(msg + "实体或正面操作空间与 " + label + " 冲突")
                if (
                    i in changed
                    and j not in ids
                    and not clear(studio.envelope(local[j]), [rect])
                ):
                    conflicts.append(msg + "挡住邻组操作面 " + label)
    require(not conflicts, "，".join(conflicts[:8]))
    require(interior_design.accessible(w, h, blocks), "房间内部存在不可达家具")
    if "stations" in room and room["stations"]["kit"] != kind:
        # The bound kit owns the pattern, task sequence and lights. Only splice
        # the requested secondary poses, including when the ledger has a tail.
        ledger = room["stations"]["poses"]
        room["stations"] = dict(
            room["stations"],
            poses=[poses[i] if i in changed else p for i, p in enumerate(ledger)],
        )
        return
    room["stations"] = dict(
        version=stations.VERSION, kit=kind, pattern="custom", poses=poses
    )
    if wr := room.get("workroom"):
        wr["lights"] = (
            studio.lighting(poses, room)
            if wr["version"] == studio.VERSION
            else workroom.lighting(poses, kind, room)
        )


def freedom(room, kind):
    """Measure independent degrees of freedom. No combination is selected here."""
    inventory = brief(room, kind)["originalM"]
    steps = [(0, 0, face) for face in FACES]
    for amount in (-1.2, -0.7, 0.7, 1.2):
        steps.extend([(amount, 0, "keep"), (0, amount, "keep")])
    measured = []
    for dx, dy, face in steps:
        valid = []
        for n, _, _, old in inventory:
            if old == face:
                continue
            try:
                arrange(deepcopy(room), kind, [[[n], "shift", dx, dy, face]])
            except Invalid:
                continue
            valid.append(n)
        if valid:
            measured.append([valid, "shift", dx, dy, face])
    return measured


RECOMPOSE = """你是房间设计师。原自由布置发生冲突，改用测量过的动作重组整室。只提交 {"trials":[{"idea":"空间组织与预计观察差异","moves":[["动作键",[所选序号]]]}]}。tools 每项为 [可用家具序号,"shift",向东米,向北米,操作面]，keep保留朝向，其他为操作者所在侧。自行决定改变哪些组的朝向或位置，可选同一动作的多个序号或组合不同动作，每件仅一次。每个动作仅逐件预检，组合仍需试建。两案间至少两处结构差异。若想与原组织比较，可主动提交一稿 moves 为空并说明保留依据，另一稿必须明显不同。非空方案至少改变两件。只补 requested，保留 accepted。原点为本室西南角，单位米。不得牺牲用户原话及确认要求。"""


GROUP = """你负责空间设计。先前动作相互冲突，现仅做单方向的整组试排。只交 {"trials":[{"idea":"分组与动线理由及预期可见变化","action":"动作键","ids":[所选家具序号]}]}。tools 每行 [可用序号集合,"shift",东移米,北移米,操作面]。keep 表示朝向不变。每稿自行选一个动作和至少两个适用序号，同一动作可覆盖整行或任意子集。也可选择 action 为 base，ids 为空，主张保留原组织作一稿对照。两稿从同一基底出发，至少两件存在明显不同的位置或朝向，不要选同方向的近似平移。只提交 requested 中的稿。accepted 是已通过的另一稿，不能照抄。尊重原话与确认内容。"""


def group_action(proposal, tools):
    fields(proposal, "idea action ids")
    if proposal["action"] == "base":
        require(proposal["ids"] == [], "沿用整室基底不需要序号")
        return []
    return commands([[proposal["action"], proposal["ids"]]], tools)


def commands(moves, tools):
    """Expand only the exact subsets explicitly requested by the designer."""
    require(isinstance(moves, list) and len(moves) <= 16, "动作列表超限")
    result = []
    for row in moves:
        require(
            isinstance(row, list)
            and len(row) == 2
            and isinstance(row[0], str)
            and row[0] in tools
            and isinstance(row[1], list),
            "使用动作键和序号数组",
        )
        ids, op, x, y, face = tools[row[0]]
        require(
            all(type(n) is int and n in ids for n in row[1]), "序号不在该动作可用集合"
        )
        result.append([row[1], op, x, y, face])
    return result


def geometry(c, paths):
    """Unordered solid geometry, independent of names, colours and instance order."""
    return {
        p: sorted(
            [
                row[3:9]
                for row, path in zip(c.cells, c.index.paths)
                if path.rpartition("/")[0] == p
            ]
        )
        for p in paths
    }


def symmetric_turns(c, room):
    """Find half-turns that only permute solid boxes around their real pivots."""
    counts = Counter()
    pivots = {}
    for k, x, y, _ in interior_design.placements(room, 16):
        counts[k] += 1
        pivots[f"{room['id']}/{k}{counts[k]}"] = (x, y)
    symmetric = []
    for path, rows in geometry(c, pivots).items():
        if not rows:
            continue
        rotated = np.asarray(rows, dtype=float)
        rotated[:, :2] = 2 * np.array(pivots[path]) - rotated[:, :2]
        if sorted(np.round(rotated, 5).tolist()) == sorted(np.round(rows, 5).tolist()):
            symmetric.append(path)
    return symmetric


def difference(left, right):
    def unmatched(a, b):
        return sum(
            not any(
                hypot(x - u, y - v) < 0.6 and (face == f or shape == other)
                for (_, u, v, f), other in zip(b["poses"], b["shapes"])
            )
            for (_, x, y, face), shape in zip(a["poses"], a["shapes"])
        )

    changed = max(
        unmatched(left, right),
        unmatched(right, left),
    )
    require(
        changed >= 2 and left["solidHash"] != right["solidHash"],
        "两稿实际布局太接近，需要至少两处位置或朝向的结构差异，不能只交换编号",
    )
    return changed


def envelopes(c):
    """Share the exact same construction geometry with scoped observations."""
    cube = Mesh()
    cube.box("unit", [0, 0, 0], [1, 1, 1])
    v, f, _ = cube.blocks["unit"][0]
    xyz = np.array([row[3:6] for row in c.cells])
    dims = np.array([row[6:9] for row in c.cells])
    triangles = (xyz[:, None, :] + dims[:, None, :] * v)[:, f]
    palette = {
        key: surface(key)["baseColor"][:3] for key in {row[2] for row in c.cells}
    }
    colors = np.repeat([palette[row[2]] for row in c.cells], len(f), axis=0)
    shaded = projection.shade(triangles.reshape(-1, 3, 3), colors).reshape(
        len(c.cells), len(f), 3
    )
    return xyz, dims, triangles, shaded


def project(c, paths, target, route, groups):
    """Project actual construction envelopes, omitting the roof and high fixtures overhead."""
    xyz, dims, triangles, shaded = envelopes(c)
    ids = {p: i for i, p in enumerate(paths, 1)}
    labels = np.array([ids.get(p.rpartition("/")[0], 0) for p in c.index.paths])
    leaf_id = len(paths) + 1
    if "surface" in route:
        labels[c.index.paths.index(route["surface"])] = leaf_id
    poses = {
        "entry": sight.entry_cameras(c.size[1])["passage"],
        "plan": ([0, 0, c.size[2] + 1], [0, 0, 0], None),
    }
    span = max(c.size[0], c.size[1] / 0.6) * 1.04
    if route["status"] == "reached":
        l, b, r, t = groups[target]
        z = 1.02
        if "boxM" in route:
            l, b, low, r, t, high = route["boxM"]
            z = (low + high) / 2
        poses["use"] = (
            [*route["standingM"], 1.76],
            [(l + r) / 2, (b + t) / 2, z],
            90,
        )
    frames = {}
    pixels = {}
    leaf_pixels = {}
    for key, (eye, aim, fov) in poses.items():
        keep = (
            xyz[:, 2] - dims[:, 2] / 2 < 2.1
            if key == "plan"
            else np.ones(len(xyz), bool)
        )
        pieces = []
        for index in range(leaf_id + 1):
            mask = keep & (labels == index)
            if np.any(mask):
                pieces.append(
                    (
                        dict(id=index),
                        triangles[mask].reshape(-1, 3, 3),
                        shaded[mask].reshape(-1, 3),
                    )
                )
        rgb, hits = projection.view(
            pieces, eye, aim, WIDTH, fov, span if key == "plan" else None
        )
        frames[key] = png(rgb)
        if "surface" in route:
            leaf_pixels[key] = hits.get(leaf_id, 0)
            hits[ids[target]] = hits.get(ids[target], 0) + leaf_pixels[key]
        pixels[key] = [hits.get(i, 0) for i in range(1, len(paths) + 1)]
    return frames, dict(
        camerasMdeg=poses,
        planSpanM=span,
        widthPx=WIDTH,
        groupPx=pixels,
        leafPx=leaf_pixels,
    )


def measure(c, room, focus):
    kind = focus["kit"]
    poses = brief(room, kind)["originalM"]
    paths = [room["id"] + "/" + kind + str(i + 1) for i in range(len(poses))]
    target = paths[focus["index"] - 1]
    rows = [r for r in c.subdivision["level1"] if "entrySlots" not in r]
    centers = np.array([row[3:6] for row in c.cells])
    half = np.array([row[6:9] for row in c.cells]) / 2
    extents = dict(zip(c.index.paths, zip(centers - half, centers + half)))
    boxes = {
        p: np.round([*low, *high], 6).tolist() for p, (low, high) in extents.items()
    }
    portals, fronts = activity_space.openings(c, rows, boxes.__getitem__)
    space = dict(measuredPortals=portals, plannedFronts=fronts)
    walk = access.entrance_walk(c, space, boxes, 0.6)
    faces = access.fronts(c)
    groups = access.groups_in(boxes, faces)
    require(all(p in groups for p in paths), "试建未保留全部实物组")
    neighbors, stands = access.neighbors(walk, space, faces, groups, None)
    route = walk.trace(access.standing(groups[target], faces[target], walk.r))
    extra = {}
    if focus.get("surface"):
        goal = focus.get("goal")
        check = use_routes.examine(
            c, boxes, room, paths, focus["surface"], origin=target if goal else None
        )
        route = check["routes"][target]
        extra = dict(
            useRoutes=check,
            neighborBoxesM=groups,
            symmetricHalfTurns=symmetric_turns(c, room),
        )
        if goal:
            pair = [target, paths[goal["peer"] - 1]]
            extra["pair"] = layout_metrics.measure(boxes, groups, check, pair)
    conflicts = []
    for i, j in candidate_pairs(extents):
        a, b = extents[i], extents[j]
        if min(np.minimum(a[1], b[1]) - np.maximum(a[0], b[0])) > 3e-6:
            conflicts.append([i, j])
            if len(conflicts) == 3:
                break
    solids = geometry(c, paths)

    def shape(rows):
        points = np.asarray(rows)
        points[:, :2] -= points[:, :2].min(axis=0)
        return digest(canonical(np.round(points, 5).tolist()))

    frames, views = project(c, paths, target, route, groups)
    return dict(
        poses=poses,
        paths=paths,
        target=target,
        solidHash=digest(canonical(sorted(solids.values()))),
        shapes=[shape(v) for v in solids.values()],
        cellsHash=digest(canonical(c.cells)),
        boxesM=[groups[p] for p in paths],
        neighbors=neighbors,
        stationsM=stands,
        route=route,
        widthM=0.6,
        conflicts=conflicts,
        **extra,
        views=views,
        frames={k: digest(data) for k, data in frames.items()},
    ), frames


def words(row, keys):
    require(
        all(
            isinstance(row[k], str) and 0 < len(row[k].strip()) <= 300
            for k in keys.split()
        ),
        "请简述各项依据",
    )


def check_focus(reply, offers, text, *, targets=None, require_ref=False):
    require(isinstance(reply, dict), "立题格式无效")
    fields(
        reply,
        "room kit index quote activity question"
        + (" mode surface" if "mode" in reply else "")
        + (" groupRef" if targets and "groupRef" in reply else "")
        + (" goal" if reply.get("mode") == "layout" and "goal" in reply else ""),
    )
    require(
        reply.get("mode", "layout") in ("layout", "repair", "refer"), "试排类型无效"
    )
    words(reply, "question")
    if reply["room"] == "" or reply.get("mode") == "refer":
        return None
    words(reply, "room kit activity")
    layout_targets.check_quote(reply, text)
    if targets:
        layout_targets.validate(reply, targets, require_ref=require_ref)
        reply = {k: v for k, v in reply.items() if k != "groupRef"}
    if "mode" in reply:
        words(reply, "surface")
    require(reply["room"] in offers, "房间不在当稿首层")
    require(reply["kit"] in offers[reply["room"]], "该室此类家具不在可试排范围")
    require(
        type(reply["index"]) is int
        and 1 <= reply["index"] <= offers[reply["room"]][reply["kit"]],
        "index 不属于当稿该室的实有序号",
    )
    if "goal" in reply:
        layout_metrics.validate(reply, offers[reply["room"]][reply["kit"]])
    return reply


def observation_fields(run, reply, blind):
    """Keep opinions separate from measurements, including model restatements."""
    require(isinstance(reply, dict), "观察回复必须为对象")
    expected = "entry room use risk" + (" peer safe" if "checks" in blind else "")
    extras = sorted(reply.keys() & blind.keys())
    opinion = {k: v for k, v in reply.items() if k not in extras}
    fields(opinion, expected)
    words(opinion, "entry room use risk")
    if "checks" in blind:
        words(opinion, "peer")
        require(type(opinion["safe"]) is bool, "需要独立站位判断")
    if extras:
        changed = [k for k in extras if canonical(reply[k]) != canonical(blind[k])]
        run.log(
            "layout_observation_discard",
            version=VERSION,
            ignored=extras,
            changed=changed,
        )
        require(
            not changed or opinion.get("safe") is False,
            "观察者改写了量测，不能据此确认站位",
        )
    return opinion


def view_report(run, report, frames, subject=None):
    images = list(frames.values()) if getattr(run.model, "vision", False) else None
    blind = dict(
        projection=VERSION + ", m, ENU",
        imageOrder=list(frames) if images else [],
        boxesM=report["boxesM"],
        visiblePx=report["views"]["groupPx"],
        sample=report["paths"].index(report["target"]) + 1,
        route=report["route"]["status"],
        lengthM=report["route"].get("lengthM"),
        widthM=report["widthM"],
    )
    guide = OBSERVE
    if "useRoutes" in report:
        blind.update(
            checks=anonymous(report),
            leafPx=report["views"]["leafPx"],
            neighbors=[
                dict(
                    boxM=report["neighborBoxesM"].get(k),
                    reached=v,
                    standM=report["stationsM"].get(k),
                    examined=k == (subject or report["target"]),
                )
                for k, v in sorted(report["neighbors"].items())
            ],
        )
        guide = """你只看一稿匿名实物投影。只交 {"entry":"入口所见","room":"空间组织","use":"目视能辨认哪些具体物件，缺什么","peer":"邻组与遮挡","risk":"未证实之处","safe":true}。前五项为短句。safe 为布尔值，只表示你是否认可这一个样本站位的可见空间，没有可用站位、视点被挡或视线有疑问则为 false。它不评价其他站位、物品用途或整间房。sample 是从 1 起的编号。entry 是入口，plan 是去顶投影，use 是指定站位。图仅为构件包络。没有供图就只解释测量，不能声称看到图像。"""
    guide += " 测量由工具提供，不要复述表格或回传输入字段。"
    for attempt in (1, 2):
        reply = run.ask("Q", "assess", guide, blind, images=images)
        try:
            return observation_fields(run, reply, blind)
        except Invalid as exc:
            # A refusal, including one with malformed supporting text, is final.
            # Do not solicit a more favourable judgement on a measured conflict.
            veto = (
                isinstance(reply, dict)
                and "safe" in reply
                and reply["safe"] is not True
            )
            if attempt == 2 or veto or str(exc).startswith("观察者改写"):
                raise
            run.log(
                "layout_observation_format",
                version=VERSION,
                cellsHash=report["cellsHash"],
                target=report["target"],
                error=str(exc)[:160],
            )
            guide += (
                " 上次格式无效。仅按所列字段校正格式，原观察不变。" + str(exc)[:100]
            )
    raise Invalid("独立观察格式无效")


def evidence(report):
    return dict(
        **(dict(checks=anonymous(report)) if "useRoutes" in report else {}),
        poses=report["poses"],
        groupPx=report["views"]["groupPx"],
        widthM=report["widthM"],
        approach=report["route"]["status"],
        lengthM=report["route"].get("lengthM"),
        unavailable=[k for k, v in report["neighbors"].items() if not v],
        conflicts=report["conflicts"],
    )


def delta(before, after):
    return [
        dict(
            index=i, eastM=round(a - x, 5), northM=round(b - y, 5), oldFace=f, newFace=g
        )
        for (i, x, y, f), (_, a, b, g) in zip(before, after)
        if (x, y, f) != (a, b, g)
    ]


def motion(changes):
    """Name the actual displaced groups and signed ENU axes without model inference."""
    rows = []
    for change in changes:
        east = change["eastM"]
        north = change["northM"]
        parts = []
        if east:
            parts.append(f"向{'东' if east > 0 else '西'}移动{abs(east)}米")
        if north:
            parts.append(f"向{'北' if north > 0 else '南'}移动{abs(north)}米")
        if change["oldFace"] != change["newFace"]:
            parts.append(f"操作面由{change['oldFace']}转为{change['newFace']}")
        rows.append(dict(group=change["group"], measured="，".join(parts)))
    return rows


def spacing(before, after):
    """Compare adjacent projected edges, never infer a walkable path from a gap."""

    def edges(report):
        boxes = report["boxesM"]
        pairs = {}
        for axis in (0, 1):
            t = 1 - axis
            for i, a in enumerate(boxes):
                spans = []
                for j, b in enumerate(boxes):
                    if (
                        i == j
                        or b[axis] < a[axis + 2]
                        or min(a[t + 2], b[t + 2]) <= max(a[t], b[t])
                    ):
                        continue
                    spans.append((b[axis] - a[axis + 2], j))
                if spans:
                    gap, j = min(spans)
                    pairs[axis, i, j] = round(gap, 5)
        return pairs

    x, y = edges(before), edges(after)
    return [
        [i + 1, j + 1, ("东西", "南北")[axis], x.get(k), y.get(k)]
        for k in sorted(x.keys() | y.keys())
        for axis, i, j in [k]
        if x.get(k) != y.get(k)
    ]


def reviewed(log, key, report, opinion, changes):
    """Keep Q's words in the trace. A blocked station cannot be confirmed by sight."""
    verified = report["route"]["status"] == "reached" and opinion.get("safe", True)
    conflict = opinion.get("safe") is True and not verified
    measured = motion(changes)
    log(
        "observed",
        key=key,
        cellsHash=report["cellsHash"],
        opinion=opinion,
        stationConfirmed=verified,
        observationConflict=conflict,
        displacement=measured,
    )
    return dict(
        **evidence(report),
        independent={k: v for k, v in opinion.items() if k != "safe"},
        actualChange=changes,
        displacement=measured,
        stationConfirmed=verified,
        observationConflict=conflict,
    )


def anonymous(report):
    check = report["useRoutes"]
    paths = report["paths"]
    return dict(
        fronts=[
            dict(
                status=check["routes"][p]["status"],
                side=check["routes"][p]["front"],
                standM=check["routes"][p].get("standingM"),
                boxM=check["routes"][p]["boxM"],
            )
            for p in paths
        ],
        connected=[[paths.index(p) + 1 for p in comp] for comp in check["components"]],
    )


REPAIR = """你是房间设计师。负责人已选实物和活动，原案已实建。阅读 checks 中每一个使用面、室内连通关系和 obstruction 的实测阻挡。只交 {"pick":"tools 中的键或 refer","idea":"因果假设、原话约束与邻组代价"}。tools 为空时只可填 pick 为 refer，说明需上级处理的限制。否则从 tools 自主选择唯一一个动作，与原案对照。每行指明移动对象、向东米 eastM、向北米 northM、实际新操作面。动作只经初步空间预检，不能认为已修通。可试改堵点本身或实际挡住它的实物，不得移动无关对象。若无合适动作或必须重分房间，交 refer 并写上级需处理的事项。"""


def remote_positions(room, kind, pose):
    """Sparse translation probes when short axial steps fail."""
    n, x, y, _ = pose
    a, b, d, e = room["boundsM"]
    actions = []
    for col in range(1, 6):
        for row in range(1, 6):
            dx = round((d - a) * col / 6 - x, 5)
            dy = round((e - b) * row / 6 - y, 5)
            if hypot(dx, dy) < 0.6:
                continue
            move = [[n], "shift", dx, dy, "keep"]
            try:
                arrange(deepcopy(room), kind, [move])
            except Invalid:
                continue
            actions.append(move)
    return actions


def local_tools(room, initial):
    """Enumerate independent transforms of the target or measured obstructions."""
    neighbors = {v.rpartition("/")[0] for v in initial["route"].get("blockers", [])}
    candidates = neighbors | {initial["target"]}
    tools = {}
    for kind, n in choices(room, minimum=1).items():
        if room.get("workroom") and room["stations"]["kit"] == kind:
            continue
        before = brief(room, kind)["originalM"]
        for i in range(1, n + 1):
            p = f"{room['id']}/{kind}{i}"
            if p not in candidates:
                continue
            actions = [row for row in freedom(room, kind) if i in row[0]]
            if not any(x or y for _, _, x, y, _ in actions):
                actions.extend(remote_positions(room, kind, before[i - 1]))
            opposite = FACES[(FACES.index(before[i - 1][3]) + 2) % 4]
            for ids, _, x, y, face in actions:
                if (
                    not x
                    and not y
                    and face == opposite
                    and p in initial.get("symmetricHalfTurns", ())
                ):
                    continue
                if i in ids:
                    tools[f"m{len(tools) + 1}"] = dict(
                        group=p,
                        kit=kind,
                        index=i,
                        eastM=x,
                        northM=y,
                        face=before[i - 1][3] if face == "keep" else face,
                    )
    return tools


def single_move(room, changed, tool):
    """Apply one room tool on an isolated branch and check its actual displacement."""
    kind = tool["kit"]
    moves = [[[tool["index"]], "shift", tool["eastM"], tool["northM"], tool["face"]]]
    arrange(changed, kind, moves)
    actual = delta(brief(room, kind)["originalM"], brief(changed, kind)["originalM"])
    require(
        len(actual) == 1
        and actual[0]["index"] == tool["index"]
        and (
            hypot(actual[0]["eastM"], actual[0]["northM"]) >= 0.6
            or actual[0]["oldFace"] != actual[0]["newFace"]
        ),
        "微移不能算单因素改案",
    )
    return moves, actual


def preserve_local(base, c, initial, report, tool):
    """Shared single-group write boundary and before/after station protections."""
    p = tool["group"]
    changes = components.difference(base, c)
    require(
        changes and all(k.rpartition("/")[0] == p for k in changes),
        "单因素改案越过所选实物",
    )
    before = geometry(base, [p])[p]
    after = geometry(c, [p])[p]
    require(before and after and before != after, "实体没有变化")
    require(not report["conflicts"], "改案发生穿插")
    lost = [
        k
        for k, v in initial["neighbors"].items()
        if v and not report["neighbors"].get(k)
    ]
    require(not lost, "原可达邻组受损 " + str(lost[:4]))
    use_routes.preserve(initial["useRoutes"], report["useRoutes"])


def local_change(base, c, initial, report, tool):
    """A single changed solid group is only a trial when a measured restriction changes."""
    preserve_local(base, c, initial, report, tool)
    require(
        initial["route"]["status"] == "blocked"
        and report["route"]["status"] == "reached",
        "没有修通受阻使用面，保留原案",
    )
    require(report["neighbors"].get(report["target"]), "目标组正面仍不可达")
    require(
        any(report["target"] in g for g in report["useRoutes"]["components"]),
        "站位未落在目标室内",
    )
    if use_routes.reached(initial["useRoutes"]):
        require(
            any(
                report["target"] in g and len(g) > 1
                for g in report["useRoutes"]["components"]
            ),
            "受阻站位未与其他组连通",
        )
    require(
        report["views"]["leafPx"]["use"] > 0,
        "站位看不见指定使用面",
    )


def repair(
    run,
    task,
    floors,
    index,
    base,
    compile_rooms,
    initial,
    original,
    design,
    log,
    *,
    protected=(),
):
    room = floors["level1"][index]
    require(
        initial["route"]["status"] == "blocked",
        "指定叶件没有已证实阻挡，不能作为单因素试排依据",
    )
    tools = {
        k: v
        for k, v in local_tools(room, initial).items()
        if v["group"] not in protected
    }
    base_hash = initial["cellsHash"]
    log("freedom", baseHash=base_hash, actions=tools)
    prior = []
    for attempt in range(1, 4):
        req = dict(
            **design,
            checks=anonymous(initial),
            obstruction=initial["route"],
            tools=tools,
            previous=prior,
        )
        reply = run.ask("E", "delegate", REPAIR, req, task)
        log(
            "request", baseHash=base_hash, attempt=attempt, requested=["B"], reply=reply
        )
        try:
            fields(reply, "pick idea")
            words(reply, "pick idea")
            action = reply["pick"]
            if action == "refer":
                log("refer", reason=reply["idea"])
                run.warnings.append("需上级复核使用面 · " + reply["idea"])
                return
            require(action in tools, "选择尚未尝试的动作，或申请上级处理")
            tool = tools.pop(action)
            branch = deepcopy(floors)
            changed = branch["level1"][index]
            moves, actual = single_move(room, changed, tool)
            log("apply", key="B", attempt=attempt, group=tool["group"], moves=moves)
            c = compile_rooms(branch)
            report, frames = measure(c, changed, design["focus"])
            p = tool["group"]
            report["changedGroup"] = p
            report["changedSolidHash"] = digest(canonical(geometry(c, [p])))
            log(
                "built",
                baseHash=base_hash,
                key="B",
                attempt=attempt,
                report=report,
                actualChange=actual,
            )
            if hasattr(run, "capture"):
                run.capture(f"layout-{task.id}-{base_hash[:8]}-{attempt}-B", frames)
            local_change(base, c, initial, report, tool)
            break
        except Invalid as exc:
            run.check()
            prior.append(dict(reply=reply, reason=str(exc)[:180]))
            log("invalid", key="B", attempt=attempt, reason=str(exc)[:180])
    else:
        raise Invalid("单因素补交未获净改善，需复核原阻挡")
    reviews = {}
    for key, r, images in (("base", initial, original), ("B", report, frames)):
        q = view_report(run, r, images, p)
        reviews[key] = reviewed(
            log, key, r, q, [] if key == "base" else [dict(group=p, **actual[0])]
        )
    gain = net_change(initial, report)
    log(
        "comparison",
        baseHash=base_hash,
        actualChange=[dict(group=p, **actual[0])],
        effect=gain,
    )
    decision = run.ask(
        "D",
        "propose",
        DECIDE
        + " 本次为单因素实测，只能选 base 或 B。逐一核对同类使用面、邻组和室内连通，不能凭单点可达声称可绕行。",
        dict(**design, trials=reviews, measuredChange=gain),
    )
    fields(decision, "choice advantage cost")
    words(decision, "advantage cost")
    require(decision["choice"] in ("base", "B"), "未选择实测稿")
    adopt = decision["choice"] == "B"
    log(
        "decision",
        baseHash=base_hash,
        mode="repair",
        decision=decision,
        displacement=reviews[decision["choice"]]["displacement"],
        changedPositions=1,
        cellsHash=report["cellsHash"] if adopt else base_hash,
    )
    if adopt:
        require(reviews["B"]["stationConfirmed"], "Q 未确认改案使用站位")
        return branch, report


def net_change(before, after):
    """Keep path measurements, image identification and final activity checks distinct."""

    def available(r):
        return (
            use_routes.reached(r["useRoutes"])
            if "useRoutes" in r
            else {p for p in r["paths"] if r["neighbors"].get(p)}
        )

    old = available(before)
    new = available(after)
    return dict(
        approach=after["route"]["status"],
        target=after["target"],
        leaf=after["route"].get("surface"),
        gained=sorted(new - old),
        lost=sorted(old - new),
        remaining=sorted(set(after["paths"]) - new),
        leafPx=after["views"].get("leafPx"),
        coreAndActivity="未验收",
    )


CONTROL = """你是设计负责人。两份新布局之间未形成有效对照，不过已有试稿与原布置之间存在足够大的实际几何差异。依据用户活动和实测位移判断，有没有值得与原布置独立看图比较的一稿。只交 {"compare":"available 中的一个键或 none","reason":"对照能回答的具体问题或放弃原因"}。这不是选胜案。不要以单项路径或像素决定。"""


def control_pair(run, log, alternatives, design, initial, original, floors):
    """Only D may request a comparison with the actual, unchanged control."""
    candidates = {}
    changes = {}
    seen = set()
    for name, (_, _, r, _) in alternatives.items():
        if r["solidHash"] in seen:
            continue
        try:
            changes[name] = difference(initial, r)
        except Invalid:
            continue
        seen.add(r["solidHash"])
        candidates[name] = dict(
            actualChange=delta(initial["poses"], r["poses"]),
            effect=net_change(initial, r),
            evidence=evidence(r),
        )
        if "comparison" in r:
            candidates[name]["comparison"] = r["comparison"]
    require(candidates, "没有一稿与原布置有足够的结构差异")
    choice = run.ask(
        "D",
        "propose",
        CONTROL,
        dict(
            intent=design["intent"],
            confirmedDetail=design["confirmedDetail"],
            focus=design["focus"],
            baseline=design["baseline"],
            available=candidates,
        ),
    )
    log(
        "control",
        baseHash=initial["cellsHash"],
        available=list(candidates),
        choice=choice,
    )
    fields(choice, "compare reason")
    words(choice, "compare reason")
    key = choice["compare"]
    if key == "none":
        return None
    require(key in candidates, "负责人未指定可用对照稿")
    return {"base": (floors, {}, initial, original), key: alternatives[key]}, changes[
        key
    ]


def compare(run, task, text, detail, floors, compile_rooms, audit=None):
    """Return a selected branch only after independent observation and D's decision."""

    def log(stage, **data):
        run.log("layout_trial", version=VERSION, task=task.id, stage=stage, **data)

    rows = floors["level1"]
    offers = {r["id"]: choices(r) for r in rows}
    if not any(offers.values()):
        log("skip", reason="无可独立重排的重复组", applicable=False)
        return
    base = compile_rooms(deepcopy(floors))
    boxes = use_routes.construction(base)
    screen, walk = use_routes.floor_screen(base, boxes)
    surfaces = {}
    for r in rows:
        rid = r["id"]
        surfaces[rid] = {}
        for k, n in offers[rid].items():
            sets = [
                {
                    path.rpartition("/")[2]
                    for path, b in boxes.items()
                    if path.rpartition("/")[0] == f"{rid}/{k}{i}"
                    and b[2] < 2
                    and b[5] > 0.2
                }
                for i in range(1, n + 1)
            ]
            surfaces[rid][k] = sorted(set.intersection(*sets))
    log("survey", screen=screen, surfaces=surfaces)
    context = dict(
        intent=text,
        confirmedDetail=detail,
        screen=screen["groups"],
        surfaces=surfaces,
        site=[
            dict(
                room=r["id"],
                name=r["name"],
                boundsM=r["boundsM"],
                northDoor=r["northDoor"],
                movable=offers[r["id"]],
            )
            for r in rows
        ],
    )
    live = getattr(getattr(run, "model", None), "layout_trials", False)
    targets = None
    if live:
        coverage = layout_coverage.survey(run, task, base, screen["groups"])
        context["coverage"] = coverage
        context["plan"] = layout_space.plan(base, walk, screen["groups"])
        fixed = set().union(*(fixed_content(r) for r in rows))
        targets = layout_targets.catalog(
            rows,
            base,
            offers,
            surfaces,
            coverage["inventory"],
            fixed,
        )
        layout_targets.anchor_review(targets, rows, boxes, fixed)
        context["targets"] = deepcopy(targets)
        log("coverage", coverage=coverage, plan=context["plan"], targets=targets)
        if audit is None:
            audit = {}
        audit["coverage"] = coverage
        if not targets["eligible"]:
            log("skip", reason="没有可选的当稿实物组", applicable=False)
            return
    if audit and audit.get("content"):
        context["contentReview"] = (
            layout_coverage.observation(audit["content"]) if live else audit["content"]
        )
    request = context
    require_ref = False
    invalid = None
    attempt = 1
    guide = FOCUS
    if targets and "anchorReview" in targets:
        guide += layout_targets.ANCHOR_GUIDE
    while True:
        choice = run.ask("D", "propose", guide, request)
        log(
            "focus",
            choice=choice,
            offers=offers,
            attempt=attempt,
            **(
                {"ref": context["inspection"]["ref"]} if "inspection" in context else {}
            ),
        )
        if live:
            require(
                layout_targets.source(floors["level1"], base) == targets["sourceRef"],
                "立题后原稿已变，需重新核对写域",
            )
            require(
                invalid is None or canonical(choice) != invalid,
                "重复上次无效立题，保留原稿",
            )
        mode = choice.get("mode") if live and isinstance(choice, dict) else None
        try:
            if mode == "inspect":
                require(
                    "inspection" not in context and not require_ref,
                    "请直接更正试排对象或保留原稿",
                )
                inspection = layout_space.inspect(
                    choice, context, base, boxes, screen, walk
                )
                diagram = None
                if hasattr(run, "capture"):
                    frame, diagram = layout_space.diagram(
                        base, walk, screen, inspection
                    )
                    run.capture(
                        f"layout-{task.id}-{inspection['ref']}-space", {"plan": frame}
                    )
                log("space_inspection", inspection=inspection, diagram=diagram)
                audit["inspection"] = inspection
                context = dict(context, inspection=inspection)
                request = context
                continue
            if mode == "stop":
                layout_targets.stop(choice, targets, text)
                log(
                    "keep",
                    sourceRef=targets["sourceRef"],
                    reason=choice["reason"],
                    quote=choice["quote"],
                    activityVerified=False,
                )
                return
            if mode in ("keep", "refer"):
                record = layout_coverage.check(
                    choice, text, coverage, context.get("inspection"), targets=targets
                )
                return layout_coverage.finish(run, log, audit, record)
            focus = check_focus(
                choice, offers, text, targets=targets, require_ref=require_ref
            )
            # Older standalone callers used a model with no layout protocol.
            # A live model cannot omit mode to bypass the measured decision.
            if live:
                require(
                    focus and "mode" in focus,
                    "请选择活动和使用面，或逐室核对后 keep / refer",
                )
            if focus and focus.get("mode") == "layout":
                require("goal" in focus, layout_metrics.BRIEF)
            if focus and focus.get("surface"):
                require(
                    focus["surface"] in surfaces[focus["room"]][focus["kit"]],
                    "需指定同类公共使用面",
                )
            break
        except Invalid as exc:
            if attempt == 2:
                raise
            attempt = 2
            invalid = canonical(choice) if live else None
            require_ref = mode in ("layout", "repair")
            correction = dict(
                quoteStatus=layout_targets.quote_status(choice, text),
                requireGroupRef=require_ref,
            )
            log("invalid_focus", reason=str(exc)[:180], correction=correction)
            request = dict(
                **context,
                invalid=deepcopy(choice),
                error=str(exc)[:180],
                correction=correction,
                instruction="仅剩一次更正。matched 表示原引文已命中。试排只可回指 targets.eligible 的当前 groupRef 和对应使用面，勿重复原答。没有相关的可改组可直接 stop 保留原稿。"
                if live
                else "仅更正有误字段，勿重复原答。",
            )
    if not focus:
        if choice.get("mode") == "refer":
            log("refer", reason=choice["question"])
            run.warnings.append("需上级复核房间布置 · " + choice["question"])
        return
    index = next(i for i, r in enumerate(rows) if r["id"] == focus["room"])
    kind = focus["kit"]
    if focus.get("surface"):
        if audit is not None:
            audit.update(
                focus=deepcopy(focus),
                room=focus["room"],
                surface=focus["surface"],
                paths=[
                    f"{focus['room']}/{kind}{i + 1}"
                    for i in range(offers[focus["room"]][kind])
                ],
            )
    initial, original = measure(base, rows[index], focus)
    base_hash = initial["cellsHash"]
    log("base", baseHash=base_hash, report=initial)
    if hasattr(run, "capture"):
        run.capture(f"layout-{task.id}-{base_hash[:8]}-base", original)
    design = dict(
        **context, focus=focus, **brief(rows[index], kind), baseline=evidence(initial)
    )
    design.pop("plan", None)  # The full-floor chart belongs to D's initial inquiry.
    design.pop("targets", None)
    if focus.get("mode") == "repair":
        return repair(
            run,
            task,
            floors,
            index,
            base,
            compile_rooms,
            initial,
            original,
            design,
            log,
        )
    goal = focus.get("goal")
    scope = None
    if goal:
        design["basePair"] = initial["pair"]
        if getattr(run.model, "layout_trials", False):
            scope = layout_scope.establish(run, log, design, initial, boxes, audit)
            if not scope:
                return
            design["scope"] = scope
            initial = dict(
                initial, scopeRecord=layout_scope.record(scope, initial, boxes)
            )
    measured = freedom(rows[index], kind)
    log("freedom", baseHash=base_hash, actions=measured)
    trials = {}
    alternatives = {}
    corrections = {}
    for attempt in range(1, 4):
        requested = [key for key in ("A", "B") if key not in trials]
        if not requested:
            break
        tools = (
            {f"m{i}": step for i, step in enumerate(measured, 1)} if attempt > 1 else {}
        )
        groups = {k: v for k, v in tools.items() if len(v[0]) >= 2}
        single = bool(groups) and not goal
        if single:
            tools = groups
        req = dict(
            **design,
            **(dict(tools=tools) if tools else dict(freedom=measured)),
            requested=requested,
            corrections={key: err["reason"] for key, err in corrections.items()},
            accepted={
                k: dict(
                    idea=v[1]["idea"],
                    poses=v[2]["poses"],
                    **(dict(comparison=v[2]["comparison"]) if goal else {}),
                )
                for k, v in trials.items()
            },
        )
        count = len(requested)
        guide = GROUP if single else RECOMPOSE if tools else DRAFT
        if goal:
            guide += layout_metrics.DESIGN
        if scope:
            guide += (
                " 先保护 scope.quote 所及各组的实际使用条件。自拟收益不能代替原话要求。"
            )
        guide += f" 本次仅交 {count} 项，按 {requested} 顺序。不要重交已通过的稿。"
        reply = run.ask("E", "delegate", guide, req, task)
        log(
            "request",
            baseHash=base_hash,
            attempt=attempt,
            requested=requested,
            reply=reply,
        )
        try:
            fields(reply, "trials")
            proposals = reply["trials"]
            require(
                isinstance(proposals, list) and len(proposals) == count,
                f"trials 数组只交 {count} 项，不要重新提交已通过的稿",
            )
        except Invalid as exc:
            log("invalid", attempt=attempt, reason=str(exc))
            for key in requested:
                corrections.setdefault(key, {})["reason"] = str(exc)
            continue
        for key, proposal in zip(requested, proposals):
            run.check()
            try:
                if single:
                    moves = group_action(proposal, tools)
                else:
                    fields(proposal, "idea moves")
                    moves = (
                        commands(proposal["moves"], tools)
                        if tools
                        else proposal["moves"]
                    )
                words(proposal, "idea")
                branch = deepcopy(floors)
                room = branch["level1"][index]
                log("apply", key=key, attempt=attempt, moves=moves)
                arrange(room, kind, moves)
                if moves:
                    changed = sum(
                        p != q
                        for p, q in zip(
                            design["originalM"], brief(room, kind)["originalM"]
                        )
                    )
                    require(changed >= 2, "只能提交整组方案，非空方案至少实际改变两件")
                c = compile_rooms(branch)
                report, frames = measure(c, room, focus)
                if scope:
                    report["scopeRecord"] = layout_scope.record(
                        scope, report, set(c.index.paths)
                    )
                if goal:
                    report["comparison"] = layout_metrics.compare(
                        initial["pair"],
                        report["pair"],
                        goal["metric"],
                        spacing(initial, report),
                    )
                log(
                    "built", baseHash=base_hash, key=key, attempt=attempt, report=report
                )
                if hasattr(run, "capture"):
                    run.capture(
                        f"layout-{task.id}-{base_hash[:8]}-{attempt}-{key}", frames
                    )
                require(
                    not report["conflicts"], "构件穿插 " + str(report["conflicts"][:1])
                )
                missing = [
                    k
                    for k, v in initial["neighbors"].items()
                    if v and not report["neighbors"].get(k)
                ]
                require(not missing, "丢失原有可达站位 " + str(missing[:4]))
                require(report["route"]["status"] == "reached", "未到达选定的正面站位")
                if "useRoutes" in report:
                    use_routes.preserve(initial["useRoutes"], report["useRoutes"])
                if goal and moves:
                    difference(initial, report)
                alternatives[f"{key}{attempt}"] = (branch, proposal, report, frames)
                if trials:
                    prior = next(iter(trials.values()))[2]
                    difference(prior, report)
                    if goal and base_hash not in (
                        prior["cellsHash"],
                        report["cellsHash"],
                    ):
                        require(
                            layout_metrics.organization(prior)
                            != layout_metrics.organization(report),
                            "两案朝向与组间相对位置关系相同，改换组织或与原稿对照",
                        )
                trials[key] = (branch, proposal, report, frames)
                corrections.pop(key, None)
            except Invalid as exc:
                run.check()
                reason = str(exc)[:240]
                corrections[key] = dict(reason=reason)
                log("invalid", key=key, attempt=attempt, reason=reason)
    if len(trials) != 2:
        reasons = {key: value["reason"] for key, value in corrections.items()}
        require(alternatives, "未取得两个可比较的布置 " + str(reasons))
        pair = control_pair(run, log, alternatives, design, initial, original, floors)
        if pair is None:
            return
        trials, changes = pair
    else:
        changes = difference(trials["A"][2], trials["B"][2])
    reviews = {}
    observed = trials
    if goal:
        observed = {"base": (floors, {}, initial, original)}
        observed.update(
            {k: v for k, v in trials.items() if v[2]["cellsHash"] != base_hash}
        )
    for key, (_, proposal, report, frames) in observed.items():
        q = view_report(run, report, frames)
        changes_m = [
            dict(group=report["paths"][row["index"] - 1], **row)
            for row in delta(initial["poses"], report["poses"])
        ]
        reviews[key] = reviewed(log, key, report, q, changes_m)
        reviews[key]["measuredChange"] = net_change(initial, report)
        reviews[key]["edgeGapsM"] = spacing(initial, report)
        if goal:
            reviews[key]["pair"] = report["pair"]
            if scope:
                reviews[key]["scopeRecord"] = report["scopeRecord"]
            reviews[key]["comparison"] = report.get(
                "comparison"
            ) or layout_metrics.compare(initial["pair"], report["pair"], goal["metric"])
    options = list(dict.fromkeys([*reviews, "base"]))
    if goal:
        comparisons = {
            k: dict(
                cellsHash=observed[k][2]["cellsHash"],
                pair=r["pair"],
                comparison=r["comparison"],
            )
            for k, r in reviews.items()
        }
        log("comparison", baseHash=base_hash, goal=goal, trials=comparisons)
        ctx = dict(intent=text, confirmedDetail=detail, focus=focus, trials=reviews)
        if scope:

            def inspect_all(records, view):
                layout_scope.inspect(
                    run,
                    log,
                    task,
                    scope,
                    observed,
                    records,
                    view,
                    compile_rooms,
                    envelopes,
                )

            decision = layout_scope.decide(run, log, ctx, scope, inspect_all, audit)
        else:
            decision = layout_metrics.decide(run, log, ctx)
    else:
        decision = run.ask(
            "D",
            "propose",
            DECIDE.replace("A或B或base", "或".join(options))
            + " edgeGapsM 逐行是近邻两件序号、轴向、原外框净距米、新净距米。空值表示近邻关系不再对应。外框间距不能代替步行路径。",
            dict(**design, changedPositions=changes, trials=reviews),
        )
        fields(decision, "choice advantage cost")
        words(decision, "advantage cost")
    key = decision["choice"]
    require(isinstance(key, str) and key in options, "没有明确选择")
    report = initial if key == "base" else trials[key][2]
    log(
        "decision",
        baseHash=base_hash,
        decision=decision,
        displacement=reviews[key]["displacement"] if key != "base" else [],
        changedPositions=changes,
        cellsHash=report["cellsHash"],
    )
    if key != "base":
        require(reviews[key]["stationConfirmed"], "Q 未确认改案使用站位")
        if goal:
            report = dict(report, basePair=initial["pair"])
        if scope:
            report = dict(report, scope=scope, constraint=reviews[key]["constraint"])
        return trials[key][0], report


def verify(run, task, report, c, asset):
    """Require the real Blender mesh to preserve the preview's reachable stations."""
    measured = access.shared_state((c, asset), report["widthM"])
    if "useRoutes" in report:
        room_id = report["target"].rpartition("/")[0]
        room = next(r for r in c.subdivision["level1"] if r["id"] == room_id)
        boxes = access.geometry(c, asset)
        check = use_routes.examine(
            c,
            boxes,
            room,
            report["paths"],
            report["useRoutes"]["surface"],
            origin=report["target"] if "basePair" in report else None,
        )
        measured["useRoutes"] = check
        if "basePair" in report:
            measured.update(layout_metrics.recheck(c, boxes, check, report))
        if "scope" in report:
            measured.update(layout_scope.verify(c, asset, report, measured, boxes))
    lost = [
        p
        for p, reached in report["neighbors"].items()
        if reached and not measured["neighbors"].get(p)
    ]
    run.log(
        "layout_trial",
        version=VERSION,
        task=task.id,
        stage="mesh",
        cellsHash=report["cellsHash"],
        measurement=measured,
        lost=lost,
    )
    require(not lost, "正式网格丢失试建可达站位 " + str(lost[:4]))
    if "useRoutes" in report:
        use_routes.preserve(report["useRoutes"], check)
    return measured


def final_check(run, task, c, asset, audit):
    """Include unselected and rejected cases after downstream review."""
    try:
        boxes = access.geometry(c, asset)
        screen = use_routes.survey(c, boxes)
        missing = [p for p, v in screen["neighbors"].items() if not v]
        data = dict(screen=screen, assetHash=asset.id)
        if audit and "room" in audit:
            room = next(
                (r for r in c.subdivision["level1"] if r["id"] == audit["room"]), None
            )
            require(room, "使用面所属房间已改变")
            check = use_routes.examine(c, boxes, room, audit["paths"], audit["surface"])
            data["useRoutes"] = check
            missing.extend(
                p + "/" + audit["surface"]
                for p in audit["paths"]
                if p not in use_routes.reached(check)
            )
            if len(check["components"]) != 1 or len(check["components"][0]) != len(
                audit["paths"]
            ):
                missing.append("同类站位室内穿行")
        run.log(
            "layout_trial",
            version=VERSION,
            task=task.id,
            stage="final",
            unverified=missing,
            **data,
        )
        if missing:
            run.warnings.append("首层静态站位或连通待核实 · " + str(missing[:8]))
    except Invalid as exc:
        run.log(
            "layout_trial",
            version=VERSION,
            task=task.id,
            stage="unverified",
            reason=str(exc)[:180],
        )
        run.warnings.append("首层站位复核未完成 · " + str(exc)[:180])


def rehearse(run, task, text, detail, floors, compile_rooms, audit=None):
    try:
        return compare(run, task, text, detail, floors, compile_rooms, audit)
    except Invalid as exc:
        run.check()
        if str(exc).startswith(("拒绝", "动作未获授权", "鉴权", "访问被拒")):
            raise
        run.log(
            "layout_trial",
            version=VERSION,
            task=task.id,
            stage="declined",
            reason=str(exc)[:240],
        )
        run.warnings.append("整室布局试建未完成，保留楼层原案 · " + str(exc)[:140])
