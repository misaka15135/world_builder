"""LayoutScope-1. Bind a user constraint before trials. Building ENU m, HFOV degrees."""

from copy import deepcopy
from math import ceil, sqrt

import numpy as np

from . import components, layout_metrics, projection
from .common import Invalid, canonical, digest, fields, number, require
from .urban.observer import png

VERSION = "LayoutScope-1"
MIN_PX = 13  # VisionContent-1 fragment threshold. Never proof of recognition.
BIND = """你是设计负责人。在重排前按 intent 核对 focus.quote 的完整范围。只交 {"kind":"activity 或 access 或 gap","extent":"one 或 pair 或 all","parts":[[1,"叶件名"]],"hypothesis":"自己额外希望改善什么、它与原话的关系和代价"}。kind 按用户原话确定，不照抄自己的 goal。要求看见或辨认实物、操作过程时选 activity，即使你的假设是少走路。仅要求通行时选 access，仅要求这对实物的间距时选 gap。extent 按原话选起点一组、预选两组或该室同类全部组，不能缩小每组的要求。activity 从 inventory 逐组选择能辨认活动的关键实物，每行是组序号和实际叶件名，最多16行，使用面本身不能证明其上活动。其他类型 parts 为空。若原话范围无法覆盖或目标实物缺失，只交 {"kind":"refer","reason":"待核实问题"}。"""
READ = """仅凭匿名构件包络投影，逐件描述可辨认的具体外形及相互关系。items 给出编号、像素数、可见处坐标（左上原点，向右向下）。只交 {"items":[[1,"seen 或 unclear","形状和可见关系或不确定原因"]]}。每件一次。无像素、仅见碎片、无法辨形都用 unclear。不要猜用途或把遮挡当作缺失。"""
DECIDE = """你是设计负责人。按 scope.quote，对照原稿 base 和每份试稿的 constraint、independent、comparison 取舍。原话约束优先，hypothesis 和预选指标属于设计假设。不得以缩短路径、台面像素或站位确认推断使用活动可见。仅看单件包络不算整项验收。
若需看 activity 实物，可从 availableViews 一次请求所有稿同规则补看，交 {"choice":"inspect","view":"stations 或 use 或 peer 或 entry","reason":"待核实什么"}。stations 分别从各组实测站位看各自使用面，use 看起点使用面，peer 从起点转看另一使用面，entry 固定入口。无法证明或代价不值时交 {"choice":"base","reason":"为何保留"}，未证实需上交则 choice 为 refer。
采用试稿只交 {"choice":"候选键","ref":"该稿 constraint.ref","effect":"该稿 constraint.effect","before":0,"after":0,"delta":0,"cost":"代价键","lossDelta":0,"why":"相对原稿获得什么、为何值得","loss":"具体损失或剩余风险"}。三个数照抄该稿 comparison.primary，cost 选该稿 comparison.costs 的一个键，lossDelta 填该键对应的 costDeltas 值，可为 null。effect 仅可为 preserved 或 gained，指所列实物观察或通行等局部依据。不得宣称整室验收。"""


def brief(text):
    return isinstance(text, str) and 0 < len(text.strip()) <= 300


def refer(run, log, audit, focus, reason, *, missing=()):
    """No change is committed when evidence must be escalated."""
    issue = dict(
        group=f"{focus['room']}/{focus['kit']}{focus['index']}",
        question=reason,
        scope="原话约束待核实，未采用试稿",
        quote=focus["quote"],
        measured=dict(coreAndActivity="未证实"),
    )
    if audit is not None:
        if "coverage" in audit:
            coverage = audit["coverage"]
            roles = coverage["owners"][focus["room"]]
            issue.update(
                owner=roles["building"],
                contributors=roles,
                cellsHash=coverage["cellsHash"],
                question="请核实原话范围内的目标实物和使用活动。",
            )
            issue["measured"]["groups"] = {
                room: row.get(focus["kit"], [])
                for room, row in coverage["inventory"].items()
            }
        if "layoutScope" in audit:
            issue["binding"] = deepcopy(audit["layoutScope"])
            if missing:
                issue["measured"]["missing"] = missing
                issue["question"] += " 待复核路径 " + str(missing[:3])
        audit["handoff"] = issue
    log("refer", question=issue, reason=reason)
    run.warnings.append("布局原话约束未证实 · " + issue["question"])


