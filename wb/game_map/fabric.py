"""MapFabric-1. Procedural frontage parcels, work yards and wilderness clusters.

All placements use measured prototype extents. ENU metres, heading radians.
"""

import math
import random
from collections import defaultdict

import shapely as sh

from wb.common import require
from wb.parametric.kit import World

from . import ground, program
from .chambers import construction_scale
from .network import Network, xyz
from .props import SIZES, prop

LABELS = dict(
    plazaFountain="喷泉与环形水池",
    plazaSquare="公共广场铺心",
    plazaWell="汲水井与井台",
    guildHouse="木骨架街屋",
    guildShop="传统店铺与楼上居所",
    guildHall="传统工坊",
    croft="农舍",
    fieldPlot="耕地与作物垄",
    orchardPlot="成排果树与树篱",
    terraceHouse="平顶砌体街屋",
    eaveHouse="深檐木构街屋",
    camp="山径篝火营地",
    hitch="饮马槽与拴马桩",
    guidepost="木制路标",
    logPile="原木堆",
    railCart="窄轨矿车与车挡",
    stageStop="驿站候车棚",
    mooring="系缆墩与防撞轮胎",
    directory="街区导览牌",
    planter="临街花池",
    tower="商务塔楼",
    apartment="住宅楼",
    shop="街边商店",
    warehouse="仓库",
    neonTower="夜景主塔",
    neonBlock="霓虹街楼",
    market="市集摊棚",
    station="客运站",
    saloon="西部酒馆",
    cabin="木屋",
    barn="谷仓",
    mine="矿井架",
    pine="松树",
    oak="乔木",
    palm="棕榈",
    scrub="灌木",
    cactus="仙人掌",
    rock="岩石",
    spire="层状红岩",
    wagon="篷车",
    windmill="风车",
    fence="围栏",
    container="货柜",
    crane="岸吊",
    boat="泊船",
    car="汽车",
    truck="货车",
    neonCar="街车",
    lamp="路灯",
    neonLamp="霓虹灯柱",
    signal="交通灯",
    stall="小摊",
    bench="长凳",
    utility="电线杆",
    billboard="广告牌",
    waterTower="水塔",
    cargo="箱桶",
)
TURN = math.tau


