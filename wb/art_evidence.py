"""ArtReview-7. Same-camera evidence from Sight-1, building ENU m, HFOV deg, px."""

import numpy as np

from . import sight
from .common import require


def framing(tri, pose):
    """Only call a leaf outside when a single frustum plane excludes it entirely."""
    eye, aim, fov = pose
    direction = np.subtract(aim, eye, dtype=float)
    direction /= np.linalg.norm(direction)
    right = np.cross(direction, [0, 0, 1])
    if np.linalg.norm(right) < 1e-7:
        right = np.array([1.0, 0.0, 0.0])
    right /= np.linalg.norm(right)
    points = tri.reshape(-1, 3) - eye
    x, y, z = (
        points @ np.stack([right, np.cross(right, direction), direction], axis=1)
    ).T
    w = z * np.tan(np.radians(fov / 2))
    h = w * round(sight.WIDTH * 0.6) / sight.WIDTH
    if max(z) <= 0 or any(np.all(p < 0) for p in (w - x, w + x, h - y, h + y)):
        return "outside"
    if np.all(z >= 0.17) and np.all(np.abs(x) <= w) and np.all(np.abs(y) <= h):
        return "inside"
    return "clipped"


def isolated(survey, path, pose):
    part = survey.pieces[survey.raw.index(path) - 1]
    _, mask = sight.raster([part], *pose[:2], sight.WIDTH, pose[2])
    return mask > 0, framing(part[1], pose)


def internal_occlusion(survey, shots):
    """Intersections for named leaves only. The union mask cannot attribute a pair."""
    result = {}
    for view, shot in shots.items():
        rows = {}
        for path in survey.parts:
            mask, _ = isolated(survey, path, shot.report["cameraMdeg"])
            counts = np.bincount(shot.pixels[mask])
            blockers = {
                survey.leaves[i]: int(n)
                for i, n in enumerate(counts)
                if n and i in survey.leaves and survey.leaves[i] != path
            }
            if blockers:
                rows[path] = blockers
        if rows:
            result[view] = rows
    return result


def disappearances(loss, revised, survey):
    result = {}
    for view, rows in loss.items():
        gone = {}
        for path, (old, new) in rows.items():
            if new:
                continue
            if path not in survey.raw:
                gone[path] = dict(beforePx=old, cause="missing")
                continue
            mask, frame = isolated(survey, path, revised[view]["cameraMdeg"])
            projected = int(mask.sum())
            cause = (
                "occluded"
                if projected
                else "outside"
                if frame == "outside"
                else "noProjection"
            )
            gone[path] = dict(beforePx=old, projectedAfterPx=projected, cause=cause)
        if gone:
            result[view] = gone
    return result


def objective(proposal, view, before, after, surveys, primary=None):
    """Check only the predeclared relation. It does not determine the winning draft."""
    claim = proposal.get("gain")
    lead = proposal["options"][proposal["pick"] - 1]["lead"]
    result = dict(view=view, lead=lead, supported=False)
    if not isinstance(claim, dict):
        return dict(result, reason="没有预先指定可核实的主收益")
    path, kind = claim.get("path"), claim.get("kind")
    base = surveys[0]
    exact = path in (base.parts or base.leaves.values()) and lead == base.focus
    if not (exact or path == lead and not base.parts) or (primary and path != primary):
        return dict(result, reason="主收益与选定主角或活动主体不一致")
    result.update(kind=kind, path=path)
    if exact and path not in surveys[1].leaves.values():
        return dict(result, reason="试稿缺少原焦点叶件")
    pair = (before[view], after[view])
    if kind == "firstRead":
        hits = []
        for shot in pair:
            report = shot.report
            hit = report["opinion"].get("hitPath") if exact else report["firstPath"]
            if report["opinion"]["mode"] != "image" or not hit:
                return dict(result, reason="缺少可回查的图像定位")
            hits.append(hit == path)
        changed = (
            pair[0].report["opinion"]["reply"]["first"]
            != pair[1].report["opinion"]["reply"]["first"]
        )
        return dict(
            result,
            hits=hits,
            descriptionChanged=changed,
            supported=hits == [False, True] and changed,
        )
    if not exact or kind not in ("unblock", "inFrame"):
        return dict(result, reason="需要明确的焦点叶件及可检验的关系")
    blocker = claim.get("blocker")
    rows = []
    for shot, survey in zip(pair, surveys):
        mask, frame = isolated(survey, path, shot.report["cameraMdeg"])
        row = dict(
            frame=frame, visiblePx=shot.leaves[path], projectedPx=int(mask.sum())
        )
        if kind == "unblock":
            if blocker not in survey.raw or not blocker or blocker == path:
                return dict(result, reason="指定阻挡者未在两稿绑定")
            row["blockedPx"] = int(
                np.count_nonzero(mask & (shot.pixels == survey.raw.index(blocker)))
            )
        rows.append(row)
    a, b = rows
    if kind == "unblock":
        result["blocker"] = blocker
        supported = (
            a["blockedPx"] > 0
            and b["blockedPx"] == 0
            and b["visiblePx"] > a["visiblePx"]
            and b["projectedPx"] - b["visiblePx"] < a["projectedPx"] - a["visiblePx"]
        )
    else:
        supported = (
            a["frame"] == "clipped"
            and b["frame"] == "inside"
            and a["visiblePx"] > 0
            and b["visiblePx"] > 0
        )
    return dict(result, measurements=rows, supported=supported)


def check_reviews(reply, gone):
    """C and F must independently account for the same missing appearances."""
    notes = reply.get("lostReview", {})
    require(
        isinstance(notes, dict)
        and set(notes) == set(gone)
        and all(
            isinstance(notes[v], dict)
            and set(notes[v]) == set(paths)
            and all(
                isinstance(s, dict)
                and s.get("cause") == paths[p]["cause"]
                and isinstance(s.get("effect"), str)
                and 0 < len(s["effect"].strip()) <= 300
                for p, s in notes[v].items()
            )
            for v, paths in gone.items()
        ),
        "未按原机位逐件复核消失的实物及次要活动",
    )
