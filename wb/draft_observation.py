"""DraftObservation-1. Frozen cameras in building ENU metres, HFOV degrees."""

from dataclasses import dataclass

import numpy as np

from . import sight
from .common import digest, require
from .model import InvalidModelReply

VERSION = "DraftObservation-1"
SELECT = """你是装配设计者。依据用户原话及当前实物状态，选择最有助于你修改形态的1至2个镜头，交 {"views":["镜头名"],"reason":"准备核实的形态差异"}。从 cameras 中选，front 正面，oblique 斜侧，station 已到达使用站位，doorway 房间门口。仅明确要求时才以门口可见为目标。可用空数组放弃观察。"""
DESCRIBE = """独立查看这一张图片。仅根据画面说明最像什么、可见结构和相对位置，辨不清就写未知。给出最多三处辨识特征的中心点，坐标为图像左上原点，向右、向下各归一为0至1000的整数。看不到图或无法定位就留空。交 {"observed":"实物形态，限120字","unknown":"不确定处，限80字","points":[[x,y,"该处外观"]]}。"""
DIAGNOSE = """你是装配设计者。你没有直接收到图片。阅读所选机位逐件投影及可用的匿名代察。parts 每行是件号、可见像素、左上和右下像素边界。hits 为描述点实际命中的件号，0为背景或其他物。描述和点位均可能有误，不能代替实测。对照原话和独立盲辨，指出一个可见差异及对应实物，决定下一次怎么改出足以辨别的结构。交 {"view":"本次所选镜头之一","ids":[该镜头看见的源稿件号],"difference":"形态差距或无法判断的原因","plan":"基于有效主体的具体操作或停止理由"}。无件可见则 ids 为空。"""


@dataclass
class Frame:
    camera: tuple
    rgb: np.ndarray
    ids: np.ndarray
    count: int

    def measurements(self):
        rows = []
        for i in range(1, self.count + 1):
            y, x = np.where(self.ids == i)
            rect = (
                [int(n) for n in (x.min(), y.min(), x.max(), y.max())]
                if x.size
                else None
            )
            rows.append([i, int(x.size), rect])
        return rows


def render(built, path, cameras):
    c, asset, slots = built[:3]
    pieces = sight.partition(c, asset, slots, path, individual=True)
    numbers = {c.index.paths[i]: n for n, i in enumerate(c.index.members(path), 1)}
    labels = np.array([0] + [numbers.get(p["id"], 0) for p, _, _ in pieces])
    require(set(numbers.values()) <= set(labels), "试稿逐件绑定不完整")
    result = {}
    for name, pose in cameras.items():
        rgb, ids = sight.raster(pieces, *pose[:2], sight.WIDTH, pose[2])
        result[name] = Frame(pose, rgb, labels[ids], len(numbers))
    return result


def capture(run, task, step, frames):
    images = {k: sight.png(v.rgb) for k, v in frames.items()}
    if hasattr(run, "capture"):
        run.capture(f"inspect-{task.id}-{step}", images)
    return images


def describe(run, frame, image):
    h, w = frame.ids.shape
    row = dict(
        cameraMdeg=frame.camera,
        imageHash=digest(image),
        sizePx=[w, h],
        parts=frame.measurements(),
        mode="projection",
    )
    if not getattr(run.model, "vision", False) or getattr(
        run, "approved_changes", None
    ):
        return row
    try:
        reply = run.ask("Q", "assess", DESCRIBE, dict(sizePx=[w, h]), images=[image])
    except InvalidModelReply:
        return dict(row, unavailable="代察回复无法解析")
    if not isinstance(reply, dict) or not all(
        isinstance(reply.get(k), str) and reply[k].strip()
        for k in ("observed", "unknown")
    ):
        return row
    hits = []
    points = reply.get("points")
    for p in points[:3] if isinstance(points, list) else ():
        if not (
            isinstance(p, list)
            and len(p) == 3
            and isinstance(p[2], str)
            and all(type(v) is int and 0 <= v <= 1000 for v in p[:2])
        ):
            continue
        x, y = round(p[0] * (w - 1) / 1000), round(p[1] * (h - 1) / 1000)
        hits.append(
            dict(
                xyPx=[x, y],
                id=int(frame.ids[y, x]),
                rgb=frame.rgb[y, x].tolist(),
                claim=p[2][:60],
            )
        )
    return dict(
        row,
        mode="indirect",
        observed=reply["observed"][:180],
        unknown=reply["unknown"][:120],
        hits=hits,
    )


def inspect(run, task, built, data, rejection, draft, mounts):
    """Let E choose cameras. Q never receives the user's goal or part names here."""
    detail = data["detail"]
    check = data["fieldCheck"]
    candidates = dict(
        front=detail,
        oblique=detail.get("oblique"),
        doorway=data["after"],
        station=check.get("access", {}).get("stationView"),
    )
    poses = {
        k: v["cameraMdeg"] for k, v in candidates.items() if v and "cameraMdeg" in v
    }
    args = dict(
        intent=data["intent"],
        draft=draft,
        blind=data["blind"],
        features=check.get("features"),
        rejected=rejection,
        cameras=list(poses),
    )
    return observe(
        run, task, built, data["path"], poses, args, choose(run, task, args), mounts, 1
    )


