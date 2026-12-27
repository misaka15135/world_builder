"""AssetCompare-1. Metric, isolated projections. Never proof of visibility in situ."""

import numpy as np

from .assetlib_observe import _host, _outline
from .common import AXES, UNITS, canonical, digest, number, require
from .projection import raster, shade
from .scene import matrix, points, table, trs, world
from .urban.observer import png

VERSION = "AssetCompare-1"
MENU = (
    "同尺隔离对照。target 原稿实例，可选 path 为 leaves 叶路径。view 填 front、side、top 或 iso。"
    "填 candidate 为已 inspect 编号及 yaw_rad 世界朝向。可选 span_m 为两图共用水平宽度，不允许裁掉主体。不能证明实景可见。"
)
VIEWS = dict(front=[0, -1, 0], side=[1, 0, 0], top=[0, 0, 1], iso=[1.3, -2.2, 1.3])
WIDTH = 800


def _subject(tri, colors, facts):
    require(0 < len(tri) <= 1500000, "主体超出观察三角面预算")
    low, high = tri.min((0, 1)), tri.max((0, 1))
    anchor = (low + high) / 2
    anchor[2] = low[2]
    facts.update(
        triangles=len(tri),
        boundsM=[low.tolist(), high.tolist()],
        sizeM=(high - low).tolist(),
        bottomCenterM=anchor.tolist(),
    )
    return tri - anchor, shade(tri, colors), facts


