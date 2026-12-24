"""User furniture requirements and measured placements. Building-local XY in metres."""

import re
from collections import Counter, defaultdict

from .common import fields, require
from .interior_design import SIZES

GUIDE = """只依据原话 intent，独立核对本栋用户明确要求的实物。不可从房间用途或常识推断物品。只返回
{"items":[{"clause":1,"noun":"实物原文","kit":"工具英文键","count":1,"exact":true,"level":1,"room":"","anchor":"any"}],"unsupported":[]}。
clause 是 clauses 中包含该物件的分句编号。noun 逐字摘录实物名，不含数量。禁止把建筑、房间、功能、风格当成家具。
每个点名实物一行。原话有明确数量时 exact=true，至少、若干或未指定数量为 false，count 填组数或下限，默认1。
level 从1起，结合上下文的楼层和房间确定。room 填指明的房间名原文，无指定用空串。anchor 仅限 any、east、west、north、south（靠对应墙）、entrance（建筑总入口旁，首层，room 为空）。
未指定位置填 any。工具不支持、无法表达的相对关系和特殊位置在 unsupported 逐条摘录原文，不能假称已实现。只提到房间名或要求丰富陈设，不代表有点名物件。无要求时两个数组都为空。"""


def extract(run, propose, task, text, name, floors, kits):
    clauses = {
        str(i): s
        for i, s in enumerate(
            (v.strip() for v in re.split(r"[，,。；;！？\n]", text) if v.strip()), 1
        )
    }

    def check(data):
        fields(data, "items unsupported")
        omitted = data["unsupported"]
        require(
            isinstance(omitted, list)
            and len(omitted) <= 24
            and all(
                isinstance(s, str) and 0 < len(s) <= 200 and s in text for s in omitted
            ),
            "未支持项须逐字摘录",
        )
        rows = data["items"]
        require(isinstance(rows, list) and len(rows) <= 24, "实物最多24项")
        found = []
        for row in rows:
            fields(row, "clause noun kit count exact level room anchor")
            clause = clauses.get(str(row["clause"]), "")
            noun, room, anchor = row["noun"], row["room"], row["anchor"]
            require(
                isinstance(noun, str)
                and 0 < len(noun.strip()) <= 48
                and noun in clause
                and isinstance(room, str)
                and len(room) <= 32
                and room in text
                and isinstance(row["kit"], str)
                and row["kit"] in kits
                and type(row["count"]) is int
                and 1 <= row["count"] <= 200
                and type(row["exact"]) is bool
                and type(row["level"]) is int
                and 1 <= row["level"] <= len(floors)
                and anchor in ("entrance", "any", "east", "west", "north", "south"),
                "逐字摘录原分句中的物件，核对房间、工具、楼层、方位、整数数量与 exact 布尔值",
            )
            if anchor == "entrance":
                row.update(level=1, room="")
            row.pop("clause")
            if dict(row, quote=clause) not in found:
                found.append(dict(row, quote=clause))
        return found, omitted

    def incomplete(exc):
        run.log("furniture_brief_incomplete", task=task.id, reason=str(exc)[:180])
        return [], ["未取得可核对的实物清单，请检查室内陈设"]

    return propose(
        run,
        "E",
        "delegate",
        GUIDE.replace(
            "无法表达的相对关系和特殊位置", "无法表达的特殊位置（垂直叠放等）"
        )
        + " 同室两件不同工具间的相邻、分离、并排、对齐、面向、正前方由后续专人复核，均列入 items，anchor 按实际墙面要求或 any，禁止写入 unsupported。楼层一直沿用至出现新楼层。"
        if getattr(getattr(run, "model", None), "room_relations", False)
        else GUIDE,
        dict(intent=text, building=name, clauses=clauses, floors=floors, kits=kits),
        check,
        task,
        alternative=incomplete,
    )


def entrance(study, bounds):
    """Reserve a strip beside the main door, leaving the original gallery behind."""
    a, b, d, e = bounds
    slots = []
    free = {-1: -a - 1.55, 1: d - 1.55}
    depth = 0
    for row in study.get("requirements", []):
        if row.get("anchor") != "entrance":
            continue
        kind = row["kit"]
        width, h = SIZES[kind]
        if e - b - h - 0.30 < 4.8:
            continue
        for _ in range(min(2, row["count"])):
            if not free or width > max(free.values()):
                break
            side = max(free, key=free.get)
            x = side * (1.55 + width / 2)
            slots.append([kind, x, b - 1.41 + h / 2, 2])
            del free[side]
            depth = max(depth, h + 0.30)
    if not slots:
        return bounds, None
    kinds = Counter(s[0] for s in slots)
    return [a, round(b + depth, 6), d, e], dict(
        id="level1/entry",
        name="入口两侧",
        boundsM=[a, b - 1.65, d, b - 1.65 + depth],
        opening="open",
        color="walnut",
        fixture=slots[0][0],
        suite=list(kinds)[1:],
        quantities=list(kinds.values()),
        northDoor=False,
        arrangement="perimeter",
        entrySlots=slots,
        technology=study["technology"],
    )


