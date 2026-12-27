"""FixtureStock-1. Original furniture studies, local millimetres before publication.

Part centres are on X/Y. Z is the bottom, stock fronts face -Y. Keep occupied
volumes disjoint so every part can also be constructed as a single WIR solid.
"""

import numpy as np

from wb.interior_design import SIZES
from wb.parametric.kit import COLORS

DESIGNS = {}
SIDES = (-1, 1)
FABRICS = ("teal", "wine", "linen", "navy", "sage", "rust", "indigo", "ochre")


def register(kit, name, category, tags, *args):
    def decorator(build):
        DESIGNS[kit] = (name, category, tags, build, args)
        return build

    return decorator


def design(kit):
    name, category, tags, draw, args = DESIGNS[kit]
    parts = []
    draw(lambda *p: parts.append(p), *args)
    dimensions = np.array([p[2:] for p in parts], dtype=float)
    centres, size = dimensions[:, :3], dimensions[:, 3:]
    centres[:, 2] += size[:, 2] / 2
    lo, hi = centres - size / 2, centres + size / 2
    overlap = np.minimum(hi[:, None], hi) - np.maximum(lo[:, None], lo)
    hits = np.argwhere(np.triu((overlap > 1e-6).all(2), 1))
    if len(hits):
        a, b = hits[0]
        raise ValueError((kit, parts[a], parts[b]))
    lower, upper = lo.min(0), hi.max(0)
    extent = (upper - lower) / 1000
    if (size <= 0).any() or (extent[:2] > SIZES[kit]).any() or lower[2] != 0:
        raise ValueError((kit, extent, SIZES[kit]))
    centres[:, :2] -= (lower + upper)[:2] / 2
    centres[:, 2] = lo[:, 2]
    cells = []
    for (part, color, *_), row in zip(parts, dimensions, strict=True):
        if color not in COLORS:
            raise ValueError(color)
        cells.append([part, color, *np.round(row / 1000, 6).tolist()])
    return dict(
        name=name,
        category=category,
        tags=tags.split(),
        cells=cells,
        sizeM=extent.tolist(),
    )


@register(
    "garmentRail", "胡桃木底座铜杆外套架", "服饰配件", "成衣挂架 悬挂服装 衣架 衣服"
)
def apparel(b):
    b("base", "walnut", 0, 0, 0, 1800, 710, 82)
    b("shelf", "ash", 0, 0, 82, 1760, 670, 34)
    for s in SIDES:
        b("pier", "brass", 840 * s, 0, 116, 42, 60, 1574)
        b("binding", "bronze", 840 * s, 0, 1690, 94, 90, 42)
    b("hanger", "brass", 0, 0, 1732, 1810, 52, 36)
    for i, mat in enumerate(FABRICS):
        x = (i - 3.5) * 199
        z = 360 + (i % 3) * 110
        b("hook", "steel", x, 0, 1620, 20, 29, 112)
        b("collar", "maple", x, 0, 1560, 86, 470, 60)
        b("garment", mat, x, 0, z, 113, 428, 1560 - z)
        for s in SIDES:
            b("sleeve", mat, x, s * 265, 973, 94, 102, 579)
        b("binding", "ivory" if i % 2 else "brass", x, -220, z + 54, 108, 12, 24)


@register(
    "merchandiseRack", "生鲜日用双面岛柜", "陈列用品", "商品货架 双面 带货 超市", 1
)
@register("retailAisle", "四联分类超市岛架", "陈列用品", "商品货架 双面 带货 超市", 4)
def goods(b, bays):
    w = bays * 1980
    b("plinth", "ink", 0, 0, 0, w, 960, 120)
    b("merchandiseBack", "teal", 0, 0, 120, w, 82, 1510)
    b("coping", "maple", 0, 0, 1630, w, 300, 83)
    n = 7 if bays == 1 else 8
    for s in SIDES:
        for i in range(3):
            z = 120 + 488 * i
            b("shelf", "ash", 0, 250 * s, z, w, 418, 51)
            b("priceBand", "ivory", 0, 478 * s, z, w, 38, 70)
            for j in range(n):
                x = (j - (n - 1) / 2) * (w / n)
                h = 256 + 41 * ((j + i) % 4)
                b(
                    "productPack",
                    FABRICS[(j + 2 * i + s) % 8],
                    x,
                    254 * s,
                    z + 51,
                    w / n - 35,
                    325,
                    h,
                )
                if bays == 1 and j % 3 == 0:
                    b("crateLabel", "paper", x, 422 * s, z + 121, 160, 11, 112)
    if bays > 1:
        for j in (-1, 0, 1):
            b("frame", "brass", j * 1980, 0, 1713, 65, 270, 28)