def _scene(value, target, path):
    require(
        isinstance(target, str) and (path is None or isinstance(path, str)),
        "需有效 target 和完整叶路径",
    )
    obj, mesh, tree = _host(value, target)
    first, count = 0, len(mesh["indices"])
    if path is not None:
        require(path in tree["spans"], "path 需为原稿目标的完整叶路径")
        first, count = tree["spans"][path]
    pose = world(value.data)[target]
    faces = np.reshape(mesh["indices"][first : first + count], (-1, 3))
    xyz = points(pose, np.reshape(mesh["positions"], (-1, 3)))
    colors = np.empty((len(faces), 3))
    mats = table(value.data["materials"])
    overrides = obj["geometry"].get("partColors", {})
    for part in mesh["parts"]:
        start = part["first"]
        a, b = max(first, start), min(first + count, start + part["count"])
        if b <= a:
            continue
        mat = mats[overrides.get(str(start), obj["materialSlots"][part["slot"]])]
        colors[(a - first) // 3 : (b - first) // 3] = mat["baseColor"][:3]
    ext = obj["geometry"].get("external")
    facts = dict(
        scene=digest(canonical(value.data)),
        target=target,
        path=path,
        meshId=obj["assetRef"],
        indexSpan=[first, count],
        worldMatrix=pose.flatten("F").tolist(),
        yawRad=float(np.arctan2(pose[1, 0], pose[0, 0]))
        if np.linalg.norm(pose[:2, 0]) > 1e-10
        else None,
    )
    if ext:
        row = ext["revision"]
        facts.update(
            sourceRef=ext["sourceRef"],
            instance=row["instance"],
            revision=row["version"],
            track=row["track"],
        )
    return _subject(xyz[faces], colors, facts)


def _original(reader, key, yaw):
    require(
        isinstance(key, str) and key in reader.viewed,
        "candidate 需要已 inspect 的有效编号",
    )
    require(number(yaw), "yaw_rad 需要世界弧度")
    ref = reader.results[key]
    model = reader.catalog.candidate(ref)
    sha = digest(canonical(model.doc))
    require(sha == reader.viewed[key]["gltfSHA256"], "候选实物已变，请重新查看")
    pose = matrix(trs([0, 0, 0], yaw))
    tri, base = [], []
    for xyz, faces, _, _, slot in model.parts:
        tri.append(points(pose, xyz)[faces])
        color = model.facts["materials"][slot]["baseColorFactor"][:3]
        base.append(np.broadcast_to(color, (len(faces), 3)))
    return _subject(
        np.vstack(tri),
        np.vstack(base),
        dict(
            sourceRef=ref,
            recordSHA256=reader.bindings[key],
            gltfSHA256=sha,
            yawRad=yaw,
            scene=None,
            target=None,
            path=None,
        ),
    )


def _project(subjects, view, span):
    eye = np.asarray(VIEWS[view], float)
    eye /= np.linalg.norm(eye)
    right = np.cross([0, 1, 0] if view == "top" else [0, 0, 1], eye)
    right /= np.linalg.norm(right)
    basis = np.stack([right, np.cross(eye, right)], axis=1)
    projected = [tri.reshape(-1, 3) @ basis for tri, _, _ in subjects]
    low = np.min([p.min(0) for p in projected], 0)
    high = np.max([p.max(0) for p in projected], 0)
    # Keep the bottom anchor at a fixed pixel even if the alternative changes size.
    vertical = {"top": 0.0, "iso": 0.1, "front": 0.24, "side": 0.24}[view]
    minimum = float(
        max(
            -low[0] / 0.45,
            high[0] / 0.45,
            -low[1] / (0.27 - vertical),
            high[1] / (0.27 + vertical),
        )
    )
    if span is None:
        span = minimum
    require(
        number(span, minimum - 1e-10) and span > 0,
        f"span_m 须至少 {minimum:.9f} m，或省略以共同取景",
    )
    center = basis[:, 1] * (vertical * span)
    frames = []
    for tri, colors, facts in subjects:
        rgb, ids = raster(
            [(None, tri, colors)], center + eye, center, width=WIDTH, span=span
        )
        frame = png(rgb)
        mask = ids == 1
        outline = _outline(mask)
        dimensions = None
        if outline:
            x0, y0, x1, y1 = outline["boundsPx"]
            dimensions = [x1 - x0 + 1, y1 - y0 + 1]
        facts.update(
            outline=outline,
            pixels=int(mask.sum()),
            subjectSizePx=dimensions,
            frameFraction=float(mask.mean()),
            pngSHA256=digest(frame),
        )
        frames.append(frame)
    return dict(
        view=view,
        directionToEye=eye.tolist(),
        imageSizePx=[WIDTH, len(ids)],
        centerFromAnchorM=center.tolist(),
        spanM=span,
        pixelsPerM=WIDTH / span,
    ), frames


def compare(reader, params, *, trial=None):
    """Pair an existing path with an inspected original or a verified placed revision."""
    required = {"target", "view"}
    fields = required if trial else required | {"candidate", "yaw_rad"}
    require(
        fields <= params.keys() <= fields | {"path", "span_m"},
        "试稿对照仅填 target、view 及可选 path、span_m"
        if trial
        else "原件对照需 target、view、candidate、yaw_rad 及可选 path、span_m",
    )
    view = params["view"]
    require(
        isinstance(view, str) and view in VIEWS, "view 需要 front、side、top 或 iso"
    )
    left = _scene(reader.value, params["target"], params.get("path"))
    if trial:
        value, report = trial
        right = _scene(value, report["objectId"], None)
        require(
            report["sourceScene"] == reader.base
            and all(
                right[2].get(k) == report[k]
                for k in ("scene", "meshId", "instance", "revision")
            ),
            "试放与实物绑定不符",
        )
        row, _, _ = reader.catalog.resolve(report["instance"])
        require(
            row["version"] == report["revision"]
            and row["ref"] == right[2]["sourceRef"],
            "试放版本或来源不符，需重测",
        )
    else:
        right = _original(reader, params["candidate"], params["yaw_rad"])
    camera, frames = _project((left, right), view, params.get("span_m"))
    pair = dict(
        version=VERSION,
        units=UNITS,
        axes=AXES,
        camera=camera,
        existing=left[2],
        alternative=right[2],
        deltaSizeM=(np.subtract(right[2]["sizeM"], left[2]["sizeM"])).tolist(),
        limits="按世界包络底心对齐，原件只旋转未入场。隔离正投影，背面剔除，仅基础色，不采样贴图。像素不证明实景可见、文字、功能或支承。实景请另查 scene_view。",
        detail="两图仅比较外形和尺度。主体过小或细节不清须保留未知，可自选 look、look_current 或 scene_view 补看，保留本次基准。",
    )
    pair.update(pairId=digest(canonical(pair)), status="unconfirmed", observations=None)
    if reader.vision and all(side[2]["pixels"] for side in (left, right)):
        notes = reader.vision([view, view], frames)
        require(
            isinstance(notes, list)
            and len(notes) == 2
            and all(
                isinstance(s, str) and 0 < len(s.strip()) <= 240 and s.isprintable()
                for s in notes
            ),
            "Q 需要按图返回两条单行观察",
        )
        pair.update(status="observed", observations=list(notes))
    reader.refresh()
    require(
        digest(canonical(reader.value.data)) == left[2]["scene"] == reader.base,
        "对照时基础场景已变",
    )
    if trial:
        require(
            digest(canonical(value.data)) == right[2]["scene"]
            and reader.catalog.live_records([row["ref"]]),
            "对照时试稿或来源已变",
        )
    else:
        require(
            reader.results.get(params["candidate"]) == right[2]["sourceRef"],
            "对照时原件已失效",
        )
    return pair
