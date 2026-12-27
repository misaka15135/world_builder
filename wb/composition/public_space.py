"""PublicSpace-1. Flat pedestrian sites with a straight edge, in ENU metres.

The bank is a static section. Walkability refers to the reserved rectangular
strip, not accessibility, hydrology, a navigable road network or simulation.
"""

import re
from math import ceil
from random import Random

from wb.common import fields, require
from wb.parametric.kit import Mesh

VERSION = "PublicSpace-1"
SIDES = dict(south="南侧", north="北侧", west="西侧", east="东侧", none="无")
LIGHT = dict(day="日间", dusk="傍晚", night="夜间", dawn="清晨")
PLAN = """本次为小型公共步行场地，采用 compose、environment=outdoor、landscape=false。即使有水岸也不启用起伏地形。要求原型与铺装同框，未指定尺寸的小场地按人行尺度估算，通常长约20到35米、深约12到22米。增加 publicSpace 字段 {"water":"south","path":"south","lighting":"day"}。water 是临水边方位，path 为步道所在边，分别取 south/north/west/east/none，沿水岸时取同一方位，未要求时填 none。lighting 取 day、dawn、dusk 或 night。由场地工具负责广场、留白步道、铺地、水岸，不列入 items，aisle 填 [0,0,0]。items 要完整保留独立物件、树和灯的数量，长椅用 park_bench，路灯用 streetlight，树用 tree，优先只选单一成品组件，未指定东南西北方位的物件用 region=free。"""
LAYOUT = """沿岸优先统一布置，座椅朝水岸，路灯避开正面视线，树列在后，保持中央开敞。步道和水岸由系统保留，设施不可侵占。无指定方位的长椅和路灯会贴近步道内缘。只交 zones，禁止复述场地信息或增加字段。"""


def assigned(plan, text):
    """Don't turn a suggested shore into an impossible cardinal constraint."""
    if re.search(r"[东南西北]|\b(?:north|east|west|south)\b", text, re.I):
        return
    for item in plan["items"]:
        if item["region"] in ("north", "west", "south", "east") and set(
            item["features"]
        ) <= {"park_bench", "streetlight", "tree"}:
            item["region"] = "free"


def validate(plan):
    v = plan["publicSpace"]
    fields(v, "water path lighting")
    require(
        plan["environment"] == "outdoor"
        and not plan.get("landscape")
        and not plan.get("riverService")
        and v["water"] in SIDES
        and v["path"] in SIDES
        and v["lighting"] in LIGHT
        and not any(plan["aisle"])
        and (v["water"] == "none" or v["path"] in ("none", v["water"]))
        and all("building" not in item["features"] for item in plan["items"]),
        "小型步行场地限无建筑平地。沿水步道与水体在同侧，未要求用 none，aisle 取全零。",
    )


