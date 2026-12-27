"""PairPose-5. An explicit, uncommitted two-body relation in ENU metres, CCW degrees."""

from copy import deepcopy

import numpy as np

from . import assetlib_scene as bridge
from . import primary_layout as layout
from .common import Invalid, number, require, vector
from .primary_carry import intervals
from .scene import table

SIDES = layout.SIDES
PLAN = """你是整室布局 E。根据实景判断要解决的空间关系。给 tool=keep 保留原摆法，或 tool=measure 指定两件关系。附 reason。measure 给 base（参照物编号）、peer（第二件编号）、side（从 base 看向 peer 的方位 E/N/W/S）、gapM 两件外沿间隔米、offsetM 横偏米（0 居中）。用 facing 指定实际使用关系，both 双方面对彼此、base 仅 base 面对 peer、peer 仅 peer 面对 base、none 不要求相向。由你决定，朝向对方的物件会以你指定的轴摆正。其他物件可给 baseFace 或 peerFace 指定其绝对方向 E/N/W/S 或给相对转角。front 未知须给 baseTurn 或 peerTurn 相对各自原方向逆时针 0/90/180/270 度。已知使用正面需留至少0.40米。不必强求调整。"""


SELECT = """你负责确定试摆落点。你选定的相对朝向、距离已量完。给 tool=place，region 取 ranges 的一个编号，uv 是两数数组，分别在该矩形 X 和 Y 方向内自行取 0 到 1 的分数。组合中心加每件 relativeM 为其目标中心，X 东 Y 北。对照整场、原话和留空决定。若相对布置本身不合适可给 tool=revise 退回上步，放弃用 keep。附 reason。"""


def relation(data, keys):
    """Signed distance to the peer and lateral misalignment in each front's frame."""
    a, b = keys
    out = {}
    for key, other in ((a, b), (b, a)):
        here, peer = data[key], data[other]
        delta = np.array(peer["xyM"]) - here["xyM"]
        front = here["front"]
        if front not in tuple(SIDES):
            out[key] = dict(front="unknown")
            continue
        j = SIDES.index(front)
        axis = j % 2
        reach = float(delta[axis]) * (1 if j < 2 else -1)
        size = (np.array(peer["sizeM"]) + here["sizeM"]) / 2
        out[key] = dict(
            front=front,
            towardM=round(reach, 4),
            offsetM=round(float(delta[1 - axis]), 4),
            aligned=bool(
                reach > 0 and abs(delta[1 - axis]) <= peer["sizeM"][1 - axis] / 2
            ),
            axialGapM=round(float(reach - size[axis]), 4),
        )
    return out


def stage(plan):
    if plan and plan["ranges"]:
        return SELECT, ["place", "revise", "keep"]
    return PLAN, ["measure", "keep"]


def direction(current, action, name):
    dest = action.get(name + "Face")
    if current in tuple(SIDES) and dest in tuple(SIDES):
        return ((SIDES.index(dest) - SIDES.index(current)) % 4) * 90
    turn = action.get(name + "Turn")
    require(
        type(turn) is int and turn in (0, 90, 180, 270),
        name + " 方向未证实，需显式指定相对转角",
    )
    return turn


def unresolved(rows, op):
    """Keep unknown orientation separate from a desired compass direction."""
    missing = {}
    for key in ("base", "peer"):
        item = op.get(key)
        if (
            isinstance(item, str)
            and item in rows
            and rows[item]["front"] not in tuple(SIDES)
        ):
            field = key + "Turn"
            if type(op.get(field)) is not int or op[field] not in (0, 90, 180, 270):
                missing[field] = item
    return missing


