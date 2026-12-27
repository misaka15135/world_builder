"""Confirmed instance edits for Compose-1. Distances in root ENU metres.

The initial design is provenance. The retained object graph and counts describe
the current layout. Membership changes are limited to one independent instance.
"""

import re
from copy import deepcopy
from dataclasses import dataclass

import numpy as np

from wb.common import canonical, digest, fields, number, require
from wb.scene import Scene, points, table, world

_REMOVE = re.compile(
    r"删[掉除去]?|去掉|移除|挪走|拿走|撤掉|搬走|去除|不要了|拿掉|撤走|\b(?:delete|remove|take away|get rid of)\b",
    re.I,
)
_COPY = re.compile(
    r"复制|再(?:添|来|放|摆|加|做)|加一|多(?:摆|放|加|来)|增[添加]|\b(?:duplicate|copy|another)\b",
    re.I,
)
_MOVE = re.compile(
    r"位置|挪|移到|移动|搬到|靠近|放在|放到|摆[到在]|旁边|边上|靠墙|对齐|靠着|\b(?:move|relocate|place|beside|next to)\b",
    re.I,
)
_NEGATIVE = re.compile(
    r"不(?:要|准|许|用|能|想|必|可)?|别|无需|勿|禁止|取消|避免|保留|不要再|\b(?:no|not|never|keep|without)\b|n't",
    re.I,
)
_PART = re.compile(
    r"部[分件位]|局部|装饰|把手|扶手|座垫|靠垫|[椅凳沙发]背|靠背|[椅凳桌]腿|[座桌凳台]面|灯[罩杆]|纹理|花纹|颜色|贴图|涂层|边框|一半|\b(?:part|handle|backrest|legs?|armrests?|cushions?|texture|finish|shade|half)\b",
    re.I,
)


def requested(text, pattern):
    """Only expose membership changes for an affirmative clause."""
    for clause in re.split(r"[，。；！？、,;!?\n]", text):
        if match := pattern.search(clause):
            if not _NEGATIVE.search(clause[: match.start()]):
                return True
    return False


def part_removal(text, parts=()):
    """A request to remove one detail never grants whole-instance deletion."""
    for clause in re.split(r"[，。；！？、,;!?\n]", text):
        if requested(clause, _REMOVE) and (
            _PART.search(clause) or any(len(k) > 1 and k in clause for k in parts)
        ):
            return True
    return False


def independent(data, obj):
    config = data["settings"]
    plan = config.get("parametric", {}).get("plan", {})
    key = obj["kind"].removeprefix("item_")
    if not (
        config.get("generator") == "Compose-1"
        and (plan.get("environment") == "indoor" or plan.get("publicSpace"))
        and obj["kind"].startswith("item_")
        and obj["parentId"] == "group_" + key
        and obj.get("assetRef")
        and obj["geometry"].get("type") == "instance"
        and not (
            obj.get("anchors")
            or obj["geometry"].get("architecture")
            or obj["geometry"].get("external")
        )
        and (
            any(s["id"] == key and s["mount"] == "floor" for s in plan.get("items", ()))
            or obj["geometry"].get("addition", {}).get("version") == "RoomAddition-1"
        )
    ):
        return False
    ids = {obj["id"], obj["parentId"]}
    nodes = table(data["objects"])
    parent = nodes.get(obj["parentId"])
    return bool(
        parent
        and parent["kind"] == "group"
        and parent["parentId"] == data["rootId"]
        and not parent.get("anchors")
        and not any(o["parentId"] == obj["id"] for o in nodes.values())
        and not any(
            r["objectId"] in ids or r["hostId"] in ids for r in data["relations"]
        )
        and not any(r["frame"] in ids for r in data["constraints"])
    )


def spatial_request(data, obj, text):
    return bool(
        (_MOVE.search(text) or requested(text, _REMOVE) or requested(text, _COPY))
        and independent(data, obj)
    )


