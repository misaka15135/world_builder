"""FixtureReview-1. Inspect existing packed objects before editing. ENU metres."""

from collections import Counter

import numpy as np

from . import access, activity, assembly, handoff_support, sight
from .common import Invalid, canonical, fields, require, uid

VERSION = "FixtureReview-1"
SIDES = {"north": (0, 1), "south": (0, -1), "east": (1, 0), "west": (-1, 0)}
SCOPE = """只核实用户指定的观察起点。只交 {"mode":"local","quote":"原话连续片段","reason":"从哪里观察或操作"}。entry 仅适用于明确要求从入口、门外或进门时看见目标。walk 为明确要求走到目标。local 为在室内使用或观看某物、只要求物件存在、入口方位。不要把室内观看推断为从门口看见。两者都要求时填 entry 并引用涵盖二者的原句。"""
PICK = """你是实物检查员，依据原话指出一个待验证物件。找最可能已经满足或被误认的那一组，优先用户点名的实物。只交 {"path":"从 groups 复制路径","tool":"pair","side":"front","quote":"有关实物的用户原文连续片段","features":"必须辨认的结构及使用面","observer":"实际使用位置与朝向"}。pair 观察正面和斜侧，face 只看一个方向，geometry 只看几何。side 可填 front（实建朝向）或 north/south/east/west 指观察者所在一侧。核实照明、周围摆设和物件本身的区别。给出 bound 时只核实该实物，不要改换活动。补证时照抄 previous.choice.quote，若 bound 为空可查同室其他组。"""
BLIND = """现场未提供名称、需求或用途。只看匿名实物，识别最可能的物件和可操作的具体结构。parts 每行是编号、包围盒最小XYZ、最大XYZ、材料。X东Y北Z上，米，Z相对楼面。列举能辨认的部件数量、形状和疑点，不能从邻物推断。只交 {"observed":"实物形状与最可能用途，限200字","unknown":"无法辨认的属性，限120字"}。"""
AUDIT = """对照用户原话和匿名辨认，核实这一组自身具备哪些必要结构。每行首数是零件编号。只交 {"status":"match","core":[编号],"surface":编号,"reason":"可量依据或缺失条件"}。match 必须能把原话需要的特征与真实构件逐一对应，surface 是使用者直接操作或观察的面，core 只列关键件，首项是用户要看到或使用的主要部位，不能拿主体底座或外壳代替。若当前组明确不符且同室其他组也无此物，填 missing。仅遮挡、可能另有匹配物、用途证据矛盾或无法确定时填 uncertain。后两种情况可交空 core、surface 为 0。禁止从文案或组名假设功能。支架和台面不证明其上物件。通行与入口可见性另测。"""
CHOOSE = """你是建造代理。根据旧实物和用户原话，决定保留、补证或增补。只交 {"mode":"use","source":"","reason":"依据实物比较说明"}。use 仅在 match 时沿用已建物，通行和视线按原条件继续检查。inspect 可交 Q 再测一次其他视角或同室其他实物。add 仅在明确 missing 且有真实空位时试装缺失物，禁止重复添置已有功能或把原有遮挡当作缺件。use 的 source 只填刚核实的 path，add 如复用其他已确认的项目组才填 reusable 编号。其余 source 留空。无证据时 defer，保留未证实。不要自拟新的硬要求。"""
CHECK = """独立核对用户原话中本项实物与使用面，判断此组是否足以沿用，严禁从路径、命名、活动或辅助物推断实体。仅核对实物资格，通行和视线另行测量。只交 pass 布尔和 issues 字符串数组。"""
REBIND = """按用户要求与匿名识别指定新增实物的主要构件。仅交 {"core":[构件编号],"surface":编号,"reason":"活动与证据","status":"match"}。编号对应 localM 从1开始。core 首项必须是活动主体，surface 必须是直接操作、使用或观察的零件，不能用基座替代。不能实证则 status 为 uncertain，core 空且 surface 为 0。"""


