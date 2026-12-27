"""ContentRevision-1. E's structural brief and measured, single-factor comparison.

WIR world bounds are ENU metres. Trial faces and dimensions use Assembly-2 local XYZ.
"""

import re
from copy import deepcopy

from . import access, assembly_faces, content_mounts, portable
from .common import Invalid, canonical, digest, fields, require
from .layout_trials import words

VERSION = "ContentRevision-1"
SOURCE_VERSION = "ContentSources-1"
SELECT = """segments 从完整 intent 切出原话，键为字符串编号，start、end 为 Unicode 字符下标，左闭右开。refs 选1至8项，整段用编号字符串，段内短语用 [编号字符串,"段内唯一的逐字短语"]。例如 ["2",["3","逐字短语"]]。分列目标、关键部位和使用关系。只引用 intent，不改写。confirmedDetail 单独保留，不得冒充原话。assumptions 仅列自选设计假设，无则 []。"""
RECITE = (
    """上一份 E 诊断的原话引用无效。只修订引用与假设。previous 中的两案、原承载面、完整原话及确认要求保持不变，不重做方案。重新核对并保留有依据的内容，不能为原话新增要求。只交 {"refs":[],"assumptions":[]}。若证据不足，交 {"mode":"refer","reason":"交还原承载关系的原因"}。"""
    + SELECT
)


class InvalidCitation(Invalid):
    """Only an unbound citation permits one focused E correction."""


def segments(intent):
    """Exact offsets into the original string. Never normalize punctuation or text."""
    result = {}
    for match in re.finditer(r"[^，。！？；,!?;\r\n]+", intent):
        if match.group().strip():
            result[str(len(result) + 1)] = dict(
                start=match.start(), end=match.end(), text=match.group()
            )
    return result


def citation(ref, catalog):
    if isinstance(ref, str) and ref in catalog:
        return catalog[ref]
    if isinstance(ref, list) and len(ref) == 2:
        key, phrase = ref
        if (
            isinstance(key, str)
            and key in catalog
            and isinstance(phrase, str)
            and phrase.strip()
        ):
            section = catalog[key]
            text = section["text"]
            index = text.find(phrase)
            if index >= 0 and index == text.rfind(phrase):
                start = section["start"] + index
                return dict(start=start, end=start + len(phrase), text=phrase)
    raise InvalidCitation("须选原话段号或该段中唯一的连续短语")


def plan(judgment, scope, catalog=None):
    """Keep legacy diagnoses usable without attributing invented features to E."""
    require(isinstance(judgment, dict), "实物诊断须为对象")
    if "plans" not in judgment:
        fields(judgment, "mode reason")
        return {}
    require(judgment.get("mode") == "trial", "仅试建可提交构造方案")
    require(
        "reason" in judgment
        and set(judgment)
        <= {"mode", "reason", "plans", "features", "refs", "assumptions"},
        "试建诊断字段无效",
    )
    words(judgment, "reason")
    plans = judgment["plans"]
    fields(plans, "A B")
    words(plans, "A B")
    require(plans["A"].strip() != plans["B"].strip(), "须提出两种不同构造")
    assumptions = judgment.get("assumptions", [])
    require(
        isinstance(assumptions, list)
        and len(assumptions) <= 8
        and all(isinstance(q, str) and 0 < len(q.strip()) <= 300 for q in assumptions),
        "设计假设须单列为简短文字",
    )
    refs = judgment.get("refs", judgment.get("features"))
    if (
        not isinstance(refs, list)
        or not 1 <= len(refs) <= 8
        or {"refs", "features"} <= judgment.keys()
    ):
        raise InvalidCitation("须选择1至8项原话证据，不能混交两种引用格式")
    intent = scope["intent"]
    if "refs" in judgment:
        catalog = segments(intent) if catalog is None else catalog
        spans = [citation(ref, catalog) for ref in refs]
    else:
        # Older responses quote a literal, sometimes across clause boundaries.
        invalid = [
            i
            for i, q in enumerate(refs, 1)
            if not isinstance(q, str) or not q.strip() or q not in intent
        ]
        if invalid:
            raise InvalidCitation(f"下列特征没有连续原文依据（从1起）{invalid}")
        spans = []
        for q in refs:
            start = intent.index(q)
            spans.append(dict(start=start, end=start + len(q), text=q))
    features = [span["text"] for span in spans]
    if len(set(features)) != len(features) or any(
        intent[s["start"] : s["end"]] != s["text"] for s in spans
    ):
        raise InvalidCitation("原话证据重复或跨度与原文不符")
    return dict(
        features=features, plans=plans, assumptions=assumptions, sourceSpans=spans
    )


def observer_face(front, route):
    normal = assembly_faces.normal(
        portable.WALL[route.get("observedFrom") or front], "front"
    )
    return next(
        face
        for face in assembly_faces.AXES
        if assembly_faces.normal(portable.WALL[front], face) == normal
    )


