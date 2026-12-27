"""MapRoom-1. Measure an enclosed main wing in an existing MapBespoke mesh.

All dimensions are metres in the scaled local ENU frame. The street is -Y.
Results describe a possible cut, not a constructed doorway or a navigation mesh.
The source recipe, mesh buffers and the selected instance remain untouched.
"""

import re

import manifold3d as mf
import numpy as np

from wb.common import Invalid, digest, vector
from wb.geometry import mesh_bytes
from wb.scene import solids

from . import VERSION, bespoke

_RECIPES = ("MapBespoke-1", "MapBespoke-2")
_OUTDOOR = re.compile(
    r"储罐|油罐|水塔|电塔|灯塔|信号塔|通信塔|观测塔|瞭望塔|井架|天线|雷达塔|烟囱塔|冷却塔|矿井口|"
    r"纪念碑|雕塑|雕像|喷泉|路灯|围墙|石墩|拱门|残拱|牌坊|桥梁|石桥|拱桥|木桥|渡口|栈桥|"
    r"小径|山路|跑道|步道|道路|广场|公园|露天|装置|发电机|水坝|"
    r"巷道|小巷|步行巷|石板巷|小街|步行街|街道|林荫道|古道|走道|人行道|"
    r"院墙|塔架|围栏|楼梯|凉亭|空亭|廊亭|残构|地基|桥墩|纪念柱|露台|水池|道具|"
    r"\b(?:monument|sculpture|statue|fountain|bridge|gateway|archway|runway|trail|"
    r"pier|lighthouse|antenna|outdoor|tanks?|equipment|machinery|water tower|watchtower|"
    r"street|avenue|alley|boulevard|road|open.air|observation tower|ruins?|scaffold|canopy)\b",
    re.I,
)
_BUILDING = re.compile(
    r"建筑|居所|住宅|民居|公寓|客栈|旅社|旅舍|酒店|车站|站房|医院|咖啡店|屋(?!顶|檐)|馆|房|楼(?!梯|板|道)|堂|厅|商店|商铺|商场|店铺|市场|磨坊|作坊|工坊|工厂|"
    r"宿舍|观测站|观测室|研究中心|天文台|院(?!墙)|宅|大厦|仓库|维修库|机库|艇库|船库|车库|温室|实验室|研究所|教室|学校|寺庙|城堡|大殿|"
    r"\b(?:abbey|monastery|hotel|hall|apartment|house|mill|cabin|hangar|warehouse|"
    r"garage|workshop|building|church|museum|library|station|shop|greenhouse)\b",
    re.I,
)
_SINGLE = re.compile(
    r"单层|机库|艇库|船库|仓库|维修库|温室|\b(?:hangar|warehouse|greenhouse)\b", re.I
)
# 13 cm exterior walls, 3 cm base, 13 cm ceiling plus 1 cm cut clearance.
_ALLOWANCE = np.array([0.28, 0.28, 0.18])
_MINIMUM = np.array([3.70, 4.04, 2.80]) + _ALLOWANCE


def _matches(record, mesh):
    if not isinstance(mesh, dict) or mesh.keys() - {
        "positions",
        "indices",
        "normals",
        "parts",
        "uv0",
    }:
        return False
    raw = {k: v for k, v in mesh.items() if k != "uv0"}
    return digest(mesh_bytes(raw)) == record.get("meshId")


def lookup(data, obj, asset):
    """Bind the selected instance to its own zone, even after moving or renaming it."""
    if asset is None or obj.get("assetRef") != asset.id:
        return None
    settings = data.get("settings", {})
    config = settings.get("parametric") or {}
    role = obj.get("kind", "").removeprefix("item_")
    if (
        settings.get("generator") != VERSION
        or config.get("version") != VERSION
        or not re.fullmatch(r"zone[1-6]", role)
        or asset.tool != f"game.{role}_0"
    ):
        return None
    zone = config.get("zones", {}).get(role) or {}
    record = zone.get("model") or {}
    if (
        zone.get("anchor") != role
        or record.get("version") not in _RECIPES
        or not _matches(record, asset.mesh)
    ):
        return None
    return record


