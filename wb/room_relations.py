"""Room-local soft constraints inspired by Holodeck, Figs. 7–8. Distances in metres."""

from functools import lru_cache
from math import hypot

from .common import require
from .interior_design import SIZES, accessible

GUIDE = """你负责本层已分配房间之间的独立陈设复核。仅输出 {"links":[["房间id","主体工具键","关系","参照工具键","原文证据"]],"unsupported":[]}。
每间最多四条关系，限同一房间已经列出的两种不同的工具，约束各自第一组。先处理用户原文要求，证据须连续逐字摘录。然后根据房间功能和实际使用补充必要关系，推断的证据一律为空字符串。关系 near 相邻，far 分离，face 主体正面朝向参照，front 主体在参照的正前方，side 主体在参照左右贴近，aligned 共用中心轴。不要为无关工具强加联系。用户说旁边可用 near，面向用 face。未能表达的本层明确物件关系逐字列入 unsupported，不要遗漏。"""
RELATIONS = ("near", "far", "face", "front", "side", "aligned")
FORWARD = {0: (0, -1), 1: (1, 0), -1: (-1, 0), 2: (0, 1)}


def grounded(quote, left, right, requirements, level):
    """A room name or a service capacity is not the second end of a furniture link."""
    named = {
        item["kit"]
        for item in requirements
        if item["level"] == level and item.get("noun") and item["noun"] in quote
    }
    return {left, right} <= named


def design(run, propose, task, text, batch, study, *, site_overview=False):
    rooms = {
        r["id"]: dict(
            name=r["name"],
            # A local, optional addition must not trigger a new model call
            # or be mistaken for a user-requested relationship.
            kits=[r["fixture"], *r["suite"]][
                : r.get("spatialPlan", {}).get("assignedKinds")
            ],
            **(
                dict(
                    doorSide="north" if r["northDoor"] else "south",
                    daylightEdges=r["spatialPlan"]["daylightEdges"],
                    opening=r.get("opening", "door"),
                )
                if r.get("spatialPlan")
                else {}
            ),
            sizeM=[round(r["boundsM"][i + 2] - r["boundsM"][i], 3) for i in (0, 1)]
            if "boundsM" in r
            else None,
        )
        for rows in batch.values()
        for r in rows
        if "entrySlots" not in r
    }
    requirements = [
        v
        for v in study.get("requirements", [])
        if "level" + str(v.get("level")) in batch
    ]
    if not any(len(r["kits"]) > 1 for r in rooms.values()) and len(requirements) < 2:
        return

    def check(reply):
        links = reply.get("links")
        omitted = reply.get("unsupported", [])
        require(
            isinstance(links, list)
            and len(links) <= 4 * len(rooms)
            and isinstance(omitted, list)
            and len(omitted) <= 12
            and all(
                isinstance(q, str) and 0 < len(q) <= 160 and q in text for q in omitted
            ),
            "关系清单或原文不合规",
        )
        found = {}
        for row in links:
            require(
                isinstance(row, list)
                and len(row) == 5
                and all(isinstance(v, str) for v in row),
                "每条关系需五个字符串",
            )
            rid, a, op, b, q = row
            keys = rooms.get(rid, {}).get("kits", [])
            # A generated venue brief is never evidence of a user constraint.
            if site_overview and not requirements and q not in text:
                q = ""
            if not q and a == b and a in keys:
                # An inferred self-link cannot constrain two distinct tools.
                continue
            require(
                a in keys
                and b in keys
                and a != b
                and op in RELATIONS
                and q in text
                and len(q) <= 160,
                f"{rid} 可用工具为 {keys}，请使用同室不同工具键及合法关系，证据逐字摘录。其他楼层全部忽略",
            )
            if q and not grounded(q, a, b, requirements, int(rid.split("/")[0][5:])):
                q = ""
            found.setdefault(rid, []).append([a, op, b, q])
            require(len(found[rid]) <= 4, "每室最多四条关系")
        return found, omitted

    def fallback(exc):
        run.log("room_relations_unavailable", reason=str(exc)[:180])
        return {}, ["本层未取得可验收的物件关系"]

    found, omitted = propose(
        run,
        "E",
        "delegate",
        GUIDE
        + " 原话必须点名两件实物并明确给出两者间的方向或距离关系，才可填证据。并列列举、同房安放、房间内设置一个柜台、活动容量都不表示相邻，推断的联系证据务必留空。"
        + " 只处理 assigned 所列层号。只依据本层 requirements 选择点名工具。同一层以外的要求、任何靠墙要求和数量要求既不列入 links，也不要写入 unsupported。同行布置同类物品由 singleRow 核验，独立分室由 spaces 核验，这两种要求不得列为缺失。若同句另含不支持的关系，只摘录那段原话。",
        dict(
            intent=text,
            assigned=list(batch),
            requirements=requirements,
            rooms=rooms,
            venue=study.get("venue"),
        ),
        check,
        task,
        alternative=fallback,
    )
    for rows in batch.values():
        for r in rows:
            if links := found.get(r["id"]):
                r["relations"] = links
    if omitted:
        study["relationUnsupported"] = list(
            dict.fromkeys([*study.get("relationUnsupported", []), *omitted])
        )


