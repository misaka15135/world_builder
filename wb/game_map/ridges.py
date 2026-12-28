"""MapRidges-1. Static, stratified valley relief in WIR ENU metres.

The jointed sandstone escarpments, talus fans and alluvial banks follow the
piecewise-linear ground. They reserve land like ordinary scenery. No heightmap,
erosion simulation or extra walking surface is implied.
"""

import math
import random

import numpy as np
import shapely as sh

from wb.parametric.kit import Mesh

# Cross sections are (back, toe, bed roof). Finer, weaker beds erode into
# aprons, stronger ones stand proud. Successive solids share their entire lid.
_WALL = (
    ("trail_edge", 0.013, 0.733, 0.086),
    ("clay", 0.036, 0.584, 0.192),
    ("tile", 0.047, 0.546, 0.238),
    ("rust", 0.054, 0.521, 0.437),
    ("clay", 0.065, 0.431, 0.486),
    ("tile", 0.079, 0.409, 0.542),
    ("clay", 0.112, 0.367, 0.852),
    ("tile", 0.129, 0.351, 0.944),
    ("sand", 0.151, 0.304, 1.0),
)
_RIDGE = (
    ("trail_edge", 0.103, 0.817, 0.151),
    ("clay", 0.163, 0.673, 0.274),
    ("tile", 0.203, 0.566, 0.475),
    ("rust", 0.259, 0.501, 0.893),
    ("tile", 0.301, 0.465, 1.0),
)
_FOLD = (
    ("trail_edge", 0.088, 0.864, 0.215),
    ("clay", 0.195, 0.645, 0.615),
    ("tile", 0.312, 0.521, 1.0),
)
_FAN = (
    ("trail_edge", 0.127, 0.754, 0.341),
    ("sand", 0.276, 0.556, 0.861),
    ("hay", 0.304, 0.501, 1.0),
)
_BANK = (
    ("loam", 0.043, 0.815, 0.29),
    ("trail_edge", 0.199, 0.591, 0.823),
    ("sand", 0.241, 0.426, 1.0),
)


def _noise(seed, t):
    """Value noise in [-1,1], continuous over independent strips and grades."""
    i = np.floor(t).astype(int)
    a = t - i
    rng = random.Random(seed)
    values = np.array([rng.uniform(-1, 1) for _ in range(i[-1] + 2)])
    return values[i] + (values[i + 1] - values[i]) * (a * a * (3 - 2 * a))


def _stratum(m, material, lower, upper, reverse):
    """Loft a quadrilateral along the path, with matched roof/floor diagonals."""
    vertices = np.stack((lower[0], lower[1], upper[1], upper[0]), axis=1).reshape(-1, 3)
    last = len(vertices) - 4
    sides = np.array(
        [
            [0, 1, 5],
            [0, 5, 4],
            [1, 2, 6],
            [1, 6, 5],
            [3, 6, 2],
            [3, 7, 6],
            [3, 0, 4],
            [3, 4, 7],
        ]
    )
    walls = (np.arange(0, last, 4)[:, None, None] + sides).reshape(-1, 3)
    cap = np.array([[0, 1, 2], [0, 2, 3]])
    triangles = np.vstack((walls, cap[:, ::-1], cap + last))
    m.add(material, vertices, triangles[:, ::-1] if reverse else triangles)


