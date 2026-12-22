"""Relief-2 continuous site. ENU metres. Bridge heights are relative until draping."""

import math
import re
from copy import deepcopy

import numpy as np
import shapely as sh
from shapely import LineString

from wb.common import require


def stacked(text):
    return bool(
        re.search(
            r"多层立交|多层复杂立交|(?:三|3|多|双|两)层.{0,7}(?:高架|互通|立交)|立体互通|枢纽立交|复合立交|复杂立交|stack(?:ed)? interchange|multi.level",
            text,
            re.I,
        )
    )


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


class Surface:
    """A common valley floor, broad shoulders and summits, with a river datum."""

    def __init__(self, size, terrain, center, shape=1):
        self.w, self.d, self.h = size
        self.site = terrain.get("site")
        self.flip = terrain["axis"] == "x"
        self.half = terrain["waterM"] * 0.5
        self.peaks = [
            (x * self.w / 100, y * self.d / 100, r, z)
            for x, y, r, z in terrain["hills"]
        ]
        self.xy = np.array(center)[:, :2]
        self.shape = shape
        self.span = min(self.w, self.d)
        self.scale = 1.0
        self.grid = None

    def natural(self, x, y):
        x, y = np.broadcast_arrays(x, y)
        if self.site and not self.peaks:
            fx, fy, px, py = self.site["wave"]
            z = min(1.2, self.h * 0.05) * (
                1 + np.sin(fx * x / self.w + px) * np.cos(fy * y / self.d + py)
            )
            u, v = (y, x) if self.flip else (x, y)
            if self.half:
                mid = np.interp(
                    v, self.xy[:, int(not self.flip)], self.xy[:, int(self.flip)]
                )
                z *= smooth((abs(u - mid) - self.half - 7) / (0.2 * self.span))
            if "shorePct" in self.site:
                width, length = (self.d, self.w) if self.flip else (self.w, self.d)
                edge = (
                    np.interp(v, np.linspace(0, length, 9), self.site["shorePct"])
                    * width
                    / 100
                )
                z *= smooth(
                    ((u if self.site["side"] == "low" else width - u) - edge - 5)
                    / (0.22 * self.span)
                )
            return z
        if not self.peaks:
            return np.zeros_like(x, dtype=float)
        u, v = (y, x) if self.flip else (x, y)
        mid = np.interp(v, self.xy[:, int(not self.flip)], self.xy[:, int(self.flip)])
        dist = np.maximum(0, abs(u - mid) - self.half)
        # Blended shoulders extend beyond administrative blocks and road corridors.
        z = np.zeros_like(x, dtype=float)
        for a, b, r, height in self.peaks:
            reach = max(r, self.span * 0.19) * self.shape
            dx = (x - a) / reach
            dy = (y - b) / reach
            across, along = (dy, dx) if self.flip else (dx, dy)
            z += height * np.exp(
                -0.5 * ((across + 0.16 * np.sin(2 * along)) ** 2 + (0.79 * along) ** 2)
            )
        z += (
            self.span
            * (0.018 + 0.01 * np.sin(v * 9 / self.span + u * 4 / self.span))
            * smooth(dist / (0.38 * self.span))
        )
        if self.half:
            z *= smooth((dist - 7) / (0.36 * self.span))
        return np.minimum(z, self.h * 0.64)

    def fit(self, net, size, fixed):
        # Bound grade on the connected corridor, allow steeper slopes off road.
        w, d, h = size
        nx, ny = [min(161, max(32, math.ceil(dim / 4))) for dim in (w, d)]
        y, x = np.mgrid[0 : d : complex(ny + 1), 0 : w : complex(nx + 1)]
        z = self.natural(x, y)
        mask = np.zeros_like(z, dtype=bool)
        for r in net["roads"] + net["ramps"]:
            line = LineString(r.get("pointsM", r.get("path")))
            mask |= sh.contains_xy(line.buffer(12 + r["widthM"] / 2), x, y)
        # Iterated cut and fill distributes large rises over successive cells.
        ceiling = np.full_like(z, h - 6)
        for a, cx, cy, _ in fixed:
            dx, dy = a["size"][:2]
            zone = np.hypot(
                np.maximum(0, abs(x - cx) - dx * 0.5 - 5),
                np.maximum(0, abs(y - cy) - dy * 0.5 - 5),
            )
            ceiling = np.minimum(
                ceiling, np.maximum(0, h - a["size"][2] - 0.2) + zone * 0.16
            )
        for r in net["roads"]:
            if r["liftM"]:
                near = sh.contains_xy(
                    LineString(r["pointsM"]).buffer(r["widthM"] + 4), x, y
                )
                ceiling[near] = np.minimum(ceiling[near], h - r["liftM"] - 1.5)
        require(ceiling.min() >= 0, "桥面超出场高，请降低高架或提高场界")
        z = np.minimum(z, ceiling)
        if self.half:
            # Anchor the channel before grade propagation. Reapplying a bank
            # falloff afterward creates a local cliff and flattens distant ridges.
            u, v = (y, x) if self.flip else (x, y)
            mid = np.interp(
                v, self.xy[:, int(not self.flip)], self.xy[:, int(self.flip)]
            )
            z[abs(u - mid) <= self.half + 5] = 0.0
        # Shortest-path upper envelope on grid edges. Lower only excess height.
        for _ in range(nx + ny):
            old = z.copy()
            for axis, step in ((0, d / ny), (1, w / nx)):
                a = np.moveaxis(z, axis, 0)
                m = np.moveaxis(mask, axis, 0)
                cost = step * np.where(m[:-1] | m[1:], 0.133, 0.44)
                offset = np.vstack((np.zeros_like(a[:1]), np.cumsum(cost, axis=0)))
                a[:] = np.minimum.accumulate(a - offset, axis=0) + offset
                a[::-1] = (
                    np.minimum.accumulate((a + offset)[::-1], axis=0) - offset[::-1]
                )
            if np.max(abs(old - z)) < 0.0001:
                break
        self.grid = np.maximum(0, z)
        self.nx, self.ny = nx, ny
        self.scale = 1.0

    def __call__(self, x, y):
        a = np.clip(np.asarray(x) * self.nx / self.w, 0, self.nx - 0.000001)
        b = np.clip(np.asarray(y) * self.ny / self.d, 0, self.ny - 0.000001)
        i, j = a.astype(int), b.astype(int)
        u, v = a - i, b - j
        z = self.grid
        return self.scale * (
            (1 - v) * ((1 - u) * z[j, i] + u * z[j, i + 1])
            + v * ((1 - u) * z[j + 1, i] + u * z[j + 1, i + 1])
        )