def log(run, task, event, **data):
    run.log("fixture_" + event, task=task.id, version=VERSION, **data)


def scope(run, task, text, spec):
    if not spec or spec.get("accessOnly") or spec.get("journey", {}).get("via"):
        return spec
    answer = run.ask("Q", "assess", SCOPE, dict(intent=text, requirement=spec["hard"]))
    fields(answer, "mode quote reason")
    require(
        answer["mode"] in ("local", "entry", "walk")
        and activity.short(answer["reason"])
        and activity.short(answer["quote"])
        and answer["quote"] in text,
        "观察起点未绑定原文",
    )
    log(run, task, "scope", original=spec["hard"], result=answer)
    if answer["mode"] == "local":
        return None
    return dict(spec, accessOnly=True) if answer["mode"] == "walk" else spec


def measure(built, room, selection):
    """No item labels enter the anonymous payload. Pixel counts use the complete scene."""
    c, asset, slots = built[:3]
    path = selection["path"]
    require(any(g["path"] == path for g in room["groups"]), "取证对象不在目标房间")
    front = access.fronts(c).get(path)
    side = front if selection["side"] == "front" else selection["side"]
    tool = selection["tool"]
    require(
        tool in ("pair", "face", "geometry")
        and (tool == "geometry" or side in tuple(SIDES)),
        "无此观察方向或工具",
    )
    bounds = access.geometry(c, asset)
    ids = c.index.members(path)
    require(0 < len(ids) <= 120, "旧组实物数量超出单次取证预算")
    paths = [c.index.paths[i] for i in ids]
    boxes = np.array([bounds[p] for p in paths])
    low, high = boxes[:, :3].min(0), boxes[:, 3:].max(0)
    center = (low + high) / 2
    origin = np.array([*center[:2], 0.16])
    relative = np.round(boxes - np.tile(origin, 2), 5).tolist()
    parts = [[n, *b, c.cells[i][2]] for n, (i, b) in enumerate(zip(ids, relative), 1)]
    views = {}
    frames = {}
    if tool != "geometry":
        pieces = sight.partition(c, asset, slots, path)
        dx, dy = SIDES[side]
        w, d, h = high - low
        width = abs(dy) * w + abs(dx) * d
        depth = abs(dx) * w + abs(dy) * d
        a, b, u, v = room["boundsM"]
        for name, offset in [("face", 0), ("oblique", 0.7)][
            : 2 if tool == "pair" else 1
        ]:
            dist = depth / 2 + max(0.95, width * 0.68, h * 0.94)
            eye = [
                float(center[0] + dist * (dx - offset * dy)),
                float(center[1] + dist * (dy + offset * dx)),
                1.51,
            ]
            eye[0] = round(min(u - 0.15, max(a + 0.15, eye[0])), 5)
            eye[1] = round(min(v - 0.15, max(b + 0.15, eye[1])), 5)
            if (eye[0] - center[0]) * dx + (
                eye[1] - center[1]
            ) * dy <= depth / 2 + 0.06 or any(
                all(box[j] < eye[j] < box[j + 3] for j in range(3))
                for box in bounds.values()
            ):
                views[name] = dict(eyeM=eye, unavailable=True)
                continue
            pose = (eye, center.round(6).tolist(), 94)
            view, frames[name] = sight.measure(pieces, path, pose)
            views[name] = dict(cameraMdeg=pose, **view)
    return dict(
        assetHash=asset.id,
        path=path,
        front=front,
        side=side,
        tool=tool,
        paths=paths,
        parts=parts,
        views=views,
        widthPx=sight.WIDTH,
        units="m",
        axes="ENU",
    ), frames


