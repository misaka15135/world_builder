"""ArtReview-8. One optional C/Q/E/F review before first-floor inspection, WIR-C2."""

from copy import deepcopy

from . import (
    access,
    activity,
    architecture,
    art_activity,
    art_attention,
    art_constraints,
    art_evidence,
    art_observation,
    components,
    floor_review,
    movement,
    sight,
)
from .common import Invalid, canonical, digest, require
from .component_edit import preflight

VERSION = "ArtReview-8"
WIDTH_M = 0.6
UNITS = "building ENU m, HFOV deg, px top left, Sight-1 opaque"

SELECT = """你是场景美术 C。根据原话与已建组自选一个跨视角体验目标，不把设计偏好当硬约束。
交 {"quote":"用户原话连续片段","assumption":"自拟假设","goal":"希望先后读出什么","focus":"承载组 path","scope":"group、parts 或 activity","subject":"需要验证的具体物体或结构","reason":"为何此物为主、其他物为辅"}。
整组位置或轮廓用 group，单件细部用 parts。涉及谁在哪里操作、取用或观看过程时用 activity，另交 room 为实际房间 id、action 为使用者与动作、secondary 为次要实物组完整路径或空串。结合原话、各室实物与 process 解释主次，勿按面积、房号、入画像素或同名判断。入口朝向不等于要求入口看见。无须检查可交 {"keep":"理由"}。"""
MISSING = """ 缺少承载组或目标实物无法绑定，交 {"missing":"所缺实物和依据","owner":"content 或 handoff","question":"请求责任方核实或补做什么"}。不得用其他组或邻件冒充。"""
SELECT += (
    " focus 只填 rooms[].groups[].path，不填房间 id。整体目标可跨组描述，选择其中一组实际检查，单组不能证明全场。"
    + MISSING
)
REFOCUS = (
    """你是场景美术 C。原 focus 只指房间，不能据此观察实物。仅此一次机会，不变更原话、活动、范围和整体目标。从本室 candidates 中自行选一个能直接检查原目标一部分的实物组，不能用相邻物、支撑或相似设备代替指定物。
交 {"focus":"组的 path","excerpt":"原 quote 内本次检查的连续小段","witness":"候选组内能辨认该项的叶件相对路径","basis":"结合活动与实物说明依据","remaining":"整体目标中仍未证明的部分"}。witness 从 leaves 复制，parts 后续必须包含它，activity 须将它作为 primary。只能核对该子项。无法选定交 {"keep":"理由"}。"""
    + MISSING
)
BIND = (
    """你是场景美术 C。只看本次目标承载组内已绑定网格的 leaves，结合原话和目标核实名实。交 {"parts":["完整叶件路径"],"reason":"为何这些叶件共同证明目标结构"}，列出一至八个必要叶件。不能仅凭台面、相邻物或用途推断存在。缺少必要部分必须转交。"""
    + MISSING
)
USE = """ 另交 primary 为 parts 内最能辨认动作的叶件完整路径，surface 为同组使用或取放接触面的完整路径。结合 kinds 的实物边界说明动作关系。勿用次要组、支架或台面代替点名内容。"""
STATION = """ 至少一处有效机位须来自 useViews 的同室可达站位，确认活动主体和接触面同时可见。该站位不证明实际可操作。"""
CONFLICT = """ 活动局改限于本室。若同室使用面实见而原入口受阻，可只交 {"decision":"refer","entry":"threshold 或 passage","useView":"已观察的有效 useViews 键","owner":"layout、facade 或 handoff","reason":"区分原话、构图假设与实物冲突","question":"请求责任方具体核实或试改什么","preserve":"须保留的动作与使用条件","test":"原入口与原站位如何同机位复测"}。只提问并保留原稿。entryCarrier 是整组，entryBefore 是必要叶件和使用面，分开解释遮挡。primaryPx 和 surfacePx 分别是动作主体与接触面所属叶件的像素，secondaryGroupPx 只供主次比较。"""
VIEWS = """你是场景美术 C。实物和投影已核实。交 {"views":["镜头键","另一镜头键"],"reason":"各核实什么，如何互补"}。选择两个不同眼点，优先选 limitation 为空的机位。threshold 门外，passage 进门，房间键为室门，组键为实测站位，toward: 从该站位回望目标。
subjectPx 仅计目标，projectedPx 为独立投影。occluded 全遮，noProjection 画内无投影，partial 缺必要叶件。它们都不能证明缺件。原入口失败保留，补看不代替入口要求。无互补证据交 {"keep":"理由"}。"""
RECHECK = """你是场景美术 C。首读或投影有局限。结合 probe，从 available 另选 needed 个不同眼点，交 {"views":["镜头键"],"reason":"原证据为何不足，补看要验证什么"}。只补同一实物，原机位和入口否决均保留。无有效互补视角交 {"keep":"理由"}。"""
LIMIT = """你是场景美术 C。请根据 limit 说明为何保留原稿，交 {"keep":"理由和未证项"}。原观察和只读路径仅供核实，不再选机位或提移位。"""
CONTENT = """ 先辨别看错实物、几何遮挡和视觉主次。若有依据，可只交 {"decision":"refer","owner":"content","view":"已观察机位","target":"必要叶件完整路径","diagnosis":"以下一种","reason":"用户要求与实测落差","question":"请物件负责人核实的一项具体动作","preserve":"保留条件","test":"原机位前后如何复测"}。
occlusion 另填 blocker，须命中 internalPx[机位][目标][遮挡者]，复测指定交叠与目标实见量。不得把挡住邻件当成挡住目标。
priority 和 identity 另填 hit 为原机位匿名图像 opinion.hitPath，surface 为已绑定的支承叶件。support.on 从上件指向直接承托件，boxesM 为当稿包围盒，接触不证明用途。priority 只用于目标可见且首读物未挡它，另填 adjust 为支承面上独立承载首读物的一个根件。按支承关系具体说明希望负责人核实的一项调整，原机位匿名首读应转向目标，保留接触、目标可见及另一视角。contentLocked 时不可请求调整。
identity 只用于活动主体实际在所选使用面下方且匿名命中另一实物，仅请负责人核实身份和重新绑定依据，不请求移动或补造。不可确认、已有待办、无权或无关可保留。转交不写入场景。"""
DESIGN = """你是场景美术 C。比较目标和独立首读 firstPath，指出落差。projection 只是形块推测，不能当成看图。visiblePx 是各组可见像素，subjectPx、projectedPx 和 blockersPx 只测绑定的目标。firstOnSubject 非 true 时不能声称首读命中目标。limitation 非空的机位保留为反例，不能选为支持机位。无投影不能断定缺件。不得用移位替代缺失的内容或功能。
如果值得局改，交 {"gap":"实物和首读依据","options":[{"idea":"构图意图","view":"所选机位键","lead":"期望先读到的组路径","cost":"对另一视角的风险"},另一项],"pick":1,"reason":"取舍","path":"交给布局 E 的单组路径","change":"希望调整的空间关系","test":"在所选方案机位验证的变化","veto":"另一视角必须保留的体验"}。
两案的机位或主角须有差异，lead 只选 focus 或该视角可见的实物组。pick 为 1 或 2。path 只选该机位 writableByView 中可交 E 试移的组，或 requestOnlyByView 中仅可复议的组。readOnlyGroups 和 focusLeaves 只供观察。整组平移不能重排组内叶件。E 自定是否及如何平移。证据不足、原稿更好或超出权限则只交 {"keep":"具体原因"}。"""
EXECUTE = """你是首层布局 E。核对原话、提案、选区及范围，独立决定。交 {"ticket":"原样复制","path":"原样复制选区","decision":"accept","deltaM":[向东米数,向北米数],"reason":"实物依据及代价"}。
仅可单组平移，沿单轴时可参考 ranges.axes 的 allowedM，双轴需另验。不可换镜头、动邻组或违背用户要求。可用 reject 放弃、counter 反提或 request 请求责任方，均省略 deltaM 并写 reason。request 另交 owner 为 layout 或 lighting 和 question 说明要复核什么。仅记录请求，不替对方执行。requestOnly 为 true 时严禁接受。"""
LAYOUT = """ D 已保留 layout 中的重点、站位和构件，不能重选布局。layoutBefore 是当前网格复验。优先检查局部变化是否会遮挡原有整体视角。requestOnlyGroups 仅可请责任方复议，不能移位。"""
COMPARE = """你是场景美术 C。逐一对照全部同机位首读与实物，按 test、veto 比较。changedPx 只代表有变化，projection 只是推测。canSupport=false 的视角不得作为改善依据。loss 是目标叶件可见像素减少的前后值，不能用整组变大掩盖局部损失。
交 {"choice":"base 或 trial","checks":{"每个机位键各一项":"首读变化及局限"},"evidenceView":"支持试案的原提案机位键，保留原稿可空","hardReview":"仅按用户原话核对","lossReview":"哪一处损失了什么，是否可接受","reason":"自定构图取舍"}。无可辨改善、损害硬要求或证据不足选 base。"""
VERIFY = """独立复核单组平移。按原话和实物检查是否损害指定位置、视线、使用或通行。loss 为目标叶件可见像素下降的原值与新值，复核损失是否影响用户硬要求，不能按设计偏好验收。entryBefore 和 entryAfter 是原入口机位，补看不可替代入口要求。subjectPx 仅是绑定实物投影，不能用组像素或邻件证明内容。仅裁定局改，不认可未经证实的能力。0.6 米通行抽样不证明更宽净空。疑点未消除时否决。交 pass 布尔和 issues 字符串数组。"""


