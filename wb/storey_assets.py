"""StoreyAssets-4. A separate room brief for each E. WIR world ENU metres."""

from copy import deepcopy

import numpy as np

from . import primary_carry, projection, room_evidence
from .assetlib_scene import stamp
from .common import Invalid, digest, require, uid
from .scene import points, table, world
from .urban.observer import png

VERSION = "StoreyAssets-4"
GUIDE = """你是这一间房的实物负责人。核对本室实际画面和整楼原话，只负责本室。优先处理与原话直接相关的核心使用物和带可迁移附件的工作面，比较整体功能收益。同一地址可能有多个不同编号，各代表独立落地单件。只替换所选编号，其他独立实体原位保留。结合 features 和 sizeM 选择编号，不得用同组其他物件的功能代替本件。canReplace=false 的组合不能替换。useFace 为应维持的操作侧。另给 inspect 为房间最需要独立核实的一至两个编号数组，即使保留原件也可查看。为表现不足的主体从 coverage 中选择一类高质量实物，按功能、操作面、比例、材质和工序决定，后续可自主查同类、查看近景、换候选、试装或放弃。transfer 非空的组可将附属物保留并重排。其他组会移除整组，不得用裸单件替换含多件必需物的组合。只提交 subject 编号、category 精确类别、query 简短搜索词、want 和 avoid 短词数组及 reason。确无合适物给 tool=keep 和 reason。"""


def inventory(value, pool):
    groups = {}
    objects = table(value.data["objects"])
    for key, row in pool.items():
        if not row["path"]:
            continue
        owner = row["owner"]
        recipe = objects[owner]["geometry"]["architecture"]
        room = row["path"].rpartition("/")[0]
        if len(recipe["subdivision"]) > 1:
            groups.setdefault((owner, room), {})[key] = row
    return groups


def room_unit(recipe, path):
    """Subdivision IDs can contain nested rooms. Only the final token is a unit."""
    address, _, unit = path.rpartition("/")
    level = address.partition("/")[0]
    rows = recipe["subdivision"].get(level, ())
    room = next((r for r in rows if r["id"] == address), None)
    require(room is not None and unit, "实物无对应房间 " + path)
    return room, unit


def shot(value, sample, stock):
    owner = sample["owner"]
    obj = table(value.data["objects"])[owner]
    recipe = obj["geometry"]["architecture"]
    r, _ = room_unit(recipe, sample["path"])
    a, b, d, e = r["boundsM"]
    mat = world(value.data)[owner]
    z = sample["site"]["zM"]

    def camera(x, y, height):
        v = points(mat, np.array([[x, y, 0.0]]))[0]
        return [float(v[0]), float(v[1]), z + height]

    center = camera((a + d) / 2, (b + e) / 2, 0.84)
    door = camera((a + d) / 2, e - 0.34 if r.get("northDoor") else b + 0.34, 1.42)
    top = camera((a + d) / 2, (b + e) / 2, 8)
    geo = list(room_evidence.surfaces(value, stock))
    cut = []
    for o, t, col in geo:
        mask = (t[:, :, 2].min(1) < z + 2.05) & (t[:, :, 2].max(1) > z - 0.18)
        if mask.any():
            cut.append((o, t[mask], col[mask]))
    levelview, _ = projection.view(
        cut, top, center, 440, None, max(d - a, (e - b) / 0.6) * 1.06
    )
    entry, hits = projection.view(geo, door, center, 500, 92)
    return [png(levelview), png(entry)], dict(
        doorM=door, aimM=center, eyeHFOV=92, pixels=hits, scene=stamp(value)
    )


