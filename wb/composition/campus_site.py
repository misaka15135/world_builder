"""CampusSite-1. Level public grounds in right-handed WIR ENU metres.

The site owns its pedestrian surfaces, planting and outdoor furniture.
Footprints and building identities belong to the approved composition.
"""

import math
import random
from collections import Counter
from dataclasses import dataclass

import shapely as sh

from wb.game_map.props import SIZES, prop
from wb.parametric.kit import Mesh
from wb.urban.civil import extrude

from . import campus_paths
from .courts import planting
from .plan import bounds
from .streetscape import bed


def _paving(land, occupied, gate, paths, landings):
    strips = [line.buffer(span / 2, quad_segs=5) for line, span in paths]
    if strips:
        landings.append(sh.box(gate[0] - 6, 0, gate[0] + 6, 7))
        landings.append(sh.Point(gate[0], 8).buffer(5.9, quad_segs=9))
    paved = (
        sh.union_all(strips + landings)
        .buffer(0.67, quad_segs=3)
        .buffer(-0.67, quad_segs=3)
    )
    return land.intersection(paved).difference(occupied)


def _ground(w, site, palette, paved, apron, gate, fronts, green, rng):
    """Separate turf, edge bands, aprons and walks into flush solids at z=0."""
    width, depth, _ = w.size
    land = sh.box(0, 0, width, depth)
    trim = land.intersection(paved.buffer(0.24, quad_segs=3))
    edging = trim.difference(paved)
    apron = apron.intersection(paved)
    field = land.difference(trim)
    backing = Mesh()
    backing.box(
        "loam" if green else "slate",
        (width / 2, depth / 2, -0.154),
        (width, depth, 0.2),
    )

    def fill(material, polygon):
        if polygon.area > 0.001:
            extrude(backing, material, polygon, -0.054, 0)

    if green:
        groves = []
        for _ in range(min(60, 4 + round(width * depth / 850))):
            x, y = rng.uniform(0, width), rng.uniform(0, depth)
            r = min(18, min(width, depth) * 0.115) * rng.uniform(0.48, 1.2)
            groves.append(
                sh.LineString(
                    [(x - r * 0.66, y), (x, y + r * 0.37), (x + r, y + 0.21 * r)]
                ).buffer(r * 0.55, quad_segs=4)
            )
        beds = field.intersection(sh.union_all(groves))
        fill("turf", beds)
        field = field.difference(beds)
    fill("sward" if green else "sand" if site["surface"] == "sand" else "stone", field)
    paving = palette.get("floor")
    if paving not in ("paving", "limestone", "stone", "gray", "slate", "brick", "sand"):
        paving = "paving"
    fill("slate" if paving != "slate" else "stone", edging)
    fill(paving, paved.difference(apron))
    if not apron.is_empty:
        # Concentric paving and inlaid bands make the main point of arrival
        # visible from above without adding a step in the pedestrian route.
        arrival = [(sh.Point(gate[0], 8), 4.8)]
        if fronts and fronts[0].width >= 22:
            radius = min(7.8, fronts[0].width * 0.19)
            arrival.append((sh.Point(*fronts[0].approach(radius)), radius - 0.76))
        for center, radius in arrival:
            if not apron.covers(center.buffer(radius + 0.1)):
                continue
            ring = center.buffer(radius, quad_segs=9).difference(
                center.buffer(radius - 0.42, quad_segs=9)
            )
            diamond = center.buffer(radius * 0.52, quad_segs=1).difference(
                center.buffer(radius * 0.4, quad_segs=1)
            )
            inlay = ring.union(diamond)
            fill("brick", inlay)
            apron = apron.difference(inlay)
    fill("limestone" if paving != "limestone" else "paving", apron)
    w.define("ground", backing)
    w.put("ground", (0, 0, 0), "site", kind="floor", name="园地、步道与入口前场")


