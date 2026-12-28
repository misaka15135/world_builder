"""RoomHandoff-1. One negotiated material exchange on a verified first floor, local ENU m."""

from copy import deepcopy

from . import (
    access,
    activity_space,
    components,
    fixture_review,
    handoff_entry,
    handoff_reference,
    handoff_support,
    handoff_transfer,
    responsibility,
    shelf_stock,
    sight,
)
from .common import Invalid, canonical, fields, require, uid

VERSION = "RoomHandoff-1"
PLAN = """你负责全层活动统合。按用户原句和各室盲辨拆出有实物流转的任务。找出最影响整体用途、尚未由实物证明的一处主辅脱节。不要按房名认定功能，也不要强行给无关房间配对。主区已有工序或使用物是实物参照，辅区负责存取或交接。只交 {"main":"实际房间id","aux":"另一实际房间id","mainQuote":"原文连续片段","auxQuote":"原文连续片段","link":"双方活动、共享实物及影响，哪些是自拟","gap":"现有证据和最薄弱处"}。找不到关系或已满足时交 {"skip":"理由"}。"""
OFFER = """你负责主区，不得更动既有成果。按上下游真实活动选择需要在辅区备取的物料参照，以及主区实际交接面和搬运站位。只交 {"samples":[样件整数号],"point":交接面整数号,"widthM":0.6,"reason":"说明实物尺度、取用、交接和门前留空依据"}。取一至六个实际物料或物件，不把家具结构或工具碎片当备品。widthM 限0.6、0.75、0.9米，方形通行抽查，不代表法规或搬运动作。无可行方案交 {"reject":"原因"}。"""
NEGOTIATE = """你负责辅区。结合主区交接要求和实测门前、邻组、空位，决定接受、提出不同站位或拒绝。只交 {"stance":"accept","places":[位置整数号],"widthM":0.6,"reason":"说明取物位置和门前保护"}。places 从 locations 选一至三项，第一项是主要取用点。existing 会将该自拟柜的全部填充物或门板重装为开放层位，保留柜体，不可动用户指定物件。site 是空地，可在选中处新建一个开放四层架，最多选一处空地，不能动已有组。不得凭房名假定已有相同供给。沿用主区约定选 accept，需不同宽度或取用方式选 counter，widthM 只选0.6、0.75、0.9米。若不能成立仅交 {"reject":"原因"}。"""
ORDER = """你负责辅区的层位设计。固定已选位置，只交 {"rows":[[位置整数号,层号,样件整数号,横排数,叠放数,横向靠位]],"take":交接层号,"reason":"分类和取用依据"}。所有行合用一个数组，每行六个数。每个已选位置至少一行，第一位置的 take 必须是实际有物品的层。各柜层号1至4自下而上，每层一行，未选层为空。样件从 samples 选，取实际尺寸及材料，横排和叠放各至少1，分别不超过该样件 maxAcross、maxLayers，单柜最多64件，横向靠位 -1 至1，0居中。按物料和取用顺序安排，不能只用数量充数。无法落实交 {"reject":"原因"}。"""
CONFIRM = """你代表主区回签或拒绝辅区提案。按交接实物、取用面、双方站位、门口与邻区空地逐项核对，不能把主区一台合格当作全层合格。只交 {"accept":true,"reason":"同意或拒绝的实物依据"}。实测受阻或侵占已达标区域不能同意。"""
VERDICT = """独立判断试建是否修复上游和下游的特定缺口。对照原文与两室实际构件、盲辨、门前与交接路线。不得把自拟方案当用户硬要求。比对对象是共享实物的形状尺度、层位和实际取用，颜色、数量、名称或单台证据均不足。若匿名观察和实物几何无法支持用途，既有活动丢失，或站位、门、邻区受阻则拒收。只交 {"pass":true,"issues":[]}，未通过给具体原因。此项不代表整栋达标。"""


def log(run, task, kind, **data):
    run.log("handoff_" + kind, version=VERSION, task=task.id, **data)


def valid_text(v):
    return isinstance(v, str) and 0 < len(v.strip()) <= 500


def pair(plan, text, rooms):
    fields(plan, "main aux mainQuote auxQuote link gap")
    require(
        all(valid_text(v) for v in plan.values())
        and plan["main"] != plan["aux"]
        and all(
            plan[k] in rooms and plan[k + "Quote"] in text for k in ("main", "aux")
        ),
        "主辅须分属两个实际房间并分别绑定原话",
    )


def inventory(built, plan, study, protected):
    c, asset = built[:2]
    boxes = access.geometry(c, asset)
    frames = access.fronts(c)
    main, aux = plan["main"], plan["aux"]
    cabinets = {}
    samples = {}
    points = {}
    seen = set()
    room = next(r for r in c.subdivision["level1"] if r["id"] == aux)
    blocked = {
        r["kit"]
        for r in study.get("requirements", [])
        if r.get("level") == 1 and r.get("room") in ("", room["name"])
    }
    for path in frames:
        key = path.rpartition("/")[0]
        kind = c.index.nodes[path]["kind"]
        if (
            key == aux
            and kind in ("archive", "locker")
            and kind not in blocked
            and path != protected
        ):
            if any(
                components.within(p, path) or components.within(path, p)
                for p in c.overrides
            ):
                continue
            cabinets[path] = dict(front=frames[path], existing=kind)
    for p, cell in zip(c.index.paths, c.cells):
        parent = p.rpartition("/")[0]
        if not components.within(parent, main) or parent not in frames:
            continue
        x, y, z, u, v, t = boxes[p]
        size = [
            round(max(u - x, v - y), 5),
            round(min(u - x, v - y), 5),
            round(t - z, 5),
        ]
        w, d, h = size
        if responsibility.horizontal(boxes[p], p, frames):
            points[str(len(points) + 1)] = dict(
                path=p, front=frames[parent], boxM=boxes[p]
            )
        if (
            (cell[1], cell[2], *size) in seen
            or cell[2] not in shelf_stock.COLORS
            or not (
                0.3 < z < 1.8 and 0.1 <= w <= 1.66 and d >= 0.018 and 0.006 <= h <= 0.37
            )
        ):
            continue
        a, b = shelf_stock.limits(size)
        if a and b:
            seen.add((cell[1], cell[2], *size))
            samples[str(len(samples) + 1)] = dict(
                source=p, material=cell[2], sizeM=size, maxAcross=a, maxLayers=b
            )
    return samples, points, cabinets


