"""Envelope-1. Agent-designed wings in percentages, centred at the ENU footprint."""

import math

import numpy as np

from wb.common import fields, require, vector
from wb.landmark_skin import VERSION as LANDMARK_VERSION
from wb.landmark_skin import recipe as landmark_recipe  # noqa: F401
from wb.parametric.kit import rot

from . import massing, section
from .forms import Shapes
from .plan import COLORS

GUIDE = """你负责独立建造这一类型的建筑。根据技能和地形设计轮廓，不要照搬相邻建筑。返回 {"variants":[{"wings":[[50,60,88,64,100,"hip"],[49,16,36,28,65,"gable"]],"roof":"slate","detail":"timber","bays":3}]}。普通建筑给出1到3种方案，单体地标一个。简单建筑用一个主体即可，需要时增加翼楼、门廊或塔亭。每行依次是中心x、中心y、宽、深、总高、屋面。数值均为包围盒的百分数，西南(0,0)，东北(100,100)，每翼宽深至少10，中心加减半宽深不得越界。高度20至100，最高一翼必须100。屋面可选 gable 双坡、hip 四坡、dome 穹顶、spire 尖顶、flat 露台、windcatcher 四面带风口的通风塔。提及风塔或捕风塔时，用最高翼的 windcatcher 表达，其他翼高度不超过65%。roof 从 colors 选一个屋顶色，detail 选 timber 木构、arcade 拱廊、bands 横带、plain 简洁，bays 是每面开间数2至5。需要玻璃幕墙、现代高层或原有工具更适合时可返回 {"variants":[]}。非现代题材优先独立设计。"""


PERIOD = """ 本场传统聚落必须自行设计，禁止空数组。采用符合当地时代的真实屋面和材料，避免玻璃幕墙、霓虹和跨时代设备。按用途确定体量和主入口，住宅与公共建筑可用高度或屋面作区分。地标可在方案内另给 emblem 选择 cross 十字、shield 盾徽、scales 天平、none 无。"""


LANDMARK = """你是这栋重点建筑的独立建筑师。先阅读 building 的用途、空间和风格要求，按 target.size 的实际比例组织有辨识度的平面、入口和天际线。区别于 neighbors 的构思，禁止用普通住宅加标牌替代公共建筑。避免所有地标都采用满铺主楼加矩形门斗。
只返回一个方案 {"variants":[{"wings":[],"roof":"slate","detail":"arcade","bays":4}]}。wings 填1至8个相互衔接的体量，按需要留出院心、错开前缘或形成高低跨。每翼是数组 [中心x,中心y,宽,深,总高,屋面,主体]。前五项均按整栋外廓的百分数，西南(0,0)，东北(100,100)，南侧临主入口。宽深至少10，高20至100，最高翼为100。不要使其他屋顶遮住钟塔或穹顶。相交时突出体量应高出相邻屋脊。
主体按空间功能自由组合 rect 直墙、round 圆或椭圆厅、octagon 八角鼓座、portico 通透柱廊或门厅、terrace 逐级收分。屋面选 gable 双坡、hip 四坡、dome 穹顶、spire 尖顶、flat 露台、vault 桶拱、shell 扇形曲面、windcatcher 通风塔。桶拱和扇形曲面可以设在柱廊或高厅上。windcatcher 使用 rect。历史题材避免现代构造。roof 为 colors 中的屋顶颜色，detail 取 timber 木构、arcade 拱廊、bands 横带或 plain 简洁，bays 2到5。需要简洁几何时也可用单一有特点的体量。仅当用户明确要求简单矩形体时可额外在最外层用 simpleQuote 逐字摘录依据。"""

ARENA = """ 如果单体地标的主要功能是围绕露天场地观赛或表演，例如斗兽场或露天竞技场，使用环形看台而非翼楼，完整回复 {"variants":[{"form":"arena","tiers":3,"bays":40,"roof":"stone"}]}。tiers 是环廊层数1至4，bays 是每圈拱数24、32、40或48，roof 为压顶石材色。其余地标沿用翼楼协议。"""


def traditional(rows):
    require(
        rows
        and all(
            r["roof"]
            in "clay tile brick rust slate patina ivory stone oak walnut copper bronze indigo ochre red sand cream teal gold maple".split()
            for r in rows
        ),
        "需用传统屋面，如 clay、tile、brick、slate、patina，不可用现代材质或空方案",
    )


