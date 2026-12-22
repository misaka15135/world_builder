"""Envelope-1. Agent-designed wings in percentages, centred at the ENU footprint."""

from wb.common import fields, require, vector

from .forms import Shapes
from .plan import COLORS

GUIDE = """你负责独立建造这一类型的建筑。根据技能和地形设计轮廓，不要照搬相邻建筑。返回 {"variants":[{"wings":[[50,60,88,64,100,"hip"],[49,16,36,28,65,"gable"]],"roof":"slate","detail":"timber","bays":3}]}。普通建筑给出2到3种不同方案，单体地标一个。每种方案2至5个主楼、翼楼、门廊或塔亭，联合成有层次的轮廓。每行依次是中心x、中心y、宽、深、总高、屋面。数值均为包围盒的百分数，西南(0,0)，东北(100,100)，每翼宽深至少10，中心加减半宽深不得越界。高度20至100，最高一翼必须100。屋面可选 gable 双坡、hip 四坡、dome 穹顶、spire 尖顶、flat 露台、windcatcher 四面带风口的通风塔。提及风塔或捕风塔时，用最高翼的 windcatcher 表达，其他翼高度不超过65%。roof 从 colors 选一个屋顶色，detail 选 timber 木构、arcade 拱廊、bands 横带、plain 简洁，bays 是每面开间数2至5。需要玻璃幕墙、现代高层或原有工具更适合时可返回 {"variants":[]}。非现代题材优先独立设计。"""


PERIOD = """ 本场传统聚落必须自行设计，禁止空数组。采用符合当地时代的真实屋面和材料，避免玻璃幕墙、霓虹和机械设备。西式中世纪奇幻住宅宜陶瓦坡屋顶与木构，地标要有独特轮廓，宗教建筑强调钟楼、尖塔，商业建筑强调拱廊，冒险者公会强调多翼大厅和盾徽。按实际需求取舍，普通住宅避免成片复制地标。地标可在方案内另给 emblem 选择 cross 十字、shield 盾徽、scales 天平、none 无。"""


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
    wings = row["wings"]
    require(isinstance(wings, list) and 2 <= len(wings) <= 8, "需2至8翼")
    for wing in wings:
        require(
            isinstance(wing, list) and len(wing) == 6 and vector(wing[:5], 5, 0, 100),
            "翼楼参数错误",
        )
        x, y, w, d, h, roof = wing
        wing[0] = max(w / 2, min(x, 100 - w / 2))
        wing[1] = max(d / 2, min(y, 100 - d / 2))
        require(
            3 <= w
            and 3 <= d
            and h >= 5
            and roof in ("gable", "hip", "dome", "spire", "flat", "windcatcher"),
            f"翼楼 {wing} 的宽、深至少3，高至少5，屋面必须是 gable/hip/dome/spire/flat/windcatcher",
        )
    for axis in (0, 1):
        lo = min(a[axis] - a[axis + 2] / 2 for a in wings)
        hi = max(a[axis] + a[axis + 2] / 2 for a in wings)
        for a in wings:
            a[axis] = 100 * (a[axis] - lo) / (hi - lo)
            a[axis + 2] *= 100 / (hi - lo)
    peak = max(a[4] for a in wings)
    for wing in wings:
        wing[4] = round(100 * wing[4] / peak, 4)
    require(
        len({tuple(a[:4]) for a in wings}) > 1,
        "最高翼应为100，平面不可重复",
    )
    require(
        row["roof"] in COLORS
        and row["detail"] in ("timber", "arcade", "bands", "plain")
        and type(row["bays"]) is int
        and 2 <= row["bays"] <= 5,
        "材质、细部或开间不符",
    )


def build(recipe, levels, mirror, compact=False):
    m = Shapes()
    roof = recipe["roof"]
    detail = recipe["detail"]
    n = min(2, recipe["bays"]) if compact else recipe["bays"]
    for cx, cy, width, depth, height, kind in recipe["wings"]:
        x = (cx / 100 - 0.5) * (-1 if mirror else 1)
        y = cy / 100 - 0.5
        w, d, h = width / 100, depth / 100, height / 100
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
    return m


def budgeted(recipe, levels, mirror, budget):
    model = build(recipe, levels, mirror)
    if (
        sum(len(faces) for blocks in model.blocks.values() for _, faces, _ in blocks)
        > budget
    ):
        model = build(recipe, levels, mirror, compact=True)
    return model