def members(value, group):
    """Address independently grounded islands. Never split a contact or a floating packet."""
    owner = next(iter(group.values()))["owner"]
    obj = table(value.data["objects"])[owner]
    mesh = value.assets[obj["assetRef"]].mesh
    pos = points(world(value.data)[owner], np.reshape(mesh["positions"], (-1, 3)))
    nodes = table(mesh["components"]["nodes"])
    result = {}
    for key, row in group.items():
        boxes = primary_carry.bounds(mesh, pos, row["path"])
        packets = primary_carry.clusters(boxes)
        if not 1 < len(packets) <= 14 or any(
            abs(min(boxes[k][0, 2] for k in packet) - row["site"]["zM"]) > 0.004
            for packet in packets
        ):
            result[key] = row
            continue
        for i, packet in enumerate(packets, 1):
            lower = np.min([boxes[k][0] for k in packet], axis=0)
            upper = np.max([boxes[k][1] for k in packet], axis=0)
            if min(upper - lower) < 0.04:
                continue
            member = deepcopy(row)
            for field in ("transfer", "originalBoundsM"):
                member.pop(field, None)
            member.update(
                floorPeers=sorted(set(boxes) - set(packet)),
                name=row["name"] + " · 独立件 " + str(i),
                features=list(
                    dict.fromkeys(
                        nodes[k]["name"].rstrip("0123456789 ") for k in packet
                    )
                )[:24],
                sizeM=(upper - lower).round(6).tolist(),
                boundsM=[lower.tolist(), upper.tolist()],
            )
            primary_carry.detect(mesh, pos, member)
            result[key + "p" + str(i)] = member
        if not any(k.startswith(key + "p") for k in result):
            result[key] = row
    return result


def binding(value, row):
    from . import layout_trials as lt

    owner = row["owner"]
    obj = table(value.data["objects"])[owner]
    mesh = value.assets[obj["assetRef"]].mesh
    transform = world(value.data)[owner]
    pos = points(transform, np.reshape(mesh["positions"], (-1, 3)))
    bounds = primary_carry.bounds(mesh, pos, row["path"])
    for peer in row.get("floorPeers", []):
        bounds.pop(peer)
    roots = grounded(bounds, row["site"]["zM"])
    room, unit = room_unit(obj["geometry"]["architecture"], row["path"])
    from . import interior_design

    counts = {}
    face = None
    if room.get("placement") == "Interior-2" and "suite" in room:
        for kind, _, _, t in interior_design.placements(room, 16):
            counts[kind] = counts.get(kind, 0) + 1
            if kind + str(counts[kind]) == unit:
                face = lt.direction(room, t)[0].upper()
                break
    if row.get("stockIntent") and face:
        # Placement faces are building-local. External assets use world ENU
        # quarter turns, which cannot preserve an oblique operating side.
        cardinal = {"E": (1, 0), "N": (0, 1), "W": (-1, 0), "S": (0, -1)}
        axis = transform[:2, :2] @ cardinal[face]
        direction = axis / np.linalg.norm(axis)
        face = next((k for k, v in cardinal.items() if np.allclose(direction, v)), None)
    return dict(
        canReplace=roots == 1 and ("stockIntent" not in row or face is not None),
        groundedBodies=roots,
        useFace=None if row.get("floorPeers") else face,
        retainedParts=len(row.get("floorPeers", [])),
        centerM=np.mean(row["boundsM"], axis=0).round(3).tolist(),
    )


def plan(work, value, group, task, stock):
    from .assetlib_primary import invoke

    compact = {
        k: dict(
            path=r["path"],
            name=r["name"],
            sizeM=r["sizeM"],
            features=r["features"],
            transfer=primary_carry.brief(r),
            **({"stockIntent": r["stockIntent"]} if "stockIntent" in r else {}),
            **binding(value, r),
        )
        for k, r in group.items()
    }
    sample = next(iter(group.values()))
    intent = sample.get("stockIntent")
    if intent and not any(subject["canReplace"] for subject in compact.values()):
        return (
            dict(tool="keep", reason="保留无法整件替换或无法确认操作方向的设备"),
            [],
            compact,
        )
    frames, actual = shot(value, sample, stock)
    q = work.run.ask(
        "Q",
        "assess",
        "核对本室当前实物。第一张仅本层俯视，第二张从门内看，指出功能线索、最粗糙的物件及不可丢失附件，仅给 observation 字符串。",
        dict(room=compact, measured=actual),
        images=frames,
    )
    if intent:
        from collections import Counter

        coverage = [
            dict(
                category=intent["category"],
                grades=dict(
                    Counter(h["quality"]["grade"] for h in sample["_stockHits"])
                ),
                traits=intent["query"].split(),
            )
        ]
    else:
        coverage = [
            dict(category=b["category"], grades=b["grades"], traits=b["keywords"])
            for b in work.catalog.coverage()
        ]
    ctx = dict(
        request=work.text,
        primary=compact,
        observed=q.get("observation"),
        coverage=coverage,
    )
    focus = (
        " 按 stockIntent 的楼层活动和使用者核对整件。类别和查询词已按功能锁定，"
        "只可从已匹配的完整设备中试装。缺少附件、展示品或影响操作时保留原件。"
        if intent
        else ""
    )
    action = invoke(
        work.run,
        task,
        GUIDE
        + " 已有清晰可用的主体、成组座位或专用设备时优先保留。只有观察到具体功能或造型缺陷且 coverage 有匹配物时才查库。不能为了丰富画面引入与用途无关的装饰。保留时仍给 inspect。"
        + focus,
        ctx,
    )
    work.run.log(
        "storey_stock",
        task=task.id,
        subjects=compact,
        observed=q.get("observation"),
        images=list(map(digest, frames)),
        order=action,
        **actual,
    )
    return action, frames, compact