def validate(r, landmark):
    fields(r, "variants")
    rows = r["variants"]
    require(isinstance(rows, list) and len(rows) <= 3, "每个地块至多3种方案")
    if not rows:
        return []
    valid = []
    last = "没有可用的翼楼方案"
    for row in rows:
        try:
            if isinstance(row, dict) and row.get("form") == "arena":
                fields(row, "form tiers bays roof")
                require(
                    landmark
                    and type(row["tiers"]) is int
                    and 1 <= row["tiers"] <= 4
                    and type(row["bays"]) is int
                    and row["bays"] in (24, 32, 40, 48)
                    and isinstance(row["roof"], str)
                    and row["roof"] in COLORS,
                    "露天竞技场仅用于地标，请核对环廊层数、拱数和颜色",
                )
            else:
                check_variant(row)
        except (ValueError, TypeError, KeyError, IndexError) as exc:
            last = str(exc)
            continue
        valid.append(row)
    require(valid, last)
    return valid[:1] if landmark else valid


def check_variant(row):
    fields(row, "wings roof detail bays" + (" emblem" if "emblem" in row else ""))
    require(
        row.get("emblem", "none") in ("none", "shield", "scales", "cross"), "标志无效"
    )
    raw = row["wings"]
    require(isinstance(raw, list) and 1 <= len(raw) <= 8, "需1至8翼")
    wings = []
    for wing in raw:
        if isinstance(wing, dict):
            fields(wing, "box body cap")
            require(
                isinstance(wing["box"], list) and len(wing["box"]) == 5,
                "box 只填五个百分数",
            )
            wing = [*wing["box"], wing["cap"], wing["body"]]
        require(
            isinstance(wing, list)
            and len(wing) in (6, 7)
            and vector(wing[:5], 5, 0, 100),
            "翼楼参数错误",
        )
        x, y, w, d, h, roof = wing[:6]
        body = wing[6] if len(wing) == 7 else "rect"
        require(body in massing.ALL_BODIES, "主体选 " + "/".join(massing.ALL_BODIES))
        section.compatible(body, roof)
        require(
            3 <= w
            and 3 <= d
            and h >= 5
            and roof
            in (
                "gable",
                "hip",
                "dome",
                "spire",
                "flat",
                "windcatcher",
                *massing.CURVED,
                *section.CAPS,
            ),
            f"翼楼 {wing} 的宽、深至少3，高至少5，cap 只能填形状 gable/hip/dome/spire/flat/windcatcher/vault/shell/saw/monitor/swept/tiered/rim；材质只在外层 roof 填写",
        )
        # A repeated primitive adds coincident faces, not another instance.
        # Compare all six fields before scaling and rounding the heights.
        x = max(w / 2, min(x, 100 - w / 2))
        y = max(d / 2, min(y, 100 - d / 2))
        part = [x, y, w, d, h, roof]
        if body != "rect":
            part.append(body)
        if part not in wings:
            wings.append(part)
    for axis in (0, 1):
        lo = min(a[axis] - a[axis + 2] / 2 for a in wings)
        hi = max(a[axis] + a[axis + 2] / 2 for a in wings)
        for a in wings:
            a[axis] = 100 * (a[axis] - lo) / (hi - lo)
            # A full span can round to 100.00000000000001 and fail on replay.
            a[axis + 2] = min(100, 100 * a[axis + 2] / (hi - lo))
    peak = max(a[4] for a in wings)
    for wing in wings:
        wing[4] = round(100 * wing[4] / peak, 4)
    require(
        len(wings) == 1 or len({tuple(a[:4]) for a in wings}) > 1,
        "重合的翼楼请合并为一个主体",
    )
    require(
        row["roof"] in COLORS
        and row["detail"] in ("timber", "arcade", "bands", "plain")
        and type(row["bays"]) is int
        and 2 <= row["bays"] <= 5,
        "材质、细部或开间不符",
    )
    row["wings"] = wings


