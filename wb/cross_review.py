"""CrossReview-1. Bound instance evidence on an actual trial. Building ENU m, HFOV degrees."""

from copy import deepcopy

import numpy as np

from . import access, assembly_faces, portable, sample_review, shelf_stock, sight
from .common import Invalid, digest, fields, number, require

VERSION = "CrossReview-1"

CHOOSE = """你负责处理同一试案的视角差异。现在只选一次补测，不作验收。item 是指定副本的近景，rack 是整架观察，两者可能冲突，单料可能没有单件近景。按你认为最需要分辨的遮挡或贴合关系，从 tools 中选一个可用视角。standing 为实际取用位置，level 为同处降低视高，left/right 为左右侧测量镜头，侧测不证明通行。只交 {"tool":"视角键","reason":"想从这个位置查证的具体差异"}。无法补证可选 decline。"""
BLIND = """只观察本次实景中编号零件构成的一件实物及其相邻关系。如有图，第一张是完整实景，第二张是同机位仅保留本件可见像素的掩膜图，灰色背景的区域不属于本件。pixelBounds 为各件可见区左上与右下像素坐标，原点在左上角。parts 为编号、包围盒最小及最大XYZ、材料。坐标为建筑东、北、上，单位米。support 是承托面，visiblePx 为各件可见像素，blockersPx 为遮挡。辨认其轮廓、侧缘、与承托面及相邻物体的关系。不得把邻物归给本件。不可见的部位应说明不确定。只交 {"observed":"实际看到的形态与最像的物件","unknown":"无法确认的事项"}。"""
REVISE = """你是辅区摆放负责人。根据主区回签、Q 的同件实测和 F 意见决定是否修改一次。若物件本身不符或修改摆放无益，交 {"reject":"原因"}。若摆放引起误认或遮挡，允许改变交接柜的同层净间距、向后退距、横向靠位。分别为米、米和 -1 至 1 的比例，正值靠右，0 居中。单列净间距为0。limits 是每层可用区间。保持各层件数和支承不变，不允许重做原物或换柜。只交 {"edits":[[层号,同层净间距米,向后退距米,横向靠位]],"reason":"如何改善实际遮挡、独立轮廓或取用"}。必须包含取用层，允许同时调整其他层。禁止只改理由或无效参数。"""


def log(run, task, stage, **data):
    run.log("cross_" + stage, task=task.id, version=VERSION, **data)


def bounds(boxes, paths):
    return [
        fn(boxes[p][k] for p in paths) for k, fn in enumerate([min] * 3 + [max] * 3)
    ]


def measured(boxes, paths, shelf, peers, front, *, support=None):
    """Distances are between actual AABBs. No interpretation of purpose."""
    b = bounds(boxes, paths)
    s = boxes[shelf]
    base = boxes[support or shelf]
    axis = 0 if front in ("south", "north") else 1
    depth = 1 - axis
    require(
        abs(b[2] - base[5]) < 3e-5
        and all(
            base[i] - 3e-5 <= b[i] and b[i + 3] <= base[i + 3] + 3e-5 for i in (0, 1)
        ),
        "取用副本未贴合直接承托面",
    )
    gaps = []
    for other in peers:
        if set(other) == set(paths):
            continue
        a = bounds(boxes, other)
        gaps.append(round(max(b[axis] - a[axis + 3], a[axis] - b[axis + 3]), 6))
    low = front in ("south", "west")
    return dict(
        boxM=b,
        supportM=base,
        contactDeltaM=round(b[2] - base[5], 6),
        sideGapsM=[round(b[axis] - s[axis], 6), round(s[axis + 3] - b[axis + 3], 6)],
        nearestPeerM=min(gaps, default=None),
        frontInsetM=round(
            b[depth] - s[depth] if low else s[depth + 3] - b[depth + 3], 6
        ),
    )


def poses(leg, b, boxes):
    if leg["status"] != "reached":
        return {}
    aim = [(b[k] + b[k + 3]) / 2 for k in range(3)]
    x, y = leg["standingM"]
    z = max(0.35, min(1.6, aim[2] + 0.10))
    options = {}
    for name, shift, height in (
        ("standing", 0, 1.62),
        ("level", 0, z),
        ("left", -0.42, z),
        ("right", 0.42, z),
    ):
        dx, dy = assembly_faces.turn(portable.WALL[leg["front"]], shift, 0)
        eye = [x + dx, y + dy, height]
        if not any(
            all(a[i] < eye[i] < a[i + 3] for i in range(3)) for a in boxes.values()
        ):
            options[name] = [eye, aim, 68]
    return options