def nearby(data, assets, obj, text):
    guide = """
位置关系按场地根坐标 ENU 米，东为 +X，北为 +Y，竖直 +Z。nearby 列出实测外包围盒。只有明确挪到另一件物体旁边时，单独返回 {"place":{"near":"参照物编号","side":"any","gapM":0.25}}。side 指参照物哪一侧，为 east/west/south/north/any，无指定选 any，由本地求无碰撞落点。gapM 是两物体边缘间距。不能选自己。明确平移距离或原位改色仍按 current。"""
    allowed = []
    names = {p["name"] for p in assets[obj["assetRef"]].mesh["parts"]}
    if requested(text, _REMOVE) and not part_removal(text, names):
        allowed.append("remove")
        guide += ' 用户明确移除所选整件且无其他操作时，单独返回 {"remove":"逐字摘录用户指令"}。严禁移除部件、否定句中的物品或其他物件。'
    if requested(text, _COPY):
        allowed.append("copy")
        guide += ' 用户明确再加一件相同物体时，单独返回 {"copy":{"near":"参照物编号","side":"any","gapM":0.4}}，未指明参照物则用所选物件。仅限一件，不适用新增其他品类或改造原件。'
    layout = Layout(data, assets, obj)
    rows = layout.context(text)
    return guide, dict(
        nearby=rows,
        windowWall=data["settings"]["parametric"].get("site", {}).get("window", "none"),
        allowedMembership=allowed,
    )


class Layout:
    """Solve translations in the site frame, then convert to the selected parent."""

    def __init__(self, data, assets, obj):
        self.data = data
        self.obj = obj
        self.nodes = table(data["objects"])
        self.bounds = {}
        matrices = world(data)
        root = np.linalg.inv(matrices[data["rootId"]])
        self.parent = root @ matrices[obj["parentId"]] if obj else np.eye(4)
        for key, o in self.nodes.items():
            if not o["assetRef"] or o["kind"] in ("wall", "floor", "ceiling"):
                continue
            xyz = np.asarray(assets[o["assetRef"]].mesh["positions"]).reshape(-1, 3)
            v = points(root @ matrices[key], xyz)
            self.bounds[key] = np.stack([v.min(0), v.max(0)])

    def context(self, text):
        target = self.obj["id"] if self.obj else None

        def score(key):
            name = self.nodes[key]["name"]
            return (
                key != target,
                name not in text,
                np.linalg.norm(self.bounds[key] - self.bounds[target]) if target else 0,
            )

        return [
            dict(
                id=k,
                name=self.nodes[k]["name"],
                boundsM=self.bounds[k].round(3).tolist(),
            )
            for k in sorted(self.bounds, key=score)[:48]
        ]

    def solve(self, place, copy):
        fields(place, "near side gapM")
        key = place["near"]
        side = place["side"]
        gap = place["gapM"]
        target = self.obj["id"]
        directions = {
            "east": (0, 1),
            "west": (0, -1),
            "north": (1, 1),
            "south": (1, -1),
        }
        require(
            isinstance(key, str)
            and key in self.bounds
            and (copy or key != target)
            and side in (*directions, "any")
            and number(gap, 0, 8),
            "指定场内参照物编号、东南西北或 any 以及 0 至 8 米边缘间距",
        )
        reference = self.bounds[key][:, :2]
        current = self.bounds[target][:, :2]
        span = np.ptp(current, axis=0)
        config = self.data["settings"]
        size = np.array(config["sizeM"][:2])
        window = config["parametric"].get("site", {}).get("window")
        obstacles = [
            box[:, :2] for name, box in self.bounds.items() if copy or name != target
        ]
        obstacles.extend(
            np.array([c["minM"][:2], c["maxM"][:2]]) for c in self.data["constraints"]
        )
        choices = []
        for direction, (axis, sign) in directions.items():
            if side not in ("any", direction):
                continue
            center = reference.mean(0)
            center[axis] = reference[int(sign > 0), axis] + sign * (
                span[axis] / 2 + gap
            )
            for shift in (0, 0.25, -0.25, 0.5, -0.5):
                point = center.copy()
                point[1 - axis] += shift * np.ptp(reference, axis=0)[1 - axis]
                box = point + np.array([-span / 2, span / 2])
                if (box[0] < 0.04).any() or (box[1] > size - 0.04).any():
                    continue
                if any(
                    (
                        np.minimum(box[1], other[1]) - np.maximum(box[0], other[0])
                        > 1e-7
                    ).all()
                    for other in obstacles
                ):
                    continue
                delta = point - current.mean(0)
                # Stay clear of the glazing and prefer lateral positions by a window.
                penalty = 0
                if window in directions:
                    wa, ws = directions[window]
                    wallgap = size[wa] - box[1, wa] if ws > 0 else box[0, wa]
                    penalty = 4 * max(0, 0.6 - wallgap) + (0.4 if axis == wa else 0)
                cost = float(np.linalg.norm(delta)) * 0.02 + penalty + abs(shift)
                choices.append((cost, delta, direction))
        require(choices, "参照物这一侧没有空位，请换一侧或减小间距")
        _, delta, direction = min(choices, key=lambda row: row[0])
        local = np.linalg.solve(self.parent[:3, :3], np.array([*delta, 0]))
        require(abs(local[2]) < 1e-7, "无法沿当前支撑面平移")
        pos = self.obj["transform"]["translationM"]
        moved = [*np.round(local[:2] + pos[:2], 7).tolist(), pos[2]]
        relation = dict(
            near=key, reference=self.nodes[key]["name"], side=direction, gapM=gap
        )
        return moved, relation


