"""RoomStudio-5. E authors independent alternatives and chooses what to revise.

All poses are relative to the same unconfirmed WIR (ENU metres, CCW degrees).
Only Q receives pixels. F vetoes are terminal for that geometry.
"""

from copy import deepcopy

import numpy as np

from . import assetlib_scene as bridge
from . import primary_layout as layout
from . import primary_pair as pair
from . import room_evidence as eye
from .assetlib_primary import checked, invoke, reason
from .common import Invalid, digest, number, require, vector

LEGEND = """X 东 Y 北，单位米。firstAhead 是正面中线遇到的第一件家具，null 为未对准，不证明遮挡。轴向净距为两件外沿之间的空隙。thinFloor 是可一起挪动的薄地面陈设，可通行但不允许与家具重叠，可通过 moves 重新安排释放占地。axisReview 是对焦点单件的四侧实物观察和按原话指定的使用面，优先于全室旧猜测。front 是当前世界使用方向，stock-axis 为实物库校核轴，profile-Q、local-Q 或 room-Q 为看图推断，unknown 未明。useSide 的 side、gapM、standingReachable 是正面、正面净距和站位可达结果，rear 为背后，rearGapM 为背后净距。各侧 gapM 只测静态净距，不能拿背墙距离当正面站位。薄件边缘距离不能说明通道阻塞。reachable 列出能从边缘保留区沿宽0.60米地面到达的侧面中心站位，未给出为没有起点证据。仅证室内，不能推测门外。入口像素只描述构图，未点名时不要求一眼看见。"""
GAZE = """按图检查整室。俯视上北右东、东南斜视，第三张有 camera 是保留区起点的平视基础色图，否则为西北斜视。前两张裁去墙顶。核实真实开口、扶手、抽屉、椅背等构造，upperSkin 是上半外侧竖面覆盖比。找出未兑现的原话与影响整场效果的具体缺陷。仅返回 observation 字符串和 faces 对象。faces 按编号给出原先未知但能辨明的正面，每项含 side (E/N/W/S) 和 cue (可见证据)，没有证据留空。"""
BRIEF = """你是整室设计 E。先确定核对哪两个实物、各自的哪一面，不给布局坐标。用户原话明确相对方向时优先该关系。只给一个对象：base、peer 为实际编号，facing 取 both 两面相对、base 仅前者朝向后者、peer 仅后者朝向前者、none 不要求朝向。features 是按这两个编号分别写的物理部位名和识别依据，逐件只写该件自身要朝向对方的那一端，可按其相反端推断。不能把另一件的部位写到该件。basis 取 request 或 design。request 需另给 quote，逐字复制原话中的相关整段，不能节选拼接。只有用户没有规定两物朝向而由你自行设计关系，才用 design，给 reason，不得把自拟关系说成用户要求。现状已好也应登记原话关系，接下来才决定是否试摆。"""
DESIGN = """负责整室设计。按照已核实的 focus、各件实际使用面及原话检查相对关系、靠边、使用面、动线与视觉重心。看当前实物和 Q 代察，提出两个有实质区别的试建方案，比较不同的方位轴或主区位置，避免只微调距离，之后可以实看并返工。返回 reason 和 designs，不重选 focus。
designs 是两项数组。每项给 idea、centerM (期望整组包络中心世界 XY，米) 和 side (从 base 看 peer 的方向 E/N/W/S)、gapM (两者外沿净距)、offsetM (仅两件之间的横向错位，通常0居中，不是组合中心)。有既有可达正面需仍容得下站位，间距宜大于0.61米。已知正面会按 facing 对准。其余须给 baseTurn、peerTurn 对应的相对原稿逆时针转角 0/90/180/270，未证实正面也要给。若要把薄件布置在两件之间，可以给 between 为第三件编号、insertTurn 为其相对原稿转角。第三件会在两件正中，gapM 须比它转后该轴长度多至少0.008米。表面不平不得把家具压在上面。配套家具可给 follow 对象，键是配套件编号，值是它跟随的主件或另一随动件的实际编号，不可成环，随主件平移和同角转动，保持相对原位。如需靠墙，可额外提供 dock={id,side,gapM}，填组合内的编号、要靠的房间边界方位 E/N/W/S、与边界间隔米。按转后实物外沿修正 centerM 的一个分量，沿墙落点仍由你指定，须在下一步确认 target。也可加 moves 独立移动其他件。有 side 时两主件绝对位置只当草图，由你稍后另选落点。稍后会给你看可用位置范围再自选落点。
也可直接设计自由构图，该项省略 side 只给 idea 与完整 moves。每个动作给 id、xyM 两数绝对中心米和 turn 相对原稿逆时针度数。全室可动件均由你安排。保持硬要求和最初已通畅的使用侧。确实无需调整时可给空 designs 和 reason。"""
LOCATE = """为各个方案自行选择落点，关注位置是否兑现自己的设计意图。返回 placements 对象，以方案编号为键，每项给 reason 和 region。每个方案两种工具可选。
一、存在有效 target 时，可选 region="target"。target.relocate 中列出了需进一步协调的邻物，确定 target 后再由你逐项决定。二、保留其他件拟定位置，从 ranges 中选择 region，再给 uv 两数数组为矩形内 X、Y 分数(0至1)。centersM 是各区间中点的实际位置，要与你想要的方位一致。relativeM 为各件相对组合中心偏移。留意后撤空间、房间使用重心和邻件的取用，不可把如实测在边角的方案当成中央。"""
CHECK = """三张左右对照，左边始终是换装后原位置，右边始终是本次试建。依次为俯视上北右东、东南斜视、边缘保留区平视(无 camera 时西北斜视)。根据图和实测独立复核同一批家具的朝向配合、使用空间、主次、相互遮挡、房间构图和通道。不要从图片猜测与实测相反的方位。指出最需要改之处，明确编号和原因。无实质改善或有实际退步时 improved=false。只给 observation 字符串和 improved 布尔值。"""
DECIDE = """你是设计 E。比较原位与各实建，结合 Q 观察、入口构图和实测解决整室问题。返回 tool、id 和 reason。选择 edit 从某个试稿继续返工，id 给试稿编号，moves 只写要改的项，每项给 id、xyM 绝对中心米或 turn 相对原稿逆时针度数。有 problem 且未给 moves 的稿件未建成，须从原位做局部改动。有 moves 则未改字段延续该试稿，新移动的物件两个字段都给。若某稿相互位置已正确但靠边或构图差，edit 优先用 slide={ids,deltaM}，ids 是该稿要一起平移的已动编号数组，deltaM 为整体增量 [dx,dy] 米，自动保持相互净距、相对位置和原转角，不要重复写这些件的 moves。可给 undo 数组撤回个别移动。也可 tool=redesign 从原位重作，给 design 单个完整新方案沿用 focus，需给 side、gapM、offsetM、centerM、baseTurn、peerTurn 和可选 moves。保留硬要求，避免空改、同稿重复、用挪坏其他物件换取单点改善。tool=submit 指定一个可送审的试稿 id。无净改善可 keep 原位。"""
JUDGE = """独立裁决本次整室布局，检查原话中实际关系、使用方向、靠边要求、组合和其他家具、入口净空与整场视觉是否改善。不得拿代理设计意图代替实测。自拟偏好不是硬约束。按 original 与 change.actual 对比核实每条问题，形体未改的原有问题不能当作摆放造成的退步，整体终审另查形体，区分形体和通行，禁止推测与实测相反的遮挡或未要求的方向。只评位置和方向的净变化，物件本身造型与配件另作整场审核。退步或无实质改善否决。"""


