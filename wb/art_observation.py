"""ArtReview-6. Isolated WIR-C2 mesh, building ENU m, HFOV deg, image origin top left."""

from dataclasses import dataclass

import numpy as np

from . import access, activity_space, components, sight
from .common import digest, require

LOOK = """独立看这一幅画面。第一眼最先注意到什么？根据轮廓、遮挡或位置说明依据。不要猜题名或任务。
交 {"first":"所见","basis":"视觉依据","unknown":"未能确认之处","point":[x,y]}。
point 指向首要物内部，左上为原点，向右、向下各归一为 0 至 1000 的整数。不能定位则留空数组。"""
INFER = """只有匿名投影数据，没有图片。每行是编号、可见像素数、左上到右下的像素框、可见区平均 RGB。
根据分布推测哪个形块可能先引人注意，说明位置、重复或反差依据。不能声称看过图，不猜用途。
交 {"first":"形块推测","basis":"数据依据","unknown":"局限","id":编号}。无法判断则编号为 0。"""


def cameras(built, state):
    c, asset = built[:2]
    poses = sight.entry_cameras(c.size[1])
    for room in c.subdivision["level1"]:
        if "entrySlots" not in room:
            poses[room["id"]] = sight.room_camera(room)
    boxes = access.groups_in(access.geometry(c, asset), access.fronts(c))
    for path, stand in state["stationsM"].items():
        x, y, u, v = boxes[path]
        poses[path] = ([*stand, 1.76], [(x + u) / 2, (y + v) / 2, 1.05], 90)
    return poses


def check_stations(built, state, poses):
    """A newly reachable substitute must not hide a lost diagnostic eye point."""
    stands = {
        k: k.removeprefix("toward:")
        for k in poses
        if k.removeprefix("toward:") in state["stationsM"]
    }
    if not stands:
        return
    c, asset = built[:2]
    walk = access.entrance_walk(
        c,
        activity_space.snapshot(c, asset, None),
        access.geometry(c, asset),
        state["widthM"],
    )
    for k, path in stands.items():
        xy = state["stationsM"][path]
        require(
            poses[k][0][:2] == xy and walk.destination([*xy, *xy]) is not None,
            "原诊断站位不可达 " + k,
        )


def rect(mask):
    y, x = np.where(mask)
    if x.size:
        return [int(v) for v in (x.min(), y.min(), x.max(), y.max())]


@dataclass
class Shot:
    rgb: np.ndarray
    ids: np.ndarray
    paths: list
    report: dict
    leaves: dict | None = None
    pixels: np.ndarray | None = None

    def mask(self, path):
        require(path in self.paths, "复测缺少实物组 " + path)
        return self.ids == self.paths.index(path)

    def change(self, other, path):
        require(
            self.report["cameraMdeg"] == other.report["cameraMdeg"]
            and self.rgb.shape == other.rgb.shape,
            "复看机位或分辨率变化",
        )
        zone = self.mask(path) | other.mask(path)
        return int(np.count_nonzero(zone & np.any(self.rgb != other.rgb, axis=2)))


def blind(run, rgb, ids, image):
    """Do not pass a task brief, semantic IDs, desired subject or earlier answers to Q."""
    require(not run.approved_changes, "确认内容会泄露给观察角色")
    h, w = ids.shape
    data = dict(sizePx=[w, h])
    if getattr(run.model, "vision", False):
        reply = run.ask("Q", "assess", LOOK, data, images=[image])
        point = reply.get("point") if isinstance(reply, dict) else None
        require(
            point == []
            or (
                isinstance(point, list)
                and len(point) == 2
                and all(type(x) is int and 0 <= x <= 1000 for x in point)
            ),
            "盲看定位无效",
        )
        hit = 0
        if point:
            x, y = round(point[0] * (w - 1) / 1000), round(point[1] * (h - 1) / 1000)
            hit = int(ids[y, x])
        mode = "image"
    else:
        rows = []
        for i in np.unique(ids):
            if not i:
                continue
            y, x = np.where(ids == i)
            rect = [int(v) for v in (x.min(), y.min(), x.max(), y.max())]
            color = rgb[y, x].mean(axis=0).round().astype(int).tolist()
            rows.append([int(i), int(x.size), rect, color])
        require(len(rows) <= 240, "匿名投影超过观察预算")
        reply = run.ask("Q", "assess", INFER, dict(data, rows=rows))
        hit = reply.get("id") if isinstance(reply, dict) else None
        require(type(hit) is int and (hit == 0 or hit in ids), "推测引用了不可见编号")
        mode = "projection"
    require(
        all(
            isinstance(reply.get(k), str) and 0 < len(reply[k].strip()) <= 300
            for k in ("first", "basis", "unknown")
        ),
        "盲看缺少依据或不确定处",
    )
    evidence = {}
    if hit and mode == "image":
        evidence = dict(xyPx=[x, y], rgb=rgb[y, x].tolist())
    elif hit:
        evidence = dict(row=next(row for row in rows if row[0] == hit))
    return dict(mode=mode, reply=reply, hit=hit, **evidence)