def improve(work, value, owners, groups):
    from .assetlib_primary import checked, design

    run = work.run
    reports = []
    work.storey_checks = []
    stock = {}
    for index, ((owner, room), group) in enumerate(groups.items()):
        run.check()
        task = run.part(
            owners[owner], owner, "roomStock" + str(index), "本室选材和试装 " + room
        )
        report = dict(accepted=False)
        try:
            if not any("stockIntent" in r for r in group.values()):
                group = members(value, group)
            action, original, compact = plan(work, value, group, task, stock)
            ids = {k: k for k in group}
            for k, r in group.items():
                if sum(v["path"] == r["path"] for v in group.values()) == 1:
                    ids[r["path"]] = k
            inspect = action.get("inspect", [])
            if isinstance(inspect, list):
                work.storey_checks.extend(
                    (room, ids[k], group[ids[k]])
                    for k in inspect[:2]
                    if isinstance(k, str) and k in ids
                )
            if action.get("tool") == "keep":
                report["reason"] = str(action.get("reason"))[:280]
            else:
                key = action.get("subject")
                if isinstance(key, str):
                    key = ids.get(key, key)
                require(isinstance(key, str) and key in group, "候选必须属于本室")
                require(len(stock) < len(work.primary_ids), "本轮独立资产地址已用完")
                child = work.primary_ids[len(stock)]
                require(
                    compact[key]["canReplace"], "保留独立落地组合，单件不可替代多个主体"
                )
                row = dict(deepcopy(group[key]), useFace=compact[key]["useFace"])
                obj = table(value.data["objects"])[owner]
                row["sourceMesh"] = obj["assetRef"]
                row["site"].update(assetRef=obj["assetRef"], scene=stamp(value))

                def check_room(
                    draft,
                    proof,
                    *,
                    child=child,
                    stock=stock,
                    row=row,
                    original=original,
                    compact=compact,
                    key=key,
                    room=room,
                ):
                    obj = table(draft.data["objects"])[child]
                    rev = obj["geometry"]["external"]["revision"]
                    next_stock = dict(stock)
                    next_stock[child] = (
                        obj["assetRef"],
                        work.catalog.resolve(rev["instance"], rev["version"])[2],
                    )
                    after, actual = shot(draft, row, next_stock)
                    panels = room_evidence.compare(original, after)
                    q = run.ask(
                        "Q",
                        "assess",
                        "本室同机位左原右新。俯视和室内门口。局部已查，复核整室有无操作面转错、附件损失、遮挡或破坏其他主要功能。门口未见不是否决理由。只返回 observation 字符串和 safe 布尔值。",
                        dict(
                            request=work.text,
                            subject=compact[key],
                            actual=actual,
                            taggedSide=proof.get("taggedSide"),
                        ),
                        images=panels,
                    )
                    run.log(
                        "storey_stock_review",
                        room=room,
                        scene=actual["scene"],
                        images=list(map(digest, panels)),
                        observation=q,
                    )
                    return dict(
                        safe=q.get("safe") is True and bool(q.get("observation")),
                        observation=q.get("observation"),
                        scene=actual["scene"],
                        images=list(map(digest, panels)),
                    )

                draft, report = design(
                    run,
                    task,
                    work.catalog,
                    work.text,
                    value,
                    row,
                    action,
                    child,
                    room_check=check_room,
                )
                require(work.project.base == run.base, "项目已变")
                if report["accepted"]:
                    obj = table(draft.data["objects"])[child]
                    rev = obj["geometry"]["external"]["revision"]
                    stock[child] = (
                        obj["assetRef"],
                        work.catalog.resolve(rev["instance"], rev["version"])[2],
                    )
                    value = draft
        except (Invalid, OSError) as exc:
            report = dict(accepted=False, reason=checked(run)(exc))
        report.update(room=room, task=task.id)
        reports.append(report)
        run.log("primary_retained", task=task.id, version=VERSION, result=report)
        run.deliver(task, task.brief(), {next(iter(task.scope)): report}, uid())
    work.storey_stock = stock
    return value, reports


