"""SampleReview-2. Indirect observation and local assembly of a transferable object."""

import numpy as np

from . import (
    access,
    assembly,
    assembly_draft,
    assembly_faces,
    draft_conflict,
    fixture_review,
    portable,
    sample_tools,
    sight,
)
from .common import Invalid, canonical, digest, fields, require

VERSION = "SampleReview-2"
CHOOSE = """你是主区负责人。看 primary 的匿名观察，判断样件是否真的能表达两室共享的用途。若是简单原料或单件外形已足够且有原样件，交 {"mode":"single","reason":"依据"}。若选已有多个相接件，交 {"mode":"reuse","group":groups中的整数号,"reason":"可见结构与真实使用关系"}。若用户需要有独特结构的物件、实物只有单块或匿名辨认不符，应选择在台面一个实际空区自主组装，交 {"mode":"assemble","site":sites中的整数号,"reason":"缺失结构和选址依据"}。空区中心、宽深高上限按使用者局部坐标给出，米。不能把方块改名后当成复杂器物。无法满足交 {"reject":"原因"}。"""
DESIGN = sample_tools.DESIGN
DECIDE = """你是设计者，已通过独立Q间接观察本稿真实实物，未直接收图。对照原话，根据匿名辨认、构件编号和可见像素说明差距并作一次工具决定。先对照匿名盲辨的真实判断。若看到的物件与目标不同，不能把自己的命名当作识别，选择改变轮廓、调整相对尺度、追加或停止。仅在能辨识时交build供另一房间协商。roundParts 是以贴装面法向为轴的椭圆柱体编号，外端盖只允许同向同轴贴装。仅一个台面根件，最多12个部件。"""


PROFILE = '更改轮廓 {"tool":"profile","draft":稿号,"roundParts":[椭圆柱体的全部零件编号],"reason":"依据"}。其余零件为方体，外包尺寸不变。'


def log(run, task, kind, **data):
    run.log("sample_" + kind, version=VERSION, task=task.id, **data)


def read_blind(run, task, guide, evidence, images, stage):
    """Format-only repair. No intended answers or room names enter either request."""
    answer = run.ask("Q", "assess", guide, evidence, images=images)
    return parse_blind(run, task, answer, stage)


def parse_blind(run, task, answer, stage):
    """Validate an existing anonymous reading without requesting a second opinion."""
    for attempt in (1, 2):
        try:
            fields(answer, "observed unknown")
            require(
                all(
                    isinstance(v, str) and 0 < len(v.strip()) <= 500
                    for v in answer.values()
                ),
                "样件盲辨字段为空或过长",
            )
            return answer
        except Invalid as exc:
            log(
                run,
                task,
                "invalid",
                stage=stage,
                attempt=attempt,
                reason=str(exc),
                returnedKeys=sorted(answer)[:12] if isinstance(answer, dict) else [],
            )
            if attempt == 2:
                raise
            # A structural error cannot trigger another attempt to identify the object.
            require(
                isinstance(answer, dict) and answer and len(canonical(answer)) <= 4000,
                "盲辨无可复用观察",
            )
            answer = run.ask(
                "Q",
                "assess",
                '只整理上一份匿名观察的格式，保留所有否定和不确定性，不得增加或猜测任何内容。只交 {"observed":"原观察","unknown":"原文中的疑点"}。原文未观察到内容写无法识别，未说明疑点写未说明。两项均为中文字符串。',
                dict(previous=answer),
            )