def raster(built, shelf, paths, pose):
    group = shelf.rpartition("/")[0]
    pieces = sight.partition(*built[:3], group, individual=True)
    ids = {meta["id"]: i for i, (meta, _, _) in enumerate(pieces, 1)}
    require(
        all(
            p in ids and p.rpartition("/")[0] == paths[0].rpartition("/")[0]
            for p in paths
        )
        and shelf in ids
        and all(p.startswith(group + "/") for p in paths),
        "补测路径未绑定取用柜同一实例",
    )
    eye, aim, fov = pose
    rgb, mask = sight.raster(pieces, eye, aim, sight.WIDTH, fov)
    _, isolated = sight.raster(
        [pieces[ids[p] - 1] for p in paths], eye, aim, sight.WIDTH, fov
    )
    total = np.bincount(mask.ravel(), minlength=len(pieces) + 1)
    covered = np.bincount(mask[isolated > 0], minlength=len(pieces) + 1)
    blocks = sorted(
        ((int(covered[i]), p) for p, i in ids.items() if p not in paths and covered[i]),
        reverse=True,
    )
    visible = np.isin(mask, [ids[p] for p in paths])
    cols = np.flatnonzero(visible.any(axis=0))
    rects = []
    for path in paths:
        y, x = np.nonzero(mask == ids[path])
        rects.append(
            [int(x.min()), int(y.min()), int(x.max()), int(y.max())] if x.size else []
        )
    return (
        dict(
            visiblePx=[int(total[ids[p]]) for p in paths],
            supportPx=int(total[ids[shelf]]),
            pixelBounds=rects,
            projectedPx=int(np.count_nonzero(isolated)),
            blockersPx=blocks[:4],
            silhouetteWidthPx=int(cols[-1] - cols[0] + 1) if len(cols) else 0,
        ),
        rgb,
        visible,
    )


def targets(kit, pickup, selected, stock):
    if kit:
        peers = [
            paths
            for _, item, paths in portable.addresses(kit)
            if item["support"] == pickup
        ]
    else:
        group = pickup.rpartition("/")[0]
        row = next(
            r
            for r in stock[group]["rows"]
            if group + "/shelf" + str(r["shelf"]) == pickup
        )
        n = row["layers"]
        peers = [selected[i : i + n] for i in range(0, len(selected), n)]
    require(
        peers and [p for column in peers for p in column] == selected,
        "取用实例与实测目录不符",
    )
    # Each stack is built bottom up. Only its exposed top is the pickup.
    if not kit:
        peers = [column[-1:] for column in peers]
    return peers[0], peers


def reference(run, task, built, transfer, stations, *, stage="reference"):
    """Inspect the bound main-room part, independently of the landing forecast."""
    path = transfer["reference"]
    stand = stations.get(path.rpartition("/")[0])
    if not stand:
        return dict(unavailable="主区参照无独立站位")
    box = transfer["referenceBoxM"]
    aim = [(box[i] + box[i + 3]) / 2 for i in range(3)]

    def probe(height):
        pose = [[*stand, height], aim, 78]
        return (*raster(built, path, [path], pose), pose)

    stats, rgb, mask, pose = probe(aim[2] + 0.08)
    if stats["visiblePx"][0] <= 12:
        stats, rgb, mask, pose = probe(1.62)
    stats.pop("supportPx")
    record = dict(
        assetHash=built[1].id, path=path, cameraMdeg=pose, imageCount=0, **stats
    )
    if stats["visiblePx"][0] > 12:
        isolated = np.full_like(rgb, 128)
        isolated[mask] = rgb[mask]
        frames = dict(context=sight.png(rgb), mask=sight.png(isolated))
        if hasattr(run, "capture"):
            run.capture(f"cross-{task.id}-{stage}", frames)
        images = list(frames.values()) if getattr(run.model, "vision", False) else None
        record.update(
            frameHash=digest(frames["context"]),
            maskHash=digest(frames["mask"]),
            imageCount=len(images or []),
        )
        color = built[0].cells[built[0].index.paths.index(path)][2]
        info = dict(
            parts=[[1, *box, color]],
            visiblePx=stats["visiblePx"],
            pixelBounds=stats["pixelBounds"],
            blockersPx=[n for n, _ in stats["blockersPx"]],
        )
        record["blind"] = sample_review.read_blind(
            run, task, BLIND, info, images, "reference"
        )
    log(run, task, "reference", **record)
    return record