def rotated(front, turn):
    return (
        SIDES[(SIDES.index(front) + turn // 90) % 4] if front in tuple(SIDES) else front
    )


def measure(rows, protected, op):
    a, b = op.get("base"), op.get("peer")
    side = op.get("side")
    require(
        all(isinstance(k, str) and k in rows for k in (a, b))
        and a != b
        and side in tuple(SIDES),
        "需明确两个不同对象及方位",
    )
    gap, offset = op.get("gapM"), op.get("offsetM", 0)
    require(number(gap, 0, 100) and number(offset, -100, 100), "需要间距和横向错位米")
    mode = op.get("facing", "none")
    require(mode in ("both", "base", "peer", "none"), "需指定明确的相互使用关系")
    pose = {}
    sizes = []
    for k, name in ((a, "base"), (b, "peer")):
        row = rows[k]
        face = side if name == "base" else SIDES[(SIDES.index(side) + 2) % 4]
        facing = mode in (name, "both")
        action = dict(op, **{name + "Face": face}) if facing else op
        turn = direction(row["front"], action, name)
        size = np.asarray(row["sizeM"][:2]) / 2
        sizes.append(size[::-1] if turn % 180 else size)
        pose[k] = dict(turn=turn, face=rotated(row["front"], turn), towardPeer=facing)
    j = SIDES.index(side)
    axis = j % 2
    # The two envelopes keep their relative gap at every possible room position.
    # Match the middle 60% ray band used by side_distances on a known use face.
    for index, key in enumerate((a, b)):
        facing = SIDES[(j + 2 * index) % 4]
        if pose[key]["towardPeer"]:
            require(
                abs(offset) <= sizes[1 - index][1 - axis],
                key + " 的朝向中心线未穿过对方，请改变横偏或关系",
            )
        if pose[key]["face"] == facing and abs(offset) < (
            0.6 * sizes[index][1 - axis] + sizes[1 - index][1 - axis]
        ):
            require(
                gap >= 0.40,
                f"{key} 使用面 {facing} 正对另一件，间距仅 {gap} 米，换落点无效。需重新选择 gapM 不小于 0.40 米或改变相对关系。",
            )
    delta = np.zeros(2)
    delta[axis] = (sizes[0][axis] + sizes[1][axis] + gap) * (1 if j < 2 else -1)
    delta[1 - axis] = offset
    low, high = (
        np.minimum(-sizes[0], delta - sizes[1]),
        np.maximum(sizes[0], delta + sizes[1]),
    )
    insert = op.get("between")
    if insert:
        require(
            isinstance(insert, str) and insert in rows and insert not in (a, b),
            "中间件必须是独立实物",
        )
        insert_turn = direction(rows[insert]["front"], op, "insert")
        half = np.array(rows[insert]["sizeM"][:2]) / 2
        if insert_turn % 180:
            half = half[::-1]
        require(
            gap >= 2 * half[axis] + 0.008 - 1e-7,
            f"中间件需要外沿净距至少 {2 * half[axis] + 0.008:.4f} 米，可换向或改 gapM",
        )
        insert_center = delta / 2
        insert_center[axis] = (sizes[0][axis] + gap / 2) * (1 if j < 2 else -1)
        low, high = (
            np.minimum(low, insert_center - half),
            np.maximum(high, insert_center + half),
        )
    links = op.get("follow", {})
    require(isinstance(links, dict), "随动关系需逐件给出")
    for k, owner in links.items():
        parent = owner
        chain = {k}
        while isinstance(parent, str) and parent in links:
            require(parent not in chain, "随动依赖成环")
            chain.add(parent)
            parent = links[parent]
        require(
            k in rows and k not in pose and k != insert and parent in (a, b),
            "仅可随动独立配套件",
        )
        turn = pose[parent]["turn"]
        offset_xy = (
            np.mean(rows[k]["boundsM"], axis=0)[:2]
            - np.mean(rows[parent]["boundsM"], axis=0)[:2]
        )
        for _ in range(turn // 90):
            offset_xy = np.array([-offset_xy[1], offset_xy[0]])
        pos = offset_xy + (delta if parent == b else 0)
        half = np.asarray(rows[k]["sizeM"][:2]) / 2
        if turn % 180:
            half = half[::-1]
        low, high = np.minimum(low, pos - half), np.maximum(high, pos + half)
        pose[k] = dict(
            turn=turn,
            face=rotated(rows[k]["front"], turn),
            towardPeer=False,
            anchor=owner,
            relativeM=pos.tolist(),
        )
    mid = (low + high) / 2
    for k in links:
        pose[k]["relativeM"] = (np.asarray(pose[k]["relativeM"]) - mid).tolist()
    pose[a]["relativeM"] = (-mid).tolist()
    pose[b]["relativeM"] = (delta - mid).tolist()
    if insert:
        pose[insert] = dict(
            turn=insert_turn,
            face=rotated(rows[insert]["front"], insert_turn),
            towardPeer=False,
            relativeM=(insert_center - mid).tolist(),
        )
    floor = np.asarray(rows[a]["site"]["boundsXY_M"]).reshape((2, 2))
    center = floor.mean(0)
    blocks = [
        np.asarray(r["boundsM"])[:, :2] - center
        for k, r in rows.items()
        if k not in pose
    ]
    blocks.extend(np.asarray([s["minM"], s["maxM"]])[:, :2] - center for s in protected)
    places = intervals(np.ptp(floor, axis=0) / 2, (high - low) / 2, blocks)
    return dict(
        poses=pose,
        facing=mode,
        side=side,
        gapM=gap,
        offsetM=offset,
        ranges={
            "r" + str(i + 1): (np.array(p) + center).round(5).tolist()
            for i, p in enumerate(places[:36])
        },
    )


def place(plan, op):
    region = op.get("region")
    uv = op.get("uv")
    require(
        isinstance(region, str) and region in plan["ranges"] and vector(uv, 2, 0, 1),
        "请明确选择有效 region 与区间内 uv 两数",
    )
    low, high = np.array(plan["ranges"][region])
    center = low + (high - low) * uv
    return [
        dict(id=k, turn=p["turn"], xyM=(center + p["relativeM"]).round(6).tolist())
        for k, p in plan["poses"].items()
    ]


def retained_side(proof, support):
    """Transform the measured installation axis into the current WIR pose."""
    original = proof.get("taggedSide") or proof["observation"].get("useSide", "unknown")
    delta = np.degrees(support["yawRad"]) - proof["angle"]
    quarter = round(delta / 90)
    require(abs(delta - quarter * 90) < 1e-4, "当前角度无法复用原使用面观察")
    return rotated(original, (quarter % 4) * 90)


def bind(work, value, pool, results):
    stamps = bridge.stamp(value)
    objs = table(value.data["objects"])
    accepted = {r["proof"]["objectId"]: r["proof"] for r in results if r["accepted"]}
    rows, stock = {}, {}
    for key, r in pool.items():
        if r["path"]:
            continue
        owner = r["owner"]
        row = deepcopy(r)
        row["site"]["scene"] = stamps
        row["front"] = "unknown"
        row["frontSource"] = "unverified"
        if owner in accepted:
            proof = accepted[owner]
            obj = objs[owner]
            ext = obj["geometry"]["external"]
            rev = ext["revision"]
            require(
                proof["mesh"] == obj["assetRef"]
                and proof["version"] == rev["version"]
                and ext.get("primary"),
                "主体版本变化",
            )
            row.update(
                newInstance=rev["instance"],
                frontSource="stock-axis" if proof.get("taggedSide") else "local-Q",
                sourceMesh=proof["mesh"],
                front=retained_side(proof, ext["support"]),
            )
            stock[owner] = (
                proof["mesh"],
                work.catalog.resolve(rev["instance"], rev["version"])[2],
            )
        rows[key] = row
    return rows, stock


def improve(work, value, pool, results):
    from .assetlib_primary import checked
    from .room_studio import Studio

    if (
        work.run.approved_changes
        or not 2 <= sum(r["path"] is None for r in pool.values()) <= 20
    ):
        return value, {}
    try:
        rows, stock = bind(work, value, pool, results)
        return Studio(work, value, rows, stock).run_trials()
    except (Invalid, OSError) as exc:
        return value, dict(
            version="RoomStudio-5",
            source=bridge.stamp(value),
            accepted=False,
            reason=checked(work.run)(exc),
        )