def contour(coords, surface, axis, move):
    """Shift internal controls towards a contour that reduces local grade."""
    if not surface.peaks:
        return coords
    a = np.array(coords, dtype=float)
    heights = surface.natural(*a.T)
    target = np.convolve(np.pad(heights, 3, mode="edge"), np.ones(7) / 7, mode="valid")
    t = np.linspace(-move, move, 13)
    candidates = np.repeat(a[:, None, :], len(t), axis=1)
    candidates[:, :, axis] += t
    z = surface.natural(candidates[:, :, 0], candidates[:, :, 1])
    shifts = t[((z - target[:, None]) ** 2 + 0.008 * t**2).argmin(axis=1)]
    shifts[[0, -1]] = 0
    a[:, axis] += np.convolve(shifts, [0.25, 0.5, 0.25], mode="same")
    a[:, axis] = np.clip(a[:, axis], 10, [surface.w, surface.d][axis] - 10)
    return a


def interchange(routes, ramps, fly, n, boundary, water, preferred=None, *, full=False):
    """Fit an upper longitudinal span and opposing direct connectors to the main deck."""
    primary, w1, z1 = routes[fly]
    blocked = [LineString(r["path"]) for r in ramps]
    choices = []
    for idx, (line, w, _) in enumerate(routes[:n]):
        crossing = primary.intersection(line)
        if crossing.geom_type != "Point" or crossing.is_empty:
            continue
        a, b = line.project(crossing), primary.project(crossing)
        sep = 7.5
        width = min(12, max(7, w))
        turns = []
        for s, t in [(1, 1), (-1, -1), (1, -1), (-1, 1)]:
            arm = min(105, max(72, min(primary.length, line.length) * 0.21))
            x0 = np.clip(a + s * arm, 6, line.length - 6)
            y0 = np.clip(b + t * arm, 6, primary.length - 6)
            if min(abs(a - x0), abs(b - y0)) < 46:
                continue
            start, end = line.interpolate(x0), primary.interpolate(y0)
            # Cubic tangents are sampled on both parent alignments.
            ctrl = np.array(
                [
                    p.coords[0][:2]
                    for p in (
                        start,
                        line.interpolate(0.57 * a + 0.43 * x0),
                        primary.interpolate(0.57 * b + 0.43 * y0),
                        end,
                    )
                ]
            )
            q = np.linspace(0, 1, 51)[:, None]
            path = (
                np.hstack(
                    ((1 - q) ** 3, 3 * q * (1 - q) ** 2, 3 * q * q * (1 - q), q**3)
                )
                @ ctrl
            )
            curve = LineString(path)
            if not boundary.covers(curve.buffer(2.6)) or any(
                curve.distance(r) < 5 for r in blocked
            ):
                continue
            ds = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
            pts = sh.points(path)
            lo = ds[sh.distance(line, pts) < width / 2 + 2.4].max()
            hi = ds[sh.distance(primary, pts) < w1 / 2 + 2.4].min()
            if hi - lo < sep * 6:
                continue
            turns.append(
                (
                    s,
                    t,
                    curve,
                    dict(
                        join=[len(routes), fly],
                        widthM=4.6,
                        path=np.column_stack(
                            (path, z1 + sep * np.clip((hi - ds) / (hi - lo), 0, 1))
                        ).tolist(),
                        grade=round(sep / (hi - lo), 4),
                    ),
                )
            )
        for s, t, curve, first in turns:
            for u, v, other, second in turns:
                if s != -u or t != -v or curve.distance(other) < 6:
                    continue
                score = min(a, line.length - a, b, primary.length - b) + 0.2 * (
                    curve.length + other.length
                )
                if idx == preferred:
                    score += max(line.length, primary.length)
                selected = [first, second]
                if full:
                    # A complementary quadrant may fork from the same centreline.
                    # Keep the decks apart once both tapers have cleared their parent.
                    for k, l, branch, extra in turns:
                        if k * t == l * s:
                            continue
                        stripe = np.asarray(extra["path"])[:, :2]
                        pts = sh.points(stripe)
                        free = (sh.distance(line, pts) > width / 2 + 2.4) & (
                            sh.distance(primary, pts) > w1 / 2 + 2.4
                        )
                        if free.any() and all(
                            sh.distance(LineString(prev["path"]), pts[free]).min() > 5
                            for prev in selected
                        ):
                            selected.append(extra)
                    score += len(selected) * max(line.length, primary.length)
                choices.append((score, idx, width, z1 + sep, selected))
    require(
        choices,
        "立交匝道无足够转弯空间，请将高架向中段移动，增加两岸纵线与路口边界间距",
    )
    _, idx, width, z, turns = max(choices, key=lambda v: v[0])
    routes.append((routes[idx][0], width, z))
    ramps.extend(turns)
    return idx