DESIGN += """ 试建前另交 gain={"kind":"firstRead、unblock 或 inFrame","path":"拟改善的主角完整路径"}，仅对应 pick 所选机位。活动须指 primaryPaths 内首要叶件，细部选必要叶件，整组选 focusLeaves 中叶件或以整组作为 firstRead 目标。firstRead 须图像首读由他物转向目标。unblock 另填 blocker 为原先遮住该叶件的路径，须完全解除该遮挡且总体遮挡下降、实见增加。inFrame 是该叶件从裁切到完整入画。不可核实就保留。"""
IMPACT = """ gain 是原提案机位的检验结果。hits 只表示匿名图像首读定位是否命中，不能证明理解用途。gone 按原机位列出实见降为零的构件。outside 为实物在画外，occluded 为仍在画内但被遮，noProjection 可能为裁切或亚像素，均不证明删除。逐项考虑对次要活动的影响。仅平移、变化像素多或单个近景变大不能证明主收益。"""
NOTES = """ 采用或通过须另交 gainReview、entryReview、useReview 三个说明，分别核实主收益与代价、原入口和室门、使用面和次要活动。另交 lostReview={机位键:{消失的路径:{"cause":"对应 gone 中的原因","effect":"活动影响及是否可接受"}}}，逐项对应 gone，无消失交空对象。"""
COMPARE += (
    IMPACT
    + NOTES
    + " gain.supported 为 false、主收益不足或次要损失不可接受时选择 base。"
)
VERIFY += (
    IMPACT
    + NOTES
    + " 独立复核主收益是否有实际意义。通过时另交 gainVerified=true。使用条件、主收益或损失有疑点则否决。"
)


