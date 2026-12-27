"""StreetLife-2. Open rooms and shop equipment inside street lots. Local metres."""

from . import trade_floor
from .common import fields, require
from .composition import street_brief

VERSION = "StreetLife-2"
GUIDE = """你负责本户单层沿街店的操作设备。判断确认稿和原话是否适合单间开放经营。返回 {"use":"none"} 表示不适用。明确要求空壳、独立分室、楼上用途、多层、无法容纳的明确数量、没有合适设备时选 none。匹配时须落实设备，不能仅靠招牌。返回 {"use":"wash","line":4,"side":"left","waiting":2,"pickup":true,"quote":"用途原文"}。
use 按实际活动选 wash 洗涤滚筒、折衣台和布草，repair 小件维修台、夹具及工具，parcel 收发件货架、包裹和打包台。三类都提供进门等候座和对应操作桌。line 为主设备数，1 到 maxLine，按设备实际尺度安排，勿把不同店铺的设备互换。side 主设备沿进门后 left 或 right 墙，另一侧留作等候和工作。waiting 为 1 至 maxSeats 的座位数。pickup 是否增加交接柜。若要求前部交接或临街接待，另加 handoff 为 front，后部则为 rear。quote 为本店 name 或 detail 中说明用途的连续原文。"""


def limits(size):
    w, d, _ = size
    if w < 6.8 or d < 5.5:
        return None
    return dict(
        maxLine=min(10, int((d - 2.42) / 0.92)), maxSeats=min(5, int((d - 3.75) / 0.64))
    )


def select(run, task, row, item, text, propose):
    budget = limits(row["sizeM"])
    craft = getattr(getattr(run, "model", None), "trade_floor", False)
    if (
        not budget
        or row["mode"] not in ("work", "retail")
        or (not craft and row["goods"] not in ("none", "drums"))
    ):
        return

    if (
        getattr(getattr(run, "model", None), "street_design", False)
        and row.get("brief", {}).get("operation") == "goods"
    ):
        from . import shop_program

        plan = shop_program.select(run, task, row, item, text, propose)
        if plan:
            row["fitout"] = plan
            row["goods"] = "none"
        return
    if craft:
        budget.update(trade_floor.capacity(row["sizeM"]))

    def service(r):
        fields(
            r,
            "use line side waiting pickup quote"
            + (" handoff" if "handoff" in r else ""),
        )
        require(
            r.get("handoff", "rear") in ("front", "rear"), "handoff 选 front 或 rear"
        )
        require(
            r["use"] in ("wash", "repair", "parcel")
            and r["side"] in ("left", "right")
            and type(r["pickup"]) is bool,
            "核对 use、side 和 pickup",
        )
        for k, b in (("line", "maxLine"), ("waiting", "maxSeats")):
            require(
                type(r[k]) is int and 1 <= r[k] <= budget[b],
                f"{k} 为 1 至 {budget[b]} 的整数",
            )
        if r["pickup"] and r.get("handoff") == "front":
            require(
                row["sizeM"][0] >= 8.15,
                "交接柜和排座前方须分别留出通道。宽度不足8.15米，handoff 改 rear，或按原话取消交接柜",
            )
            return dict(r, version=VERSION, counterOffsetM=1.60)
        return dict(r, version=VERSION)

    def validate(r):
        if r.get("use") == "none":
            fields(r, "use")
            if craft and hasattr(run, "log"):
                run.log(
                    "equipment_declined",
                    lot=row["id"],
                    building=item["name"],
                    fallback="shop_review"
                    if getattr(run.model, "shop_program", False)
                    else "generic",
                )
            return None
        q = r.get("quote")
        require(
            isinstance(q, str)
            and 1 <= len(q.strip()) <= 96
            and any(q in item.get(k, "") for k in ("name", "detail")),
            "quote 须引自本户用途",
        )
        f = (
            trade_floor.validate(r, budget)
            if craft and r.get("use") == "craft"
            else service(r)
        )
        if craft:
            trade_floor.review(run, row, item, text, f)
        return f

    def fallback(exc):
        run.warnings.append(row["id"] + " · 沿街设备设计未通过，保留普通内部")

    plan = propose(
        run,
        "E",
        "propose",
        (trade_floor.GUIDE if craft else GUIDE) + street_brief.EQUIPMENT,
        dict(
            intent=text,
            lot=row,
            thisLot=street_brief.equipment(row),
            building=item,
            **budget,
        ),
        validate,
        task,
        alternative=fallback,
    )
    if not plan and craft and getattr(run.model, "shop_program", False):
        from . import shop_program

        plan = shop_program.select(run, task, row, item, text, propose)
    if plan:
        row["fitout"] = plan
        row["goods"] = "none"


