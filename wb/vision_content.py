"""VisionContent-1. Anonymous WIR-C2 instance readings. Building ENU m, HFOV degrees."""

from copy import deepcopy

import numpy as np

from . import access, portable, sample_review
from . import content_evidence as evidence
from .common import canonical, digest, require
from .model import InvalidModelReply

VERSION = "VisionContent-1"
MIN_PX = 13  # Same lower bound as SampleReview-2, never a recognition score.
ANGLE = """独立查看当前站位图。选一个 available 中的近景以分辨轮廓、间隙与承托。若有 partPx，各列从1起对应同一批实物，station 是固定主图，其他为各近景实测可见像素。优先查看站位看不清的部位。交 {"view":"镜头键","reason":"待核实的具体形态"}。"""
BLIND = """独立观察第一张站位和第二张近景。只辨认表中编号指向的实物，不用旁物或数量推断名称、用途或连接。parts 每行是件号、两图可见像素、两图各自的件内参考点，null 为不可见。像素坐标左上原点，向右向下。不同件不一定属于同一物件。
交 {"observed":"最像什么及可见结构","unknown":"不明确处","features":[{"kind":"outline","ids":[1],"view":1,"xy":[x,y],"state":"seen","reason":"实际外形"}]}。features 最多8条，逐条分开写本体外轮廓 outline、可见表面 surface、圆柱轮廓 round、两件之间露出下方承托面的间隙 gap、直接落在承托面 support。gap 填同一物件两个件号，seen 的 xy 指向其间露底点，missing 仅指贴合处、xy 指向首件；其余填一个件号，xy 指向该件，可用参考点。view 为1或2。state 为 seen、unclear 或 missing；遮挡、过小、不能定位写 unclear 且 xy 可空。missing 仅指确定没有的结构，不能从不可见推定。没有目标件时 features 留空。"""


def bind(built, proof, paths):
    """Resolve the ordered leaves against the measured WIR and this exact asset."""
    c, asset = built[:2]
    point = proof["support"]
    group = point.rpartition("/")[0]
    require(
        asset.id == proof["assetHash"]
        and digest(canonical(c.cells)) == proof["cellsHash"],
        "观察实例与实测资产不一致",
    )
    boxes = access.geometry(c, asset)
    direct = evidence.contacts(boxes, point)
    require(set(direct) == set(proof["touch"]), "承载接触记录已变化")
    if not paths:
        require(not proof.get("paths"), "缺少样件路径")
        return [p for p in direct if p.rpartition("/")[0] == group], boxes
    kit = next(
        (
            r.get("portableKit")
            for r in c.subdivision["level1"]
            if r["id"] == group.rpartition("/")[0]
        ),
        None,
    )
    require(
        kit
        and paths == proof.get("paths") == kit["sourcePaths"]
        and any(
            place["support"] == point and leaves == paths
            for _, place, leaves in portable.addresses(kit)
        )
        and paths[0] in direct
        and proof.get("parts")
        == evidence.measured_parts(built, kit, paths, kit["placements"][0], boxes),
        "件号与承托实例不符",
    )
    return paths, boxes


def alternatives(near, boxes):
    """Rotate the diagnostic eye about the same aim. Never move the station."""
    eye, aim, fov = near
    x, y = eye[0] - aim[0], eye[1] - aim[1]
    result = {}
    for name, dx, dy in (("ccw", -y, x), ("opposite", -x, -y), ("cw", y, -x)):
        pos = [aim[0] + dx, aim[1] + dy, eye[2]]
        if not any(
            all(b[i] < pos[i] < b[i + 3] for i in range(3)) for b in boxes.values()
        ):
            result[name] = [pos, aim, fov]
    return result


def supplement(run, built, point, leaves, boxes, views, images, masks):
    near = next(k for k in views if k != "station")
    weak = [i for i, n in enumerate(views[near]["partPx"]) if n < MIN_PX]
    if not weak:
        return near, {}
    shots = alternatives(views[near]["cameraMdeg"], boxes)
    extra, photos, ids = evidence.project(built, point, shots, leaves)
    useful = [
        k
        for k, v in extra.items()
        if v["supportPx"] >= MIN_PX and any(v["partPx"][i] >= MIN_PX for i in weak)
    ]
    if not useful:
        return near, dict(candidates=extra)
    options = [near, *useful]
    pixels = {
        k: v["partPx"] for k, v in (views | extra).items() if k in ["station", *options]
    }
    try:
        choice = run.ask(
            "Q",
            "assess",
            ANGLE,
            dict(available=options, partPx=pixels),
            images=[images["station"]],
        )
    except InvalidModelReply:
        choice = None
    name = choice.get("view") if isinstance(choice, dict) else None
    if not (
        name in options
        and set(choice) == {"view", "reason"}
        and isinstance(choice.get("reason"), str)
        and 0 < len(choice["reason"].strip()) <= 400
    ):
        return near, dict(candidates=extra, unavailable="补看选择无效，保留固定近景")
    if name != near:
        images[name], masks[name] = photos[name], ids[name]
    return name, dict(candidates=extra, choice=choice)


