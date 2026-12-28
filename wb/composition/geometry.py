"""Shape-1. Closed parts fitted to a local 100-unit design box, then metres."""

from functools import lru_cache, partial

import manifold3d as mf
import numpy as np

from wb.common import require, vector
from wb.parametric import reading, town
from wb.parametric.kit import EDIT_COLORS, PI, TAU, Mesh, X, Y, Z, cos, rot, sin

from . import botany, fine, fixtures, sports

PRIMITIVES = {
    "box": "长方体",
    "ball": "椭球",
    "cylinder": "竖圆柱",
    "drum": "正面横圆柱",
    "cone": "圆台",
    "dome": "半球穹顶",
    "bowl": "碗形回转体",
    "vase": "瓶形回转体",
    "ring": "水平圆环",
    "hoop": "正面竖环",
    "gear": "正面辐条齿轮，齿面在XZ，深度很小",
    "arch": "半圆拱",
    "frame": "矩形边框，最薄轴为法向",
    "grille": "百叶格栅",
    "panel": "带边框镶板",
    "column": "带柱头立柱",
    "slope": "向北上倾光伏板，内含电池格与边框，高度包含坡度升高量",
    "gable": "三角坡屋顶",
    "stairs": "台阶",
    "cross": "交叉支撑",
    "dish": "仰角天线盘",
    "lattice": "桁架塔",
    "pyramid": "四棱锥",
    "wheel": "轮胎，轴沿Y，直径在XZ方向",
    "pipe": "竖向管节",
    "facade": "多格窗框",
    "rail": "横向栏杆",
    "leaf": "细长叶片",
}
# Public Shape-1 names stay independent from the map generator's private keys.
# Only decorative exteriors are offered here. The editable "building" route is
# handled separately by composition.flow and retains its floor specifications.
SCENERY = {
    "pine_tree": "pine",
    "oak_tree": "oak",
    "palm_tree": "palm",
    "shrub": "scrub",
    "cactus": "cactus",
    "boulder": "rock",
    "fence": "fence",
    "billboard": "billboard",
    "traffic_light": "signal",
    "utility_pole": "utility",
    "windmill": "windmill",
    "water_tower": "waterTower",
    "fruit_stand": "stall",
    "shipping_container": "container",
    "dock_crane": "crane",
    "cargo_stack": "cargo",
    "wagon": "wagon",
    "sedan": "car",
    "box_truck": "truck",
    "motorboat": "boat",
    "cabin_shell": "cabin",
    "barn_shell": "barn",
    "warehouse_shell": "warehouse",
    "shop_shell": "shop",
    "station_shell": "station",
}


def _scenery(name):
    if name.endswith("_shell"):
        from wb.game_map.buildings import building

        return building(SCENERY[name], 0)[0]
    from wb.game_map.props import prop

    mesh, _ = prop(SCENERY[name], 0)
    if name in ("wagon", "sedan", "box_truck", "motorboat"):
        # Travel direction in the map is +X. Frontage in Compose is -Y.
        turn = rot(-PI / 2)
        for blocks in mesh.blocks.values():
            for xyz, _, normals in blocks:
                xyz[:] = xyz @ turn.T
                normals[:] = normals @ turn.T
    return mesh


PARTS = {
    **fine.TOOLS,
    **fixtures.TOOLS,
    **sports.TOOLS,
    "seat": reading.chair,
    "desk": reading.desk,
    "plant": botany.plant,
    "clock": reading.clock,
    "pendant": reading.pendant,
    "books": reading.volume,
    "case": reading.library_case,
    "globe": reading.globe,
    "tree": botany.tree,
    "streetlight": town.streetlight,
    "fountain": town.fountain,
    "stall": town.market,
    **{name: partial(_scenery, name) for name in SCENERY},
}
TOOLS = tuple(PRIMITIVES) + tuple(PARTS)
OP_LIMIT = 22
TRI_LIMIT = 90000