def footprint(row):
    k, x, y, t = row
    w, d = SIZES[k]
    if abs(t) == 1:
        w, d = d, w
    return (x - w / 2, y - d / 2, x + w / 2, y + d / 2), k, t


def measure(op, a, b):
    (l, f, r, t), _, turn = a
    (u, v, s, q), _, other = b
    dx = (u + s - l - r) / 2
    dy = (v + q - f - t) / 2
    gap = hypot(max(0, u - r, l - s), max(0, v - t, f - q))
    fx, fy = FORWARD[turn]
    bx, by = FORWARD[other]
    distance = max(0.001, hypot(dx, dy))
    along = fx * dx + fy * dy
    toward = -(bx * dx + by * dy)
    # A spectator faces the projected picture area, not a single point.
    # Use the nearest edge of the visible front and reject turned-away seats.
    face = along >= 0.90 * distance
    if (a[1] in ("audienceBank", "audienceRow") and b[1] == "cinemaScreen") or (
        a[1] == "audienceBank" and b[1] in ("proscenium", "stage")
    ):
        half_span = ((s - u) if fy else (q - v)) / 2
        cross = max(0, abs(fy * dx - fx * dy) - half_span)
        face = (fx, fy) == (-bx, -by) and along > 0 and cross <= along
    passed = dict(
        near=gap <= 1.2,
        far=gap >= 2,
        aligned=min(abs(dx), abs(dy)) <= 0.32,
        face=face,
        front=toward >= 0.90 * distance,
        side=gap <= 1.2 and abs(toward) <= 0.38 * distance,
    )[op]
    return bool(passed), round(gap, 3)


def clear(rect, obstacles):
    l, f, r, t = rect
    return all(
        r + 0.17 <= u or l >= s + 0.17 or t + 0.17 <= v or f >= q + 0.17
        for u, v, s, q in obstacles
    )


def candidates(width, depth, mode, current, ref):
    k, x, y, t = current
    (u, v, s, q), _, _ = footprint(ref)
    for turn in (t, 0, 1, -1, 2):
        w, d = SIZES[k]
        if abs(turn) == 1:
            w, d = d, w
        left, right = 0.2 + w / 2, width - 0.2 - w / 2
        low, high = 0.22 + d / 2, depth - 0.22 - d / 2
        for px in dict.fromkeys(
            (x, (u + s) / 2, u - 0.6 - w / 2, s + 0.6 + w / 2, left, right)
        ):
            for py in dict.fromkeys(
                (y, (v + q) / 2, v - 0.8 - d / 2, q + 0.8 + d / 2, low, high)
            ):
                if not (left <= px <= right and low <= py <= high):
                    continue
                if (
                    mode in ("paired", "perimeter")
                    and width >= 5.5
                    and py - d / 2 < depth - 2.45
                    and abs(px - width / 2) < w / 2 + 0.56
                ):
                    continue
                yield k, px, py, turn


