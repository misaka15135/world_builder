"""RoomPose-2. Measured group trials during construction. World ENU metres, CCW degrees."""

from copy import deepcopy
from math import atan2, degrees, radians
from types import SimpleNamespace

import numpy as np

from . import assetlib_scene as bridge
from .assetlib_preview import placed_view
from .common import Invalid, canonical, digest, require, vector
from .model import InvalidReviewReply, review_arguments
from .primary_geometry import side_distances
from .scene import Scene, SceneCheck, matrix, points, table, trs, world

VERSION = "RoomPose-2"
SIDES = "ENWS"
VIEW = """你按图检查实际家具能否互相配合。俯视上北右东，斜视来自东南，反向斜视来自西北。裁走墙顶，仅基础色。用几何编号说明各件可见开口、靠背、实际使用侧、朝向关系及问题。upperSkin 是外侧18%带内上半部竖面投影面积比，较大常表示背板，需结合实物判断。看不清写不确定。只返回 observation 字符串。"""


def review(run, guide, evidence):
    """One correction only for invalid format, with identical evidence."""
    schema = " 只返回 pass 布尔值和 issues 字符串数组。问题写入 issues，无问题给空数组。不要附说明或建议字段。"
    for attempt in range(2):
        try:
            return review_arguments(run.ask("F", "check", guide + schema, evidence), {})
        except InvalidReviewReply as exc:
            if attempt:
                raise
            run.log(
                "layout_format_retry",
                reason=str(exc),
                evidence=digest(canonical(evidence)),
            )
            schema += " 上次回复格式不合法。仅修正字段格式，保持原有问题和结论。"


def describe(value, pool):
    mats = world(value.data)
    out = {}
    for k, row in pool.items():
        low, high = np.asarray(row["boundsM"])
        owner = row["owner"]
        transform = mats[owner]
        mesh = value.assets[row["sourceMesh"]].mesh
        vertices = points(transform, np.reshape(mesh["positions"], (-1, 3)))
        faces = vertices[np.reshape(mesh["indices"], (-1, 3))]
        centers = faces.mean(axis=1)
        a, b, c = faces.transpose((1, 0, 2))
        areas = abs(np.cross(b - a, c - a)) / 2
        size = high - low
        rel = (centers - low) / size
        skin = {}
        for j, side in enumerate(SIDES):
            d = j % 2
            edge = rel[:, d] >= 0.82 if j < 2 else rel[:, d] <= 0.18
            mask = (rel[:, 2] >= 0.5) & edge
            skin[side] = round(
                float(2 * areas[mask, d].sum() / (size[2] * size[1 - d])), 2
            )
        out[k] = dict(
            name=row["name"],
            xyM=((low + high) / 2)[:2].round(4).tolist(),
            sizeM=row["sizeM"],
            yawDeg=round(degrees(atan2(transform[1, 0], transform[0, 0]))) % 360,
            upperSkin=skin,
            gapM={s: m["gapM"] for s, m in side_distances(value, row).items()},
        )
    return out


def occupied(value, rows):
    """Measured items which cannot be moved by this proposal still occupy floor space."""
    fixed = bridge._protected(value, ())
    if not rows:
        return fixed
    owners = {row["owner"] for row in rows.values()}
    bottom = min(row["boundsM"][0][2] for row in rows.values())
    top = max(row["boundsM"][1][2] for row in rows.values())
    transforms = world(value.data)
    for obj in value.data["objects"]:
        key = obj["id"]
        if (
            key in owners
            or not obj["kind"].startswith("item_")
            or not obj.get("assetRef")
        ):
            continue
        mesh = value.assets[obj["assetRef"]].mesh
        xyz = points(transforms[key], np.reshape(mesh["positions"], (-1, 3)))
        low, high = xyz.min(0), xyz.max(0)
        if high[2] <= bottom + 1e-6 or low[2] >= top - 1e-6:
            continue
        fixed.append(
            dict(
                id=key,
                minM=low.tolist(),
                maxM=high.tolist(),
                basis="fixed item envelope",
            )
        )
    return fixed


def inspect(
    value, rows, key=None, *, stock=None, views=("top", "iso", "reverse"), isolate=False
):
    low, high = np.asarray(next(iter(rows.values()))["boundsM"])
    if key:
        bounds = rows[key]["boundsM"]
    else:
        x, y, u, v = next(iter(rows.values()))["site"]["boundsXY_M"]
        bounds = [
            [x, y, float(low[2])],
            [u, v, max(r["boundsM"][1][2] for r in rows.values())],
        ]
    frame = SimpleNamespace(facts=dict(materials=[]))
    report = dict(
        worldBoundsM=bounds,
        section=True,
        room=not key,
        isolate=rows[key]["owner"] if key and isolate else None,
        objectId=None,
        stock=stock or {},
    )
    return [placed_view(value, report, frame, view=view, size=512) for view in views]