def bind(answer, paths):
    fields(answer, "status core surface reason")
    status, core, surface = answer["status"], answer["core"], answer["surface"]
    require(
        status in ("match", "missing", "uncertain")
        and activity.short(answer["reason"]),
        "无效的实物判定",
    )
    require(
        isinstance(core, list)
        and all(type(i) is int and 1 <= i <= len(paths) for i in core)
        and len(set(core)) == len(core)
        and type(surface) is int
        and 0 <= surface <= len(paths),
        "实物证据编号无效",
    )
    if status != "match":
        return dict(status=status, reason=answer["reason"])
    require(core and surface, "实物判定未引用关键构件和使用面")
    return dict(
        status=status,
        reason=answer["reason"],
        corePaths=[paths[i - 1] for i in core],
        primaryPaths=[paths[core[0] - 1]],
        surfacePaths=[paths[surface - 1]],
    )


def sample_features(built, evidence, verdict):
    """Recompute named leaf coverage at the chosen poses, never credit adjacent parts."""
    if verdict["status"] != "match" or evidence["tool"] == "geometry":
        return verdict
    path = evidence["path"]
    masks = activity.masks(dict(physical=verdict))
    pieces = sight.partition(*built[:3], path, core=masks)
    samples = {}
    for name, view in evidence["views"].items():
        if "cameraMdeg" in view:
            sample, _ = sight.measure(pieces, path, view["cameraMdeg"])
            samples[name] = {k: sample[k] for k in ("primaryPx", "surfacePx", "corePx")}
    if not any(v["primaryPx"] and v["surfacePx"] for v in samples.values()):
        return dict(
            status="uncertain",
            reason="所选近景未同时取到主体和使用面，不能以邻件代替",
            attempted=verdict,
            samples=samples,
        )
    return dict(verdict, samples=samples)


REPROBE = """从 nextProbes 选一项新的取证操作。每行依次为选项编号、实建组路径、工具、观察者所在方位。pair 为正对与斜侧，geometry 仅量几何。沿用原引句和必需特征。只交 {"option":选项编号,"observer":"使用者与观察理由"}。没有有用的新证据可选 0。"""


def probe_options(groups, fronts, bound, previous):
    """Offer different physical observation sides, accounting for front aliases."""
    choices = []
    for group in groups:
        path = group["path"]
        if bound and path != bound:
            continue
        same = path == previous["path"]
        old = fronts.get(path) if previous["side"] == "front" else previous["side"]
        for side in SIDES:
            if same and side == old and previous["tool"] == "pair":
                continue
            choices.append([len(choices) + 1, path, "pair", side])
        if not same:
            choices.append([len(choices) + 1, path, "geometry", "front"])
    return choices


