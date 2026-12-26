"""ContentTrial-1. Two physical drafts on a chosen support before layout, ENU metres."""

from collections import Counter
from copy import deepcopy

from . import (
    access,
    assembly,
    assembly_draft,
    assembly_faces,
    components,
    content_mounts,
    content_revision,
    portable,
    sample_review,
    sample_tools,
)
from . import content_evidence as evidence
from .common import Invalid, canonical, digest, fields, require
from .layout_trials import words

SCOPE = """你负责空间设计。先找用户原话中明确要在某个承载物上使用、看见或取用的具体内容，检查它是否放对位置。points 为现有水平面，touch 是直接接触的零件种类和数量，free 是可组装空区数，reachedGroup 只代表整组正面，均不证明用途。不要把邻桌物件算在空架上。根据原话自主挑一个最影响体验的真实位置近检。只交 {"mode":"inspect","quote":"连续用户原文","content":"要看清的内容或动作成果","support":"points 中的完整路径","reason":"可能的错配及依据"}。若没有这种明确要求，只交 {"mode":"skip","reason":"依据"}，不能仅因某处空闲而加物。若所需载体不存在或必须另改设计，只交 {"mode":"refer","reason":"缺口及所需负责人"}。"""
PICK = """原位置的使用关系需核实。选择一个有助于观察实物与承载接触的位置。sites 为有余量的实际空区，局部宽深高上限为米。只交 {"site":"空区编号字符串","reason":"为何在这里核查"}。若无可用位置或只检查已有物件，site 填 existing。"""
ANGLE = """独立观察这个站位图，选择额外的一个近景来分辨所在表面、上方物件和接触关系，供各稿固定复拍。仅交 {"view":"available 中的一个键","reason":"想看清什么"}。"""
BLIND = """只按两张匿名实物图和实测部件观察。第一张是使用者站位，第二张是同处近景。实际物体位于画面中心附近。parts 序号代表本次检查的各部件，localM 是局部中心与宽深高（米），X右Y向后Z上。分别辨认实物的形态和它与下方表面的关系，说明能否看清和最缺什么。不能用旁边的物体、自己的猜测或数量替代辨认。只交 {"observed":"实际能辨认的物件、形态与接触","unknown":"看不清、易误认的部分"}。"""
ASSESS = """你负责该处实物内容。对照完整 intent 和 confirmedDetail 检查匿名观察与直接接触，focus 只定位一个局部，不能取消其他位置、数量或活动要求。禁止根据名称确认实物。
已有证据充分交 {"mode":"existing","reason":"内容和支承的证据"}。载体不对或须上级改布局交 {"mode":"refer","reason":"缺口和所需负责人"}。
若能在所选位置补一件，交 {"mode":"trial","features":["逐项复制 intent 中的连续原文"],"plans":{"A":"构造一","B":"构造二"},"reason":"观察缺口和其他仍待验的要求"}。features 为1至8项，分列物件、明确点名的部位和形态。两案逐一说明关键件如何接触、从 observerFace 看见什么可区分的轮廓。以不同支承分支、伸出方向或截面解决同一要求，单加底座无效。可复用其他台面完整组合或新造，不删除原件。"""
DESIGN = (
    sample_tools.DESIGN
    + """
本次实现 draft 指定的一案，有 plans 时遵循对应构造。reason 逐项说明 features 对应的件号、实际贴面和从 observerFace 可见的轮廓。坐标始终以承载物正面为准。侧向伸出的构件选实际侧面，多个附件不要重叠堆在同一面中心。对照 other，禁止只增减底座、改名、调色、微移、等比缩放或增减重复部件。也可只交 {"reuse":"sources 中的完整样件编号字符串","reason":"复用理由"} 或 {"stop":"无法完成原因"}。"""
)
REFINE = """逐案对照 features 与 result.blind。visibility 按件号给出各视图实测像素，0 为完全不可见，名称只定位，不能证明辨认。关键形态被遮、缺失或误认时，主动选一份实建稿做一次单因素试改，保留其余行，子件联动。faceChanges 为保持靠位只改贴面的无穿插选项，boundsM 是空区局部 XYZ 最小及最大值，米，尚未复拍。
只交 {"key":"稿号","feature":"features 中的一项","evidence":"该稿 observed 或 unknown 的连续短引文","ref":"该稿 faceChanges 的键","reason":"件号、误认成因和预期可见差异"}。也可将 ref 换成 "part":件号,"row":替换后的完整单行，只改一个尺寸、靠位或贴面参数，或保持包围尺寸切换轮廓。不得换名或调色。已有充分证据或单因素无法改善时交 {"stop":"证据或上交原因"}。"""
DECIDE = """你负责选择要保留的实际方案。对照完整原文、同机位盲辨、支承关系及通行逐项比较 features。若有修订 R，比较 revision.source 原稿与 R 的实测变化和辨认结果。像素增加不代表可辨，无法证实改善则保留更可靠的有效稿，均无法辨认则上交。不得声称多处要求或整室活动已满足。只交 {"choice":"稿号或base","reason":"实际所见、取舍和未满足项"}。保留场景原状选base。"""
CHECK = """你仅复核本次一个位置能否保留。对照完整原话和确认要求，逐项核对物件和特征，features 可能不全。不能因有名字或站位可达判定通过。必须有同一实物的匿名观察支持具体内容，接触和可见性有实测，原站位与邻组无损，符合指定放置位置。无法辨认、依据冲突或物件不对则拒绝。其他位置和活动另验。只交 {"pass":布尔值,"issues":["具体不符理由"]}。"""