def prepare(recipe, row, front):
    """Only replace a generic open floor. Never discard an authored subdivision."""
    p = recipe["plan"]
    if recipe.get("subdivision") or any(recipe.get("fittings", [])):
        return
    if design := row.get("fitout"):
        if p["levels"] == 1 and p["rooms"] in ([], ["hall"], ["empty"]):
            front["fitout"] = design
            p["rooms"] = ["hall"]
            recipe["fittings"] = [[]]
    elif (
        row["mode"] == "home"
        and p["rooms"]
        and min(recipe["sizeM"][:2]) >= 7
        and p["rooms"][0] == "hall"
    ):
        front["fitout"] = dict(version=VERSION, use="home", side=row["hand"])


def bench(c, sign, x, y, z, count, col):
    c.index.item("settee")
    for i in range(count):
        mid = y + (i - (count - 1) / 2) * 0.64
        for dx in (-0.23, 0.23):
            c.box("leg", "iron", x + dx, mid, z + 0.185, 0.06, 0.45, 0.37)
        c.box("seat", col, x, mid, z + 0.415, 0.6, 0.624, 0.09, 0.027)
        c.box(
            "backrest", col, x + sign * 0.265, mid, z + 0.675, 0.07, 0.624, 0.43, 0.02
        )


def cabinet(c, x, y, z, depth, width, top, body="walnut"):
    c.box("plinth", "iron", x, y, z + 0.065, depth - 0.1, width - 0.08, 0.13)
    c.box("case", body, x, y, z + 0.48, depth, width, 0.7)
    c.box("counter", top, x, y, z + 0.865, depth + 0.04, width + 0.03, 0.07)


def dwelling(c, j, z):
    # Keep the side with the stair and its balustrade completely open.
    s = (
        (-1 if c.p["stairs"] == "east" else 1)
        if c.p["levels"] > 1
        else (-1 if c.frontage["fitout"]["side"] == "left" else 1)
    )
    x = s * (c.x - 0.56)
    if j and c.p["rooms"][j] == "bedroom":
        c.index.item("nightstand")
        c.box("case", "oak", x, 1.33, z + 0.28, 0.56, 0.52, 0.56)
        c.box("plinth", "brass", x, 1.33, z + 0.58, 0.17, 0.17, 0.04)
        c.box("stem", "brass", x, 1.33, z + 0.73, 0.035, 0.035, 0.26)
        c.box("shade", "linen", x, 1.33, z + 0.96, 0.28, 0.28, 0.20, 0.012, 0.72)
        return False
    if j or c.p["rooms"][0] != "hall":
        return False
    col = c.frontage["color"]
    bench(c, s, x, -0.56, z, 3, col)
    c.index.item("lowTable")
    mid = x - 1.20 * s
    for sy in (-0.48, 0.48):
        c.box("leg", "walnut", mid, -0.56 + sy, z + 0.19, 0.44, 0.07, 0.38)
    c.box("table", "oak", mid, -0.56, z + 0.42, 0.56, 1.19, 0.08)
    for i, cover in enumerate(("ivory", col)):
        c.box(
            "book", cover, mid, -0.36 + 0.05 * i, z + 0.48 + i * 0.04, 0.18, 0.27, 0.04
        )
    c.index.item("kitchen")
    y = c.y - 0.51
    for i in range(2):
        u = s * (c.x - 0.70 - 0.94 * i)
        cabinet(c, u, y, z, 0.88, 0.64, "ivory", col)
        c.box("handle", "brass", u, y - 0.34, z + 0.71, 0.31, 0.04, 0.028)
        if not i:
            c.box("basin", "steel", u, y, z + 0.93, 0.62, 0.39, 0.06)
            c.box("tap", "steel", u, y + 0.24, z + 1.06, 0.04, 0.04, 0.32)
            c.box("tap", "steel", u, y + 0.14, z + 1.24, 0.04, 0.24, 0.04)
        else:
            c.box("hob", "iron", u, y, z + 0.93, 0.7, 0.49, 0.06)
            for dx in (-0.17, 0.17):
                c.box("ring", "slate", u + dx, y, z + 0.975, 0.24, 0.24, 0.03)
    return True