def inspect(run, task, built, room, intent, goal, bound="", previous=None):
    catalog = activity.physical(*built[:2], [room])
    groups = activity.inventory(catalog, [room])[0]["groups"]
    require(groups, "没有可供近检的既有组")
    request = dict(
        intent=intent, goal=goal, groups=groups, bound=bound, previous=previous
    )
    if previous and getattr(run.model, "fixture_review", False):
        options = probe_options(
            groups, access.fronts(built[0]), bound, previous["choice"]
        )
        reply = run.ask("Q", "assess", REPROBE, dict(request, nextProbes=options))
        log(run, task, "probe_options", options=options, reply=reply)
        fields(reply, "option observer")
        n = reply["option"]
        require(type(n) is int and 1 <= n <= len(options), "未选择不同的取证操作")
        _, path, tool, side = options[n - 1]
        choice = dict(
            previous["choice"],
            path=path,
            tool=tool,
            side=side,
            observer=reply["observer"],
        )
    else:
        choice = run.ask("Q", "assess", PICK, request)
    fields(choice, "path tool side quote features observer")
    require(
        all(activity.short(x) for x in choice.values())
        and choice["quote"] in intent
        and (not bound or choice["path"] == bound),
        "近检必须绑定用户原文与指定组",
    )
    if previous:
        require(choice["quote"] == previous["choice"]["quote"], "补证更改了核查原话")
        require(
            any(choice[k] != previous["choice"][k] for k in ("path", "side", "tool")),
            "补证不得重复同一调用",
        )
    log(run, task, "request", room=room["id"], choice=choice)
    evidence, frames = measure(built, room, choice)
    if hasattr(run, "capture") and frames:
        run.capture(f"fixture-{task.id}-{2 if previous else 1}", frames)
    images = (
        list(frames.values())
        if frames and getattr(run.model, "vision", False)
        else None
    )
    log(run, task, "measured", **evidence)
    require(
        not getattr(run, "approved_changes", None),
        "已有确认修改会向匿名检查注入上下文，保留待核",
    )
    packet = dict(parts=evidence["parts"], side=evidence["side"])
    guide = BLIND
    probe = relation = None
    if images and getattr(run.model, "fixture_review", False):
        from . import vision_relations

        views = {name: evidence["views"][name] for name in frames}
        probe = vision_relations.Survey(
            built,
            choice["path"],
            views,
            frames,
            asset_hash=evidence["assetHash"],
            paths=evidence["paths"],
        )
        packet["relations"] = probe.packet()
        guide += vision_relations.GUIDE + vision_relations.QUERY
    response = run.ask(
        "Q", "assess", guide + " parts 是输入实测表，不得回传。", packet, images=images
    )
    require(isinstance(response, dict), "匿名回执格式无效")
    blind = dict(response)
    # Some providers echo the input table. It is never used as evidence.
    if "parts" in blind:
        blind.pop("parts")
        log(run, task, "ignored_input", field="parts")
    if probe is not None and "pair" in blind:
        pair = blind.pop("pair")
        try:
            relation = probe.resolve(built, choice["path"], pair)
        except Invalid as exc:
            # A malformed optional query cannot invalidate an otherwise good observation.
            # A stale ticket or changed mesh still invalidates the whole receipt.
            require(
                probe.ticket
                == vision_relations._source(built, choice["path"], views, frames)
                and probe.paths
                == [
                    built[0].index.paths[i]
                    for i in built[0].index.members(choice["path"])
                ]
                and (
                    not isinstance(pair, dict)
                    or "ticket" not in pair
                    or pair["ticket"] == probe.ticket
                ),
                "匿名关系凭证已过期",
            )
            relation = dict(
                version=vision_relations.VERSION,
                status="unverified",
                reason=str(exc)[:160],
            )
        log(
            run,
            task,
            "relation",
            path=choice["path"],
            assetHash=evidence["assetHash"],
            request=pair,
            result=relation,
        )
    fields(blind, "observed unknown")
    require(all(activity.short(v) for v in blind.values()), "旧组盲辨无效")
    log(
        run,
        task,
        "blind",
        path=choice["path"],
        result=blind,
        imageCount=len(images or []),
    )
    data = dict(
        request,
        choice=choice,
        blind=blind,
        parts=evidence["parts"],
        views=evidence["views"],
    )
    if relation is not None:
        data["relation"] = relation
    assessment = run.ask("Q", "assess", AUDIT, data, images=images)
    verdict = sample_features(built, evidence, bind(assessment, evidence["paths"]))
    if relation and (
        relation.get("status") == "unverified"
        or relation.get("point", {}).get("matched") is False
    ):
        verdict = dict(
            status="uncertain",
            reason="匿名关系查询未核实或点位未命中，保留盲辨与原疑点",
            attempted=verdict,
        )
    if (
        previous
        and previous["verdict"]["status"] == "match"
        and verdict["status"] == "missing"
    ):
        verdict = dict(status="uncertain", reason="补证与已核实实物相互矛盾，不可新增")
    proof = dict(
        choice=choice,
        blind=blind,
        verdict=verdict,
        assetHash=evidence["assetHash"],
        views=evidence["views"],
        parts=evidence["parts"],
        paths=evidence["paths"],
    )
    if relation is not None:
        proof["relation"] = relation
    log(run, task, "audit", path=choice["path"], result=verdict)
    return proof