class Section:
    """Local u follows the shore, v increases from the edge toward the site."""

    def __init__(self, plan):
        config = plan["publicSpace"]
        self.side = config["water"] if config["water"] != "none" else config["path"]
        self.transposed = self.side in ("east", "west")
        self.reverse = self.side in ("north", "east")
        w, d, h = plan["size"]
        self.length, self.depth = (d, w) if self.transposed else (w, d)
        self.height = h
        self.water = min(6.0, self.depth * 0.173) if config["water"] != "none" else 0
        self.edge = self.water + min(0.42, self.depth * 0.034) if self.water else 0
        self.width = min(3.6, self.depth * 0.158) if config["path"] != "none" else 0
        self.start = (
            self.edge if self.water else self.depth * 0.095 if self.width else 0
        )
        self.end = self.start + self.width

    def xy(self, u, v):
        v = self.depth - v if self.reverse else v
        return (v, u) if self.transposed else (u, v)

    def rect(self, u, v, a, b):
        x0, y0 = self.xy(u, v)
        x1, y1 = self.xy(a, b)
        return (min(x0, x1), min(y0, y1), 0, max(x0, x1), max(y0, y1), self.height)

    def reserved(self):
        if self.end:
            yield self.rect(0, 0, self.length, self.end)
        # Only keep a walking apron clear on sites large enough for a square.
        if self.width and self.length >= 12 and self.depth >= 9:
            yield self.rect(
                0.33 * self.length,
                max(self.end + 0.12, self.depth * 0.505),
                0.67 * self.length,
                self.depth * 0.67,
            )

    def guide(self, specs, zones):
        """Respect explicit world regions. Separate free roadside rows by use."""
        if not self.width:
            return zones
        result = dict(zones)
        by_row = {"park_bench": [], "streetlight": [], "tree": []}
        for key, item in specs.items():
            if (
                item["region"] != "free"
                or item["mount"] != "floor"
                or key not in result
            ):
                continue
            for tool, row in by_row.items():
                if item["features"] == {tool: 1}:
                    row.append(key)
        for tool, keys in by_row.items():
            count = sum(specs[k]["count"] for k in keys)
            index = 0
            for k in keys:
                item = specs[k]
                n = item["count"]
                v = (
                    self.end + item["size"][1] / 2 + min(0.24, self.depth * 0.015)
                    if tool == "park_bench"
                    else self.end + item["size"][1] / 2 + min(1.55, self.depth * 0.09)
                    if tool == "streetlight"
                    else self.depth - max(item["size"][1] / 2 + 0.26, 0.14 * self.depth)
                )
                margin = {"park_bench": 0.195, "tree": 0.10, "streetlight": 0.074}[tool]
                step = (1 - 2 * margin) / max(1, count - 1)
                u = 0.5 if count == 1 else margin + (index + (n - 1) * 0.5) * step
                x, y = self.xy(u * self.length, v)
                w, d = (
                    (self.depth, self.length)
                    if self.transposed
                    else (self.length, self.depth)
                )
                span = (n - 1) * step * 100
                a, b, cols = (0, span, 1) if self.transposed else (span, 0, n)
                result[k] = [
                    max(0, min(100, 100 * x / w)),
                    max(0, min(100, 100 * y / d)),
                    a,
                    b,
                    cols,
                    self.side,
                ]
                index += n
        return result

    def box(self, m, color, u, v, width, depth, z=-0.017, h=0.034):
        sx, sy = (depth, width) if self.transposed else (width, depth)
        m.box(color, (*self.xy(u, v), z), (sx, sy, h))

    def tiles(self, m, material, low, high, pitch, rows):
        if high - low < 0.01:
            return
        nx = max(1, min(60, ceil(self.length / pitch)))
        a, b = self.length / nx, (high - low) / rows
        for i in range(nx):
            for j in range(rows):
                c = material if (3 * i + 5 * j) % 13 else "stone"
                self.box(m, c, (i + 0.5) * a, low + (j + 0.5) * b, a - 0.006, b - 0.006)

    def add(self, world, site, palette):
        length, depth = self.length, self.depth

        def put(key, m, name):
            world.define(key, m)
            world.put(key, (0, 0, 0), "site", kind="floor", name=name)

        ground = Mesh()
        self.box(
            ground,
            "slate",
            length / 2,
            (depth + self.water) / 2,
            length,
            depth - self.water,
            -0.233,
            0.398,
        )
        border = depth * 0.718
        material = palette["floor"]
        if material in {"water", "grass", "turf", "leaf"}:
            material = "paving"
        if self.width:
            if self.start > self.edge:
                self.box(
                    ground, "grass", length / 2, self.start / 2, length, self.start
                )
            walk = Mesh()
            self.tiles(
                walk,
                "limestone" if material == "paving" else "paving",
                self.start,
                self.end,
                0.92,
                4,
            )
            put("walkway", walk, "沿岸步道" if self.water else "步行道")
        if site["surface"] == "grass" and not self.width:
            self.box(
                ground,
                "grass",
                length / 2,
                (self.end + depth) / 2,
                length,
                depth - self.end,
            )
        else:
            self.tiles(
                ground,
                material,
                self.end,
                border,
                1.45,
                max(2, min(38, round((border - self.end) / 1.22))),
            )
            self.box(
                ground, "turf", length / 2, (border + depth) / 2, length, depth - border
            )
        put("plaza", ground, "广场与绿地")
        if self.water:
            curb = Mesh()
            self.tiles(curb, "stone", self.water, self.edge, 1.23, 1)
            put("bank", curb, "石砌岸边")
            water = Mesh()
            self.box(
                water,
                "water",
                length / 2,
                self.water / 2,
                length,
                self.water,
                -0.314,
                0.236,
            )
            rng = Random(141)
            for _ in range(min(140, max(14, round(length * self.water * 0.6)))):
                u = rng.uniform(0.065, 0.935) * length
                v = rng.uniform(0.048, 0.952) * self.water
                self.box(
                    water,
                    rng.choice(["foam", "steel", "sky"]),
                    u,
                    v,
                    min(rng.uniform(0.09, 0.78), 0.115 * length),
                    0.015,
                    -0.193,
                    0.006,
                )
            put("water", water, "沿岸水面")
        for i, row in enumerate(self.reserved()):
            if i == 0 and self.width:
                row = self.rect(0, self.start, length, self.end)
            elif i == 0:
                continue
            world.constraints.append(
                dict(
                    id=("promenade", "apron")[i],
                    type="keep_clear",
                    frame="world",
                    minM=list(row[:3]),
                    maxM=[*row[3:5], min(row[5], 2.5)],
                    required=True,
                    requirementId="route",
                )
            )