def station(c, s, x, y, z, use, col, i):
    box = c.box
    if use == "wash":
        c.index.item("washer")
        box("plinth", "iron", x, y, z + 0.06, 0.68, 0.75, 0.12)
        box("washerCase", "ivory", x, y, z + 0.65, 0.78, 0.84, 1.06, 0.024)
        for t, mat, at, depth, r in (
            ("flangeSide", "steel", 0.42, 0.06, 0.64),
            ("rollerSide", "iron", 0.47, 0.04, 0.56),
            ("dialSide", "midglass", 0.5, 0.02, 0.47),
        ):
            box(t, mat, x - s * at, y, z + 0.54, depth, r, r)
        box("controls", col, x - s * 0.41, y, z + 1.024, 0.04, 0.78, 0.205)
        box(
            "screen", "green_glass", x - s * 0.44, y + 0.18, z + 1.024, 0.02, 0.24, 0.10
        )
        box("dialSide", "steel", x - s * 0.45, y - 0.22, z + 1.024, 0.04, 0.115, 0.115)
        box("handle", "ivory", x - s * 0.51, y + 0.32, z + 0.54, 0.10, 0.045, 0.17)
    elif use == "repair":
        c.index.item("repairBench")
        cabinet(c, x, y, z, 0.78, 0.84, "oak", col)
        box("vice", "steel", x - s * 0.23, y - 0.19, z + 0.96, 0.30, 0.30, 0.12)
        for dy in (-0.105, 0.105):
            box(
                "jaw", "iron", x - s * 0.23, y - 0.19 + dy, z + 1.095, 0.28, 0.055, 0.15
            )
        box("backboard", "walnut", x + s * 0.336, y, z + 1.29, 0.05, 0.79, 0.78)
        for j in range(3):
            box(
                "toolGrip",
                ("wine", "oak", "teal")[j],
                x + s * 0.286,
                y - 0.20 + 0.20 * j,
                z + 1.28,
                0.05,
                0.068,
                0.29,
            )
            box(
                "malletHead",
                "steel",
                x + s * 0.27,
                y - 0.20 + 0.20 * j,
                z + 1.465,
                0.08,
                0.15,
                0.08,
            )
    else:
        c.index.item("parcelRack")
        for dy in (-0.39, 0.39):
            box("leg", "steel", x, y + dy, z + 0.94, 0.66, 0.06, 1.88)
        for k in range(4):
            box("shelf", col, x, y, z + 0.14 + k * 0.48, 0.64, 0.72, 0.06)
            for j in range(1 + (k + i) % 2):
                parcel(c, x, y - 0.16 + 0.32 * j, z + 0.17 + k * 0.48, (i + j + k) % 3)