def inspection(
    run, task, built, stock, kit, selected, facts, prior=None, *, stage="initial"
):
    route = facts["route"]
    asset = built[1].id
    require(
        facts.get("candidate", asset) == route.get("assetHash") == asset,
        "视角与取用路线所属试案不一致",
    )
    leg = route["collect"]
    if leg["status"] != "reached":
        return dict(unavailable="未到达取用面")
    pickup = leg["surface"]
    paths, peers = targets(kit, pickup, selected, stock)
    boxes = access.geometry(*built[:2])
    support = pickup
    if not kit and paths[0] != selected[0]:
        support = selected[selected.index(paths[0]) - 1]
    dims = measured(boxes, paths, pickup, peers, leg["front"], support=support)
    opts = poses(leg, dims["boxM"], boxes)
    binding = dict(
        assetHash=built[1].id,
        shelf=pickup,
        support=support,
        paths=paths,
        measurements=dims,
    )
    if prior:
        prev = prior["inspection"]
        require(
            paths == prev["paths"] and pickup == prev["shelf"], "改案不得换取用实例"
        )
        tool = prev["tool"]
        pose = prev["cameraMdeg"]
        require(tool in opts and opts[tool][0] == pose[0], "原测量机位已失效")
    else:
        context = dict(
            **binding,
            tools=list(opts),
            rack=facts["new"]["blind"],
            item=facts["pairedSamples"].get("aux", {}).get("blind"),
        )
        answer = run.ask("Q", "assess", CHOOSE, context)
        log(run, task, "select", request=context, reply=answer)
        fields(answer, "tool reason")
        tool = answer["tool"]
        require(
            isinstance(answer["reason"], str)
            and answer["reason"].strip()
            and isinstance(tool, str)
            and (tool == "decline" or tool in opts),
            "无有效补测选择",
        )
        if tool == "decline":
            return dict(binding, unavailable=answer["reason"][:240])
        pose = opts[tool]
    stats, rgb, mask = raster(built, pickup, paths, pose)
    frame = sight.png(rgb)
    only = np.full_like(rgb, 128)
    only[mask] = rgb[mask]
    masked = sight.png(only)
    result = dict(
        binding,
        tool=tool,
        cameraMdeg=pose,
        frameHash=digest(frame),
        maskHash=digest(masked),
        **stats,
    )
    if prior:
        old = prior["built"]
        require(prev["assetHash"] == old[1].id != built[1].id, "未发生实建差异")
        _, a, old_mask = raster(old, pickup, paths, pose)
        require(digest(sight.png(a)) == prev["frameHash"], "原视角证据已改变")
        changed = (a != rgb).any(axis=2)
        result.update(
            previousHash=old[1].id,
            changedPx=int(changed.sum()),
            targetChangedPx=int((changed & (mask | old_mask)).sum()),
        )
        log(run, task, "delta", **result)
        require(result["targetChangedPx"] > 0, "同一实物在原机位没有像素变化，停止复问")
    if hasattr(run, "capture"):
        run.capture(
            f"cross-{task.id}-" + ("revised" if prior else stage),
            {tool: frame, "mask": masked},
        )
    colors = {p: row[2] for p, row in zip(built[0].index.paths, built[0].cells)}
    info = dict(
        parts=[[i, *boxes[p], colors[p]] for i, p in enumerate(paths, 1)],
        support=boxes[support],
        visiblePx=stats["visiblePx"],
        pixelBounds=stats["pixelBounds"],
        measurements=dims,
        blockersPx=[n for n, _ in stats["blockersPx"]],
    )
    images = [frame, masked] if getattr(run.model, "vision", False) else None
    if mask.any():
        result["blind"] = sample_review.read_blind(
            run, task, BLIND, info, images, "cross"
        )
    result["imageCount"] = len(images) if images and mask.any() else 0
    log(run, task, "observed", anonymous=info, **result)
    return result


def layout_rows(stock, group):
    rows = []
    for row in stock[group]["rows"]:
        layout = row.get("layout", {})
        rows.append(
            dict(
                shelf=row["shelf"],
                sizeM=row["sizeM"],
                across=row["across"],
                layers=row["layers"],
                gapM=layout.get("gapM", 0.04 if row["across"] > 1 else 0),
                insetM=layout.get("insetM", 0),
                offset=row["offset"],
                limits=shelf_stock.ranges(row),
            )
        )
    return rows