def log(run, task, stage, **data):
    run.log(
        "content_trial", version=evidence.VERSION, task=task.id, stage=stage, **data
    )


def safe_error(run, exc):
    run.check()
    if str(exc).startswith(("拒绝", "鉴权", "动作未获授权", "访问被拒")):
        raise exc
    return str(exc)[:240]


EDGE = """承载物正面实测受阻。先看完整 intent 和 confirmedDetail，focus.quote 仅是局部摘录，不得据此否认其他活动要求。侧边仅能独立核查水平面上的物件，不能证明正面可达、就座或实际使用。要求从指定位置观察或无法独立核查时选 refer。仅交 {"side":"available 的一个键或 refer","reason":"引用完整活动，说明观察位置和仍待核实的要求"}。"""


def describe(proof):
    return dict(
        route=proof["route"]["status"],
        observedFrom=proof["route"].get("observedFrom", proof["route"].get("front")),
        frontStatus=proof.get("frontRoute", proof["route"])["status"],
        standM=proof["route"]["standingM"],
        lengthM=proof["route"]["lengthM"],
        neighbors=proof["neighbors"],
        support=proof["support"],
        touch=proof["touch"],
        views={k: [v["supportPx"], v["partPx"]] for k, v in proof["views"].items()},
        parts=proof.get("parts", []),
        blind=proof["blind"],
    )


def record_geometry(run, task, key, built, proof, shots, paths):
    existing = [
        p
        for p in proof["touch"]
        if p.rpartition("/")[0] == proof["support"].rpartition("/")[0]
    ]
    if not paths:
        proof["contactPaths"] = existing
    views, images = evidence.frames(built, proof["support"], shots, paths or existing)
    proof["views"] = views
    if hasattr(run, "capture"):
        run.capture(f"content-{task.id}-{key}", images)
    log(run, task, "measured", key=key, proof=deepcopy(proof))
    if paths:
        require(
            all(v["supportPx"] and sum(v["partPx"]) for v in views.values()),
            "站位或近景未同时看见支承与样件",
        )
    blind = sample_review.read_blind(
        run,
        task,
        BLIND,
        dict(
            parts=proof.get("parts", []),
            pixels=[[v["supportPx"], v["partPx"]] for v in views.values()],
        ),
        list(images.values()),
        "content-" + key,
    )
    proof["blind"] = blind
    log(run, task, "observed", key=key, blind=blind)
    return proof


