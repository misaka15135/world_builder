"""ContentRevision-1. E's structural brief and measured, single-factor comparison.

WIR world bounds are ENU metres. Trial faces and dimensions use Assembly-2 local XYZ.
"""

from copy import deepcopy

from . import access, assembly_faces, content_mounts, portable
from .common import fields, require
from .layout_trials import words

VERSION = "ContentRevision-1"


def plan(judgment, scope):
    """Keep legacy diagnoses usable without attributing invented features to E."""
    if "features" not in judgment and "plans" not in judgment:
        fields(judgment, "mode reason")
        return {}
    fields(judgment, "mode reason features plans")
    features = judgment["features"]
    require(
        isinstance(features, list)
        and 1 <= len(features) <= 8
        and all(
            isinstance(q, str) and q.strip() and q in scope["intent"] for q in features
        )
        and len(set(features)) == len(features),
        "物件特征须逐项引用不重复的用户原文",
    )
    plans = judgment["plans"]
    fields(plans, "A B")
    words(plans, "A B")
    require(plans["A"].strip() != plans["B"].strip(), "须提出两种不同构造")
    return dict(features=features, plans=plans)


def observer_face(front, route):
    normal = assembly_faces.normal(
        portable.WALL[route.get("observedFrom") or front], "front"
    )
    return next(
        face
        for face in assembly_faces.AXES
        if assembly_faces.normal(portable.WALL[front], face) == normal
    )


def review(design, result, limit, *, exclude=()):
    rows = design["mounts"]
    parts = []
    for i, row in enumerate(rows, 1):
        pixels = {view: values[1][i - 1] for view, values in result["views"].items()}
        parts.append(dict(id=i, name=row[0], face=row[2], px=pixels))
    return dict(
        design=design,
        result=result,
        visibility=parts,
        faceChanges=content_mounts.face_changes(rows, limit, exclude=exclude),
    )


def resolve(edit, draft, features, *, legacy=False):
    """Bind an E-selected move to this draft's own Q evidence and numbered part."""
    if legacy and set(edit) == {"key", "part", "row", "reason"}:
        return edit
    move = "ref" in edit
    fields(edit, "key feature evidence reason " + ("ref" if move else "part row"))
    words(edit, "key feature evidence reason")
    require(edit["feature"] in features, "须选择原文特征")
    blind = draft["result"]["blind"]
    require(
        any(edit["evidence"] in blind.get(k, "") for k in ("observed", "unknown")),
        "须引用所改稿的匿名观察",
    )
    if not move:
        return {k: edit[k] for k in ("key", "part", "row", "reason")}
    ref = edit["ref"]
    require(isinstance(ref, str) and ref in draft["faceChanges"], "本稿无该换面选项")
    item = draft["faceChanges"][ref]
    row = deepcopy(draft["design"]["mounts"][item["part"] - 1])
    row[2] = item["face"]
    return dict(key=edit["key"], part=item["part"], row=row, reason=edit["reason"])


def compare(before, after, edit):
    """Compare bound meshes in the same frame, including any linked children."""
    prior, current = before["proof"], after["proof"]
    paths = before["kit"]["sourcePaths"]
    require(paths == after["kit"]["sourcePaths"], "修订稿实物路径不符")
    boxes = [access.geometry(*trial["built"][:2]) for trial in (before, after)]
    changed = []
    for i, path in enumerate(paths, 1):
        bounds = [list(b[path]) for b in boxes]
        profiles = [p["parts"][i - 1]["profile"] for p in (prior, current)]
        if bounds[0] != bounds[1] or profiles[0] != profiles[1]:
            changed.append(dict(id=i, path=path, boundsM=bounds, profiles=profiles))
    require(any(c["id"] == edit["part"] for c in changed), "指定部件实物未变")
    views = {}
    require(prior["views"].keys() == current["views"].keys(), "修订视角不符")
    for name, old in prior["views"].items():
        new = current["views"][name]
        require(old["cameraMdeg"] == new["cameraMdeg"], "修订机位改变")
        views[name] = dict(
            imageChanged=old["hash"] != new["hash"],
            deltaPx=[b - a for a, b in zip(old["partPx"], new["partPx"])],
        )
    require(any(v["imageChanged"] for v in views.values()), "实物虽变，复拍画面均未变")
    return dict(
        version=VERSION,
        axes="ENU",
        units="m",
        source=edit["key"],
        part=edit["part"],
        assets=[prior["assetHash"], current["assetHash"]],
        changed=changed,
        views=views,
    )
