"""NatureTrials-1. E-directed stand trials before publishing an OpenLand-1 world."""

import math

from . import (
    land_regions,
    nature_correction,
    nature_path,
    nature_route,
    nature_space,
    nature_trail,
    nature_views,
    stand_design,
)
from .common import canonical, digest, fields, number, require

VERSION = "NatureTrials-1"
LOOK = """你是负责整合地景的 E。区分用户硬要求与设计假设。看实建站表，自选值得核对的一处林缘、空地、视线或其他空间问题。不要把成行或疏密本身当缺陷。工具只能在一个分区内移动已有乔木，禁改树种、数量、地形、水路或其他分区。
返回 {"focus":站号,"spanM":俯视宽度,"eye":人视站号,"aim":朝向站号,"quote":"原话中的连续硬要求片段，无则空串","reason":"说明观察目的和假设"}。若不需要试验，仅返回 {"reason":"说明保留原因"}。
stations 每行 [站号,分区,x东,y北,z高,格内高差,临溪,步道,区界,可移树数]，米。焦点选有可移树的站。俯视宽12至180米，高度为宽的0.6。人视站选陆地，眼高1.65米，朝向另一站，可看向水面。"""
READ = """只使用实际观测。plan 是北朝上的俯视，person 是同点人视。visiblePx 为各编号可见像素数，树号单列，分区编号不含单列树，water 为主水面，sky 为背景，center 为正中编号。不能由像素推断通行安全。trees 每行 [树号,x东,y北,z高,树高]，仅列焦点附近至多32株。centersM 是附近可种植地格中心位置参考，不限于中心。person.hidden 按树号列出 [原因,同镜头单树投影像素]。occluded 为已被遮挡，behind 在相机后方，no_projection 为没有可测投影。核对 focusSite 的临溪和步道标记及与最近步道中心结点的平距。不要把分区可见当作目标树或步道可见。"""
DESIGN = (
    READ
    + """
根据原稿观测和用户目标设计两个空间策略不同的可比方案。返回 {"A":{"reason":"意图与预期","moves":[["树号",新x,新y]]},"B":{"reason":"意图与预期","moves":[["树号",新x,新y]]}}。若无需移动，仅返回 {"reason":"保留依据"}。
每案从原稿出发，移动1至8株，单位米，给绝对坐标。落点须在俯视框、同区可种植地格内部，离格边至少9%，避让步道、水面和其他树，平移至少0.25米。树冠不能超出场地。"""
)
REVIEW = (
    READ
    + """
对照原稿和各案的两种视图，结合原话决定保留或采纳。返回 {"choice":"draft 或已观测方案编号","reading":["一个可见像素表内的编号",所选稿该编号俯视像素整数,所选稿该编号人视像素整数],"reason":"说明观察变化、权衡与保留或采用的依据"}。无收益或证据不足可选 draft。"""
)
REWORK = """ 如需局部返工，在上述对象内再加 revision，格式 {"reason":"要纠正的具体问题","moves":[["树号",新x,新y]]}。以 choice 为参照，完整重交相对原稿的1至8处绝对坐标，仍在同区同框内，返工后重新观察。"""


def reason(row):
    require(
        isinstance(row.get("reason"), str)
        and 0 < len(row["reason"].strip()) <= nature_correction.LIMIT,
        "请在300字内交代依据",
    )


def trial(row, layer, size, local, inside, eye, prior):
    fields(row, "moves reason")
    reason(row)
    moves = row["moves"]
    require(isinstance(moves, list) and 1 <= len(moves) <= 8, "请提交1至8个落点")
    rows = []
    for move in moves:
        require(
            isinstance(move, list)
            and len(move) == 3
            and isinstance(move[0], str)
            and move[0] in local
            and all(number(v) for v in move[1:])
            and inside(move[1:]),
            "仅移动本次列出的乔木，落点须在俯视范围内",
        )
        require(math.dist(move[1:], eye[:2]) >= 0.6, "落点须避让人视站至少0.6米")
        rows.append(dict(id=move[0], fromM=list(local[move[0]].root), toXYM=move[1:]))
    recipe = dict(version=nature_space.VERSION, trees=rows)
    edited, roots = nature_space.relocate(layer, recipe, size)
    for other in prior.values():
        require(
            any(
                math.dist(roots.get(k, t.root)[:2], other["rootsM"].get(k, t.root)[:2])
                >= 0.25
                for k, t in local.items()
            ),
            "两案实际根位无明显差异，请改变空间分布",
        )
    return dict(reason=row["reason"], relocation=recipe, rootsM=roots), edited