def grade(pts):
    delta = np.diff(np.asarray(pts), axis=0)
    return float(
        np.max(
            abs(delta[:, 2]) / np.maximum(0.00001, np.linalg.norm(delta[:, :2], axis=1))
        )
    )


def drape(source, fixed, adjust):
    """Lift all assets from one surface, leaving the solver's relative graph immutable."""
    net = deepcopy(source["relief"])
    g = deepcopy(source["graph"])
    size = source["plan"]["size"]
    surface = Surface(size, net["terrain"], net["centerM"], adjust.get("shoulder", 1.0))
    surface.fit(net, size, fixed)

    def lift(points):
        a = np.array(points, dtype=float)
        a[:, 2] += surface(*a[:, :2].T)
        return a.round(6).tolist()

    roads = net["roads"]
    # Excavate only the affected saddle. A ramp must not flatten the entire city.
    for ramp in net["ramps"]:
        if profile(ramp["path"], surface) is not None:
            continue
        w, d = size[:2]
        y, x = np.mgrid[
            0 : d : complex(surface.ny + 1), 0 : w : complex(surface.nx + 1)
        ]
        dist = sh.distance(sh.points(x, y), LineString(ramp["path"]))
        datum = np.min(surface.grid[dist <= max(w / surface.nx, d / surface.ny)])
        surface.grid = np.minimum(
            surface.grid, datum + 0.145 * np.maximum(0, dist - 10)
        )
    raw = max(grade(lift(r["pointsM"])) for r in roads)
    surface.scale = min(1, 0.19 / max(raw, 1e-6))
    # Limit actual ramp grades with a two-way feasible-height envelope,
    # fixing both merges. Reduce the whole watershed only if this is infeasible.
    for _ in range(24):
        paths = [profile(r["path"], surface) for r in net["ramps"]]
        if all(p is not None for p in paths):
            break
        surface.scale *= 0.88
    else:
        require(False, "匝道坡度过大，请延长引道或降低桥面")
    for r in roads:
        pts = r["pointsM"] = lift(r["pointsM"])
        r["maxGrade"] = round(grade(pts), 4)
    for ramp, path in zip(net["ramps"], paths):
        ramp["path"] = path
        ramp["grade"] = round(grade(ramp["path"]), 4)
    g["nodesM"] = lift(g["nodesM"])
    net["camera"] = lift([[x, y, 0] for x, y in net["camera"]])
    net["field"] = dict(
        version="Elevation-1",
        shape=list(surface.grid.shape),
        samplesM=(surface.grid * surface.scale).round(5).tolist(),
    )
    net["metrics"] = dict(
        reliefM=round(float(np.ptp(surface.grid)) * surface.scale, 3),
        maxRoadGrade=max(r["maxGrade"] for r in roads),
        maxRampGrade=max((r["grade"] for r in net["ramps"]), default=0),
        deckOffsetsM=sorted(set(r["liftM"] for r in roads)),
    )
    return dict(source, relief=net, graph=g), surface