def observe(run, task, built, kit, place, paths, stage, *, previous=None):
    """Anonymous per-instance masks within the whole built mesh."""
    c, asset, slots = built[:3]
    boxes = access.geometry(c, asset)
    dims = portable.measure(kit, place, paths, boxes)
    group = place["support"].rpartition("/")[0]
    pieces = sight.partition(c, asset, slots, group, individual=True)
    lookup = {p: i for i, p in enumerate(paths, 1)}
    labels = np.array([0] + [lookup.get(p["id"], 0) for p, _, _ in pieces])
    require(set(lookup.values()) <= set(labels), "逐件镜头未绑定完整样件")
    wall = portable.WALL[place["front"]]
    bounds = boxes[place["support"]]
    center = [(bounds[k] + bounds[k + 3]) / 2 + place["offsetM"][k] for k in (0, 1)]
    w, d, h = kit["sizeM"]
    aim = [*center, bounds[5] + h / 2]
    distance = d / 2 + max(0.24, 0.96 * w, 1.32 * h)
    views = {}
    frames = {}
    for key, ratio in (("front", 0), ("oblique", 0.57)):
        dx, dy = assembly_faces.turn(wall, ratio * distance, -distance)
        eye = [
            center[0] + dx,
            center[1] + dy,
            aim[2] + min(0.30, distance * (0.22 + ratio * 0.25)),
        ]
        if any(all(b[k] < eye[k] < b[k + 3] for k in range(3)) for b in boxes.values()):
            continue
        rgb, ids = sight.raster(pieces, eye, aim, sight.WIDTH, 68)
        px = np.bincount(labels[ids].ravel(), minlength=1 + len(paths))[1:].tolist()
        views[key] = dict(cameraMdeg=[eye, aim, 68], visiblePx=px)
        frames[key] = sight.png(rgb)
    if hasattr(run, "capture") and frames:
        run.capture(f"sample-{task.id}-{stage}", frames)
    images = (
        list(frames.values())
        if getattr(run.model, "vision", False) and frames
        else None
    )
    anonymous = [
        [i, *assembly_faces.bounds(row[:3], row[3:]), kit["parts"][i - 1][-1]]
        for i, row in enumerate(dims, 1)
    ]
    guide = fixture_review.BLIND.replace(
        "X东Y北Z上，米，Z相对楼面",
        "X右Y朝后Z上，米，Z相对支承面。只辨认给定各件组成的物件，邻物不计",
    )
    silhouettes = portable.silhouettes(built, kit, paths, place)
    guide = (
        "profiles 按零件顺序列出实测轮廓。block 为实体长方体，cylinder-X/Y/Z 为沿该轴的实心椭圆柱体。"
        + guide
    )
    evidence = dict(parts=anonymous, profiles=silhouettes)
    signature = digest(
        canonical(
            dict(
                paths=paths,
                placement=place,
                anonymous=evidence,
                views=views,
                images={k: digest(v) for k, v in frames.items()},
            )
        )
    )
    if previous and signature == previous.get("signature"):
        log(
            run,
            task,
            "reused",
            stage=stage,
            assetHash=asset.id,
            paths=paths,
            signature=signature,
            previousHash=previous["assetHash"],
            imageCount=0,
            views=views,
        )
        return dict(
            previous,
            assetHash=asset.id,
            previousHash=previous["assetHash"],
            reused=True,
            imageCount=0,
        )
    answer = read_blind(run, task, guide, evidence, images, stage)
    visible = [
        i
        for i in range(len(paths))
        if any(v["visiblePx"][i] > 12 for v in views.values())
    ]
    proof = dict(
        blind=answer,
        signature=signature,
        assetHash=asset.id,
        profiles=silhouettes,
        parts=anonymous,
        views=views,
        visible=[n + 1 for n in visible],
        imageCount=len(images or []),
    )
    log(
        run,
        task,
        "blind",
        stage=stage,
        paths=paths,
        **proof,
    )
    return proof


