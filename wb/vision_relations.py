"""VisionRelations-1. WIR-C2 ENU m, m², HFOV deg, opaque Sight-1 xy px."""

import json
from copy import deepcopy
from functools import cache

import numpy as np
import shapely

from . import content_evidence, sight, vision_points, vision_presence
from .common import canonical, digest, require
from .vision_rooms import ROOM

VERSION = "VisionRelations-1"
GUIDE = """仅比较本组匿名实物。件号与图号从1起。boxM 是最小和最大 XYZ，东、北、上，米，水平原点为组中心，Z 为建筑高度。assembly 为明确装配实例号，空值表示未证实。contacts 每行是负侧件号、正侧件号、轴、贴合面积平方米，Z 的前件在下。只测组内轴向平面，未测到贴合不能证明有间隙。图序同原图，visible 每行为件号、实见像素、可见包围矩形，左上原点向右向下，边界含端点。零像素不能证明缺物。同组、贴合、同装配都不能证明能拿起或已固定。"""
QUERY = """仅在需要实测两件关系时另加可选 pair 对象，交原 ticket、待查件号 part 和参照件号 reference。测量接触、高差、支撑时只传这三项即可。仅在有把握逐像素定位 part 时可另交 view 和 xy。实见像素为零或遮挡时绝不猜测坐标，不要用包围框中心或 reference 的坐标代替。保留原有观察和疑点。"""


def _contacts(meshes, boxes):
    """Broad phase with existing box contacts, then intersect real planar end faces."""

    @cache
    def face(number, axis, high):
        tri = meshes[number][1]
        z = boxes[number][axis + 3 * high]
        flat = (abs(tri[:, :, axis] - z) < 2e-5).all(axis=1)
        polygons = shapely.polygons(np.delete(tri[flat], axis, axis=2))
        return shapely.union_all(polygons[shapely.area(polygons) > 0])

    edges = []
    for axis, name in enumerate("XYZ"):
        order = [(axis + i) % 3 for i in (1, 2, 3)]
        rotated = {
            n: [box[k + j] for k in (0, 3) for j in order] for n, box in boxes.items()
        }
        for a in boxes:
            for b in content_evidence.contacts(rotated, a):
                area = face(a, axis, 1).intersection(face(b, axis, 0)).area
                if area > 1e-10:
                    edges.append([a, b, name, round(area, 10)])
    return edges


def _visible(mask, number):
    y, x = np.where(mask == number)
    rect = [int(v) for v in (x.min(), y.min(), x.max(), y.max())] if x.size else None
    return [number, int(x.size), rect]


def _source(built, group, views, frames):
    c, asset, slots = built[:3]
    require(
        len(views) <= 3
        and list(views) == list(frames)
        and all(v.get("cameraMdeg") and frames[k] for k, v in views.items()),
        "原图、图序或机位不全",
    )
    require(
        digest(asset.data) == asset.id and json.loads(asset.data) == asset.mesh,
        "匿名观察网格已变化",
    )
    return digest(
        canonical(
            [
                VERSION,
                asset.id,
                group,
                slots,
                c.cells,
                c.index.paths,
                c.index.nodes,
                c.room_parts,
                c.subdivision,
                [
                    [k, v["cameraMdeg"], v.get("imageHash"), digest(frames[k])]
                    for k, v in views.items()
                ],
            ]
        )
    )