def lathe(name, m, c):
    profiles = {
        "dome": [(max(0.012, cos(i * PI / 40)), sin(i * PI / 40)) for i in range(21)],
        "bowl": [
            (0.2, 0),
            (0.25, 0.15),
            (0.5, 0.24),
            (0.77, 0.45),
            (0.94, 0.78),
            (1, 1),
        ],
        "vase": [
            (0.46, 0),
            (0.52, 0.05),
            (0.42, 0.1),
            (0.79, 0.21),
            (1, 0.42),
            (0.97, 0.6),
            (0.59, 0.78),
            (0.41, 0.92),
            (0.53, 0.98),
            (0.52, 1),
        ],
        "cone": [(1, 0), (0.06, 1)],
        "column": [
            (1, 0),
            (1, 0.055),
            (0.84, 0.06),
            (0.83, 0.105),
            (0.66, 0.14),
            (0.63, 0.86),
            (0.83, 0.89),
            (0.84, 0.94),
            (1, 0.95),
            (1, 1),
        ],
        "pipe": [(1, 0), (1, 0.06), (0.86, 0.065), (0.86, 0.93), (1, 0.94), (1, 1)],
    }
    m.turn(c, (0, 0, 0), profiles[name], 48)


def base_shape(name):
    if name in PARTS:
        return PARTS[name]()
    m = Mesh()
    c = "base"
    if name == "box":
        # A small rounded edge gives the fitted panel a continuous highlight.
        block = (
            mf.Manifold.cube((0.96, 0.96, 0.96), True)
            .minkowski_sum(mf.Manifold.sphere(0.02, 12))
            .to_mesh()
        )
        v = block.vert_properties[:, :3].astype(float)
        m.add(c, v, block.tri_verts, v - np.clip(v, -0.48, 0.48))
    elif name in ("ball", "leaf"):
        m.ball(c, (0, 0, 0), (1, 1, 1), 40 if name == "ball" else 16)
    elif name in ("cylinder", "drum"):
        m.turn(
            c,
            (0, 0, 0),
            [
                (0.966, 0),
                (0.988, 0.006),
                (1, 0.021),
                (1, 0.979),
                (0.988, 0.994),
                (0.966, 1),
            ],
            64,
            Z if name == "cylinder" else Y,
        )
    elif name in ("cone", "vase", "bowl", "column", "pipe", "dome"):
        lathe(name, m, c)
    elif name in ("ring", "hoop", "arch"):
        m.arc(
            c,
            (0, 0, 0),
            1,
            0.15,
            0.25,
            PI if name == "arch" else TAU,
            64,
            axis=Z if name == "ring" else (0, -1, 0),
        )
    elif name == "gear":
        m.arc(c, (0, 0, 0), 0.8, 0.14, 0.14, TAU, 72)
        m.rod(c, (0, -0.12, 0), (0, 0.12, 0), 0.24, 32)
        for j in range(32):
            a = TAU * j / 32
            m.box(
                c, (0.924 * cos(a), 0, 0.924 * sin(a)), (0.14, 0.12, 0.103), rot(-a, Y)
            )
            if j % 4 == 0:
                m.rod(c, (0, 0, 0), (0.8 * cos(a), 0, 0.8 * sin(a)), 0.046, 12)
        for j in range(8):
            a = TAU * j / 8
            x, z = 0.163 * cos(a), 0.163 * sin(a)
            m.rod("iron", (x, -0.13, z), (x, 0.13, z), 0.038, 8)
    elif name == "wheel":
        m.rod(c, (0, -0.38, 0), (0, 0.38, 0), 0.95, 48)
        for s in (-1, 1):
            m.rod("steel", (0, 0.38 * s, 0), (0, 0.43 * s, 0), 0.64, 36)
            m.rod("iron", (0, 0.43 * s, 0), (0, 0.46 * s, 0), 0.3, 24)
        for j in range(32):
            a = TAU * j / 32
            m.box(c, (0.95 * cos(a), 0, 0.95 * sin(a)), (0.07, 0.78, 0.1), rot(-a, Y))
    elif name in ("frame", "panel", "grille", "facade"):
        for s in [-1, 1]:
            m.box(c, (s * 0.47, 0, 0), (0.06, 0.1, 1))
            m.box(c, (0, 0, s * 0.47), (0.88, 0.1, 0.06))
        if name == "panel":
            m.box(c, (0, 0.035, 0), (0.9, 0.05, 0.9))
            for x in (-0.395, 0.395):
                for z in (-0.395, 0.395):
                    m.rod("brass", (x, 0, z), (x, -0.032, z), 0.019, 16)
        if name == "grille":
            for j in range(10):
                m.box(c, (0, 0, (j - 4.5) * 0.088), (0.91, 0.1, 0.04), rot(-0.39, X))
        if name == "facade":
            m.box("glass", (0, 0.04, 0), (0.9, 0.03, 0.9))
            for j in (-0.22, 0, 0.22):
                m.box(c, (j, 0, 0), (0.022, 0.051, 0.9))
                m.box(c, (0, 0, j), (0.9, 0.052, 0.022))
    elif name == "slope":
        angle = rot(0.44, X)
        m.box("steel", (0, 0, 0), (1, 1, 0.054), angle)
        for j in range(8):
            for i in range(12):
                m.box(
                    c,
                    angle @ [(i - 5.5) * 0.081, (j - 3.5) * 0.121, 0.029],
                    (0.079, 0.118, 0.011),
                    angle,
                )
        for sign in (-1, 1):
            m.box("silver", angle @ [sign * 0.493, 0, 0.022], (0.014, 1, 0.034), angle)
    elif name == "gable":
        m.profile(c, [(-1, 0), (1, 0), (0, 1)], 0, 2)
    elif name == "stairs":
        for j in range(8):
            m.box(c, (0, j, (j + 1) / 2), (8, 1, j + 1))
    elif name == "pyramid":
        m.turn(c, (0, 0, 0), [(1, 0), (0.02, 1)], 4)
    elif name == "cross":
        for s in (-1, 1):
            m.beam(c, (s, 0, 0), (-s, 0, 2), 0.15)
    elif name == "dish":
        normal = rot(PI * 0.30, X) @ Z
        profile = [
            (0.08, 0),
            (0.28, 0.03),
            (0.6, 0.128),
            (0.86, 0.246),
            (1, 0.35),
            (0.98, 0.39),
            (0.84, 0.285),
            (0.57, 0.17),
            (0.25, 0.094),
            (0.075, 0.073),
        ]
        m.turn(c, (0, 0, 0), profile, 64, normal)
        for j in range(24):
            a = j * TAU / 24
            for (r, z), (s, t) in zip(profile[:4], profile[1:5]):
                m.rod(
                    "steel",
                    rot(0.30 * PI, X) @ [r * cos(a), r * sin(a), z],
                    rot(0.30 * PI, X) @ [s * cos(a), s * sin(a), t],
                    0.012,
                    10,
                )
        for i in range(3):
            a = i * TAU / 3
            m.rod(
                "iron",
                rot(PI * 0.30, X) @ [0.96 * cos(a), 0.96 * sin(a), 0.36],
                normal * 0.89,
                0.016,
                12,
            )
        m.rod(c, normal * 0.81, normal * 0.99, 0.11, 24)
    elif name == "lattice":
        for i in range(4):
            R = rot(PI * i / 2)
            m.rod(c, R @ [-0.5, -0.5, 0], R @ [-0.5, -0.5, 4], 0.046, 12)
            for j in range(4):
                for s in (-0.5, 0.5):
                    m.rod(c, R @ [s, -0.5, j], R @ [-s, -0.5, j + 1], 0.023, 10)
    elif name == "rail":
        for j in range(14):
            m.rod(c, (j, 0, 0), (j, 0, 4), 0.09, 10)
        for z in (0.15, 3.9):
            m.rod(c, (-0.08, 0, z), (13.08, 0, z), 0.15, 16)
    else:
        raise ValueError("未登记的工具")
    return m