def apply(stock, group, take, reply):
    fields(reply, "edits reason")
    edits = reply["edits"]
    require(
        isinstance(reply["reason"], str)
        and 0 < len(reply["reason"].strip()) <= 500
        and isinstance(edits, list)
        and 1 <= len(edits) <= 4,
        "需一至四项层位改案和实际依据",
    )
    result = deepcopy(stock)
    rows = {row["shelf"]: row for row in result[group]["rows"]}
    touched = set()
    for edit in edits:
        require(
            isinstance(edit, list)
            and len(edit) == 4
            and type(edit[0]) is int
            and edit[0] in rows
            and edit[0] not in touched,
            "层位变更只能指定已装载且未重复的层",
        )
        k, gap, inset, offset = edit
        row = rows[k]
        bounds = shelf_stock.ranges(row)
        require(
            all(
                number(v, *bounds[key])
                for key, v in zip(("gapM", "insetM", "offset"), (gap, inset, offset))
            ),
            "层位改量不在实测范围",
        )
        row.update(
            offset=offset,
            layout=dict(version=shelf_stock.LAYOUT, gapM=gap, insetM=inset),
        )
        touched.add(k)
    require(take in touched, "必须调整原取用层")
    old = next(row for row in stock[group]["rows"] if row["shelf"] == take)
    before = shelf_stock.cells([old])[0]
    after = shelf_stock.cells([rows[take]])[0]
    require(
        max(abs(a - b) for a, b in zip(before[1:3], after[1:3])) > 3e-5,
        "取用实例实际位置未变，停止复问",
    )
    return result


def revise(run, task, stock, order, facts, verdict, text, direction=None):
    probe = facts["instanceView"]
    group = probe["shelf"].rpartition("/")[0]
    require(group == order["bays"][0]["path"], "不可更换交接柜")
    data = dict(
        intent=text,
        plan=facts["binding"],
        candidate=facts["candidate"],
        take=order["take"],
        direction=direction,
        rows=layout_rows(stock, group),
        instanceView=probe,
        rack=facts["new"]["blind"],
        item=facts["pairedSamples"].get("aux", {}).get("blind"),
        roomCheck=facts["roomCheck"],
        agreement=facts["agreement"],
        verdict=verdict,
    )
    if "portableSource" in facts:
        data.update(portableSource=facts["portableSource"], features=facts["features"])
    reply = run.ask("E", "propose", REVISE, data, task)
    log(run, task, "proposal", request=data, reply=reply)
    if isinstance(reply, dict) and set(reply) == {"reject"}:
        return None
    revised = apply(stock, group, order["take"], reply)
    info = dict(
        previous=facts["candidate"],
        group=group,
        before=data["rows"],
        after=layout_rows(revised, group),
        reason=reply["reason"],
    )
    log(run, task, "layout", **info)
    return revised, info


REWORK = """你是主区样件负责人，收到同一试案各视角、回签及否决。只允许一次实改。物件已成立但整架遮挡或贴合引起误读时交 {"tool":"layout","reason":"交给辅区调整的具体歧义"}。若样件自身有可改的轮廓问题，交 {"tool":"shape","edits":[[部件号,u,v,面内第一边米,面内第二边米]],"reason":"需修正的实物与依据"}。沿原挂接面调整相对位置及面内尺寸，u、v 取 -1 至 1，0居中，正负1对齐父件两端，方向按 axes。保持法向厚度与整件外包尺寸，子件随动。仅可改 faces 所列的子件，根件不可动。coaxial 为 true 才要求居中同轴，即父件为圆柱。方体父件上的圆柱可沿该面移动。不增删任何件。无法解决或不应修改交 {"tool":"stop","reason":"原因"}。不得只改名称。"""


def faces(model):
    options = []
    for i, row in enumerate(model["parts"], 1):
        if not row[1]:
            continue
        parent = model["parts"][row[1] - 1]
        _, _, a, b = assembly_faces.AXES[row[7]]
        options.append(
            dict(
                id=i,
                face=row[7],
                axes="XYZ"[a] + "XYZ"[b],
                parent=row[1],
                parentM=[parent[j + 4] for j in (a, b)],
                sizeM=[row[j + 4] for j in (a, b)],
                coaxial=row[1] in model["roundParts"],
            )
        )
    return options


