"""Studio-1. Agent-authored, room-local workstation coordinates in metres."""

from math import floor

from . import stations, work_surfaces
from .common import Invalid, canonical, digest, fields, number, require, uid
from .interior_design import accessible, line_kinds, placements
from .room_relations import clear, footprint

VERSION = "Studio-1"
KIT = "workbench"
FACES = {"south": 0, "north": 2, "east": 1, "west": -1}
GUIDE = """你独立负责这个房间的空间设计。上级仅分配边界、已有固定家具、用途和台数范围。请自行定工作台坐标、分组、朝向和各台工序，另设必要的材料架。只交 {"benches":[[中心x,中心y,"south","工序键","组名"]],"racks":[[中心x,中心y,"stock"]],"passage":"","reason":"简述人流、分组、工序和留白理由"}。
单位米。原点在本室西南角，x向东，y向北，入口中心在door。不可跨出sizeM，四周留0.2米。fixed为已占用的家具矩形，不能移动或重复配置。denied 是门内必留范围。不得占据入口中线，优先保留贯穿迎面通道。若原话明确各组方位、靠墙或特定前后关系，按实际方位布置。按功能利用进深与宽度，避免把所有工位排成一条横线或将大部分面积无故闲置。区分小组协作、观摩、个人工作和物料周转。工位朝向填写人站在桌子的哪一边，south或north占宽2.16深1.04，east或west占宽1.04深2.16。该侧额外留至少0.86米净空，两台面对面时留出双人位。所有家具外缘相隔至少0.18米。
range是可选台数下限和上限，不必追求上限，房间已经很满则取下限。不要给独立库房的主室再加材料架。若没有点名确数，可用面积与预计使用者决定。既有固定附具和靠墙要求按locks逐台保留，null时自行选择。anchor为墙名的工位外缘距该墙0.20至0.35米。工序必须逐台使用processes的键，组名按实际用途填写，组员共用组名。避免空台和无关工艺。只做用户需要的活动。同一批材料不同阶段可用不同工序。
racks是额外的开放材料架，约2米宽0.8米深，朝door所在一侧。stock 条材，bins 料盒，samples 作品样板。未经要求不重复已有收纳，最多三架。不要在窗前或主通道上布满高柜。有独立库房时不必新增。如需到后墙的中央通路，务必让架子和桌子都避开中间连续净带。若用户明确要求中央贯穿通路，请在passage中逐字摘录连续原文，实测房间中线左右各0.6米的净带，不得省略。未要求留空字符串。若现有设计已经充分满足且确实不应改动，两个数组同为空，reason说明依据。"""


def brief(room, study):
    if (
        room.get("placement") != "Interior-2"
        or any(
            k in room
            for k in (
                "extras",
                "entrySlots",
                "stations",
                "compactBench",
                "serviceSlots",
                "lineSlots",
            )
        )
        or KIT in line_kinds(room)
        or any(q and KIT in (a, b) for a, _, b, q in room.get("relations", []))
    ):
        return
    keys = [room["fixture"], *room["suite"]]
    if keys.count(KIT) != 1 or not room.get("quantities"):
        return
    n = room["quantities"][keys.index(KIT)]
    a, b, d, e = room["boundsM"]
    w, h = d - a, e - b
    if n < 2 or n > 12 or w * h < 28:
        return
    level = int(room["id"].split("/")[0][5:])
    reqs = [
        r
        for r in study.get("requirements", [])
        if r.get("level") == level and r["kit"] == KIT
    ]
    old = placements(room, 16)
    fixed = [v for v in old if v[0] != KIT]
    if len(fixed) + n != sum(room["quantities"]):
        return
    exact = any(r["exact"] for r in reqs)
    m = (
        n
        if exact or room.get("capacity")
        else min(12, 16 - len(fixed), max(n, floor(w * h / 12)))
    )
    anchors = [wall for k, wall in room.get("anchors", []) if k == KIT]
    if len(anchors) > n or "entrance" in anchors:
        return
    # The same assignment pass that recorded the anchors determined table order.
    locks = []
    for r in reqs:
        if r.get("room") and r["room"] not in room["name"]:
            continue
        for _ in range(min(16, r["count"])):
            if len(locks) >= len(anchors):
                break
            locks.append(dict(anchor=anchors[len(locks)], mount=r.get("mount")))
    if len(locks) != len(anchors):
        return

    def rect(slot):
        (x, y, u, v), _, _ = footprint(slot)
        return [round(t, 3) for t in (x - a, y - b, u - a, v - b)]

    north = room["northDoor"]
    door = [w / 2, h if north else 0]
    return dict(
        room=room["id"],
        name=room["name"],
        sizeM=[round(w, 4), round(h, 4)],
        door=door,
        denied=[
            w / 2 - 0.78,
            h - 1.55 if north else 0,
            w / 2 + 0.78,
            h if north else 1.55,
        ],
        fixed=[[v[0], *rect(v)] for v in fixed],
        range=[n, m],
        locks=locks,
        existing=room.get("equipment"),
        technology=room.get("technology"),
    ), fixed