def retained(work, value):
    """Read only actual retained geometry after the last placement."""
    from types import SimpleNamespace

    from .assetlib_preview import placed_view
    from .assetlib_primary import checked

    evidence = []
    seen = set()
    for room, key, row in work.storey_checks:
        if (row["owner"], key) in seen:
            continue
        seen.add((row["owner"], key))
        try:
            obj = table(value.data["objects"])[row["owner"]]
            mesh = value.assets[obj["assetRef"]].mesh
            paths = [
                p
                for p in mesh["components"]["spans"]
                if p.startswith(row["path"] + "/")
                and p not in row.get("floorPeers", [])
            ]
            linked = next(
                (
                    r["instance"]
                    for r in obj["geometry"]["architecture"].get("libraryOmissions", [])
                    if r["path"] == row["path"]
                    and r.get("floorPeers", []) == row.get("floorPeers", [])
                ),
                None,
            )
            require(paths or linked, "原目标已丢失")
            crop = dict(
                objectId=None,
                worldBoundsM=row.get("originalBoundsM", row["boundsM"]),
                section=True,
                focusBox=True,
                stock=work.storey_stock,
            )
            frames = [
                placed_view(
                    value,
                    crop,
                    SimpleNamespace(facts=dict(materials=[])),
                    view=cam,
                    size=432,
                )
                for cam in ["iso", "reverse", "top"]
            ]
            note = work.run.ask(
                "Q",
                "assess",
                "当前同一处实物的两张斜视和俯视，遮挡上层已经裁去。只凭可见结构识别主体、台上与台下物件、可判断的具体操作线索以及不清楚处。不要依据配色推断材料。只返回 observation 字符串。",
                dict(view=["iso", "reverse", "top"]),
                images=frames,
            )
            record = dict(
                room=room,
                subject=key,
                group=row["path"],
                owner=row["owner"],
                instance=linked,
                parts=len(paths),
                scene=stamp(value),
                images=list(map(digest, frames)),
                observation=note.get("observation"),
            )
            work.run.log("storey_retained", paths=paths, **record)
            evidence.append(record)
        except (Invalid, OSError) as exc:
            work.run.log("storey_unverified", room=room, reason=checked(work.run)(exc))
    return evidence


def grounded(bounds, elevation):
    return sum(
        bool(min(bounds[p][0, 2] for p in group) < elevation + 0.004)
        for group in primary_carry.clusters(bounds)
    )


def check_entry(value, placement):
    """Check the final add-on against the room's design-time door reserve in local ENU."""
    site = placement.get("site", {})
    path = site.get("path")
    if not path or "/slab" not in path:
        return
    host = site["host"]
    obj = table(value.data["objects"])[host]
    floors = obj["geometry"].get("architecture", {}).get("subdivision", {})
    if len(floors) < 2:
        return
    from itertools import product

    low, high = placement["worldBoundsM"]
    corners = np.asarray(list(product(*zip(low, high, strict=True))))
    local = points(np.linalg.inv(world(value.data)[host]), corners)
    reserve(floors[path.split("/")[0]], local.min(0), local.max(0))


def reserve(rows, low, high):
    for r in rows:
        a, b, d, e = r["boundsM"]
        x = (a + d) / 2
        y = e if r["northDoor"] else b
        y0, y1 = (y - 1.55, y + 0.40) if r["northDoor"] else (y - 0.40, y + 1.55)
        window = [x - 0.78, y0, x + 0.78, y1]
        require(
            high[0] <= window[0]
            or low[0] >= window[2]
            or high[1] <= window[1]
            or low[1] >= window[3],
            r["id"]
            + " 门前保留区冲突。建筑局部 ENU 米，禁入框 "
            + str([round(v, 4) for v in window])
            + "，当前占地 "
            + str([round(float(v), 4) for v in [*low[:2], *high[:2]]])
            + "。调整位置后复测或保留原室。",
        )