def contract(offer, samples, points, allow_empty=False):
    fields(offer, "samples point widthM reason")
    ids = offer["samples"]
    require(
        isinstance(ids, list)
        and (0 if allow_empty else 1) <= len(ids) <= 6
        and all(type(i) is int and str(i) in samples for i in ids)
        and len(ids) == len(set(ids))
        and type(offer["point"]) is int
        and str(offer["point"]) in points
        and offer["widthM"] in (0.6, 0.75, 0.9)
        and valid_text(offer["reason"]),
        "主区样件或交接面不在可用清单",
    )
    return {str(i): samples[str(i)] for i in ids}, points[str(offer["point"])]["path"]


def schedule(order, offer, samples, cabinets):
    fields(order, "stance bays take widthM reason")
    width = order["widthM"]
    require(
        order["stance"] in ("accept", "counter")
        and width in (0.6, 0.75, 0.9)
        and (order["stance"] == "counter" or width == offer["widthM"])
        and valid_text(order["reason"])
        and type(order["take"]) is int
        and isinstance(order["bays"], list)
        and 1 <= len(order["bays"]) <= 3,
        "辅区协议或站位宽度无效",
    )
    result = {}
    for bay in order["bays"]:
        fields(bay, "path rows")
        path = bay["path"]
        require(
            isinstance(path, str)
            and path in cabinets
            and path not in result
            and isinstance(bay["rows"], list),
            "只允许实有可改柜组，每柜一案",
        )
        rows = []
        for spec in bay["rows"]:
            require(
                isinstance(spec, list)
                and len(spec) == 5
                and type(spec[1]) is int
                and str(spec[1]) in samples,
                "层位必须引用双方约定的样件号",
            )
            level, i, n, m, x = spec
            sample = samples[str(i)]
            rows.append(
                dict(
                    shelf=level,
                    across=n,
                    layers=m,
                    offset=x,
                    **{k: sample[k] for k in ("source", "sizeM", "material")},
                )
            )
        shelf_stock.cells(rows)
        if not result:
            require(any(r["shelf"] == order["take"] for r in rows), "交接层未备物")
        result[path] = dict(version=shelf_stock.VERSION, rows=rows)
    return result


def places(reply, locations, offer):
    fields(reply, "stance places widthM reason")
    ids = reply["places"]
    require(
        isinstance(ids, list)
        and 1 <= len(ids) <= 3
        and all(type(i) is int and str(i) in locations for i in ids)
        and len(set(ids)) == len(ids)
        and sum("site" in locations[str(i)] for i in ids) <= 1
        and reply["stance"] in ("accept", "counter")
        and reply["widthM"] in (0.6, 0.75, 0.9)
        and (reply["stance"] == "counter" or reply["widthM"] == offer["widthM"])
        and valid_text(reply["reason"]),
        "辅区位置、宽度或协商立场无效",
    )
    return {str(i): locations[str(i)] for i in ids}


def allocate(response, chosen, agreement):
    fields(response, "rows take reason")
    require(
        isinstance(response["rows"], list)
        and 1 <= len(response["rows"]) <= 12
        and valid_text(response["reason"]),
        "辅区层位提案缺失",
    )
    bays = {i: dict(path=v["path"], rows=[]) for i, v in chosen.items()}
    for row in response["rows"]:
        require(
            isinstance(row, list)
            and len(row) == 6
            and type(row[0]) is int
            and str(row[0]) in bays,
            "层位错绑位置",
        )
        bays[str(row[0])]["rows"].append(row[1:])
    return dict(
        stance=agreement["stance"],
        widthM=agreement["widthM"],
        bays=list(bays.values()),
        take=response["take"],
        reason=response["reason"],
    )


def construct(c, key, stock, site=None, kit=None):
    from .architecture import Construction

    floors = deepcopy(c.subdivision)
    room = next(r for r in floors["level1"] if r["id"] == key)
    require(
        "shelfStock" not in room and "entrySlots" not in room,
        "已确认陈设和入口保留区不可重装",
    )
    if site:
        from . import assembly

        require(site in assembly.sites(c, room), "交接空地已改变")
        room["exchangeSite"] = site
    room["shelfStock"] = stock
    if kit:
        require("portableKit" not in room, "禁止覆盖已有样件")
        room["portableKit"] = kit
    trial = Construction(
        c.p,
        c.size,
        c.clearance,
        c.fittings,
        floors,
        c.motif,
        deepcopy(c.overrides),
        c.elevation,
        dict(c.repeat_limits),
        entry_design=c.arrival,
        public_profile=c.public_profile,
        street_front=c.frontage,
    ).make()
    diff = components.difference(c, trial)
    require(
        diff and all(any(components.within(p, path) for path in stock) for p in diff),
        "改动越出约定柜组",
    )
    return trial, diff


def join_legs(start, end):
    """Trim shared walking distance even when collinear runs were compressed separately."""
    require(start and end and start[0] == end[0], "两次测量入口格不一致")
    a, b = list(start), list(end)
    while len(a) > 1 and len(b) > 1:
        origin = a[0]
        da = [a[1][i] - origin[i] for i in (0, 1)]
        db = [b[1][i] - origin[i] for i in (0, 1)]
        if not any(x * y > 0 for x, y in zip(da, db)):
            break
        require(da[0] * da[1] == db[0] * db[1] == 0, "交接路径需沿实测网格")
        common = min(
            (a[1], b[1]), key=lambda p: sum(abs(x - y) for x, y in zip(p, origin))
        )
        for leg in (a, b):
            if leg[1] == common:
                leg.pop(0)
            else:
                leg[0] = common
    return a[::-1] + b[1:]


def travel(built, point, pickup, width):
    """Join two restricted approaches at their shared interior entrance cell."""
    c, asset = built[:2]
    frames = access.fronts(c)
    boxes = access.geometry(c, asset)
    space = activity_space.snapshot(c, asset, None)
    space["plannedCrossPassage"] = activity_space.cross_passage(
        [r for r in c.subdivision["level1"] if "entrySlots" not in r]
    )
    result = dict(widthM=width, assetHash=asset.id, localENU="m", verified=False)
    for name, surface in (("receive", point), ("collect", pickup)):
        group = surface.rpartition("/")[0]
        physical = dict(room=group.rpartition("/")[0], path=group)
        require(surface in boxes and group in frames, "交接点或取物面缺失")
        req = dict(tool="shared", surface=surface, widthM=width)
        leg = access.trace(
            c,
            physical,
            req,
            frames[group],
            frames,
            space,
            boxes,
            dict(routeVerified=False),
        )
        result[name] = dict(
            surface=surface,
            front=frames[group],
            **{
                k: leg[k]
                for k in (
                    "status",
                    "reason",
                    "standingM",
                    "pathM",
                    "crossingsM",
                    "blockers",
                    "bottleneckStage",
                    "firstHit",
                    "lengthM",
                    "bottleneck",
                    "surfaceBoxM",
                )
                if k in leg
            },
        )
    return connect(result, space)