def arena(recipe):
    """Unit footprint. Open central floor, stepped seating and stacked arched galleries."""
    m = Shapes()
    count, tiers = recipe["bays"], recipe["tiers"]
    height = 1 / tiers
    stone = recipe["roof"]
    m.rod("sand", (0, 0, 0), (0, 0, 0.035), 0.23, count)

    def ring(color, inner, outer, bottom, top):
        m.arc(
            color,
            (0, 0, (bottom + top) / 2),
            (outer + inner) / 2,
            outer - inner,
            top - bottom,
            angle=math.tau,
            n=count,
            axis=(0, 0, 1),
        )

    for i in range(12):
        ring(
            stone if i % 4 == 0 else "limestone",
            0.23 + 0.016 * i,
            0.246 + 0.016 * i,
            0,
            0.1 + 0.053 * i,
        )
    angle = math.pi / count
    half = 0.476 * math.sin(angle)
    radius = 0.476 * math.cos(angle)
    for tier in range(tiers):
        z = tier * height
        spring = z + 0.48 * height
        top = z + 0.90 * height
        ring("wall", 0.422, 0.496, z, z + 0.07 * height)
        ring(stone, 0.422, 0.5, top, z + height)
        # One bay faces south. Rotate it at equal intervals around the ring.
        bay = Shapes()
        bay.box("wall", (-half, -radius, (z + top) / 2), (half * 0.48, 0.036, top - z))
        bay.box(
            "ivory",
            (-half, -radius - 0.018, spring),
            (half * 0.58, 0.009, 0.07 * height),
        )
        edge = [
            (
                -0.76 * half * math.cos(j * math.pi / 10),
                spring + 0.32 * height * math.sin(j * math.pi / 10),
            )
            for j in range(11)
        ]
        for a, b in zip(edge, edge[1:]):
            bay.profile("wall", [a, b, (b[0], top), (a[0], top)], -radius, 0.036)
        for i in range(count):
            matrix = rot((2 * i + 1) * angle)
            for color, blocks in bay.blocks.items():
                for verts, faces, normals in blocks:
                    m.blocks[color].append(
                        (np.round(verts @ matrix.T, 6), faces, normals @ matrix.T)
                    )
    return m


