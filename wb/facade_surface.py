"""FacadeSurface-1. Supplemental Sight-1 poses on the retained opaque Mesh-1, ENU m."""

import numpy as np

from . import components, sight
from .common import digest, fields, require
from .projection import raster
from .urban.observer import png

VERSION = "FacadeSurface-1"
INSPECT = """
若看完发现可见组未必是原话所指的承载面，结论前可仅交一次 {"inspect":{"quote":"用户连续原话","group":"从 candidates 选首层组完整路径","leaf":"该组内叶件相对路径","turn":"none、east 或 west","reason":"该叶件为何可能对应原话，有何不确定性"}}。可选另一组或同组另一叶。补查保留原目标与镜头，另测该叶件。无法绑定时可直接提出内容疑问。"""
REPORT = """
evidence.support 是原话对应承载面的候选，未经确认。按 support.order 加 supportPx 数组，逐项抄 [leafPx,upperPx,throughLeafPx]。groupPx 只计候选组，leafPx 只计候选叶全画面可见量，upperPx 为该叶最高水平面可见量，无水平面填 null。throughLeafPx 仅计原开口内，门外和进门补看填 null。原 throughPx 与 elsewherePx 仍抄原目标，禁止拿邻组、侧看或支撑的像素替代承载面或其上内容。不得再次补查。"""
CONTENT = """
承载关系或其上内容未证，可在 revisit 中只提一个 refer={"owner":"content","quote":"用户连续原话，有补查时沿用补查引文","question":"请内容责任方核实什么","preserve":"保留条件","test":"如何复验"}。与其他 refer 互斥。此问题不能凭可见量判定实物存在、缺失或可辨。"""


def check(option, candidates, text, facts):
    fields(option, "quote group leaf turn reason")
    group, leaf, quote = option["group"], option["leaf"], option["quote"]
    require(
        isinstance(group, str)
        and group in candidates
        and isinstance(leaf, str)
        and leaf in candidates[group]["leaves"]
        and group + "/" + leaf != facts.get("supplement", {}).get("path"),
        "补查须用首层现有组内尚未补看的叶件",
    )
    require(
        isinstance(quote, str)
        and quote.strip()
        and len(quote) <= 180
        and quote in text,
        "承载要求须引用用户连续原话",
    )
    require(option["turn"] in ("none", "east", "west"), "无效补查视向")
    require(
        candidates[group]["boundsM"][1] > facts["opening"]["yM"],
        "候选承载面须在开口内侧",
    )


def observe(pieces, path, depth, turn):
    """Count the selected leaf separately from its highest horizontal face."""
    require(turn in ("none", "east", "west"), "无效补看方向")
    cameras = sight.entry_cameras(depth)
    order = ["threshold", "passage"] + ([] if turn == "none" else [turn])
    return _observe(pieces, path, {k: cameras[k] for k in order}, sight.WIDTH)


def _observe(pieces, path, cameras, width, group=None, gates=None):
    matches = [i for i, item in enumerate(pieces) if item[0]["id"] == path]
    require(len(matches) == 1, "补看叶件不再属于所选实物")
    index = matches[0]
    meta, triangles, colors = pieces[index]
    z = triangles[:, :, 2]
    top = float(z.max())
    flat = (np.abs(z - top) < 1e-6).all(axis=1)
    # Split the same mesh for ID counting only. Preserve every other triangle.
    target = [(meta, triangles[m], colors[m]) for m in (flat, ~flat) if m.any()]
    scene = [*pieces[:index], *target, *pieces[index + 1 :]]
    if group:
        members = np.array(
            [False] + [components.within(p[0]["id"], group) for p in scene]
        )
    order = list(cameras)
    views, images = {}, {}
    for key in order:
        eye, aim, hfov = cameras[key]
        rgb, hit = raster(scene, eye, aim, width, hfov)
        _, mask = raster([pieces[index]], eye, aim, width, hfov)
        visible = (hit > index) & (hit <= index + len(target))
        require(not (visible & (mask == 0)).any(), "使用面与整件投影不一致")
        blocked = np.bincount(hit[(mask > 0) & ~visible])
        blockers = sorted(
            ((scene[i - 1][0]["id"], int(n)) for i, n in enumerate(blocked) if i and n),
            key=lambda pair: -pair[1],
        )
        picture = images["surface-" + key] = png(rgb)
        views[key] = dict(
            cameraMdeg=cameras[key],
            projectedPx=int((mask > 0).sum()),
            leafPx=int(visible.sum()),
            blockers=blockers[:3],
            upperPx=(int((hit == index + 1).sum()) if eye[2] > top else 0)
            if flat.any()
            else None,
            imageHash=digest(picture),
        )
        if group:
            views[key].update(
                widthPx=width,
                groupPx=int(members[hit].sum()),
                throughLeafPx=int((visible & gates[key]).sum()) if gates else None,
            )
    return dict(
        version=VERSION, path=path, widthPx=width, order=order, views=views
    ), images


def inspect(built, option, facts, case):
    """Count one E-nominated leaf independently of the original group observation."""
    from . import facade_visibility as visibility

    c, asset, slots = built[:3]
    require(
        facts["assetHash"] == asset.id and facts["widthPx"] == visibility.WIDTH,
        "承载面复查须使用原资产及原分辨率",
    )
    group, turn = option["group"], option["turn"]
    path = group + "/" + option["leaf"]
    local = sight.partition(c, asset, slots, group, individual=True)
    subject = [p for p in local if components.within(p[0]["id"], group)]
    leaf = [p for p in subject if p[0]["id"] == path]
    require(len(leaf) == 1, "候选承载面叶件不可用")
    # Keep individual facade blockers, replacing just the chosen furniture group.
    scene = sight.partition(
        c, asset, slots, visibility.ROOT.rstrip("/"), individual=True
    )
    pieces = []
    inserted = False
    for piece in scene:
        if not components.within(piece[0]["id"], group):
            pieces.append(piece)
        elif not inserted:
            pieces.extend(subject)
            inserted = True
    cameras = {k: facts["camerasMdeg"][k] for k in ("street", "oblique", "entrance")}
    gates = {
        k: visibility.gate_mask(facts["opening"], pose) for k, pose in cameras.items()
    }
    street, images = _observe(pieces, path, cameras, facts["widthPx"], group, gates)
    require(
        all(
            row["imageHash"] == facts["views"][key][case]["imageHash"]
            for key, row in street["views"].items()
        ),
        "候选承载面与原完工稿画面不一致",
    )
    entry = sight.entry_cameras(c.size[1])
    keys = ["threshold", "passage"] + ([] if turn == "none" else [turn])
    inside, frames = _observe(
        pieces, path, {k: entry[k] for k in keys}, sight.WIDTH, group
    )
    views = {**street["views"], **inside["views"]}
    for sample in views.values():
        sample["framing"] = visibility.framing(leaf, sample["cameraMdeg"])
    return dict(
        version=VERSION,
        path=path,
        request=option,
        case=case,
        binding="hypothesis",
        assetHash=asset.id,
        order=list(views),
        views=views,
    ), {**images, **frames}
