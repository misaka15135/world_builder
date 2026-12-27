"""StockTransfer-1. First-floor mesh evidence, building ENU m, static AABB probes."""

from math import dist

from . import access, components
from .common import fields, require

VERSION = "StockTransfer-1"
MARGIN = 0.012
LIFT = 0.005
MAX_OPTIONS = 48

GUIDE = """transfer 只核验双方约定的一次单件交接。intent 为用户原文，sampleScope 的引文按原文核对。plan.link、gap、选件、路线与落点是设计提案，原文未要求的设施不能升为硬要求。route.pathM 是从取用站位经两室前缘到接收站位的连续实测折线，collect、receive 各自的入口路径仅作诊断。transfer 的 item 是层上取用件，reference 是主区实物参照，两者与接收面不同。objectPathM 为物件中心沿该路线的固定朝向静态包围盒扫掠，landingM 是空位试算，未实际移动物件，不能证明手部、姿态或用途。对照匿名单件、整架、主区参照、接收面与活动独立判断。即使路线通过，错物、无法辨认或使用关系无据都须拒收。"""


def center(box):
    return [round((box[k] + box[k + 3]) / 2, 6) for k in range(3)]


def extent(box):
    return [round(box[k + 3] - box[k], 5) for k in range(3)]


def landing(boxes, point, size, stand):
    """Find an unoccupied footprint, without combining widths from separate gaps."""
    surface = boxes[point]
    z = surface[5]
    lo = [surface[k] + MARGIN + size[k] / 2 for k in (0, 1)]
    hi = [surface[k + 3] - MARGIN - size[k] / 2 for k in (0, 1)]
    if any(a > b for a, b in zip(lo, hi)):
        return None
    # Candidate centres lie at a free boundary or the projection of the station.
    xs, ys = ({max(lo[k], min(hi[k], stand[k]))} for k in (0, 1))
    occupied = []
    for box in boxes.values():
        if box[5] <= z + 1e-5 or box[2] >= z + size[2]:
            continue
        a, b, u, v = access.rect(box)
        w, d = size[0] / 2 + MARGIN, size[1] / 2 + MARGIN
        if a - w >= hi[0] or u + w <= lo[0] or b - d >= hi[1] or v + d <= lo[1]:
            continue
        occupied.append((a - w, b - d, u + w, v + d))
        xs.update(x for x in (a - w, u + w) if lo[0] <= x <= hi[0])
        ys.update(y for y in (b - d, v + d) if lo[1] <= y <= hi[1])
    free = (
        (x, y)
        for x in sorted(xs)
        for y in sorted(ys)
        if not any(a < x < u and b < y < v for a, b, u, v in occupied)
    )
    xy = min(free, key=lambda p: dist(p, stand), default=None)
    return [round(q, 6) for q in (*xy, z + size[2] / 2)] if xy else None


def sweep(boxes, path, item, size):
    """Exact swept box for each axis-parallel translation. Contact is allowed."""
    for index, (p, q) in enumerate(zip(path, path[1:])):
        require(sum(a != b for a, b in zip(p, q)) <= 1, "搬运抽查仅支持轴向平移")
        lo = [min(a, b) - d / 2 for a, b, d in zip(p, q, size)]
        hi = [max(a, b) + d / 2 for a, b, d in zip(p, q, size)]
        for name, box in boxes.items():
            if name != item and all(
                lo[k] < box[k + 3] - 1e-5 and hi[k] > box[k] + 1e-5 for k in range(3)
            ):
                return dict(segment=index, obstacle=name, boxM=box)
    return None


def motion(boxes, route, item):
    """Lift the exposed item, pull straight out, follow the walk, then lower."""
    if not route["verified"]:
        return dict(status="walkUnverified")
    walk = route["pathM"]
    collect, receive = route["collect"], route["receive"]
    require(
        walk[0] == collect["standingM"] and walk[-1] == receive["standingM"],
        "交接折线与站位不一致",
    )
    box = boxes[item]
    size = extent(box)
    goal = landing(boxes, receive["surface"], size, walk[-1])
    if not goal:
        return dict(status="noLanding")
    start = center(box)
    lift = [*start[:2], round(start[2] + LIFT, 6)]
    pull = list(lift)
    axis = 0 if collect["front"] in ("west", "east") else 1
    pull[axis] = walk[0][axis]
    height = round(max(1.3, goal[2] + 0.02), 6)
    path = [start, lift, pull, [*walk[0], lift[2]]]
    path.extend([*p, height] for p in walk)
    approach = path[-1].copy()
    axis = 0 if receive["front"] in ("west", "east") else 1
    approach[1 - axis] = goal[1 - axis]
    path.extend([approach, [*goal[:2], height], goal])
    hit = sweep(boxes, path, item, size)
    return dict(
        status="blocked" if hit else "clear",
        landingM=goal,
        objectPathM=path,
        firstBlockedSegment=hit,
    )


