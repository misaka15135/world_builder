"""Workroom-1. Floor-level design with measured station options, ENU metres."""

from collections import Counter
from math import floor

from . import roofline, stations, work_surfaces
from .common import fields, require
from .interior_design import SIZES, accessible, placements
from .room_relations import clear, footprint

VERSION = "Workroom-1"
GUIDE = """你是楼层 E，复核本层共享制作、设计、学习或实验区的使用流程。尺寸和其他家具已固定。options 是在本房间实际试排且留出工作面的可行选择。只返回 {"decisions":[{"room":"level1/room1","option":1,"processes":["join","trays"],"stores":["stock"],"reason":"用途及工序依据"}]}。
每间逐一提交。option=0 保留整个原案（两个数组都空）。禁止给私人、需留空、展示性、只作示意、限量或禁止改动的空间强加工位。共享大空间应由实际活动与人数确定工位数，考虑不同小组可同时工作、准备和周转路径，不以填满为目标。paired 背靠背双台，rows 朝同一方向。不得擅增点名数量或改变用途。
仅 kit=workbench 时每台写一种工序，processes 长度等于所选 count，按顺序保留 locked 的台面附具。其他 kit 用 []。结合意图和上下游用途选择真实工作内容，工具是静态几何。不要把机械或纺织设备当通用装饰。材料架 stores 数组长度至多 maxStores，stock 条材和余料、bins 分格料盒、samples 作品样板与资料。仅按实际工序选择，储藏另设房间时可不放，禁止重复或改变用户指定的柜子数量。reason 简述选择依据。"""

TOOLS = dict(
    none="空台",
    clamp="夹具",
    frame="空立架",
    trays="分类料盒",
    spindles="纱锭",
    gears="传动",
    winch="卷筒",
    **work_surfaces.PROCESSES,
)


def stores(room, slots):
    a, b, d, e = room["boundsM"]
    w, h = d - a, e - b
    units = [footprint(stations.local(room, s)) for s in slots]
    rects = [v[0] for v in units]
    # Keep an approach in front of every back-facing table or counter.
    for (l, f, r, t), _, turn in units:
        if turn == 2:
            rects.append((l, t, r, t + 0.86))
    m = min(6, floor((w - 0.6) / 2.24))
    choices = []
    for i in sorted(range(m), key=lambda j: abs(2 * j + 1 - m)):
        x = w / 2 + 2.24 * (i - (m - 1) / 2)
        y = h - 0.63
        trial = footprint(("locker", x, y, 0))
        l, f, r, t = trial[0]
        if (
            f < 2.65
            or not clear((l, f - 0.90, r, t), rects)
            or not accessible(w, h, [*units, trial])
        ):
            continue
        choices.append(stations.building(room, ("locker", x, y, 0)))
        rects.append(trial[0])
        units.append(trial)
        if len(choices) == 3:
            break
    return choices