def profile(path, surface):
    a = np.array(path)
    dz = surface(*a[:, :2].T)
    z = a[:, 2] + dz
    lo = dz + a[-1, 2]
    hi = dz + a[0, 2]
    lock = (a[:, 2] == a[0, 2]) | (a[:, 2] == a[-1, 2])
    lo[lock] = hi[lock] = z[lock]
    rise = 0.19 * np.linalg.norm(np.diff(a[:, :2], axis=0), axis=1)
    for j, step in enumerate(rise):
        lo[j + 1] = max(lo[j + 1], lo[j] - step)
        hi[j + 1] = min(hi[j + 1], hi[j] + step)
        if lo[j + 1] > hi[j + 1] + 1e-7:
            return None
    for j in reversed(range(len(rise))):
        z[j] = np.clip(
            z[j], max(lo[j], z[j + 1] - rise[j]), min(hi[j], z[j + 1] + rise[j])
        )
    a[:, 2] = z
    return a.round(6).tolist()


def orient(surface, x, y, yaw, width, depth, lot):
    """Rotate the longer side toward a local contour within a safe inscribed box."""
    dx = float(surface(x + 3, y) - surface(x - 3, y))
    dy = float(surface(x, y + 3) - surface(x, y - 3))
    if math.hypot(dx, dy) < 0.28:
        return yaw, width, depth, 0.0
    angle = math.atan2(dx, -dy) - (math.pi / 2 if depth > width else 0)
    turn = math.remainder(angle - yaw, math.pi)
    turn = math.copysign(min(abs(turn), 0.32), turn)
    # Stagger the terraces without consuming the setback of the next parcel.
    for n in range(7):
        c, s = abs(math.cos(turn)), abs(math.sin(turn))
        factor = min(
            1,
            (lot[2] - 1.05) / (width * c + depth * s),
            (lot[3] - 1.05) / (width * s + depth * c),
        )
        if factor >= 0.935 or n == 6:
            return yaw + turn, width * factor, depth * factor, turn
        turn *= 0.65


def cluster(plot, adjust, p):
    """Evaluate a bounded, spatially local instruction from a district agent."""
    if "sector" not in adjust:
        return 1, 1
    x, y = plot
    xx, yy = adjust["sector"]
    dist = math.hypot(x / p["size"][0] - xx / 100, y / p["size"][1] - yy / 100)
    k = float(1 - smooth(dist / 0.34))
    return 1 + k * (adjust["heightScale"] - 1), 1 + k * (adjust["spacingScale"] - 1)