def design(flow, task, initial, context, point, front, site):
    from .architecture import realize

    run = flow.run
    box = access.geometry(*initial[:2])[point]
    materials = list(assembly.MATERIALS)
    book = assembly_draft.Drafts(dict(site, wall=portable.WALL[front]), materials)
    data = dict(
        intent=context["intent"],
        plan=context["plan"],
        reason=context["choice"]["reason"],
        support=point,
        sampleScope=context.get("sampleScope"),
        limitM=site["limitM"],
        materials=materials,
    )
    response = run.ask("E", "propose", DESIGN, data, task)
    log(run, task, "design", request=data, reply=response)
    fields(
        response,
        "mounts reason roundParts"
        if isinstance(response, dict) and "roundParts" in response
        else "mounts reason",
    )
    rows, round_ids = sample_tools.expand(response["mounts"])
    radial = response.get("roundParts", round_ids)
    require(not round_ids or radial == round_ids, "柱体与行号不符")
    require(
        isinstance(response["mounts"], list)
        and 3 <= len(response["mounts"]) <= 5
        and isinstance(radial, list)
        and all(type(i) is int and 1 <= i <= len(rows) for i in radial)
        and len(set(radial)) == len(radial)
        and isinstance(response["reason"], str)
        and response["reason"].strip(),
        "初稿需3至5件、整数轮廓编号及结构依据",
    )
    violations = sample_tools.limits(response["mounts"])
    if violations:
        request = dict(data, mounts=response["mounts"], violations=violations)
        decision = run.ask(
            "E",
            "propose",
            DESIGN
            + '\n初稿有超限尺寸。仅决定所有 violations 列出的尺寸，按原行从1开始的字段号。只交 {"setM":[[part,field,新尺寸米]],"reason":"依据"} 或 {"stop":"原因"}，仅可校正一次。',
            request,
            task,
        )
        log(run, task, "dimensions", request=request, reply=decision)
        if isinstance(decision, dict) and set(decision) == {"stop"}:
            raise Invalid("主区停止修改 · " + str(decision["stop"])[:160])
        amended = sample_tools.resize(response["mounts"], violations, decision)
        rows, _ = sample_tools.expand(amended)
    state = book.record(rows)
    log(run, task, "preflight", result=state)
    current = state["draft"]
    shapes = {current: radial}
    previews = {}
    previous = None
    rejected = set()
    place = portable.anchor(point, front, site["centerM"], box)
    for turn in range(1, 7):
        run.check()
        state = book.states[current]
        menu = None
        model = None
        problem = None
        if state["valid"]:
            try:
                portable.validate_profiles(state["parts"], shapes[current])
                require(
                    len(state["parts"]) <= 12
                    and sum(row[1] == 0 for row in state["parts"]) == 1,
                    "最多12件且只能有一个根件",
                )
            except Invalid as exc:
                problem = str(exc)
        if problem:
            request = dict(
                data,
                draft=current,
                mounts=state["mounts"],
                roundParts=shapes[current],
                measurement=problem,
                previous=previous,
            )
            allowed = ["profile", "edit", "stop"]
            guide = (
                "预检不通过，按测量修正或停止。"
                + sample_tools.SUPPORT
                + "\n"
                + PROFILE
                + "\n"
                + assembly_draft.ACTIONS["edit"]
                + "\n"
                + assembly_draft.ACTIONS["stop"]
            )
        elif not state["valid"]:
            menu = sample_tools.choices(book, current, shapes[current])
            request = dict(
                data, conflict=menu, previous=previous, roundParts=shapes[current]
            )
            guide = draft_conflict.DECIDE + sample_tools.SUPPORT
            if not menu["options"]:
                guide += " 本稿没有可引用操作。请只交自主 change 局部修正或 pick 为 stop，不要引用零件号。"

        else:
            round_parts = shapes[current]
            require(
                isinstance(round_parts, list)
                and all(type(i) is int for i in round_parts),
                "旋转体需要零件编号",
            )
            signature = (current, tuple(sorted(round_parts)))
            if signature not in previews:
                paths = [
                    point.rpartition("/")[0] + f"/portable1/module{i}"
                    for i in range(1, len(state["parts"]) + 1)
                ]
                model = portable.package(state["parts"], paths, [place], round_parts)
                # Preserve the authored offset within this free rectangle.
                b = [v["boundsM"] for v in state["bodies"]]
                dx, dy = assembly_faces.turn(
                    portable.WALL[front],
                    *[
                        (min(row[k] for row in b) + max(row[k + 3] for row in b)) / 2
                        for k in (0, 1)
                    ],
                )
                model["placements"][0] = portable.anchor(
                    point,
                    front,
                    [site["centerM"][0] + dx, site["centerM"][1] + dy],
                    box,
                )
                trial = portable.realize_source(initial[0], model)
                built = (trial, *realize(trial, flow.builder, run.active))
                proof = observe(
                    run,
                    task,
                    built,
                    model,
                    model["placements"][0],
                    paths,
                    "draft" + str(current) + "-view" + str(len(previews) + 1),
                )
                previews[signature] = (model, proof)
            model, proof = previews[signature]
            request = dict(
                data,
                draft=current,
                mounts=state["mounts"],
                roundParts=round_parts,
                observation=proof,
                previous=previous,
                remaining=6 - turn,
            )
            allowed = (
                ["build", "stop"]
                if turn == 6
                else ["build", "profile", "append", "edit", "stop"]
            )
            guide = (
                DECIDE
                + "\n"
                + "\n".join(
                    PROFILE if k == "profile" else assembly_draft.ACTIONS[k]
                    for k in allowed
                )
            )
        reply = run.ask("E", "propose", guide, request, task)
        log(run, task, "decision", turn=turn, request=request, reply=reply)
        try:
            if menu:
                repaired = sample_tools.apply_support(
                    book, menu, reply, shapes[current]
                )
                if repaired:
                    result, radial = repaired
                    log(run, task, "result", turn=turn, result=result)
                    if "draft" in result:
                        current = result["draft"]
                        shapes[current] = radial
                    previous = result.get("error")
                    continue
            order = draft_conflict.resolve(menu, reply) if menu else reply
            require(
                isinstance(order, dict)
                and (
                    order.get("tool") == "stop"
                    or order.get("draft") == current
                    or (menu and order.get("tool") == "inspect")
                ),
                "必须引用当前稿",
            )
            if not menu:
                require(order.get("tool") in allowed, "本次工具不在授权范围")
            if order.get("tool") == "profile":
                fields(order, "tool draft roundParts reason")
                require(
                    isinstance(order["reason"], str) and order["reason"].strip(),
                    "轮廓选择须说明依据",
                )
                values = order["roundParts"]
                portable.validate_profiles(state["parts"], values)
                require(
                    (current, tuple(sorted(values))) not in previews, "轮廓没有新变化"
                )
                shapes[current] = values
                result = dict(draft=current, roundParts=values)
            else:
                result = book.control(order)
                if "draft" in result and result["draft"] not in shapes:
                    removed = order.get("remove", [])
                    shapes[result["draft"]] = [
                        i - sum(k < i for k in removed)
                        for i in shapes[current]
                        if i not in removed
                    ]
        except Invalid as exc:
            result = dict(error=str(exc)[:160])
        log(run, task, "result", turn=turn, result=result)
        if result.get("build"):
            require(model and len(proof["visible"]) >= 2, "缺少可见主体和功能件")
            log(run, task, "submitted", model=model, proof=proof)
            return model, proof
        if result.get("stop"):
            break
        current = result.get("draft", current)
        previous = result.get("error")
        if previous:
            op = digest(
                canonical(
                    [
                        current,
                        {k: v for k, v in reply.items() if k != "reason"}
                        if isinstance(reply, dict)
                        else reply,
                    ]
                )
            )
            require(op not in rejected, "同一稿重复无效动作 · " + previous)
            rejected.add(op)
    raise Invalid("主区样件未获设计者送审")