class Survey:
    """One current group. packet() and resolve() are anonymous. Keep paths private."""

    def __init__(self, built, group, views, frames, *, asset_hash, paths=None):
        c, asset = built[:2]
        room = group.rpartition("/")[0]
        require(
            asset.id == asset_hash
            and ROOM.fullmatch(room)
            and c.index.nodes.get(group, {}).get("parentId") == room
            and any(r["id"] == room for r in c.subdivision["level1"]),
            "实物组或来源稿不符",
        )
        indices = c.index.members(group)
        require(
            0 < len(indices) <= 120 and set(indices) <= set(c.room_parts.get(room, ())),
            "实物组不在本室清单或超出近检预算",
        )
        self.paths = [c.index.paths[i] for i in indices]
        require(paths is None or list(paths) == self.paths, "匿名件号与当稿顺序不符")
        self.group, self.views, self.frames = group, views, frames
        self.ticket = _source(built, group, views, frames)
        self.samples = {}
        shots = {k: v["cameraMdeg"] for k, v in views.items()}
        if shots:
            require(self.paths[0].rpartition("/")[0] == group, "首件不属于直接承载组")
            measured, _, self.masks = content_evidence.project(
                built, self.paths[0], shots, self.paths[1:], samples=self.samples
            )
            for k, row in measured.items():
                require(
                    digest(frames[k])
                    == row["hash"]
                    == views[k].get("imageHash", row["hash"]),
                    "匿名复核图与实测机位不符",
                )
            leaves = next(iter(self.samples.values()))[3]
        else:
            self.masks = {}
            leaves = {
                p[0]["id"]: p
                for p in sight.partition(*built[:3], group, individual=True)
            }

        self.meshes = {i: leaves[p] for i, p in enumerate(self.paths, 1)}
        self.boxes = {}
        for i, (_, triangles, _) in self.meshes.items():
            xyz = triangles.reshape(-1, 3)
            self.boxes[i] = np.round([*xyz.min(0), *xyz.max(0)], 6).tolist()
        self.edges = _contacts(self.meshes, self.boxes)
        bounds = np.array(list(self.boxes.values()))
        origin = (bounds[:, :2].min(0) + bounds[:, 3:5].max(0)) / 2
        shift = np.tile([*origin, 0], 2)
        self.parts = {}
        assemblies = {}
        for i, path in enumerate(self.paths, 1):
            owner = c.index.nodes[path]["parentId"]
            require(owner == path.rpartition("/")[0], "叶件归属与路径不一致")
            assembly = None
            if c.index.nodes[owner]["kind"] in ("assembly", "portable"):
                assembly = assemblies.setdefault(owner, len(assemblies) + 1)
            self.parts[i] = dict(
                id=i,
                assembly=assembly,
                boxM=np.round(self.boxes[i] - shift, 6).tolist(),
            )

    def packet(self):
        return dict(
            ticket=self.ticket,
            parts=deepcopy(list(self.parts.values())),
            contacts=deepcopy(self.edges),
            views=[
                dict(visible=[_visible(mask, n) for n in self.parts])
                for mask in (m + 1 for m in self.masks.values())
            ],
        )

    def resolve(self, built, group, query):
        """Resolve the caller's pair, never infer a grab, joint or fixed attachment."""
        require(
            group == self.group
            and isinstance(query, dict)
            and query.get("ticket") == self.ticket
            and self.paths
            == [built[0].index.paths[i] for i in built[0].index.members(group)]
            and _source(built, group, self.views, self.frames) == self.ticket,
            "匿名编号不属于当前实物或图组",
        )
        n, ref = query.get("part"), query.get("reference")
        require(
            type(n) is int
            and type(ref) is int
            and n in self.parts
            and ref in self.parts
            and n != ref,
            "匿名件号无效或未区分参照件",
        )
        box, base = self.boxes[n], self.boxes[ref]
        a, b = (self.parts[i]["assembly"] for i in (n, ref))
        result = dict(
            version=VERSION,
            ticket=self.ticket,
            part=n,
            reference=ref,
            zFromReferenceTopM=[round(box[k] - base[5], 6) for k in (2, 5)],
            directOn=[i for i, j, axis, _ in self.edges if j == n and axis == "Z"],
            contact=next(
                (edge[:] for edge in self.edges if set(edge[:2]) == {n, ref}), None
            ),
            sameAssembly=(a == b if a is not None or b is not None else None),
            separation="unknown",
            fixed="unknown",
            views=[],
        )
        for key, mask in self.masks.items():
            projected, covered, edge = vision_presence.projection(
                mask,
                n - 1,
                self.meshes[n],
                self.samples[key],
                self.views[key]["cameraMdeg"],
            )
            _, px, rect = _visible(mask, n - 1)
            result["views"].append(
                dict(
                    visiblePx=px,
                    rectPx=rect,
                    projectedPx=projected,
                    coveredPx=covered,
                    edge=edge,
                )
            )
        if "view" in query or "xy" in query:
            view = query.get("view")
            require(type(view) is int and 1 <= view <= len(self.masks), "观察图号不符")
            key = list(self.masks)[view - 1]
            hit = vision_points.locate(
                self.masks[key], query.get("xy"), self.samples[key]
            )
            number = hit.get("hit", -1) + 1
            result["point"] = dict(
                view=view,
                xy=hit.get("xy"),
                hit=number or None,
                matched=number == n,
                otherGroup=bool(hit.get("neighbor")),
            )
        return result
