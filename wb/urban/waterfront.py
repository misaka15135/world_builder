"""Waterfront-1. Static quays and craft, WIR-C2 local ENU metres and radians."""

import math
import re

import numpy as np
import shapely as sh

from wb.common import fields, number, require, uid
from wb.occupancy import count
from wb.parametric.kit import Mesh

from . import civil, ferry, site

BRIEF = """根据 intent 独立提取水陆交界设施和真正位于水面的船舶。只返回 {"water":"any","zone":"free","items":[{"name":"原文名词","quote":"连续原文","kind":"pier","count":1}]}。
只收用户点名的设施。若无独立设施 items 为空。kind 选 pier（仅单岸码头、靠泊栈台）、ferry（明确渡运往来的内河渡口或过河渡点，每处含两岸登陆和一艘渡船，water 必须为 river，不重复报船和岸台）、boat（船只）。每类同名合并一行，name 逐字摘录，quote 要含名称及其明确的数量，count 为正整数，未指定时按语境合理估计。不能把船屋、造船厂、港区名称、桥梁、浮台、泛称交通或否定要求当设施。不要用岸上船台代替水里的船。water 按原文实际水体选 river 内陆流动水道（含窄溪、人工水道）、shore 开阔岸线、any 未指定。即使 items 为空，adjacent 临水选址也要判断水体类型。zone 仅当明确要求设施方位时选 east west north south center，其余 free。"""
DESIGN = """你是滨水设施建造 E。根据原话、岸线、时代和用途独立设计当前 item。只返回 {"form":"pier","lengthM":12,"beamM":2.6,"body":"walnut","accent":"linen"}。pier 为桩基栈台，ferry 的 form 填 ferry，尺寸按单艘木渡船，船型选 sail 带三角帆、open 敞篷划艇、cabin 舱船。明确要求帆船选 sail。长度 5–24 米，船宽或栈台宽 1.5–4 米，长宽比至少 2.5。内河较窄时可缩小，按小型近岸设施设计。材质限 oak walnut stone iron navy teal brick ivory linen white，传统船应选木船身，accent 为帆、舱顶或饰边。"""
MATERIALS = {
    "oak",
    "walnut",
    "stone",
    "iron",
    "navy",
    "teal",
    "brick",
    "ivory",
    "linen",
    "white",
}
ZONES = {
    "free": (0.5, 0.5),
    "center": (0.5, 0.5),
    "east": (0.9, 0.5),
    "west": (0.1, 0.5),
    "north": (0.5, 0.9),
    "south": (0.5, 0.1),
}


CROSSING = """ 另加 crossing。仅当明确需要横跨内河供通行的桥时，water 填 river，crossing 填 {"name":"原文中的桥名或名词","material":"auto"}，材质明确指定石或木才填 stone 或 oak。其他情况 crossing 为 null。桥头建筑、含桥的地名、栈台、水壕门桥和跨街通道均不算内河桥。跨河通行由路网负责，不得列入 adjacent 或 items。"""