def choose(run, task, args):
    try:
        choice = run.ask("E", "propose", SELECT, args, task)
    except InvalidModelReply:
        choice = None
    views = choice.get("views") if isinstance(choice, dict) else None
    valid = (
        isinstance(views, list)
        and len(views) <= 2
        and all(isinstance(k, str) and k in args["cameras"] for k in views)
        and len(views) == len(set(views))
        and isinstance(choice.get("reason"), str)
        and 0 < len(choice["reason"].strip()) <= 400
    )
    run.log(
        "draft_view_request",
        task=task.id,
        version=VERSION,
        draft=args["draft"],
        context=args,
        choice=choice,
        valid=valid,
    )
    return choice if valid else dict(views=[], reason="镜头请求无效")


def preview(flow, task, initial, offers, site, proposal, brief, draft, state):
    """One optional, read-only preview of a valid body before E adds more parts."""
    from . import architecture, assembly

    run = flow.run
    key = brief["gap"]["id"]
    args = dict(
        intent=brief["intent"],
        draft=draft,
        criteria=brief["criteria"],
        mounts=state["mounts"],
        stage="预览有效主体，尚未正式送审。可先看真实投影决定如何补足所需部位。",
        cameras=["front", "oblique", "doorway"],
    )
    choice = choose(run, task, args)
    if not choice["views"]:
        return None
    recipe = dict(
        name=proposal["name"],
        wall=site["wall"],
        purpose=proposal["purpose"],
        parts=state["parts"],
    )
    c = assembly.design_trial(initial[0], key, offers, recipe)
    built = (c, *architecture.realize(c, flow.builder, run.active))
    path = key + "/assembly1"
    room = next(r for r in c.subdivision["level1"] if r["id"] == key)
    poses = assembly.detail_cameras(
        site, assembly.inspect_parts(c, built[1], path, site)[0]
    )
    poses["doorway"] = sight.room_camera(room)
    return observe(
        run, task, built, path, poses, args, choice, state["mounts"], "preview"
    )


def observe(run, task, built, path, poses, args, choice, mounts, stage):
    draft = args["draft"]
    chosen = choice["views"]
    # Keep near views as controls even when E declines or selects a distant view.
    cameras = {
        k: v for k, v in poses.items() if k in chosen or k in ("front", "oblique")
    }
    frames = render(built, path, cameras)
    images = capture(run, task, stage, frames)
    report = dict(
        draft=draft, views={k: describe(run, frames[k], images[k]) for k in chosen}
    )
    if chosen:
        context = dict(args, request=choice, mounts=mounts, observation=report)
        try:
            answer = run.ask("E", "propose", DIAGNOSE, context, task)
        except InvalidModelReply:
            answer = None
        view = answer.get("view") if isinstance(answer, dict) else None
        ids = answer.get("ids") if isinstance(answer, dict) else None
        visible = (
            {i for i, n, _ in report["views"][view]["parts"] if n}
            if view in chosen
            else set()
        )
        grounded = (
            view in chosen
            and isinstance(ids, list)
            and all(type(i) is int and i in visible for i in ids)
            and bool(ids) == bool(visible)
            and all(
                isinstance(answer.get(k), str) and 0 < len(answer[k].strip()) <= 400
                for k in ("difference", "plan")
            )
        )
        run.log(
            "draft_view_read",
            task=task.id,
            version=VERSION,
            draft=draft,
            stage=stage,
            assetHash=built[1].id,
            path=path,
            context=context,
            answer=answer,
            grounded=grounded,
        )
        report = dict(report, diagnosis=answer if grounded else None)
    return frames, report


def changes(before, after):
    """Count RGB differences on either target mask. IDs are local to each draft."""
    mask = np.any(before.rgb != after.rgb, axis=2) & (
        (before.ids != 0) | (after.ids != 0)
    )

    def counts(frame):
        return np.bincount(frame.ids[mask], minlength=frame.count + 1)[1:].tolist()

    return dict(
        cameraMdeg=before.camera,
        changedPx=int(mask.sum()),
        fromPartsPx=counts(before),
        toPartsPx=counts(after),
        beforeHash=digest(sight.png(before.rgb)),
        afterHash=digest(sight.png(after.rgb)),
    )


def compare(run, task, built, path, previous, old, new, *, step=2):
    current = render(built, path, {k: v.camera for k, v in previous.items()})
    capture(run, task, "trial" if step == 1 else step, current)
    result = {k: changes(before, current[k]) for k, before in previous.items()}
    run.log(
        "draft_view_comparison",
        step=step,
        task=task.id,
        version=VERSION,
        assetHash=built[1].id,
        path=path,
        fromDraft=old,
        toDraft=new,
        views=result,
    )
    return result