def parcel(c, x, y, z, i):
    h = 0.15 + 0.07 * i
    c.box("parcel", "ochre", x, y, z + h / 2, 0.43, 0.28, h)
    c.box("tape", "linen", x, y, z + h + 0.006, 0.435, 0.054, 0.012)
    c.box("ticket", "ivory", x - 0.10, y + 0.08, z + h + 0.006, 0.11, 0.064, 0.012)


def furnish(c, j, z):
    f = c.frontage.get("fitout")
    if not f:
        return False
    if f["use"] == "home":
        return dwelling(c, j, z)
    require(
        c.p["rooms"] == ["hall"] and not c.subdivision and limits(c.size),
        "沿街设备需要保留单层开放营业厅",
    )
    s = -1 if f["side"] == "left" else 1
    col = c.frontage["color"]
    x = s * (c.x - 0.60)
    if f["use"] == "shop":
        from . import shop_fittings

        shop_fittings.furnish(c, s, z, f, col)
        return True
    if f["use"] == "craft":
        trade_floor.furnish(c, s, z, f, col)
        return True
    n = f["line"]
    for i in range(n):
        station(c, s, x, (i - (n - 1) / 2) * 0.92, z, f["use"], col, i)
    m = f["waiting"]
    bench(c, -s, -x, -c.y + 0.49 + 0.32 * m, z, m, col)
    c.index.item("workTable")
    y = c.y - 1.24
    cabinet(c, -x, y, z, 0.84, 1.55, "ivory", col)
    for i in (-1, 1):
        c.box(
            "handle", "steel", -x + s * 0.44, y + i * 0.36, z + 0.71, 0.04, 0.32, 0.024
        )
    if f["use"] == "wash":
        for j in range(3):
            c.box(
                "linen",
                ("linen", col, "ivory")[j],
                -x,
                y + 0.32,
                z + 0.95 + 0.10 * j,
                0.54,
                0.46,
                0.10,
                0.024,
            )
        for i in range(3):
            c.box(
                "bottle",
                ("sage", "ivory", col)[i],
                -x - s * 0.24,
                y - 0.55 + i * 0.22,
                z + 1.04,
                0.14,
                0.15,
                0.28,
                0.018,
            )
            c.box(
                "cap",
                "iron",
                -x - s * 0.24,
                y - 0.55 + i * 0.22,
                z + 1.21,
                0.07,
                0.07,
                0.06,
            )
    else:
        parcel(c, -x, y + 0.25, z + 0.9, 1)
    if f["pickup"]:
        c.index.item("pickup")
        if f.get("handoff") == "front":
            y = -c.y + 1.12
        u = -x + s * f.get("counterOffsetM", 0.92)
        cabinet(c, u, y, z, 0.80, 0.64, "oak")
        c.box("terminal", "iron", u, y, z + 0.96, 0.39, 0.34, 0.12)
        c.box("screen", "slate", u, y + 0.09, z + 1.13, 0.33, 0.055, 0.22)
    if f["version"] == VERSION:
        finish(c, s, z, f, col)
    return True