def check(r, text):
    fields(
        r,
        "water zone items"
        + "".join(" " + k for k in ("adjacent", "crossing") if k in r),
    )
    if r.get("crossing") is not None:
        crossing = r["crossing"]
        fields(crossing, "name material")
        name = crossing["name"]
        require(
            r["water"] == "river"
            and isinstance(name, str)
            and 0 < len(name.strip()) <= 32
            and name in text
            and crossing["material"] in ("stone", "oak", "auto"),
            "跨河通行需指定 river 并摘录原文桥名，材质选 stone、oak 或 auto",
        )
    names = r.get("adjacent", [])
    require(
        isinstance(names, list)
        and len(names) <= 12
        and all(
            isinstance(n, str) and 0 < len(n.strip()) <= 32 and n in text for n in names
        ),
        "adjacent 仅摘录明确临水的岸上建筑名称",
    )
    items = r["items"]
    require(
        r["water"] in ("river", "shore", "any")
        and isinstance(r["zone"], str)
        and r["zone"] in ZONES
        and isinstance(items, list)
        and len(items) <= 8,
        "核对水域、方位和设施清单",
    )
    seen = set()
    for item in items:
        fields(item, "name quote kind count")
        name, quote = item["name"], item["quote"]
        require(
            isinstance(name, str)
            and 0 < len(name.strip()) <= 24
            and isinstance(quote, str)
            and name in quote
            and quote in text
            and len(quote) <= 160
            and item["kind"] in ("pier", "boat", "ferry")
            and (item["kind"] != "ferry" or r["water"] == "river")
            and type(item["count"]) is int
            and 1 <= item["count"] <= 200
            and name not in seen,
            "必须逐字摘录设施名称及其连续引文，合并同名设施，数量 1–200",
        )
        seen.add(name)
        literal = re.search(
            r"([0-9一二三四五六七八九十两]+)\s*(?:艘|条|座|个|处|只)\s*"
            + re.escape(name),
            text,
        )
        if literal and count(literal[1]):
            require(
                item["count"] == count(literal[1]) and literal[0] in quote,
                "保留原文数量并将数量一起摘录",
            )
    require(ferry.count(r) <= 5, "独立内河渡运最多5处")
    return r if items or names or r.get("crossing") else None


def land_only(brief, rows):
    """Only an exact duplicate can be reassigned without re-planning the landmark."""
    crossing = (brief or {}).get("crossing")
    if not crossing:
        return rows
    return [
        a for a in rows if not isinstance(a, dict) or a.get("name") != crossing["name"]
    ]


def beside(plan, name):
    return any(n in name for n in plan.get("waterfront", {}).get("adjacent", []))


def needs_water(brief):
    """A berth requires water. A location preference alone cannot create a sea."""
    return bool(brief and (brief["items"] or brief["water"] != "any"))


def compatible(brief, landmarks):
    if not brief:
        return
    require(
        landmarks == land_only(brief, landmarks),
        "跨河桥已由路网建造，不得重复占用陆地地块",
    )
    for item in brief["items"]:
        for landmark in landmarks:
            label = landmark["name"]
            require(
                not label.endswith(item["name"])
                and not (
                    item["kind"] == "boat"
                    and item["name"] in label
                    and label.endswith("船台")
                ),
                "滨水设施已由独立区域负责，不得作为陆地建筑重复申报：" + label,
            )


def detail(r, item):
    fields(r, "form lengthM beamM body accent")
    require(
        r["form"]
        in (
            (item["kind"],)
            if item["kind"] in ("pier", "ferry")
            else ("sail", "open", "cabin")
        )
        and number(r["lengthM"], 5, 24)
        and number(r["beamM"], 1.5, 4)
        and r["lengthM"] >= r["beamM"] * 2.5
        and all(
            isinstance(r[k], str) and r[k] in MATERIALS for k in ("body", "accent")
        ),
        "核对设施类型、长宽比例与材质",
    )
    return r


def design(run, propose, root, text, brief, terrain):
    out = []
    for i, item in enumerate(brief["items"]):
        task = run.part(root, "world", f"water{i}", "滨水设施 · " + item["name"])
        recipe = propose(
            run,
            "E",
            "build",
            DESIGN,
            dict(
                intent=text,
                item=item,
                water=brief["water"],
                widthM=terrain["waterM"],
                site=terrain["site"]["kind"],
            ),
            lambda r, item=item: detail(r, item),
            task,
            recovery_title="E · " + item["name"],
        )
        run.deliver(task, task.brief(), {next(iter(task.scope)): recipe}, uid())
        out.append(dict(item, **recipe))
    return out