def assign(rooms, rows, level):
    """Reserve requested groups first. Keep independent uses of a kit in other rooms."""
    scoped = [v for v in rows if "anchor" in v]
    exclusive = {r["kit"] for r in scoped if r["exact"] and r["anchor"] == "entrance"}
    wants = defaultdict(list)
    for r in scoped:
        if r["level"] != level or r["anchor"] == "entrance":
            continue
        candidates = [room for room in rooms if r["room"] in room["name"]]
        if candidates:
            target = max(
                candidates,
                key=lambda x: (
                    x["name"] == r["room"],
                    r["kit"] in [x["fixture"], *x["suite"]],
                ),
            )
            wants[target["id"]].append(r)
    for room in rooms:
        needed = wants[room["id"]]
        if not needed and not exclusive:
            continue
        current = Counter()
        for k, n in zip([room["fixture"], *room["suite"]], room["quantities"]):
            if k not in exclusive:
                current[k] += n
        counts = Counter()
        anchors = []
        for r in needed:
            counts[r["kit"]] += r["count"]
            anchors.extend([[r["kit"], r["anchor"]]] * min(16, r["count"]))
        locked = {r["kit"] for r in needed if r["exact"]}
        for k, n in current.items():
            if k not in locked:
                counts[k] = max(counts[k], n)
        if not counts:
            # Preserve a usable draft when the designer specified nothing else.
            continue
        if len(counts) > 4 or sum(counts.values()) > 16:
            continue
        room.update(
            fixture=next(iter(counts)),
            suite=list(counts)[1:],
            quantities=list(counts.values()),
        )
        if anchors:
            room["anchors"] = anchors


def units(c):
    """Recompute group bounds from built components including local overrides."""
    for level, rooms in c.subdivision.items():
        for room in rooms:
            groups = defaultdict(list)
            for i in c.room_parts.get(room["id"], ()):
                key = c.index.paths[i][len(room["id"]) + 1 :].split("/")[0]
                groups[key].append(c.cells[i])
            a, b, d, e = room["boundsM"]
            for key, parts in groups.items():
                x, y = [min(v[j] - v[j + 3] / 2 for v in parts) for j in (3, 4)]
                u, v = [max(t[j] + t[j + 3] / 2 for t in parts) for j in (3, 4)]
                kind = key.rstrip("0123456789")
                if kind == "extra":
                    kind = c.index.nodes[room["id"] + "/" + key]["kind"]
                    if kind == "rack":
                        kind = "archive"
                yield dict(
                    path=room["id"] + "/" + key,
                    kit=kind,
                    level=int(level[5:]),
                    room=room["name"],
                    gaps=dict(west=x - a, east=d - u, north=e - v, south=y - b),
                    entrance=level == "level1"
                    and "entrySlots" in room
                    and y + c.y <= 0.55
                    and 1.45 <= min(abs(x), abs(u)) <= 2
                    and x * u > 0,
                )


def measure(c, rows):
    """Match one physical group at most once, most specific requirements first."""
    rows = [r for r in rows if "anchor" in r]
    actual = list(units(c)) if rows else []
    used = set()
    checks = []
    for r in sorted(rows, key=lambda row: (row["anchor"] == "any", not row["room"])):
        kind, anchor = r["kit"], r["anchor"]
        all_units = [v for v in actual if v["kit"] == kind]
        in_scope = [
            v for v in all_units if v["level"] == r["level"] and r["room"] in v["room"]
        ]
        matches = [
            v["path"]
            for v in in_scope
            if v["path"] not in used
            and (
                anchor == "any"
                or (anchor == "entrance" and v["entrance"])
                or v["gaps"].get(anchor, 99) <= 0.4
            )
        ]
        hits = matches[: r["count"]]
        used.update(hits)
        limit = sum(
            t["count"]
            for t in rows
            if t["kit"] == kind
            and (
                anchor == "entrance"
                or t["level"] == r["level"]
                and t["room"] == r["room"]
            )
        )
        count = len(all_units if anchor == "entrance" else in_scope)
        checks.append(
            dict(
                quote=r["quote"],
                kit=kind,
                level=r["level"],
                room=r["room"],
                anchor=anchor,
                count=r["count"],
                matched=hits,
                total=len(all_units),
                excess=max(0, count - limit) if r["exact"] else 0,
                passed=len(hits) == r["count"] and (not r["exact"] or count <= limit),
            )
        )
    return checks


def report(c, recipe, run):
    relations = []
    if any(r.get("relations") for rows in c.subdivision.values() for r in rows):
        from .room_relations import audit

        relations = audit(c, units(c))
        recipe["evidence"]["relationChecks"] = relations
        for link in relations:
            if link["quote"] and not link["passed"]:
                run.warnings.append("未满足室内关系 · " + link["quote"])
    study = recipe.get("interiorStudy", {})
    checks = measure(c, study.get("requirements", []))
    if checks:
        recipe["evidence"]["furnitureChecks"] = checks
    for row in checks:
        if not row["passed"]:
            run.warnings.append(
                f"原要求「{row['quote']}」位置或数量有偏差，符合 {len(row['matched'])}/{row['count']} 组，全栋同类 {row['total']} 组"
            )
    for note in dict.fromkeys(
        [*study.get("unsupported", []), *study.get("relationUnsupported", [])]
    ):
        matched = [r for r in checks if r["quote"] == note]
        wall_only = (
            note in study.get("relationUnsupported", [])
            and note not in study.get("unsupported", [])
            and len(matched) == 1
            and matched[0]["anchor"] in ("east", "west", "north", "south")
            and matched[0]["passed"]
        )
        if wall_only or any(r["quote"] == note and r["passed"] for r in relations):
            continue
        run.warnings.append("未能核对室内要求 · " + note)