def _portal(palette):
    """Open canopy, 8.8 m clear, with side screens set back from the gate."""
    m = Mesh()
    cladding = palette.get("wall")
    if cladding not in ("brick", "stone", "ivory", "cream", "paving", "ash", "clay"):
        cladding = "brick"
    for side in (-1, 1):
        x = side * 4.95
        m.box("stone", (x, 0, 0.21), (1.16, 2.85, 0.42))
        m.box(cladding, (x, 0, 2.18), (0.96, 2.55, 3.56))
        for i in range(7):
            m.box("limestone", (x, 0, 0.65 + i * 0.48), (1.01, 2.61, 0.067))
        m.box("bronze", (x, -1.33, 2.09), (0.64, 0.125, 2.47))
        m.box("opal", (x, -1.42, 2.22), (0.26, 0.085, 1.8))
    m.box("slate", (0, 0, 4.01), (12.82, 3.52, 0.36))
    m.box("limestone", (0, 0, 4.31), (13.17, 3.86, 0.24))
    m.box("bronze", (0, 0, 4.55), (13.47, 4.03, 0.24))
    for i in range(-7, 8):
        m.box("oak", (0.55 * i, 0, 3.78), (0.12, 3.48, 0.18))
    m.box("teal", (0, -1.94, 4.07), (7.8, 0.19, 0.72))
    for x in (-3.67, 0, 3.67):
        m.box("brass", (x, -2.05, 4.07), (0.31, 0.054, 0.31), math.pi / 4)
    return m


def _boundary(w, gate, clear, entry, palette):
    width, depth, _ = w.size
    x = gate[0]
    portal = entry is not None
    if portal:
        w.define("grounds_gate", _portal(palette))
        w.put(
            "grounds_gate", (x, 2.25, 0), "site", kind="grounds_gate", name="开放式门廊"
        )
    margin = 6.95 if portal else 3.95
    # Keep the gate gap open even when the parcel cannot fit a full canopy.
    segments = [
        ((0.5, 0.36), (x - margin, 0.36)),
        ((x + margin, 0.36), (width - 0.5, 0.36)),
        ((0.5, depth - 0.36), (width - 0.5, depth - 0.36)),
        ((0.36, 0.68), (0.36, depth - 0.68)),
        ((width - 0.36, 0.68), (width - 0.36, depth - 0.68)),
    ]
    fence = Mesh()
    runs = []
    for a, b in segments:
        if a[0] > b[0] or a[1] > b[1]:
            continue
        edge = sh.LineString([a, b]).difference(clear.buffer(0.46, quad_segs=2))
        for part in sh.get_parts(edge):
            if part.length < 1.8:
                continue
            rot = math.pi / 2 if a[0] == b[0] else 0
            runs.append(part.buffer(0.31, cap_style="square"))
            mid = part.interpolate(0.5, normalized=True)
            fence.box("stone", (mid.x, mid.y, 0.19), (part.length, 0.28, 0.38), rot)
            for z in (0.58, 1.36, 1.54):
                fence.box("iron", (mid.x, mid.y, z), (part.length, 0.087, 0.082), rot)
            count = min(80, math.ceil(part.length / 4.7))
            for j in range(count + 1):
                p = part.interpolate(j / count, normalized=True)
                fence.box("brick", (p.x, p.y, 0.82), (0.37, 0.37, 1.64))
                fence.box("limestone", (p.x, p.y, 1.695), (0.46, 0.46, 0.115))
            for i in range(count * 6):
                if i % 6:
                    p = part.interpolate(i / (count * 6), normalized=True)
                    fence.box("iron", (p.x, p.y, 0.96), (0.043, 0.043, 1.18))
    if runs:
        w.define("grounds_fence", fence)
        w.put(
            "grounds_fence",
            (0, 0, 0),
            "site",
            kind="grounds_fence",
            name="院界矮墙与通透栏杆",
        )
    return [*runs, *([entry] if portal else [])]


