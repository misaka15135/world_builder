"""StreetEdge-1. Roadside terraced planting. Local metres, X along the street."""

from math import ceil, cos, sin, tau
from random import Random

from wb.common import require
from wb.parametric.kit import Mesh
from wb.scene import trs

from .landscape import strip

VERSION = "StreetEdge-1"
WALL = (
    "ivory",
    "cream",
    "brick",
    "limestone",
    "stone",
    "oak",
    "walnut",
    "slate",
    "sage",
    "tile",
    "steel",
)
TOP = (
    "tile",
    "slate",
    "brick",
    "zinc",
    "walnut",
    "iron",
    "stone",
    "teal",
    "pine",
    "steel",
)
GUIDE = """ 按 brief.character 对照两侧风格，除非用户要求统一，避免各楼都用浅墙红顶、同款屋面和重复的门面。另交 finishes 对象，为每个地块 id 选 ["墙面色号","屋顶色号","坡侧景观"]，墙面选 wallPalette，屋面选 roofPalette。既有指定材料优先。坡侧景观仅在有空余路侧坡段时实施，按气候、地貌与户外使用选择 grove 分层树丛与林下灌木、border 矮墙花境、rock 砌石与露岩、none 保持开敞。禁植、限树、地块须开敞时相应禁用。手工塑造街区主次关系。"""


def finish(reply, lots, street):
    designs = reply.get("finishes", {})
    require(
        isinstance(designs, dict) and designs.keys() <= {l["id"] for l in lots},
        "finishes 只列本侧地块",
    )
    for lot in lots:
        if lot["id"] not in designs:
            continue
        a = designs[lot["id"]]
        require(
            isinstance(a, list)
            and len(a) == 3
            and a[0] in WALL
            and a[1] in TOP
            and a[2] in ("grove", "border", "rock", "none"),
            lot["id"]
            + f" 的 {str(a)[:84]} 无效。finishes 依次选墙面{WALL}、屋顶{TOP}、grove/border/rock/none",
        )
        use = a[2]
        if street.get("planting", "none") == "none" and use in ("grove", "border"):
            use = "none"
        lot["finish"] = dict(wall=a[0], roofColor=a[1], edge=use)
    return lots


def plan(b, h, pose):
    from .block import offset

    grade = b.get("grade")
    if not grade:
        return
    points = grade["pointsM"]
    edges = []
    for i, ((a, z), (c, t)) in enumerate(zip(points, points[1:])):
        if abs(t - z) < 1e-5 or c - a < 3.6:
            continue
        for side in (1, -1):
            rows = [l for l in b["lots"] if l["side"] == side]
            if not rows:
                continue
            row = min(
                rows, key=lambda l: abs(sum(b["shelves"][l["column"]][:2]) - a - c)
            )
            use = row.get("finish", {}).get("edge", "none")
            if use == "none":
                continue
            # An axis-aligned bed must stay beyond the sidewalk on a skewed ramp.
            v = b["centerM"] + side * (
                b["walkM"] + 0.36 + max(side * offset(b["path"], u) for u in (a, c))
            )
            depth = min(
                10.8, (b["acrossM"] - v if side == 1 else v) - b["rearM"] - 0.54
            )
            headroom = h - max(t, z)
            if depth < 3.5 or headroom < 1.75:
                continue
            edges.append(
                dict(
                    version=VERSION,
                    lot=row["id"],
                    side=side,
                    use=use,
                    planting=row["planting"],
                    pose=pose(a, v, z, 1),
                    lengthM=c - a,
                    depthM=depth,
                    riseM=t - z,
                    heightM=headroom,
                    seed=97 * i + side * 19 + int((c - a) * 31),
                )
            )
    if edges:
        b["edges"] = edges