def assemble(reply, site, front, point, box, sources, *, seen=None):
    parent = point.rpartition("/")[0]
    center = list(site["centerM"][:2])
    if "reuse" in reply:
        fields(reply, "reuse reason")
        words(reply, "reuse reason")
        require(reply["reuse"] in sources, "复用必须选择已有组合")
        model = sources[reply["reuse"]]
        parts, radial = model["parts"], model["roundParts"]
    else:
        fields(reply, "mounts reason")
        words(reply, "reason")
        rows, radial = sample_tools.expand(reply["mounts"])
        state, parts, _ = assembly_draft.inspect(
            rows, dict(limitM=site["limitM"]), assembly.MATERIALS
        )
        if seen is not None:
            # Include rejected drafts. A new label, finish or zero-slack ratio
            # cannot turn the same occupied volumes into a fresh proposal.
            signature = content_mounts.signature(state, rows, radial)
            require(signature not in seen, "重复实物参数，未重新试建")
            seen.add(signature)
        require(
            state["valid"],
            "构件越界或穿插 " + str([state["outside"], state["overlapsM"]])[:160],
        )
        bounds = [b["boundsM"] for b in state["bodies"]]
        dx, dy = assembly_faces.turn(
            portable.WALL[front],
            *[
                (min(b[i] for b in bounds) + max(b[i + 3] for b in bounds)) / 2
                for i in (0, 1)
            ],
        )
        center = [center[0] + dx, center[1] + dy]
    paths = [f"{parent}/portable1/module{i}" for i in range(1, len(parts) + 1)]
    kit = portable.package(
        parts, paths, [portable.anchor(point, front, center, box)], radial
    )
    require(
        all(a <= b + 1e-6 for a, b in zip(kit["sizeM"], site["limitM"])),
        "组合超出承载空区",
    )
    return kit


def structural(kit):
    """Translation, numbering, names and paint never create another design."""
    nodes = []
    for i, row in enumerate(kit["parts"], 1):
        nodes.append(
            (
                0 if not row[1] else 1,
                row[7],
                i in kit["roundParts"],
                *[round(v, 4) for v in (*row[2:7], row[8])],
            )
        )
    return Counter(nodes)


def design_shape(kit, count):
    """Ignore a surplus stack of sole supports below an otherwise identical body."""
    rows = kit["parts"]
    start = 1
    while len(rows) - start + 1 > count:
        if (
            rows[start][1] != start
            or rows[start][7] != "top"
            or any(r[1] == start for r in rows[start + 1 :])
        ):
            break
        start += 1
    tree = {}
    for i in range(len(rows), start - 1, -1):
        row = rows[i - 1]
        token = (row[7], i in kit["roundParts"], tuple(sorted(tree.get(i, []))))
        tree.setdefault(row[1], []).append(token)
    body = rows[start - 1 :]
    size = [
        max(r[j] + r[k] / 2 for r in body) - min(r[j] - r[k] / 2 for r in body)
        for j, k in ((2, 4), (3, 5), (8, 6))
    ]
    return tree[rows[start - 1][1]], [v / max(size) for v in size]


def different(a, b):
    count = min(len(a["parts"]), len(b["parts"]))
    x, y = structural(a), structural(b)
    first, u = design_shape(a, count)
    second, v = design_shape(b, count)
    return bool(x - y and y - x) and (
        first != second or max(abs(i - j) for i, j in zip(u, v)) >= 0.20
    )


def single(previous, edit):
    fields(edit, "key part row reason")
    words(edit, "key reason")
    rows = deepcopy(previous["mounts"])
    n = edit["part"]
    require(type(n) is int and 1 <= n <= len(rows), "单件修改引用越界")
    old = rows[n - 1]
    rows[n - 1] = edit["row"]
    expanded, radial = sample_tools.expand(rows)
    original, old_radial = sample_tools.expand(previous["mounts"])
    require(
        old[0] == edit["row"][0] and old[-1] == edit["row"][-1],
        "单件试改须保留名称和材质",
    )
    # A round diameter controls two XYZ extents but is one authored parameter.
    if radial == old_radial:
        count = sum(a != b for a, b in zip(old, edit["row"]))
    else:
        count = sum(a != b for a, b in zip(expanded[n - 1], original[n - 1]))
    require(
        count + int(radial != old_radial) == 1, "只可改变一个尺寸、贴装参数或等外框轮廓"
    )
    return dict(mounts=rows, reason=edit["reason"])


def source_kits(built, points, boxes, target):
    sources = {}
    for path, info in points.items():
        if path == target or not info["touch"]:
            continue
        for model in portable.clusters(built, path, info["front"], boxes).values():
            sources[str(len(sources) + 1)] = model
            if len(sources) >= 12:
                return sources
    return sources