def bind(answer, focus, initial):
    fields(answer, "kind extent parts hypothesis")
    kind, extent = answer["kind"], answer["extent"]
    require(
        kind in ("activity", "access", "gap") and brief(answer["hypothesis"]),
        "需要原话类型和设计假设",
    )
    require(extent in ("one", "pair", "all"), "选择原话覆盖范围")
    require(kind != "gap" or extent == "pair", "局部净距仅限预选两组")
    paths = initial["paths"]
    indices = [focus["index"]]
    if extent == "pair":
        indices.append(focus["goal"]["peer"])
    elif extent == "all":
        indices = list(range(1, len(paths) + 1))
    groups = [paths[n - 1] for n in indices]
    parts = answer["parts"]
    require(isinstance(parts, list) and len(parts) <= 16, "关键叶件须逐项列出")
    targets = []
    if kind == "activity":
        for row in parts:
            require(
                isinstance(row, list)
                and len(row) == 2
                and type(row[0]) is int
                and row[0] in indices
                and brief(row[1])
                and "/" not in row[1]
                and row[1] != focus["surface"],
                "选择范围内的活动实物，不能仅选使用面",
            )
            targets.append(paths[row[0] - 1] + "/" + row[1])
        require(
            {p.rpartition("/")[0] for p in targets} == set(groups)
            and len(targets) == len(set(targets)),
            "关键实物未覆盖原话范围或有重复",
        )
    else:
        require(not parts, "间距或通行不需要额外叶件")
    return dict(
        version=VERSION,
        baseHash=initial["cellsHash"],
        quote=focus["quote"],
        kind=kind,
        extent=extent,
        groups=groups,
        targets=targets,
        surfaces=[p + "/" + focus["surface"] for p in groups],
        hypothesis=answer["hypothesis"],
        goal=focus["goal"],
    )


def establish(run, log, design, initial, boxes, audit):
    focus = design["focus"]
    inventory = [
        [
            i,
            sorted(
                p.rpartition("/")[2] for p in boxes if p.rpartition("/")[0] == group
            ),
        ]
        for i, group in enumerate(initial["paths"], 1)
    ]
    ctx = dict(
        intent=design["intent"],
        confirmedDetail=design["confirmedDetail"],
        focus=focus,
        inventory=inventory,
        basePair=initial["pair"],
        contentReview=design.get("contentReview"),
        coverage=design.get("coverage"),
    )
    for attempt in (1, 2):
        answer = run.ask("D", "propose", BIND, ctx)
        log(
            "scope_request",
            baseHash=initial["cellsHash"],
            attempt=attempt,
            reply=answer,
        )
        try:
            if isinstance(answer, dict) and answer.get("kind") == "refer":
                fields(answer, "kind reason")
                require(brief(answer["reason"]), "请说明缺失证据")
                return refer(run, log, audit, focus, answer["reason"])
            scope = bind(answer, focus, initial)
            if audit is not None:
                audit["layoutScope"] = deepcopy(scope)
            missing = [p for p in scope["targets"] if p not in boxes]
            log("scope", scope=scope, missing=missing)
            if missing:
                return refer(
                    run,
                    log,
                    audit,
                    focus,
                    "原稿缺少指定实物 " + str(missing[:3]),
                    missing=missing,
                )
            return scope
        except Invalid as exc:
            if attempt == 2:
                return refer(run, log, audit, focus, str(exc))
            ctx = dict(ctx, correction=str(exc))