def anchor(mask, number):
    """Return a real fragment near the centroid, including for nonconvex silhouettes."""
    y, x = np.where(mask == number)
    if not x.size:
        return None
    k = np.argmin((x - x.mean()) ** 2 + (y - y.mean()) ** 2)
    return [int(x[k]), int(y[k])]


def open_gap(mask, x, y, ids):
    """An uninterrupted scan through visible support between these two exact IDs."""
    if mask[y, x] != 0:
        return False
    for line, pos in ((mask[y], x), (mask[:, x], y)):
        left, right = line[:pos], line[pos + 1 :]
        a, b = left[left != 0], right[right != 0]
        if a.size and b.size and {a[-1], b[0]} == set(ids):
            return True
    return False


def adjoining(mask, number, *, support=False):
    """Four-neighbour boundary with the carrier or the outside of the target."""
    for a in (mask, mask.T):
        other = (a == 0) if support else (a <= 0)
        if np.any(((a[1:] == number) & other[:-1]) | ((a[:-1] == number) & other[1:])):
            return True
    return False


def verify(row, pair, pixels, proof, leaves, boxes):
    """Keep model claims separate from what the scoped masks and solids corroborate."""
    if not isinstance(row, dict):
        return None
    ids, view, kind = (row.get(k) for k in ("ids", "view", "kind"))
    state, xy, reason = (row.get(k) for k in ("state", "xy", "reason"))
    if not (
        kind in ("outline", "surface", "round", "support", "gap")
        and state in ("seen", "unclear", "missing")
        and type(view) is int
        and view in (1, 2)
        and isinstance(ids, list)
        and len(ids) == (2 if kind == "gap" else 1)
        and all(type(i) is int and 1 <= i <= len(leaves) for i in ids)
        and len(set(ids)) == len(ids)
        and isinstance(reason, str)
        and 0 < len(reason.strip()) <= 180
    ):
        return None
    mask = pair[view - 1]
    counts = [pixels[i - 1] for i in ids]
    result = dict(
        kind=kind,
        ids=ids,
        view=view,
        partPx=counts,
        claim=state,
        reason=reason,
        state="unclear",
    )
    if state == "unclear" or any(p[view - 1] < MIN_PX for p in counts):
        return dict(result, basis="未辨清或该图有效像素不足")
    if not (
        isinstance(xy, list)
        and len(xy) == 2
        and all(
            type(v) is int and 0 <= v < limit for v, limit in zip(xy, mask.shape[::-1])
        )
    ):
        return dict(result, basis="无有效图内点")
    x, y = xy
    i = ids[0]
    result.update(xy=xy, hit=int(mask[y, x]))
    if not (kind == "gap" and state == "seen") and mask[y, x] != i:
        return dict(result, basis="点位未命中该件")
    parts = proof.get("parts", [])
    if kind == "surface" and state == "seen":
        return dict(result, state=state, basis="命中可见表面，不证明形成外轮廓")
    if kind == "outline":
        if state == "seen":
            if adjoining(mask, i):
                return dict(
                    result, state=state, basis="点命中且有外缘，具体形状由Q判断"
                )
            return dict(result, basis="表面可见，未形成外缘")
    elif kind == "round" and parts:
        profile = parts[i - 1]["profile"]
        if (
            state == "seen" and profile.startswith("cylinder-") and adjoining(mask, i)
        ) or (state == "missing" and profile == "block"):
            return dict(result, state=state, basis=profile)
    elif kind == "support":
        direct = leaves[i - 1] in proof["touch"]
        if direct and state == "seen" and adjoining(mask, i, support=True):
            return dict(result, state=state, basis="底面接触且投影与承托面相邻")
        if not direct and state == "missing":
            return dict(result, state=state, basis="该件没有直接落在承托面")
    elif kind == "gap" and parts:
        j = ids[1]
        if state == "missing" and (
            parts[i - 1]["parent"] == j or parts[j - 1]["parent"] == i
        ):
            return dict(result, state=state, basis="仅贴装接合处无间隙")
        a, b = (boxes[leaves[n - 1]] for n in ids)
        separation = max(max(a[k], b[k]) - min(a[k + 3], b[k + 3]) for k in range(3))
        if state == "seen" and separation > 2e-5 and open_gap(mask, x, y, ids):
            return dict(
                result,
                state=state,
                basis="两件包围盒分离且其间露底",
                separationM=round(separation, 5),
            )
    return dict(result, basis="该结构缺少同件实测支持")