def compact(proof):
    return {
        k: proof[k]
        for k in ("choice", "blind", "verdict", "assetHash", "relation")
        if k in proof
    }


def checked_focus(built, room_key, path, verdict, spec, tool="scan"):
    rooms = sight.inventory(built[0])
    room = next(r for r in rooms if r["id"] == room_key)
    catalog = activity.physical(*built[:2], [room])
    require(verdict["status"] == "match", "未证实活动，不能绑定")
    selection = dict(
        exact=True,
        path=path,
        room=room_key,
        tool=tool,
        reason=verdict["reason"],
        **{k: verdict[k] for k in ("corePaths", "primaryPaths", "surfacePaths")},
    )
    physical = activity.exact(room, catalog, selection)
    return dict(
        spec, selection=selection, physical=physical, qualification=verdict["reason"]
    )


def disposition(reply):
    """Keep the model envelope's action separate from E's business decision."""
    fields(reply, "mode source reason")
    return dict(action=reply["mode"], source=reply["source"], reason=reply["reason"])


def action(reply, status, sites, catalog, path):
    fields(reply, "action source reason")
    mode = reply["action"]
    require(
        mode in ("use", "inspect", "add", "defer") and activity.short(reply["reason"]),
        "处置选择无效",
    )
    require(
        reply["source"] == ""
        or (mode == "use" and path and reply["source"] == path)
        or (mode == "add" and any(k["id"] == reply["source"] for k in catalog)),
        "不允许的复用来源",
    )
    if mode == "add":
        require(status == "missing" and sites, "仅在已核实缺件并有可用空间时增补")
    if mode == "use":
        require(status == "match", "当前实物缺证，不能作为活动依据")
    return mode