def build(run, root, text, plan, shape, areas, seed, *, capture=None):
    """Return the authoritative (areas, surface, state) together. Never mutate the draft."""
    from .composition.flow import propose

    surface, state = land_regions.build(plan, shape, areas, seed)
    draft = areas, surface, state
    if shape.get("landDesign") != stand_design.VERSION or not getattr(
        run.model, "habitat_design", False
    ):
        return draft
    source = digest(canonical([plan, shape, areas, seed]))

    def log(event, **data):
        run.log(event, task=root.id, version=VERSION, source=source, **data)

    def keep(note):
        log("nature_result", choice="draft", reason=note)
        return draft

    if any((a.get("habitat") or {}).get("relocation") for a in areas):
        return keep("已应用过移植，禁止叠加旧证据")
    if (
        root.layout != digest(canonical([plan, shape, seed]))
        or "world" not in root.scope
    ):
        return keep("场地版本或任务范围不匹配，未试移")
    atlas = nature_views.stations(surface.layers, plan["water"] == "stream")
    can_move = any(row[-1] for row in atlas)
    context = dict(
        intent=text,
        network=(run.intent or {}).get("network"),
        sizeM=plan["size"],
        form=plan["form"],
        water=plan["water"],
        regions={
            f"land{i + 1}": dict(
                name=a["name"], use=a["use"], trees=a["detail"]["trees"]
            )
            for i, a in enumerate(areas)
        },
    )
    access, lines = nature_path.survey(
        surface.layers, state["measurements"], plan["size"]
    )
    if access:
        context["trailAccess"] = access
        log("nature_path_survey", report=access)
    if not can_move and not lines:
        return keep("无可移植的 Stand-3 乔木或可核实的步道路段")
    studies = []
    allowed = nature_route.permitted(areas, shape) if lines else []

    def route_request(row, choice, observed):
        proposal = nature_path.request(row["routeRequest"], access, observed)
        log("nature_path_request", variant=choice, proposal=proposal)

    def ask(guide, args, check):
        scoped = nature_correction.Scoped(
            run, root, log, layer.stand_cells if "cameras" in args else None
        )
        return propose(
            scoped,
            "E",
            "propose",
            guide
            + (nature_path.READ if access else "")
            + " 各 reason 限 1 至 300 字，routeRequest.reason 限 1 至 200 字。",
            dict(context, **args),
            lambda row: scoped.validate(check, row, args),
            root,
            alternative=lambda exc: dict(
                reason="未通过校验，保留原稿。" + str(exc)[:180]
            ),
        )

    def look(row):
        if lines and len(studies) < 2 and set(row) == {"routeTrial"}:
            nature_route.validate(row["routeTrial"], lines)
            return row
        if lines and set(row) == {"reason", "routeRequest"}:
            reason(row)
            proposal = row["routeRequest"]
            if studies and isinstance(proposal, dict) and "trial" in proposal:
                log(
                    "nature_path_request",
                    variant="draft",
                    proposal=nature_route.referral(proposal, studies),
                )
                return row
            route_request(row, "draft", {})
            return row
        reason(row)
        if set(row) == {"reason"}:
            return row
        fields(row, "focus spanM eye aim quote reason")
        require(
            isinstance(row["quote"], str) and row["quote"] in text, "请引用原话或留空"
        )
        return row, nature_views.framing(row, atlas, surface.layers, plan["size"])

    log(
        "nature_survey", stations=atlas, units="ENU m", seed=seed, layoutRef=root.layout
    )
    request_only = (
        ' 若只需提议处理实测路心间隔，可交 {"reason":"保留树木依据","routeRequest":{"gap":记录号,"reason":"提改意图"}}。仅登记，未改路。'
        if lines
        else ""
    )
    while True:
        guide = LOOK if can_move else '没有可移树，可仅交 {"reason":"保留依据"}。'
        args = dict(stations=atlas)
        if lines and len(studies) < 2:
            guide += nature_route.OFFER
            args["studyRegions"] = allowed
        if studies:
            guide += nature_route.READ
            args["routeStudies"] = studies.copy()
        selected = ask(guide + request_only, args, look)
        if not isinstance(selected, dict) or "routeTrial" not in selected:
            break
        proposal = selected["routeTrial"]
        report = nature_route.measure(surface.layers, lines, allowed, proposal)
        log(
            "nature_route_trial",
            variant="draft",
            trial=len(studies),
            request=proposal,
            report=report,
        )
        studies.append(dict(request=proposal, report=report))
    if isinstance(selected, dict):
        return keep(selected["reason"])
    request, (path, cameras, local, centers, inside) = selected
    layer = surface.layers[path]
    focus = atlas[request["focus"]]
    knots = [
        pts[4]
        for m in surface.layers.values()
        for pts in getattr(m, "trail_stations", {}).values()
    ]
    common = dict(
        path=path,
        request=request,
        focusSite=dict(
            byStream=bool(focus[6]),
            onTrailCell=bool(focus[7]),
            nearestKnotM=round(min(math.dist(focus[2:4], p[:2]) for p in knots), 2)
            if knots
            else None,
        ),
        cameras=cameras,
        widthPx=nature_views.WIDTH,
        heightPx=round(nature_views.WIDTH * 0.6),
        units="ENU m, hfov deg",
        centersM=centers,
        trees=[
            [k, *[round(x, 3) for x in (*t.root, t.height)]] for k, t in local.items()
        ],
    )
    log("nature_focus", **common)
    reports = {}
    candidates = {}

    def observe(key, report, built):
        run.check()
        views = nature_views.observe(
            dict(surface.layers, **{path: built}),
            path,
            local,
            cameras,
            (lambda name, rgb: capture(key, name, rgb)) if capture else None,
            lines=lines,
        )
        reports[key] = dict(report, **views)
        candidates[key] = built
        log("nature_observation", path=path, variant=key, report=reports[key])

    observe("draft", dict(rootsM={}), layer)

    def evaluate(row, prior):
        return trial(
            row, layer, plan["size"], local, inside, cameras["person"]["eye"], prior
        )

    def alternatives(row):
        if lines and set(row) == {"reason", "routeRequest"}:
            reason(row)
            route_request(row, "draft", reports["draft"])
            return row
        if set(row) == {"reason"}:
            reason(row)
            return row
        fields(row, "A B")
        a = evaluate(row["A"], reports)
        b = evaluate(row["B"], dict(reports, A=a[0]))
        return a, b

    designs = ask(
        DESIGN + request_only, dict(common, draft=reports["draft"]), alternatives
    )
    if isinstance(designs, dict):
        return keep(designs["reason"])
    for key, design in zip(("A", "B"), designs, strict=True):
        observe(key, *design)

    options = nature_trail.options(
        surface.layers, plan["size"], atlas, request["eye"], lines=lines
    )
    inspection = None
    reviewed = {}

    def moved_ids():
        return sorted({k for r in reports.values() for k in r["rootsM"]})

    def inspect_variant(key):
        run.check()
        result = nature_trail.measure(
            dict(surface.layers, **{path: candidates[key]}),
            inspection,
            (lambda name, rgb: capture(key, name, rgb)) if capture else None,
        )
        if key != "draft":
            result["deltaFromDraft"] = nature_trail.difference(
                reviewed["draft"], result
            )
        reviewed[key] = result
        log(
            "nature_trail_observation",
            path=path,
            variant=key,
            tool=nature_trail.VERSION,
            report=result,
        )

    def decide(row):
        if options and not inspection and set(row) == {"inspect"}:
            spec = nature_trail.setup(
                row["inspect"],
                surface.layers,
                plan["size"],
                atlas,
                request["eye"],
                text,
                original=cameras["person"],
                watch=dict(path=path, ids=moved_ids()),
                lines=lines,
            )
            return dict(inspect=spec)
        revise = "revision" in row and "C" not in reports
        fields(
            row,
            "choice reading reason"
            + (" revision" if revise else "")
            + (
                " routeRequest"
                if lines and not revise and "routeRequest" in row
                else ""
            )
            + (" assessment" if inspection else ""),
        )
        reason(row)
        if inspection:
            fields(row["assessment"], "protection landscape")
            require(
                all(
                    isinstance(s, str) and 0 < len(s.strip()) <= 200
                    for s in row["assessment"].values()
                ),
                "分别说明步道保护和景观取舍，每项1至200字",
            )
        choice = row["choice"]
        reading = row["reading"]
        require(isinstance(choice, str) and choice in reports, "请选择已观察的版本")
        require(
            isinstance(reading, list)
            and len(reading) == 3
            and isinstance(reading[0], str)
            and all(
                type(n) is int
                and n == reports[choice][view]["visiblePx"].get(reading[0])
                for n, view in zip(reading[1:], ("plan", "person"), strict=True)
            ),
            "请核对所选稿同一编号的两项可见像素",
        )
        if not revise and choice != "draft":
            require(
                any(
                    reports[choice][v]["rgbHash"] != reports["draft"][v]["rgbHash"]
                    for v in ("plan", "person")
                ),
                "两视图均未见变化，请保留原稿或返工",
            )
        revision = evaluate(row["revision"], reports) if revise else None
        if "routeRequest" in row:
            route_request(row, choice, reports[choice])
        return row, revision

    while True:
        guide = REVIEW + (REWORK if "C" not in reports else "")
        if lines:
            guide += nature_path.OFFER
        args = dict(
            common, observations=nature_path.observations(reports), moved=moved_ids()
        )
        if inspection:
            guide += (
                nature_trail.READ
                + " targets 按申请时所有试移树的并集固定比较，visiblePx 为整树实景像素，isolatedPx 为同机位仅投影该树的像素。waterVisiblePx 为整幅主水面像素，不能证明原观察点改善。"
            )
            args["trailReview"] = dict(spec=inspection, variants=reviewed.copy())
        elif options:
            guide += (
                nature_trail.OFFER
                + (nature_path.INSPECT if lines else "")
                + ' 若 moved 中的试移树在人视中不可见，可自选另一处步道站并传 target={"original":true} 保持原朝向目标，逐稿复测同一组树。补看不替换原证据，也可直接保留。'
            )
            args["trailOptions"] = options
        result = ask(guide, args, decide)
        if isinstance(result, dict):
            if "inspect" in result:
                inspection = result["inspect"]
                log("nature_trail_request", path=path, spec=inspection)
                for key in reports:
                    inspect_variant(key)
                continue
            return keep(result["reason"])
        decision, revision = result
        if not revision:
            break
        log("nature_revision", path=path, decision=decision)
        observe("C", *revision)
        if inspection:
            inspect_variant("C")
    choice = decision["choice"]
    if choice == "draft":
        log("nature_result", path=path, **decision)
        return draft
    require(
        source == digest(canonical([plan, shape, areas, seed])),
        "场地源数据已变化，请重新试建",
    )
    i = int(path[4:]) - 1
    area = areas[i]
    updated = areas.copy()
    updated[i] = dict(
        area, habitat=dict(area["habitat"], relocation=reports[choice]["relocation"])
    )
    final = dict(state, areas=updated)
    layers = dict(surface.layers, **{path: candidates[choice]})
    log(
        "nature_result",
        path=path,
        result=digest(canonical([plan, shape, updated, seed])),
        **decision,
    )
    return updated, land_regions.Surface(layers, final), final