def evidence(built, route, pickup, stock, selected, instance):
    from .cross_review import targets

    c, asset = built[:2]
    group = pickup.rpartition("/")[0]
    item = targets(None, pickup, selected, stock)[0][0]
    row = next(
        r for r in stock[group]["rows"] if pickup == group + "/shelf" + str(r["shelf"])
    )
    source = row["source"]
    point = route["receive"]["surface"]
    require(
        asset.id == route["assetHash"] == instance.get("assetHash", asset.id)
        and pickup == route["collect"]["surface"] == instance.get("shelf", pickup)
        and instance.get("paths", [item]) == [item]
        and components.within(source, point.rsplit("/", 2)[0])
        and components.within(item, group),
        "路线、取用件或参照不属于当前交接",
    )
    boxes = access.geometry(c, asset)
    spans = components.binding(c, asset.mesh)["spans"]
    # ShelfStock-1 instantiates blocks. A matching envelope cannot certify a round part.
    block_pair = all(spans[p][1] in (132, 324) for p in (item, source))
    probe = motion(boxes, route, item)
    return dict(
        version=VERSION,
        assetHash=asset.id,
        localENU="m",
        item=item,
        itemBoxM=boxes[item],
        reference=source,
        referenceBoxM=boxes[source],
        blockPair=block_pair,
        pickup=pickup,
        point=point,
        fromM=route["collect"].get("standingM"),
        toM=route["receive"].get("standingM"),
        widthM=route["widthM"],
        liftM=LIFT,
        marginM=MARGIN,
        verified=block_pair and probe["status"] == "clear",
        **probe,
    )


MAIN = """你是主区负责人。试案未通过，每个 options 编号都对应已实建的取用件、主区参照和可落料的接收面。对照原话、拒收原因、物件尺寸、活动、路线与落点，决定是否更换主区交接面或共享物件，也可保持它们并要求辅区换取用位置。只交 {"point":接收面整数号,"sample":样件整数号,"reason":"解决哪个具体瓶颈，仍有何疑点"}。只能选同一选项里的组合。不能用改名、微移或复述代替实证；无解交 {"reject":"原因"}。"""
AUX = """你是辅区负责人。核对上次拒收、主区新选择及取用实测。接受主区新样件时从 options 选，交 {"pick":选项整数号,"reason":"取用、过门与交接如何解决原问题"}。也可从 counters 反提同一接收面上的另一已约定样件，交 {"counter":选项整数号,"reason":"换件依据与取用方式"}，须由主区重新回签。不能辨认、不能满足活动或无解交 {"reject":"原因"}。不增删或平移现有物件。"""


