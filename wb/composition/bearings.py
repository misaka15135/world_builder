"""StreetBearings-1. Interpret world directions before fitting the ENU street."""

import re

from wb.common import fields, require

VERSION = "StreetBearings-1"
AXIS = {"east": "x", "west": "x", "south": "y", "north": "y"}
LEFT = {"x": "north", "y": "west"}
RIGHT = {"x": "south", "y": "east"}

GUIDE = """只阅读 intent 中的世界方位、沿路高程变化、沿路独立休憩空地，逐字摘录依据。不要参考已有布局或直接计算左右及正负号。返回 {"toward":"none","change":"none","route":"","locations":{},"space":"none","place":"","edge":"none"}。
toward 按原文行进终点方向 east 西往东、west 东往西、north 南往北、south 北往南，方向不明或斜向填 none。change 按该行进方向上升 up、下降 down，不要换算，未说坡向填 none。route 是含方向及升降的最短连续原文，未指定方向则为空，change 也为 none。
locations 仅列原文明确在道路某个方位一侧的楼栋。键用 lots 中的实例 id，值为 [east/west/north/south 之一,包含侧别和建筑指代的连续引文]，共用方位时引用包含多栋的原文。建筑面朝、进门方向和相对前后不代表道路侧别。不要猜未点明方位的建筑。若一栋明确在北面，另一栋只说对街，只列北面这一栋。
space 只在原文明确要求临街独立小片花园或公共休息角时选 rest 座椅和花池、garden 另含乔木。place 为相应连续引文，edge 是明确的方位，否则为 none。未提、仅要求门前设施、已在 props 单列该空间或要求特定尺寸数量时 space 与 edge 都用 none，place 空。禁止重复添加。"""


def verified(r, ids, text):
    fields(r, "toward change route locations space place edge")
    toward, change, route = r["toward"], r["change"], r["route"]

    def quote(q):
        return isinstance(q, str) and 0 < len(q.strip()) <= 180 and q in text

    require(
        (toward == "none" and change == "none" and route == "")
        or (toward in AXIS and change in ("up", "down", "none") and quote(route)),
        "请核对行进终点和沿路升降的原话，不换算坡向",
    )
    axes = {AXIS[toward]} if toward != "none" else set()

    def side(d):
        require(d in AXIS, "只填 east、west、north、south")
        axes.add("y" if AXIS[d] == "x" else "x")

    locations = r["locations"]
    require(
        isinstance(locations, dict) and locations.keys() <= set(ids),
        "locations 只能列已分配的楼栋实例 id",
    )
    for k, pair in locations.items():
        require(
            isinstance(pair, list) and len(pair) == 2 and quote(pair[1]),
            k + " 需提交方位和原话连续引文",
        )
        side(pair[0])
    require(
        (r["space"] == "none" and r["edge"] == "none" and r["place"] == "")
        or (r["space"] in ("rest", "garden") and quote(r["place"])),
        "核对独立休憩空地需求和原话",
    )
    if r["edge"] != "none":
        side(r["edge"])
    from .landscape import transverse_axes

    require(
        len(axes) <= 1 and not axes.intersection(transverse_axes(text)),
        "沿路方向应与各户所在侧垂直，按原文区分路侧与朝向",
    )
    return dict(r, version=VERSION, axis=next(iter(axes), None))


def apply(street, lines, r):
    """Re-index after resolving absolute sides. Preserve unspecified distribution."""
    axis = r["axis"] or street["axis"]
    out = dict(street, axis=axis, bearings=r, sides=dict(street["sides"]))
    if r["axis"]:
        out["driftM"] = 0
    if r["change"] != "none":
        positive = (r["toward"] in ("east", "north")) == (r["change"] == "up")
        out["riseM"] = (1 if positive else -1) * (abs(street["riseM"]) or 2)
    flips = {
        l["side"] != (1 if r["locations"][l["id"]][0] == LEFT[axis] else -1)
        for group in lines.values()
        for l in group
        if l["id"] in r["locations"]
    }
    # Preserve the original across-street relation when an entire layout was mirrored.
    sign = -1 if flips == {True} else 1
    rows = {1: [], -1: []}
    by_key = {}
    for group in lines.values():
        for lot in group:
            loc = r["locations"].get(lot["id"])
            side = (1 if loc[0] == LEFT[axis] else -1) if loc else sign * lot["side"]
            brief = lot.get("brief", {})
            if r["place"] and brief.get("outside") and brief["outside"] in r["place"]:
                lot = dict(lot, brief=dict(brief, entry="none", outside=""))
            rows[side].append(dict(lot, side=side, column=len(rows[side])))
            by_key.setdefault(lot["key"], set()).add(side)
    for key, sides in by_key.items():
        out["sides"][key] = (
            "both" if len(sides) == 2 else ("left" if 1 in sides else "right")
        )
    return out, rows