def build(recipe, levels, mirror, compact=False):
    if recipe.get("version") == LANDMARK_VERSION:
        from wb.landmark_skin import build as landmark_shell

        return landmark_shell(recipe, compact=compact)
    if recipe.get("version") == "Farmstead-1":
        from . import farmstead

        return farmstead.build(recipe)
    if "use" in recipe:
        from .vernacular import build as assembly

        return assembly(
            recipe["use"],
            recipe["roof"],
            recipe["bays"],
            mirror,
            dragon=recipe.get("dragon", False),
        )
    if recipe.get("form") == "arena":
        return arena(recipe)
    m = Shapes()
    roof = recipe["roof"]
    detail = recipe["detail"]
    n = min(2, recipe["bays"]) if compact else recipe["bays"]
    for cx, cy, width, depth, height, kind, *body in recipe["wings"]:
        x = (cx / 100 - 0.5) * (-1 if mirror else 1)
        y = cy / 100 - 0.5
        w, d, h = width / 100, depth / 100, height / 100
        if body or kind in massing.CURVED or kind in section.CAPS:
            massing.wing(
                m,
                (x, y, 0),
                (w, d, h),
                kind,
                body[0] if body else "rect",
                roof,
                detail,
                1 if compact else max(1, min(4, round(levels * h))),
                n,
            )
            continue
        top = (
            h
            * dict(
                gable=0.76, hip=0.73, dome=0.66, spire=0.56, flat=0.93, windcatcher=0.54
            )[kind]
        )
        m.block("wall", x, y, top / 2, w * 0.9, d * 0.9, top)
        m.block("trim", x, y, top * 0.965, w * 0.98, d * 0.98, top * 0.07)
        if kind == "gable":
            m.profile(roof, [(x - w / 2, top), (x + w / 2, top), (x, h)], y, d)
        elif kind == "hip":
            pts = [
                (x + i * w * r, y + j * d * s, z)
                for z, r, s in [(top, 0.5, 0.5), (h, 0.21, 0.035)]
                for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
            ]
            m.add(
                roof,
                pts,
                [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7]]
                + [
                    tri
                    for i in range(4)
                    for j in [(i + 1) % 4]
                    for tri in ([i, j, j + 4], [i, j + 4, i + 4])
                ],
            )
        elif kind == "windcatcher":
            # The shaft rises through the roof. Open slots between the piers keep the sky visible.
            side = min(w, d) * 0.67
            m.block("wall", x, y, h * 0.65, side, side, h * 0.22)
            m.block(roof, x, y, h * 0.77, side * 1.18, side * 1.18, h * 0.02)
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    if i or j:
                        m.block(
                            "wall",
                            x + i * side * 0.44,
                            y + j * side * 0.44,
                            h * 0.87,
                            side * 0.12,
                            side * 0.12,
                            h * 0.18,
                        )
            m.block(roof, x, y, h * 0.98, side * 1.24, side * 1.24, h * 0.04)
        elif kind == "flat":
            m.block(roof, x, y, (top + h) / 2, w, d, h - top)
        else:
            r = min(w, d) * 0.47
            rise = h - top
            m.turn(
                roof,
                (x, y, top),
                [
                    (r, 0),
                    (r * 0.89, rise * 0.45),
                    (r * 0.58, rise * 0.8),
                    (r * 0.08, rise),
                ]
                if kind == "dome"
                else [(r, 0), (r * 0.03, rise)],
                12,
            )
        floors = min(2 if len(recipe["wings"]) >= 4 else 4, max(1, round(levels * h)))
        if compact:
            floors = 1
        for axis in range(2):
            a, b = (d, w) if axis else (w, d)
            for sign in (-1, 1):

                def panel(c, u, z, span, t, axis=axis, sign=sign, a=a, b=b, x=x, y=y):
                    v = sign * b * 0.457
                    if axis:
                        m.block(c, x + v, y + u, z, b * 0.014, span, t)
                    else:
                        m.block(c, x + u, y + v, z, span, b * 0.014, t)

                for j in range(floors):
                    pitch = top / floors
                    if detail in ("timber", "bands"):
                        panel("trim", 0, pitch * (j + 0.08), a * 0.91, pitch * 0.09)
                    for i in range(n):
                        u = ((i + 0.5) / n - 0.5) * a * 0.85
                        door = j == 0 and i == n // 2 and axis == 0 and sign < 0
                        panel(
                            "iron" if door else "window",
                            u,
                            pitch * (j + (0.35 if door else 0.53)),
                            a * 0.41 / n,
                            pitch * (0.7 if door else 0.38),
                        )
                        if detail == "arcade" and not axis and j == 0 and not compact:
                            radius = min(0.36 * a / n, pitch * 0.2)
                            m.arc(
                                "trim",
                                (x + u, y + sign * b * 0.47, pitch * 0.71),
                                radius,
                                radius * 0.18,
                                b * 0.022,
                                n=7,
                            )
                        elif detail == "arcade":
                            panel(
                                "trim",
                                u,
                                pitch * (j + 0.79),
                                a * 0.59 / n,
                                pitch * 0.08,
                            )
                if detail in ("timber", "arcade"):
                    for i in range(n + 1):
                        panel(
                            "iron" if detail == "timber" else "trim",
                            (i / n - 0.5) * a * 0.86,
                            top * 0.48,
                            a * 0.08 / n,
                            top * 0.96,
                        )
    symbol = recipe.get("emblem", "none")
    if symbol != "none":
        a = min(recipe["wings"], key=lambda a: a[1] - a[3] / 2)
        x, y, w, d, h = [q / 100 for q in a[:5]]
        x = (x - 0.5) * (-1 if mirror else 1)
        y = y - 0.5 - d * 0.492
        span = min(0.13, w * 0.34, h * 0.32)
        z = h * 0.42
        m.block("walnut", x, y, z, span, 0.012, span)

        def bar(u, v, b, t):
            m.block(
                "gold", x + span * u, y - 0.008, z + span * v, span * b, 0.006, span * t
            )

        if symbol == "cross":
            bar(0, 0, 0.12, 0.82)
            bar(0, 0.14, 0.62, 0.12)
        elif symbol == "shield":
            for j in range(5):
                bar(0, 0.3 - j * 0.15, 0.75 - 0.14 * j, 0.14)
        else:
            bar(0, 0, 0.07, 0.78)
            bar(0, 0.24, 0.83, 0.08)
            for j in (-0.31, 0.31):
                bar(j, 0.035, 0.04, 0.42)
                bar(j, -0.2, 0.29, 0.08)
    if recipe.get("apparatus"):
        from .apparatus import mount

        return mount(m, recipe, mirror)
    return m


def budgeted(recipe, levels, mirror, budget):
    if recipe.get("version") == LANDMARK_VERSION:
        # Preserve the floor count and the core while bounding detail in
        # dense views. The incoming budget may be for the entire city.
        budget = min(50_000, budget)
    model = build(recipe, levels, mirror)
    if (
        sum(len(faces) for blocks in model.blocks.values() for _, faces, _ in blocks)
        > budget
    ):
        model = build(recipe, levels, mirror, compact=True)
    return model