def bounds(mesh):
    v = np.vstack([verts for items in mesh.blocks.values() for verts, _, _ in items])
    return v.min(0), v.max(0)


def append_fit(dest, src, center, extent, mat=None, angle=0, origin=None):
    lo, hi = bounds(src)
    scale = np.asarray(extent) / (hi - lo)
    R = rot(angle)
    for color, items in src.blocks.items():
        family, sep, part = color.partition("@")
        finish = (mat if family == "base" and mat else family) + sep + part
        for v, f, n in items:
            points = (v - (lo + hi) / 2) * scale + center
            if origin is not None:
                points = (points - origin) @ R.T + origin
            dest.add(finish, points, f, (n / scale) @ R.T)


@lru_cache(maxsize=len(TOOLS))
def prototype(name):
    mesh = base_shape(name)
    return mesh, sum(len(f) for group in mesh.blocks.values() for _, f, _ in group)


def scenery_sizes(features):
    """Measured width, depth, height in metres for the selected models only."""
    sizes = {}
    for name in features:
        if name in sports.DEFAULTS:
            sizes[name] = list(sports.DEFAULTS[name])
        elif name in SCENERY:
            low, high = bounds(prototype(name)[0])
            sizes[name] = (high - low).round(4).tolist()
    return sizes


def check_ops(ops):
    require(
        isinstance(ops, list) and 1 <= len(ops) <= OP_LIMIT,
        "每种构件须有 1–22 条建模指令",
    )
    cost = 0
    count = 0
    for op in ops:
        require(
            isinstance(op, list) and len(op) in (8, 9), "构件指令需要8项或含阵列的9项"
        )
        tool, mat = op[:2]
        require(
            tool in TOOLS and isinstance(mat, str) and mat in EDIT_COLORS,
            "未知工具或材质 " + str(op[:2])[:100],
        )
        require(
            vector(op[2:5], 3, -25, 125) and vector(op[5:8], 3, 0.2, 125),
            "构件中心或尺寸超出局部设计框",
        )
        n = 1
        if len(op) == 9:
            pattern = op[8]
            require(
                isinstance(pattern, list) and len(pattern) == 3,
                "阵列必须是 [轴,份数,间隔]",
            )
            axis, n, step = pattern
            require(
                axis in ("x", "y", "z", "orbit")
                and type(n) is int
                and 2 <= n <= 32
                and vector([step], 1, 0, 100),
                "阵列参数无效",
            )
            if axis != "orbit":
                require(
                    step > 0 and op[2 + "xyz".index(axis)] + step * (n - 1) <= 125,
                    "线性阵列末端越界",
                )
            else:
                require(
                    step == 0 and (op[2] != 50 or op[3] != 50),
                    "环形阵列需要偏心和零步长",
                )
        cost += prototype(tool)[1] * n
        count += n
    require(count <= 160 and cost <= TRI_LIMIT, "原型展开超出160个部件或9万三角面")
    return cost