def record(scope, report, paths):
    """Use identical leaf paths even if another candidate has a similar neighbour."""
    routes = report["useRoutes"]
    groups = scope["groups"]
    approach = [routes["routes"][p]["status"] for p in groups]
    linked = any(set(groups) <= set(c) for c in routes["components"])
    missing = [p for p in scope["surfaces"] + scope["targets"] if p not in paths]
    return dict(
        cellsHash=report["cellsHash"],
        missing=missing,
        approach=approach,
        linked=linked,
        side=report["pair"]["side"],
        gapM=report["pair"]["gapM"],
    )


def effect(scope, base, trial):
    """Compare one scoped observation, without ranking candidates or certifying use."""
    if base["missing"] or trial["missing"]:
        return "unverified"
    if scope["kind"] == "gap":
        if base["side"] != trial["side"] or None in (base["gapM"], trial["gapM"]):
            return "unverified"
        if trial["gapM"] < base["gapM"]:
            return "lost"
        return "gained" if trial["gapM"] > base["gapM"] else "preserved"
    if scope["kind"] == "access":
        if "unverified" in base["approach"] + trial["approach"]:
            return "unverified"
        if not trial["linked"] or any(s != "reached" for s in trial["approach"]):
            return "unverified"
        return "preserved" if base["linked"] else "gained"
    old, new = base.get("inspection"), trial.get("inspection")
    if not old or not new or old["view"] != new["view"]:
        return "unverified"
    if not scope["targets"] or any(
        len(r["seen"]) != len(scope["targets"]) for r in (old, new)
    ):
        return "unverified"
    if not all(new["seen"]) or any(v is None for v in old["seen"]):
        return "unverified"
    return "preserved" if all(old["seen"]) else "gained"


def table(scope, rows):
    result = {}
    for key, row in rows.items():
        ref = digest(canonical([scope, rows["base"], row]))[:12]
        result[key] = dict(row, ref=ref, effect=effect(scope, rows["base"], row))
    return result


def shots(report, scope, view):
    """Associate each numbered leaf with exactly one observation point."""
    if view != "stations":
        pose = (
            (report["pair"].get("sight") or {}).get("cameraMdeg")
            if view == "peer"
            else report["views"]["camerasMdeg"].get(view)
        )
        return (
            [
                dict(
                    cameraMdeg=pose,
                    ids=list(range(1, len(scope["targets"]) + 1)),
                    origin=None if view == "entry" else report["target"],
                )
            ]
            if pose
            else []
        )
    result = []
    for group in scope["groups"]:
        route = report["useRoutes"]["routes"][group]
        if route["status"] != "reached":
            return []
        box = route["boxM"]
        aim = [(box[i] + box[i + 3]) / 2 for i in range(3)]
        ids = [
            i
            for i, p in enumerate(scope["targets"], 1)
            if p.rpartition("/")[0] == group
        ]
        result.append(
            dict(
                cameraMdeg=[[*route["standingM"], 1.76], aim, 90], ids=ids, origin=group
            )
        )
    return result


def photograph(c, targets, views, scene, width):
    """Render opaque construction envelopes and anonymous ID masks in one pass."""
    _, _, triangles, shaded = scene(c)
    ids = {p: i for i, p in enumerate(targets, 1)}
    labels = np.array([ids.get(path, 0) for path in c.index.paths])
    pieces = []
    for i in range(len(ids) + 1):
        select = labels == i
        pieces.append(
            (
                dict(id=i),
                triangles[select].reshape(-1, 3, 3),
                shaded[select].reshape(-1, 3),
            )
        )
    columns = ceil(sqrt(len(views)))
    height = round(width * 0.6)
    sheet = np.zeros(
        (height * ceil(len(views) / columns), width * columns, 3), dtype=np.uint8
    )
    items = []
    for j, shot in enumerate(views):
        pose = shot["cameraMdeg"]
        rgb, mask = projection.raster(pieces, *pose[:2], width, pose[2])
        left, top = j % columns * width, j // columns * height
        sheet[top : top + height, left : left + width] = rgb
        for i in shot["ids"]:
            y, x = np.where(mask == i + 1)
            xy = None
            if len(x):
                pos = np.argmin((x - x.mean()) ** 2 + (y - y.mean()) ** 2)
                xy = [int(x[pos]) + left, int(y[pos]) + top]
            items.append([i, len(x), xy])
    return png(sheet), sorted(items), sheet.shape[1]