def relook_refs(key, proof):
    """Only Q's localized, verified extra-view reasons can support a relook edit."""
    if not all(
        proof.get(k) for k in ("assetHash", "cellsHash", "support", "views", "paths")
    ):
        return {}
    report = proof.get("vision", {})
    follow = report.get("relook", {})
    selection = proof.get("visionSelection", {})
    if (
        follow.get("status") != "observed"
        or follow.get("targetFeatureBound") is not True
    ):
        return {}
    focus = follow.get("focus", {})
    part = focus.get("target")
    view = follow.get("view")
    detail = follow.get("vision", {})
    paths = proof.get("paths", [])
    if not (
        focus.get("status") == "requested"
        and type(part) is int
        and 1 <= part <= len(paths)
        and selection.get("target") == part
        and selection.get("status") == "selected"
        and isinstance(view, str)
        and view in selection.get("available", [])
        and selection.get("choice", {}).get("view") == view
        and detail.get("pair") == ["station", view]
        and detail.get("structured") is True
    ):
        return {}
    image = selection.get("candidates", {}).get(view, {})
    pixels = image.get("partPx", [])
    stamp = image.get("hash")
    if not (
        stamp
        and stamp == follow.get("hash")
        and stamp not in {v.get("hash") for v in proof["views"].values()}
        and len(pixels) == len(paths)
        and pixels[part - 1] > 0
    ):
        return {}
    refs = {}
    for n, row in enumerate(detail.get("features", []), 1):
        reason = row.get("reason")
        if (
            row.get("view") == 2
            and row.get("ids") == [part]
            and row.get("hit") == part
            and not row.get("conflict")
            and row.get("state") in ("seen", "missing")
            and isinstance(reason, str)
            and reason.strip()
        ):
            binding = [
                key,
                proof["assetHash"],
                proof["cellsHash"],
                proof["support"],
                paths[part - 1],
                stamp,
                row,
            ]
            token = f"{key}-{n}-" + digest(canonical(binding))[:12]
            refs[token] = dict(part=part, reason=reason, view=view, hash=stamp)
    return refs


def review(design, result, limit, *, exclude=(), key=None, proof=None):
    rows = design["mounts"]
    parts = []
    for i, row in enumerate(rows, 1):
        pixels = {view: values[1][i - 1] for view, values in result["views"].items()}
        parts.append(dict(id=i, name=row[0], face=row[2], px=pixels))
    draft = dict(
        design=design,
        result=result,
        visibility=parts,
        relookRefs=relook_refs(key, proof) if key and proof else {},
        faceChanges=content_mounts.face_changes(rows, limit, exclude=exclude),
    )
    if result.get("vision", {}).get("relook", {}).get("status") == "observed":
        # The integration adapter may replace result.blind with a relook quote.
        # Identical first and extra readings must still allow the first reading.
        draft["primaryBlindHash"] = digest(canonical(result["blind"]))
    return draft


def resolve(edit, draft, features, *, legacy=False):
    """Bind an E-selected move to this draft's own Q evidence and numbered part."""
    if legacy and set(edit) == {"key", "part", "row", "reason"}:
        return edit
    move = "ref" in edit
    fields(
        edit,
        "key feature evidence reason "
        + ("ref" if move else "part row")
        + (" relookRef" if "relookRef" in edit else ""),
    )
    words(edit, "key feature evidence reason")
    require(edit["feature"] in features, "须选择原文特征")
    if move:
        ref = edit["ref"]
        require(
            isinstance(ref, str) and ref in draft["faceChanges"], "本稿无该换面选项"
        )
        item = draft["faceChanges"][ref]
        part = item["part"]
        row = deepcopy(draft["design"]["mounts"][part - 1])
        row[2] = item["face"]
    else:
        part, row = edit["part"], edit["row"]
    if "relookRef" in edit:
        token = edit["relookRef"]
        refs = draft.get("relookRefs", {})
        require(
            isinstance(token, str)
            and token in refs
            and token.startswith(edit["key"] + "-")
            and type(part) is int
            and refs[token]["part"] == part
            and edit["evidence"] == refs[token]["reason"],
            "补看须逐字引用同稿同件的实测特征依据",
        )
    else:
        blind = draft["result"]["blind"]
        require(
            any(edit["evidence"] in blind.get(k, "") for k in ("observed", "unknown")),
            "须引用所改稿的匿名观察",
        )
        extra = draft["result"].get("vision", {}).get("relook", {})
        if blind == extra.get("blind") and draft.get("primaryBlindHash") != digest(
            canonical(blind)
        ):
            focus = extra.get("focus", {})
            require(
                extra.get("status") == "observed"
                and extra.get("targetFeatureBound") is True
                and focus.get("status") == "requested"
                and type(focus.get("target")) is int
                and type(part) is int
                and focus["target"] == part,
                "补看引文须对应所改件号",
            )
    return dict(key=edit["key"], part=part, row=row, reason=edit["reason"])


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