def hull(recipe, length, beam, height):
    """Flared hull with tapered bow. The bottom cap touches the water datum."""
    m = Mesh()
    body, accent = recipe["body"], recipe["accent"]
    outline = [
        (-0.5, -0.27),
        (-0.32, -0.46),
        (0.15, -0.5),
        (0.36, -0.32),
        (0.5, 0),
        (0.36, 0.32),
        (0.15, 0.5),
        (-0.32, 0.46),
        (-0.5, 0.27),
    ]
    n = len(outline)
    gunwale = min(1.65, beam * 0.41)
    rings = [
        [(length * x * s, beam * y * s, z) for x, y in outline]
        for s, z in ((0.72, 0), (0.97, gunwale * 0.66), (1, gunwale))
    ]
    vertices = sum(rings, [])
    faces = []
    for off in (0, n):
        for i in range(n):
            a, b = i + off, (i + 1) % n + off
            faces.extend([(a, b, b + n), (a, b + n, a + n)])
    for i in range(1, n - 1):
        faces.extend([(0, i + 1, i), (2 * n, 2 * n + i, 2 * n + i + 1)])
    m.add(body, vertices, faces)
    for i, v in enumerate(rings[-1]):
        m.beam("oak", v, rings[-1][i - 1], 0.09)
    for x in (-0.32, -0.1, 0.1, 0.28):
        m.box("oak", (x * length, 0, gunwale + 0.055), (0.2, beam * 0.64, 0.11))
    if recipe["form"] == "sail":
        h = min(height - 0.3, length * 0.85)
        m.rod("walnut", (0, 0, gunwale), (0, 0, h), 0.09, 8, 0.045)
        m.profile(
            accent,
            [
                (-length * 0.4, gunwale + 0.34),
                (-0.12, gunwale + 0.34),
                (-0.12, h - 0.16),
            ],
            0,
            0.055,
        )
        m.profile(
            "ivory",
            [(0.13, gunwale + 0.42), (length * 0.4, gunwale + 0.42), (0.13, h * 0.79)],
            0,
            0.05,
        )
        m.beam(
            "walnut", (-length * 0.41, 0, gunwale + 0.28), (0, 0, gunwale + 0.28), 0.11
        )
        m.rod("linen", (0, 0, h), (length * 0.45, 0, gunwale), 0.025, 5)
    elif recipe["form"] == "cabin":
        w = length * 0.39
        m.box("oak", (-length * 0.11, 0, gunwale + 0.54), (w, beam * 0.64, 1.08))
        for side in (-1, 1):
            for k in range(3):
                m.box(
                    "glass",
                    (
                        -length * 0.11 + (k - 1) * w * 0.27,
                        side * beam * 0.322,
                        gunwale + 0.68,
                    ),
                    (w * 0.18, 0.045, 0.39),
                )
        m.box(
            accent, (-length * 0.11, 0, gunwale + 1.17), (w + 0.25, beam * 0.77, 0.18)
        )
    else:
        for sign in (-1, 1):
            m.beam(
                accent,
                (-length * 0.38, sign * beam * 0.29, gunwale + 0.15),
                (length * 0.3, sign * beam * 0.2, gunwale + 0.15),
                0.082,
            )
    return m


def pier(recipe, length, beam, reach, deck):
    m = Mesh()
    wood = recipe["body"]
    # Local y points out to water. The shore is at y=0.
    start = 0.65
    n = math.ceil(length / 0.48)
    for i in range(n):
        m.box(
            wood,
            ((i + 0.5) * length / n - length / 2, start + beam / 2, deck - 0.09),
            (length / n - 0.014, beam, 0.18),
        )
    m.box(
        wood, (0, (start - reach) / 2, deck - 0.09), (2.1, start + reach + 0.04, 0.18)
    )
    for y in (start + 0.25, start + beam - 0.25):
        m.box("walnut", (0, y, deck - 0.26), (length, 0.2, 0.21))
        for x in np.linspace(
            -length / 2 + 0.33, length / 2 - 0.33, max(2, math.ceil(length / 3))
        ):
            if y < start + beam / 2 and abs(x) < 1.15:
                continue
            m.rod("walnut", (x, y, 0), (x, y, deck + 0.32), 0.125, 8)
            m.rod(recipe["accent"], (x, y, deck + 0.32), (x, y, deck + 0.43), 0.146, 8)
    return m