def _habitable(record):
    if (
        not isinstance(record, dict)
        or record.get("version") not in _RECIPES
        or not isinstance(record.get("purpose"), str)
        or not vector(record.get("sizeM"), 3, 0.1, 1600)
        or not isinstance(record.get("ops"), list)
        or not all(
            isinstance(op, list) and op and isinstance(op[0], str)
            for op in record["ops"]
        )
    ):
        return False
    form = record.get("form", "auto")
    if form not in ("building", "auto"):
        return False
    # Some legacy repairs used a freestanding gate or machine for a site
    # originally intended as a building. Never open up its support columns.
    if (
        record.get("fallback")
        and form == "auto"
        and _OUTDOOR.search(record.get("feature", ""))
    ):
        return False
    # Area descriptions often mention adjacent landmarks. A path connecting
    # two buildings must not acquire their occupancy, even with a fallback model.
    subject = re.split(r"[·，,。；;]", str(record.get("purpose", "")), maxsplit=1)[0]
    outdoor = _OUTDOOR.search(subject)
    dwelling = _BUILDING.search(subject)
    if outdoor and (not dwelling or outdoor.start() <= dwelling.start()):
        return False
    if form == "building" or dwelling:
        return True
    tools = {op[0] for op in record["ops"]}
    return not record.get("fallback") and bool(
        {"gable", "vault"} & tools and "facade" in tools
    )


def street(purpose):
    """An alley can mention its neighbouring buildings without becoming one."""
    subject = re.split(r"[·，,。；;]", purpose, maxsplit=1)[0]
    route = re.search(
        r"巷道|小巷|步行巷|石板巷|小街|步行街|街道|道路|林荫道|人行道|\b(?:street|avenue|alley|road)\b",
        subject,
        re.I,
    )
    house = _BUILDING.search(subject)
    return bool(route and (not house or route.start() <= house.start()))


def occupied(purpose):
    subject = re.split(r"[·，,。；;]", purpose, maxsplit=1)[0]
    return bool(
        _BUILDING.search(subject)
        and not _OUTDOOR.search(subject)
        and not re.search(
            r"残破|遗迹|废墟|无顶|开放式|露台|架空|敞开|塔架|凉亭|雕刻|模型|仅外观|无需室内|ruin|open.air|canopy",
            purpose,
            re.I,
        )
    )


def reservation(purpose, size):
    """Request a revision only for a clearly occupied subject with room to spare."""
    if not occupied(purpose) or np.any(np.asarray(size) < [5.3, 5.8, 3.9]):
        return None
    # Convert the metric recommendation into actual recipe coordinates.
    target = np.minimum([6.0, 6.0, 3.5], np.asarray(size) * [0.88, 0.88, 0.86])
    return np.ceil(100 * target / size).astype(int).tolist()


def _section(solid, low, high, z0, z1):
    """Fit a horizontal rectangle against every real facet over a height range."""
    if abs(solid.volume() - np.prod(high - low)) < 1e-8:
        return low[:2], high[:2]
    # Convex host solids include chamfered walls, tapered profiles and drums.
    # A hole or an open arch fails the half-space intersection at its inner faces.
    surface = solid.to_mesh64()
    triangles = surface.vert_properties[surface.tri_verts, :3]
    n = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    active = np.linalg.norm(n[:, :2], axis=1) > 1e-9
    if not np.any(active):
        return None
    center = (high[:2] + low[:2]) * 0.5
    sides = n[active]
    support = np.einsum("ij,ij->i", sides, triangles[active, 0])
    limit = (
        support
        - sides[:, :2] @ center
        - sides[:, 2] * np.where(sides[:, 2] > 0, z1, z0)
    )
    weight = np.abs(sides[:, :2])
    half = _MINIMUM[:2] * 0.5
    room = limit - weight @ half
    if room.min() < -1e-8:
        return None
    extra = (high[:2] - low[:2]) * 0.5 - half

    def fraction(v):
        delta = weight @ v
        use = delta > 1e-10
        return np.clip(
            np.min((limit - weight @ half)[use] / delta[use], initial=1.0), 0.0, 1.0
        )

    half += extra * fraction(extra)
    # A gable tapers along only one axis. Recover the independent second axis.
    for delta in np.diag((high[:2] - low[:2]) * 0.5 - half):
        half += delta * fraction(delta)
    return center - half, center + half