@register(
    "boutiqueDisplay", "阶梯石台皮具与配饰", "陈列用品", "精品展台 提包 展示 陈列"
)
def boutique(b):
    b("plinth", "brass", 0, 0, 0, 1490, 925, 98)
    b("case", "walnut", 0, 0, 98, 1570, 984, 590)
    for i in range(-7, 8):
        b("slat", "oak", i * 100, -505, 118, 23, 26, 550)
    b("top", "marble", 0, 0, 688, 1660, 1080, 80)
    for i, x in enumerate((-518, 0, 518)):
        y = 115 if x else 243
        h = 152 if x else 335
        b("displayStep", "limestone", x, y, 768, 442, 424, h)
        z = 768 + h
        b("sampleCase", ("wine", "teal", "ochre")[i], x, y, z, 336, 163, 228)
        b("clasp", "brass", x, y - 95, z + 132, 61, 27, 54)
        for s in SIDES:
            b("handle", "walnut", x + 87 * s, y, z + 228, 27, 27, 100)
        b("handle", "walnut", x, y, z + 328, 201, 27, 22)
        b("tray", "ink", x, -317, 768, 316, 234, 36)
        for j in (-1, 0, 1):
            b(
                "inlay",
                ("gold", "silver", "copper")[j + 1],
                x + 86 * j,
                -317,
                804,
                51,
                86,
                22,
            )


@register("storageRack", "钢梁分拣仓储架", "工业设施", "仓储货架 货箱 仓库")
def storage(b):
    for x in (-1110, 1110):
        for y in (-451, 451):
            b("pier", "steel", x, y, 0, 60, 68, 2130)
            b("binding", "orange", x, y, 2130, 72, 80, 45)
    for i in range(3):
        z = 110 + 665 * i
        b("shelf", "orange", 0, 0, z, 2160, 955, 88)
        for j, x in enumerate((-705, 0, 705)):
            h = 391 + 62 * ((i + j) % 3)
            b(
                "stockCrate",
                ("oak", "sand", "maple")[(i + j) % 3],
                x,
                0,
                z + 88,
                629,
                805,
                h,
            )
            b("crateLabel", "paper", x, -410, z + 207, 178, 15, 114)
            for s in SIDES:
                b("binding", "teal", x + s * 205, -410, z + 88, 35, 15, h)
                b("binding", "teal", x + s * 205, 0, z + 88 + h, 35, 825, 12)


@register("displayCase", "青瓷双器展柜", "陈列用品", "玻璃展柜 玻璃 展品 博物馆")
def showcase(b):
    b("base", "ink", 0, 0, 0, 1660, 803, 90)
    b("case", "walnut", 0, 0, 90, 1770, 893, 644)
    b("top", "limestone", 0, 0, 734, 1830, 920, 60)
    for s in SIDES:
        b("panel", "glass", 877 * s, 0, 794, 18, 870, 933)
        for q in SIDES:
            b("frame", "brass", 877 * s, 449 * q, 794, 35, 28, 933)
        for h in (794, 1697):
            b("binding", "brass", 0, 449 * s, h, 1719, 28, 30)
        # Leave the central sightline open even in opaque WIR previews.
        for u in SIDES:
            b("panel", "glass", u * 781, 449 * s, 824, 157, 12, 873)
        x = s * 408
        height = 95 if s < 0 else 226
        b("relicBase", "marble", x, 45, 794, 575, 569, height)
        z = 794 + height
        for j, (d, h) in enumerate(
            ((194, 32), (283, 89), (357, 157), (297, 76), (170, 106), (211, 36))
        ):
            b(
                "vessel",
                "brass" if j in (0, 5) else "jade" if s == 1 else "cobalt",
                x,
                45,
                z,
                d,
                d,
                h,
            )
            z += h
        b("objectCard", "paper", x, -340, 794, 235, 113, 21)
    b("coping", "bronze", 0, 0, 1727, 1824, 934, 49)