@lru_cache(maxsize=256)
def solve(bounds, north, mode, rows, anchors, links):
    """Bounded DFS over whole layouts. Never drop a group or move a wall anchor."""
    a, b, d, e = bounds
    w, h = d - a, e - b
    start = tuple((k, x - a, e - y if north else y - b, t) for k, x, y, t in rows)
    index = {r[0]: i for i, r in reversed(list(enumerate(start)))}
    locked = {k for k, wall in anchors if wall != "any"}
    edges = [
        (index[k], op, index[v], bool(q))
        for k, op, v, q in links
        if k in index and v in index
    ]

    def score(state):
        rects = list(map(footprint, state))
        return sum(
            (10 if explicit else 1)
            for i, op, j, explicit in edges
            if measure(op, rects[i], rects[j])[0]
        )

    best = start
    value = score(start)
    maximum = sum(10 if x[-1] else 1 for x in edges)
    visited = {start}
    budget = 48

    def visit(state, depth):
        nonlocal best, value, budget
        if depth >= 3 or budget <= 0 or value >= maximum:
            return
        rects = list(map(footprint, state))
        options = {}
        for i, op, j, _ in edges:
            if measure(op, rects[i], rects[j])[0]:
                continue
            for k, m in ((i, j), (j, i)):
                if state[k][0] in locked:
                    continue
                obstacles = [r[0] for n, r in enumerate(rects) if n != k] + [
                    (w / 2 - 0.7, 0, w / 2 + 0.7, 1.5)
                ]
                for r in candidates(w, h, mode, state[k], state[m]):
                    trial = state[:k] + (r,) + state[k + 1 :]
                    if (
                        trial in visited
                        or trial in options
                        or not clear(footprint(r)[0], obstacles)
                    ):
                        continue
                    if not measure(op, footprint(trial[i]), footprint(trial[j]))[0]:
                        continue
                    distance = hypot(state[k][1] - r[1], state[k][2] - r[2])
                    options[trial] = (
                        -score(trial),
                        distance + 0.15 * (r[3] != state[k][3]),
                    )
        branches = 0
        for trial in sorted(options, key=options.get):
            if budget <= 0 or value >= maximum or branches >= 4:
                break
            if trial in visited:
                continue
            visited.add(trial)
            budget -= 1
            if not accessible(w, h, list(map(footprint, trial))):
                continue
            branches += 1
            if score(trial) > value:
                best, value = trial, score(trial)
            visit(trial, depth + 1)

    visit(start, 0)
    return tuple((k, x + a, e - y if north else b + y, t) for k, x, y, t in best)


def audit(c, units):
    """Measure realized group bounds after overrides in door-relative coordinates."""
    from .interior_design import placements

    physical = {u["path"]: u for u in units}
    checks = []
    for rooms in c.subdivision.values():
        for r in rooms:
            if not r.get("relations"):
                continue
            a, b, d, e = r["boundsM"]
            cap = c.repeat_limits.get(r["id"].split("/")[0], 16)
            actual = {}
            for k, _, _, turn in placements(r, cap):
                if k in actual:
                    continue
                group = physical.get(r["id"] + "/" + k + "1")
                if not group:
                    continue
                g = group["gaps"]
                f, t = g["south"], e - b - g["north"]
                if r["northDoor"]:
                    f, t = e - b - t, e - b - f
                actual[k] = ((g["west"], f, d - a - g["east"], t), k, turn)
            for k, op, v, q in r["relations"]:
                passed, gap = (
                    measure(op, actual[k], actual[v])
                    if k in actual and v in actual
                    else (False, None)
                )
                checks.append(
                    dict(
                        room=r["id"],
                        subject=k,
                        relation=op,
                        reference=v,
                        quote=q,
                        gapM=gap,
                        passed=passed,
                    )
                )
    return checks