def reconcile(run, street, lines, specs, text, propose):
    # Do not infer hard compass constraints from provisional shop names.
    if not re.search(
        r"东|西|南|北|上行|下行|升高|降低|上坡|下坡|高差|花园|游园|休憩|休息|绿地|口袋|小广场|街角空地|花池|坐凳|north|south|west|east|garden|pocket|rest area|hill|slope",
        text,
        re.I,
    ):
        return street, lines
    lots = {l["id"]: specs[l["key"]]["name"] for group in lines.values() for l in group}
    ctx = dict(
        intent=text,
        lots=lots,
        props=[v["name"] for v in specs.values() if "building" not in v["features"]],
    )
    r = propose(
        run,
        "D",
        "propose",
        GUIDE
        + " lots 是编号参考，常含规划时补充的东南西北，不能引用它来定方位。intent 若仅说两旁、两侧、路口、转角或坡屋顶，均不是方位与地面坡向。没有原话方位时必须用空的 locations 对象，不要生成空数组或占位引文。",
        ctx,
        lambda a: verified(a, lots, text),
        alternative=lambda exc: None,
    )
    if not r:
        run.warnings.append("街道世界方位复核未通过，保留原布局")
        return street, lines
    result, rows = apply(street, lines, r)
    run.log(
        "street_bearings",
        evidence=r,
        prior=dict(axis=street["axis"], sides=street["sides"], riseM=street["riseM"]),
        actual=dict(axis=result["axis"], sides=result["sides"], riseM=result["riseM"]),
    )
    return result, rows


def reserve(street, lots):
    request = street.get("bearings", {})
    if request.get("space", "none") == "none":
        return
    axis = street["axis"]
    end = {s: sum(l["side"] == s for l in lots) for s in (1, -1)}
    edge = request["edge"]
    side = (
        (1 if edge == LEFT[axis] else -1) if edge != "none" else min(end, key=end.get)
    )
    return dict(
        side=side, column=end[side], use=request["space"], quote=request["place"]
    )


def measure(b, obs, matched):
    """Read object origins in ENU independently of configured lot labels."""
    from .block import offset

    axis = b["axis"]
    proposal = b["street"]["bearings"]
    lots = []
    for lot in b["lots"]:
        obj = obs.get(lot["objectId"])
        actual = None
        if obj:
            x, y, _ = obj["transform"]["translationM"]
            u, v = (x, y) if axis == "x" else (y, b["acrossM"] - x)
            lateral = v - b["centerM"] - offset(b.get("path"), u)
            if abs(lateral) > b["street"]["widthM"] / 2:
                actual = LEFT[axis] if lateral > 0 else RIGHT[axis]
        need = proposal["locations"].get(lot["id"])
        lots.append(
            dict(
                id=lot["objectId"],
                actual=actual,
                required=need,
                matched=bool(actual and (not need or actual == need[0])),
            )
        )
    dz = b["riseM"]
    uphill = (
        (
            ("east" if axis == "x" else "north")
            if dz > 0
            else ("west" if axis == "x" else "south")
        )
        if dz and matched
        else None
    )
    direction = proposal["toward"]
    same = proposal["change"] == "up"
    valid = proposal["change"] == "none" or bool(
        uphill and AXIS[direction] == axis and ((direction == uphill) == same)
    )
    report = dict(
        lots=lots, uphill=uphill, route=proposal["route"], slopeMatched=valid, axis=axis
    )
    if proposal["space"] != "none":
        from wb.scene import trs

        from . import streetscape

        p = b.get("pocket")
        ok = False
        if p and (o := obs.get(p["objectId"])):
            expected = streetscape.build(p).pack("pocket", "compose")[0]
            ok = o["assetRef"] == expected.id and o["transform"] == trs(
                p["pose"][:3], p["pose"][3]
            )
        report["restArea"] = dict(
            quote=proposal["place"], meshMatched=ok, benches=2 if ok else 0
        )
    return report