def choose(flow, task, initial, common, primary, agreed, point):
    run = flow.run
    boxes = access.geometry(*initial[:2])
    front = access.fronts(initial[0])[point.rpartition("/")[0]]
    sites = portable.rects(boxes, point, front)
    groups = portable.clusters(initial, point, front, boxes)
    context = dict(
        intent=common["intent"],
        plan=common["plan"],
        primary=primary,
        sampleScope=common.get("sampleScope"),
        binding=common.get("binding"),
        samples=agreed,
        point=point,
        front=front,
        sites=sites,
        groups=groups,
    )
    guide = CHOOSE
    if common.get("sampleScope", {}).get("kind") == "assembly":
        guide += "本次已绑定多件结构，不允许选择 single。若旧件尚无独立可辨特征，请按真实支承空区设计或明确拒绝。"
    choice = run.ask("E", "propose", guide, context, task)
    log(run, task, "choice", request=context, reply=choice)
    if isinstance(choice, dict) and set(choice) == {"reject"}:
        raise Invalid("主区拒绝 · " + str(choice["reject"])[:160])
    require(
        isinstance(choice, dict)
        and isinstance(choice.get("reason"), str)
        and choice["reason"].strip(),
        "未获主区实物方案",
    )
    mode = choice.get("mode")
    if mode == "single":
        fields(choice, "mode reason")
        require(agreed, "没有可直接转用的单件")
        return None, None
    if mode == "reuse":
        fields(choice, "mode group reason")
        require(
            type(choice["group"]) is int and str(choice["group"]) in groups,
            "复用编号无效",
        )
        model = groups[str(choice["group"])]
        proof = observe(
            run,
            task,
            initial,
            model,
            model["placements"][0],
            model["sourcePaths"],
            "existing",
        )
        require(len(proof["visible"]) >= 2, "旧物尚无直接可见的结构依据")
        return model, proof
    fields(choice, "mode site reason")
    require(
        mode == "assemble"
        and type(choice["site"]) is int
        and str(choice["site"]) in sites,
        "台面空区选择无效",
    )
    return design(
        flow,
        task,
        initial,
        dict(context, choice=choice),
        point,
        front,
        sites[str(choice["site"])],
    )