def _candidates(bodies, height, domed):
    """Grow only contiguous ground-supported stacks, intersecting their footprints."""
    from wb.inherited import partition_levels

    states = []
    found = []
    for idx, (material, s, lo, hi) in sorted(
        enumerate(bodies), key=lambda item: item[1][3][2]
    ):
        w, d, h = hi - lo
        if w < _MINIMUM[0] - 1e-7 or d < _MINIMUM[1] - 1e-7:
            continue
        starts = [(0.0, lo[:2], hi[:2], (), None)] if lo[2] <= 1e-7 else []
        starts.extend(row for row in states if lo[2] - 1e-7 <= row[0] < hi[2] - 1e-7)
        if not starts:
            continue
        # Never let a broad plinth, cap plate, or roof lead the candidate ranking.
        substantial = h > max(1.45, min(height * 0.30, min(w, d) * 0.24)) + 1e-6
        solid_wall = _section(s, lo, hi, lo[2], hi[2])
        for z0, left, right, path, host in starts:
            if len(path) >= 24 or np.any(
                np.minimum(right, hi[:2]) - np.maximum(left, lo[:2])
                < _MINIMUM[:2] - 1e-7
            ):
                continue
            tops = [hi[2]]
            if solid_wall is None or abs(s.volume() - np.prod(hi - lo)) > 1e-8:
                tops.extend(z for z in (_MINIMUM[2], 3.26, 4.1) if z0 < z < hi[2])
            for z1 in tops:
                rect = (
                    solid_wall
                    if z0 == lo[2] and z1 == hi[2]
                    else _section(s, lo, hi, z0, z1)
                )
                if rect is None:
                    continue
                a, b = np.maximum(left, rect[0]), np.minimum(right, rect[1])
                if np.any(b - a < _MINIMUM[:2] - 1e-7):
                    continue
                lead = host
                if (
                    substantial
                    and (solid_wall is not None or domed and s.num_vert() > 40)
                    and (host is None or h > host[0])
                ):
                    lead = (h, material)
                chain = (*path, idx)
                if z1 == hi[2] and len(states) < 256:
                    states.append((z1, a, b, chain, lead))
                if lead is None or z1 < _MINIMUM[2] - 1e-7:
                    continue
                size = np.round(np.r_[b - a, z1] - _ALLOWANCE, 6).tolist()
                levels = sorted(
                    {n for values in partition_levels(size).values() for n in values}
                )
                area = size[0] * size[1]
                score = (
                    bool(levels),
                    area * min(size[2], 16) ** 0.5,
                    area,
                    -len(chain),
                )
                found.append(
                    (score, size, np.r_[(a + b) / 2, 0.04], chain, lead[1], levels)
                )
    return sorted(found, key=lambda row: row[0], reverse=True)


def _enclosed_bay(bodies):
    """A pre-existing hollow bay needs solid opposing faces on all three axes."""
    from wb.inherited import partition_levels

    by_axis = [[], [], []]
    for material, s, lo, hi in bodies:
        extent = hi - lo
        axis = int(np.argmin(extent))
        if (
            np.any(np.delete(extent - _MINIMUM, axis) < 0)
            or abs(s.volume() - np.prod(extent)) > 1e-8
        ):
            continue
        by_axis[axis].append((material, lo, hi))
    if any(len(rows) < 2 or len(rows) > 40 for rows in by_axis):
        return None
    # Each face must span the full rectangle between the other four walls.
    # Track their common limits while selecting the next opposing pair.
    candidates = [(np.full(3, -np.inf), np.full(3, np.inf), None)]
    for axis, rows in enumerate(by_axis):
        following = []
        for mat, a, b in rows:
            for _, c, d in rows:
                if c[axis] - b[axis] < _MINIMUM[axis]:
                    continue
                left, right = np.maximum(a, c), np.minimum(b, d)
                left[axis], right[axis] = b[axis], c[axis]
                for low, high, host in candidates:
                    if (
                        left[axis] < low[axis]
                        or right[axis] > high[axis]
                        or np.any(left[:axis] > low[:axis])
                        or np.any(right[:axis] < high[:axis])
                    ):
                        continue
                    u, v = np.maximum(low, left), np.minimum(high, right)
                    if np.all(v - u >= _MINIMUM):
                        following.append((u, v, mat if axis == 1 else host))
                    if len(following) > 256:
                        return None
        candidates = following
    best = None
    for a, b, host in candidates:
        if any(
            np.all(np.minimum(b, hi) - np.maximum(a, lo) > 1e-6)
            for _, _, lo, hi in bodies
        ):
            continue
        size = np.round(b - a - _ALLOWANCE, 6).tolist()
        levels = sorted({n for row in partition_levels(size).values() for n in row})
        score = (bool(levels), size[0] * size[1], size[2])
        if best is None or score > best[0]:
            pivot = np.r_[(a[:2] + b[:2]) * 0.5, a[2] + 0.04]
            best = (score, size, pivot, (), host, levels)
    return best


def _contained(bodies, chain, pivot, size):
    # Prove that the cut and a protective layer around it are inside the actual
    # mesh union. Merely touching the top and bottom bounding boxes is not enough.
    low = pivot - size * [0.5, 0.5, 0] - [0.105, 0.105, 0.029]
    probe = mf.Manifold.cube(size + [0.21, 0.21, 0.14]).translate(low)
    for index in chain:
        probe = probe - bodies[index][1]
        if probe.status() != mf.Error.NoError:
            return False
        if probe.is_empty():
            return True
    return False


