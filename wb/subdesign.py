"""Subdivision-1. E owns a rectangular strip in building-local metres, +Z up."""

from . import interiors
from .common import canonical, digest, fields, number, require, uid
from .parametric.kit import COLORS

FACES = ("plain", "crown", "book", "cross", "gear", "shield", "scales")
FIXTURES = ("desk", "archive", "bed", "altar", "empty", "fireplace")
STRATEGY = """
除基础字段外增加 strategy={"importance":"standard","facade":"plain","delegate":[1,2]}。
strategy 可加 elevation 选择立面深化构造，学院与古典建筑用 pilasters 分段壁柱，办公楼用 fins 遮阳竖翼，高科技夜景用 illuminated 发光饰带，简洁外观用 plain。地标建议选用深化构造。依据用户要求、语义重要性和重复数独立决定：background 配角简化，standard 常规，landmark 地标必须有语义立面。
facade 为顶层双幅徽旗，普通建筑一律 plain 素面。只有明确需要徽旗才选 crown 王冠、book 书卷、cross 医疗、gear 齿轮、shield 盾徽、scales 秤。地标也可选 plain 配合 elevation。外观限定时 rooms=[] 且 delegate=[]。
有内部时用 rooms 规定楼层主题，并在 delegate 列出需要下级 E 规划细分房间的层号(1起)。重要建筑默认深入设计，有明确分室要求必须委派。只需大通间的楼层自行完成。宽至少6米，进深至少7米才能分室。"""
SUBDIVIDE = """你是父级委派的空间设计 E。按 brief、楼层主题和用户要求，在指定净区内从西到东分配功能。
返回 {"rooms":[{"name":"档案室","weight":2,"fixture":"archive","color":"oak","delegate":false},{"name":"研究室","weight":3,"fixture":"desk","color":"teal","delegate":true}]}。
1至maxRooms间，weight为相对宽度1至10，系统预留每间至少2.4m，余下按权分配。南侧自带公共走廊，门洞自动对齐。
fixture 选 desk 书桌、archive 书库、bed 床、fireplace 壁炉、altar 展台、empty 留空，color 选材质表。
你自行判断是否继续委派重要分区给更小的 E 精细设计。canDelegate为false或只有一间时禁止继续委派。不得重复划分无关空间。"""


def strategy(raw, plan, size, *, measured=False, infill=False):
    fields(
        raw, "importance facade delegate" + (" elevation" if "elevation" in raw else "")
    )
    require(
        raw.get("elevation", "plain") in ("plain", "pilasters", "fins", "illuminated"),
        "外立面构造未登记",
    )
    levels = raw["delegate"]
    require(
        raw["importance"] in ("background", "standard", "landmark")
        and raw["facade"] in FACES
        and (
            raw["importance"] != "landmark"
            or raw["facade"] != "plain"
            or raw.get("elevation", "plain") != "plain"
        ),
        "重要程度或立面标志无效",
    )
    require(
        isinstance(levels, list)
        and all(type(i) is int and 1 <= i <= len(plan["rooms"]) for i in levels)
        and len(set(levels)) == len(levels)
        and (
            not levels
            or (
                interiors.can_partition(size, plan["levels"], infill=infill)
                if measured
                else size[1] >= 7
            )
        ),
        "委派楼层须属于已规划的内部，并满足分室的最小净区",
    )
    return raw


def validate_leaf(room):
    require(
        isinstance(room["name"], str)
        and 0 < len(room["name"].strip()) <= 32
        and (
            room["fixture"] in FIXTURES
            or ("suite" in room and room["fixture"] in interiors.KITS)
        )
        and isinstance(room["color"], str)
        and room["color"] in COLORS,
        "房间用途或材质无效",
    )


