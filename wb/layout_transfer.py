"""LayoutTransfer-1. Ordered, read-only first-floor mesh walk, building ENU metres."""

from collections import Counter

from . import access, content_evidence, handoff, responsibility, use_routes
from .common import Invalid, canonical, digest, fields, require

VERSION = "LayoutTransfer-1"
GUIDE = """你负责复核首层两室之间的实际行走。优先查原话明确要求从一处走到另一处的活动。没有明确顺序时可提出自己的设计假设，或交 {"skip":"依据与未验项"}。分区先后、已有设计建议和单点可达不能证明用户要求了这段行程。points 是当稿水平面候选，front 为实物正面，touch 是顶部接触种类，不证明用途。按活动区分同室多张台面。
只交 {"sourceRef":"当稿标识","start":"起点完整面路径","end":"终点完整面路径","widthM":0.75,"basis":"quoted 或 proposed","quote":"相关连续用户原文","terms":["起点原词","行走动作原词","终点原词"],"reason":"解释面与原词的对应、宽度选择和未验项"}。两面须分属不同房间。quoted 的三个词须在 quote 中按行走顺序出现，自拟顺序用 proposed、terms=[]。宽度自行选 0.6、0.75 或 0.9 米。只验证空手步行几何，取物、携带、可见和交接均需另验。"""


def source(text, built):
    c, asset = built[:2]
    return digest(
        canonical(
            [VERSION, text, asset.id, c.index.paths, c.cells, c.subdivision["level1"]]
        )
    )[:16]


def catalog(text, built):
    return _catalog(text, built, access.geometry(*built[:2]))


def _catalog(text, built, boxes):
    c = built[0]
    frames = access.fronts(c)
    rooms = {
        r["id"]: r["name"] for r in c.subdivision["level1"] if "entrySlots" not in r
    }
    points = {}
    for path, box in boxes.items():
        group = path.rpartition("/")[0]
        rid = group.rpartition("/")[0]
        if rid not in rooms or not responsibility.horizontal(box, path, frames):
            continue
        touch = Counter(
            c.index.nodes[p]["kind"] for p in content_evidence.contacts(boxes, path)
        )
        points[path] = dict(
            room=rid, name=rooms[rid], front=frames[group], boxM=box, touch=dict(touch)
        )
    return dict(
        version=VERSION,
        sourceRef=source(text, built),
        intent=text,
        points=points,
        localENU="m",
    )


def check(choice, ctx):
    fields(choice, "sourceRef start end widthM basis quote terms reason")
    require(choice["sourceRef"] == ctx["sourceRef"], "两面证据已过期")
    points = ctx["points"]
    start, end = choice["start"], choice["end"]
    require(
        all(isinstance(p, str) and p in points for p in (start, end))
        and points[start]["room"] != points[end]["room"],
        "请选择当稿不同房间的两个实物面",
    )
    require(choice["widthM"] in (0.6, 0.75, 0.9), "通行宽度无效")
    q = choice["quote"]
    require(
        all(
            isinstance(s, str) and 0 < len(s.strip()) <= 400
            for s in (q, choice["reason"])
        )
        and q in ctx["intent"],
        "需逐字原话及选择依据",
    )
    terms = choice["terms"]
    if choice["basis"] == "proposed":
        require(terms == [], "自拟顺序不得冒充原话")
        return
    require(
        choice["basis"] == "quoted" and isinstance(terms, list) and len(terms) == 3,
        "须区分原话与自拟行程",
    )
    remaining = q
    for term in terms:
        require(
            isinstance(term, str) and term.strip() and term in remaining,
            "按原话依次绑定起点、动作和终点",
        )
        remaining = remaining.partition(term)[2]


def measure(text, built, choice):
    """Rebind both leaves on the retained mesh, independently of any proposed edit."""
    c, asset = built[:2]
    boxes = access.geometry(c, asset)
    ctx = _catalog(text, built, boxes)
    check(choice, ctx)
    start, end, width = choice["start"], choice["end"], choice["widthM"]
    result = dict(
        version=VERSION,
        assetHash=asset.id,
        cellsHash=digest(canonical(c.cells)),
        localENU="m",
        stepM=access.STEP,
        heightM=access.HEIGHT,
        request=choice,
        walkingVerified=False,
        activityVerified=False,
        scope="仅核对指定两面正面之间的步行。原词语义、携带、取放及交接未验。",
    )
    try:
        route = handoff.travel(built, point=end, pickup=start, width=width)
        legs = [route["collect"], route["receive"]]
        result["ends"] = [
            dict(
                room=ctx["points"][target]["room"],
                touch=ctx["points"][target]["touch"],
                **{
                    k: v
                    for k, v in leg.items()
                    if k not in ("pathM", "lengthM", "bottleneck", "crossingsM")
                },
            )
            for target, leg in zip((start, end), legs)
        ]
        require(
            route["verified"] and all(leg["status"] == "reached" for leg in legs),
            "未核实两端之间的连续行走",
        )
        path = route["pathM"]
        rooms = []
        for target, leg, stand in zip((start, end), legs, (path[0], path[-1])):
            point = ctx["points"][target]
            rooms.append(point["room"])
            require(
                leg["surface"] == target
                and leg["standingM"] == stand
                and leg["front"] == point["front"]
                and leg["surfaceBoxM"] == point["boxM"],
                "路径未按所选顺序衔接当稿两面",
            )
        space = use_routes.space_for(c, boxes)
        walk = access.entrance_walk(c, space, boxes, width)
        crossings = use_routes.ordered_crossings(walk, space, path, rooms)
        result.update(
            walkingVerified=True,
            pathM=path,
            lengthM=route["lengthM"],
            crossings=crossings,
            bottleneck=walk.bottleneck(path),
        )
    except Invalid as exc:
        result["unverified"] = str(exc)
    return result


def inspect(run, task, text, built):
    """Optional integration hook for a retained floor, including no-layout drafts."""
    ctx = catalog(text, built)
    if len({p["room"] for p in ctx["points"].values()}) < 2:
        return
    choice = run.ask("D", "propose", GUIDE, ctx)
    if (
        isinstance(choice, dict)
        and set(choice) == {"skip"}
        and isinstance(choice["skip"], str)
        and 0 < len(choice["skip"].strip()) <= 400
    ):
        run.log(
            "layout_transfer",
            task=task.id,
            version=VERSION,
            sourceRef=ctx["sourceRef"],
            skip=choice["skip"],
        )
        return
    try:
        result = measure(text, built, choice)
    except Invalid as exc:
        result = dict(
            version=VERSION,
            assetHash=built[1].id,
            sourceRef=ctx["sourceRef"],
            walkingVerified=False,
            activityVerified=False,
            unverified=str(exc)[:240],
        )
    run.log("layout_transfer", task=task.id, version=VERSION, result=result)
    return result