def cells(box):
    x, y, u, v = box
    for i in range(int(x // 30), int(u // 30) + 1):
        for j in range(int(y // 30), int(v // 30) + 1):
            yield i, j


def footprint(x, y, w, d, yaw, extra=0.0):
    c, s = abs(math.cos(yaw)), abs(math.sin(yaw))
    a, b = (w * c + d * s) / 2 + extra, (w * s + d * c) / 2 + extra
    return x - a, y - b, x + a, y + b


class Districts:
    def __init__(self, recipe, check=lambda: None):
        self.net = n = Network(
            recipe["plan"], recipe["site"], recipe["traffic"], recipe["zones"]
        )
        self.plan = p = n.plan
        self.neon = p["theme"] == "neon"
        self.wild = n.wild
        self.w, self.d = n.w, n.d
        self.rng = random.Random(n.site["seed"] + 58723)
        self.art = recipe["art"]
        self.zones = recipe["zones"]
        self.check = check
        self.data = World(p["name"], [*p["size"], 270], "开放世界室外场景")
        self.data.namespace = "game"
        self.models = {}
        self.footings = {}
        self.occupied = defaultdict(list)
        self.paths = []
        self.plazas = []
        self.court = None
        self.places = {}
        self.units = {}
        self.centres = {k: n.nodes[n.roles[k]] for k in recipe["traffic"]["order"]}
        self.factor = {"light": 0.68, "balanced": 1, "dense": 1.2}[p["density"]]
        self.trees = self.art["trees"]
        self.sites = {}
        self.limit = 3300
        if self.net.custom:
            from .bespoke import restore

            for key, zone in self.zones.items():
                if zone.get("gateway"):
                    from .precinct_parts import build

                    self.models[key + "_0"] = zone["sizeM"]
                    self.data.define(
                        key + "_0", build("gate", zone["sizeM"], "fortified")
                    )
                    continue
                if "precinct" in zone or (
                    "plaza" in zone and zone["plaza"]["focus"] != "hall"
                ):
                    continue
                mesh, size = restore(zone["model"])
                self.models[key + "_0"] = size
                self.data.define(key + "_0", mesh)
        self.parent = {
            d["role"]: self.data.group("group_" + d["role"], d["name"])
            for d in p["districts"]
        }
        for k, label in (
            ("street", "街道、车辆与路标"),
            ("nature", "林地与岩壁"),
            ("back", "周边街坊"),
        ):
            self.parent[k] = self.data.group("group_" + k, label)
        self.calls = 0

    def prototype(self, kind, v):
        k = kind + "_" + str(v)
        if k not in self.models:
            if kind in SIZES:
                mesh, size = prop(kind, v)
            else:
                from .buildings import building

                mesh, size = building(kind, v)
            self.models[k] = size
            self.data.define(k, mesh)
        return self.models[k]

    def taken(self, box):
        x, y, u, v = box
        return any(
            x < c and u > a and y < d and v > b
            for cell in cells(box)
            for a, b, c, d in self.occupied[cell]
        )

    def occupy(self, box):
        for cell in cells(box):
            self.occupied[cell].append(box)

    def nearest(self, x, y):
        return min(self.centres, key=lambda k: math.dist(self.centres[k], (x, y)))

    def add(
        self,
        kind,
        x,
        y,
        group="street",
        *,
        v=None,
        angle=0,
        scale=1,
        height=1,
        accent=None,
        pad=0.21,
        water=False,
        anchor=False,
    ):
        self.calls += 1
        if self.calls % 200 == 0:
            self.check()
        if len(self.units) >= self.limit:
            return None
        n = self.net
        if v is None:
            v = (
                0
                if kind in ("directory", "planter", "mooring")
                else self.rng.randrange(2 if kind in SIZES else 3)
            )
        if kind in SIZES and v < 10:
            v %= 2
        scale, height = construction_scale(kind, v, scale, height)
        w, d, h = self.prototype(kind, v)
        w, d, h = w * scale, d * scale, h * scale * height
        box = footprint(x, y, w, d, angle, pad)
        a, b, c, f = box
        if a < 0.04 or b < 0.04 or c > n.w - 0.04 or f > n.d - 0.04 or self.taken(box):
            return None
        band = n.slope_band(b, f)
        if band < 0 or (band and getattr(self, "infill", False)):
            return None
        z = n.water_z if water else n.height(y)
        if h + z > 269:
            return None
        region = sh.box(*box)
        if water:
            if not n.water.contains(region) or region.intersects(n.pavement):
                return None
        elif n.reserved.intersects(region):
            # A quay crane's superstructure can overhang water, its bogies cannot.
            if kind != "crane" or angle != -math.pi / 2 or not n.quay:
                return None
            if n.water.intersects(sh.box(a, y - 0.03, c, f)) or n.pavement.intersects(
                region
            ):
                return None
            if n.fly and n.fly["area"].intersects(region):
                return None
        if any(path.intersects(region) for path in self.paths):
            return None
        if band and v < 10 and not water:
            # Flat plinth, with a bottom face matching the actual grade.
            from wb.parametric.kit import X

            if kind == "spire":
                return None
            if kind in (
                "oak",
                "pine",
                "palm",
                "scrub",
                "cactus",
                "lamp",
                "utility",
                "neonLamp",
                "signal",
            ):
                # Derive the support radius from low vertices. Offset trunks may
                # extend beyond a nominal tree trunk on a steep grade.
                tag = kind + "_" + str(v)
                if tag not in self.footings:
                    low = [
                        math.hypot(px, py)
                        for rows in self.data.catalog[tag].blocks.values()
                        for block, _, _ in rows
                        for px, py, pz in block
                        if pz <= 0.18 * math.hypot(px, py) + 0.02
                    ]
                    self.footings[tag] = max(low, default=0.45)
                r = self.footings[tag] * scale + 0.085
                a, b, c, f = max(a, x - r), max(b, y - r), min(c, x + r), min(f, y + r)
            z = round(max(n.height(b), n.height(f)) + 0.045, 4)
            mat = "loam" if self.wild else "slate" if self.neon else "stone"
            self.data.catalog[f"terrace{band}"].profile(
                mat,
                [(-f, n.height(f)), (-b, n.height(b)), (-b, z), (-f, z)],
                (a + c) * 0.5,
                c - a,
                axis=X,
            )
        colors = {}
        if kind not in SIZES and kind in self.zones and self.net.custom:
            accent = None
        if kind not in SIZES and accent:
            from .buildings import ACCENTS

            colors[ACCENTS[kind][v]] = accent
        if kind == "container":
            colors["tile" if not v else "steel"] = self.rng.choice(
                ["tile", "steel", "teal", "red", "ochre", "cream"]
            )
        if kind == "rock" and self.wild and v == 0:
            colors.update(slate="rust", gray="clay", paving="sand")
        dist = self.zones.get(group, {})
        label = dist["purpose"] if kind == group and self.net.custom else LABELS[kind]
        if anchor:
            label = dist["name"] + " · " + label
        ident = self.data.put(
            kind + "_" + str(v),
            xyz(x, y, z),
            self.parent[group],
            yaw=angle,
            scale=[scale, scale, scale * height],
            colors=colors,
            name=label,
            kind="item_" + kind,
        )
        self.units[ident] = dict(
            type=kind, region=group, bounds=box, size=[w, d, h], center=[x, y, z]
        )
        self.occupy(box)
        return ident

    def landmarks(self):
        from . import gateway, plaza, precinct

        n = self.net
        courts = {k: precinct.place(self, k) for k in n.precincts}
        if courts:
            from .court_detail import furnish

            for role in courts:
                furnish(self, role)
        gates = {
            k: gateway.place(self, k) for k, v in self.zones.items() if v.get("gateway")
        }
        for role, center in self.centres.items():
            self.check()
            if role in courts:
                self.places[role] = courts[role]
                continue
            zone = self.zones[role]
            if gates.get(role):
                self.places[role] = gates[role]
                continue
            if "plaza" in zone and zone["plaza"]["focus"] != "hall":
                self.places[role] = plaza.place(self, role)
                continue
            x, y = center
            key = zone["anchor"]
            v = zone["variant"] % (2 if key in SIZES else 3)
            w, d, h = self.prototype(key, v)
            desired = {
                "town": 2.3,
                "mine": 2.03,
                "port": -1.57,
                "core": 0.78,
                "market": 2.34,
                "station": 2.36,
                "ranch": -2.38,
                "bluff": 0.78,
            }.get(role, 3.94)
            tall = 1.32 if key in ("tower", "neonTower") else 1
            if key == "spire":
                tall = 1.46
            from .frontage import sites

            found = None
            ratios = dict.fromkeys(
                construction_scale(key, v, r, tall)[0]
                for r in (
                    (1,) if zone.get("gateway") else (1, 0.90, 0.79, 0.68, 0.57, 0.48)
                )
            )
            for ratio in ratios:
                # Reducing a lot's footprint must not also compress headroom.
                if zone.get("model", {}).get("envelopePlan"):
                    tall = 1 / ratio
                for _, radius, u, f, yaw, line in sites(
                    self, role, desired, w, d, ratio
                ):
                    found = self.add(
                        key,
                        u,
                        f,
                        role,
                        v=v,
                        angle=yaw,
                        scale=ratio,
                        height=tall,
                        accent=zone["signature"],
                        anchor=True,
                    )
                    if found:
                        break
                if found:
                    break
            require(found, "附近没有能容纳地标的安全地块 " + zone["name"])
            item = self.units[found]
            self.paths.append(line.buffer(3 if role not in ("square", "market") else 6))
            self.places[role] = dict(
                id=role,
                name=zone["name"],
                object=found,
                pointM=xyz(x, y, n.height(y)),
                lookAtM=xyz(
                    u,
                    f,
                    item["center"][2] + min(h * tall * ratio * 0.28, radius * 0.44),
                ),
            )
            self.sites[role] = found

    def cluster(
        self,
        role,
        kinds,
        count,
        radius,
        *,
        scale=(0.8, 1.12),
        inner=8,
        around=None,
        parent=None,
        pad=0.35,
    ):
        if not kinds or count <= 0:
            return 0
        x, y = around or self.centres[role]
        rng = self.rng
        actual = 0
        for _ in range(max(10, count * 7)):
            t = rng.uniform(0, TURN)
            r = rng.uniform(inner, radius)
            k = rng.choice(kinds)
            if self.add(
                k,
                x + math.cos(t) * r,
                y + math.sin(t) * r,
                parent or role,
                angle=t - math.pi / 2,
                scale=rng.uniform(*scale),
                pad=pad,
            ):
                actual += 1
                if actual >= count:
                    break
        return actual

    def yards(self):
        rng = self.rng
        for role, (x, y) in self.centres.items():
            if role in ("port", "industry"):
                if role == "port":
                    from .public import quay

                    quay(self)
                self.cluster(role, ["warehouse"], 4, 85, inner=30)
                for j in range(7):
                    for i in range(14):
                        self.add(
                            "container",
                            x + (i - 6) * 6.8,
                            y + (-1 if role == "port" else 1) * (14 + j * 3.33),
                            role,
                        )
                self.cluster(role, ["cargo", "truck", "utility"], 14, 64)
            elif role in ("market", "square"):
                self.cluster(
                    role,
                    ["market", "stall", "stall"]
                    if role == "market"
                    else ["bench", "bench", "stall", self.trees],
                    25,
                    36,
                    inner=15,
                )
                self.cluster(
                    role, ["billboard", "neonLamp" if self.neon else "lamp"], 5, 31
                )
            elif role == "station":
                self.cluster(
                    role, ["bench", "bench", "signal", "billboard", "stall"], 12, 36
                )
            elif role == "park":
                self.cluster(role, [self.trees, "oak", "bench", "scrub"], 52, 62)
            elif role == "town":
                for sign in (-1, 1):
                    for j in range(13):
                        pos = x + (j - 3) * 11.6 * (-1 if self.net.mirror else 1)
                        self.add(
                            "saloon" if j % 5 == 3 else "cabin",
                            pos,
                            y + sign * rng.uniform(11.5, 14),
                            role,
                            angle=0 if sign == 1 else math.pi,
                        )
                        self.add(
                            "utility",
                            pos + 4.2 * (1 if self.net.mirror else -1),
                            y + sign * 6.3,
                            role,
                            angle=0 if sign > 0 else math.pi,
                        )
                self.cluster(role, ["wagon", "cargo", "fence", "waterTower"], 22, 66)
                self.cluster(role, ["cabin", "barn", "saloon"], 9, 78, inner=32)
            elif role == "ranch":
                for dx, dy in [(-60, 60), (56, 60), (-66, -56), (53, -59)]:
                    for j in range(12):
                        self.add(
                            "fence", x + dx + (j - 6) * 4.22, y + dy, role, pad=0.05
                        )
                        self.add(
                            "fence",
                            x + dx - 26,
                            y + dy + (j - 6) * 4.22,
                            role,
                            pad=0.05,
                            angle=math.pi / 2,
                        )
                self.cluster(role, ["windmill", "barn", "barn", "cabin"], 7, 60)
                self.cluster(role, ["wagon", "cargo", "scrub"], 19, 46)
            elif role == "mine":
                self.cluster(
                    role, ["cargo", "wagon", "cabin", "waterTower", "rock"], 26, 55
                )
                self.cluster(role, ["spire"], 2, 98, inner=59, scale=(0.47, 1.32))
            elif role == "bluff":
                self.cluster(role, ["spire"], 3, 125, inner=36, scale=(0.7, 1.7))
            elif role == "grove":
                self.cluster(role, ["pine", "pine", "scrub", "rock"], 76, 65)
        if not self.net.water.is_empty and not self.wild:
            if "port" in self.centres:
                x, y = self.centres["port"]
                if self.net.coast and not self.net.quay:
                    self.add("crane", x, y - 41, "port", angle=-math.pi / 2)
                for _ in range(35):
                    if self.data.count["item_boat"] >= max(4, round(self.w / 93)):
                        break
                    bx = rng.uniform(0.04, 0.96) * self.w
                    by = (
                        rng.uniform(
                            *((0.01, 0.123) if self.net.coast else (0.392, 0.49))
                        )
                        * self.d
                    )
                    self.add(
                        "boat",
                        bx,
                        by,
                        "port",
                        water=True,
                        angle=rng.uniform(-0.62, 0.62),
                        scale=rng.uniform(0.9, 1.74),
                    )

    def facades(self):
        rng = self.rng
        n = self.net
        edges = list(n.edges)
        rng.shuffle(edges)
        edges.sort(key=lambda e: e["kind"] != "alley")
        budget = min(910, round(self.w * self.d / 490 * self.factor))
        built = 0
        for edge in edges:
            if built >= budget:
                break
            line = edge["line"]
            (x, y), (u, v) = line.coords[0], line.coords[-1]
            yaw = math.atan2(v - y, u - x)
            a, b = math.cos(yaw), math.sin(yaw)
            alley = edge["kind"] == "alley"
            for side in (-1, 1):
                pos = n.width * 0.55 + 3
                while pos + 4 < line.length - n.width * 0.6:
                    centre = (x + a * pos, y + b * pos)
                    role = self.nearest(*centre)
                    zone = self.zones[role]
                    dist = math.dist(self.centres[role], centre)
                    if role in ("port", "industry"):
                        types = ["warehouse", "warehouse", "shop", "apartment"]
                    elif role in ("market", "station") and dist < 76:
                        types = [
                            "market",
                            "shop",
                            "market",
                            "neonBlock" if self.neon else "apartment",
                        ]
                    elif role == "core" and dist < min(self.w, self.d) * 0.24:
                        types = ["tower", "tower", "tower", "shop", "apartment"]
                    else:
                        types = ["apartment", "shop", "apartment", "shop", "apartment"]
                    if self.neon:
                        types = [
                            {"tower": "neonTower", "shop": "neonBlock"}.get(k, k)
                            for k in types
                        ]
                        if role != "industry" and dist > 75:
                            types.extend(["neonTower", "neonBlock"])
                    if alley and (role == "market" or self.neon):
                        types = [
                            "market",
                            "market",
                            "neonBlock" if self.neon else "shop",
                        ]
                    key = rng.choice(types)
                    variant = rng.randrange(3)
                    scale = rng.uniform(0.87, 1.15)
                    w, d, h = self.prototype(key, variant)
                    height = rng.uniform(0.85, 1.12)
                    if "ower" in key:
                        scale *= rng.uniform(0.90, 1.23)
                        height *= min(1.05, zone["intensity"]) * (
                            0.82 if dist > 115 else 1.02
                        )
                    elif key == "apartment":
                        height *= zone["intensity"]
                    scale, height = construction_scale(key, variant, scale, height)
                    inset = (
                        edge["width"] / 2
                        + d * 0.5 * scale
                        + (rng.uniform(1.6, 3.0) if alley else rng.uniform(4, 7.0))
                    )
                    mid = pos + w * 0.5 * scale
                    cx = x + a * mid - b * side * inset
                    cy = y + b * mid + a * side * inset
                    if mid > line.length - 3:
                        break
                    if (
                        role in ("square", "park") and dist < 38
                    ) or rng.random() > 0.94 * self.factor:
                        pos += rng.uniform(5, 12)
                        continue
                    ident = self.add(
                        key,
                        cx,
                        cy,
                        role,
                        v=variant,
                        angle=yaw + (math.pi if side < 0 else 0),
                        scale=scale,
                        height=height,
                        accent=zone["signature"] if rng.random() < 0.72 else None,
                    )
                    if ident:
                        built += 1
                        pos += w * scale + rng.uniform(0.88, 3.7)
                    else:
                        pos += 5.5
        # Additional detached buildings on deep lots face the nearest street.
        for _ in range(int(budget * 2.75)):
            if built >= budget:
                break
            x, y = rng.uniform(13, self.w - 13), rng.uniform(13, self.d - 13)
            role = self.nearest(x, y)
            if (
                role in ("square", "market", "park")
                and math.dist((x, y), self.centres[role]) < 57
            ):
                continue
            kind = (
                "warehouse"
                if role == "industry"
                else rng.choice(["neonBlock", "neonTower", "apartment"])
                if self.neon
                else rng.choice(["tower", "tower", "apartment"])
                if role == "core"
                else rng.choice(["apartment", "shop"])
            )
            if self.add(
                kind,
                x,
                y,
                role,
                angle=rng.choice([0, math.pi / 2, math.pi, -math.pi / 2]),
                height=rng.uniform(0.74, 1.09),
                pad=1.55,
            ):
                built += 1

    def street(self):
        n = self.net
        rng = self.rng
        edges = list(n.edges)
        rng.shuffle(edges)
        if not self.wild:
            from .public import street_kit

            street_kit(self)
            for role, point in self.centres.items():
                self.cluster(role, ["directory", "planter", "planter"], 8, 25, inner=11)
        for e in edges:
            line = e["line"]
            if self.wild:
                for j in range(int(line.length / 14)):
                    p = line.interpolate((j + 0.25) * 14)
                    q = line.interpolate(min((j + 0.25) * 14 + 0.5, line.length))
                    angle = math.atan2(q.y - p.y, q.x - p.x)
                    kind = rng.choice(
                        ["rock", "scrub", "scrub", "cactus", self.trees, "rock"]
                    )
                    r = (e["width"] * 0.5 + rng.uniform(2, 9)) * rng.choice([-1, 1])
                    self.add(
                        kind,
                        p.x - r * math.sin(angle),
                        p.y + r * math.cos(angle),
                        "nature",
                        angle=angle,
                        scale=rng.uniform(0.58, 1.38),
                    )
                continue
            if len(self.units) > 2520:
                break
            if e["kind"] == "alley":
                continue
            a, b = line.coords
            theta = math.atan2(b[1] - a[1], b[0] - a[0])
            for side in (-1, 1):
                for i in range(max(1, int(line.length / 13))):
                    if len(self.units) >= 2600:
                        break
                    t = 11.7 + 13 * i
                    if t > line.length - 8:
                        continue
                    x, y = line.interpolate(t).coords[0]
                    k = (
                        "signal"
                        if i == 0 and e["kind"] == "avenue"
                        else ("neonLamp" if self.neon else "lamp")
                        if i % 3 == 0
                        else rng.choice(
                            [
                                "neonCar" if self.neon else "car",
                                "bench",
                                self.trees,
                                "stall" if self.neon else "car",
                                self.trees,
                                "planter",
                                "directory",
                            ]
                        )
                    )
                    for retry in range(3):
                        offset = side * (
                            e["width"] / 2
                            + 1.8
                            + (2.9 if k in ("palm", "pine", "oak") else 0)
                            + retry * 0.89
                        )
                        if self.add(
                            k,
                            x - math.sin(theta) * offset,
                            y + math.cos(theta) * offset,
                            angle=theta + (0 if side > 0 else math.pi),
                            scale=0.82 if k == self.trees else 1,
                            pad=0.05,
                        ):
                            break

    def countryside(self):
        rng = self.rng
        from . import ridges

        ridges.build(self)
        from . import trails

        trails.decorate(self)
        for _ in range(18):
            self.cluster(
                "nature",
                ["rock", "rock", "scrub", "cactus", "spire"],
                8,
                60,
                around=(rng.uniform(0, self.w), rng.uniform(0, self.d)),
                scale=(0.7, 1.45),
            )
        for k in range(int(24 * self.factor)):
            loc = (rng.uniform(0.05, 0.95) * self.w, rng.uniform(0.09, 0.95) * self.d)
            self.cluster(
                "nature",
                ["pine", "pine", "pine", "scrub", "rock"],
                rng.randint(13, 41),
                rng.uniform(23, 65),
                around=loc,
                scale=(0.72, 1.42),
            )

    def populate(self):
        from .frontage import pave

        self.landmarks()
        if self.net.custom:
            from .plaza import furnish

            furnish(self)
        pave(self)
        if self.net.custom:
            from .ensemble import arrange

            arrange(self)
            self.check()
            return
        self.yards()
        if self.wild:
            self.countryside()
        else:
            self.facades()
        self.street()
        n = self.net
        rng = self.rng
        for _ in range(1100 if self.wild else 354):
            x, y = rng.random() * n.w, rng.random() * n.d
            if self.wild:
                k = rng.choice(
                    ["cactus", "rock", "scrub", "scrub", "scrub", self.trees, "rock"]
                )
            else:
                k = rng.choice([self.trees, self.trees, "scrub", "bench"])
            self.add(
                k,
                x,
                y,
                "nature",
                angle=rng.uniform(0, TURN),
                scale=rng.uniform(0.55, 1.34),
                pad=0.5,
            )
        self.check()

    def terrain(self):
        return ground.build(self.data, self.net, self.art)

    def finalize(self, recipe):
        from wb.common import canonical, digest
        from wb.composition.surfaces import bind

        from . import VERSION
        from .network import polygons as ground_polygons

        n = self.net
        value = self.data.scene()
        game = dict(
            version=VERSION,
            name=self.plan["name"],
            theme=self.plan["theme"],
            sizeM=self.plan["size"],
            time=self.plan["time"],
            routes=n.routes,
            roads=n.road_rows,
            water=[
                [[round(x, 4), round(y, 4)] for x, y in poly.exterior.coords]
                for poly in ground_polygons(n.water)
            ],
            places=list(self.places.values()),
            spawnM=next(iter(self.places.values()))["pointM"],
            verticalProfileM=[[level, n.height(level)] for level in n.levels],
            units="m",
            axes="RH ENU X east, Y north, Z up",
            limits="静态室外场景，路线为预览中心线，未生成角色、车辆模拟、建筑室内、任务或引擎导航烘焙。",
        )
        cfg = value.data["settings"]
        if self.net.custom:
            cfg["mapProgram"] = dict(
                version="MapProgram-1",
                units="m",
                axes=game["axes"],
                setting=self.plan.get("setting"),
                court=self.court,
                districts=[
                    dict(
                        role=role,
                        object=key,
                        sizeM=[round(v, 3) for v in self.units[key]["size"]],
                        proposedM=self.zones[role]["sizeM"],
                        source=program.source(self.zones[role]),
                        unresolved=self.zones[role].get("unresolved", []),
                    )
                    for role, key in self.sites.items()
                ],
                limits="编译时的室外用地、主体和步行轴线记录。后续编辑以实际网格和路线复核为准。",
            )
        cfg.update(
            generator=VERSION,
            layoutRef=digest(canonical(recipe)),
            gameMap=game,
            parametric=recipe,
            lighting={"day": "day", "night": "night", "sunset": "dusk"}[
                self.plan["time"]
            ],
            limits=game["limits"],
        )
        bind(value)
        return value