def connect(result, space):
    """Join measured legs in one candidate and retain both diagnostic approaches."""
    a, b = result["collect"], result["receive"]
    if a["status"] == b["status"] == "reached":
        start, end = a["pathM"][1:], b["pathM"][1:]
        path = join_legs(start, end)
        hits = access.crossings(
            path, space["plannedFronts"], space["plannedCrossPassage"]
        )
        owners = {leg["surface"].rsplit("/", 2)[0] for leg in (a, b)}
        length = sum(abs(x - u) + abs(y - v) for (x, y), (u, v) in zip(path, path[1:]))
        result.update(
            pathM=path,
            lengthM=round(length, 5),
            crossingsM=hits,
            verified=(
                len(owners) == 2
                and owners <= hits.keys()
                and path[0] == a["standingM"]
                and path[-1] == b["standingM"]
            ),
        )
    return result


def observe(run, task, built, room, path, stage):
    info, frames = fixture_review.measure(
        built, room, dict(path=path, tool="pair", side="front")
    )
    if hasattr(run, "capture") and frames:
        run.capture(f"exchange-{task.id}-{stage}", frames)
    images = (
        list(frames.values())
        if frames and getattr(run.model, "vision", False)
        else None
    )
    from .sample_review import read_blind

    blind = read_blind(
        run,
        task,
        fixture_review.BLIND,
        dict(parts=info["parts"], side=info["side"]),
        images,
        stage,
    )
    fields(blind, "observed unknown")
    require(all(valid_text(v) for v in blind.values()), "跨室匿名复核依据无效")
    log(
        run,
        task,
        "blind",
        stage=stage,
        evidence=info,
        blind=blind,
        imageCount=len(images or []),
    )
    return dict(path=path, blind=blind, views=info["views"])


def verify_stock(built, stock, pickup):
    """Compare actual mesh spans with the source and each supporting slab."""
    c, asset = built[:2]
    boxes = access.geometry(c, asset)
    colors = {k: v[2] for k, v in zip(c.index.paths, c.cells)}
    measured = []
    selected = []
    for group, recipe in stock.items():
        i = 0
        for row in recipe["rows"]:
            source = row["source"]
            same = []
            shelf = group + "/shelf" + str(row["shelf"])
            for _ in range(row["across"]):
                support = boxes[shelf]
                for _ in range(row["layers"]):
                    i += 1
                    path = group + "/stockUnit" + str(i)
                    require(path in boxes and source in boxes, "交接实物绑定丢失")
                    box = boxes[path]
                    for p in (path, source):
                        a, b, z, u, v, t = boxes[p]
                        dims = [max(u - a, v - b), min(u - a, v - b), t - z]
                        require(
                            max(abs(d - s) for d, s in zip(dims, row["sizeM"])) <= 3e-5
                            and colors[p] == row["material"],
                            "交接物和源件尺度或材料不符",
                        )
                    require(
                        abs(box[2] - support[5]) < 3e-5
                        and all(
                            support[j] - 3e-5 <= box[j]
                            and box[j + 3] <= support[j + 3] + 3e-5
                            for j in (0, 1)
                        ),
                        "实物脱离层板或悬空",
                    )
                    support = box
                    same.append(path)
            if shelf == pickup:
                selected = same
            measured.append(
                dict(
                    source=source,
                    shelf=shelf,
                    sizeM=row["sizeM"],
                    material=row["material"],
                    count=len(same),
                    first=same[0],
                    last=same[-1],
                )
            )
    require(selected, "取物层没有可核实实物")
    return measured, selected


def station(run, task, built, travelled, selected, role="collect", *, suffix="use"):
    leg = travelled[role]
    if leg["status"] != "reached":
        return {}
    surface = leg["surface"]
    path = surface.rpartition("/")[0]
    pieces = sight.partition(
        *built[:3],
        path,
        core=dict(corePaths=selected, primaryPaths=selected, surfacePaths=[surface]),
    )
    b = leg["surfaceBoxM"]
    aim = [(b[0] + b[3]) / 2, (b[1] + b[4]) / 2, b[5] + 0.06]
    if role == "receive":
        boxes = access.geometry(*built[:2])
        aim = [
            (
                min(boxes[p][k] for p in selected)
                + max(boxes[p][k + 3] for p in selected)
            )
            / 2
            for k in range(3)
        ]
    pose = (
        [*leg["standingM"], 1.62],
        aim,
        96,
    )
    record, png = sight.measure(pieces, path, pose)
    if hasattr(run, "capture"):
        run.capture(f"exchange-{task.id}-{suffix}", dict(standing=png))
    return dict(cameraMdeg=pose, **record)


def proposal(run, task, guide, data, stage, *, optional=False):
    reply = run.ask("E", "propose", guide, data, task)
    log(run, task, stage, request=data, reply=reply)
    if isinstance(reply, dict) and set(reply) == {"reject"}:
        if optional:
            return None
        raise Invalid("负责人拒绝 · " + str(reply["reject"])[:180])
    return reply


def adjustments(response, capacity=shelf_stock.MAX_UNITS):
    """Single-row or shared limits for a measured overflow, no deletion or auto-execution."""
    if (
        not isinstance(response, dict)
        or not isinstance(response.get("rows"), list)
        or not 1 <= len(response["rows"]) <= 12
    ):
        return []
    rows = response["rows"]
    if not all(
        isinstance(r, list)
        and len(r) == 6
        and all(type(k) is int and 1 <= k <= 8 for k in (r[3], r[4]))
        and type(r[0]) is int
        for r in rows
    ):
        return []
    offers = []
    for n, row in enumerate(rows):
        total = sum(r[3] * r[4] for r in rows if r[0] == row[0])
        if total <= capacity:
            continue
        for idx in (3, 4):
            for value in range(row[idx] - 1, 0, -1):
                count = total - (row[idx] - value) * row[7 - idx]
                if count <= capacity:
                    replacement = list(row)
                    replacement[idx] = value
                    offers.append(
                        dict(
                            ref=len(offers) + 1,
                            line=n + 1,
                            replace=replacement,
                            before=total,
                            after=count,
                        )
                    )
                    break
    # Some cabinets cannot fit even if one entire row is removed. Offer a
    # common column or stack limit without dropping any occupied shelf.
    for bay in sorted({row[0] for row in rows} - {v["replace"][0] for v in offers}):
        group = [(i, row) for i, row in enumerate(rows, 1) if row[0] == bay]
        total = sum(row[3] * row[4] for _, row in group)
        if total <= capacity:
            continue
        for idx in (3, 4):
            for cap in range(max(r[idx] for _, r in group) - 1, 0, -1):
                count = sum(min(r[idx], cap) * r[7 - idx] for _, r in group)
                if count <= capacity:
                    edits = []
                    for i, row in group:
                        if row[idx] > cap:
                            updated = list(row)
                            updated[idx] = cap
                            edits.append(dict(line=i, replace=updated))
                    offers.append(
                        dict(
                            ref=len(offers) + 1,
                            **edits[0],
                            also=edits[1:],
                            before=total,
                            after=count,
                        )
                    )
                    break
    return offers