def stations(water, land, roads, target, reach, plateau, blocked):
    """Sample both banks. Reject the artificial edges where the map cuts water."""
    points = []
    for line in sh.get_parts(water.boundary.intersection(land.buffer(-3))):
        if line.length < 4:
            continue
        for s in np.arange(1.8, line.length - 1.7, max(3.5, line.length / 180)):
            p = np.array(line.interpolate(s).coords[0])
            u = np.array(line.interpolate(s + 1.5).coords[0]) - np.array(
                line.interpolate(s - 1.5).coords[0]
            )
            if np.linalg.norm(u) < 1:
                continue
            u /= np.linalg.norm(u)
            v = np.array([-u[1], u[0]])
            if not water.contains(sh.Point(p + v * 0.6)):
                u, v = -u, -v
            if not water.contains(sh.Point(p + v * 0.6)):
                continue
            start = sh.Point(p - v * reach)
            if not plateau.covers(start) or water.distance(start) < reach - 0.3:
                continue
            approach = None
            dist = 0
            if not roads.is_empty:
                direct = sh.shortest_line(start, roads)
                dist = direct.length
                if dist < 0.2:
                    approach = []
                elif (
                    dist <= 85
                    and not blocked.query(
                        direct.buffer(1.15), predicate="intersects"
                    ).size
                    and not water.intersects(direct.buffer(1))
                ):
                    approach = [list(q) for q in direct.coords]
                else:
                    dist += 180
            points.append((dist + np.linalg.norm(target - p) * 0.18, p, u, v, approach))
    return sorted(points, key=lambda a: a[0])


def rectangle(p, u, v, left, right, low, high):
    return sh.Polygon(
        [
            p + x * u + y * v
            for x, y in ((left, low), (right, low), (right, high), (left, high))
        ]
    )


def berth(choices, water, blocked, used, quay, boats, reach):
    """Fit a continuous frontage, then reduce batch size without changing the inventory."""
    for n in range(len(boats), -1, -1):
        if not n and not quay:
            continue
        for scale in (1, 0.8, 0.63):
            sizes = [
                (b, max(4.2, b["lengthM"] * scale), max(1.35, b["beamM"] * scale))
                for b in boats[:n]
            ]
            span = sum(l + 0.9 for _, l, _ in sizes)
            length = max(span, quay["lengthM"] * scale if quay else 0, 5)
            beam = max(1.5, quay["beamM"] * scale) if quay else 0
            start = 0.65 + beam + (0.45 if quay else 0)
            end = start + max((b for _, _, b in sizes), default=0)
            for _, p, u, v, link in choices:
                wet = rectangle(
                    p, u, v, -length / 2 - 0.13, length / 2 + 0.13, 0.42, end + 0.25
                )
                if not water.covers(wet):
                    continue
                area = wet
                if quay:
                    walk = rectangle(p, u, v, -1.15, 1.15, -reach - 0.1, 0.8)
                    area = wet.union(walk)
                if blocked.query(area, predicate="intersects").size or any(
                    area.distance(a) < 1.0 for a in used
                ):
                    continue
                placements = []
                x = -span / 2
                for boat, l, b in sizes:
                    placements.append(
                        (boat, l, b, p + (x + (l + 0.9) / 2) * u + (start + b / 2) * v)
                    )
                    x += l + 0.9
                used.append(area)
                return p, u, link, length, beam, placements
    return None


def working_face(net, size, x, y, depth):
    """Face the nearer bank using only a half-turn to retain plot clearances."""
    bounds = sh.box(0, 0, *size[:2])
    water = civil.river(net, bounds)
    if water.is_empty:
        return 0
    north = sh.distance(sh.Point(x, y + depth / 2), water)
    south = sh.distance(sh.Point(x, y - depth / 2), water)
    return math.pi if north < south else 0