def materialize(flow, task, key, base, point, proof, shots, kit, reply):
    """Measure a single authored kit against the same base and cameras."""
    from .architecture import realize

    run = flow.run
    trial = portable.realize_source(base[0], kit)
    log(
        run,
        task,
        "built",
        key=key,
        kit=kit,
        baseHash=proof["cellsHash"],
        cellsHash=digest(canonical(trial.cells)),
        changes=components.difference(base[0], trial),
    )
    built = (trial, *realize(trial, flow.builder, run.active))
    require(built[3]["triangles"] <= 2400000, "内容试建超出实例预算")
    result = evidence.measure(
        built, point, kit, edge=proof["route"].get("observedFrom")
    )
    evidence.preserve(proof, result)
    record_geometry(run, task, key, built, result, shots, kit["sourcePaths"])
    return dict(built=built, proof=result, kit=kit, reply=reply, shots=shots)


def attempt(flow, task, base, point, site, shots, proof, scope, points):
    run = flow.run
    front = points[point]["front"]
    boxes = access.geometry(*base[:2])
    sources = source_kits(base, points, boxes, point)
    brief = dict(
        **scope,
        observerFace=content_revision.observer_face(front, proof["route"]),
        baseline=describe(proof),
        limitM=site["limitM"],
        materials=assembly.MATERIALS,
        sources={
            k: dict(paths=m["sourcePaths"], parts=m["parts"], profiles=m["roundParts"])
            for k, m in sources.items()
        },
    )
    judgment = run.ask("E", "propose", ASSESS, brief, task)
    plan = content_revision.plan(judgment, scope)
    words(judgment, "mode reason")
    log(run, task, "diagnosis", reply=judgment, observerFace=brief["observerFace"])
    if judgment["mode"] == "existing":
        require(
            proof["contactPaths"]
            and all(
                v["supportPx"] and sum(v["partPx"]) for v in proof["views"].values()
            ),
            "现有实物未证实接触或被挡",
        )
        actual = describe(proof)
        actual["touch"] = len(proof["contactPaths"])
        verdict = run.ask(
            "F",
            "check",
            CHECK,
            dict(
                intent=scope["intent"],
                confirmedDetail=scope.get("confirmedDetail", ""),
                quote=scope["focus"]["quote"],
                actual=actual,
                scope="只评价既有物件，touch 为接触数，使用位置和近景的像素按接触物顺序排列。",
            ),
        )
        log(run, task, "checked", key="base", verdict=verdict)
        require(
            verdict.get("pass") is True and verdict.get("issues") == [],
            "旧物用途缺证 · " + str(verdict.get("issues"))[:160],
        )
        return
    require(
        judgment["mode"] == "trial" and site.get("available", True),
        "实物需上级处理 · " + judgment["reason"],
    )
    features = plan.get("features", [scope["focus"]["quote"]])
    brief.update(plan, diagnosis=judgment["reason"], features=features)
    trials = {}
    seen = set()

    def build(key, reply, edit=None):
        kit = assemble(reply, site, front, point, boxes[point], sources, seen=seen)
        if edit:
            require(
                all(structural(t["kit"]) != structural(kit) for t in trials.values()),
                "单件实物未变或重复已有稿",
            )
        else:
            require(
                all(different(kit, t["kit"]) for t in trials.values()),
                "与已有方案结构近似，须改变功能件贴面、连接分支或轮廓",
            )
        trial = materialize(flow, task, key, base, point, proof, shots, kit, reply)
        if edit:
            delta = content_revision.compare(trials[edit["key"]], trial, edit)
            trial["revision"] = delta
            log(run, task, "compared", key=key, revision=delta)
        trials[key] = trial

    for key in ("A", "B"):
        request = dict(brief, draft=key, other=[t["reply"] for t in trials.values()])
        guide = DESIGN
        for step in (1, 2):
            reply = run.ask("E", "propose", guide, request, task)
            log(run, task, "proposal", key=key, step=step, reply=reply)
            if "stop" in reply:
                break
            try:
                if step == 2:
                    previous = request["previous"]
                    require(
                        not any(
                            k in reply and reply[k] == previous.get(k)
                            for k in ("mounts", "reuse")
                        ),
                        "原样重交无效稿，未重新试建",
                    )
                if "select" in reply:
                    require("moves" in request, "本稿无实测贴面选项")
                    reply = content_mounts.apply(
                        request["previous"], request["moves"], reply
                    )
                    log(run, task, "reattached", key=key, reply=reply)
                build(key, reply)
                break
            except Invalid as exc:
                reason = safe_error(run, exc)
                log(run, task, "invalid", key=key, step=step, reason=reason)
                if step == 2:
                    break
                request = dict(request, previous=reply, error=reason)
                moves = content_mounts.options(reply, site["limitM"])
                if moves:
                    request["moves"] = moves
                    guide += "\n" + content_mounts.REPAIR
    require(trials, "未获得可观察的内容草稿")
    if len(trials) < 2:
        run.warnings.append("内容试建仅有一份可观察方案，与原稿对照")
    adjustable = {
        k: content_revision.review(
            v["reply"], describe(v["proof"]), site["limitM"], exclude=seen
        )
        for k, v in trials.items()
        if "mounts" in v["reply"]
    }
    if adjustable:
        try:
            log(
                run,
                task,
                "review",
                protocol=content_revision.VERSION,
                features=features,
                drafts={
                    k: dict(visibility=v["visibility"], faceChanges=v["faceChanges"])
                    for k, v in adjustable.items()
                },
            )
            edit = run.ask(
                "E",
                "propose",
                REFINE
                + "\n"
                + "长方体每行"
                + sample_tools.DESIGN.partition("长方体每行")[2],
                dict(
                    **scope,
                    features=features,
                    observerFace=brief["observerFace"],
                    drafts=adjustable,
                    materials=assembly.MATERIALS,
                    limitM=site["limitM"],
                ),
                task,
            )
            log(run, task, "refine", reply=edit)
            if "stop" not in edit:
                key = edit.get("key")
                require(isinstance(key, str) and key in adjustable, "只可修订实建稿")
                change = content_revision.resolve(
                    edit, adjustable[key], features, legacy=not plan
                )
                revised = single(trials[key]["reply"], change)
                build("R", revised, change)
        except Invalid as exc:
            log(run, task, "invalid", key="R", reason=safe_error(run, exc))
    options = {k: describe(v["proof"]) for k, v in trials.items()}
    data = dict(**scope, features=features, baseline=describe(proof), trials=options)
    if "R" in trials:
        data["revision"] = trials["R"]["revision"]
    pick = run.ask("D", "propose", DECIDE, data)
    fields(pick, "choice reason")
    words(pick, "choice reason")
    log(run, task, "decision", pick=pick)
    require(pick["choice"] in trials, "未保留内容改稿 · " + pick["reason"])
    chosen = trials[pick["choice"]]
    verdict = run.ask(
        "F",
        "check",
        CHECK,
        dict(
            **scope,
            features=features,
            baseline=data["baseline"],
            actual=options[pick["choice"]],
        ),
    )
    log(run, task, "checked", key=pick["choice"], verdict=verdict)
    require(
        verdict.get("pass") is True and verdict.get("issues") == [],
        "内容复核未通过 · " + str(verdict.get("issues"))[:160],
    )
    return chosen