class Survey:
    """One real mesh and one exact subject per draft. No ordering by visibility."""

    def __init__(self, built, focus, parts=()):
        self.focus = focus
        self.pieces = sight.partition(*built[:3], focus, individual=True)
        self.raw = [None] + [p["id"] for p, _, _ in self.pieces]
        self.leaves = {
            i: p for i, p in enumerate(self.raw) if p and components.within(p, focus)
        }
        require(self.leaves, "诊断对象未绑定实物组")
        self.parts = tuple(parts)
        self.indices = [i for i, p in self.leaves.items() if not parts or p in parts]
        require(
            not parts or len(self.indices) == len(parts),
            "目标叶件必须逐项绑定同一个实物组",
        )
        self.subject = [self.pieces[i - 1] for i in self.indices]
        # The anonymous observer sees the same group labels regardless of C's subject.
        groups = [focus if i in self.leaves else p for i, p in enumerate(self.raw)]
        self.paths = list(dict.fromkeys(groups))
        numbers = {p: i for i, p in enumerate(self.paths)}
        self.labels = np.array([numbers[p] for p in groups])

    def menu(self, built, state):
        poses = cameras(built, state)
        xyz = np.concatenate([tri.reshape(-1, 3) for _, tri, _ in self.subject])
        aim = ((xyz.min(axis=0) + xyz.max(axis=0)) / 2).tolist()
        for path, stand in state["stationsM"].items():
            if (
                path != self.focus
                and path.rpartition("/")[0] == self.focus.rpartition("/")[0]
            ):
                poses["toward:" + path] = ([*stand, 1.76], aim, 90)
        return poses

    def project(self, pose, *, probe=False):
        args = (*pose[:2], sight.WIDTH, pose[2])
        _, mask = sight.raster(self.subject, *args)
        total = int(np.count_nonzero(mask))
        if not total and probe:
            return (
                None,
                None,
                dict(
                    projectedPx=0, subjectPx=0, blockersPx={}, limitation="noProjection"
                ),
            )
        rgb, pixels = sight.raster(self.pieces, *args)
        counts = np.bincount(pixels[mask > 0], minlength=len(self.raw))
        visible = sum(int(counts[i]) for i in self.indices)
        blockers = {
            self.raw[i]: int(v)
            for i, v in enumerate(counts)
            if i and v and i not in self.indices
        }
        unseen = [self.raw[i] for i in self.indices if self.parts and not counts[i]]
        issue = None
        if not total:
            issue = "noProjection"
        elif not visible:
            issue = "occluded"
        elif unseen:
            issue = "partial"
        return (
            rgb,
            pixels,
            dict(
                projectedPx=total,
                subjectPx=visible,
                blockersPx=blockers,
                unseen=unseen,
                limitation=issue,
            ),
        )

    def probe(self, run, task, poses, step):
        result = {}
        for key, pose in poses.items():
            run.check()
            entry = key in ("threshold", "passage")
            rgb, _, row = self.project(pose, probe=not entry)
            if entry:
                image = sight.png(rgb)
                row["imageHash"] = digest(image)
                if hasattr(run, "capture"):
                    run.capture(f"art-{task.id}-{step}", {key: image})
            result[key] = row
        return result


def observe(run, task, built, focus, poses, step, *, survey=None):
    survey = survey or Survey(built, focus)
    raw, leaves, paths = survey.raw, survey.leaves, survey.paths
    shots = {}
    for n, (name, pose) in enumerate(poses.items(), 1):
        run.check()
        rgb, pixels, status = survey.project(pose)
        ids = survey.labels[pixels]
        counts = np.bincount(pixels.ravel(), minlength=len(raw))
        image = sight.png(rgb)
        if hasattr(run, "capture"):
            run.capture(f"art-{task.id}-{step}", {f"v{n}": image})
        opinion = blind(run, rgb, ids, image)
        if "xyPx" in opinion:
            x, y = opinion["xyPx"]
            opinion["hitPath"] = raw[pixels[y, x]]
        seen = {
            paths[i]: int(v) for i, v in enumerate(np.bincount(ids.ravel())) if i and v
        }
        if not status["limitation"] and not opinion["hit"]:
            status["limitation"] = "unlocated"
        report = dict(
            cameraMdeg=pose,
            widthPx=sight.WIDTH,
            imageHash=digest(image),
            firstPath=paths[opinion["hit"]],
            firstOnSubject=(
                opinion["hitPath"] in (survey.parts or leaves.values())
                if "hitPath" in opinion
                else None
            ),
            opinion=opinion,
            visiblePx=seen,
            focusRectPx=rect(ids == paths.index(focus)),
            **status,
        )
        shots[name] = Shot(
            rgb,
            ids,
            paths,
            report,
            {p: int(counts[i]) for i, p in leaves.items()},
            pixels,
        )
    return shots