def words(row, keys):
    require(
        isinstance(row, dict)
        and all(
            isinstance(row.get(k), str) and 0 < len(row[k].strip()) <= 600
            for k in keys.split()
        ),
        "缺少有效的构图说明或实物引用",
    )


def source(run, task, built):
    c, asset, slots = built[:3]
    return dict(
        base=deepcopy(run.base),
        task=task.id,
        assetHash=asset.id,
        cellsHash=digest(canonical([c.index.paths, c.cells])),
        designHash=digest(
            canonical([c.p, c.subdivision, c.arrival, c.overrides, slots])
        ),
    )


def choices(plan, text, paths, cameras):
    words(plan, "quote assumption goal focus reason")
    views = plan.get("views")
    require(
        plan["quote"] in text
        and plan["focus"] in paths
        and isinstance(views, list)
        and len(views) == 2
        and all(isinstance(v, str) and v in cameras for v in views)
        and len({canonical(cameras[v][0]) for v in views}) == 2,
        "原话、组路径或诊断机位无效",
    )
    return {v: cameras[v] for v in views}


def valid_eyes(reports):
    return {
        canonical(r["cameraMdeg"][0]) for r in reports.values() if not r["limitation"]
    }


def supplement(cameras, probes, before, use_views=None):
    """Only offer poses that can complete a set of independent observations."""
    eyes = valid_eyes(before)
    needed = 2 - len(eyes)
    available = {
        k: v
        for k, v in cameras.items()
        if k not in before
        and canonical(v[0]) not in eyes
        and not probes[k]["limitation"]
    }
    data = dict(needed=needed)
    if use_views is not None:
        has_use = any(k in use_views and not r["limitation"] for k, r in before.items())
        stands = [k for k in available if k in use_views]
        if not has_use:
            if not stands:
                return None
            if needed == 1:
                available = {k: available[k] for k in stands}
            else:
                # A non-station sharing the only station eye cannot complete the pair.
                stand_eyes = {canonical(available[k][0]) for k in stands}
                available = {
                    k: v
                    for k, v in available.items()
                    if k in stands or stand_eyes - {canonical(v[0])}
                }
        data.update(useViews=stands, needsUseView=not has_use)
    if len({canonical(v[0]) for v in available.values()}) < needed:
        return None
    data.update(
        available=available, probe=probe_summary({k: probes[k] for k in available})
    )
    return data


def permissions(plan, base, paths, movable, request_only):
    """Projection grants no authority. Only show choices usable at that view."""
    writable, review = {}, {}
    for view, report in base.items():
        if report["limitation"]:
            continue
        visible = {plan["focus"], *report["visiblePx"]}
        if plan["scope"] == "activity":
            visible = {p for p in visible if p.rpartition("/")[0] == plan["room"]}
        writable[view] = sorted(visible.intersection(movable))
        review[view] = sorted(visible.intersection(request_only))
    edits = set().union(*writable.values())
    requests = set().union(*review.values())
    return dict(
        writableByView=writable,
        requestOnlyByView=review,
        movable={k: movable[k] for k in sorted(edits)},
        requestOnlyGroups=sorted(requests),
        readOnlyGroups=sorted(paths - edits - requests),
    )


def bind_parts(reply, catalog):
    words(reply, "reason")
    parts = reply.get("parts")
    require(
        isinstance(parts, list)
        and 1 <= len(parts) <= 8
        and all(isinstance(p, str) and p in catalog for p in parts)
        and len(set(parts)) == len(parts),
        "目标叶件缺失、重复或来自其他组",
    )
    return parts


def room_candidates(built, room):
    """Only offer actual leaves of groups in the selected room. No ranking."""
    c, asset = built[:2]
    spans = components.binding(c, asset.mesh)["spans"]
    rows = []
    for group in room["groups"]:
        prefix = group["path"] + "/"
        leaves = [p[len(prefix) :] for p in spans if p.startswith(prefix)]
        if leaves:
            rows.append(dict(group, leaves=leaves))
    return rows


def corrected_goal(plan, candidates, reply):
    require(reply.get("focus") != plan["focus"], "改选仍指向原房间，停止重试")
    words(reply, "focus excerpt witness basis remaining")
    path = reply["focus"]
    row = next((g for g in candidates if g["path"] == path), None)
    require(
        row
        and path.rpartition("/")[0] == plan["focus"]
        and reply["witness"] in row["leaves"]
        and reply["excerpt"] in plan["quote"]
        and path != plan.get("secondary")
        and all(
            reply[k] == plan[k]
            for k in ("quote", "scope", "goal", "subject", "action", "room")
            if k in reply and k in plan
        ),
        "改选未绑定原活动、本室组或实际叶件，停止重试",
    )
    return dict(
        plan,
        focus=path,
        check=dict(
            originalFocus=plan["focus"],
            excerpt=reply["excerpt"],
            witness=path + "/" + reply["witness"],
            basis=reply["basis"],
            remaining=reply["remaining"],
        ),
    )