def alternatives(built, points, stock, order, facts):
    """Preview only loaded rows. Reuse a bay approach only for coincident shelf fronts."""
    from . import activity_space, handoff

    c, asset = built[:2]
    current = facts["transfer"]
    require(
        current["assetHash"] == facts["candidate"] == asset.id, "改选依据不属于当前试案"
    )
    width = current["widthM"]
    boxes = access.geometry(c, asset)
    space = activity_space.snapshot(c, asset, None)
    spans = components.binding(c, asset.mesh)["spans"]
    rooms = [r for r in c.subdivision["level1"] if "entrySlots" not in r]
    space["plannedCrossPassage"] = activity_space.cross_passage(rooms)
    walk = access.entrance_walk(
        c,
        space,
        boxes,
        width,
        excluded={
            r["id"]: r["boundsM"] for r in rooms if r["id"] != facts["binding"]["main"]
        },
    )
    rows = []
    for bay in order["bays"]:
        group = bay["path"]
        leg = facts["approaches"][group]["collect"]
        offset = 0
        for row, spec in zip(stock[group]["rows"], bay["rows"], strict=True):
            shelf = group + "/shelf" + str(row["shelf"])
            item = group + "/stockUnit" + str(offset + row["layers"])
            offset += row["layers"] * row["across"]
            if spans[row["source"]][1] not in (132, 324):
                continue
            if (
                not facts["roomCheck"]["recognizable"]
                and row["source"] == current["reference"]
            ):
                continue
            if leg["status"] == "reached" and access.rect(boxes[shelf]) == access.rect(
                leg["surfaceBoxM"]
            ):
                rows.append((dict(leg, surface=shelf), item, spec[1]))
    options = {}
    for key, point in points.items():
        p = point["path"]
        if len(options) >= MAX_OPTIONS:
            break
        band = access.standing(access.rect(boxes[p]), point["front"], walk.r)
        end = dict(walk.trace(band), surface=p, front=point["front"])
        if end["status"] != "reached":
            continue
        for leg, item, sample in rows:
            if len(options) >= MAX_OPTIONS:
                break
            if (p, item) == (current["point"], current["item"]):
                continue
            route = handoff.connect(
                dict(verified=False, collect=leg, receive=end), space
            )
            probe = motion(boxes, route, item)
            if probe["status"] == "clear":
                options[str(len(options) + 1)] = dict(
                    point=int(key),
                    sample=sample,
                    item=item,
                    pickup=leg["surface"],
                    lengthM=route["lengthM"],
                    standingM=route["receive"]["standingM"],
                    landingM=probe["landingM"],
                )
    return options


def reassign(run, main, aux, text, built, points, stock, order, agreed, facts, verdict):
    """Each owner can refuse. No provisional selection bypasses a fresh joint check."""
    from . import handoff

    options = alternatives(built, points, stock, order, facts)
    context = dict(
        version=VERSION,
        intent=text,
        sampleScope=facts["sampleScope"],
        prior=facts["transfer"],
        route=facts["route"],
        reference=facts["referenceView"].get("blind"),
        rack=facts["new"]["blind"],
        verdict=verdict,
        roomCheck=facts["roomCheck"],
        agreement=facts["agreement"],
        instance=facts["instanceView"].get("blind"),
        points={
            str(o["point"]): points[str(o["point"])]["path"] for o in options.values()
        },
        samples=agreed,
    )
    handoff.log(run, main, "alternatives", request=context, options=options)
    if not options:
        return None

    choice = handoff.proposal(
        run, main, MAIN, dict(context, options=options), "reselect", optional=True
    )
    if choice is None:
        return None
    fields(choice, "point sample reason")
    matches = {
        k: v
        for k, v in options.items()
        if (v["point"], v["sample"]) == (choice["point"], choice["sample"])
    }
    require(
        matches
        and all(type(choice[k]) is int for k in ("point", "sample"))
        and handoff.valid_text(choice["reason"]),
        "主区改选未绑定可行交接面与样件",
    )
    counters = {
        k: v
        for k, v in options.items()
        if v["point"] == choice["point"] and k not in matches
    }
    reply = handoff.proposal(
        run,
        aux,
        AUX,
        dict(context, choice=choice, options=matches, counters=counters),
        "repick",
        optional=True,
    )
    if reply is None:
        return None
    action = "counter" if isinstance(reply, dict) and "counter" in reply else "pick"
    fields(reply, action + " reason")
    allowed = counters if action == "counter" else matches
    require(
        type(reply[action]) is int
        and str(reply[action]) in allowed
        and handoff.valid_text(reply["reason"]),
        "辅区改选未绑定主区约定",
    )
    selected = allowed[str(reply[action])]
    group, _, _ = selected["pickup"].rpartition("/")
    priority = sorted(order["bays"], key=lambda b: b["path"] != group)
    take = next(
        r[0]
        for r in priority[0]["rows"]
        if group + "/shelf" + str(r[0]) == selected["pickup"]
    )
    revised = dict(order, bays=priority, take=take, reason=reply["reason"])
    if action == "counter":
        revised["stance"] = "counter"
    return (
        choice,
        revised,
        dict(
            previous=built[1].id,
            before=facts["transfer"],
            after=selected,
            main=choice,
            aux=reply,
        ),
    )