def review(
    flow, parent, owner, ctx, initial, summary, *, spec=None, bound="", tool="scan"
):
    """Return either a final outcome or a qualified, unchanged target for movement."""

    run = flow.run
    key = summary["query"]["target"]
    room = next(r for r in ctx["rooms"] if r["id"] == key)
    actual = next(r for r in initial[0].subdivision["level1"] if r["id"] == key)
    sites = assembly.sites(initial[0], actual)
    value = getattr(getattr(flow, "project", None), "value", None)
    catalog = assembly.reusable(value, sites)
    prior = next(r for r in summary["assessment"]["checks"] if r["id"] == key)
    goal = dict(quote=summary["query"]["quote"], activity=prior["activity"])
    question = ctx.get("layoutQuestion")
    if question and (
        question.get("room") == key
        or question.get("group", "").rpartition("/")[0] == key
        or question.get("support")
    ):
        goal["layoutQuestion"] = question
    support = ctx.get("supportQuestion")
    if support:
        goal["supportQuestion"] = support
    rooms = [room] if spec else ctx["rooms"]

    def pending(why):
        checked = assembly.update_review(summary, rooms, prior, "uncertain", why)
        return initial, checked, None

    if parent.depth >= 6 or len(run.tasks) >= 96:
        return pending("未获现场复核任务预算")
    task = run.part(parent, owner, "assemblyRevision", "首层 · 实物取证与处置")
    chosen = initial
    proof = None
    try:
        for step in (1, 2):
            proof = inspect(
                run,
                task,
                initial,
                room,
                ctx["intent"],
                goal,
                bound if not proof or proof["verdict"]["status"] == "match" else "",
                compact(proof) if proof else None,
            )
            summary = dict(summary, existing=compact(proof))
            guard = handoff_support.fixture_guard(
                run, task, initial, ctx["intent"], support, proof
            )
            bound_surface = guard["protected"]
            request = dict(
                intent=ctx["intent"],
                room=room,
                goal=goal,
                existing=proof,
                sites=[] if bound_surface else sites,
                reusable=[] if bound_surface else catalog,
                step=step,
            )
            require(len(canonical(request)) < 30000, "实物处置上下文超限")
            guide = CHOOSE
            if proof["verdict"]["status"] == "uncertain":
                guide += " 本轮最终判定为 uncertain。attempted 只是未核实的猜测，禁止 use 和 add。"
                guide += (
                    " 仅能 inspect 补充其他角度或 defer 保留疑点。"
                    if step == 1
                    else " 已达复核上限，只能 defer。"
                )
            if bound_surface:
                guide += " 原要求指定承载面。当前增补仅能落地，不能代替该位置。缺件请 defer 交还内容负责人。"
            decision = disposition(run.ask("E", "propose", guide, request, task))
            log(
                run,
                task,
                "choice",
                step=step,
                decision=decision,
                path=proof["choice"]["path"],
            )
            verdict = proof["verdict"]
            if (
                bound_surface
                and isinstance(decision, dict)
                and (
                    decision.get("action") in ("add", "defer")
                    or decision.get("action") == "use"
                    and not guard["mayUse"]
                )
            ):
                fields(decision, "action source reason")
                require(activity.short(decision["reason"]), "处置理由无效")
                log(
                    run,
                    task,
                    "return_support",
                    owner="content",
                    source=initial[1].id,
                    support=support,
                    decision=decision,
                )
                return pending("指定承载面待内容负责人复核 · " + support["quote"])
            mode = action(
                decision,
                verdict["status"],
                request["sites"],
                request["reusable"],
                proof["choice"]["path"],
            )
            if mode != "inspect":
                break
        if mode in ("inspect", "defer"):
            return pending("实物证据不足 · " + decision["reason"])
        choice = proof["choice"]
        if mode == "use":
            check = run.ask(
                "F",
                "check",
                CHECK,
                dict(intent=ctx["intent"], goal=goal, existing=proof),
            )
            fields(check, "pass issues")
            log(run, task, "existing_check", verdict=check, path=choice["path"])
            if check["pass"] is not True or check["issues"] != []:
                return pending("F 未确认旧物资格 · " + str(check["issues"])[:180])
            if spec:
                current = checked_focus(
                    initial, key, choice["path"], verdict, spec, tool
                )
                current.update(existing=compact(proof))
                return initial, summary, current
            updated = assembly.update_review(
                summary, rooms, prior, "supported", verdict["reason"]
            )
            return initial, updated, None
        # A proposal cannot inherit a prior positive room judgement when the
        # actual user-facing feature is missing.
        gap = dict(
            prior,
            quote=choice["quote"],
            reason=verdict["reason"][:290],
            status="uncertain",
        )
        summary = assembly.update_review(
            summary, rooms, gap, "uncertain", gap["reason"]
        )
        local_ctx = dict(ctx, rooms=rooms)
        chosen, updated = assembly.attempt(
            flow,
            task,
            local_ctx,
            initial,
            summary,
            sites,
            gap,
            catalog=catalog,
            source=decision["source"],
            inspection=dict(proof=proof, spec=spec, tool=tool),
        )
        return chosen, updated, None
    except Invalid as exc:
        run.check()
        if str(exc).startswith(("拒绝", "动作未获授权", "鉴权", "访问被拒")):
            raise
        log(run, task, "incomplete", reason=str(exc)[:240], retainedHash=initial[1].id)
        return pending("旧物检查未完成 · " + str(exc)[:200])
    finally:
        if run.active():
            run.deliver(
                task, task.brief(), {next(iter(task.scope)): chosen[1].id}, uid()
            )