def probe_summary(probes):
    return {
        key: dict(
            subjectPx=r["subjectPx"],
            projectedPx=r["projectedPx"],
            limitation=r["limitation"],
            blockersPx=dict(list(r["blockersPx"].items())[:4]),
            unseen=r.get("unseen", []),
        )
        for key, r in probes.items()
    }


def select(proposal, base, focus, paths, movable):
    words(proposal, "gap reason path change test veto")
    options, pick = proposal.get("options"), proposal.get("pick")
    require(
        isinstance(options, list)
        and len(options) == 2
        and type(pick) is int
        and pick in (1, 2),
        "须比较两案并由设计者选择",
    )
    for opt in options:
        words(opt, "idea view lead cost")
        require(
            opt["view"] in base
            and not base[opt["view"]].get("limitation")
            and opt["lead"] in paths
            and (opt["lead"] == focus or opt["lead"] in base[opt["view"]]["visiblePx"]),
            "意图未绑定所选机位与实物",
        )
    require(
        len({(o["view"], o["lead"]) for o in options}) == 2
        and options[0]["idea"].strip() != options[1]["idea"].strip(),
        "两案没有可区分的构图意图",
    )
    view = options[pick - 1]["view"]
    path = proposal["path"]
    require(
        path in movable and (path == focus or path in base[view]["visiblePx"]),
        "选区与该机位无关或已锁定",
    )
    return view


def build(flow, initial, study, path, receipt):
    """Dispatch only E's accepted arguments through the existing scoped edit tools."""
    c = initial[0]
    room = path.rpartition("/")[0]
    edit = dict(group=path, deltaM=receipt.get("deltaM"), reason=receipt["reason"])
    patch = access.shift(c, room, edit, access.movable(c, room))
    trial = architecture.Construction(
        c.p,
        c.size,
        c.clearance,
        c.fittings,
        deepcopy(c.subdivision),
        c.motif,
        patch,
        c.elevation,
        dict(c.repeat_limits),
        entry_design=deepcopy(c.arrival),
        public_profile=c.public_profile,
        street_front=c.frontage,
    ).make()
    preflight(trial)
    changed = components.difference(c, trial)
    require(
        changed and all(components.within(p, path) for p in changed), "局改无效或越界"
    )
    built = trial, *architecture.realize(trial, flow.builder, flow.run.active)
    floor_review.check_trial(initial, built, study)
    require(
        built[1].id != initial[1].id and built[2] == initial[2], "网格未变化或材质改变"
    )
    return built, changed