def build(e):
    m = Mesh()
    rng = Random(e["seed"])
    s = e["side"]
    w = e["lengthM"]
    d = e["depthM"]
    use = e["use"]
    gradient = e["riseM"] / w
    count = max(1, ceil((w - 0.6) / 2.48))
    step = (w - 0.6) / count
    shade = rng.choice(("rose", "honey", "cream", "red"))
    for j in range(count):
        x0 = 0.3 + j * step + 0.009
        x1 = x0 + step - 0.018
        mid = (x0 + x1) / 2
        high = max(x0 * gradient, x1 * gradient)
        top = high + rng.uniform(0.22, 0.38)
        y = rng.uniform(0.12, 0.32)
        deep = min(
            d - 0.22,
            y
            + (rng.uniform(1.64, 2.18) if use == "border" else rng.uniform(2.64, 4.28)),
        )

        def terrace(col, l, r, start, end, z, lo=None):
            strip(
                m,
                col,
                l,
                r,
                *sorted((s * start, s * end)),
                z,
                z,
                # Clearance for independent 6-decimal rounding of ramp and wall meshes.
                l * gradient + 0.00004 if lo is None else lo,
                r * gradient + 0.00004 if lo is None else lo,
            )

        terrace("walnut" if use != "rock" else "stone", x0, x1, y + 0.19, deep, top)
        for j0 in range(3):
            part = (x1 - x0) / 3
            left = x0 + part * j0
            terrace(
                rng.choice(("stone", "limestone", "stone", "slate")),
                left + 0.005,
                left + part - 0.005,
                y,
                y + 0.19,
                top + 0.036,
            )
        terrace("limestone", x0, x1, y - 0.018, y + 0.208, top + 0.102, top + 0.036)
        n = 3 if use == "rock" else 6
        for k in range(n):
            x = x0 + 0.31 + (x1 - x0 - 0.62) * (k + 0.5) / n
            v = y + 0.62 + (k % 2) * 0.29 + rng.uniform(-0.08, 0.08)
            radius = rng.uniform(0.20, 0.32)
            if use == "rock":
                m.ball(
                    rng.choice(("slate", "stone", "limestone")),
                    [x, s * v, top + 0.094],
                    [radius, radius * 1.16, radius * 1.05],
                    n=7,
                    flat=True,
                )
                continue
            tint = rng.choice(("olive", "pine", "leaf", "sage"))
            m.ball(
                tint,
                [x, s * v, top + radius * 0.58],
                [radius, radius * 0.95, radius * 1.15],
                n=7,
                flat=True,
            )
            for l in range(3):
                u = x + 0.092 * (l - 1)
                bud = [
                    u,
                    s * (v + rng.uniform(-0.12, 0.12)),
                    top + radius * rng.uniform(1.48, 2.04),
                ]
                m.rod("leaf", [x, s * v, top], bud, 0.018, 5, 0.012)
                if use == "border" or k % 3 == 0:
                    m.ball(shade, bud, [0.066, 0.061, 0.074], n=5, flat=True)
        if use == "grove" and e["heightM"] > 3.5:
            plant(
                m,
                mid,
                s * (y + 1.98),
                top,
                min(4.65, e["heightM"] - 0.51) * rng.uniform(0.79, 1),
                e["planting"],
                rng,
            )
        if d - deep > 3.0 and use != "rock":
            # Low groundcover tapers into the undeveloped part of the parcel.
            for k in range(4):
                x = rng.uniform(x0 + 0.16, x1 - 0.16)
                v = s * rng.uniform(deep + 0.48, d - 0.45)
                tint = rng.choice(("leaf", "olive", "pine"))
                radius = rng.uniform(0.24, 0.48)
                terrace(
                    "walnut",
                    x - 0.043,
                    x + 0.043,
                    s * v - 0.043,
                    s * v + 0.043,
                    gradient * x + 0.14,
                )
                m.ball(
                    tint,
                    [x, v, gradient * x + radius + 0.05],
                    [0.38, 0.4, radius],
                    n=7,
                    flat=True,
                )
    return m