def measure(mesh, front):
    """Read actual packed spans in building-local coordinates, including edits."""
    from collections import Counter

    import numpy as np

    comp = mesh["components"]
    kinds = {v["id"]: v["kind"] for v in comp["nodes"]}
    indices = np.asarray(mesh["indices"])
    xyz = np.asarray(mesh["positions"]).reshape(-1, 3)
    tools = Counter()
    groups = {}
    bounds = {}
    back = False
    narrow = []
    for path, (first, count) in comp["spans"].items():
        if path.startswith("level1/open/"):
            tools[kinds[path]] += 1
            group = path.rsplit("/", 1)[0]
            groups.setdefault(group, Counter())[kinds[path]] += 1
        if path.startswith("structure/facade/north/level1/door"):
            back = True
        points = xyz[indices[first : first + count]]
        lo, hi = points.min(0), points.max(0)
        if path.startswith("level1/open/"):
            a, b = bounds.get(group, (lo, hi))
            bounds[group] = np.minimum(a, lo), np.maximum(b, hi)
        if (
            lo[0] < 0.45 - 1e-5
            and hi[0] > -0.45 + 1e-5
            and hi[2] > 0.16001 + (0.022 if "/thresholdMat" in path else 0)
            and lo[2] < 2.13 - 1e-5
        ):
            narrow.append(path)
    f = front["fitout"]
    report = dict(
        version=f["version"], use=f["use"], seats=tools["seat"], rearDoor=back
    )
    if f["use"] == "home":
        report.update(kitchens=tools["hob"], tables=tools["table"])
    elif f["use"] == "shop":
        from . import shop_program

        centers = {
            key: ((a + b) / 2).round(4).tolist() for key, (a, b) in bounds.items()
        }
        report.update(
            **shop_program.measure(kinds, groups, f, centers),
            centerClearM=0.9
            if not any(
                not path.startswith("structure/facade/north/") for path in narrow
            )
            else 0,
            throughBandM=0.9 if back and not narrow else 0,
        )
    elif f["use"] == "craft":
        report.update(
            **trade_floor.measure(kinds, groups),
            throughBandM=0.9 if back and not narrow else 0,
            stock={
                k: tools[k]
                for k in ("stockBar", "stockSheet", "rollerSide", "vessel", "potBody")
                if tools[k]
            },
            stools=tools["stool"],
        )
    else:
        unit_kind, parts = {
            "wash": ("washer", dict(washerCase=1, rollerSide=1, controls=1)),
            "repair": ("repairBench", dict(vice=1, counter=1, jaw=2)),
            "parcel": ("parcelRack", dict(shelf=4, leg=2)),
        }[f["use"]]
        matches = [
            group
            for group, g in groups.items()
            if kinds[group] == unit_kind and g >= Counter(parts)
        ]
        report.update(
            units=len(matches),
            assemblies=dict(
                kind=unit_kind,
                eachAtLeast=parts,
                plannedGroups=f["line"],
                completeGroups=len(matches),
                missingGroups=max(0, f["line"] - len(matches)),
                partsPerGroup={
                    key.split("/")[-1]: {part: groups[key][part] for part in parts}
                    for key in matches
                },
                groups=[key.split("/")[-1] for key in matches],
            ),
            counters=tools["counter"],
            equipment={
                k: v
                for k, v in tools.items()
                if k
                in (
                    "vice",
                    "malletHead",
                    "partsBin",
                    "circuit",
                    "washerCase",
                    "rollerSide",
                    "linen",
                    "bottle",
                    "parcel",
                    "shelf",
                    "ticket",
                    "table",
                    "diffuser",
                )
            },
            terminals=tools["terminal"],
            throughBandM=0.9 if back and not narrow else 0,
        )
    return report