def planned(rows, extra):
    """Projection for range measurement, never used as proof of a built pose."""
    result = deepcopy(rows)
    done = set()
    require(isinstance(extra, list), "moves 需要动作数组")
    for m in extra:
        require(isinstance(m, dict), "动作需要对象")
        k, xy, turn = [m.get(x) for x in ("id", "xyM", "turn")]
        require(
            isinstance(k, str)
            and k in rows
            and k not in done
            and vector(xy, 2)
            and type(turn) is int
            and turn in (0, 90, 180, 270),
            "需要有效编号、xyM 与 turn",
        )
        done.add(k)
        half = np.array(rows[k]["sizeM"][:2]) / 2
        if turn % 180:
            half = half[::-1]
        result[k]["boundsM"] = [(xy - half).tolist(), (xy + half).tolist()]
    return result


def split_follow(rows, op, extra):
    """Resolve an explicitly moved companion separately from the primary pair."""
    links = op.get("follow", {})
    if not links:
        return op, extra
    planned(rows, extra)
    actors = {m["id"]: m for m in extra}
    grouped = {}
    result = list(extra)
    for key, owner in links.items():
        require(
            key in rows and key not in (op["base"], op["peer"], op.get("between")),
            "随动件编号错误",
        )
        root = owner
        chain = {key}
        while isinstance(root, str) and root in links:
            require(root not in chain, "随动依赖成环")
            chain.add(root)
            root = links[root]
        if root in (op["base"], op["peer"]):
            grouped[key] = owner
            continue
        require(isinstance(root, str) and root in actors, "独立随动须给主件的 moves")
        move = actors[root]
        offset = (
            np.mean(rows[key]["boundsM"], axis=0)[:2]
            - np.mean(rows[root]["boundsM"], axis=0)[:2]
        )
        for _ in range(move["turn"] // 90):
            offset = np.array([-offset[1], offset[0]])
        result.append(
            dict(
                id=key, turn=move["turn"], xyM=(move["xyM"] + offset).round(6).tolist()
            )
        )
    return dict(op, follow=grouped), result


def position(plan, center):
    return [
        dict(id=k, xyM=np.add(center, t["relativeM"]).round(6).tolist(), turn=t["turn"])
        for k, t in plan["poses"].items()
    ]


def dock_center(rows, plan, center, dock):
    """Project one edge onto an E-specified boundary, without choosing any wall."""
    require(isinstance(dock, dict) and vector(center, 2), "靠边需提供 dock 及中心")
    key, side, gap = dock.get("id"), dock.get("side"), dock.get("gapM")
    require(
        isinstance(key, str)
        and key in plan["poses"]
        and side in tuple(layout.SIDES)
        and number(gap, 0, 100),
        "dock 需要组合内的 id、边界方位 side 和非负 gapM",
    )
    pose = plan["poses"][key]
    i = layout.SIDES.index(side)
    axis = i % 2
    bounds = rows[key]["site"]["boundsXY_M"]
    width = rows[key]["sizeM"][axis ^ int(bool(pose["turn"] % 180))]
    sign = 1 if i < 2 else -1
    plane = bounds[axis + (2 if i < 2 else 0)]
    out = list(center)
    out[axis] = round(plane - sign * (gap + width / 2) - pose["relativeM"][axis], 6)
    return out


def negotiate(rows, protected, plan, center):
    """At an E-requested point, offer neighbours' own domains, never a fitted pose."""
    if not vector(center, 2):
        return None
    parts = position(plan, center)
    draft = parts + plan["moves"]
    conflicts = layout.conflict_report(rows, draft, protected)
    blockers = {
        k for key in plan["poses"] for k in conflicts.get(key, {}).get("blockedBy", [])
    }
    if not blockers <= rows.keys():
        return dict(unavailable=sorted(blockers), centerM=center)
    for k in sorted(blockers):
        if not any(m["id"] == k for m in draft):
            draft.append(
                dict(id=k, xyM=np.mean(rows[k]["boundsM"], axis=0)[:2].tolist(), turn=0)
            )
    details = layout.conflict_report(rows, draft, protected)
    choices = {
        k: {"p" + str(i + 1): v for i, v in enumerate(details[k]["xyRangesM"])}
        for k in sorted(blockers)
    }
    return dict(centerM=center, poses=parts, relocate=choices)


def pick(rows, plan, op):
    if op.get("region") != "target":
        return pair.place(plan, op) + plan["moves"]
    target = plan.get("target")
    require(target and "relocate" in target, "意向中心受保护范围阻挡，需另选位置")
    choices = op.get("relocate", {})
    require(
        isinstance(choices, dict) and choices.keys() == target["relocate"].keys(),
        "需为每个相邻阻挡件确认落点",
    )
    extra = {m["id"]: deepcopy(m) for m in plan["moves"]}
    for k, proposal in choices.items():
        require(k in rows and isinstance(proposal, dict), "无效的协商目标")
        region = proposal.get("region")
        uv = proposal.get("uv")
        zones = target["relocate"][k]
        require(
            isinstance(region, str) and region in zones and vector(uv, 2, 0, 1),
            "邻件需明确小区间和 uv",
        )
        low, high = np.asarray(zones[region])
        extra.setdefault(k, dict(id=k, turn=0))["xyM"] = (
            (low + (high - low) * uv).round(6).tolist()
        )
    return target["poses"] + list(extra.values())


def movement_domains(moves, conflicts):
    """One explicit reference per free region. Every option still requires E."""
    domains = {}
    for m in moves:
        k = m["id"]
        if k not in conflicts:
            continue
        zones = {}
        for index, bounds in enumerate(conflicts[k]["xyRangesM"], 1):
            low, high = np.asarray(bounds)
            edge = np.clip(m["xyM"], low, high)
            zones["p" + str(index)] = dict(
                bounds=bounds,
                nearestM=edge.round(6).tolist(),
                distanceM=round(float(np.linalg.norm(edge - m["xyM"])), 5),
            )
        domains[k] = dict(blockedBy=conflicts[k]["blockedBy"], zones=zones)
    return domains


def apply_correction(moves, domains, order):
    require(
        isinstance(order, dict) and isinstance(order.get("fixes"), dict),
        "需明确逐件修正",
    )
    edits = []
    undo = []
    for key, fix in order["fixes"].items():
        require(key in domains and isinstance(fix, dict), "仅可修改预检冲突项")
        token = fix.get("region")
        if token == "undo":
            undo.append(key)
            continue
        zones = domains[key]["zones"]
        require(isinstance(token, str) and token in zones, "未选有效修正区间")
        target = zones[token]
        mode = fix.get("at")
        if mode == "nearest":
            xy = target["nearestM"]
        else:
            require(vector(mode, 2, 0, 1), "选 nearest 或区间内两数分数")
            low, high = np.asarray(target["bounds"])
            xy = (low + (high - low) * mode).round(6).tolist()
        edits.append(
            dict(
                id=key,
                xyM=xy,
                turn=next((m["turn"] for m in moves if m["id"] == key), 0),
            )
        )
    return layout.amend(moves, dict(moves=edits, undo=undo))


def fixes(rows, moves, conflicts, protected, focus):
    """Expose one physical conflict at a time. No default action or synthesized vote."""
    first = next(
        (k for k, v in conflicts.items() if "floor" in v["blockedBy"]),
        next(iter(conflicts)),
    )
    limits = conflicts[first]["blockedBy"]
    endpoints = {first} | (set(limits) & rows.keys())
    blockers = endpoints - {focus["base"], focus["peer"]}
    allowed = blockers or endpoints
    orders = {m["id"]: m for m in moves}
    proposed = list(moves)
    for k in sorted(allowed - orders.keys()):
        proposed.append(
            dict(id=k, xyM=np.mean(rows[k]["boundsM"], axis=0)[:2].tolist(), turn=0)
        )
    domains = movement_domains(
        proposed, layout.conflict_report(rows, proposed, protected)
    )
    choices = {}

    def add(key, fix, **facts):
        choices["f" + str(len(choices) + 1)] = dict(id=key, fix=fix, **facts)

    for k in sorted(allowed):
        if k not in domains:
            continue
        for region, zone in domains[k]["zones"].items():
            add(
                k,
                dict(region=region, at="nearest"),
                xyM=zone["nearestM"],
                distanceM=zone["distanceM"],
            )
        if k in orders:
            undone = layout.amend(moves, dict(undo=[k]))
            if undone and not layout.conflict_report(rows, undone, protected):
                add(k, dict(region="undo"), restoreOriginal=True)
    return dict(id=first, blockedBy=limits), domains, choices


def domains(rows, protected, op, extra, center):
    """Four compass axes. Reserve fixed clearances; movable neighbours are negotiable."""
    keys = (op["base"], op["peer"], op.get("between"))
    actors = {k: r for k, r in rows.items() if k in keys or k in op.get("follow", {})}
    choices = {}
    for side in layout.SIDES:
        try:
            plan = pair.measure(actors, protected, dict(op, side=side))
        except Invalid:
            continue
        for i, bounds in enumerate(plan["ranges"].values(), 1):
            lo, hi = np.array(bounds)
            probes = [("mid", (lo + hi) / 2)]
            if vector(center, 2):
                probes.append(("intent", np.clip(center, lo, hi)))
            for label, pos in probes:
                action = position(plan, pos) + extra
                collisions = layout.conflict_report(rows, action, protected)
                notices = {k: v["blockedBy"] for k, v in collisions.items()}
                tag = side + str(i) + "-" + label
                choices[tag] = dict(
                    side=side,
                    centerM=pos.round(5).tolist(),
                    pending=notices,
                    poses={k: p["face"] for k, p in plan["poses"].items()},
                    moves=action,
                )
    return choices


def contract(rows, spec, text):
    require(isinstance(spec, dict), "需选择关系")
    a, b = spec.get("base"), spec.get("peer")
    require(
        all(isinstance(k, str) and k in rows for k in (a, b)) and a != b,
        "需选择两个不同的实物编号",
    )
    mode = spec.get("facing")
    require(mode in ("none", "base", "peer", "both"), "需说明朝向关系")
    quote = spec.get("quote")
    return dict(
        base=a,
        peer=b,
        facing=mode,
        quote=quote if isinstance(quote, str) and quote in text else "",
    )


def bind_intent(rows, order, text):
    """A missing receipt is not evidence that a relation was discretionary."""
    spec = order.get("focus", order)
    require(isinstance(spec, dict), "请列出使用关系")
    resolved = dict(order, **spec)
    focus = contract(rows, resolved, text)
    basis = resolved.get("basis")
    require(basis in ("request", "design"), "关系来源须给 basis 为 request 或 design")
    if basis == "request":
        require(
            focus["quote"].strip(),
            "请在 quote 逐字摘录实际原话中的关系，不能意译或漏填",
        )
    else:
        require(not resolved.get("quote"), "自拟关系不应带用户引文，请核实来源")
        reason(resolved.get("reason"))
    features = resolved.get("features")
    keys = [focus["base"], focus["peer"]]
    require(
        isinstance(features, dict)
        and all(isinstance(features.get(k), str) and features[k].strip() for k in keys),
        "features 要按两件实际编号分别给出各自物理部位",
    )
    return dict(
        focus, basis=basis, features={k: features[k].strip()[:200] for k in keys}
    )


def revise_pose(previous, op):
    """One deliberate displacement, computed from a specific earlier proposal."""
    if "slide" not in op:
        return layout.amend(previous, op)
    spec = op["slide"]
    require(isinstance(spec, dict), "slide 需要 ids 和 deltaM")
    ids = spec.get("ids")
    delta = spec.get("deltaM")
    require(
        isinstance(ids, list) and ids and all(isinstance(k, str) for k in ids),
        "需选定平移对象",
    )
    require(vector(delta, 2) and max(map(abs, delta)) >= 0.001, "平移增量至少 0.001 米")
    changes = op.get("moves", [])
    require(isinstance(changes, list), "其他动作须为数组")
    shifts = [
        dict(id=m["id"], xyM=np.add(m["xyM"], delta).round(6).tolist())
        for m in previous
        if m["id"] in ids
    ]
    require(len(shifts) == len(ids) == len(set(ids)), "平移编号必须来自同一试案且唯一")
    return layout.amend(previous, dict(op, moves=changes + shifts))


def check_relation(focus, data):
    result = pair.relation(data, (focus["base"], focus["peer"]))
    issues = []
    for role in ("base", "peer"):
        k = focus[role]
        if focus["facing"] in ("both", role) and not result[k].get("aligned"):
            issues.append(k + " 使用方向未证实朝向约定对象")
        elif focus["facing"] in ("both", role):
            other = focus["peer" if role == "base" else "base"]
            closer = data[k].get("firstAhead")
            if closer and closer != other:
                issues.append(k + " 朝向目标前还有 " + closer + "，须重新核对")
    return result, issues


def small(facts):
    return {
        k: {
            field: v
            for field, v in row.items()
            if field not in ("upperSkin", "objectId")
        }
        for k, row in facts["items"].items()
    }


def cue(rows, reply):
    faces = reply.get("faces")
    if not isinstance(faces, dict):
        return
    for k, r in rows.items():
        face = faces.get(k)
        if (
            r["front"] == "unknown"
            and r["sizeM"][2] >= 0.04
            and isinstance(face, dict)
            and face.get("side") in tuple(layout.SIDES)
            and isinstance(face.get("cue"), str)
            and face["cue"].strip()
        ):
            r.update(front=face["side"], frontSource="room-Q", cue=face["cue"][:200])


class Studio:
    def __init__(self, work, value, rows, stock):
        self.work, self.run, self.value, self.stock = work, work.run, value, stock
        self.source = bridge.stamp(value)
        self.rows = eye.current(value, rows, [])
        self.protected = layout.occupied(value, self.rows)
        site = next(iter(self.rows.values()))["site"]
        require(all(r["site"] == site for r in self.rows.values()), "需要同一地面")
        self.camera = eye.threshold(site, self.protected)
        self.scope = dict(
            request=work.text, floorXY_M=site["boundsXY_M"], keepClear=self.protected
        )
        self.candidates = {}
        self.feedback = {}
        self.seen = set()
        self.veto = set()
        self.focus = None
        self.unresolved = []

    def ask(self, guide, **payload):
        try:
            op = invoke(
                self.run,
                self.work.parent,
                guide + LEGEND,
                dict(**self.scope, **payload),
            )
        except (Invalid, OSError) as exc:
            if not self.focus:
                raise
            problem = checked(self.run)(exc)
            self.run.log("room_action_error", stage=guide[:8], reason=problem)
            return {}
        self.run.log("room_action", stage=guide[:8], order=op)
        return op

    def survey(self):
        self.before = eye.facts(self.value, self.rows, self.protected, self.camera)
        self.images = eye.frames(
            self.value, self.rows, self.stock, self.camera, self.before
        )
        q = self.run.ask(
            "Q",
            "assess",
            GAZE + LEGEND,
            dict(**self.scope, current=self.before),
            images=self.images,
        )
        cue(self.rows, q)
        for k, r in self.rows.items():
            self.before["items"][k].update(
                front=r["front"], frontSource=r["frontSource"]
            )
        eye.axes(self.before["items"])
        self.before["observed"] = layout.observed(q)
        self.scope.update(
            primary=small(self.before),
            observed=self.before["observed"],
            entryPixels=self.before.get("entryPixels"),
        )
        self.run.log("room_observe", before=self.before, faces=q.get("faces"))

    def identify(self):
        """Recheck the two selected use axes from isolated geometry, not their names."""
        axes = {}
        for role in ("base", "peer"):
            k = self.focus[role]
            r = self.rows[k]
            if r.get("frontSource") == "stock-axis" or r["sizeM"][2] < 0.04:
                continue
            shots, profile = eye.face_views(self.value, self.rows, self.stock, k)
            q = self.run.ask(
                "Q",
                "assess",
                "四台相机 A、B、C、D 各从一侧平视同一件实物。第一张左 A 右 B，第二张左 C 右 D，末图立体参考。请逐面客观辨识近侧结构、开口和可见构件，注明遮住什么，尤其比较相反的两张。heightM 是该侧边缘实测最高点，upperSkin 是上半部竖面占比。只返回 views 对象，含 A、B、C、D 四个简短字符串，每面分别写明最靠近观察者的结构和特征名称。不要推测意图、位置或世界方向。",
                dict(byCamera=profile),
                images=shots,
            )
            observations = q.get("views")
            if not isinstance(observations, dict):
                observations = {}
            visible = {
                lens: note[:250]
                for lens, note in observations.items()
                if lens in eye.LENSES and isinstance(note, str) and note.strip()
            }
            decision = {}
            if visible:
                decision = invoke(
                    self.run,
                    self.work.parent,
                    "你是整室设计 E。这几张照片只拍了 primary，没有其他家具。仅定位这件实物自身的 feature。辨识相反两端，必要时由对端的独特结构反推指定端面。找出那一侧最靠近相机、直接露出的照片。不要选背面、要求相反的一端或透过物体远远看到该构件的视角。选择有实际形体证据的一面。只给 lens 取 A、B、C、D 或 unknown，以及 reason 说明该件 feature 和实物证据。如不能确认填 unknown。",
                    dict(
                        primary=r["name"],
                        feature=self.focus["features"][k],
                        views=visible,
                        byCamera=profile,
                    ),
                )
            lens = decision.get("lens")
            if not isinstance(lens, str) or lens not in visible:
                lens = "unknown"
            side = (
                eye.LENSES[lens][1]
                if isinstance(lens, str) and lens in eye.LENSES
                else "unknown"
            )
            detail = visible.get(lens)
            if (
                side not in tuple(layout.SIDES)
                or not isinstance(detail, str)
                or not detail.strip()
            ):
                side = "unknown"
                detail = "未辨明使用面"
            axes[k] = dict(
                side=side,
                cue=detail[:320],
                lens=lens,
                views=visible,
                decision=decision,
                prior=r["front"],
                profile=profile,
                images=list(map(digest, shots)),
            )
            r.update(front=side, frontSource="profile-Q", cue=detail[:320])
            self.before["items"][k].update(
                front=side, frontSource="profile-Q", cue=detail[:320]
            )
        if axes:
            eye.axes(self.before["items"])
            self.scope.update(primary=small(self.before), axisReview=axes)
            self.run.log("room_axis", scene=self.source, actors=axes)

    def problem(self, name, exc, **detail):
        issue = dict(problem=checked(self.run)(exc), **detail)
        self.feedback[name] = issue
        self.run.log("room_problem", option=name, **issue)

    def propose(self):
        feedback = {}
        for _ in range(2):
            order = self.ask(BRIEF, feedback=feedback)
            try:
                self.focus = bind_intent(self.rows, order, self.work.text)
                break
            except Invalid as exc:
                feedback = dict(problem=checked(self.run)(exc), last=order)
        if not self.focus:
            self.unresolved.append("整室关系未绑定 " + feedback["problem"])
            self.run.log("room_unresolved", **feedback)
            return [], self.unresolved[-1]
        self.run.log("room_intent", scene=self.source, focus=self.focus)
        try:
            self.identify()
        except (Invalid, OSError) as exc:
            self.unresolved.append("未复核使用面 " + checked(self.run)(exc))
            return [], self.unresolved[-1]
        relation, defects = check_relation(self.focus, self.before["items"])
        self.scope.update(
            focus=self.focus, originalRelation=relation, originalIssues=defects
        )
        feedback = {}
        for _ in range(2):
            order = self.ask(DESIGN, feedback=feedback)
            designs = order.get("designs")
            if designs == []:
                return [], str(order.get("reason") or "保留路线与原有摆法")[:450]
            if isinstance(designs, list) and len(designs) == 2:
                return designs, ""
            feedback = dict(problem="需两个独立方案，或者留空数组保留原位")
        return [], feedback["problem"]

    def reorient(self, name, op, extra, center, target):
        menu = domains(self.rows, self.protected, op, extra, center)
        require(
            menu, "各轴线都被固定边界阻挡。需自主调整间距、方向要求或直接提交 moves"
        )
        shown = {
            ref: {k: v for k, v in val.items() if k != "moves"}
            for ref, val in menu.items()
        }
        order = self.ask(
            "预检显示原中心不可用。请选择一个组合中心重新安排。regions 是四个轴向按固定边界实测的中心。side 是从 base 看 peer 的方向，poses 是实际转后正面，pending 是待协商的碰撞。后续可单独处理邻物。核对硬要求、相互位置、靠墙与站位，尽量与其他试稿探索不同轴线。仅给 choice 为 regions 的一个完整键和 reason。无合适可选 stop。",
            option=name,
            intent=op.get("idea"),
            regions=shown,
            blocked=target,
            others={k: data.get("moves") for k, data in self.feedback.items()},
        )
        ref = order.get("choice")
        self.run.log(
            "room_negotiate", option=name, regions=shown, choice=ref, blocked=target
        )
        require(isinstance(ref, str) and ref in menu, "未确认协商落点")
        self.try_pose(name, menu[ref]["moves"])

    def build(self, designs, *, repair=False):
        measured = {}
        for name, design in designs.items():
            try:
                require(isinstance(design, dict), "需要方案对象")
                extra = design.get("moves", [])
                if not design.get("side"):
                    self.try_pose(name, extra)
                    continue
                op = dict(design, **self.focus)
                require(
                    isinstance(op.get("follow", {}), dict),
                    "随动须为 物件编号到主件编号 的映射",
                )
                require(
                    isinstance(extra, list) and all(isinstance(m, dict) for m in extra),
                    "附加动作格式错误",
                )
                sketch = [m for m in extra if m.get("id") in (op["base"], op["peer"])]
                extra = [
                    m
                    for m in extra
                    if m not in sketch
                    and m.get("id") != op.get("between")
                    and m.get("id") not in op.get("follow", {})
                ]
                op, extra = split_follow(self.rows, op, extra)
                support = planned(self.rows, extra)
                plan = pair.measure(support, self.protected, op)
                plan.update(moves=extra, idea=design.get("idea"))
                center = design.get("centerM")
                if (
                    center is None
                    and len(sketch) == 2
                    and all(vector(m.get("xyM"), 2) for m in sketch)
                ):
                    center = (
                        np.mean([m["xyM"] for m in sketch], axis=0).round(5).tolist()
                    )
                if design.get("dock") is not None:
                    center = dock_center(self.rows, plan, center, design["dock"])
                    plan["dock"] = design["dock"]
                target = negotiate(self.rows, self.protected, plan, center)
                plan.update(target=target)
                if (not plan["ranges"] and not target) or (
                    target and "unavailable" in target
                ):
                    self.reorient(name, op, extra, center, target)
                    continue
                plan["centersM"] = {
                    r: np.mean(x, axis=0).round(3).tolist()
                    for r, x in plan["ranges"].items()
                }
                measured[name] = plan
                self.run.log("room_ranges", option=name, measurement=measured[name])
            except (Invalid, OSError) as exc:
                self.problem(name, exc, design=design)
        if repair:
            blocked = {
                k: self.feedback[k]
                for k in designs
                if k in self.feedback and k not in self.candidates
            }
            if blocked:
                answer = self.ask(
                    "只修正预检未能试建的方案。返回 corrections 对象，键为失败编号，值是完整替代方案。保留 focus。每项给 idea、side、gapM、offsetM、baseTurn、peerTurn。offsetM 只表示两件间横向错位，居中请填0，整体移动下一步自选。可用 moves 同时平移其他件。若给 between，中间件的 insertTurn 和 gapM 须按实测大小确定。",
                    blocked=blocked,
                )
                corrections = answer.get("corrections")
                if isinstance(corrections, dict):
                    self.build({k: corrections[k] for k in blocked if k in corrections})
        if not measured:
            return
        picks = self.ask(LOCATE, options=measured).get("placements")
        for name, row in measured.items():
            try:
                require(
                    isinstance(picks, dict) and isinstance(picks.get(name), dict),
                    "缺少方案落点",
                )
                if (
                    picks[name].get("region") == "target"
                    and row.get("target")
                    and not picks[name].get("relocate")
                ):
                    self.try_pose(name, row["target"]["poses"] + row["moves"])
                else:
                    self.try_pose(name, pick(self.rows, row, picks[name]))
            except (Invalid, OSError) as exc:
                self.problem(name, exc, design=designs[name])

    def correct(self, name, moves):
        for attempt in range(4):
            conflicts = layout.conflict_report(self.rows, moves, self.protected)
            if not conflicts:
                break
            conflict, domains, choices = fixes(
                self.rows, moves, conflicts, self.protected, self.focus
            )
            self.run.log(
                "room_preflight",
                option=name,
                moves=moves,
                conflict=conflict,
                choices=choices,
            )
            if not choices:
                break
            order = invoke(
                self.run,
                self.work.parent,
                "我是布局预检工具，本次仅处理 conflict 中一处阻挡。其余动作锁定。请你依据全室目标比较 options，每项给出可执行的单件位移后中心 xyM 和位移量 distanceM，其他不动，restoreOriginal 表示整件撤回。只返回 choice 字符串填一个 f 编号和简短 reason。不能接受可给 stop。",
                dict(
                    request=self.work.text,
                    primary=self.scope["primary"],
                    goal=self.focus,
                    option=name,
                    planned=moves,
                    conflict=conflict,
                    options={
                        ref: {k: v for k, v in obj.items() if k != "fix"}
                        for ref, obj in choices.items()
                    },
                ),
            )
            self.run.log("room_action", option=name, stage="preflight", order=order)
            ref = order.get("choice")
            if not isinstance(ref, str) or ref not in choices:
                break
            action = choices[ref]
            updated = apply_correction(
                moves, domains, dict(fixes={action["id"]: action["fix"]})
            )
            if updated == moves:
                break
            self.run.log(
                "room_correction", option=name, before=moves, after=updated, choice=ref
            )
            moves = updated
        return moves

    def try_pose(self, name, moves):
        planned(self.rows, moves)
        require(moves, "缺少实际动作")
        moves = self.correct(name, moves)
        conflicts = layout.conflict_report(self.rows, moves, self.protected)
        if conflicts:
            self.problem(
                name,
                Invalid("动作有冲突，ranges 只适用于其他动作不变时"),
                moves=moves,
                conflicts=conflicts,
            )
            return
        token = tuple(
            sorted((m["id"], m["turn"], *np.round(m["xyM"], 3)) for m in moves)
        )
        require(token not in self.seen, "重复试案")
        self.seen.add(token)
        trial = layout.trial(self.value, self.rows, moves)
        rows = eye.current(trial, self.rows, moves)
        actual = eye.facts(trial, rows, self.protected, self.camera)
        relatives, issues = check_relation(self.focus, actual["items"])
        issues += eye.regressions(self.before, actual)
        require(
            all(actual["scene"] != c[1]["scene"] for c in self.candidates.values()),
            "重复几何",
        )
        images = eye.frames(trial, rows, self.stock, self.camera, actual)
        require(self.images != images, "同机位没有可见变化")
        panels = eye.compare(self.images, images)
        q = self.run.ask(
            "Q",
            "assess",
            CHECK + LEGEND,
            dict(**self.scope, trial=actual, trialRelation=relatives, problems=issues),
            images=panels,
        )
        observed = layout.observed(q)
        if type(q.get("improved")) is not bool:
            self.run.log(
                "room_vote_format",
                option=name,
                scene=actual["scene"],
                observed=observed,
            )
            try:
                q = self.run.ask(
                    "Q",
                    "assess",
                    "只补上一次原判的布尔字段 improved。若没有明确改善，存在实际退步或证据不足，填 false。不得改变原意见。",
                    dict(observation=observed, scene=actual["scene"]),
                )
            except (Invalid, OSError) as exc:
                self.run.log(
                    "room_vote_missing", option=name, reason=checked(self.run)(exc)
                )
                q = {}
        evidence = dict(
            option=name,
            scene=actual["scene"],
            moves=moves,
            relative=relatives,
            issues=issues,
            observed=observed,
            improved=q.get("improved") is True,
            images=list(map(digest, panels)),
            actual=actual,
        )
        self.run.log("room_trial", **evidence)
        self.candidates[name] = (trial, evidence, rows)
        self.feedback[name] = dict(
            moves=moves,
            relative=relatives,
            issues=issues,
            observed=observed,
            entryPixels=actual.get("entryPixels"),
            eligible=not issues and evidence["improved"],
            after={
                k: r for k, r in small(actual).items() if r != self.scope["primary"][k]
            },
        )

    def finalize(self, name):
        require(
            name in self.candidates
            and name not in self.veto
            and self.feedback[name]["eligible"],
            "只能送审通过实测和观察且未被否决的试稿",
        )
        trial, evidence, rows = self.candidates[name]
        vote = layout.review(
            self.run,
            JUDGE + LEGEND,
            dict(
                request=self.work.text,
                original=dict(
                    items=self.scope["primary"],
                    relative=self.scope["originalRelation"],
                    entryPixels=self.scope["entryPixels"],
                ),
                focus=self.focus,
                keepClear=self.protected,
                change={k: v for k, v in evidence.items() if k != "improved"},
            ),
        )
        self.run.log("room_review", scene=evidence["scene"], option=name, decision=vote)
        self.veto.add(name)
        if vote["pass"] and not vote["issues"]:
            self.work.studio = (self, rows)
            return trial, self.report(
                evidence["actual"],
                accepted=True,
                option=name,
                decision=vote,
                moves=evidence["moves"],
                relative=evidence["relative"],
                observed=evidence["observed"],
                images=evidence["images"],
            )
        self.feedback[name].update(eligible=False, veto=vote["issues"])
        return None

    def report(self, actual, **info):
        require(
            self.work.project.base == self.run.base
            and bridge.stamp(self.value) == self.source,
            "原场已变化",
        )
        return dict(
            version="RoomStudio-5",
            source=self.source,
            scene=actual["scene"],
            focus=self.focus,
            built=len(self.candidates),
            retained=actual,
            **info,
        )

    def run_trials(self):
        self.survey()
        designs, why = self.propose()
        if designs:
            self.build(dict(zip(("A", "B"), designs, strict=True)), repair=True)
            why = "未获通过，保留原位"
            revision = 0
            last = ""
            for step in range(7):
                revise = revision < (3 if self.veto else 2) and step < 6
                if not revise and not any(
                    self.feedback[k]["eligible"] for k in self.candidates
                ):
                    break
                guide = DECIDE
                if not step:
                    guide += " 本次先作设计复盘。若两稿中仍有实际可改善的摆放问题，主动基于已测稿返工一次再送审。"
                if self.veto and revise:
                    guide += " 上稿已被 F 否决，只可另行设计实质不同的布局或保留。redesign 可以给新的 centerM 和相对关系自主协调邻物。"
                if not revise:
                    guide += " 试建额度已用完，现在只可 submit 或 keep。"
                op = self.ask(
                    guide, comparison=self.feedback, feedback=last, canRevise=revise
                )
                name, tool = op.get("id"), op.get("tool")
                try:
                    if tool == "keep":
                        why = reason(op.get("reason"))
                        break
                    require(
                        isinstance(name, str) or tool == "redesign", "需明确试稿编号"
                    )
                    if tool == "submit":
                        result = self.finalize(name)
                        if result:
                            return result
                        last = "该稿已被否决。请解决具体问题，或另选获改善的稿件。"
                        continue
                    require(revise and tool in ("edit", "redesign"), "请使用可用操作")
                    new = "R" + str(revision + 1)
                    if tool == "edit":
                        require(name in self.feedback, "未知试稿")
                        previous = self.feedback[name].get("moves", [])
                        moves = revise_pose(previous, op)
                        self.build({new: dict(moves=moves)})
                    else:
                        design = op.get("design")
                        require(
                            isinstance(design, dict)
                            and (design.get("side") or design.get("moves")),
                            "redesign 需要 design={side,centerM,gapM,offsetM,baseTurn,peerTurn,moves}，或 edit 已建稿",
                        )
                        self.build({new: design})
                    revision += 1
                    last = "已返回本次返工结果 " + new
                except (Invalid, OSError) as exc:
                    last = checked(self.run)(exc)
                    self.run.log("room_decision_problem", reason=last)
        self.work.studio = (self, self.rows)
        return self.value, self.report(
            self.before, accepted=False, observed=self.before["observed"], reason=why
        )


def final_check(work, value):
    """Refresh after late props. A stale image can never certify the retained layout."""
    studio, rows = work.studio
    record = work.pair
    if record["scene"] != bridge.stamp(value):
        current = eye.current(value, rows, [])
        reserved = layout.occupied(value, current)
        facts = eye.facts(value, current, reserved, studio.camera)
        images = eye.frames(value, current, studio.stock, studio.camera, facts)
        q = work.run.ask(
            "Q",
            "assess",
            GAZE + LEGEND,
            dict(request=work.text, current=facts, keepClear=reserved),
            images=images,
        )
        record.update(observed=layout.observed(q), retained=facts)
        work.run.log("room_refresh", current=facts, observed=record["observed"])
    actual = record["retained"]
    require(actual["scene"] == bridge.stamp(value), "整室证据已过期")
    failures = eye.regressions(studio.before, actual) + studio.unresolved
    relation = {}
    if studio.focus:
        relation, issues = check_relation(studio.focus, actual["items"])
        if studio.focus["quote"]:
            failures += issues
    return dict(
        scene=actual["scene"],
        observed=record["observed"],
        focus=studio.focus,
        axisReview=studio.scope.get("axisReview", {}),
        actual=actual["items"],
        relative=relation,
        problems=failures,
        entryPixels=actual.get("entryPixels"),
        access=actual["access"],
        frames=actual["frames"],
    )


def inventory(external):
    """Give F only object facts still in force. Full history stays in the run."""
    kept = []
    for item in external["primary"]:
        if item["accepted"] and item["meshPresent"]:
            proof = item["proof"]
            kept.append(
                dict(
                    objectId=proof["objectId"],
                    mesh=proof["mesh"],
                    textures=proof["textures"],
                    isolated=proof["isolated"],
                    form=proof["observation"].get("after"),
                    supportGapM=proof["supportGapM"],
                    stretch=proof["stretch"],
                    collision=proof["collision"],
                )
            )
    return dict(
        inventory=kept,
        placements=external["placements"],
        scene=external["scene"],
        limits=external["limits"],
    )