def layout(
    run, propose, task, owner, text, item, plan, levels, prior, pitch, replan=None
):
    """A completed branch delivers only its validated plan digest to the parent."""
    result = {}
    half = (item["size"][0] - 1.16) / 2
    depth = item["size"][1] - 1.16
    west = plan["stairs"] == "west"
    # Fixed clearance for either stair repair pass. Access via south gallery.
    left, right = -half + 0.10 + 2.06 * west, half - 0.10 - 2.06 * (not west)
    bottom, top = -depth / 2 + 1.65, depth / 2 - 0.15
    if wings := item.get("publicWings"):
        left, bottom, right, top = interiors.space(
            item["size"], plan["stairs"], plan["levels"]
        )
        bottom += wings["projectionM"]

    def visit(parent, anchor, key, goal, x0, x1, level):
        t = run.part(parent, anchor, key, goal)
        scope = next(iter(t.scope))
        limit = min(4, int((x1 - x0 + 1e-7) / 2.4))

        def check(r):
            fields(r, "rooms")
            rows = r["rooms"]
            require(isinstance(rows, list) and 1 <= len(rows) <= limit, "房间数量超限")
            for row in rows:
                fields(row, "name weight fixture color delegate")
                validate_leaf(row)
                if row["delegate"] is True and (
                    len(rows) == 1
                    or t.depth >= 6
                    or (not key.startswith("level") and row["name"] == goal)
                ):
                    row["delegate"] = False
                    run.log(
                        "local_repair",
                        task=t.id,
                        reason="重复或未缩小的委派",
                        change="保留房间用途，由本级 E 完成",
                    )
                require(
                    number(row["weight"], 1, 10)
                    and type(row["delegate"]) is bool
                    and (not row["delegate"] or len(rows) > 1 and t.depth < 6),
                    "委派范围须严格缩小且不能超过深度",
                )
            require(
                key.startswith("level")
                or all(not r["delegate"] or r["name"] != goal for r in rows),
                "不得向下重复委派相同任务",
            )
            return rows

        rows = propose(
            run,
            "E",
            "delegate",
            SUBDIVIDE,
            dict(
                intent=text
                if key.startswith("level")
                else "只细化父级分配的"
                + goal
                + "。禁止重复整层布局、加入其他功能或再委派同名房间。",
                assigned=goal,
                building=item["name"],
                level=level,
                theme=plan["rooms"][level - 1],
                regionM=[x0, bottom, x1, top],
                heightM=pitch - 0.16,
                maxRooms=limit,
                canDelegate=t.depth < 6,
                colors=list(COLORS),
            ),
            check,
            t,
        )
        extra = (x1 - x0 - 2.4 * len(rows)) / sum(row["weight"] for row in rows)
        start = x0
        children = []
        for i, row in enumerate(rows, 1):
            end = (
                x1 if i == len(rows) else round(start + 2.4 + extra * row["weight"], 6)
            )
            part = f"room{i}"
            if row["delegate"]:
                children.extend(visit(t, scope, part, row["name"], start, end, level))
            else:
                children.append(
                    dict(
                        # The prototype owner may itself be a delegated scope.
                        id=scope.removeprefix(owner + "/") + "/" + part,
                        boundsM=[start, bottom, end, top],
                        name=row["name"],
                        fixture=row["fixture"],
                        color=row["color"],
                        **({"perimeter": "Facade-1"} if wings else {}),
                    )
                )
            start = end
        require(
            children[0]["boundsM"][0] == x0
            and children[-1]["boundsM"][2] == x1
            and all(
                a["boundsM"][2] == b["boundsM"][0]
                for a, b in zip(children, children[1:])
            ),
            "父级分室接口不连续",
        )
        run.deliver(t, t.brief(), {scope: digest(canonical(children))}, uid())
        return children

    for i in levels:
        key = "level" + str(i)
        old = prior.get("subdivision", {}).get(key) if prior else None
        if (
            old
            and i != replan
            and prior["plan"]["stairs"] == plan["stairs"]
            and prior["plan"]["rooms"][i - 1] == plan["rooms"][i - 1]
        ):
            result[key] = old
        else:
            result[key] = visit(
                task, owner, key, item["name"] + f" · 第{i}层", left, right, i
            )
    return result