def inspect(
    flow,
    task,
    text,
    study,
    initial,
    *,
    protected=(),
    selection=None,
    checkpoint=None,
    audit=None,
):
    """Return a provisional build or the untouched initial tuple. Never publish a WIR."""
    run = flow.run
    origin = source(run, task, initial)
    bound = selection is not None or checkpoint is not None
    protected = tuple(protected)
    evidence_hash = (
        digest(canonical([selection, checkpoint, protected])) if bound else None
    )
    attempt = digest(canonical([run.id, origin, text, protected, evidence_hash]))

    def log(stage, **data):
        run.log(
            "art_review", version=VERSION, stage=stage, units=UNITS, **origin, **data
        )

    def current():
        run.check()
        require(origin == source(run, task, initial), "源稿变化，请重新观察")
        if bound:
            require(
                digest(canonical([selection, checkpoint, protected])) == evidence_hash,
                "布局证明已变，退回原稿重新核验",
            )

    def refer(issue):
        current()
        if issue["owner"] == "content" and issue.get("path"):
            require(
                not art_attention.prior_question(run.events, origin, issue["path"]),
                "同稿物件疑问已有交接，不重发",
            )
        log("referral", **issue)
        if audit is not None:
            audit["handoff"] = deepcopy(
                dict(version=VERSION, units=UNITS, **origin, **issue)
            )
        log("keep", reason=issue["reason"])

    def design(guide, stage, context):
        current()
        if stage == "refocus":
            log("refocus_request", attempt=attempt, inputs=deepcopy(context))
            reply = run.ask("C", "propose", guide, context, retry=False)
        else:
            reply = run.ask("C", "propose", guide, context)
        log(stage, reply=reply)
        require(isinstance(reply, dict), "美术回执无效")
        if stage == "refocus":
            require(
                len({"keep", "missing", "focus"} & reply.keys()) == 1,
                "改选、保留和转交只能选一项",
            )
        if "missing" in reply and stage in ("goal", "refocus", "binding"):
            words(reply, "missing owner question")
            require(reply["owner"] in ("content", "handoff"), "缺件责任方无效")
            current()
            goal = context.get("goal", {})
            path = goal.get("focus") if stage == "binding" else None
            issue = dict(
                attempt=attempt,
                path=path,
                room=path.rpartition("/")[0] if path else goal.get("focus"),
                owner=reply["owner"],
                question=reply["question"],
                reason=reply["missing"],
                layoutHash=evidence_hash,
                kind="unbound",
                intent=text,
                goal=deepcopy(goal),
                evidence=deepcopy(
                    {
                        k: context[k]
                        for k in ("rooms", "candidates", "leaves", "carrier")
                        if k in context
                    }
                ),
                status="pending",
            )
            refer(issue)
            return None
        if "keep" in reply:
            words(reply, "keep")
            if stage in ("limits", "proposal"):
                require(
                    not ({"decision", "path", "views"} & reply.keys()),
                    "保留与其他操作冲突",
                )
            log("keep", reason=reply["keep"])
            return None
        return reply

    try:
        current()
        require(
            audit is None or isinstance(audit, dict) and "handoff" not in audit,
            "请为本次构图提供独立的交接记录",
        )
        c = initial[0]
        if (
            run.approved_changes
            or getattr(run, "edit_target", None)
            or c.overrides
            or c.sheltered
            or c.sky_ports
            or not c.p["door"]
            or not c.subdivision.get("level1")
        ):
            log("skip", reason="非独立新建首层、已有局改或无法匿名")
            return initial
        rooms = sight.inventory(c)
        paths = {g["path"] for room in rooms for g in room["groups"]}
        layout = {}
        locked = protected
        if bound:
            contract = art_constraints.bind(initial, selection, checkpoint, protected)
            locked = contract["protected"]
            prior = art_constraints.measure(
                run, task, initial, initial, checkpoint, contract, "before"
            )
            layout = dict(layout=contract, layoutBefore=prior, layoutHash=evidence_hash)
            log("layout_before", **layout)
            art_constraints.preserve(prior, prior)
        request_only = sorted(
            k
            for k in paths
            if any(components.within(k, p) or components.within(p, k) for p in locked)
        )
        groups_by_path = {
            k: v
            for r in rooms
            for k, v in access.movable(c, r["id"]).items()
            if k in paths
        }
        movable = {
            k: v
            for k, v in groups_by_path.items()
            if not v["locked"] and k not in request_only
        }
        ctx = dict(intent=text, units=UNITS, rooms=rooms, **layout)
        require(len(canonical(ctx)) < 20000, "实物清单超过观察预算")
        if any(
            e.get("event") == "art_review"
            and e.get("attempt") == attempt
            and e.get("stage") in ("refocus_request", "referral", "content_request")
            for e in getattr(run, "events", ())
        ):
            log("skip", reason="同稿已纠正选区或登记问题，不重发", attempt=attempt)
            return initial
        plan = design(SELECT, "goal", ctx)
        if not plan:
            return initial
        words(plan, "quote assumption goal focus scope subject reason")
        require(
            plan["quote"] in text and plan["scope"] in ("group", "parts", "activity"),
            "目标未绑定原话或观察范围",
        )
        check = None
        if plan["focus"] not in paths:
            room = next((r for r in rooms if r["id"] == plan["focus"]), None)
            require(
                room and plan.get("room", room["id"]) == room["id"],
                "目标未绑定当前房间或实物组",
            )
            if plan["scope"] == "activity":
                words(plan, "room action")
            candidates = room_candidates(initial, room)
            inputs = dict(
                intent=text, goal=deepcopy(plan), candidates=candidates, units=UNITS
            )
            require(len(canonical(inputs)) < 20000, "选区纠正清单超过观察预算")
            reply = design(REFOCUS, "refocus", inputs)
            if not reply:
                return initial
            current()
            plan = corrected_goal(plan, candidates, reply)
            check = plan["check"]
            log("refocused", attempt=attempt, goal=plan)
        focus = plan["focus"]
        current()
        use = plan["scope"] == "activity"
        if use:
            words(plan, "room action")
            use_room, physical = art_activity.prepare(initial, rooms, plan)
        survey = art_observation.Survey(initial, focus)
        entries = {
            k: v
            for k, v in sight.entry_cameras(c.size[1]).items()
            if k in ("threshold", "passage")
        }
        carrier = survey.probe(run, task, entries, "carrier")
        catalog = list(survey.leaves.values())
        log(
            "inventory",
            focus=focus,
            leaves=catalog,
            carrier=carrier,
            camerasMdeg=entries,
        )
        parts = []
        activity_context = {}
        if plan["scope"] in ("parts", "activity"):
            inputs = dict(intent=text, goal=plan, leaves=catalog, carrier=carrier)
            if use:
                inputs["kinds"] = physical[focus]["kinds"]
            reply = design(
                BIND
                + (USE if use else "")
                + (
                    " 沿用 goal.check.witness 核实所引子项，不得换成邻件。"
                    if check
                    else ""
                ),
                "binding",
                inputs,
            )
            if not reply:
                return initial
            parts = bind_parts(reply, catalog)
            if check:
                require(
                    check["witness"] in parts
                    and (not use or reply.get("primary") == check["witness"]),
                    "改选后的必要叶件与原活动依据不符",
                )
            if use:
                words(reply, "primary surface")
                binding = art_activity.bind(use_room, physical, focus, parts, reply)
                parts = list(dict.fromkeys([*parts, reply["surface"]]))
            survey = art_observation.Survey(initial, focus, parts)
        access0 = access.shared_state(initial, WIDTH_M)
        cameras = survey.menu(initial, access0)
        if use:
            activity_context = dict(
                activity=art_activity.facts(binding),
                partBoxesM={
                    row["path"]: row["boxM"]
                    for rows in physical[focus]["kinds"].values()
                    for row in rows
                    if row["path"] in parts
                },
                useViews=art_activity.stations(plan["room"], cameras, access0),
                entryCarrier=carrier,
            )
            log(
                "activity",
                quote=plan["quote"],
                action=plan["action"],
                secondary=plan.get("secondary", ""),
                reason=plan["reason"],
                **activity_context,
            )
        probes = survey.probe(
            run,
            task,
            {k: v for k, v in cameras.items() if parts or k not in entries},
            "probe",
        )
        if not parts:
            probes = carrier | probes
        log("probe", focus=focus, parts=parts, camerasMdeg=cameras, views=probes)
        summary = probe_summary(probes)
        view_guide = VIEWS
        if use:
            activity_context["useViews"] = [
                k for k in activity_context["useViews"] if not probes[k]["limitation"]
            ]
            view_guide += (
                STATION
                if activity_context["useViews"]
                else (" 当前无完整同室使用面观察，仅可诊断局限或保留，不能试移。")
            )
        choice = design(
            view_guide,
            "cameras",
            dict(
                intent=text,
                goal=plan,
                parts=parts,
                units=UNITS,
                camerasMdeg=cameras,
                probe=summary,
                **activity_context,
            ),
        )
        if not choice:
            return initial
        words(choice, "reason")
        plan = dict(
            plan, views=choice.get("views"), viewReason=choice["reason"], parts=parts
        )
        poses = choices(plan, text, paths, cameras)
        entry_before = {k: probes[k] for k in entries}

        def observe(built, step, selected, sample):
            current()
            shots = art_observation.observe(
                run, task, built, focus, selected, step, survey=sample
            )
            if use:
                for shot in shots.values():
                    art_activity.annotate(shot, binding, plan.get("secondary"))
            reports = {k: shot.report for k, shot in shots.items()}
            log(
                step,
                observedHash=built[1].id,
                focus=focus,
                views=reports,
                focusLeavesPx={k: s.leaves for k, s in shots.items()},
            )
            return shots, reports

        before, base = observe(initial, "before", poses, survey)
        context = dict(
            intent=text,
            goal=plan,
            before=base,
            units=UNITS,
            entryBefore=entry_before,
            **activity_context,
            **layout,
        )
        limit = None
        if len(valid_eyes(base)) < 2:
            menu = supplement(cameras, probes, base, context.get("useViews"))
            if not menu:
                limit = "无合法补看组合满足两处有效观察及适用的同室使用面要求"
        else:
            menu = None
        if menu:
            needed, available = menu["needed"], menu["available"]
            ask = design(
                RECHECK + (STATION if menu.get("needsUseView") else ""),
                "recheck",
                dict(context, **menu),
            )
            if not ask:
                return initial
            words(ask, "reason")
            keys = ask.get("views", [ask.get("view")])
            require(
                isinstance(keys, list)
                and len(keys) == needed
                and all(isinstance(k, str) and k in available for k in keys)
                and len({canonical(available[k][0]) for k in keys}) == needed,
                "补看机位无效、重复或数量不足",
            )
            require(
                not menu.get("needsUseView")
                or set(keys).intersection(menu["useViews"]),
                "补看缺少同室活动站位",
            )
            extra = {k: available[k] for k in keys}
            poses.update(extra)
            shots, reports = observe(initial, "supplement", extra, survey)
            before.update(shots)
            base = base | reports
            context["before"] = base
        if use:
            context["useViews"] = [
                k
                for k in context["useViews"]
                if k in base and not base[k]["limitation"]
            ]
            if not context["useViews"] and not limit:
                limit = "缺少活动同室站位的有效使用面观察"
        if menu:
            require(len(valid_eyes(base)) >= 2, "补看仍缺少两处有效的目标观察")
        rights = permissions(
            plan,
            base,
            paths,
            {} if limit else movable,
            request_only if bound and not limit else [],
        )
        if not limit and not rights["movable"] and not rights["requestOnlyGroups"]:
            limit = "有效视角内没有可试移或复议的实物组"
        internal = art_evidence.internal_occlusion(survey, before)
        support = art_attention.support(survey, before)
        prior_question = art_attention.prior_question(run.events, origin, focus)
        content_locked = focus in request_only or groups_by_path.get(focus, {}).get(
            "locked", False
        )
        guide = LIMIT if limit else DESIGN + (LAYOUT if bound else "")
        if prior_question:
            guide += " 同稿此组已有物件问题，禁止再提。"
        elif internal or support.get("on"):
            guide += CONTENT
        can_refer_entry = (
            use
            and context["useViews"]
            and any(r["limitation"] for r in entry_before.values())
        )
        log(
            "options",
            limit=limit,
            **rights,
            internalPx=internal,
            support=support,
            priorContentQuestion=prior_question,
            contentLocked=content_locked,
        )
        proposal = design(
            guide + (CONFLICT if can_refer_entry else ""),
            "limits" if limit else "proposal",
            dict(
                context,
                **rights,
                limit=limit,
                internalPx=deepcopy(internal),
                support=deepcopy(support),
                priorContentQuestion=prior_question,
                contentLocked=content_locked,
                focusLeaves=catalog,
            ),
        )
        if not proposal:
            return initial
        if proposal.get("decision") == "refer" and proposal.get("owner") == "content":
            current()
            log("content_request", attempt=attempt, path=focus)
            words(proposal, "view target reason question preserve test")
            require(
                not prior_question
                and not ({"path", "views", "gain", "pick", "deltaM"} & proposal.keys()),
                "不可重问同稿物件问题或同时请求移位",
            )
            proof = art_attention.evidence(
                proposal,
                before,
                parts,
                support,
                internal,
                context.get("activity"),
                content_locked,
            )
            issue = dict(
                **proof,
                status="pending",
                attempt=attempt,
                layoutHash=evidence_hash,
                path=focus,
                goal=deepcopy(plan),
                limit=limit,
                partBoxesM=context.get("partBoxesM", {}),
                **{
                    k: proposal[k]
                    for k in (
                        "owner",
                        "reason",
                        "question",
                        "preserve",
                        "test",
                    )
                },
            )
            refer(issue)
            return initial
        if can_refer_entry and proposal.get("decision") == "refer":
            words(proposal, "entry useView owner reason question preserve test")
            current()
            log(
                "referral",
                layoutHash=evidence_hash,
                **art_activity.conflict(proposal, context, carrier, entries),
            )
            log("keep", reason=proposal["reason"])
            return initial
        require(not limit, "仅允许保留或转交原稿疑问")
        require(len(valid_eyes(base)) >= 2, "缺少两处有效观察")
        require(proposal.get("decision") != "refer", "不支持此转交")
        view = select(
            proposal,
            base,
            focus,
            paths,
            set(rights["movable"]).union(rights["requestOnlyGroups"]),
        )
        gain = proposal.get("gain")
        if isinstance(gain, dict) and gain.get("kind") == "unblock":
            require(
                gain.get("blocker") not in catalog,
                "不能用整组平移代替组内遮挡调整",
            )
        path = proposal["path"]
        room = path.rpartition("/")[0]
        if use:
            require(room == plan["room"], "跨室活动调整须交责任方复核")
        groups = access.movable(c, room)
        restricted = path in request_only
        ranges = (
            None
            if restricted
            else movement.ranges(c, room, path, groups, {}, {"target": focus})
        )
        proof = [run.id, origin, plan, base, proposal, layout]
        if use:
            proof.append(context["activity"])
        ticket = digest(canonical(proof))[:16]
        request = dict(
            context,
            ticket=ticket,
            path=path,
            source=origin,
            proposal=proposal,
            groups=groups,
            ranges=ranges,
            requestOnly=restricted,
        )
        current()
        log(
            "request",
            ticket=ticket,
            path=path,
            ranges=ranges,
            groups=groups,
            requestOnly=restricted,
            layoutHash=evidence_hash,
        )
        receipt = run.ask("E", "propose", EXECUTE, request, task)
        log("receipt", ticket=ticket, reply=receipt)
        words(receipt, "ticket path decision reason")
        current()
        require(
            receipt["ticket"] == ticket and receipt["path"] == path,
            "过期回执或选区不符",
        )
        if receipt["decision"] == "request":
            words(receipt, "owner question")
            require(receipt["owner"] in ("layout", "lighting"), "未知责任方")
            log(
                "referral",
                ticket=ticket,
                path=path,
                owner=receipt["owner"],
                question=receipt["question"],
                reason=receipt["reason"],
                layoutHash=evidence_hash,
            )
        if receipt["decision"] in ("reject", "counter", "request"):
            log("keep", reason=receipt["reason"])
            return initial
        require(receipt["decision"] == "accept", "未获执行者接受")
        require(not restricted, "布局保留组只能交责任方复议")
        trial, changed = build(flow, initial, study, path, receipt)
        access1 = access.shared_state(trial, WIDTH_M)
        log(
            "built",
            ticket=ticket,
            trial=source(run, task, trial),
            changed=changed,
            beforeAccess=access0,
            afterAccess=access1,
        )
        require(
            all(
                not ok or access1["neighbors"].get(k)
                for k, ok in access0["neighbors"].items()
            ),
            "试案损失已有通行",
        )
        art_observation.check_stations(trial, access0, poses)
        if bound:
            current()
            revised_layout = art_constraints.measure(
                run, task, initial, trial, checkpoint, contract, "after"
            )
            log(
                "layout_after",
                ticket=ticket,
                layoutHash=evidence_hash,
                layoutAfter=revised_layout,
            )
            art_constraints.preserve(prior, revised_layout)
            layout["layoutAfter"] = revised_layout
            context["layoutAfter"] = revised_layout
        if use:
            refreshed = activity.refresh(trial, binding)
            context["activityAfter"] = art_activity.facts(refreshed)
            log(
                "activity_after",
                ticket=ticket,
                observedHash=trial[1].id,
                activity=context["activityAfter"],
            )
        revised_survey = art_observation.Survey(trial, focus, parts)
        entry_after = revised_survey.probe(run, task, entries, "probe-after")
        log(
            "entry_after",
            ticket=ticket,
            observedHash=trial[1].id,
            parts=parts,
            views=entry_after,
        )
        require(
            all(
                entry_before[k]["limitation"] or not entry_after[k]["limitation"]
                for k in entries
            ),
            "试稿丢失原入口目标依据",
        )
        context["entryAfter"] = entry_after
        after, revised = observe(trial, "after", poses, revised_survey)
        delta = {k: before[k].change(after[k], path) for k in poses}
        comparison = {
            k: dict(
                firstPaths=[base[k]["firstPath"], revised[k]["firstPath"]],
                observedChange=bool(
                    delta[k]
                    and not base[k]["limitation"]
                    and not revised[k]["limitation"]
                ),
                editRectsPx=[
                    art_observation.rect(s[k].mask(path)) for s in (before, after)
                ],
            )
            for k in poses
        }
        loss = {
            k: {
                p: [n, after[k].leaves.get(p, 0)]
                for p, n in before[k].leaves.items()
                if after[k].leaves.get(p, 0) < n
            }
            for k in poses
        }
        secondary = plan.get("secondary") if use else None
        if secondary:
            for k in poses:
                counts = [r[k]["secondaryGroupPx"] for r in (base, revised)]
                if counts[1] < counts[0]:
                    loss[k][secondary] = counts
        gone = art_evidence.disappearances(loss, revised, revised_survey)
        gain = art_evidence.objective(
            proposal,
            view,
            before,
            after,
            (survey, revised_survey),
            context["activity"]["primaryPaths"][0] if use else None,
        )
        impact = dict(gain=gain, gone=gone, secondary=secondary)
        for key, record in comparison.items():
            record["canSupport"] = (
                key == view and record["observedChange"] and gain["supported"]
            )
        log(
            "delta",
            ticket=ticket,
            changedPx=delta,
            comparison=comparison,
            loss=loss,
            **impact,
        )
        require(
            set(survey.leaves.values()) == set(revised_survey.leaves.values())
            and (not secondary or secondary in revised_survey.raw),
            "试稿丢失或替换实物路径，不能按出画处理",
        )
        require(comparison[view]["observedChange"], "选定机位缺少有效变化依据")
        require(
            all(base[k]["limitation"] or not revised[k]["limitation"] for k in poses),
            "试稿失去原有效视角的目标或首读定位",
        )
        lead = proposal["options"][proposal["pick"] - 1]["lead"]
        require(lead in revised[view]["visiblePx"], "试案预期主角在目标机位不可见")
        result = run.ask(
            "C",
            "propose",
            COMPARE
            + (
                " 另交 layoutReview，结合 layoutBefore 与 layoutAfter 分开说明原活动使用面和整体视角的代价。"
                if bound
                else ""
            ),
            dict(
                context,
                proposal=proposal,
                edit=receipt,
                after=revised,
                changedPx=delta,
                comparison=comparison,
                loss=loss,
                **impact,
            ),
        )
        log("compare", ticket=ticket, reply=result)
        words(result, "choice reason")
        checks = result.get("checks")
        require(
            isinstance(checks, dict)
            and set(checks) == set(poses)
            and all(isinstance(s, str) and s.strip() for s in checks.values()),
            "同机位比较不完整",
        )
        require(result["choice"] == "trial", "设计者未采用试稿")
        require(gain["supported"], "原机位未核实提案主收益")
        words(result, "hardReview lossReview gainReview entryReview useReview")
        art_evidence.check_reviews(result, gone)
        if bound:
            words(result, "layoutReview")
        require(result.get("evidenceView") == view, "采纳依据未回到原提案机位")

        def facts(reports):
            return {
                k: {
                    p: v
                    for p, v in r.items()
                    if p not in ("opinion", "firstPath", "firstOnSubject")
                }
                for k, r in reports.items()
            }

        verdict = run.ask(
            "F",
            "check",
            VERIFY,
            dict(
                intent=text,
                units=UNITS,
                focus=focus,
                parts=parts,
                **(
                    dict(
                        localCheck=dict(
                            excerpt=check["excerpt"], witness=check["witness"]
                        )
                    )
                    if check
                    else {}
                ),
                entryBefore=entry_before,
                entryAfter=entry_after,
                path=path,
                before=rooms,
                after=sight.inventory(trial[0]),
                beforeViews=facts(base),
                views=facts(revised),
                loss=loss,
                **impact,
                beforeAccess=access0,
                afterAccess=access1,
                **(
                    dict(
                        activity=context["activity"],
                        activityAfter=context["activityAfter"],
                    )
                    if use
                    else {}
                ),
                **layout,
            ),
        )
        log("verify", ticket=ticket, verdict=verdict)
        require(
            isinstance(verdict, dict)
            and verdict.get("pass") is True
            and verdict.get("issues") == [],
            "F 未通过局改",
        )
        require(verdict.get("gainVerified") is True, "F 未确认主收益")
        words(verdict, "gainReview entryReview useReview")
        art_evidence.check_reviews(verdict, gone)
        current()
        log("adopt", ticket=ticket, retainedHash=trial[1].id)
        return trial
    except Invalid as exc:
        run.check()
        if str(exc).startswith(("拒绝", "动作未获授权", "鉴权", "访问被拒")):
            raise
        log("rollback", reason=str(exc)[:240], retainedHash=initial[1].id)
        return initial
