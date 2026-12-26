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
ASSESS = """你负责该处实物内容。独立观察和直接接触清单能否支持原话？只交 {"mode":"existing或trial或refer","reason":"内容、支承关系和缺口的证据"}。已有证据充分则 existing。若缺口能在所选位置以一个小件解决，trial 申请试建两种真实解法。可复用其他台面的完整现有组合或新造，不删除原件。若所选载体不对、超出单个位置能力或需要改变上级布局才能成立，refer 并说明需要谁解决。禁止根据名称确认实物。"""
DESIGN = (
    sample_tools.DESIGN
    + """
本次仅在所选承托面上设计一件符合原话的实物。另可只交 {"reuse":"sources 中的完整样件编号字符串","reason":"复用理由"} 或 {"stop":"无法完成原因"}。两份方案要以不同支承方式、零件连接组织或轮廓回应同一活动。若已有另一方案，不得只对其改名、调色、微移、等比缩放或增减重复部件。"""
)
REFINE = """你负责复查。对照匿名观察指出哪一个部件造成具体误认或遮挡。可选一份新造稿只改一件的尺寸、轮廓或贴装方式，验证一项假设。提交 {"key":"稿号","part":从1起的编号,"row":替换后的完整单行,"reason":"依据观察提出可验证差异"}。只可替换一个实物部件，保留其他行，子件联动。若无必要或无法单因素改善，交 {"stop":"理由"}。"""
DECIDE = """你负责选择要保留的实际方案。依据同一站位盲辨、原话、支承关系及实际通行，比较各案和原状。仅选能够辨认且有独立净改善的一处。不得声称多处要求或整室活动已满足。只交 {"choice":"稿号或base","reason":"实际所见、取舍和未满足项"}。保留原案选base。"""
CHECK = """你仅复核本次一个位置能否保留。原话为约束，不能因物件有名字或站位可达判定通过。必须有同一实物的匿名观察支持具体内容，接触和可见性有实测，原站位与邻组无损，符合指定放置位置。无法辨认、依据冲突或物件不对则拒绝。其他位置另验。只交 {"pass":布尔值,"issues":["具体不符理由"]}。"""


def log(run, task, stage, **data):
    run.log(
        "content_trial", version=evidence.VERSION, task=task.id, stage=stage, **data
    )


def safe_error(run, exc):
    run.check()
    if str(exc).startswith(("拒绝", "鉴权", "动作未获授权", "访问被拒")):
        raise exc
    return str(exc)[:240]


EDGE = """承载物正面实测受阻。其余三侧只测同一水平面旁的站立位置。根据原话决定是否可以在一处实测可达的侧边独立核查内容。原话或确认要求正面、必须坐下、该侧不符合实际活动或证据不足时选 refer。仅交 {"side":"available 的一个键或 refer","reason":"引用活动解释观察位置与局限"}。侧边观察不修复正面，不代表使用已完成。"""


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


def assemble(reply, site, front, point, box, sources):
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


def different(a, b):
    x, y = structural(a), structural(b)

    def connections(kit):
        tree = {}
        for i, row in reversed(list(enumerate(kit["parts"], 1))):
            token = (row[7], i in kit["roundParts"], tuple(sorted(tree.get(i, []))))
            tree.setdefault(row[1], []).append(token)
        return tree[0]

    def proportions(kit):
        size = kit["sizeM"]
        return [v / max(size) for v in size]

    return bool(x - y and y - x) and (
        connections(a) != connections(b)
        or max(abs(u - v) for u, v in zip(proportions(a), proportions(b))) >= 0.20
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
        baseline=describe(proof),
        limitM=site["limitM"],
        materials=assembly.MATERIALS,
        sources={
            k: dict(paths=m["sourcePaths"], parts=m["parts"], profiles=m["roundParts"])
            for k, m in sources.items()
        },
    )
    judgment = run.ask("E", "propose", ASSESS, brief, task)
    fields(judgment, "mode reason")
    words(judgment, "mode reason")
    log(run, task, "diagnosis", reply=judgment)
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
    brief["diagnosis"] = judgment["reason"]
    trials = {}

    def build(key, reply, changed=None):
        kit = assemble(reply, site, front, point, boxes[point], sources)
        if changed:
            old = trials[changed]["kit"]
            require(structural(old) != structural(kit), "单件实物未变")
        else:
            require(
                all(different(kit, t["kit"]) for t in trials.values()),
                "与已有方案结构近似",
            )
        trials[key] = materialize(
            flow, task, key, base, point, proof, shots, kit, reply
        )

    for key in ("A", "B"):
        request = dict(brief, other=[t["reply"] for t in trials.values()])
        guide = DESIGN
        for step in (1, 2):
            reply = run.ask("E", "propose", guide, request, task)
            log(run, task, "proposal", key=key, step=step, reply=reply)
            if "stop" in reply:
                break
            try:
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
        k: dict(design=v["reply"], result=describe(v["proof"]))
        for k, v in trials.items()
        if "mounts" in v["reply"]
    }
    if adjustable:
        try:
            edit = run.ask(
                "E",
                "propose",
                REFINE
                + "\n"
                + "只改一个尺寸、一个靠位或贴面参数，或在保持包围尺寸时切换轮廓。长方体每行"
                + sample_tools.DESIGN.partition("长方体每行")[2],
                dict(
                    **scope,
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
                revised = single(trials[key]["reply"], edit)
                build("R", revised, key)
        except Invalid as exc:
            log(run, task, "invalid", key="R", reason=safe_error(run, exc))
    options = {k: describe(v["proof"]) for k, v in trials.items()}
    data = dict(**scope, baseline=describe(proof), trials=options)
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
        dict(**scope, baseline=data["baseline"], actual=options[pick["choice"]]),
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
            scope="设计复核建议，核对内容及实际承载关系，不添加用户要求。",
        )
        base = (c, *realize(c, flow.builder, run.active))
        boxes = access.geometry(*base[:2])
        trace = evidence.route(c, boxes, point)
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
                "已核实一个位置，仍需按原话核对其他位置及完整活动。"
            )
        return chosen
    except Invalid as exc:
        reason = safe_error(run, exc)
        log(run, task, "declined", reason=reason)
        run.warnings.append("承载面与内容待核实 · " + reason[:150])


def protect(run, task, state, proposed):
    if proposed[1].id == state["built"][1].id:
        return
    proof = evidence.guard(state, proposed)
    log(run, task, "protected", proof=proof)