def features(run, task, quotes, proof, paths):
    guide = """请按用户原话逐项核实当前这一件实物。不能从需求反推存在。先按盲辨确认对象，再核实每项形状和相对位置。parts 每行依次为匿名编号、最小XYZ、最大XYZ、材料。局部X向右Y向后Z向上，米。profiles 是逐件轮廓，block为长方体，cylinder轴为实心椭圆柱轴。仅可引用 visible 内可见的构件。不明确或与匿名辨认矛盾须留空。只交 {"checks":[{"ids":[实物编号],"reason":"可辨结构或缺口"}]}。严格按quotes顺序每项一行。"""
    evidence = {
        k: proof[k] for k in ("blind", "parts", "profiles", "visible") if k in proof
    }
    answer = run.ask("Q", "assess", guide, dict(quotes=quotes, **evidence))
    checks = (
        answer.get("checks")
        if isinstance(answer, dict) and set(answer) == {"checks"}
        else None
    )
    if not isinstance(checks, list) or len(checks) != len(quotes):
        # A malformed array has no reliable positional mapping. Never repeat a valid negative result.
        log(
            run,
            task,
            "unmapped",
            expected=len(quotes),
            received=len(checks) if isinstance(checks, list) else None,
        )
        individual = (
            guide.split("只交")[0]
            + '仅复核 quote 一项。只交 {"ids":[可见编号],"reason":"依据或缺口"}。'
        )
        checks = [
            run.ask("Q", "assess", individual, dict(quote=q, **evidence))
            for q in quotes
        ]
    result = []
    for quote, row in zip(quotes, checks):
        fields(row, "ids reason")
        ids = row["ids"]
        require(
            isinstance(ids, list)
            and all(
                type(i) is int and i in proof["visible"] and 1 <= i <= len(paths)
                for i in ids
            )
            and len(set(ids)) == len(ids)
            and isinstance(row["reason"], str)
            and 0 < len(row["reason"].strip()) <= 400,
            "特征未引用该实例的可见实物",
        )
        result.append(
            dict(quote=quote, paths=[paths[i - 1] for i in ids], reason=row["reason"])
        )
    log(run, task, "features", checks=result)
    return result


def scope(run, task, intent, plan):
    guide = """你为两间房确认要交接的一个可携带样件。请从原话单独截取这个物件自身的最短完整名词短语 objectQuote，包含用户点名的部位与形状。只对该短语拆分 quotes，先列物件类别，再把每个形状和附件逐一分开写，严格为 objectQuote 内的连续原文。支承家具、所在房间、摆放数量、层位和取用途径由整室另查，只许列在 surroundings。只交 {"objectQuote":"原文","quotes":["物件本身","各个特征逐项"],"surroundings":["原话中的环境要求"]}。如原话没有指定交接物本身而由设计者自拟，objectQuote 留空，quotes 留空数组，不能虚构用户要求。"""
    guide += "surroundings 每项也必须是原话中连续的片段，不可改写或组合。"
    for attempt in (1, 2):
        reply = run.ask(
            "Q", "assess", guide, dict(intent=intent, relationship=plan["link"])
        )
        try:
            check_scope(reply, intent)
        except Invalid as exc:
            log(
                run,
                task,
                "scope_invalid",
                attempt=attempt,
                reason=str(exc),
                reply=reply,
            )
            if attempt == 2:
                raise
            guide += (
                "上次格式错误 · "
                + str(exc)
                + "。只按原句分开截取，不能把地点、支承面或存放方式列作可携带物件的组成部分。"
            )
            continue
        log(run, task, "scope", **reply)
        return reply


def check_scope(reply, intent):
    fields(reply, "objectQuote quotes surroundings")
    obj, quotes, around = reply["objectQuote"], reply["quotes"], reply["surroundings"]
    require(
        isinstance(obj, str)
        and obj in intent
        and isinstance(around, list)
        and len(around) <= 12
        and all(
            isinstance(v, str) and v.strip() and v in intent and v not in obj
            for v in around
        ),
        "实物与环境要求没有分开",
    )
    require(
        isinstance(quotes, list)
        and len(quotes) <= 8
        and bool(quotes) == bool(obj)
        and all(isinstance(v, str) and v.strip() and v in obj for v in quotes)
        and len(set(quotes)) == len(quotes),
        "实物特征未逐项绑定交接物原文",
    )