def furnish(c, rooms, z):
    """Room partitions with a clear doorway, shared gallery and independent furniture."""
    h = c.pitch - 0.16
    c.counts["rooms"] += len(rooms)
    for i, r in enumerate(rooms):
        c.index.start_room(r)
        room_start = len(c.cells)
        if "entrySlots" in r:
            start = len(c.cells)
            interiors.furnish(c, r, z)
            if r.get("extras"):
                from .furnishing import place

                place(c, r, z, start)
            c.room_parts[r["id"]] = list(range(start, len(c.cells)))
            continue
        a, b, d, e = r["boundsM"]
        x, y = (a + d) / 2, (b + e) / 2
        w = d - a
        col = r["color"]

        reverse = r.get("northDoor", False)

        def box(tool, mat, u, v, dz, sx, sy, sz, mirror=b + e if reverse else None):
            if mirror is not None:
                v = mirror - v
            c.box(tool, mat, u, v, z + dz, sx, sy, sz)

        opening = r.get("opening", "door")
        # Only the public, entrance-facing edge of an open shop bay is low.
        # Keep the corridor, furniture margins and the other rooms intact.
        low_edge = None
        if (
            reverse
            and c.layer == "level1"
            and opening == "open"
            and c.frontage.get("mode") == "retail"
            and "altar" in [r["fixture"], *r.get("suite", [])]
        ):
            low_edge = next((v for v in (a, d) if abs(v) == 0.9), None)

        def exterior(edge, room=r):
            # The bar has a 0.32 m perimeter wall and a 0.12 m floor margin.
            # Retained shells have their own margin. Never open the stair side.
            margin = {"Daylight-1": 0.22, "Facade-1": 0.71}.get(room.get("perimeter"))
            return room.get("wingSide") or (
                margin is not None and abs(edge) >= c.size[0] / 2 - margin
            )

        for edge in [a, d] if r.get("firstInRow", not i) else [d]:
            if exterior(edge):
                continue
            if edge == d and r.get("sharedAisle"):
                # Adjacent departments share a through route and a structural
                # beam. Remaining piers stay in the partition's clearance strip.
                box("header", col, edge, y, h - 0.21, 0.1, e - b, 0.42)
                for point in (b + 0.3, y, e - 0.3):
                    box(
                        "partition",
                        "cream",
                        edge,
                        point,
                        (h - 0.42) / 2,
                        0.1,
                        0.6,
                        h - 0.42,
                    )
                continue
            wall_height = 0.76 if edge == low_edge else h
            box(
                "partition", "cream", edge, y, wall_height / 2, 0.10, e - b, wall_height
            )
            if edge == low_edge:
                box("coping", col, edge, y, 0.80, 0.10, e - b, 0.08)
                box("header", col, edge, y, h - 0.14, 0.10, e - b, 0.28)
        # Clip front wall to avoid jamb and adjacent partition overlap.
        gap = 2.4 if opening == "wide" else 1.04
        for s in () if opening == "open" else (-1, 1):
            box(
                "partition",
                "cream",
                x + s * (w - 0.1 + gap) / 4,
                b + 0.05,
                h / 2,
                (w - 0.1 - gap) / 2,
                0.10,
                h,
            )
        if opening != "open":
            box("header", col, x, b + 0.05, (h + 2.1) / 2, gap, 0.10, h - 2.1)
        elif r.get("publicBay"):
            box("header", col, x, b + 0.05, h - 0.36, w - 0.1, 0.10, 0.72)
            box("sign", "brass", x, b - 0.018, h - 0.66, w - 0.2, 0.036, 0.06)
        door, side = (e, -1) if reverse else (b, 1)
        c.rays.append(
            ["room", (x, door - side * 0.12, z + 1.4), (x, door + side * 0.4, z + 1.4)]
        )
        # Low rear screen leaves a maintenance gap at the facade.
        daylight_edge = r.get("perimeter") == "Daylight-1" and (
            abs(b if reverse else e) >= c.size[1] / 2 - 0.26
        )
        rear = h if c.sheltered and opening != "open" and not daylight_edge else 0.76
        box("wainscot", col, x, e - 0.05, rear / 2, w - 0.10, 0.1, rear)
        start = len(c.cells)
        kind = r["fixture"]
        # Keep the doorway, stairs and side passages clear even in narrow rooms.
        for edge, u in ((a, a + 0.085), (d, d - 0.085)):
            if exterior(edge):
                continue
            shared = (
                r.get("sharedAisle")
                if edge == d
                else i > 0 and rooms[i - 1].get("sharedAisle")
            )
            if not shared:
                box("skirting", "walnut", u, y + 0.05, 0.09, 0.07, e - b - 0.3, 0.18)
            if edge != low_edge:
                box("frieze", col, u, y + 0.05, h - 0.17, 0.07, e - b - 0.3, 0.21)
        if opening != "open":
            for s in (-1, 1):
                box(
                    "doorcase",
                    "walnut",
                    x + s * (gap / 2 + 0.05),
                    b - 0.03,
                    1.05,
                    0.1,
                    0.06,
                    2.1,
                )
            box("doorcase", "walnut", x, b - 0.03, 2.18, gap + 0.24, 0.06, 0.16)
        if "suite" in r:
            interiors.furnish(c, r, z)
            if r.get("extras"):
                from .furnishing import place

                place(c, r, z, start)
            c.room_parts[r["id"]] = list(range(start, len(c.cells)))
            if r.get("finishVersion"):
                from .room_finish import furnish as finish_room

                finish_room(c, r, z, room_start)
            continue
        sites = [(x, y)]
        if kind in ("archive", "desk") and e - b >= 8:
            sites.extend((x, y + s * (e - b) * 0.29) for s in (-1, 1))
            if w >= 7:
                sites.extend(
                    (x + s * w * 0.32, y + t * (e - b) * 0.22)
                    for s in (-1, 1)
                    for t in (-1, 1)
                )
        if kind in ("archive", "desk") and r.get("layout") in ("rows", "paired"):
            # Two clear lateral aisles, with wider gaps between successive rows.
            cols = min(
                3 if r["layout"] == "rows" else 2, max(1, int((w - 0.24) / 2.56))
            )
            rows = min(
                4, max(1, int((e - b - 0.7) / (2.5 if kind == "desk" else 2.05)))
            )
            sites = [
                (
                    a + 0.12 + (i + 0.5) * (w - 0.24) / cols,
                    b + 0.4 + (j + 0.5) * (e - b - 0.7) / rows,
                )
                for j in range(rows)
                for i in range(cols)
            ]
        if kind in ("archive", "desk") and r.get("layout") not in ("rows", "paired"):
            sites = sites[: c.repeat_limits.get(c.layer)]
        if kind == "altar" and w >= 5 and e - b >= 6:
            for s in (-1, 1):
                for t in (-1, 1):
                    u, v = x + s * (w / 2 - 0.78), y + t * (e - b) * 0.26
                    c.index.item("exhibit")
                    box("plinth", "stone", u, v, 0.46, 0.82, 0.82, 0.92)
                    box("plinth", col, u, v, 0.98, 0.91, 0.91, 0.12)
                    box("exhibit", "patina", u, v, 1.39, 0.55, 0.55, 0.70)
        for x, y in sites:
            if kind == "empty":
                continue
            c.index.item({"archive": "rack", "altar": "display_dais"}.get(kind, kind))
            if kind == "archive":
                for s in (-1, 1):
                    box("shelf", col, x + s * 0.8, y, 1.02, 0.08, 0.45, 2.04)
                for j in range(5):
                    box("shelf", col, x, y, 0.06 + j * 0.45, 1.52, 0.45, 0.08)
                    for k in range(9):
                        box(
                            "book",
                            ("teal", "wine", "ochre")[k % 3],
                            x + (k - 4) * 0.16,
                            y,
                            0.25 + j * 0.45,
                            0.14,
                            0.32,
                            0.30,
                        )
                if r.get("detail"):
                    box("cornice_cap", col, x, y, 2.22, 1.74, 0.50, 0.04)
                    box("sign", "brass", x, y - 0.245, 1.85, 0.36, 0.04, 0.13)
                    for s in (-1, 1):
                        box(
                            "frame",
                            "brass",
                            x + s * 0.80,
                            y - 0.24,
                            1.02,
                            0.026,
                            0.03,
                            2.04,
                        )
                    for j in range(5):
                        for k in (-3, 0, 3):
                            box(
                                "spine",
                                "gold",
                                x + k * 0.16,
                                y - 0.165,
                                0.32 + j * 0.45,
                                0.115,
                                0.01,
                                0.026,
                            )
            elif kind == "desk":
                box("desk", col, x, y, 0.76, 1.6, 0.8, 0.08)
                for s in (-1, 1):
                    for t in (-1, 1):
                        box(
                            "leg",
                            "walnut",
                            x + s * 0.71,
                            y + t * 0.32,
                            0.36,
                            0.10,
                            0.10,
                            0.72,
                        )
                desk = c.index.unit
                c.index.item("chair")
                box("chair", col, x, y + 0.84, 0.43, 0.5, 0.46, 0.08)
                box("backrest", col, x, y + 1.04, 0.72, 0.5, 0.06, 0.5)
                for s in (-1, 1):
                    box(
                        "chair",
                        "walnut",
                        x + s * 0.20,
                        y + 0.84,
                        0.195,
                        0.065,
                        0.40,
                        0.39,
                    )
                c.index.unit = desk
                box("folio", "paper", x, y, 0.815, 0.46, 0.32, 0.03)
                if r.get("detail"):
                    c.index.item("lamp")
                    box("base", "brass", x - 0.57, y, 0.825, 0.24, 0.22, 0.05)
                    box("stem", "brass", x - 0.57, y, 1.01, 0.035, 0.035, 0.32)
                    box("shade", "opal", x - 0.57, y, 1.25, 0.32, 0.28, 0.16)
            elif kind == "fireplace":
                box("hearth", "stone", x, y, 0.1, 1.9, 0.9, 0.2)
                for s in (-1, 1):
                    box("masonry", col, x + s * 0.71, y, 0.75, 0.28, 0.66, 1.1)
                box("masonry", "iron", x, y + 0.27, 0.75, 1.14, 0.12, 1.1)
                box("mantel", "walnut", x, y, 1.4, 1.92, 0.76, 0.2)
                for k in range(5):
                    ember_h = 0.26 + 0.1 * (k % 3)
                    box(
                        "ember",
                        "orange" if k % 2 else "red",
                        x + 0.18 * (k - 2),
                        y - 0.05,
                        0.2 + ember_h / 2,
                        0.15,
                        0.22,
                        ember_h,
                    )
            elif kind == "bed":
                box("bed", col, x, y, 0.21, 1.58, 2.1, 0.42)
                box("quilt", "linen", x, y, 0.52, 1.52, 2.04, 0.2)
                box("pillow", "ivory", x, y + 0.7, 0.70, 1.28, 0.48, 0.16)
            elif kind == "altar":
                for dz, sx, sz, mat in [
                    (0.1, 1.36, 0.2, "stone"),
                    (0.6, 0.88, 0.8, col),
                    (1.06, 1.18, 0.12, "brass"),
                ]:
                    box("display_dais", mat, x, y, dz, sx, sx, sz)
        if r.get("extras"):
            from .furnishing import place

            place(c, r, z, start)
        c.room_parts[r["id"]] = list(range(start, len(c.cells)))