def targeted(flow, task, owner, ctx, initial, spec, request, focus):
    """The activity scope is one room. Other rooms must not gain implied passes."""
    from .floor_review import activities

    key = focus["physical"]["room"] if request else focus["room"]
    check = dict(
        id=key,
        status="uncertain",
        activity=spec["design"]["activity"][:300],
        reason=(request["reason"] if request else focus["reason"])[:300],
    )
    summary = dict(
        query=dict(
            tool="unbound", target=key, quote=spec["hard"], reason=check["reason"]
        ),
        assessment=activities(dict(checks=[check]), [dict(id=key)]),
        floorParts=[
            dict(
                id=key,
                parts=dict(
                    Counter(initial[0].cells[i][1] for i in initial[0].room_parts[key])
                ),
            )
        ],
    )
    return review(
        flow,
        task,
        owner,
        ctx,
        initial,
        summary,
        spec=spec,
        bound=request["target"] if request else "",
        tool=request["tool"] if request else "scan",
    )


def station(built, current, route):
    """Sample the selected surface from the reached station, independent of entry."""
    x, y = route["standingM"]
    goal = route["surfaceBoxM"]
    path = current["physical"]["path"]
    camera = ([x, y, 1.65], [(a + b) / 2 for a, b in zip(goal[:3], goal[3:])], 98)
    pieces = sight.partition(*built[:3], path, core=activity.masks(current))
    view, picture = sight.measure(pieces, path, camera)
    return dict(
        cameraMdeg=camera,
        sampled=view["surfacePx"] >= 24 and view["primaryPx"] > 0,
        **view,
    ), picture


def verify_addition(run, task, step, initial, built, data, inspection, frame):
    """Rebind the actual proposed leaves before F can authorize the increment."""
    from .floor_review import sufficient

    room = data["roomId"]
    path = data["path"]
    detail = data["detail"]
    spec = inspection["spec"]
    only_local = spec is None
    if only_local:
        spec = dict(
            hard=inspection["proof"]["choice"]["quote"],
            design=dict(activity=data["activity"]),
            accessOnly=True,
        )
    recognition = run.ask(
        "Q",
        "assess",
        REBIND,
        dict(
            intent=data["intent"],
            activity=data["activity"],
            localM=detail["localM"],
            blind=data["blind"],
            previous=compact(inspection["proof"]),
        ),
        images=[frame] if getattr(run.model, "vision", False) else None,
    )
    paths = [built[0].index.paths[i] for i in built[0].index.members(path)]
    try:
        verdict = bind(recognition, paths)
    except Invalid as exc:
        if "criteria" not in inspection:
            raise
        verdict = dict(status="uncertain", reason="复绑缺证 · " + str(exc)[:160])
    log(
        run,
        task,
        "rebind",
        step=step,
        path=path,
        verdict=verdict,
        assetHash=built[1].id,
    )
    features = []
    if "criteria" in inspection:
        from .assembly_draft import check_features

        features = check_features(
            run, task, step, inspection["criteria"], data, paths, frame
        )
    if verdict["status"] != "match":
        return dict(verified=False, reason=verdict["reason"], features=features)
    current = checked_focus(built, room, path, verdict, spec, inspection["tool"])
    req = access.ask(run, task, built, current)
    previous = access.shared_state(initial, req["widthM"])
    route = access.observe(run, task, built, current, req, step)
    lost = [
        k
        for k, v in previous["neighbors"].items()
        if v and not route["neighbors"].get(k)
    ]
    result = dict(
        features=features,
        activityEvidence=current,
        access=route,
        lost=lost,
        prior=previous,
        query=dict(
            tool=inspection["tool"],
            target=path,
            quote=current["hard"],
            reason=verdict["reason"],
        ),
    )
    valid = (
        not lost
        and route["routeVerified"]
        and route.get("journey", {}).get("passed", True)
    )
    if valid:
        result["stationView"] = route["stationView"]
        valid = route["stationView"]["sampled"]
    if not current.get("accessOnly"):
        views, _ = sight.observe(
            run, task, *built[:3], path, f"addition{step}", core=activity.masks(current)
        )
        result["views"] = views
        valid = valid and sufficient(views, inspection["tool"])
    result["verified"] = valid and all(item["paths"] for item in features)
    log(run, task, "trial_check", step=step, path=path, **result)
    return result