def reduce_order(response, options, repair):
    """Require the owner to choose a correction for every overflowing bay."""
    places = {option["replace"][0] for option in options}
    if len(places) == 1:
        fields(repair, "pick reason")
        picks = [repair["pick"]]
    else:
        fields(repair, "picks reason")
        picks = repair["picks"]
    require(
        isinstance(picks, list)
        and len(picks) == len(places)
        and all(type(i) is int and 1 <= i <= len(options) for i in picks)
        and valid_text(repair["reason"]),
        "请逐柜选择一个修正引用",
    )
    choices = [options[i - 1] for i in picks]
    require(
        {v["replace"][0] for v in choices} == places, "重复选择同柜，其他超额柜未修正"
    )
    rows = deepcopy(response["rows"])
    for selected in choices:
        for edit in [selected, *selected.get("also", [])]:
            rows[edit["line"] - 1] = edit["replace"]
    return dict(response, rows=rows, reason=repair["reason"])


def room_check(run, task, reply, paired):
    """Keep every negative judgment and continue to sign-off with missing evidence marked."""
    flags = ["supported", "recognizable"] + (["mainSupported"] if paired else [])
    values = reply if isinstance(reply, dict) else {}
    if (
        set(values) == set(flags + ["reason"])
        and valid_text(values["reason"])
        and all(type(values[k]) is bool for k in flags)
    ):
        return values
    log(run, task, "incomplete", reply=reply, required=flags)
    # Never infer consent from absent, malformed or contradictory fields.
    return dict(
        {k: False for k in flags},
        reason="联合复核格式不完整，保留原答复待核 · "
        + str(values.get("reason", ""))[:240],
    )


