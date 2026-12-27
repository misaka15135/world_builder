"""VisionLeaf-1. Verify a caller-selected WIR-C2 leaf on existing Sight-1 frames.

Building ENU m, HFOV degrees. Integer image xy from the top left, right and down.
"""

from . import access, content_evidence, vision_content, vision_points, vision_presence
from .common import canonical, digest
from .model import InvalidModelReply

VERSION = "VisionLeaf-1"
READ = """按原图序逐图独立核对同一匿名实体。只报可辨的形态和遮挡疑点，不用数量猜器具、用途或内容物。point 是实体内参考点，top 是最高水平面参考点，xy 为左上原点向右向下的整数像素。projectedPx 为单件画内像素，coveredPx 为其中被其他实体挡住的像素，outside 为画框几何检查，null 表示未测。几何有像素不等于你能辨认。
交 {"views":[{"view":1,"state":"seen","xy":[x,y],"reason":"实际形态或未辨清原因"}]}。每张图一行，图号从1起。seen 必须指到本件可见处；整件出画 outside、画内全遮 occluded、无法确认 unclear 时 xy 填 null。不能凭零像素判断缺物。若还判断该件最高水平面无直接接触件，可在该行另交 emptyXY 指明可见上表面点。不可借其他视角作证。"""


def check(row, measure, mask, top, touch):
    """A Q observation is independent of the geometric checks and other views."""
    result = dict(state="unclear", directContact="unknown")
    if not row:
        return dict(result, basis="缺少唯一回执")
    claim, xy, reason = (row.get(k) for k in ("state", "xy", "reason"))
    if not isinstance(reason, str) or not 0 < len(reason.strip()) <= 240:
        return dict(result, basis="观察依据无效")
    result.update(reason=reason, claim=claim if isinstance(claim, str) else None)
    if claim == "seen":
        hit = vision_points.locate(mask, xy)
        result.update(hit)
        if hit.get("hit") != 0:
            return dict(result, basis="点位未命中所选叶件")
        result.update(state="seen", basis="该图命中本件，形态仍由 Q 判断")
        if "emptyXY" in row:
            point = row["emptyXY"]
            if vision_points.valid_point(point, mask):
                result["emptyXY"] = point
                if top[point[1], point[0]] and touch == []:
                    return dict(
                        result,
                        directContact="missing",
                        contactBasis="仅该顶面无实测直接接触件",
                    )
            result["contactBasis"] = "上表面未命中或存在接触，不能断言缺物"
        return result
    if xy is None and not measure["leafPx"]:
        projected = measure["projectedPx"]
        if claim == "outside" and not projected and measure["outside"] is True:
            return dict(result, state=claim, basis="单件无投影且整件在画框外")
        if claim == "occluded" and projected and projected == measure["coveredPx"]:
            return dict(result, state=claim, basis="画内投影全部被其他实体遮住")
    return dict(result, basis="未辨清或本图证据不支持该判断")


def read(
    run, built, path, views, frames, *, asset_hash, authorized=False, framing=None
):
    """One optional anonymous call. Never choose, replace or add a camera."""
    pending = dict(
        version=VERSION, path=path, assetHash=asset_hash, status="unverified"
    )
    if (
        authorized is not True
        or not getattr(getattr(run, "model", None), "vision", False)
        or getattr(run, "approved_changes", None)
        or getattr(run, "edit_target", None)
    ):
        return dict(pending, reason="未授权匿名图像复核")
    if (
        not views
        or len(views) > 3
        or not frames
        or any(not frames.get(k) or not v.get("cameraMdeg") for k, v in views.items())
    ):
        return dict(pending, reason="缺少原始图或对应机位")
    c, asset = built[:2]
    if not asset_hash or asset.id != asset_hash or path not in c.index.paths:
        return dict(pending, reason="来源稿或叶路径不符")
    fingerprint = digest(canonical(c.cells))
    shots = {k: v["cameraMdeg"] for k, v in views.items()}
    samples = {}
    fresh, _, masks = content_evidence.project(built, path, shots, [], samples=samples)
    for key, row in fresh.items():
        if (
            row["hash"] != digest(frames[key])
            or views[key].get("imageHash", row["hash"]) != row["hash"]
            or views[key].get("leafPx", row["supportPx"]) != row["supportPx"]
        ):
            return dict(pending, reason="图像与实测机位或当稿不符")
    touch = content_evidence.contacts(access.geometry(c, asset), path)
    tops, measured, anonymous = {}, {}, []
    for key, pose in shots.items():
        mask, sample = masks[key], samples[key]
        top = tops[key] = vision_presence.top_mask(mask, path, sample, pose)
        leaf = sample[3][path]
        projected, covered, edge = vision_presence.projection(
            mask, 0, leaf, sample, pose
        )
        outside = None
        if not projected and framing is not None:
            outside = path in framing([leaf], pose)["outside"]
        data = dict(
            point=vision_content.anchor(mask, 0),
            top=vision_content.anchor(top, True),
            projectedPx=projected,
            coveredPx=covered,
            outside=outside,
        )
        anonymous.append(data)
        measured[key] = dict(
            **data,
            leafPx=fresh[key]["supportPx"],
            upperPx=int(top.sum()),
            edge=edge,
            imageHash=fresh[key]["hash"],
            cameraMdeg=pose,
        )
    record = dict(
        pending, cellsHash=fingerprint, order=list(shots), views=measured, touch=touch
    )
    try:
        reply = run.ask(
            "Q",
            "assess",
            READ,
            dict(views=anonymous),
            images=[frames[k] for k in shots],
            retry=False,
        )
    except InvalidModelReply:
        return dict(record, reason="匿名图像回执无效")
    if asset.id != asset_hash or digest(canonical(c.cells)) != fingerprint:
        return dict(pending, reason="复核期间实物已变化")
    rows = reply.get("views") if isinstance(reply, dict) else None
    if not isinstance(rows, list):
        return dict(record, reason="缺少逐图回执")
    for index, key in enumerate(shots, 1):
        answers = [
            r
            for r in rows
            if isinstance(r, dict) and type(r.get("view")) is int and r["view"] == index
        ]
        row = answers[0] if len(answers) == 1 else None
        measured[key]["observation"] = check(
            row, measured[key], masks[key], tops[key], touch
        )
    if len(rows) == len(shots) and all(
        v["observation"]["state"] != "unclear" for v in measured.values()
    ):
        record["status"] = "read"
    return record