@register("archive", "分色书脊开架书柜", "收纳家具", "书架 藏书 图书", False)
@register("locker", "双排寄存柜", "收纳家具", "储物柜 寄存", True)
def casework(b, locker):
    b("base", "walnut", 0, 0, 0, 1820, 550, 90)
    b("case", "oak", 0, 247, 90, 1820, 56, 1960)
    for s in SIDES:
        b("frame", "oak", s * 881, -28, 90, 58, 494, 1960)
    b("cornice_cap", "walnut", 0, 0, 2050, 1900, 630, 65)
    if locker:
        for i in range(2):
            for j in range(4):
                x = (j - 1.5) * 423
                z = 100 + 974 * i
                b("panel", "sage" if (i + j) % 2 else "teal", x, -28, z, 408, 494, 958)
                b("handle", "brass", x + 126, -299, z + 408, 30, 48, 187)
                b("objectCard", "ivory", x, -281, z + 811, 150, 12, 59)
                for k in range(3):
                    b("slat", "ink", x, -280, z + 85 + k * 40, 198, 10, 18)
    else:
        for i in range(5):
            z = 90 + 392 * i
            b("shelf", "maple", 0, -28, z, 1704, 494, 45)
            for j in range(10):
                x = (j - 4.5) * 166
                b(
                    "book",
                    FABRICS[(j + i * 3) % 8],
                    x,
                    -56,
                    z + 45,
                    139,
                    332,
                    268 + 33 * ((j + i) % 3),
                )
                if j % 4 == 0:
                    b("binding", "brass", x, -228, z + 115, 135, 12, 18)


@register("chalkboard", "双脚粉笔教学板", "办公文具", "黑板 教学", True)
@register("divider", "亚麻镂格隔扇", "家具", "屏风 隔断", False)
def screen(b, chalk):
    gap = 2100 if chalk else 1640
    sill = 674 if chalk else 270
    for s in SIDES:
        x = s * (gap / 2 + 42)
        b("base", "ink", x, 0, 0, 135, 553, 74)
        b("frame", "walnut", x, 0, 74, 84, 102, 1776)
        b("binding", "brass", x, 0, 1850, 99, 117, 30)
    b("frame", "maple", 0, 0, sill - 58, gap, 94, 58)
    b("frame", "maple", 0, 0, 1770, gap, 94, 58)
    b(
        "chalkFace" if chalk else "panel",
        "teal" if chalk else "linen",
        0,
        0,
        sill,
        gap,
        40,
        1770 - sill,
    )
    if chalk:
        b("tray", "ash", 0, -104, sill - 32, 1940, 114, 32)
        b("linework", "white", 790, -116, sill, 155, 21, 22)
        b("eraser", "ink", -772, -114, sill, 175, 78, 53)
        for i in range(6):
            b("linework", "paper", -879 + 110 * i, -24, 770, 56, 8, 103 + i * 52)
        for i in range(3):
            b("linework", "paper", 68 * i, -24, 1530 - 140 * i, 1550 - 233 * i, 8, 14)
    else:
        for s in SIDES:
            for i in range(-6, 7):
                b("slat", "walnut", i * 128, 35 * s, sill, 25, 30, 1770 - sill)
            for i in range(3):
                b("binding", "brass", 0, 58 * s, sill + 178 + i * 540, gap, 16, 17)