def exchange(
    flow, main, aux, text, plan, rooms, initial, summary, study, *, early=False
):
    from .architecture import realize
    from .floor_review import check_trial

    run = flow.run
    c = initial[0]
    samples, points, cabinets = inventory(
        initial, plan, study, summary.get("existing", {}).get("choice", {}).get("path")
    )
    from . import assembly, cross_review, portable

    locations = [dict(path=k, **v) for k, v in cabinets.items()]
    room = next(r for r in c.subdivision["level1"] if r["id"] == plan["aux"])
    for site in assembly.sites(c, room):
        if all(v >= n for v, n in zip(site["limitM"], (1.84, 0.56, 1.95))):
            locations.append(dict(path=plan["aux"] + "/exchangeRack1", site=site))
    locations = {str(i): item for i, item in enumerate(locations, 1)}
    require(locations, "该室无可开放的自拟柜体或足够空地")
    enabled = getattr(run.model, "portable_design", False)
    require((samples or enabled) and points, "主区没有可复制的实物尺度或可核实的交接面")
    require(len(canonical([samples, points])) <= 20000, "主区样件超出单次交接预算")
    shared = access.shared_state(initial, 0.60)
    space = activity_space.snapshot(c, initial[1], None)
    common = dict(
        intent=text,
        plan=plan,
        openings=space["measuredPortals"],
        standsAt060M=shared["stationsM"],
    )
    scope = {}
    binding = {}
    held = None
    receiver = None
    if early:
        scope = responsibility.scope(run, main, text, plan)
        common["sampleScope"] = scope
        placement = plan.get("placement")
        if placement and placement["role"] == "aux":
            receiver = placement["original"]
            common["receiverSupport"] = receiver
        elif placement:
            held = placement["original"]
        else:
            held = handoff_support.for_exchange(
                initial, text, study.get("supportQuestion"), scope
            )
        if held:
            common["supportTask"] = held
        boxes = access.geometry(c, initial[1])
        for candidate in points.values():
            candidate["freeM"] = [
                site["limitM"]
                for site in portable.rects(
                    boxes, candidate["path"], candidate["front"]
                ).values()
            ]
    offer = proposal(
        run,
        main,
        OFFER
        + (handoff_support.OFFER if held else "")
        + (
            "若缺少合适的实物，可给 samples 空数组并选真实台面，下一步可在空区装配新样件。"
            if enabled
            else ""
        ),
        dict(common, samples=samples, points=points),
        "offer",
    )
    agreed, point = contract(offer, samples, points, enabled)
    if early:
        handoff_support.check_selection(initial, held, point)
        binding = responsibility.claim(
            run, main, aux, initial, plan, scope, point, points
        )
        common["binding"] = binding["binding"]
    primary = observe(
        run, main, initial, rooms[plan["main"]], point.rpartition("/")[0], "main"
    )
    model = kit = None
    base = c
    instruction = ""
    portable_source = None
    if enabled:
        from . import sample_review

        model, proof = sample_review.choose(
            flow, main, initial, common, primary, agreed, point
        )
        if early and scope["kind"] == "assembly":
            require(model, "已绑定的组合件不能降为单片原料")
        if not model:
            handoff_reference.check_single(scope, agreed)
        if model:
            source = model["sourcePaths"][0]
            if source not in c.index.nodes:
                base = portable.realize_source(c, model)
            across, _ = shelf_stock.limits(model["sizeM"])
            agreed = {
                "1": dict(
                    source=source,
                    sizeM=model["sizeM"],
                    material=model["parts"][0][-1],
                    maxAcross=min(across, 64 // len(model["parts"])),
                    maxLayers=1,
                    parts=model["parts"],
                    roundParts=model["roundParts"],
                    front=model["placements"][0]["front"],
                    sourcePaths=model["sourcePaths"],
                    blind=proof,
                )
            }
            offer = dict(
                offer,
                samples=[1],
                reason="主区交接面及宽度沿用初案，样件改为实测组合件，详见 samples。",
            )
            instruction = (
                "本次转用的是完整组合样件。parts依次为名称、父件序号、局部XY米、宽深高米、接触面、中心高度米、材料。roundParts 为实心椭圆柱体编号，轴向为其贴装面法向。面朝取用者，不可替换子件。不得叠放，单柜全部层合计最多"
                + str(64 // len(model["parts"]))
                + "套，所有柜合计最多16套。依据实际结构与辨识决定是否接受。"
            )
            if "supportBridge" in model:
                portable_source = dict(
                    version=model["version"],
                    sourcePaths=list(model["sourcePaths"]),
                    support=model["placements"][0]["support"],
                    supportBridge=list(model["supportBridge"]),
                )
                agreed["1"].update(portable_source)
                instruction += " supportBridge 按梁号、第一支脚号、第二支脚号引用同组实物。两脚均接触所选支承，层位行的 source 仅为整组索引。"
    room_images = []
    for which, task in (("main", main), ("aux", aux)):
        _, frames = sight.room_probe(
            run, task, *initial[:3], rooms[plan[which]], "doorway", suffix="initial"
        )
        if which == "aux" and frames:
            room_images.extend(frames)
    negotiation = proposal(
        run,
        aux,
        NEGOTIATE
        + instruction
        + (
            " receiverSupport 是辅区原承载任务。保留原件及接触，若改选只可提同类已测叶并在层位提案中说明依据，仍须独立验收。不能落实请拒绝。"
            if receiver
            else ""
        ),
        dict(
            common,
            offer=offer,
            point=point,
            samples=agreed,
            locations=locations,
            primary=primary,
            checks=summary["assessment"]["checks"],
        ),
        "negotiate",
    )
    chosen = places(negotiation, locations, offer)
    site = next((p["site"] for p in chosen.values() if "site" in p), None)
    proposal_data = dict(
        intent=text,
        plan=plan,
        places=chosen,
        first=negotiation["places"][0],
        samples=agreed,
        agreement=negotiation,
    )
    options = []
    for step in (1, 2):
        if options:
            overflow = sorted({v["replace"][0] for v in options})
            repair = proposal(
                run,
                aux,
                '某处超出总件数预算。对照原提案和物料用途，自主选择一个引用修正。also 是同柜随该选择一起修改的其他行，未列出的行不变。只交 {"pick":引用整数ref,"reason":"取用与数量依据"}。不合适交 {"reject":"原因"}。'
                if len(overflow) == 1
                else '有多个柜超过实物预算。按 overflow 中的位置号逐柜在 options 中选择一个 ref。replace 首个整数是位置号。also 是同柜同时修改的其他行。只交 {"picks":[各柜所选ref整数],"reason":"各柜取用与数量依据"}。不合适交 {"reject":"原因"}。',
                dict(proposal_data, options=options, overflow=overflow),
                "adjustment",
            )
            response = reduce_order(proposal_data["rejected"], options, repair)
        else:
            response = proposal(run, aux, ORDER + instruction, proposal_data, "order")
        try:
            order = allocate(response, chosen, negotiation)
            stock = schedule(order, offer, agreed, {v["path"] for v in chosen.values()})
            if model:
                frames = access.fronts(c)
                if site:
                    frames[plan["aux"] + "/exchangeRack1"] = portable.WALL[site["wall"]]
                kit = portable.copies(model, stock, frames)
            trial, diff = construct(base, plan["aux"], stock, site, kit)
            if base is not c:
                diff = components.difference(c, trial)
            break
        except Invalid as exc:
            run.check()
            if step == 2:
                raise
            proposal_data = dict(
                proposal_data, rejected=response, measurement=str(exc)[:160]
            )
            options = adjustments(
                response,
                shelf_stock.MAX_UNITS // len(model["parts"])
                if model
                else shelf_stock.MAX_UNITS,
            )
            log(run, aux, "preflight", reason=str(exc)[:160], options=options)
    path = chosen[str(negotiation["places"][0])]["path"]
    width = order["widthM"]
    take = order["take"]
    pickup = path + "/shelf" + str(take)
    prior = (
        observe(run, aux, initial, rooms[plan["aux"]], path, "before")
        if path in c.index.nodes
        else dict(emptySite=site, previous=summary["assessment"]["checks"])
    )
    before = shared if width == 0.60 else access.shared_state(initial, width)
    oldroute = (
        travel(initial, point, pickup, width)
        if pickup in c.index.nodes
        else dict(verified=False, reason="旧柜无对应层板")
    )
    cross = early and getattr(run.model, "cross_review", False)
    raw = cross and not model
    guide = handoff_transfer.GUIDE if raw else ""
    frames_for_copies = frames if model else {}
    previous = None
    for _ in (1, 2):
        # A different agreement can use a different real object on the same mesh.
        reselected = bool(raw and previous)
        built = (
            previous["built"]
            if reselected
            else (trial, *realize(trial, flow.builder, run.active))
        )
        check_trial(
            initial,
            built,
            study,
            added=[plan["aux"] + "/exchangeRack1"] if site else [],
        )
        if previous and not reselected:
            require(previous["built"][1].id != built[1].id, "交接改案未改变实物网格")
        if model:
            log(
                run,
                aux,
                "instances",
                model=model,
                kit=kit,
                stock=stock,
                site=site,
                trialHash=built[1].id,
            )
        route = travel(built, point, pickup, width)
        pair_proof = {}
        instance = {}
        frames_for_check = list(room_images)
        measured, selected = (
            portable.verify_pair(built, model, kit, pickup)
            if model
            else verify_stock(built, stock, pickup)
        )
        if previous and not reselected:
            # Check the actual same-pose delta before any renewed visual judgment.
            instance = cross_review.inspection(
                run, aux, built, stock, kit, selected, dict(route=route), previous
            )
            require("cameraMdeg" in instance, "取用面改案不可达")
        features = {}
        receive = {}
        if model:
            _, support, paths = next(
                t for t in portable.addresses(kit) if t[1]["support"] == pickup
            )
            pair_proof = dict(
                main=sample_review.observe(
                    run,
                    main,
                    built,
                    model,
                    model["placements"][0],
                    model["sourcePaths"],
                    "revised" if previous else "joint",
                    previous=previous["pair"]["main"]
                    if previous
                    else proof
                    if early
                    else None,
                ),
                aux=sample_review.observe(
                    run,
                    aux,
                    built,
                    kit,
                    support,
                    paths,
                    "revised" if previous else "joint",
                    previous=previous["pair"]["aux"] if previous else None,
                ),
            )
            if previous:
                agreed["1"].update(parts=model["parts"], blind=pair_proof["main"])
            if not early:
                scope = sample_review.scope(run, main, text, plan)
            quotes = scope["quotes"]
            if quotes:
                features = dict(
                    main=previous["features"]["main"]
                    if previous and pair_proof["main"].get("reused")
                    else sample_review.features(
                        run, main, quotes, pair_proof["main"], model["sourcePaths"]
                    ),
                    aux=sample_review.features(
                        run, aux, quotes, pair_proof["aux"], paths
                    ),
                )
        after = access.shared_state(built, width)
        lost = [
            p
            for p, v in before["neighbors"].items()
            if v and not after["neighbors"].get(p)
        ]
        target = (
            cross_review.targets(None, pickup, selected, stock)[0] if raw else selected
        )
        use = station(
            run, aux, built, route, target, suffix="revised" if previous else "use"
        )
        if model or raw:
            receive = station(
                run,
                main,
                built,
                route,
                model["sourcePaths"] if model else [point],
                "receive",
                suffix="revised" if previous else "use",
            )
        current = {r["id"]: r for r in sight.inventory(trial)}
        same_bay = reselected and previous["post"]["path"] == path
        post = (
            previous["post"]
            if same_bay
            else observe(
                run,
                aux,
                built,
                current[plan["aux"]],
                path,
                "revised" if previous else "after",
            )
        )
        # Render the same measured post-edit poses in the baseline, including empty sites.
        comparison = {}
        pieces = sight.partition(*initial[:3], point.rpartition("/")[0])
        changed = sight.partition(*built[:3], path)
        before_frames = {}
        for key, view in post["views"].items():
            if "cameraMdeg" not in view:
                continue
            eye, aim, fov = view["cameraMdeg"]
            a, _ = sight.raster(pieces, eye, aim, sight.WIDTH, fov)
            b, _ = sight.raster(changed, eye, aim, sight.WIDTH, fov)
            before_frames[key] = sight.png(a)
            comparison[key] = int((a != b).any(axis=2).sum())
        if hasattr(run, "capture") and before_frames and not previous:
            run.capture(f"exchange-{aux.id}-original", before_frames)
        for which, task in (("main", main), ("aux", aux)):
            _, frames = sight.room_probe(
                run,
                task,
                *built[:3],
                current[plan[which]],
                "doorway",
                suffix="revised" if previous else "trial",
            )
            if frames:
                frames_for_check.extend(frames)
        # Every occupied bay must have its own approach, even if only one is the agreed pickup.
        approaches = {}
        for bay, recipe in stock.items():
            level = recipe["rows"][0]["shelf"]
            trip = (
                route
                if bay == path
                else travel(built, point, bay + "/shelf" + str(level), width)
            )
            approaches[bay] = dict(
                verified=trip["verified"],
                collect=trip["collect"],
                lengthM=trip.get("lengthM"),
            )
        log(run, aux, "approaches", results=approaches)
        doors = {
            p: after["neighbors"].get(p, False) for p in (plan["main"], plan["aux"])
        }
        facts = dict(
            approaches=approaches,
            pairedSamples=pair_proof,
            binding=binding,
            sampleScope=scope,
            features=features,
            receiveView=receive,
            original=initial[1].id,
            candidate=built[1].id,
            mainBefore=primary,
            old=prior,
            new=post,
            deliveries=measured,
            changedPx=comparison,
            route=route,
            stationView=use,
            lost=lost,
            doors=doors,
        )
        if portable_source:
            facts["portableSource"] = portable_source
        if cross:
            if reselected and previous["inspection"].get("shelf") == pickup:
                instance = previous["inspection"]
            elif not previous or reselected:
                instance = cross_review.inspection(
                    run,
                    aux,
                    built,
                    stock,
                    kit,
                    selected,
                    facts,
                    stage="reselected" if reselected else "initial",
                )
            if raw:
                transfer = handoff_transfer.evidence(
                    built, route, pickup, stock, selected, instance
                )
                facts["transfer"] = transfer
                facts["referenceView"] = (
                    previous["referenceView"]
                    if reselected
                    and previous["referenceView"].get("path") == transfer["reference"]
                    else cross_review.reference(
                        run,
                        main,
                        built,
                        transfer,
                        after["stationsM"],
                        stage="reference-reselected" if reselected else "reference",
                    )
                )
            facts["instanceView"] = instance
            facts["revision"] = previous["layout"] if previous else None
            facts["currentEvidence"] = dict(
                assetHash=built[1].id,
                point=point,
                pickup=pickup,
                owner=main.id,
                receiver=aux.id,
                mainPaths=model["sourcePaths"] if model else [transfer["reference"]],
                auxPaths=instance.get("paths", []),
                beforeOnly=["old", "mainBefore"],
                currentOnly=[
                    "pairedSamples",
                    "new",
                    "instanceView",
                    "stationView",
                    "receiveView",
                ]
                + (["transfer", "referenceView"] if raw else []),
            )
        change = None
        if receiver:
            roots = (
                [p for p, part in zip(paths, model["parts"]) if part[1] == 0]
                if model
                else selected[:1]
            )
            change = handoff_support.comparison(
                initial, built, receiver, pickup, roots, order["reason"]
            )
            facts["supportTask"] = receiver
            if change:
                facts["supportComparison"] = change
        elif held:
            roots = (
                [
                    p
                    for p, part in zip(model["sourcePaths"], model["parts"])
                    if part[1] == 0
                ]
                if model
                else [transfer["reference"]]
                if raw
                else [v["source"] for v in agreed.values()]
            )
            change = handoff_support.comparison(
                initial, built, held, point, roots, offer["reason"]
            )
            facts["supportTask"] = held
            if change:
                facts["supportComparison"] = change
        log(
            run,
            aux,
            "trial",
            facts=facts,
            diff=diff,
            oldRoute=oldroute,
            before=before,
            after=after,
        )
        extra = (
            "sampleScope.surroundings 由你独立在房间陈设、使用面和层架交接中逐条检查，不能用样件部件证明房间。核对 objectQuote 是否包含所有原文要求的样件部位，如遗漏必须拒收。主区 mainBefore 是试建之前的观察，试建后看 pairedSamples.main。请一并复查主区原有整室活动和原话要求，mainSupported 为主区复核布尔值，只有同时证明两室要求和每个样件特征时才可通过。"
            if model
            else ""
        )
        if cross:
            extra += " currentEvidence 绑定本次试案。old 与 mainBefore 只作原稿对照，不能用于判断新稿缺失。单件外形看 pairedSamples 及同件 instanceView，整架摆放看 new，整室活动看当前分室与门口。结合独立轮廓、相邻间隙、遮挡、支承和取用点，分别指出识别的证据或歧义。不得以相似构件名、旧画面或单一近景覆盖未解决的冲突。"
        schema = (
            '{"supported":true,"recognizable":true,"mainSupported":true,"reason":"主辅使用面、实物及缺口依据"}'
            if model
            else '{"supported":true,"recognizable":true,"reason":"结合实物与主区尺度说明活动是否成立"}'
        )
        check = run.ask(
            "Q",
            "assess",
            "如附图，依次为旧辅区、试建主区、试建辅区门内。对照两室整体陈设、逐件几何、取用层可见性和独立盲辨，判定辅区是否已具备原话所需活动。另独立核对共享实物能否从匿名观察得到辨识。如有 pairedSamples，必须从主辅两个独立匿名结果各自确认原话的结构特征。若只见方盒、无法辨明使用或仅靠尺寸、名称、颜色相同推断用途，recognizable 必须为 false。"
            + extra
            + guide
            + " 按下列唯一格式作答，示例布尔值均须独立判断，证据不足填 false。"
            + schema,
            dict(intent=text, plan=plan, facts=facts, rooms=list(current.values())),
            images=frames_for_check or None,
        )
        check = room_check(run, aux, check, bool(model))
        facts = dict(facts, roomCheck=check)
        log(run, aux, "check", result=check, imageCount=len(frames_for_check))
        accept = proposal(
            run,
            main,
            CONFIRM + guide,
            dict(
                common,
                offer=offer,
                order=order,
                samples=agreed,
                initial=prior,
                trial=facts,
                proposal=negotiation,
                locations=chosen,
            ),
            "agreement",
        )
        fields(accept, "accept reason")
        require(
            isinstance(accept["accept"], bool) and valid_text(accept["reason"]),
            "主区缺少回签依据",
        )
        facts = dict(facts, agreement=accept)
        verdict = run.ask(
            "F",
            "check",
            VERDICT + guide + (handoff_support.CHECK if change else ""),
            dict(intent=text, plan=plan, offer=offer, order=order, facts=facts),
        )
        support_ok = handoff_support.accepted(verdict, change)
        unproven = [
            f"{which} · {item['quote']}"
            for which, rows in features.items()
            for item in rows
            if not item["paths"]
        ]
        if not support_ok:
            unproven.append("独立验收未确认承载叶重选")
        if raw:
            if not transfer["blockPair"]:
                unproven.append("取用件与主区参照的网格类型不符")
            if transfer["status"] != "clear":
                unproven.append("单件交接 · " + transfer["status"])
            if "blind" not in instance or "blind" not in facts["referenceView"]:
                unproven.append("缺少取用件或主区参照的匿名观察")
            if receive.get("surfacePx", 0) <= 100:
                unproven.append("接收面可见证据不足")
            if not check["recognizable"]:
                unproven.append(check["reason"])
        ok = bool(
            accept["accept"] is True
            and support_ok
            and (
                not model
                or (
                    receive.get("primaryPx", 0) > 100 and check["mainSupported"] is True
                )
            )
            and all(
                feature["paths"] for checks in features.values() for feature in checks
            )
            and all(len(p["visible"]) >= 2 for p in pair_proof.values())
            and all(r["verified"] for r in approaches.values())
            and check["recognizable"] is True
            and check["supported"] is True
            and verdict["pass"] is True
            and verdict["issues"] == []
            and (not raw or (transfer["verified"] and not unproven))
            and (not cross or sum(instance.get("visiblePx", [])) > 12)
            and any(comparison.values())
            and not lost
            and all(doors.values())
            and route["verified"]
            and use.get("primaryPx", 0) > 100
        )
        record = dict(
            main=plan["main"],
            aux=plan["aux"],
            recognizable=check["recognizable"] is True,
            covered={p: v["verified"] for p, v in approaches.items()},
            order=order["stance"],
            routeVerified=route["verified"],
            doors=doors,
            lost=lost,
            deliveries=measured,
            viewPx=use.get("primaryPx", 0),
            receivePx=receive.get("primaryPx", 0),
            features=features,
            agreement=accept,
            verdict=verdict,
            unproven=unproven,
            paired=bool(model),
            binding=binding,
            reason=check["reason"],
            adopted=ok,
        )
        if portable_source:
            record["portableSource"] = portable_source
        if held or receiver:
            record.update(supportTask=held or receiver, supportComparison=change)
        if cross:
            record.update(instanceView=instance, revision=facts["revision"])
        if raw:
            record.update(transfer=transfer, referenceView=facts["referenceView"])
        log(run, aux, "result", **record)
        if (
            ok
            or not cross
            or previous
            or (not raw and ("cameraMdeg" not in instance or not route["verified"]))
            or lost
            or not all(doors.values())
        ):
            return (built if ok else initial), record
        if raw:
            amendment = handoff_transfer.reassign(
                run,
                main,
                aux,
                text,
                built,
                points,
                stock,
                order,
                agreed,
                facts,
                verdict,
            )
            if not amendment:
                return initial, record
            choice, order, revision = amendment
            revision.update(priorIssues=verdict["issues"], priorCheck=check["reason"])
            previous = dict(
                built=built,
                inspection=instance,
                layout=revision,
                post=post,
                referenceView=facts["referenceView"],
            )
            offer = dict(offer, point=choice["point"], reason=choice["reason"])
            negotiation = dict(
                negotiation, stance=order["stance"], reason=order["reason"]
            )
            new_point = points[str(choice["point"])]["path"]
            if new_point != point:
                point = new_point
                handoff_support.check_selection(initial, held, point)
                binding = responsibility.claim(
                    run, main, aux, initial, plan, scope, point, points
                )
                common["binding"] = binding["binding"]
                primary = observe(
                    run,
                    main,
                    initial,
                    rooms[plan["main"]],
                    point.rpartition("/")[0],
                    "reselected",
                )
            if path != order["bays"][0]["path"]:
                path = order["bays"][0]["path"]
                negotiation = dict(
                    negotiation,
                    places=sorted(
                        negotiation["places"],
                        key=lambda i: chosen[str(i)]["path"] != path,
                    ),
                )
                prior = (
                    observe(run, aux, initial, rooms[plan["aux"]], path, "reselected")
                    if path in c.index.nodes
                    else dict(emptySite=site, previous=summary["assessment"]["checks"])
                )
            pickup = revision["after"]["pickup"]
            oldroute = (
                travel(initial, point, pickup, width)
                if pickup in c.index.nodes
                else dict(verified=False, reason="旧柜无对应层板")
            )
            continue
        subject = None
        if model and model["sourcePaths"][0] not in c.index.nodes:
            subject = cross_review.direction(run, main, model, facts, verdict, text)
            if subject["tool"] == "stop":
                return initial, record
        if subject and subject["tool"] == "shape":
            changed_model, subject = cross_review.preflight(run, main, model, subject)
            if changed_model is None:
                return initial, record
            layout = dict(
                previous=built[1].id,
                reason=subject["reason"],
                before=model["parts"],
                after=changed_model["parts"],
            )
            model = changed_model
            base = portable.realize_source(c, model)
            cross_review.log(run, main, "shape", **layout)
        else:
            amendment = cross_review.revise(
                run, aux, stock, order, facts, verdict, text, subject
            )
            if not amendment:
                return initial, record
            stock, layout = amendment
        layout["priorIssues"] = verdict["issues"]
        layout["priorCheck"] = check["reason"]
        previous = dict(
            built=built,
            inspection=instance,
            pair=pair_proof,
            features=features,
            layout=layout,
        )
        if model:
            kit = portable.copies(model, stock, frames_for_copies)
        trial, _ = construct(base, plan["aux"], stock, site, kit)
        diff = components.difference(c, trial)
        delta = components.difference(built[0], trial)
        require(
            delta
            and all(
                components.within(p, layout["group"])
                if "group" in layout
                else p in model["sourcePaths"]
                or any(p in names for _, _, names in portable.addresses(kit))
                for p in delta
            ),
            "改案越出选定范围",
        )
        cross_review.log(run, aux, "changed", paths=delta, stock=stock)


def review(flow, parent, owner, text, study, initial, summary, blind, *, early=False):
    """An unverified exchange retains the original and the room's open question."""
    from . import assembly

    run = flow.run
    rooms = {r["id"]: r for r in sight.inventory(initial[0])}
    if (
        len(rooms) < 2
        or run.approved_changes
        or parent.depth >= 6
        or len(run.tasks) > 94
        or not blind
    ):
        return initial, summary
    selected = initial
    tasks = []
    gap = None
    try:
        checks = summary["assessment"]["checks"]
        request = dict(
            intent=text, inventory=list(rooms.values()), blind=blind, checks=checks
        )
        placement = None
        inquiry = None
        if early:
            placement = handoff_reference.placement(
                run, parent, initial, text, study.get("supportQuestion")
            )
            if placement:
                request["placement"] = placement
            offered = handoff_entry.survey(initial, request["inventory"])
            if offered:
                request["entrySurvey"] = offered
            plan = responsibility.decide(run, parent, initial, request)
        else:
            plan = run.ask("D", "propose", PLAN, request)
        log(run, parent, "plan", plan=plan, assetHash=initial[1].id)
        if isinstance(plan, dict) and set(plan) == {"skip"}:
            return initial, summary
        if early and isinstance(plan, dict) and "entryRequest" in plan:
            inquiry = plan["entryRequest"]
            plan = handoff_entry.core(plan)
            require(inquiry is not None, "入口协商申请为空")
        pair(plan, text, rooms)
        role = handoff_reference.role(text, plan, placement)
        if role:
            plan = dict(plan, placement=dict(placement, role=role))
        gap = next(r for r in checks if r["id"] == plan["aux"])
        reserved = {
            r["id"]
            for r in initial[0].subdivision["level1"]
            if "entrySlots" in r and r["id"] in (plan["main"], plan["aux"])
        }
        require(reserved or inquiry is None, "入口协商申请未绑定预留入口室")
        if early and reserved:
            receipt = handoff_entry.decline(
                run, parent, owner, initial, plan, offered, inquiry
            )
            reason = receipt["reason"]
            updated = summary
            for check in checks:
                if check["id"] in reserved:
                    updated = assembly.update_review(
                        updated, list(rooms.values()), check, "uncertain", reason
                    )
            return initial, dict(
                updated,
                handoff=dict(
                    adopted=False,
                    reason=reason,
                    responsibility="handoff",
                    entryInquiry=receipt,
                ),
            )
        require(not reserved, "预留入口不可占用")
        from . import support_review

        if role and study["supportQuestion"].get("provisional"):
            raise Invalid("试验稿仅重测，仍须在原稿核实承载任务")
        if role == "aux" and support_review.referred(
            run, parent, study["supportQuestion"]
        ):
            return support_review.resume(
                flow,
                parent,
                owner,
                text,
                study["supportQuestion"],
                plan,
                rooms,
                initial,
                summary,
                gap,
            )
        for k in ("main", "aux"):
            tasks.append(
                run.part(
                    parent,
                    owner,
                    "handoff_" + k,
                    plan[k]
                    + " · "
                    + plan[k + "Quote"]
                    + " · "
                    + ("主区交接约定" if k == "main" else "辅区取用返工"),
                )
            )
        built, record = exchange(
            flow, *tasks, text, plan, rooms, initial, summary, study, early=early
        )
        if record["adopted"]:
            updated = assembly.update_review(
                summary, list(rooms.values()), gap, "supported", record["reason"]
            )
            if record.get("paired"):
                primary = next(r for r in checks if r["id"] == plan["main"])
                updated = assembly.update_review(
                    updated,
                    list(rooms.values()),
                    primary,
                    "supported",
                    record["reason"],
                )
                updated.pop("existing", None)
            # Rebind the inventory. The earlier probe remains in the event stream only.
            from collections import Counter

            c = built[0]
            updated["floorParts"] = [
                dict(
                    id=k,
                    name=r["name"],
                    parts=dict(Counter(c.cells[i][1] for i in c.room_parts[k])),
                )
                for k, r in rooms.items()
            ]
            updated.pop("supplement", None)
            selected = built
        else:
            updated = assembly.update_review(
                summary,
                list(rooms.values()),
                gap,
                "uncertain",
                "交接方案未通过实物与通行复核 · "
                + str(record.get("unproven") or record["verdict"]["issues"])[:150],
            )
        return selected, dict(updated, handoff=record)
    except Invalid as exc:
        run.check()
        if str(exc).startswith(("拒绝", "动作未获授权", "鉴权", "访问被拒")):
            raise
        log(run, parent, "rollback", reason=str(exc)[:240], retainedHash=initial[1].id)
        if gap:
            summary = assembly.update_review(
                summary,
                list(rooms.values()),
                gap,
                "uncertain",
                "跨室实物尚未核实 · " + str(exc)[:160],
            )
        return initial, dict(
            summary,
            handoff=dict(
                adopted=False,
                reason=str(exc)[:240],
                responsibility="handoff" if early else "legacy",
            ),
        )
    finally:
        for child in tasks:
            if run.active():
                run.deliver(
                    child,
                    child.brief(),
                    {next(iter(child.scope)): selected[1].id},
                    uid(),
                )