def reading(answer, items):
    fields(answer, "items")
    rows = answer["items"]
    require(isinstance(rows, list) and len(rows) == len(items), "补看未覆盖目标件")
    seen = []
    for row, (n, count, _) in zip(rows, items):
        require(
            isinstance(row, list)
            and len(row) == 3
            and type(row[0]) is int
            and row[0] == n
            and row[1] in ("seen", "unclear")
            and brief(row[2]),
            "逐项按编号交补看结论",
        )
        # Zero pixels only establish absence in this frame. Small fragments
        # or an uncertain description cannot establish recognizable geometry.
        seen.append(
            False
            if not count
            else True
            if count >= MIN_PX and row[1] == "seen"
            else None
        )
    return seen


def inspect(run, log, task, scope, observed, rows, view, compile_rooms, scene):
    for key, (branch, _, report, _) in observed.items():
        row = rows[key]
        views = shots(report, scope, view)
        if row["missing"] or not views:
            continue
        c = compile_rooms(deepcopy(branch))
        require(
            digest(canonical(c.cells)) == row["cellsHash"]
            and all(p in c.index.paths for p in scope["surfaces"] + scope["targets"]),
            "补看时试稿实物已改变",
        )
        width = report["views"]["widthPx"]
        image, items, sheet_width = photograph(c, scope["targets"], views, scene, width)
        if hasattr(run, "capture"):
            run.capture(
                f"layout-{task.id}-{row['cellsHash'][:8]}-{key}-scope", {view: image}
            )
        answer = run.ask(
            "Q", "assess", READ, dict(items=items, widthPx=sheet_width), images=[image]
        )
        try:
            seen = reading(answer, items)
            descriptions = answer["items"]
        except Invalid:
            seen = [None] * len(items)
            descriptions = []
        row["inspection"] = dict(
            view=view,
            shots=views,
            widthPx=width,
            imageHash=digest(image),
            items=items,
            seen=seen,
            descriptions=descriptions,
        )
        log(
            "scope_observed",
            key=key,
            cellsHash=row["cellsHash"],
            inspection=row["inspection"],
        )


def cost_deltas(trial):
    comp = trial["comparison"]
    result = {k: comp["deltas"].get(k) for k in comp["costs"]}
    if "otherGap" in result:
        result["otherGap"] = round(
            min(
                b - a
                for *_, a, b in trial["edgeGapsM"]
                if a is not None and b is not None and b < a
            ),
            5,
        )
    return result


def choose(answer, trials):
    fields(answer, "choice ref effect before after delta cost lossDelta why loss")
    key = answer["choice"]
    require(isinstance(key, str) and key in trials and key != "base", "请选择候选键")
    row = trials[key]["constraint"]
    require(answer["ref"] == row["ref"], "实物证据与所选稿不匹配")
    require(
        answer["effect"] == row["effect"] and row["effect"] in ("preserved", "gained"),
        "原话目标缺少可比实证，不能用设计指标替代",
    )
    require(
        brief(answer["why"]) and brief(answer["loss"]), "需解释相对原稿的收益和代价"
    )
    measured = layout_metrics.accept(
        {k: answer[k] for k in ("choice", "before", "after", "delta", "cost")}, trials
    )
    loss = trials[key]["costDeltas"][answer["cost"]]
    require(
        (answer["lossDelta"] is None or number(answer["lossDelta"]))
        and answer["lossDelta"] == loss,
        "所述代价与相对原稿的实测差值矛盾",
    )
    return dict(
        measured,
        ref=row["ref"],
        effect=row["effect"],
        lossDelta=loss,
        rationale=dict(why=answer["why"], loss=answer["loss"]),
    )