def rehearse(flow, task, text, detail, floors, compile_rooms, audit):
    from .architecture import realize

    run = flow.run
    focus = None
    try:
        c = compile_rooms(deepcopy(floors))
        points = evidence.inventory(c)
        log(run, task, "survey", points=points, cellsHash=digest(canonical(c.cells)))
        if not points:
            log(run, task, "skip", reason="无可核实的水平面")
            return
        context = dict(intent=text, confirmedDetail=detail, points=points)
        require(len(canonical(context)) < 22000, "使用位置清单超限，待复核")
        focus = run.ask("D", "propose", SCOPE, context)
        log(run, task, "focus", choice=focus)
        if focus.get("mode") in ("skip", "refer"):
            fields(focus, "mode reason")
            words(focus, "reason")
            require(focus["mode"] == "skip", "需上级复核承载关系 · " + focus["reason"])
            return
        fields(focus, "mode quote content support reason")
        words(focus, "quote content support reason")
        point = focus["support"]
        require(
            focus["mode"] == "inspect" and focus["quote"] in text and point in points,
            "核查须引用用户原话及实有承载面",
        )
        audit["handoff"] = dict(
            group=point.rpartition("/")[0],
            question=focus["content"] + " · " + focus["reason"],
            scope="只核查一个位置的物件，完整活动、数量和其他位置仍须独立核实。",
            intent=text,
            confirmedDetail=detail,
        )
        base = (c, *realize(c, flow.builder, run.active))
        boxes = access.geometry(*base[:2])
        trace = evidence.route(c, boxes, point)
        audit["handoff"]["frontStatus"] = trace["status"]
        log(run, task, "route", support=point, route=trace, assetHash=base[1].id)
        edge = None
        if trace["status"] != "reached":
            sides = evidence.edge_routes(c, boxes, point)
            options = {k: v for k, v in sides.items() if v["status"] == "reached"}
            log(run, task, "edges", support=point, measurements=sides)
            require(options, "所选实物无可达观察站位，交布局复核")
            answer = run.ask(
                "D",
                "propose",
                EDGE,
                dict(
                    intent=text,
                    confirmedDetail=detail,
                    focus=focus,
                    front=trace,
                    available=options,
                ),
            )
            log(run, task, "edge_choice", choice=answer)
            fields(answer, "side reason")
            words(answer, "side reason")
            edge = answer["side"]
            require(edge in options, "原正面受阻，未选择侧面观察 · " + answer["reason"])
            audit["handoff"]["observedFrom"] = edge
            trace = options[edge]
            run.warnings.append("仅从其他侧边复核内容，正面仍待核实 · " + point)
        proof = evidence.measure(base, point, edge=edge)
        front = points[point]["front"]
        sites = portable.rects(boxes, point, front)
        scope = dict(intent=text, confirmedDetail=detail, focus=focus)
        pick = run.ask(
            "E",
            "propose",
            PICK,
            dict(**scope, sites=sites, actualTouch=proof["touch"], boxM=boxes[point]),
            task,
        )
        log(run, task, "site", sites=sites, pick=pick)
        fields(pick, "site reason")
        words(pick, "site reason")
        if pick["site"] == "existing":
            x, y, _, a, b, z = boxes[point]
            site = dict(
                centerM=[(x + a) / 2, (y + b) / 2, z],
                limitM=[min(0.75, a - x), min(0.45, b - y), 0.37],
                available=False,
            )
        else:
            require(pick["site"] in sites, "选择的承载空区不存在")
            site = sites[pick["site"]]
        shots = evidence.cameras(boxes, edge or front, site, trace)
        frames, images = evidence.frames(
            base, point, dict(station=shots["station"]), []
        )
        if hasattr(run, "capture"):
            run.capture(f"content-{task.id}-aim", images)
        available = [k for k in shots if k != "station"]
        require(available, "无可用近景")
        angle = run.ask(
            "Q",
            "assess",
            ANGLE,
            dict(available=available),
            images=list(images.values()),
        )
        fields(angle, "view reason")
        words(angle, "view reason")
        require(angle["view"] in available, "未选择实有近景")
        shots = {k: shots[k] for k in ["station", angle["view"]]}
        log(run, task, "cameras", shots=shots, choice=angle, baseView=frames)
        record_geometry(run, task, "base", base, proof, shots, [])
        chosen = attempt(flow, task, base, point, site, shots, proof, scope, points)
        if chosen:
            log(
                run,
                task,
                "checkpoint",
                assetHash=chosen["built"][1].id,
                proof=chosen["proof"],
                kit=chosen["kit"],
            )
            audit["handoff"]["question"] = (
                "仅保留此处物件，按完整原话复核活动及其余位置。"
            )
        return chosen
    except Invalid as exc:
        reason = safe_error(run, exc)
        if "handoff" in audit:
            audit["handoff"]["question"] += " · 未保留改稿，交上级复核：" + reason
            log(run, task, "referred", handoff=audit["handoff"])
        log(run, task, "declined", reason=reason)
        run.warnings.append("承载面与内容待核实 · " + reason[:150])


def protect(run, task, state, proposed):
    if proposed[1].id == state["built"][1].id:
        return
    proof = evidence.guard(state, proposed)
    log(run, task, "protected", proof=proof)