def envelope(slot):
    (x, y, u, v), _, t = footprint(slot)
    return (
        x - 0.86 * (t == -1),
        y - 0.86 * (t == 0),
        u + 0.86 * (t == 1),
        v + 0.86 * (t == 2),
    )


def check(data, room, spec, fixed, text="", *, fit=False):
    data.setdefault("passage", "")
    fields(data, "benches racks reason passage")
    passage = data["passage"]
    require(
        isinstance(passage, str) and len(passage) <= 160 and passage in text,
        "中央通路依据须摘录原话",
    )
    benches = data["benches"]
    racks = data["racks"]
    require(
        isinstance(data["reason"], str)
        and 0 < len(data["reason"].strip()) <= 260
        and isinstance(benches, list)
        and isinstance(racks, list),
        "需要工位与材料架数组和设计依据",
    )
    if not benches and not racks:
        return
    lo, hi = spec["range"]
    require(
        lo <= len(benches) <= hi and len(racks) <= 3,
        f"工作台须有{lo}到{hi}台，开放架至多三组",
    )
    a, b, d, e = room["boundsM"]
    w, h = d - a, e - b
    north = room["northDoor"]
    poses = list(map(list, fixed))
    blocks = [footprint(stations.local(room, s)) for s in fixed]
    rects = [r for r, _, _ in blocks]
    faces = [
        envelope(stations.local(room, s))
        for s in fixed
        if s[0] in ("locker", "archive", "reception", "stage")
    ]
    if passage:
        require(
            all(r <= w / 2 - 0.6 or l >= w / 2 + 0.6 for l, _, r, _ in rects),
            "原有固定家具占用中线，交回楼层复核",
        )
    stores = []
    processes = []
    labels = []
    spots = []
    conflicts = []
    for i, row in enumerate(benches + racks):
        desk = i < len(benches)
        label = f"台{i + 1}" if desk else f"架{i + 1 - len(benches)}"
        require(
            isinstance(row, list) and len(row) == (5 if desk else 3),
            label + " 工作台五项，架三项",
        )
        x, y = row[:2]
        require(
            number(x, 0, w) and number(y, 0, h), label + f" 核对房间 {w:.2f}×{h:.2f} 米"
        )
        if desk:
            face, process, team = row[2:]
            require(
                isinstance(face, str)
                and face in FACES
                and isinstance(process, str)
                and process in spec["processes"]
                and isinstance(team, str)
                and 0 < len(team.strip()) <= 36,
                label + " 核对操作面、工序和组名",
            )
            turn = FACES[face]
            if north and turn in (0, 2):
                turn = 2 - turn
            lock = spec["locks"][i] if i < len(spec["locks"]) else {}
            require(
                not lock.get("mount") or process == lock["mount"],
                label + " 须保留指定工序 " + str(lock.get("mount")),
            )
        else:
            require(row[2] in ("stock", "samples", "bins"), "材料架类型不支持")
            turn = 0
            lock = {}

        # Only correct small clearance and rounding errors near the submitted point.
        def attempt(dx, dy, x=x, y=y, desk=desk, turn=turn, lock=lock):
            X, Y = x + dx, y + dy
            local = (KIT if desk else "locker", X, h - Y if north else Y, turn)
            rect, _, _ = footprint(local)
            l, f, r, t = rect
            approach = envelope(local)
            if (
                min(l, w - r, f, h - t) < 0.19999
                or min(approach[0], approach[1], w - approach[2], h - approach[3])
                < 0.14
            ):
                return
            gaps = dict(
                west=l,
                east=w - r,
                north=f if north else h - t,
                south=h - t if north else f,
            )
            if passage and r > w / 2 - 0.6 and l < w / 2 + 0.6:
                return
            if gaps.get(lock.get("anchor"), 0) > 0.35:
                return
            if (
                not clear(rect, [(w / 2 - 0.78, 0, w / 2 + 0.78, 1.55)])
                or not clear(rect, faces)
                or not clear(approach, rects)
            ):
                return
            return local

        slot = next((s for dx, dy in OFFSETS if (s := attempt(dx, dy))), None)
        if slot is None:
            # Return a few spatially distinct feasible positions without committing
            # any one of them. The designer may also change orientation or order.
            offsets = sorted(
                (
                    (u * 0.25 - x, v * 0.25 - y)
                    for u in range(2, min(int(w * 4), 200))
                    for v in range(2, min(int(h * 4), 200))
                ),
                key=lambda p: p[0] ** 2 + p[1] ** 2,
            )
            hints = []
            for dx, dy in offsets:
                if attempt(dx, dy) and all(
                    (x + dx - u) ** 2 + (y + dy - v) ** 2 > 2 for u, v in hints
                ):
                    hints.append([round(x + dx, 2), round(y + dy, 2)])
                    if len(hints) >= 3:
                        break
            conflicts.append(
                label
                + f" ({x},{y}) {face if desk else '储物'} 与边界、门口、家具或操作面冲突。当前朝向可用中心参考点（米）{hints}"
            )
            if not hints:
                continue
            slot = attempt(hints[0][0] - x, hints[0][1] - y)
            if slot is None:
                continue
        blocks.append(footprint(slot))
        rects.append(blocks[-1][0])
        faces.append(envelope(slot))
        world = stations.building(room, slot)
        spots.append([round(world[1] - a, 4), round(world[2] - b, 4)])
        if desk:
            poses.append(world)
            processes.append(process)
            labels.append(team)
        else:
            stores.append([row[2], *world[1:3]])
    require(
        not conflicts or (fit and len(spots) == len(benches) + len(racks)),
        "；".join(conflicts) + "。后项按前面第一参考点测算。自行调整并完整重交。",
    )
    if not accessible(w, h, blocks):
        # Detect the first object that disconnects a use face, including fixed furniture.
        first = next(
            i for i in range(1, len(blocks) + 1) if not accessible(w, h, blocks[:i])
        )
        k = first - len(fixed)
        source = (
            "既有家具"
            if k <= 0
            else f"工作台{k}"
            if k <= len(benches)
            else f"材料架{k - len(benches)}"
        )
        require(
            False,
            source
            + " 放入后首次无法从门口到达所有操作面。请移开或转向该件，留0.85米连通缺口。先去掉非必要材料架，若台数可选，请在范围内缩减。",
        )
    return dict(
        poses=poses,
        stores=stores,
        processes=processes,
        groups=labels,
        centersM=spots,
        proposal=data,
    )