class _Furnishing:
    names = dict(
        oak="乔木",
        pine="常绿乔木",
        palm="棕榈",
        scrub="灌木丛",
        bench="休息长椅",
        lamp="步道灯",
        tree="树池与行道树",
        flowers="低矮花池",
    )

    def __init__(self, w, site, forbidden, walks, rng):
        self.w, self.site, self.rng = w, site, rng
        self.walks = walks
        self.pads = []
        self.clear = site.difference(forbidden.union(walks))
        sh.prepare(self.clear)
        self.boxes = []

    def place(self, kind, x, y, angle=0, scale=1):
        a, b, h = {"tree": (2.9, 2.9, 5.7), "flowers": (1.65, 4.44, 1.35)}.get(
            kind
        ) or SIZES[kind]
        if h * scale > self.w.size[2] or len(self.boxes) >= 380:
            return False
        c, s = abs(math.cos(angle)), abs(math.sin(angle))
        u, v = (a * c + b * s) * scale / 2 + 0.13, (a * s + b * c) * scale / 2 + 0.13
        box = (x - u, y - v, x + u, y + v)
        if not self.clear.covers(sh.box(*box)) or any(
            box[0] < r and box[2] > l and box[1] < t and box[3] > q
            for l, q, r, t in self.boxes
        ):
            return False
        if kind == "bench":
            # Every seat gets a flush paved bay meeting the walk. Keep its
            # approach clear of the next tree or planter.
            link = sh.shortest_line(sh.Point(x, y), self.walks)
            if link.length > 3.7:
                return False
            pad = link.buffer(1.27, quad_segs=4)
            if not self.site.covers(pad) or any(
                pad.intersects(sh.box(*other)) for other in self.boxes
            ):
                return False
            self.pads.append(pad)
            box = pad.bounds
        variant = self.rng.randrange(2)
        if kind == "oak":
            # Keep the autumn colour as an accent rather than alternating it
            # with every green tree along the boundary.
            variant = int(self.rng.random() < 0.19)
        key = f"grounds_{kind}_{variant}"
        if key not in self.w.catalog:
            if kind == "tree":
                m = planting("pine" if variant else "round", 3.75)
            elif kind == "flowers":
                m = Mesh()
                bed(m, 0, 0, 1.5, 4.2, "rose" if variant else "honey")
            else:
                m = prop(kind, variant)[0]
            self.w.define(key, m)
        self.w.put(
            key,
            (x, y, 0),
            "site",
            yaw=angle,
            scale=scale,
            kind="grounds_" + kind,
            name=self.names[kind],
        )
        self.boxes.append(box)
        return True

    def arrange(self, paths, green, furniture, gate, fronts):
        rng = self.rng
        if paths:
            for side in (-1, 1):
                if green:
                    self.place("flowers", gate[0] + side * 7.55, 7.2)
                    self.place("tree", gate[0] + side * 8.4, 12.77, scale=1.08)
                if furniture:
                    self.place("lamp", gate[0] + side * 7.68, 3.14, scale=0.9)
            # Pair low planting beds and waiting benches on each side of
            # the forecourt, well outside the door and its line of approach.
            for front in fronts:
                if front.field:
                    continue
                dx, dy = front.normal
                yaw = math.atan2(dx, -dy)
                u, v = front.approach(3.06)
                span = min(7.4, front.width * 0.34)
                for side in (-1, 1):
                    if green:
                        s = side * (span + 1.48)
                        self.place("flowers", u - dy * s, v + dx * s, yaw)
                    if furniture:
                        s = side * (span + 2.41)
                        self.place(
                            "bench",
                            u - dy * s + 3.6 * dx,
                            v + dx * s + 3.6 * dy,
                            yaw - side * math.pi / 2,
                        )
        for line, width in paths:
            for side in (-1, 1):
                distance = width / 2 + 2.0
                t = 4.9
                k = 0
                while t < line.length - 1.4:
                    p = line.interpolate(t)
                    b = line.interpolate(t + 0.12)
                    angle = math.atan2(b.y - p.y, b.x - p.x)
                    kind = (
                        "tree"
                        if green and (not furniture or k % 3 != 1)
                        else "bench"
                        if (k // 3 + (side > 0)) % 2
                        else "lamp"
                    )
                    inset = distance if kind == "tree" else width / 2 + 1.52
                    self.place(
                        kind,
                        p.x - side * inset * math.sin(angle),
                        p.y + side * inset * math.cos(angle),
                        angle if side > 0 else angle + math.pi,
                        rng.uniform(0.84, 1.1)
                        if kind == "tree"
                        else 0.83
                        if kind == "lamp"
                        else 1,
                    )
                    k += 1
                    t += max(6.6, line.length / 120)
        if not green:
            return
        self.groves(gate, fronts)

    def groves(self, gate, fronts):
        """Keep broad lawns open between the avenue, perimeter and tree groups."""
        rng = self.rng
        width, depth, _ = self.w.size
        screen = [sh.Point(*gate).buffer(15)]
        for f in fronts:
            if not f.field:
                screen.append(
                    sh.LineString([f.door, f.approach(9)]).buffer(min(13, f.width / 2))
                )
        open_views = sh.union_all(screen)
        self.clear = self.clear.difference(open_views)
        sh.prepare(self.clear)
        target = min(126, round(self.clear.area / 155))
        count = 0
        # Place a windbreak along the quieter site edges and leave breaks to
        # see into the grounds from the entrance street.
        for i, span in enumerate((width, depth, depth, width)):
            along = 5.3
            while along < span - 4 and count < target * 0.47:
                across = rng.uniform(3.82, 5.4)
                x, y = (
                    (along, depth - across),
                    (across, along),
                    (width - across, along),
                    (along, across),
                )[i]
                if self.place(
                    "pine" if i % 2 else "oak", x, y, scale=rng.uniform(0.63, 0.91)
                ):
                    count += 1
                along += max(rng.uniform(7.6, 12.8), span / 80)
        for _ in range(target * 3):
            if count >= target or len(self.boxes) >= 365:
                break
            x, y = rng.uniform(0, width), rng.uniform(0, depth)
            if not self.clear.covers(sh.Point(x, y)):
                continue
            phase = rng.uniform(0, math.tau)
            for j in range(rng.randint(2, 4)):
                a = phase + j * 2.1
                r = rng.uniform(3.1, 6.2)
                u, v = x + math.cos(a) * r, y + math.sin(a) * r
                tree = "oak" if j % 2 == 0 else "pine"
                if self.place(tree, u, v, scale=rng.uniform(0.64, 1.0)):
                    count += 1
            for j in range(rng.randint(1, 3)):
                a = phase + j * math.pi / 2
                self.place(
                    "scrub",
                    x + 1.82 * math.cos(a),
                    y + 1.82 * math.sin(a),
                    a,
                    rng.uniform(0.9, 1.29),
                )


@dataclass
class AccessPlan:
    """CampusSite-1, ENU metres. Static access to frontage axes only."""

    area: sh.Polygon
    occupied: sh.Geometry
    footprints: list
    fronts: list
    gate: tuple
    entry: sh.Polygon | None
    paths: list
    landings: list
    records: list
    missing: list

    def describe(self, specs, brief):
        gate = (
            "开放门廊"
            if self.entry is not None
            else "开放缺口"
            if brief["boundary"]
            else "步行起点"
        )
        labels = {
            "定位基准": "西南角为原点，X 向东，Y 向北，单位 m",
            "南侧入口": f"{gate} · X {self.gate[0]:.2f}，Y {self.gate[1]:.2f}",
        }
        routes = {r["id"]: r for r in self.records}
        for j, front in enumerate(self.fronts, 1):
            x, y = front.door
            route = routes.get(front.ident)
            approach = (
                f"步道长 {route['lengthM']:.1f} m，宽 {route['widthM']:.1f} m"
                if route
                else "未接通步道"
                if brief["network"]
                else "不设步道"
            )
            label = "主楼" if front.main else "场地" if front.field else "建筑"
            labels[f"{label} {j} · {specs[front.key]['name']}"] = (
                f"正面轴线 X {x:.2f}，Y {y:.2f} · {approach}"
            )
        labels["核对范围"] = "步道只核对至外立面轴线，穿门和室内通行未核实。"
        return labels


def access_plan(p, specs, positions, brief):
    """Solve access once. The confirmation and the builder share this layout."""
    width, depth, _ = p["size"]
    area = sh.box(0, 0, width, depth)
    footprints, fronts = campus_paths.footprints(specs, positions, brief)
    occupied = sh.union_all(footprints)
    gate = campus_paths.entrance(width, depth, occupied, fronts, brief)
    if aisle := bounds(p):
        occupied = occupied.union(sh.box(aisle[0], aisle[1], aisle[3], aisle[4]))
    entry = sh.box(gate[0] - 6.88, 0.12, gate[0] + 6.88, 4.53)
    blockers = list(footprints)
    if (
        brief.get("boundary", True)
        and p["size"][2] > 4.75
        and area.covers(entry)
        and not occupied.intersects(entry)
    ):
        # The overhead canopy is passable. The piers are not. Treat them as
        # solid obstacles before choosing the first turn into the grounds.
        for side in (-1, 1):
            x = gate[0] + side * 4.95
            blockers.append(sh.box(x - 0.60, 0.81, x + 0.60, 3.69))
    else:
        entry = None
    paths, landings, records, missing = (
        campus_paths.layout(p["size"], blockers, fronts, gate)
        if brief.get("network", True)
        else ([], [], [], [])
    )
    return AccessPlan(
        area,
        occupied,
        footprints,
        fronts,
        gate,
        entry,
        paths,
        landings,
        records,
        missing,
    )


def add(w, p, site, palette, specs, positions, brief, *, approved=None):
    """Compile a flat public precinct before the delegated building tasks."""
    layout = approved or access_plan(p, specs, positions, brief)
    area, occupied, footprints = layout.area, layout.occupied, layout.footprints
    fronts, gate, entry = layout.fronts, layout.gate, layout.entry
    paths, landings = layout.paths, list(layout.landings)
    records, missing = layout.records, layout.missing
    rng = random.Random(brief.get("seed", 47))
    w.group("site", "公共园地、步行联系与院界")
    green = brief.get("green", True)
    furniture = brief.get("furniture", True)
    if aisle := bounds(p):
        w.constraints.append(
            dict(
                id="aisle",
                type="keep_clear",
                frame="world",
                minM=aisle[:3],
                maxM=aisle[3:],
                required=True,
                requirementId="route",
            )
        )
    paved = _paving(area, sh.union_all(footprints), gate, paths, landings)
    walks = paved.buffer(0.24, quad_segs=3)
    avoid = occupied.buffer(0.42, quad_segs=2)
    if brief.get("boundary", True):
        runs = _boundary(w, gate, avoid.union(walks), entry, palette)
        avoid = sh.union_all([avoid, *runs])
    if furniture or green:
        layout = _Furnishing(w, area, avoid, walks, rng)
        layout.arrange(paths, green, furniture, gate, fronts)
        if layout.pads:
            paved = paved.union(sh.union_all(layout.pads).difference(avoid))
    _ground(w, site, palette, paved, sh.union_all(landings), gate, fronts, green, rng)
    counts = Counter(
        o["kind"][8:] for o in w.objects if o["kind"].startswith("grounds_")
    )
    return dict(
        version="CampusSite-1",
        units="m",
        axes="RH ENU X east, Y north, Z up",
        gateM=[*gate, 0],
        paths=records,
        reached=[r["id"] for r in records],
        missing=missing,
        counts=dict(counts),
        limits="静态平地。步道连接规划的主入口轴线与室外活动场地，未模拟穿门、室内寻路或人流容量。",
    )