def plant(m, x, y, z, h, kind, rng):
    base = [x, y, z]
    joint = [x + 0.06, y, z + 0.55 * h]
    m.rod("walnut", base, joint, 0.124, 9, 0.085)
    if kind == "pine":
        for j in range(4):
            m.rod(
                ("pine", "leaf")[j % 2],
                [joint[0], y, z + h * (0.31 + 0.137 * j)],
                [joint[0], y, z + h * (0.59 + 0.136 * j)],
                0.87 - 0.145 * j,
                9,
                0.055,
            )
        return
    if kind == "palm":
        m.rod("oak", joint, [x, y, z + 0.84 * h], 0.085, 9, 0.092)
        for k in range(9):
            a = tau * k / 9
            m.rod(
                "leaf" if k % 2 else "olive",
                [x, y, z + 0.83 * h],
                [x + 0.91 * cos(a), y + 0.91 * sin(a), z + h * rng.uniform(0.68, 0.93)],
                0.131,
                7,
                0.037,
            )
        return
    phase = rng.random() * tau
    for k in range(6):
        a = phase + tau * k / 6
        r = 0.44 if k else 0.08
        crown = [
            x + r * cos(a),
            y + r * sin(a),
            z + h * (rng.uniform(0.57, 0.74) if k else 0.8),
        ]
        m.rod("oak", joint, crown, 0.059, 7, 0.026)
        m.ball(
            ("leaf", "olive", "pine")[k % 3],
            crown,
            [0.565, 0.54, 0.184 * h],
            n=8,
            flat=True,
        )


def add(world, edges):
    for i, e in enumerate(edges):
        key = f"street_edge_{i}"
        e["assetKey"] = key
        world.define(key, build(e))
        x, y, z, yaw = e["pose"]
        e["objectId"] = world.put(
            key, [x, y, z], "site", yaw=yaw, kind="verge", name=e["lot"] + " · 坡侧台地"
        )


def verify(objects, edges):
    for i, e in enumerate(edges):
        obj = objects.get(e["objectId"], {})
        mesh, _ = build(e).pack(e.get("assetKey", f"street_edge_{i}"), "compose")
        x, y, z, yaw = e["pose"]
        yield dict(
            lot=e["lot"],
            id=e["objectId"],
            use=e["use"],
            lengthM=e["lengthM"],
            meshMatched=obj.get("assetRef") == mesh.id
            and obj.get("transform") == trs([x, y, z], yaw),
        )


def recover(run, value, error):
    """Drop only conflicting optional beds. Recheck every retained object."""
    from copy import deepcopy

    from wb.common import canonical, digest
    from wb.scene import Conflict, Scene, SceneCheck

    data = deepcopy(value.data)
    design = data["settings"]["parametric"]["design"]
    ids = {e["objectId"] for e in design["edges"]}
    removed = set()
    while True:
        bad = (ids - removed).intersection(error.detail["objects"])
        if not bad or error.detail["code"] not in (
            "OUTSIDE_ROOM",
            "COLLISION",
            "CLEARANCE_CONFLICT",
        ):
            raise error
        require(
            all(o["kind"] == "verge" for o in data["objects"] if o["id"] in bad),
            "只能移除额外的坡侧布置",
        )
        data["settings"]["counts"]["verge"] -= len(bad)
        removed.update(bad)
        data["objects"] = [o for o in data["objects"] if o["id"] not in bad]
        design["edges"] = [e for e in design["edges"] if e["objectId"] not in bad]
        data["settings"]["layoutRef"] = digest(
            canonical([value.data["settings"]["layoutRef"], sorted(removed)])
        )
        candidate = Scene(data, value.assets)
        candidate.assets = candidate.subset()
        try:
            checked = SceneCheck().run(candidate)
        except Conflict as exc:
            error = exc
            continue
        run.log("street_edge_deferred", ids=sorted(removed))
        run.warnings.append(
            "坡侧附加景观发生冲突，已移除并重新检查场景 " + str(sorted(removed))
        )
        return candidate, checked