def options(room, study):
    available = stations.inventory(room)
    kind = next(
        (k for k in ("workbench", "lab", "reading", "desk") if k in available), None
    )
    if not kind or room.get("extras") or room.get("capacity") or "stations" in room:
        return None
    keys = [room["fixture"], *room["suite"]]
    # A workstation grid doesn't know which wall the group must face.
    if "desk" in keys and "chalkboard" in keys:
        return None
    if keys.count(kind) != 1:
        return None
    a, b, d, e = room["boundsM"]
    area = (d - a) * (e - b)
    level = int(room["id"].split("/")[0][5:])
    reqs = [
        r
        for r in study.get("requirements", [])
        if r.get("level") == level and r["kit"] == kind
    ]
    fixed = any(r["exact"] for r in reqs)
    locked = [
        r.get("mount")
        for r in reqs
        if not r["room"] or r["room"] in room["name"]
        for _ in range(min(r["count"], 16))
    ]
    present = placements(room, 16)
    counts = Counter(p[0] for p in present)
    n = room["quantities"][keys.index(kind)]
    if area < 38 or n != counts[kind] or sum(room["quantities"]) != len(present):
        return None
    maximum = min(
        12,
        16 - len(present) + n,
        max(n, floor(area / (15 if kind == "reading" else 11))),
    )
    if kind != "workbench" and (fixed or area / len(present) < 18):
        return None
    if fixed:
        maximum = n
    trials = []
    for count in sorted({n, 2, 4, 6, 8, 10, 12}):
        if count < n or count > maximum:
            continue
        for pattern in ("paired", "rows"):
            if pattern == "paired" and count % 2:
                continue
            poses = stations.solve(room, kind, count, pattern)
            if poses is None:
                continue
            storage = stores(room, poses)
            trials.append(
                (
                    dict(
                        option=len(trials) + 1,
                        count=count,
                        pattern=pattern,
                        maxStores=len(storage),
                        areaPerGroupM2=round(area / len(poses), 1),
                    ),
                    poses,
                    storage,
                )
            )
    if not trials:
        return None
    brief = dict(
        room=room["id"],
        name=room["name"],
        purpose=room["purpose"],
        sizeM=[round(d - a, 2), round(e - b, 2)],
        kindCounts=dict(counts),
        kit=kind,
        footprintM=SIZES[kind],
        originalProcesses=room.get("equipment"),
        locked=locked,
        options=[p[0] for p in trials],
    )
    return brief, trials


def validate(data, offers):
    fields(data, "decisions")
    rows = data["decisions"]
    require(isinstance(rows, list) and len(rows) == len(offers), "按 rooms 每房一项")
    choices = {}
    for decision in rows:
        fields(decision, "room option processes stores reason")
        key = decision["room"]
        require(
            isinstance(key, str) and key in offers and key not in choices,
            "room 只用清单房间 id 各一次",
        )
        brief, trials = offers[key]
        index = decision["option"]
        require(
            type(index) is int and 0 <= index <= len(trials),
            "option 必须是本室可用方案编号，原方案为 0",
        )
        processes, storage = decision["processes"], decision["stores"]
        require(
            isinstance(processes, list)
            and isinstance(storage, list)
            and isinstance(decision["reason"], str)
            and 0 < len(decision["reason"]) <= 180,
            "写出两组数组与简要用途依据",
        )
        if not index:
            require(
                not processes and not storage, "保留原案时 processes 和 stores 都是 []"
            )
        else:
            option = trials[index - 1][0]
            n = option["count"] if brief["kit"] == "workbench" else 0
            require(
                len(processes) == n
                and all(isinstance(k, str) and k in TOOLS for k in processes),
                f"{key} 的 processes 只含 {n} 个工序键",
            )
            require(
                all(
                    not k or (i < n and processes[i] == k)
                    for i, k in enumerate(brief["locked"])
                ),
                "逐项保留指定附具，不能替换工序",
            )
            require(
                len(storage) <= option["maxStores"]
                and all(k in ("stock", "bins", "samples") for k in storage),
                "材料架不可超过方案 maxStores，选 stock、bins、samples",
            )
        choices[key] = decision
    return choices


def design(run, propose, task, text, batch, study):
    rooms = {r["id"]: r for rows in batch.values() for r in rows}
    delegated = set()
    if getattr(getattr(run, "model", None), "studio_design", False):
        from . import studio

        delegated = {
            k
            for k, r in rooms.items()
            if studio.design(run, propose, task, text, r, study, TOOLS)
        }
    offers = {
        k: v
        for k, r in rooms.items()
        if k not in delegated and (v := options(r, study))
    }
    if not offers:
        return
    decision = propose(
        run,
        "E",
        "delegate",
        GUIDE,
        dict(intent=text, processes=TOOLS, rooms=[v[0] for v in offers.values()]),
        lambda row: validate(row, offers),
        task,
        alternative=lambda _: {},
    )
    for k, (spec, trials) in offers.items():
        room = rooms[k]
        choice = decision.get(k)
        run.log(
            "station_review",
            task=task.id,
            version=VERSION,
            proposal=spec,
            decision=choice,
        )
        if not choice or choice["option"] == 0:
            continue
        info, poses, storage = trials[choice["option"] - 1]
        stations.record(room, spec["kit"], info["count"], info["pattern"], poses)
        if choice["processes"]:
            room["equipment"] = choice["processes"]
        room["workroom"] = dict(
            version=VERSION,
            stores=[
                [style, *slot[1:3]] for style, slot in zip(choice["stores"], storage)
            ],
            lights=lighting(poses, spec["kit"], room),
            reason=choice["reason"],
        )