def connect(blocks):
    """Join detached design boxes to their nearest neighbours before fitting.
    Distances use prototype coordinates, not physical contact or mesh booleans.
    """
    boxes = np.asarray([bounds(b) for b in blocks])
    lo, hi = boxes[:, 0], boxes[:, 1]
    delta = np.maximum(lo[:, None] - hi[None, :], 0)
    delta -= delta.transpose(1, 0, 2).copy()
    costs = np.linalg.norm(delta, axis=2)
    root = int(np.argmax(np.prod(hi - lo, axis=1)))
    done = np.zeros(len(blocks), dtype=bool)
    done[root] = True
    offsets = np.zeros_like(lo)
    for _ in range(len(blocks) - 1):
        candidate = np.where(done[:, None] & ~done[None, :], costs, np.inf)
        i, j = np.unravel_index(candidate.argmin(), candidate.shape)
        offsets[j] = offsets[i] + delta[i, j]
        done[j] = True
    for block, offset in zip(blocks, offsets):
        for parts in block.blocks.values():
            for v, _, _ in parts:
                v += offset


def orient_frame(src, extent):
    # Turn the opening towards the shortest design axis before fitting.
    x, y, z = extent
    if y <= min(x, z):
        return src
    matrix = rot(PI / 2, X if z < x else Z)
    turned = Mesh()
    for c, pieces in src.blocks.items():
        for v, f, n in pieces:
            turned.add(c, v @ matrix.T, f, n @ matrix.T)
    return turned


ROUND_XZ = {"gear", "clock", "wheel", "hoop", "drum"}
ROUND_XY = {"ring", "pipe", "column", "vase", "bowl"}


def refine(blocks, names, size):
    # Alternate the metric diameter and overall extent constraints. A final
    # check refuses an infeasible request instead of distorting the feature.
    for attempt in range(5):
        connect(blocks)
        boxes = np.array([bounds(b) for b in blocks])
        low, high = boxes[:, 0].min(0), boxes[:, 1].max(0)
        scale = np.array(size) / (high - low)
        worst = 0
        for i, (block, name) in enumerate(zip(blocks, names)):
            axes = [0, 2] if name in ROUND_XZ else [0, 1] if name in ROUND_XY else []
            if not axes or len(names) == 1:
                continue
            lo, hi = boxes[i]
            diam = (hi - lo)[axes] * scale[axes]
            error = diam.max() / diam.min() - 1
            if error < 0.002:
                continue
            worst = max(worst, error)
            if attempt == 4:
                require(
                    error < 0.035,
                    f"{name} 圆形直径误差 {error:.1%}，请调整外壳与圆件占比",
                )
                continue
            factors = np.ones(3)
            factors[axes] = diam.min() / diam
            for pieces in block.blocks.values():
                for v, _, n in pieces:
                    v[:] = (v - (lo + hi) / 2) * factors + (lo + hi) / 2
                    n /= factors
        if worst < 0.002:
            break
    return low, high