def layout(w, source):
    """Allocate actual water only. A failed request remains visible as a shortfall."""
    brief = source["plan"]["waterfront"]
    net = source.get("settlement") or source["relief"]
    traditional = bool(source.get("settlement"))
    width, depth, height = w.size
    land = sh.box(0, 0, width, depth)
    t = net["terrain"]
    water = civil.river(net, land)
    sea = site.sea(t, width, depth)
    if brief["water"] == "shore":
        water = sea
    elif brief["water"] == "river":
        water = water.difference(sea)
    water = sh.set_precision(water, 0.002)
    sh.prepare(water)
    quay_rows = [
        r
        for r in source["waterDesign"]
        if r["kind"] == "pier"
        for _ in range(r["count"])
    ]
    boats = [
        r
        for r in source["waterDesign"]
        if r["kind"] == "boat"
        for _ in range(r["count"])
    ]
    ferries = [
        r
        for r in source["waterDesign"]
        if r["kind"] == "ferry"
        for _ in range(r["count"])
    ]
    datum = -0.85 if traditional else -1.21
    evidence = dict(
        version="Waterfront-1",
        waterlineM=datum,
        requested=dict(pier=len(quay_rows), boat=len(boats)),
        instances=[],
    )
    if ferries:
        evidence.update(ferries=len(ferries), service="Ferry-1")
    if water.is_empty or source.get("omitBerths"):
        return evidence
    if ferries and traditional:
        ferry.place(w, ferries, net, water, evidence, source)
        if not boats and not quay_rows:
            return evidence
    reach = 2.55 if traditional else 4.1
    roads = []
    obstacles = []
    for pos in source.get("excludedBanksM", []):
        obstacles.append(sh.Point(pos).buffer(12))
    for road in net["roads"]:
        line = sh.LineString([q[:2] for q in road["pointsM"]])
        shape = line.buffer(road["widthM"] / 2)
        if traditional:
            roads.append(shape.difference(water.buffer(1.5)))
        else:
            obstacles.append(shape.buffer(2.5))
    for bridge in net.get("bridges", []) + net.get("ferryRoutes", []):
        if "ends" in bridge:
            obstacles.append(
                sh.LineString(bridge["ends"]).buffer(bridge["widthM"] / 2 + 1.6)
            )
    for o, _, _ in w.specs.values():
        if not o["kind"].startswith("item_"):
            continue
        tr = o["transform"]
        x, y, _ = tr["translationM"]
        dx, dy, _ = tr["scale"]
        angle = 2 * math.atan2(*tr["rotationXyzw"][2:])
        u = np.array([math.cos(angle), math.sin(angle)])
        obstacles.append(
            rectangle(
                np.array([x, y]),
                u,
                np.array([-u[1], u[0]]),
                -dx / 2 - 0.8,
                dx / 2 + 0.8,
                -dy / 2 - 0.8,
                dy / 2 + 0.8,
            )
        )
    for bounds in net.get("plazas", []):
        obstacles.append(sh.box(*bounds))
    blocked = sh.STRtree(obstacles)
    plateau = (
        land.buffer(-min(width, depth) * 0.061) if traditional else land.buffer(-2)
    )
    if net.get("radiusM"):
        plateau = sh.Point(width / 2, depth / 2).buffer(net["radiusM"] - 14)
    target = np.array(ZONES[brief["zone"]]) * [width, depth]
    choices = stations(
        water, land, sh.union_all(roads), target, reach, plateau, blocked
    )
    used = []
    if traditional:
        net["quayLinks"] = []
    for j in range(max(1, min(len(quay_rows), 6))):
        quay = quay_rows[j] if quay_rows else None
        number_here = min(
            12, math.ceil(len(boats) / max(1, min(6, len(quay_rows)) - j))
        )
        fit = berth(choices, water, blocked, used, quay, boats[:number_here], reach)
        if not fit:
            continue
        p, u, link, length, beam, placements = fit
        yaw = math.atan2(u[1], u[0])
        parent = w.group("group_water" + str(j), "滨水设施 " + str(j + 1))

        def register(kind, recipe, mesh, pos, l, b, parent=parent, yaw=yaw, **details):
            key = "berth_" + str(len(evidence["instances"]))
            w.define(key, mesh)
            ident = w.put(
                key,
                [float(pos[0]), float(pos[1]), datum + 0.00001],
                parent,
                yaw=yaw,
                name=recipe["name"],
                kind="item_" + kind,
            )
            evidence["instances"].append(
                dict(
                    id=ident,
                    kind=kind,
                    name=recipe["name"],
                    form=recipe["form"],
                    lengthM=round(l, 3),
                    beamM=round(b, 3),
                    originM=np.round(pos, 4).tolist(),
                    bearingRad=round(yaw, 6),
                    **details,
                )
            )
            return ident

        wharf = None
        if quay:
            if traditional and link:
                net["quayLinks"].append(link)
            wharf = register(
                "pier",
                quay,
                pier(quay, length, beam, reach, 0.25 - datum),
                p,
                length,
                beam,
                access=("street" if link is not None else "bank")
                if traditional
                else "promenade",
                approachM=link or [],
            )
        for boat, l, b, pos in placements:
            register("vessel", boat, hull(boat, l, b, height), pos, l, b, pierId=wharf)
        del boats[: len(placements)]
    return evidence