OFFSETS = sorted(
    (
        (x * 0.08, y * 0.08)
        for x in range(-5, 6)
        for y in range(-5, 6)
        if x * x + y * y <= 25
    ),
    key=lambda p: p[0] ** 2 + p[1] ** 2,
)


def design(run, propose, parent, text, room, study, tools):
    choice = brief(room, study)
    if not choice or parent.depth >= 6 or len(run.tasks) >= 90:
        return False
    spec, fixed = choice
    spec["processes"] = tools
    key = room["id"].replace("/", "_")
    owner = next(iter(parent.scope))
    t = run.part(parent, owner, key, room["name"] + " · 分组、工序与工位坐标")
    usable = []

    def validate(data):
        try:
            scope = getattr(run, "intent", None) or {}
            # An autonomous site brief delegates positions to us. Use the
            # measured alternative only when *all* mounts and clearances pass.
            fit = bool(
                scope.get("grounds")
                and not scope.get("interior")
                and not getattr(run, "approved_changes", None)
            )
            return check(data, room, spec, fixed, text, fit=fit)
        except Invalid:
            if (
                isinstance(data.get("racks"), list)
                and 1 <= len(data["racks"]) <= 3
                and data.get("benches")
            ):
                for n in range(len(data["racks"]) - 1, -1, -1):
                    try:
                        partial = check(
                            dict(data, racks=data["racks"][:n]), room, spec, fixed, text
                        )
                    except Invalid:
                        continue
                    usable.append(dict(partial, omittedRacks=data["racks"][n:]))
                    break
            raise

    def retain(exc):
        if not usable:
            return False
        run.warnings.append(
            room["name"] + " · 保留已通过的自主工位，未放下全部附加材料架"
        )
        return min(usable, key=lambda p: len(p["omittedRacks"]))

    plan = propose(
        run,
        "E",
        "delegate",
        GUIDE,
        dict(intent=text, **spec),
        validate,
        t,
        alternative=retain,
    )
    if plan is False:
        run.warnings.append(room["name"] + " · 自主工位设计未通过，回退楼层方案")
    if plan:
        poses = plan["poses"]
        stations.record(room, KIT, len(plan["processes"]), "custom", poses)
        room["equipment"] = plan["processes"]
        room["workroom"] = dict(
            version=VERSION,
            stores=plan["stores"],
            lights=lighting(poses, room),
            taskGlow=room.get("technology") == "modern",
            roofMount=True,
            reason=plan["proposal"]["reason"],
            groups=plan["groups"],
            passage=plan["proposal"]["passage"],
        )
    if plan and len(run.tasks) < 90:
        from . import bench_piece

        bench_piece.design(run, propose, t, text, room)
    run.log(
        "studio_plan",
        task=t.id,
        version=VERSION,
        room=room["id"],
        input=spec,
        result=plan,
    )
    run.deliver(t, t.brief(), {next(iter(t.scope)): digest(canonical(plan))}, uid())
    return plan is not False


def lighting(poses, room):
    if room.get("technology") != "modern":
        return []
    a, b, d, e = room["boundsM"]
    lights = []
    for k, x, y, _ in poses:
        if k != KIT:
            continue
        x = min(d - 0.85, max(a + 0.85, x))
        if all(abs(x - u) > 1.6 or abs(y - v) > 0.32 for u, v in lights):
            lights.append([x, y])
    return lights


def measure(room, units):
    """Give F actual bench centres in building space, not proposal coordinates."""
    from . import bench_piece

    groups = room["workroom"].get("groups", [])
    result = []
    for key, parts in units.items():
        i = int(key[len(KIT) :]) - 1
        top = next((p for p in parts if p[1] == "top"), None)
        if top is None:
            continue
        result.append(
            dict(
                index=i + 1,
                designGroup=groups[i] if i < len(groups) else "",
                centerM=[round(x, 3) for x in top[3:5]],
                sample=bench_piece.evidence(parts),
                process=work_surfaces.measured({p[1] for p in parts}, parts),
            )
        )
    return result