def inspect_components(blocks, names, features):
    """Reject duplicate solids and probe exterior access to required details."""
    from wb.scene import solids

    boxes = np.array([bounds(b) for b in blocks])
    cache = {}

    def bodies(i):
        if i not in cache:
            m, slots = blocks[i].pack("inspect", "compose")
            cache[i] = solids(m.mesh, np.reshape(m.mesh["positions"], (-1, 3)))
        return cache[i]

    for i, (name, block) in enumerate(zip(names, blocks)):
        require(
            not any(
                names[j] == name and np.allclose(boxes[j], boxes[i], atol=1e-6, rtol=0)
                for j in range(i)
            ),
            f"第{i + 1}个构件 {name} 与同类完全重叠",
        )
        if name not in features or name in (
            "box",
            "cylinder",
            "pipe",
            "frame",
            "column",
        ):
            continue
        verts = np.vstack([v for group in block.blocks.values() for v, _, _ in group])
        views = [(1, -1), (1, 1), (2, 1), (0, 1), (0, -1)]
        if name in ("clock", "gear", "grille", "facade"):
            views = views[:1]
        if name == "slope":
            views = [(2, 1)]
        visible = False
        for axis, sign in views:
            # Project the nearest surface vertices toward each inspection direction.
            for idx in np.argsort(-sign * verts[:, axis])[
                : max(1, len(verts) // 3) : max(1, len(verts) // 30)
            ]:
                a = verts[idx].copy()
                a[axis] += sign * 1e-5
                b = a.copy()
                b[axis] += sign * 600
                candidates = np.flatnonzero(
                    np.all(
                        (boxes[:, 0] <= np.maximum(a, b))
                        & (boxes[:, 1] >= np.minimum(a, b)),
                        axis=1,
                    )
                )
                if not any(
                    s.ray_cast(a, b) for j in candidates if j != i for s in bodies(j)
                ):
                    visible = True
                    break
            if visible:
                break
        require(visible, f"第{i + 1}个关键构件 {name} 采样视线全部被遮挡，请移至外表面")


def assemble(ops, size, features=None):
    check_ops(ops)
    if (
        len(ops) == 1
        and len(ops[0]) == 8
        and ops[0][0] in sports.TOOLS
        and features == {ops[0][0]: 1}
    ):
        # A reserved activity ground needs real hoop and net heights. Unqualified
        # Shape-1 uses (including miniature models) retain ordinary design-box fit.
        return sports.build(ops[0][0], size)
    blocks = []
    names = []
    for op in ops:
        tool, mat = op[:2]
        src, _ = prototype(tool)
        if tool == "frame":
            src = orient_frame(src, op[5:8])
        axis, n, step = op[8] if len(op) == 9 else ("x", 1, 0)
        for i in range(n):
            pos = np.array(op[2:5], float)
            orbit = axis == "orbit"
            if not orbit:
                pos["xyz".index(axis)] += step * i
            block = Mesh()
            blocks.append(block)
            names.append(tool if not orbit or tool not in ROUND_XZ else tool + "@orbit")
            append_fit(
                block,
                src,
                pos,
                op[5:8],
                mat,
                i * TAU / n if orbit else 0,
                np.array([50, 50, 0]),
            )
    low, high = refine(blocks, names, size)
    if features:
        inspect_components(blocks, names, features)
    mesh = fixtures.Assembly()
    scale = np.array(size) / (high - low)
    for b in blocks:
        for color, pieces in b.blocks.items():
            for v, f, normals in pieces:
                mesh.add(
                    color,
                    (v - (low + high) / 2) * scale + [0, 0, size[2] / 2],
                    f,
                    normals / scale,
                )
    return mesh