def _door(bodies, pivot, size, path):
    """Recover a real threshold first, then test a street-facing approach."""
    mid, y, z = pivot
    y -= size[1] * 0.5
    sill = z + 0.16
    if z > 0.30 or sill > 0.33:
        return {}
    gates = []
    for _, _, a, b in bodies:
        w, d, h = b - a
        x = (a[0] + b[0]) * 0.5
        if (
            a[2] < 0.45
            and 0.04 < h < 0.09
            and 0.3 < d < 0.62
            and w > 1.4
            and y - 0.95 < a[1] < y
            and abs(x - mid) + 0.85 < size[0] / 2
        ):
            gates.append(float(x - mid))
    for offset in [*sorted(set(gates), key=abs), 0.0]:
        x = mid + offset
        depth = 0.14
        # At a setback podium or round tower the facade may stand beyond
        # the inscribed rectangle. Prove the full passage inside a single
        # load-bearing solid before allowing a longer cut through its trim.
        for index in path:
            _, solid, lo, hi = bodies[index]
            reach = y - lo[1]
            if not (
                1.22 < reach <= 3.60 and lo[2] <= sill - 0.08 and hi[2] >= sill + 2.25
            ):
                continue
            probe = mf.Manifold.cube((1.32, reach - 0.15, 2.33)).translate(
                (x - 0.66, lo[1] + 0.15, sill - 0.08)
            )
            rest = probe - solid
            if rest.status() == mf.Error.NoError and rest.is_empty():
                depth = max(depth, reach)
        limit = max(1.25, depth + 0.72)
        intervals = []
        for _, _, lo, hi in bodies:
            if (
                lo[0] >= x + 0.66
                or hi[0] <= x - 0.66
                or lo[1] >= y
                or hi[2] <= sill + 1e-6
                or lo[2] >= sill + 2.25
            ):
                continue
            # A low landing projecting beyond the portal can be notched
            # continuously down to the threshold. Require solid shoulders
            # on both sides. A raised wing, fence or remote obstacle still
            # vetoes the passage, as does a break in the intervals below.
            landing = (
                y - lo[1] <= 3.60
                and lo[2] <= z + 0.04
                and hi[2] - z <= 0.52
                and lo[0] <= x - 0.90
                and hi[0] >= x + 0.90
            )
            if y - lo[1] > limit and not landing:
                break
            intervals.append((y - hi[1], y - lo[1]))
        else:
            for a, b in sorted(intervals):
                if a > depth + 0.04:
                    break
                depth = max(depth, b)
            else:
                return dict(
                    doorX=round(offset, 6),
                    doorWidthM=1.32,
                    entranceDepthM=round(float(depth), 6),
                )
    return {}


def _bodies(mesh, factor):
    xyz = np.array(mesh["positions"], dtype=float).reshape(-1, 3) * factor
    floor = float(xyz[:, 2].min())
    xyz[:, 2] -= floor
    rows = []
    for part, group in zip(mesh["parts"], solids(mesh, xyz)):
        pieces = group.decompose()
        # A negative inner shell carves a void in its enclosing positive shell.
        # Decomposing it would turn a courtyard or an existing void into mass.
        if any(s.volume() <= 0 for s in pieces):
            pieces = [group]
        for solid in pieces:
            rows.append(
                (part["name"], solid, *np.reshape(solid.bounding_box(), (2, 3)))
            )
    return rows, floor