def shared(views):
    """Only report IDs individually resolvable in every specified view."""
    if not views or any(v["supportPx"] < MIN_PX for v in views):
        return []
    return [
        i
        for i, counts in enumerate(zip(*(v["partPx"] for v in views)), 1)
        if min(counts) >= MIN_PX
    ]


def record_geometry(run, task, key, built, proof, shots, paths, *, log):
    """ContentTrial-1 hook. Keep the two control views immutable through all drafts."""
    require(not getattr(run, "approved_changes", None), "修改上下文不允许匿名观察")
    require(len(shots) == 2 and "station" in shots, "需要固定站位和近景")
    require(
        list(shots["station"][0][:2]) == list(proof["route"]["standingM"])
        and all(shot[1] == shots["station"][1] for shot in shots.values()),
        "站位或目标中心与实测不一致",
    )
    point = proof["support"]
    leaves, boxes = bind(built, proof, paths)
    if not paths:
        proof["contactPaths"] = leaves
    views, images, masks = evidence.project(built, point, shots, leaves)
    proof["views"] = views
    if hasattr(run, "capture"):
        run.capture(f"content-{task.id}-{key}", images.copy())
    log(run, task, "measured", key=key, proof=deepcopy(proof))
    if paths:
        require(
            all(v["supportPx"] and sum(v["partPx"]) for v in views.values()),
            "站位或近景未同时看见支承与样件",
        )
    name, selection = supplement(run, built, point, leaves, boxes, views, images, masks)
    if name not in views and hasattr(run, "capture"):
        run.capture(f"content-{task.id}-{key}-extra", {name: images[name]})
    order = ["station", name]
    pair = [masks[k] for k in order]
    all_views = views | selection.get("candidates", {})
    chosen = [all_views[k] for k in order]
    pixels = [list(p) for p in zip(*(v["partPx"] for v in chosen))]
    parts = [
        [i, counts, [anchor(m, i) for m in pair]] for i, counts in enumerate(pixels, 1)
    ]
    context = dict(
        parts=parts,
        sizePx=list(pair[0].shape[::-1]),
        supportPx=[v["supportPx"] for v in chosen],
    )
    reply = run.ask("Q", "assess", BLIND, context, images=[images[k] for k in order])
    legacy = isinstance(reply, dict) and set(reply) == {"observed", "unknown"}
    raw = reply.get("features") if isinstance(reply, dict) else None
    if isinstance(reply, dict):
        reply = {k: v for k, v in reply.items() if k != "features"}
    blind = sample_review.parse_blind(run, task, reply, "content-" + key)
    rows = raw if isinstance(raw, list) else []
    checks = [verify(r, pair, pixels, proof, leaves, boxes) for r in rows[:8]]
    features = [r for r in checks if r]
    report = dict(
        version=VERSION,
        pair=order,
        partPx=pixels,
        controlCommon=shared(list(views.values())),
        pairCommon=shared(chosen),
        features=features,
        discarded=len(rows) - len(features),
        structured=isinstance(raw, list),
        legacy=legacy,
        weakAtStation=[i for i, (a, _) in enumerate(pixels, 1) if a < MIN_PX],
        direct=[i for i, p in enumerate(leaves, 1) if p in proof["touch"]],
    )
    proof.update(blind=blind, vision=report, visionSelection=selection)
    log(
        run,
        task,
        "observed",
        key=key,
        blind=blind,
        vision=report,
        selection=selection,
        assetHash=proof["assetHash"],
        cellsHash=proof["cellsHash"],
        support=point,
        paths=leaves,
    )
    return proof


def describe(proof):
    """Optional addition to content_trials.describe. No other draft or prompt enters Q."""
    if "vision" not in proof:
        return {}
    return dict(
        vision=dict(
            proof["vision"],
            eligible=eligible(proof),
            guide="件号从1起。partPx每行为站位与所选近景。weakAtStation 须关注遮挡，补看不能代替站位。direct 仅为实测直接接触。以state和basis为准，claim及reason仅是Q描述。eligible只表示可送复核。",
        )
    )


def eligible(proof):
    """Additional retention veto, never an acceptance or a reason to skip F."""
    report = proof.get("vision")
    if not report:
        return True
    common = set(report["controlCommon"]).intersection(report["pairCommon"])
    if not report["structured"]:
        return report["legacy"] and bool(common.intersection(report["direct"]))
    return any(
        row["state"] == "seen"
        and row["kind"] in ("outline", "round")
        and row["ids"][0] in common
        for row in report["features"]
    )