@register("floorLamp", "铜柱格栅阅读灯", "灯具", "落地灯 灯罩")
def light(b):
    for z, w, h, c in [
        (0, 406, 38, "walnut"),
        (38, 279, 30, "bronze"),
        (68, 95, 66, "brass"),
        (134, 42, 1126, "walnut"),
        (1260, 72, 104, "brass"),
    ]:
        b("stem" if h > 80 else "base", c, 0, 0, z, w, w, h)
    b("binding", "brass", 0, 0, 1364, 440, 440, 28)
    b("shade", "opal", 0, 0, 1392, 394, 394, 287)
    for s in SIDES:
        for j in range(-2, 3):
            b("slat", "brass", j * 88, s * 203, 1392, 11, 12, 287)
            b("slat", "brass", s * 203, j * 88, 1392, 12, 11, 287)
    b("binding", "brass", 0, 0, 1679, 440, 440, 22)
    b("capital", "bronze", 0, 0, 1701, 70, 70, 29)


@register("audienceRow", "绛红四座影厅排椅", "座椅", "影厅排椅 电影院 座椅", 4)
@register("audienceBank", "深蓝八座阶梯影厅排椅", "座椅", "影厅排椅 电影院 座椅", 8)
def seats(b, n):
    width = n * 545
    for x in range(n // 2):
        dx = (x - (n / 2 - 1) / 2) * 1090
        b("base", "bronze", dx, 0, 0, 261, 684, 57)
        b("leg", "ink", dx, 0, 57, 183, 246, 269)
    b("frame", "ink", 0, 0, 326, width, 436, 67)
    mat = "wine" if n == 4 else "navy"
    for i in range(n):
        x = (i - (n - 1) / 2) * 545
        b("seatPad", mat, x, -94, 393, 451, 549, 143)
        b("seatBack", mat, x, 254, 393, 451, 147, 554)
        b("backrest", mat, x, 233, 947, 428, 169, 125)
        b("objectCard", "brass", x, 334, 817, 118, 13, 46)
        b("binding", "rose" if n == 4 else "sky", x, -376, 455, 419, 15, 19)
    for j in range(n + 1):
        x = (j - n / 2) * 545
        b("armrest", "walnut", x, 0, 393, 74, 427, 231)
        b("binding", "bronze", x, -36, 624, 83, 540, 32)


@register("waitingBench", "候车三人扶手长椅", "公共设施", "候车长椅 等候 长凳")
def waiting(b):
    for s in SIDES:
        x = s * 794
        b("base", "iron", x, 0, 0, 104, 596, 69)
        b("leg", "zinc", x, 0, 69, 85, 316, 293)
        b("frame", "iron", x, 0, 362, 96, 647, 58)
        b("frame", "iron", x, 283, 420, 63, 75, 494)
    for i in range(6):
        b("slat", "maple", 0, -273 + 91 * i, 420, 2080, 80, 48)
    for i in range(4):
        b("slat", "oak", 0, 216, 557 + i * 94, 2080, 59, 80)
    for x in (-960, -330, 330, 960):
        b("armrest", "zinc", x, -55, 468, 41, 112, 139)
        b("binding", "walnut", x, -73, 607, 59, 420, 42)


@register("cinemaScreen", "影院落地遮幅宽银幕", "电子设备", "电影银幕 电影 幕布")
def cinema(b):
    b("plinth", "ink", 0, 0, 0, 4900, 760, 172)
    b("frame", "black", 0, 137, 172, 4210, 180, 2220)
    b("projectionScreen", "ivory", 0, 20, 355, 3980, 54, 1860)
    for s in SIDES:
        x = s * 2281
        b("speakerCase", "ink", x, 0, 172, 315, 586, 1880)
        for j in range(4):
            b("speakerGrille", "slate", x, -314, 264 + 435 * j, 274, 42, 375)
            for k in range(3):
                b("slat", "iron", x, -342, 338 + 435 * j + 97 * k, 237, 14, 19)
        b("binding", "bronze", x, 0, 2052, 324, 595, 46)


@register("proscenium", "靛蓝金边镜框舞台", "建筑构件", "演出舞台 幕布")
def stage(b):
    b("plinth", "walnut", 0, 131, 0, 5480, 2180, 173)
    b("stageStep", "ash", 0, -1112, 0, 3560, 306, 115)
    for j in range(10):
        b(
            "stageDeck",
            "maple" if j % 2 else "ash",
            0,
            -850 + j * 218,
            173,
            5480,
            218,
            53,
        )
    b("backdrop", "night", 0, 1160, 226, 5400, 120, 2160)
    for s in SIDES:
        b("panel", "navy", 2580 * s, 390, 226, 180, 1350, 1900)
        b("pilaster", "walnut", 2580 * s, -598, 226, 222, 362, 1900)
        for j in range(5):
            b(
                "stageFold",
                "indigo" if j % 2 else "navy",
                s * (1895 + j * 122),
                -562 + j % 2 * 70,
                226,
                122,
                289,
                1900,
            )
        b("binding", "brass", s * 2139, -722, 911, 610, 31, 81)
    b("beam", "walnut", 0, -598, 2126, 5430, 409, 199)
    for j in range(-6, 7):
        b("stageBorder", "indigo", j * 404, -834, 2126, 404, 63, 157 + 26 * (j % 2))
    b("cornice", "brass", 0, -594, 2325, 5530, 611, 61)


@register("billiardTable", "青毡六袋双杆球桌", "文体休闲", "台球桌 台球")
def billiards(b):
    for x in (-1070, 1070):
        for y in (-503, 503):
            b("base", "brass", x, y, 0, 189, 189, 52)
            b("leg", "mahogany", x, y, 52, 141, 141, 474)
            b("capital", "brass", x, y, 526, 182, 182, 47)
    b("case", "walnut", 0, 0, 573, 2770, 1494, 162)
    b("tableFelt", "teal", 0, 0, 735, 2540, 1270, 39)
    for s in SIDES:
        b("cushionRail", "mahogany", s * 1340, 0, 735, 140, 1270, 94)
        for x in (-1340, 0, 1340):
            b("pocket", "black", x, s * 705, 735, 140, 140, 41)
        for x in (-670, 670):
            b("cushionRail", "mahogany", x, s * 705, 735, 1200, 140, 94)
            for j in (-1, 0, 1):
                b("inlay", "ivory", x + j * 340, s * 705, 829, 22, 31, 7)
        b("cueShaft", "ash", 0, s * 492, 774, 1178, 23, 23)
        b("grip", "ink", s * 739, s * 492, 774, 300, 27, 27)
        b("cueTip", "blue", -s * 601, s * 492, 774, 24, 21, 21)
    b("stockBulb", "ivory", -704, 0, 774, 56, 56, 56)
    for j in range(5):
        for i in range(j + 1):
            b(
                "stockBulb",
                ("red", "honey", "blue", "wine", "black", "plum")[(i + j) % 6],
                476 + j * 63,
                (i - j / 2) * 62,
                774,
                56,
                56,
                56,
            )


def counter(b, w, d, c):
    b("plinth", "bronze", 0, 0, 0, w - 190, d - 155, 91)
    b("case", c, 0, 0, 91, w - 87, d - 95, 820)
    for j in range(-6, 7):
        b("slat", "walnut", j * (w - 145) / 13, -d / 2 + 32.5, 121, 33, 30, 760)
    b("binding", "brass", 0, -d / 2 + 32.5, 881, w - 89, 30, 30)
    b("top", "marble", 0, 0, 911, w, d, 89)


@register("foodCounter", "四盘分餐菜单档口", "餐饮设施", "餐饮档口 分餐盘 餐饮")
def canteen(b):
    counter(b, 2480, 836, "teal")
    for x in (-1120, 1120):
        b("pier", "steel", x, 266, 1000, 83, 143, 779)
        b("frame", "steel", x, -311, 1000, 56, 68, 486)
        b("servingRail", "steel", 0, x / 50 - 494, 870, 2390, 25, 55)
        b("binding", "bronze", x, -454.25, 814, 39, 167.5, 56)
    b("panel", "glass", 0, -311, 1254, 2184, 28, 232)
    b("binding", "brass", 0, -311, 1486, 2310, 56, 52)
    b("fascia", "ink", 0, 266, 1779, 2470, 228, 428)
    for i in range(3):
        x = (i - 1) * 796
        b("orderMenu", FABRICS[i], x, 138, 1807, 753, 28, 371)
        for j in range(3):
            b("linework", "ivory", x - j * 42, 119, 1876 + j * 92, 601 - j * 96, 10, 29)
    for j, x in enumerate((-786, -262, 262, 786)):
        b("servingPan", "silver", x, 0, 1000, 473, 435, 90)
        for i in range(3):
            b(
                "stockBulb",
                ("leaf", "orange", "rust", "cream")[j],
                x + (i - 1) * 144,
                0,
                1090,
                122,
                345,
                53 + 12 * (i % 2),
            )


@register("ticketBooth", "黄铜票格剧场售票窗", "公共设施", "售票窗 售票")
def tickets(b):
    counter(b, 1780, 984, "wine")
    for s in SIDES:
        b("frame", "brass", s * 796, -70, 1000, 72, 94, 1070)
        b("panel", "glass", s * 579, -70, 1000, 362, 40, 1070)
        b("pier", "brass", s * 372, -70, 1000, 52, 94, 1070)
        for i in range(3):
            b("shelf", "walnut", s * 603, -248, 1030 + i * 236, 295, 316, 53)
            for j in range(3):
                b(
                    "fareTicket",
                    FABRICS[j + i],
                    s * 603 + (j - 1) * 91,
                    -278,
                    1083 + i * 236,
                    75,
                    77,
                    119,
                )
    b("fascia", "walnut", 0, -70, 2070, 1740, 287, 238)
    b("binding", "brass", 0, -229, 2090, 1711, 31, 50)
    b("tray", "bronze", 0, -261, 1000, 533, 399, 48)
    b("fareTicket", "paper", 0, -228, 1048, 187, 104, 19)


@register("coffeeBar", "双头咖啡吧台与杯具", "餐饮设施", "咖啡吧台 咖啡机 杯子", True)
@register("checkout", "扫码支付收银台", "桌台", "收银台 收银机 终端", False)
def service(b, coffee):
    counter(b, 2060 if coffee else 1760, 769, "teal" if coffee else "sage")
    if coffee:
        b("base", "zinc", 322, 0, 1000, 908, 557, 72)
        b("case", "ink", 322, -144, 1072, 852, 248, 271)
        b("espresso", "steel", 322, 0, 1343, 917, 571, 201)
        b("binding", "brass", 322, -303, 1400, 879, 35, 61)
        for x in (105, 536):
            b("nozzle", "brass", x, 129, 1276, 98, 88, 67)
            b("cup", "ivory", x, 129, 1072, 115, 118, 135)
        for x in (-842, -646, -450):
            b("tray", "walnut", x, 0, 1000, 170, 165, 29)
            b("cup", "ivory", x, 0, 1029, 125, 126, 122)
    else:
        b("base", "ink", 299, -103, 1000, 430, 286, 56)
        b("stem", "silver", 299, -103, 1056, 83, 88, 124)
        b("terminal", "ink", 299, -103, 1180, 511, 95, 327)
        for s in SIDES:
            b("display", "sky", 299, -103 + s * 57, 1202, 473, 19, 280)
        b("keyboard", "slate", 299, 211, 1000, 442, 193, 32)
        for i in range(4):
            b("binding", "mist", 299, 145 + 42 * i, 1032, 354, 24, 13)
        b("tray", "steel", -404, -18, 1000, 525, 412, 32)
        b("folio", "paper", -406, 0, 1032, 281, 160, 34)


def meal(b, x, y, s):
    b("tableware", "ivory", x, y, 791, 246, 246, 22)
    b("cup", "teal", x, y + s * 187, 791, 98, 98, 104)


@register("boothDining", "焦糖皮面四人餐饮卡座", "餐饮设施", "餐饮卡座 餐桌")
def booth(b):
    for s in SIDES:
        b("case", "walnut", 695 * s, 0, 0, 532, 2160, 343)
        b("seatBack", "rust", 898 * s, 0, 343, 146, 2160, 942)
        b("binding", "walnut", 898 * s, 0, 1285, 164, 2181, 53)
        for y in (-528, 528):
            b("seat", "ochre", 573 * s, y, 343, 499, 1041, 134)
            meal(b, s * 171, y / 1.5, s)
        for j in range(-4, 5):
            b("slat", "ochre", 813 * s, 230 * j, 563, 24, 143, 657)
    b("base", "bronze", 0, 0, 0, 448, 1210, 45)
    for y in (-430, 430):
        b("leg", "ink", 0, y, 45, 148, 154, 677)
    b("top", "maple", 0, 0, 722, 714, 1520, 69)


@register("examBed", "双抽屉分段诊疗床", "床具", "诊疗床 头枕 检查")
def exam(b):
    for x in (-758, 758):
        for y in (-316, 316):
            b("base", "ink", x, y, 0, 92, 104, 49)
            b("leg", "steel", x, y, 49, 52, 70, 206)
    b("case", "mist", 0, 0, 255, 1766, 772, 331)
    for x in (-420, 420):
        b("panel", "sage", x, -399, 292, 796, 26, 262)
        b("handle", "steel", x, -428, 442, 202, 32, 36)
    b("frame", "iron", 0, 0, 586, 2012, 852, 52)
    b("bed", "teal", 319, 0, 638, 1333, 810, 95)
    b("bed", "teal", -671, 0, 638, 609, 810, 95)
    b("pillow", "white", -665, 0, 733, 431, 601, 106)
    b("towel", "linen", 778, 0, 733, 294, 771, 32)


@register("reading", "黄铜灯带六人阅览桌", "桌台", "阅览桌 读者 书桌", 3)
@register("dining", "四人圆角套色餐桌", "桌台", "餐桌 餐椅 餐饮", 2)
@register("meeting", "橡木四人会议桌", "桌台", "会议桌 办公", 0)
def table(b, n):
    w = 3110 if n == 3 else 1860
    for s in SIDES:
        b("leg", "walnut", s * (w / 2 - 190), 0, 0, 116, 695, 719)
    b("top", "oak" if n == 2 else "walnut", 0, 0, 719, w, 853, 72)
    for j in range(n or 2):
        x = (j - (n - 1) / 2) * 964 if n else (j - 0.5) * 892
        for s in SIDES:
            for q in SIDES:
                b("leg", "walnut", x + 154 * q, 765 * s, 0, 53, 331, 413)
            b("seat", "teal" if n == 3 else "linen", x, 765 * s, 413, 488, 446, 82)
            b("backrest", "oak", x, 970 * s, 495, 486, 71, 361)
            if n == 2:
                meal(b, x, 156 * s, s)
            else:
                b("folio", "ivory", x, s * 226, 791, 396, 286, 27)
                b("binding", "navy", x - 30, s * 226, 818, 19, 286, 13)
    if n == 3:
        for x in (-1032, 0, 1032):
            b("stem", "brass", x, 0, 791, 44, 44, 371)
        b("shade", "teal", 0, 0, 1162, 2696, 146, 81)
        b("binding", "brass", 0, 0, 1243, 2731, 155, 20)


@register("workbench", "手工作业台与工具挂墙", "工具设备", "工作台 工具")
def workshop(b):
    for x in (-903, 903):
        for y in (-347, 347):
            b("leg", "ink", x, y, 0, 107, 142, 807)
    b("shelf", "oak", 0, 0, 154, 1699, 790, 64)
    b("top", "maple", 0, 0, 807, 2120, 1000, 95)
    b("panel", "steel", 0, 419, 902, 2010, 82, 954)
    for j in range(-4, 5):
        x = 204 * j
        b("hook", "brass", x, 330, 1473, 174, 96, 39)
        b("handle", "walnut", x, 293, 1122, 56, 52, 351)
        b("instrument", "iron", x, 293, 1512, 170, 91, 91 + (j % 3) * 33)
    b("tray", "teal", 563, -170, 902, 496, 340, 77)
    b("instrument", "iron", -734, -140, 902, 334, 365, 209)
    b("handle", "brass", -734, -345, 990, 453, 45, 40)