def verify(cfg, objects, vertices):
    """Validate transformed vertices on reload, including edits of a parent group."""
    from wb.scene import Conflict

    source = cfg["parametric"]
    receipt = source["waterEvidence"]
    width, depth, _ = cfg["sizeM"]
    net = source.get("settlement") or source["relief"]
    water = civil.river(net, sh.box(0, 0, width, depth))
    expected = {r["id"]: r for r in receipt["instances"]}
    actual = {
        key for key, o in objects.items() if o["kind"] in ("item_pier", "item_vessel")
    }
    require(set(expected) == actual, "滨水设施记录与实际实例不符")
    footprints = {}
    for key, row in expected.items():
        v = vertices[key]
        foot = sh.convex_hull(sh.multipoints(v[:, :2]))
        footprints[key] = foot
        require(objects[key]["kind"] == "item_" + row["kind"], "滨水设施类型不符")
        if abs(v[:, 2].min() - receipt["waterlineM"]) > 0.001:
            raise Conflict("WATERLINE", [key])
        if row["kind"] == "vessel":
            if not water.covers(foot):
                raise Conflict("VESSEL_ON_LAND", [key])
        elif not water.intersects(foot) or water.covers(foot):
            raise Conflict("PIER_DISCONNECTED", [key])
    for key, row in expected.items():
        pier_id = row.get("pierId")
        if row.get("form") == "paired":
            ferry.verify(row, net, water, vertices[key], expected, footprints)
        if pier_id and (
            pier_id not in footprints
            or footprints[key].distance(footprints[pier_id]) > 1
        ):
            raise Conflict("BERTH_GAP", [key])


def shortages(receipt):
    if not receipt:
        return []
    labels = {"boat": ("vessel", "船只"), "pier": ("pier", "码头")}
    notes = []
    for key, (kind, label) in labels.items():
        need = receipt["requested"][key]
        actual = sum(
            r["kind"] == kind and "route" not in r for r in receipt["instances"]
        )
        if actual < need:
            notes.append(f"{label}仅完成 {actual}/{need}，岸线或净空不足")
    if receipt.get("ferries"):
        actual = sum(r["form"] == "scow" for r in receipt["instances"])
        if actual < receipt["ferries"]:
            notes.append(
                f"渡运仅完成 {actual}/{receipt['ferries']}，需非环墙步行聚落、可用的两岸和足够宽的水道"
            )
    return notes