def lighting(poses, kit, room):
    if room.get("technology") != "modern":
        return []
    centers = []
    for k, x, y, _ in poses:
        if k != kit:
            continue
        for center in centers:
            if abs(center[0] - x) < 0.10 and abs(center[1] - y) < 2.0:
                center[1] = (y + center[1]) / 2
                break
        else:
            centers.append([x, y])
    return centers[:12]


def build(c, room, z):
    """Open racks 1.92 × 0.66 m, gaps between material bundles, lamp suspension."""
    choice = room["workroom"]
    reverse = -1 if room["northDoor"] else 1
    for i, (style, x, y) in enumerate(choice["stores"]):
        c.index.item("supply")

        def part(kind, mat, dx, dy, base, w, d, h, x=x, y=y):
            c.box(kind, mat, x + dx, y + reverse * dy, z + base + h / 2, w, d, h)

        for s in (-1, 1):
            for t in (-1, 1):
                part("post", "walnut", s * 0.91, t * 0.28, 0, 0.10, 0.10, 2.02)
        for j in range(4):
            part("shelf", "oak", 0, 0, 0.10 + 0.59 * j, 1.72, 0.65, 0.067)
        for j in range(3):
            base = 0.167 + 0.59 * j
            if style == "stock":
                for v in range(3 - ((i + j) % 2)):
                    part(
                        "stockBar",
                        ("maple", "cherry", "oak")[(j + v) % 3],
                        0,
                        0.02,
                        base + v * 0.092,
                        1.57 - 0.13 * v,
                        0.52,
                        0.092,
                    )
            elif style == "samples":
                for m in range(5):
                    part(
                        "swatch",
                        ("wine", "jade", "linen", "ochre", "burr")[(j + m + i) % 5],
                        -0.66 + 0.33 * m,
                        0.024,
                        base,
                        0.28,
                        0.44,
                        0.29 + 0.065 * ((j + m) % 4),
                    )
                    part(
                        "folio",
                        "paper",
                        -0.66 + 0.33 * m,
                        -0.204,
                        base + 0.16,
                        0.18,
                        0.016,
                        0.08,
                    )
            else:
                for m in range(3):
                    part(
                        "case",
                        ("pine", "slate", "walnut")[(m + j) % 3],
                        (m - 1) * 0.55,
                        0,
                        base,
                        0.50,
                        0.53,
                        0.30 + 0.08 * (j % 2),
                    )
                    part(
                        "handle",
                        "brass",
                        (m - 1) * 0.55,
                        -0.295,
                        base + 0.17,
                        0.15,
                        0.06,
                        0.035,
                    )
    ceiling = z + c.pitch - 0.16
    for x, y in choice["lights"]:
        c.index.item("taskLight")
        drop = min(0.86, c.pitch - 2.53)
        for side in (-1, 1):
            u = x + side * 0.56
            extension = (
                roofline.suspension(c, ceiling, u, y, 0.016, 0.016)
                if choice.get("roofMount")
                else 0
            )
            c.box(
                "stem",
                "iron",
                u,
                y,
                ceiling + (extension - drop) / 2,
                0.032,
                0.032,
                drop + extension,
            )
        c.box("shade", "slate", x, y, ceiling - drop - 0.048, 1.56, 0.25, 0.096)
        c.box(
            "opal",
            "work_light" if choice.get("taskGlow") else "opal",
            x,
            y,
            ceiling - drop - 0.124,
            1.46,
            0.18,
            0.056,
        )