def reshape(model, edits):
    """Edit only tangent coordinates in the original topology and occupied envelope."""
    parts = deepcopy(model["parts"])
    require(
        isinstance(edits, list) and 1 <= len(edits) < len(parts), "需要明确改动的子件"
    )
    chosen = {}
    for edit in edits:
        require(
            isinstance(edit, list)
            and len(edit) == 5
            and type(edit[0]) is int
            and 1 < edit[0] <= len(parts)
            and edit[0] not in chosen
            and all(number(x, -1, 1) for x in edit[1:3])
            and all(number(x, 0.012, 1.7) for x in edit[3:]),
            "面内改案需部件号、靠位和面内尺寸",
        )
        chosen[edit[0]] = edit[1:]
    for i, row in enumerate(parts, 1):
        if not row[1]:
            continue
        parent = parts[row[1] - 1]
        original = model["parts"][row[1] - 1]
        axis, sign, a, b = assembly_faces.AXES[row[7]]
        pos = [2, 3, 8]
        if i in chosen:
            u, v, w, d = chosen[i]
            row[a + 4], row[b + 4] = w, d
            center, _ = assembly_faces.resolve(
                dict(center=[parent[k] for k in pos], size=parent[4:7]),
                row[7],
                [u, v],
                row[4:7],
                model["sizeM"],
                None,
            )
            row[2], row[3], row[8] = center
        elif parent != original:
            for j in (a, b):
                k = pos[j]
                row[k] = round(row[k] + parent[k] - original[k], 6)
            row[pos[axis]] = (
                parent[pos[axis]] + sign * (parent[axis + 4] + row[axis + 4]) / 2
            )
    adjusted = portable.package(
        parts, model["sourcePaths"], model["placements"], model["roundParts"]
    )
    require(adjusted["sizeM"] == model["sizeM"], "改动越出已协商的外包尺寸")
    require(
        any(
            abs(p[j] - q[j]) > 3e-5
            for p, q in zip(adjusted["parts"], model["parts"])
            for j in (2, 3, 4, 5, 6, 8)
        ),
        "实物轮廓没有有效变更",
    )
    return adjusted


def direction(run, task, model, facts, verdict, text):
    data = dict(
        intent=text,
        plan=facts["binding"],
        candidate=facts["candidate"],
        instanceView=facts["instanceView"],
        rack=facts["new"]["blind"],
        observations={k: v["blind"] for k, v in facts["pairedSamples"].items()},
        roomCheck=facts["roomCheck"],
        agreement=facts["agreement"],
        verdict=verdict,
        parts=model["parts"],
        roundParts=model["roundParts"],
        faces=faces(model),
    )
    reply = run.ask("E", "propose", REWORK, data, task)
    log(run, task, "direction", request=data, reply=reply)
    fields(
        reply,
        "tool reason edits"
        if isinstance(reply, dict) and reply.get("tool") == "shape"
        else "tool reason",
    )
    require(
        reply["tool"] in ("layout", "shape", "stop")
        and isinstance(reply["reason"], str)
        and 0 < len(reply["reason"].strip()) <= 500,
        "改案必须指定责任范围和依据",
    )
    return reply


def preflight(run, task, model, subject):
    """One invalid operation may be corrected before any construction or re-evaluation."""
    try:
        return reshape(model, subject["edits"]), subject
    except Invalid as exc:
        run.check()
        request = dict(
            proposal=subject,
            measurement=str(exc)[:240],
            editable=faces(model),
            parts=model["parts"],
            sizeM=model["sizeM"],
            roundParts=model["roundParts"],
        )
        reply = run.ask(
            "E",
            "propose",
            REWORK
            + " 预检未建造。只允许按 editable 内的 id 校正本次 shape 或 stop，不能改第1件根件，不能切换为 layout。",
            request,
            task,
        )
        log(run, task, "preflight", request=request, reply=reply)
        if isinstance(reply, dict) and reply.get("tool") == "stop":
            return None, reply
        fields(reply, "tool edits reason")
        require(
            reply["tool"] == "shape"
            and isinstance(reply["reason"], str)
            and 0 < len(reply["reason"].strip()) <= 500
            and reply["edits"] != subject["edits"],
            "一次校正必须提供有效子件改量",
        )
        return reshape(model, reply["edits"]), reply