class _Relief:
    def __init__(self, f):
        self.f = f
        self.net = n = f.net
        self.seed = n.site["seed"] + 21047
        self.rng = random.Random(self.seed)
        self.colors = {}
        if f.plan.get("theme") == "custom":
            rock = f.art.get("rock", "stone")
            soil = f.art.get("soil", "loam")
            ground = f.art.get("ground", "turf")
            self.colors = dict(
                trail_edge=ground,
                hay=ground,
                loam=soil,
                tile=soil,
                rust=rock,
                clay=rock,
                sand=f.art.get("cap", "slate"),
            )
        self.spacing = max(5.0, max(n.w, n.d) / 146)
        self.triangles = 0
        self.index = 10
        self.hard = sh.union_all(
            [
                n.roadbed.buffer(4.6),
                n.water.buffer(0.14),
                *f.paths,
                *(sh.box(*o["bounds"]) for o in f.units.values()),
            ]
        )
        sh.prepare(self.hard)

    def ribbon(
        self, beds, seed, axis, start, end, origin, sign, width, peak, join=(0, 0)
    ):
        """Build in map coordinates. axis is the longitudinal direction."""
        n = self.net
        length = end - start
        segments = max(5, math.ceil(length / self.spacing))
        cost = len(beds) * (8 * segments + 4)
        if self.triangles + cost > 49_900 or width < 4 or length < 8:
            return
        # Perturb station spacing without changing the geographical end points.
        s = np.linspace(start, end, segments + 1)
        step = length / segments
        s[1:-1] += (
            np.random.default_rng(seed + int(start)).uniform(-0.29, 0.29, segments - 1)
            * step
        )
        t = s / max(24, min(n.w, n.d) * 0.083)

        def field(k, freq):
            return _noise(seed + 71 * k, t * freq)

        scallop = 0.62 * field(0, 1.26) + 0.28 * field(1, 4.19) + 0.1 * field(2, 8.5)
        gullies = 0.56 * field(3, 1.81) + 0.28 * field(4, 3.66) + 0.16 * field(5, 7.3)
        thickness = 0.58 * field(6, 0.65) + 0.42 * field(7, 1.86)
        # Taper towards river mouths, gaps and the ends of isolated spurs.
        run = min(length * 0.38, width * 0.65)
        # Rounded noses at river cuts; keep shoulder widths continuous
        # between adjacent cross sections on either side of a grade break.
        left = np.sqrt(1 - np.square(np.clip(1 - (s - start) / run, 0, 1)))
        right = np.sqrt(1 - np.square(np.clip(1 - (end - s) / run, 0, 1)))
        taper = (1 - left) * (1 - join[0] / width) + (1 - right) * (1 - join[1] / width)
        ends = (1 - left) * (join[0] == 0) + (1 - right) * (join[1] == 0)
        extent = width * (1 - taper + 0.09 * ends)
        if beds is _WALL:
            bend = 0.094 + 0.062 * field(22, 0.95) + 0.027 * field(23, 2.21)
            inset = width * ends * (0.251 + 0.154 * scallop) + extent * bend
            extent *= 1 - bend - 0.005
        elif beds is _BANK:
            inset = extent * (0.043 + 0.032 * scallop) + 0.24 * width * ends
            extent *= 0.917
        else:
            inset = (
                extent * (0.112 + 0.107 * scallop)
                + (0.38 + 0.122 * scallop) * width * ends
            )
            extent *= 0.78
        # A fractured, roughly horizontal cap interrupted by deeply cut saddles.
        mesas = np.clip(0.84 + gullies * 1.68, 0, 1)
        rise = peak * (0.216 + 0.69 * mesas + 0.098 * thickness + 0.056 * field(8, 5.8))
        if beds in (_BANK, _FOLD, _FAN):
            rise = peak * (0.61 + 0.38 * gullies + 0.21 * thickness)
        rise = (
            np.maximum(rise, 0.09 * peak)
            * np.minimum(1, extent / peak)
            * (1 - 0.71 * ends)
        )
        toe = np.clip(
            0.857 + 0.156 * field(9, 1.73) + 0.107 * field(10, 4.6), 0.672, 1.0
        )

        def point(u, z):
            transverse = origin + sign * (inset + u * extent)
            x, y = (transverse, s) if axis else (s, transverse)
            return np.column_stack((x, y, z))

        zero = np.zeros_like(s)
        lower = (point(0, zero), point(toe, zero))
        m = Mesh()
        across = 0.138 * scallop + 0.059 * field(11, 6.4)
        shoulder = peak * (0.917 + 0.09 * field(24, 1.03))
        for j, (color, back, front, z) in enumerate(beds):
            # Shared strata are gently tilted. A constant base follows the
            # map's grade; the cap and weaker seams fracture independently.
            # Erosion trims the upper beds. Lower seams follow the regional
            # bedrock dip instead of repeating every notch in the skyline.
            roof = rise * z
            if beds in (_WALL, _RIDGE):
                roof = 0.56 * roof + 0.44 * np.minimum(rise, z * shoulder)
            roof *= 1 + 0.009 * field(12 + j, 2.74)
            back_edge = back * (1 + 0.18 * scallop)
            fore_edge = (0.82 + 0.18 * toe) * (front + 0.78 * across * min(1, z * 2.8))
            fore_edge = np.clip(fore_edge, back_edge + 0.066, toe - 0.036)
            upper = (
                point(back_edge, roof * (1 + 0.082 * thickness)),
                point(fore_edge, roof),
            )
            _stratum(
                m,
                self.colors.get(color, color),
                lower,
                upper,
                reverse=(sign < 0) != bool(axis),
            )
            lower = upper
        self.place(m, cost)

    def place(self, m, cost):
        f, n = self.f, self.net
        pts = np.vstack([p for rows in m.blocks.values() for p, _, _ in rows])
        x, y = (pts[:, :2].min(0) + pts[:, :2].max(0)) * 0.5
        w, d = np.ptp(pts[:, :2], axis=0)
        grade = (n.height(y + d / 2) - n.height(y - d / 2)) / d
        # Centre each piece on its measured footprint; the extra 0.5 mm
        # compensates for 4-decimal instance position rounding on ramps.
        for rows in m.blocks.values():
            for p, _, normal in rows:
                p[:, :2] -= (x, y)
                p[:, 2] += p[:, 1] * grade + 0.0005
                p[:] = np.round(p, 6)
                normal[:, 1] -= grade * normal[:, 2]
                normal /= np.linalg.norm(normal, axis=1)[:, None]
        h = np.ptp(pts[:, 2] + (pts[:, 1] - y) * grade)
        key = "spire_" + str(self.index)
        f.data.define(key, m)
        f.models[key] = [float(w), float(d), float(h)]
        obj = f.add("spire", float(x), float(y), "nature", v=self.index, pad=0.032)
        if obj:
            self.index += 1
            self.triangles += cost
        else:
            del f.data.catalog[key], f.models[key]

    def free_depth(self, axis, start, end, origin, sign, width):
        """First occupied distance along an entire belt, not just its centre."""
        a, b = sorted((origin, origin + width * sign))
        rect = sh.box(a, start, b, end) if axis else sh.box(start, a, end, b)
        if not self.hard.intersects(rect):
            return width
        edge = self.hard.intersection(rect).bounds[1 - axis + (2 if sign < 0 else 0)]
        return max(0.0, sign * (edge - origin) - 0.36)

    def belt(self, axis, origin, sign, start, end, width, beds, seed, peak, breaks=()):
        """Coalesce bands of similar clearance. Split precisely at grade breaks."""
        if end - start < 20:
            return
        pieces = []
        cuts = [start, *[b for b in breaks if start < b < end], end]
        for lo, hi in zip(cuts, cuts[1:]):
            xs = np.linspace(
                lo, hi, max(1, round((hi - lo) / max(23, width * 0.244))) + 1
            )
            for a, b in zip(xs, xs[1:]):
                clear = self.free_depth(axis, a, b, origin, sign, width)
                if clear < max(9, width * 0.135):
                    continue
                if (
                    pieces
                    and a != lo
                    and pieces[-1][1] == a
                    and 0.69 < clear / pieces[-1][2] < 1.41
                ):
                    pieces[-1][1] = b
                    pieces[-1][2] = min(clear, pieces[-1][2])
                else:
                    pieces.append([a, b, clear])
        for i, (a, b, w) in enumerate(pieces):
            left = min(w, pieces[i - 1][2]) if i and pieces[i - 1][1] == a else 0
            right = (
                min(w, pieces[i + 1][2])
                if i + 1 < len(pieces) and pieces[i + 1][0] == b
                else 0
            )
            self.ribbon(
                beds,
                seed,
                axis,
                a + 0.13,
                b - 0.13,
                origin,
                sign,
                w,
                peak,
                (left, right),
            )

    def walls(self):
        n = self.net
        w, d = n.w, n.d
        breadth = min(w * 0.206, 215)
        for i, (x, sign) in enumerate(((0.24, 1), (w - 0.24, -1))):
            self.f.check()
            domain = sh.box(
                0 if sign > 0 else w - breadth, 0, breadth if sign > 0 else w, d
            )
            river = n.water.intersection(domain)
            intervals = [(0.3, d - 0.3)]
            if not river.is_empty:
                intervals = [
                    (0.3, river.bounds[1] - 0.4),
                    (river.bounds[3] + 0.4, d - 0.3),
                ]
            for a, b in intervals:
                self.belt(
                    1,
                    x,
                    sign,
                    a,
                    b,
                    breadth,
                    _WALL,
                    self.seed + i * 137,
                    min(113, breadth * (0.64 if i == 0 else 0.52)),
                    n.levels[1:-1],
                )
        # Keep the southern skyline lower to frame the valley from the road.
        for i, (y, sign) in enumerate(((0.28, 1), (d - 0.28, -1))):
            if not i and n.coast:
                continue
            depth = min(d * (0.113 if i == 0 else 0.145), 170)
            self.belt(
                0,
                y,
                sign,
                breadth + 1,
                w - breadth - 1,
                depth,
                _RIDGE,
                self.seed + 481 + i * 17,
                min(76 if i else 43, depth * (0.57 if i else 0.32)),
            )

    def banks(self):
        n = self.net
        if n.water.is_empty:
            return
        walls = [
            sh.box(*item["bounds"])
            for item in self.f.units.values()
            if item["type"] == "spire"
        ]
        self.hard = sh.union_all([self.hard, *walls])
        sh.prepare(self.hard)
        for sign in (1, -1) if n.river else (1,):
            # Break at bends and bridge clearances. Merge shallow bends into
            # connected banks rather than repeating equal gravel islands.
            edges = [1.0]
            while edges[-1] < n.w - 1:
                step = self.rng.uniform(0.55, 1.45) * max(22, n.w * 0.037)
                edges.append(min(n.w - 1, edges[-1] + step))
            pieces = []
            for a, b in zip(edges, edges[1:]):
                water = n.water.intersection(sh.box(a, 0, b, n.d))
                if water.is_empty:
                    continue
                origin = water.bounds[3 if sign > 0 else 1] + sign * 0.6
                limit = min(n.d * 0.036, 48)
                if sign > 0:
                    limit = min(limit, n.levels[1] - origin - 0.2)
                    if limit < 6:
                        continue
                depth = self.free_depth(0, a, b, origin, sign, limit)
                if depth < 6 or b - a < 10:
                    continue
                if (
                    pieces
                    and a == pieces[-1][1]
                    and abs(origin - pieces[-1][2]) < depth * 0.21
                ):
                    last, _, o, span = pieces[-1]
                    edge = sign * max(origin * sign, o * sign)
                    span = min(sign * (o - edge) + span, sign * (origin - edge) + depth)
                    if span > depth * 0.65:
                        pieces[-1] = (last, b, edge, span)
                        continue
                pieces.append((a, b, origin, depth))
            joints = [0.0] * (len(pieces) + 1)
            for i, (left, right) in enumerate(zip(pieces, pieces[1:]), 1):
                if left[1] == right[0]:
                    depth = min(left[3], right[3])
                    joints[i] = max(0.0, depth - abs(left[2] - right[2]) * 1.84)
            for i, (a, b, origin, depth) in enumerate(pieces):
                self.ribbon(
                    _BANK,
                    self.seed + sign,
                    0,
                    a + 0.15,
                    b - 0.15,
                    origin,
                    sign,
                    depth,
                    min(6, n.d * 0.0045),
                    joints[i : i + 2],
                )

    def foothills(self):
        n = self.net
        rng = self.rng
        # Fragmentary remnants of the higher terraces, with low saddles
        # between the two trails. No rise may span a change of terrain grade.
        added = 0
        for i in range(124):
            if added >= 16 or self.triangles >= 49_600:
                break
            if i % 8 == 0:
                self.f.check()
            lo, hi = rng.choice(list(zip(n.levels, n.levels[1:])))
            x, y = rng.uniform(0.16, 0.84) * n.w, rng.uniform(lo, hi)
            dx = min(312, n.w * rng.uniform(0.087, 0.265))
            dy = min(154, (hi - lo) * 0.81, n.d * rng.uniform(0.041, 0.148))
            if i % 3 == 1:
                dx, dy = min(n.w * 0.156, dy), min((hi - lo) * 0.81, dx)
            for scale in (1, 0.74, 0.51):
                w, d = dx * scale, dy * scale
                a = max(0.36, x - w / 2)
                b = min(n.w - 0.36, x + w / 2)
                top = min(hi - 0.34, max(lo + 0.34 + d, y + d / 2))
                box = (a, top - d, b, top)
                if self.f.taken(box) or self.hard.intersects(sh.box(*box)):
                    continue
                beds = _FAN if lo == 0 or i % 4 == 0 else _FOLD
                peak = min(
                    38,
                    min(w, d) * rng.uniform(0.115, 0.259)
                    if beds is _FAN
                    else min(w, d) * rng.uniform(0.215, 0.49),
                )
                axis = int(w < d)
                if axis:
                    self.ribbon(
                        beds, self.seed + 301 + i, 1, top - d, top, a, 1, b - a, peak
                    )
                else:
                    self.ribbon(beds, self.seed + 301 + i, 0, a, b, top, -1, d, peak)
                added += 1
                break


def build(f):
    """Place registered, editable ridge meshes after the landmarks and yards."""
    if not f.wild and not f.net.plan.get("summit"):
        return
    relief = _Relief(f)
    if f.wild:
        relief.walls()
    relief.banks()
    relief.foothills()