# Small reliefs are built as connected, contrasting horizontal runs on a banner.
ICONS = {
    "crown": ("1001001", "1101011", "1111111", "0111110", "0111110"),
    "book": ("1100011", "1110111", "1010101", "1110111", "0011100"),
    "cross": ("0011100", "0011100", "1111111", "0011100", "0011100"),
    "gear": ("0101010", "1111111", "1100011", "1111111", "0101010"),
    "shield": ("1111111", "1011101", "1001001", "0110110", "0011100"),
    "scales": ("0001000", "1111111", "0101010", "1110111", "0011100"),
}


def heraldry(c, panel, step, motif):
    if motif == "plain":
        return
    n = c.p["bays"]
    clear = step - min(step * 0.62, 2.8 if c.p["levels"] == 1 else 1.4) - 0.44
    width = min(clear, 2.5) if n > 1 else min(clear / 2, 2)
    h = min(c.pitch - 0.55, max(1.8, width * 1.8))
    u = step / 2 if n > 1 else step / 2 - width / 2 - 0.05
    z = c.pitch * (c.p["levels"] - 0.5)
    for s in (-1, 1):
        panel(
            "banner",
            "wine" if motif != "book" else "navy",
            s * u,
            0.036,
            z,
            width,
            0.072,
            h,
        )
        for t in (-1, 1):
            panel(
                "binding",
                "gold",
                s * u,
                0.09,
                z + t * (h / 2 - 0.055),
                width,
                0.036,
                0.1,
            )
        for j, line in enumerate(ICONS[motif]):
            for k, pixel in enumerate(line):
                if pixel == "1":
                    panel(
                        "emblem_" + motif,
                        "gold",
                        s * u + (k - 3) * width / 8,
                        0.094,
                        z + (2 - j) * h / 9,
                        width / 8,
                        0.044,
                        h / 9,
                        0.003,
                    )