def trial(value, pool, moves):
    """Execute just the named simultaneous poses. Support, scope and clearances are mandatory."""
    require(
        isinstance(moves, list) and 1 <= len(moves) <= len(pool), "需要有效动作列表"
    )
    data = deepcopy(value.data)
    matrices = world(data)
    objects = table(data["objects"])
    used = set()
    source = bridge.stamp(value)
    protected = bridge._protected(value, ())
    for order in moves:
        require(isinstance(order, dict), "动作格式错误")
        k, xy, turn = [order.get(w) for w in ("id", "xyM", "turn")]
        require(
            isinstance(k, str)
            and k in pool
            and vector(xy, 2)
            and type(turn) is int
            and turn in (0, 90, 180, 270),
            "核对对象、中心与转角",
        )
        row = pool[k]
        owner = row["owner"]
        obj = objects[owner]
        require(
            owner not in used
            and row["path"] is None
            and row["site"]["scene"] == source
            and obj["assetRef"] == row["sourceMesh"],
            "重复、非独立件或原稿变化",
        )
        used.add(owner)
        center = np.mean(row["boundsM"], axis=0)
        desired = (
            matrix(trs([*xy, float(center[2])], radians(turn)))
            @ matrix(trs((-center).tolist()))
            @ matrices[owner]
        )
        obj["transform"] = bridge._local(matrices[obj["parentId"]], desired)
        xyz = points(
            desired,
            np.reshape(value.assets[obj["assetRef"]].mesh["positions"], (-1, 3)),
        )
        low, high = xyz.min(0), xyz.max(0)
        if external := obj["geometry"].get("external"):
            require(
                row.get("newInstance") == external["revision"]["instance"]
                and external.get("primary")
                and external["support"]["path"] == "@floor",
                "仅能联合试摆本轮未确认的独立主体",
            )
            external["primary"]["boundsM"] = [low.tolist(), high.tolist()]
            support = external["support"]
            support.update(
                xyM=xy, yawRad=(support["yawRad"] + radians(turn)) % (2 * np.pi)
            )
        from shapely import MultiPoint

        area = bridge._region(value, row["site"])
        require(
            abs(low[2] - row["site"]["zM"]) < 1e-6
            and area.buffer(1e-7).covers(MultiPoint(xyz[:, :2]).convex_hull),
            k + " 落地范围越过地面或孔洞",
        )
        bridge._clearance(low, high, protected)
    result = Scene(data, value.assets.copy())
    require(
        set(result.diff(value.data)) <= used and bridge.stamp(result) != source,
        "越界或无变化",
    )
    SceneCheck().run(result)
    return result


def conflict_report(rows, moves, reserved):
    """Localise a rejected pose. Each suggestion range holds all other moves fixed."""
    from .primary_carry import intervals

    if not moves or not rows:
        return {}
    posed = {k: np.asarray(r["boundsM"])[:, :2] for k, r in rows.items()}
    for m in moves:
        xy, turn = m.get("xyM"), m.get("turn")
        if not vector(xy, 2) or type(turn) is not int or turn not in (0, 90, 180, 270):
            return {}
        d = np.asarray(rows[m["id"]]["sizeM"][:2]) / 2
        if turn % 180:
            d = d[::-1]
        posed[m["id"]] = np.array([xy - d, xy + d])
    for i, r in enumerate(reserved):
        posed["reserve" + str(i + 1)] = np.asarray([r["minM"], r["maxM"]])[:, :2]
    issues = {}
    for m in moves:
        k = m["id"]
        floor = np.reshape(rows[k]["site"]["boundsXY_M"], (2, 2))
        mid = floor.mean(0)
        low, high = posed[k]
        blockers = [
            h
            for h, (x, y) in posed.items()
            if h != k and np.all(np.minimum(y, high) - np.maximum(x, low) > 1e-7)
        ]
        if np.any(low < floor[0]) or np.any(high > floor[1]):
            blockers.append("floor")
        if blockers:
            possible = intervals(
                (floor[1] - floor[0]) / 2,
                (high - low) / 2,
                [v - mid for h, v in posed.items() if h != k],
            )
            issues[k] = dict(
                blockedBy=blockers,
                xyRangesM=[
                    (np.array(p) + mid).round(5).tolist() for p in possible[:12]
                ],
            )
    return issues


def observed(reply):
    text = reply.get("observation")
    require(
        isinstance(text, str) and text.strip() and len(text) <= 6000,
        "缺少可复核的观察说明",
    )
    return text


def amend(previous, order):
    """E edits exactly the rows it chooses. No geometric or semantic search."""
    edits = order.get("moves", [])
    undo = order.get("undo", [])
    require(
        isinstance(edits, list) and isinstance(undo, list) and (edits or undo),
        "需要局部调整或撤销项",
    )
    require(
        all(
            isinstance(m, dict) and isinstance(m.get("id"), str)
            for m in edits + previous
        ),
        "需要逐件动作",
    )
    plan = {m["id"]: m for m in previous}
    require(all(isinstance(k, str) and k in plan for k in undo), "撤销须为上稿动作编号")
    require(
        len({m["id"] for m in edits}) == len(edits)
        and not set(undo).intersection(m["id"] for m in edits),
        "同件不能重复编辑或同时撤销",
    )
    for k in undo:
        plan.pop(k, None)
    for m in edits:
        plan[m["id"]] = dict(plan.get(m["id"], {}), **m)
    return list(plan.values())


def survey(work, value, pool):
    """Inventory evidence only. Defer poses until the actual assets are known."""
    from .assetlib_primary import checked

    scope = {k: r for k, r in pool.items() if not r["path"]}
    if not 2 <= len(scope) <= 20 or work.run.approved_changes:
        return {}
    report = dict(version=VERSION, source=bridge.stamp(value), accepted=False)
    try:
        data = describe(value, scope)
        images = inspect(value, scope)
        q = work.run.ask("Q", "assess", VIEW, dict(measured=data), images=images)
        report.update(observed=observed(q), images=list(map(digest, images)))
        work.run.log("layout_inventory", result=report, subjects=data)
    except (Invalid, OSError) as exc:
        report["reason"] = checked(work.run)(exc)
    return report