@dataclass(frozen=True)
class Change:
    """A transient proof. No file or model reply can provide a membership receipt."""

    target: str
    before: str
    action: str
    member: str
    position: tuple
    relation: dict | None

    @classmethod
    def propose(cls, data, obj, action, position=None, relation=None):
        require(
            independent(data, obj) and action in ("remove", "copy"),
            "仅可增减独立的落地实例",
        )
        member = obj["id"]
        if action == "copy":
            kind = obj["kind"]
            count = data["settings"]["counts"][kind]
            require(0 < count < 96, "同类物件数量已达上限")
            keys = table(data["objects"])
            member = next(
                f"{kind}_{i:04d}"
                for i in range(count + 1, len(keys) + 2)
                if f"{kind}_{i:04d}" not in keys
            )
        return cls(
            obj["id"],
            digest(canonical(obj)),
            action,
            member,
            tuple(position or ()),
            relation,
        )

    def apply(self, data):
        original = table(data["objects"])[self.target]
        kind = original["kind"]
        counts = data["settings"]["counts"]
        require(
            independent(data, original)
            and digest(canonical(original)) == self.before
            and self
            == Change.propose(
                data, original, self.action, self.position, self.relation
            ),
            "对象增减回执失效",
        )
        if self.action == "remove":
            counts[kind] -= 1
            data["objects"].remove(original)
            if not any(o["parentId"] == original["parentId"] for o in data["objects"]):
                data["objects"].remove(table(data["objects"])[original["parentId"]])
        else:
            counts[kind] += 1
            item = deepcopy(original)
            item["id"] = self.member
            require(
                len(self.position) == 3
                and self.position[2] == item["transform"]["translationM"][2],
                "复制件必须留在原支撑面",
            )
            item["transform"]["translationM"] = list(self.position)
            data["objects"].append(item)

    def verify(self, old, new, target):
        expected = deepcopy(old)
        require(self.target == target, "增减实例超出所选范围")
        self.apply(expected)
        require(expected == new, "增减实例越过确认范围")

    def execute(self, flow, data, obj):
        count = data["settings"]["counts"][obj["kind"]]
        remove = self.action == "remove"
        after = count + (-1 if remove else 1)
        scope = (
            "仅移除所选的一件，保留其他物件"
            if remove
            else "仅新增一个同款实例，原件不动"
        )
        require(
            flow.confirm(
                dict(
                    target=self.target,
                    name=obj["name"],
                    before=dict(count=count),
                    after=dict(
                        count=after,
                        **({} if remove else {"position": list(self.position)}),
                    ),
                    scope=scope,
                    relation=self.relation,
                )
            ),
            "修改已取消",
        )
        self.apply(data)
        flow.component_evidence = dict(
            operation=self.action,
            member=self.member,
            name=obj["name"],
            countBefore=count,
            countAfter=after,
            relation=self.relation,
            otherInstancesUnchanged=True,
        )
        flow.run.log("membership", **flow.component_evidence)
        return Scene(data, flow.assets, membership=self), True