def decide(run, log, ctx, scope, inspect_all, audit):
    """One optional D-requested inspection and one correction. Never rank drafts."""
    trials = ctx["trials"]
    rows = {k: deepcopy(r.pop("scopeRecord")) for k, r in trials.items()}
    check = scope["kind"] == "activity" and getattr(run.model, "vision", False)
    tried = False
    error = None
    while True:
        records = table(scope, rows)
        for key, record in records.items():
            trials[key]["constraint"] = record
            trials[key]["costDeltas"] = cost_deltas(trials[key])
        log("scope_comparison", scope=scope, trials=records)
        options = ["stations", "use", "peer", "entry"] if check and not tried else []
        answer = run.ask(
            "D",
            "propose",
            DECIDE,
            dict(ctx, scope=scope, availableViews=options, correction=error),
        )
        log("scope_choice", baseHash=scope["baseHash"], reply=answer)
        try:
            require(isinstance(answer, dict), "选稿需要对象")
            key = answer.get("choice")
            if key == "inspect":
                fields(answer, "choice view reason")
                require(
                    answer["view"] in options and brief(answer["reason"]),
                    "补看不可用或缺理由",
                )
            elif key in ("base", "refer"):
                fields(answer, "choice reason")
                require(brief(answer["reason"]), "请说明保留依据")
                if key == "refer":
                    refer(run, log, audit, ctx["focus"], answer["reason"])
                return dict(
                    choice="base",
                    advantage="保留原稿",
                    cost="未采纳试案",
                    rationale=answer["reason"],
                )
            else:
                return choose(answer, trials)
        except Invalid as exc:
            log("contradiction", reply=answer, reason=str(exc))
            if error:
                refer(run, log, audit, ctx["focus"], str(exc))
                return dict(
                    choice="base", advantage="保留原稿", cost="原话约束或比较依据未核实"
                )
            error = str(exc)
            continue
        tried = True
        inspect_all(rows, answer["view"])


def verify(c, asset, previous, measurement, boxes):
    """Check the bound support again. Mesh visibility never certifies the activity."""
    scope = previous["scope"]
    constraint = previous["constraint"]
    current = record(
        scope, dict(measurement, cellsHash=digest(canonical(c.cells))), set(boxes)
    )
    require(not current["missing"], "正式网格缺少原话目标实物")
    actual = dict(scope=scope, constraint=constraint)
    if scope["kind"] == "activity":
        proof = constraint["inspection"]
        spans = components.binding(c, asset.mesh)["spans"]
        xyz = np.asarray(asset.mesh["positions"]).reshape(-1, 3)
        tri = xyz[np.asarray(asset.mesh["indices"]).reshape(-1, 3)]
        labels = np.zeros(len(tri), dtype=int)
        for i, p in enumerate(scope["targets"], 1):
            start, count = spans[p]
            labels[start // 3 : (start + count) // 3] = i
        pieces = []
        for i in range(len(scope["targets"]) + 1):
            part = tri[labels == i]
            pieces.append((dict(id=i), part, np.zeros((len(part), 3), dtype=np.uint8)))
        pixels = [0] * len(scope["targets"])
        for shot in proof["shots"]:
            pose = shot["cameraMdeg"]
            if shot["origin"]:
                route = measurement["useRoutes"]["routes"][shot["origin"]]
                require(
                    route["status"] == "reached" and route["standingM"] == pose[0][:2],
                    "补看站位已改变",
                )
            _, mask = projection.raster(pieces, *pose[:2], proof["widthPx"], pose[2])
            for i in shot["ids"]:
                pixels[i - 1] = int((mask == i + 1).sum())
        require(all(n >= MIN_PX for n in pixels), "正式网格未保留目标实物的可辨面积")
        current["partPx"] = pixels
    elif scope["kind"] == "gap":
        base = previous["basePair"]
        require(
            current["side"] == base["side"]
            and current["gapM"] is not None
            and current["gapM"] >= base["gapM"],
            "正式网格未保留原话净距",
        )
    else:
        require(
            current["linked"] and all(v == "reached" for v in current["approach"]),
            "正式网格未保留原话通行",
        )
    return dict(actual, scopeCheck=current)