def _fit(mesh, factor, purpose, text, use, *, domed=False, plan=None, feature=""):
    from wb.inherited import partition_levels
    from wb.retrofit import levels as feasible
    from wb.retrofit import requested_levels

    from .inscribed import combined

    bodies, floor = _bodies(mesh, factor)
    demand = requested_levels(text)
    preferred = (plan or {}).get("levels", 0)
    target = demand or preferred or (1 if _SINGLE.search(purpose) else 0)
    candidates = _candidates(bodies, max(hi[2] for _, _, _, hi in bodies), domed)
    # A trim, support or attached wing can sit a few cm below the actual
    # facade. Sweep again from that threshold, without filling the gap below.
    thresholds = sorted(
        {
            float(a[2])
            for _, _, a, b in bodies
            if 0.000001 < a[2] <= 0.13 and np.all(b - a >= _MINIMUM)
        }
    )[:3]
    for base in [0.0, *thresholds]:
        delta = np.array([0, 0, -base])
        shifted = (
            bodies
            if not base
            else [
                (mat, s.translate(delta), a + delta, b + delta)
                for mat, s, a, b in bodies
            ]
        )
        for low, high, z1, path, host in combined(shifted, _MINIMUM, target, domed):
            size = np.round(np.r_[high - low, z1] - _ALLOWANCE, 6).tolist()
            candidates.append(
                (
                    (),
                    size,
                    np.r_[(low + high) / 2, base + 0.04],
                    path,
                    bodies[host][0],
                    None,
                )
            )
    if bay := _enclosed_bay(bodies):
        candidates.append(bay)
    options = []
    seen = set()
    for _, dims, pivot, path, host, levels in candidates:
        pivot = pivot.round(6)
        key = (tuple(dims), tuple(pivot), path)
        if key in seen:
            continue
        seen.add(key)
        possible = feasible(dims)
        if not possible:
            continue
        if levels is None:
            levels = partition_levels(dims)
        preferred_count = target or max(1, (dims[2] - 0.28) / 3.7)
        recommended = min(possible, key=lambda n: abs(n - preferred_count))
        fits = use is None or np.all(np.sort(dims[:2]) >= sorted(use["minM"][:2]))
        area = dims[0] * dims[1]
        # Pick the largest working plate for the requested use. In the absence
        # of an explicit section, reward real additional storeys with stairs.
        merit = area * min(dims[2], 16) ** 0.08
        if not target:
            merit *= min(recommended, 16) ** 0.68
        score = (
            bool(target and target in possible),
            fits,
            bool(levels),
            merit,
            dims[2],
            -np.linalg.norm(pivot[:2]),
        )
        options.append(
            (score, dims, pivot, path, host, not levels, possible, recommended)
        )
    for _, dims, pivot, path, host, compact, possible, recommended in sorted(
        options, key=lambda row: row[0], reverse=True
    ):
        if path and not _contained(bodies, path, pivot, np.asarray(dims)):
            continue
        gate = _door(bodies, pivot, dims, path)
        origin = pivot.copy()
        origin[2] += floor
        return dict(
            version="MapRoom-1",
            units="m",
            axes="RH ENU",
            front="-Y",
            sizeM=dims,
            originM=origin.round(6).tolist(),
            host=host,
            purpose=purpose,
            feature=feature,
            compact=compact,
            cavity="solid" if path else "enclosedBay",
            levels=possible,
            recommended=recommended,
            entrance=bool(gate),
            **gate,
        )
    return None


def measure(mesh, scale=(1, 1, 1), *, purpose, text="", use=None):
    """Measure an explicitly identified building from another static generator.

    Input must be an unmodified, upright, closed Mesh-1 in local ENU with -Y
    frontage. Existing interior components and imported geometry are excluded.
    The caller verifies the actual instance binding and the orthogonal frame.
    """
    from wb.geometry import validate_mesh

    if (
        not isinstance(purpose, str)
        or not _BUILDING.search(purpose)
        or _OUTDOOR.search(purpose)
        or not isinstance(mesh, dict)
        or mesh.keys() - {"positions", "indices", "normals", "parts", "uv0"}
        or not mesh.get("parts")
    ):
        return None
    factor = np.asarray(scale, dtype=float)
    if factor.shape != (3,) or not np.isfinite(factor).all() or min(factor) <= 0:
        return None
    validate_mesh(mesh, 1 + max(p["slot"] for p in mesh["parts"]))
    return _fit(
        mesh,
        factor,
        purpose,
        text,
        use,
        domed=bool(re.search("温室|穹顶|dome", purpose, re.I)),
    )


def envelope(record, scale=(1, 1, 1), *, mesh=None, text="", use=None):
    """Return measured local metres, or None when no verified main room fits.

    Supply the retained WIR Mesh-1 for instance edits. A bare recipe is rebuilt
    and checked against its original content digest. Caller supplies the absolute
    world scale along each local axis and handles rotation and translation.
    """
    if not _habitable(record):
        return None
    factor = np.asarray(scale, dtype=float)
    if factor.shape != (3,) or not np.isfinite(factor).all() or min(factor) <= 0:
        return None
    if mesh is None:
        try:
            mesh = bespoke.restore(record)[0].buffers()[0]
        except (Invalid, ValueError, KeyError, TypeError):
            return None
    if not _matches(record, mesh):
        return None
    xyz = np.asarray(mesh["positions"], dtype=float).reshape(-1, 3)
    if not np.allclose(np.ptp(xyz, axis=0), record["sizeM"], atol=2e-6, rtol=0):
        return None
    return _fit(
        mesh,
        factor,
        record["purpose"],
        text,
        use,
        domed=any(op[0] == "dome" for op in record["ops"]),
        feature=record.get("feature", ""),
        plan=record.get("envelopePlan"),
    )