def work_island(c, s, z, f, col):
    """Use the remaining width after the wall units and two working lanes."""
    # Keep a central route and a working gap of at least 0.92 m to the line.
    free = c.x - 1.12 - 0.92 - 0.8
    if free < 0.8:
        return
    x = s * (0.8 + min(1.05, free) / 2)
    y = 0.25
    length = min(3.6, 2 * c.y - 2.7)
    width = min(1.05, free)
    box = c.box
    c.index.item("island")
    for hand in (-1, 1):
        v = y + hand * (length / 2 - 0.15)
        box("leg", "steel", x, v, z + 0.44, width - 0.14, 0.09, 0.88)
    box("shelf", "oak", x, y, z + 0.30, width - 0.17, length - 0.39, 0.06)
    box("table", "ivory", x, y, z + 0.92, width, length, 0.08, 0.025)
    if f["use"] == "wash":
        for i in range(4):
            box(
                "linen",
                ("linen", "ivory", col, "linen")[i],
                x,
                y + length * 0.28,
                z + 1.0 + 0.08 * i,
                0.52,
                0.37,
                0.08,
                0.016,
            )
        box("tray", "slate", x, y - 0.53, z + 0.98, 0.56, 0.47, 0.04)
        for edge in (-1, 1):
            box("rim", col, x + edge * 0.26, y - 0.53, z + 1.12, 0.04, 0.47, 0.24)
            box("rim", col, x, y - 0.53 + edge * 0.215, z + 1.12, 0.48, 0.04, 0.24)
        box("linen", "linen", x, y - 0.53, z + 1.10, 0.46, 0.34, 0.20, 0.045)
    elif f["use"] == "parcel":
        for i in range(3):
            parcel(c, x, y + (i - 1) * 0.49, 0.96 + z, i)
    else:
        box("pad", "sage", x, y, z + 0.97, 0.72, 0.64, 0.02)
        box("case", "iron", x, y, z + 1.035, 0.46, 0.33, 0.11)
        box("circuit", "teal", x, y, z + 1.10, 0.42, 0.28, 0.02)
        for i in range(4):
            box("chip", "slate", x + (i - 1.5) * 0.09, y, z + 1.127, 0.06, 0.15, 0.034)
        for i in (-1, 1):
            box("toolGrip", "wine", x + i * 0.18, y - 0.51, z + 0.99, 0.17, 0.06, 0.06)
            box(
                "shaft",
                "steel",
                x + i * 0.18 + 0.15,
                y - 0.51,
                z + 0.99,
                0.13,
                0.017,
                0.017,
            )


def finish(c, s, z, f, col):
    """Floor transition, suspended strip lights and a work island where feasible."""
    box = c.box
    work_island(c, s, z, f, col)
    c.index.item("thresholdMat")
    box("mat", "slate", 0, -c.y + 0.68, z + 0.008, 1.48, 0.92, 0.016)
    for i in range(6):
        box("rib", col, 0, -c.y + 0.34 + i * 0.135, z + 0.019, 1.41, 0.042, 0.006)
    for hand in (-1, 1):
        c.index.item("lightRail")
        x = hand * (c.x - 1.34)
        y = min(1.2, c.y * 0.48)
        base = c.pitch - 0.28
        for yy in (-y, y):
            box("drop", "steel", x, yy, base + 0.14, 0.027, 0.027, 0.28)
        box("housing", "iron", x, 0, base - 0.04, 0.23, y * 2 + 0.5, 0.08)
        box("diffuser", "ivory", x, 0, base - 0.10, 0.185, y * 2 + 0.42, 0.04)
    if f["use"] == "repair":
        c.index.item("partsTray")
        x = -s * (c.x - 0.60)
        y = c.y - 1.73
        box("tray", "slate", x, y, z + 0.93, 0.61, 0.32, 0.06)
        for j in range(3):
            box(
                "partsBin",
                (col, "steel", "wine")[j],
                x + (j - 1) * 0.19,
                y,
                z + 1.02,
                0.175,
                0.26,
                0.12,
            )


def sign(panel, u, high, step, f):
    """Small original device silhouettes on the fascia above the entrance."""
    for side in (-1, 1):
        panel(
            "stripe",
            "ivory",
            u + side * step * 0.30,
            0.135,
            high + 0.17,
            step * 0.22,
            0.03,
            0.046,
        )
    if f["use"] == "wash":
        panel("dial", "ivory", u, 0.14, high + 0.16, 0.265, 0.04, 0.265)
        panel("dial", "teal", u, 0.17, high + 0.16, 0.18, 0.02, 0.18)
        panel("dial", "ivory", u + 0.022, 0.19, high + 0.13, 0.084, 0.02, 0.084)
    elif f["use"] == "parcel":
        panel("parcel", "ochre", u, 0.135, high + 0.16, 0.35, 0.03, 0.22)
        panel("tape", "ivory", u, 0.16, high + 0.16, 0.065, 0.02, 0.22)
    else:
        panel("toolGrip", "ivory", u, 0.135, high + 0.11, 0.053, 0.03, 0.16)
        panel("malletHead", "ivory", u, 0.135, high + 0.235, 0.24, 0.03, 0.09)
