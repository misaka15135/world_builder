"""Venue-1. Static room fittings in local metres, +Z up, usable face at -Y.

The SIZES rectangles include projections and trim. Water and fire are static
surfaces. These models represent spatial use, not plumbing or heating systems.
"""

from . import seating, sport_fixtures

KITS = {
    "singleBed": "集体住宿单人床，单枕、床下储物抽屉及靠背",
    **seating.KITS,
    **sport_fixtures.KITS,
    "bathPool": "多人浴池，石砌池沿、双扶手踏步、水面和出水口",
    "plungePool": "小型浸浴池，适合冷浴、单人泡池或紧凑浴室",
    "changingBench": "更衣长凳、衣钩、毛巾格和鞋架",
    "rinseStation": "两座冲洗盆、出水嘴与置物台，不含坐便器",
    "steamBench": "蒸浴房双层木排凳与热石篮",
    "examBed": "诊疗床、头枕、检查垫和器械抽屉",
    "chalkboard": "立式教学黑板、粉笔槽和板擦",
    "pew": "木制礼拜长椅，含书架与跪凳",
    "audienceRow": "四座剧场连排椅，含独立靠背和扶手",
    "waitingBench": "独立三人长凳或候坐长椅，木条椅面与金属椅架",
    "shrine": "神龛与供台，含立柱、烛台、供器",
    "ticketBooth": "售票窗、柜台、票槽和票券架",
    "marketStall": "条纹篷、货箱和生鲜陈列摊",
    "forge": "锻造炉、集烟罩、炭火和铁砧",
    "displayCase": "博物馆玻璃展柜，内有陶器、分级底座和说明牌",
    "storageRack": "仓储货架，三层货箱、捆带与分拣标牌",
    "prayerRug": "三席礼拜毯，分席织边与朝向前方的阶梯形尖顶纹",
    "proscenium": "镜框式演出舞台，木质表演台、台阶、深色天幕和金边绛红侧幕",
    "cinemaScreen": "电影宽银幕、遮幅框、左右声箱，面向观众席",
    "audienceBank": "大型影厅八座连排椅，每组八人，与银幕或舞台相向",
    "billiardTable": "双人台球桌，含六袋、两杆、球组，尺寸已含四周各1.4米出杆区",
    "merchandiseRack": "双面商品货架，三层分类商品和标价带",
    "retailAisle": "大型商场四节连续双面商品架，每组长8米，双侧需留购物通道",
    "garmentRail": "成衣挂架、衣钩和悬挂服装",
    "boutiqueDisplay": "精品展台，分级托座、提包和首饰展示",
    "foodCounter": "餐饮档口，分餐盘、隔挡玻璃、托盘轨与点餐菜单",
    "boothDining": "四人餐饮卡座，两侧软垫高背与餐桌，侧向进入",
}

SIZES = {
    "singleBed": (1.02, 2.10),
    **seating.SIZES,
    **sport_fixtures.SIZES,
    "bathPool": (3.80, 2.84),
    "plungePool": (2.58, 2.25),
    "changingBench": (2.12, 0.98),
    "rinseStation": (2.04, 0.84),
    "steamBench": (2.24, 1.16),
    "examBed": (2.04, 0.88),
    "chalkboard": (2.36, 0.62),
    "pew": (2.24, 0.74),
    "audienceRow": (2.32, 0.84),
    "waitingBench": (2.15, 0.76),
    "shrine": (1.86, 1.02),
    "ticketBooth": (1.80, 1.06),
    "marketStall": (2.16, 1.58),
    "forge": (1.84, 1.12),
    "displayCase": (1.86, 0.94),
    "storageRack": (2.34, 1.02),
    "prayerRug": (2.46, 1.48),
    "proscenium": (5.60, 2.60),
    "cinemaScreen": (5.00, 0.84),
    "audienceBank": (4.48, 0.84),
    "billiardTable": (5.62, 4.35),
    "merchandiseRack": (2.04, 1.02),
    "retailAisle": (8.04, 1.10),
    "garmentRail": (1.86, 0.78),
    "boutiqueDisplay": (1.68, 1.10),
    "foodCounter": (2.54, 1.06),
    "boothDining": (2.00, 2.36),
}

BACK = (
    "bleachers",
    "changingBench",
    "rinseStation",
    "steamBench",
    "chalkboard",
    "waitingBench",
    "shrine",
    "ticketBooth",
    "marketStall",
    "forge",
    "storageRack",
    "proscenium",
    "cinemaScreen",
    "garmentRail",
    "foodCounter",
)

NAMES = dict(
    singleBed="住宿单人床",
    **seating.NAMES,
    **sport_fixtures.NAMES,
    bathPool="公共浴池",
    plungePool="浸浴池",
    changingBench="更衣长凳",
    rinseStation="双人冲洗台",
    steamBench="蒸浴排凳",
    examBed="诊疗床",
    chalkboard="教学黑板",
    pew="礼拜长椅",
    audienceRow="剧场排椅",
    waitingBench="三人长椅",
    shrine="神龛与供台",
    ticketBooth="售票窗",
    marketStall="摊位",
    forge="锻造炉",
    displayCase="玻璃展柜",
    storageRack="仓储货架",
    prayerRug="礼拜毯",
    proscenium="演出舞台",
    cinemaScreen="电影银幕",
    audienceBank="八座排椅",
    billiardTable="台球桌",
    merchandiseRack="双面商品货架",
    retailAisle="四节双面货架",
    garmentRail="成衣挂架",
    boutiqueDisplay="精品展台",
    foodCounter="餐饮档口",
    boothDining="四人卡座",
    projectionScreen="放映幕布",
    speakerCase="音箱",
    speakerGrille="音箱网罩",
    tableFelt="台呢",
    cushionRail="库边",
    pocket="球袋",
    cueShaft="球杆",
    cueTip="杆头",
    priceBand="价签条",
    productPack="包装商品",
    merchandiseBack="货架背板",
    garment="成衣",
    sleeve="衣袖",
    collar="领口",
    servingPan="分餐盘",
    orderMenu="点餐菜单",
    servingRail="取餐滑轨",
    stageDeck="表演台面",
    stageStep="上台踏步",
    backdrop="舞台天幕",
    stageFold="侧幕褶边",
    stageBorder="舞台横幕",
    relicBase="展品托座",
    objectCard="展品说明牌",
    crateLabel="货签",
    rugField="毯面",
    wovenEdge="分席织边",
    archPattern="尖顶纹",
    fringe="毯穗",
    mosaicBorder="拼花边带",
    pavingStone="浴室铺石",
    poolWall="池壁",
    poolRim="池沿",
    poolStep="入池踏步",
    submergedStep="水下踏步",
    shallowWater="踏步浅水区",
    poolRail="浴池扶手",
    waterSurface="水面",
    waterJet="水流",
    basin="洗手盆",
    drain="排水口",
    rim="盆沿",
    reflection="水纹",
    towel="浴巾",
    hook="衣钩",
    slat="木条",
    stoneBasket="热石篮",
    saunaStone="浴石",
    chalkFace="书写面",
    chalkLine="板书",
    eraser="板擦",
    kneeler="跪凳",
    candle="蜡烛",
    fareTicket="票券",
    stockCrate="货箱",
    smokeHood="集烟罩",
    anvil="铁砧",
)


def wet_floor(c, room, z, kinds):
    """Lay a thin, load-bearing finish without changing the structural slab."""
    if not set(kinds) & {"bathPool", "plungePool", "rinseStation", "steamBench"}:
        return 0
    if (
        not set(kinds)
        <= {
            "bathPool",
            "plungePool",
            "rinseStation",
            "steamBench",
            "changingBench",
            "locker",
        }
        or "entrySlots" in room
    ):
        return 0
    a, b, d, e = room["boundsM"]
    x, y = (a + d) / 2, (b + e) / 2
    width, depth = d - a - 0.28, e - b - 0.28
    if min(width, depth) < 1.4:
        return 0
    height = 0.016
    mid = z + height / 2
    accent, field = (
        ("cobalt", "mist")
        if "plungePool" in kinds
        else ("teal", "marble")
        if "bathPool" in kinds
        else ("walnut", "sand")
        if "steamBench" in kinds
        else ("patina", "mist")
    )
    # Kept under fittings, separate from each editable furniture group.
    for thick, color in ((0.10, accent), (0.048, "brass"), (0.06, accent)):
        for sign in (-1, 1):
            c.box(
                "mosaicBorder",
                color,
                x,
                y + sign * (depth - thick) / 2,
                mid,
                width,
                thick,
                height,
            )
            c.box(
                "mosaicBorder",
                color,
                x + sign * (width - thick) / 2,
                y,
                mid,
                thick,
                depth - 2 * thick,
                height,
            )
        width -= 2 * thick
        depth -= 2 * thick
    cols, rows = (max(2, min(7, round(v / 1.05))) for v in (width, depth))
    sx, sy = width / cols, depth / rows
    for i in range(cols):
        for j in range(rows):
            corner = i in (0, cols - 1) and j in (0, rows - 1)
            color = (
                accent
                if corner and min(cols, rows) >= 4
                else field
                if (i + j) % 2
                else "limestone"
            )
            c.box(
                "pavingStone",
                color,
                x + (i - (cols - 1) / 2) * sx,
                y + (j - (rows - 1) / 2) * sy,
                mid,
                sx - 0.004,
                sy - 0.004,
                height,
            )
    return height


def furnish(block, kind, col, *, pitch=None, room=None, pose=None):
    if kind == "singleBed":
        from .lodging_layout import furnish

        furnish(block, col)
    elif kind in seating.KITS:
        seating.furnish(block, kind, col)
    elif kind in sport_fixtures.BUILD:
        sport_fixtures.BUILD[kind](block, col)
    elif kind in ("plungePool", "bathPool"):
        _pool(block, kind, col)
    elif kind == "changingBench":
        _changing(block, col)
    elif kind == "rinseStation":
        _rinse(block, col)
    elif kind == "steamBench":
        _steam(block, col)
    elif kind == "examBed":
        _exam(block, col)
    elif kind == "chalkboard":
        _board(block, col)
    elif kind in ("pew", "waitingBench", "audienceRow", "audienceBank"):
        _seating(block, kind, col)
    elif kind == "shrine":
        _shrine(block, col)
    elif kind == "ticketBooth":
        _ticket(block, col)
    elif kind == "marketStall":
        _market(block, col)
    elif kind == "forge":
        _forge(block, col)
    elif kind == "displayCase":
        _display(block, col)
    elif kind == "storageRack":
        _storage(block, col)
    elif kind == "prayerRug":
        _rug(block, col)
    elif kind == "proscenium":
        _proscenium(block, col)
    elif kind == "cinemaScreen":
        _cinema(block, col, pitch, room, pose)
    elif kind == "billiardTable":
        _billiards(block, col)
    elif kind in ("merchandiseRack", "retailAisle"):
        _merchandise(block, col, 4 if kind == "retailAisle" else 1)
    elif kind == "garmentRail":
        _garments(block, col)
    elif kind == "boutiqueDisplay":
        _boutique(block, col)
    elif kind == "foodCounter":
        _food(block, col)
    elif kind == "boothDining":
        _booth(block, col)
    else:
        raise ValueError("Unknown venue kit")


def _cinema(block, col, pitch, room, pose):
    # A self-contained auditorium has a full-width strip behind its seating.
    # Never enlarge an off-axis, user-constrained or mixed-use installation.
    if pitch and room and pose and not pose[2]:
        a, b, d, e = room["boundsM"]
        x, y, _ = pose
        kinds = [room["fixture"], *room["suite"]]
        if (
            len(kinds) == 2
            and set(kinds).intersection(("audienceRow", "audienceBank"))
            and room.get("quantities", [1, 1])[kinds.index("cinemaScreen")] == 1
            and abs(x - (a + d) / 2) < 1e-6
            and abs((y - b if room["northDoor"] else e - y) - 0.66) < 1e-6
            and not any(
                key in room
                for key in (
                    "stations",
                    "entrySlots",
                    "lineSlots",
                    "serviceSlots",
                    "singleRow",
                )
            )
            and not room.get("anchors")
            and not any(q and op != "face" for _, op, _, q in room.get("relations", ()))
        ):
            # Pitch includes the slab. Scale the picture and frame in XZ only,
            # so depth, audience clearance and door-relative sight lines stay fixed.
            factor = max(1, min(2.20, (pitch - 0.52) / 2.222, (d - a) * 0.72 / 5))
            original = block

            def block(tool, mat, x, y, bottom, w, depth, h):
                original(
                    tool,
                    mat,
                    x * factor,
                    y,
                    bottom * factor,
                    w * factor,
                    depth,
                    h * factor,
                )

    # A 2.35:1 picture area within a raised black mask. No projected media.
    block("plinth", "ink", 0, 0.042, 0, 4.89, 0.677, 0.18)
    block("binding", "brass", 0, -0.3075, 0.056, 4.87, 0.022, 0.021)
    block("frame", "black", 0, 0.125, 0.18, 4.116, 0.184, 2.042)
    block("projectionScreen", "work_light", 0, 0.016, 0.407, 3.948, 0.034, 1.68)
    for sign in (-1, 1):
        for i in range(3):
            block(
                "stageFold",
                "wine" if i % 2 else col,
                sign * (2.132 + 0.115 * i),
                0.134,
                0.18,
                0.115,
                0.206 + i % 2 * 0.116,
                2.042,
            )
        x = sign * 2.216
        block("speakerCase", "iron", x, -0.181, 0.18, 0.305, 0.21, 1.263)
        for i in range(3):
            block(
                "speakerGrille",
                "black",
                x,
                -0.303,
                0.276 + i * 0.363,
                0.249,
                0.034,
                0.29,
            )
        block("binding", "brass", x, -0.296, 1.365, 0.258, 0.020, 0.026)


def _billiards(block, col):
    # 2.54 × 1.27 m bed. The extra 1.40 m around the case in SIZES
    # reserves the cue stroke. The table is not scaled up to that envelope.
    for x in (-1.054, 1.054):
        for y in (-0.515, 0.515):
            block("base", "bronze", x, y, 0, 0.204, 0.204, 0.046)
            block("leg", col, x, y, 0.046, 0.176, 0.176, 0.506)
    block("case", col, 0, 0, 0.552, 2.718, 1.458, 0.178)
    block("tableFelt", "jade", 0, 0, 0.73, 2.54, 1.27, 0.042)
    for sign in (-1, 1):
        block("cushionRail", "walnut", 1.34 * sign, 0, 0.73, 0.14, 1.27, 0.085)
        for x in (-1.34, 0, 1.34):
            block("pocket", "black", x, 0.705 * sign, 0.73, 0.14, 0.14, 0.036)
        for x in (-0.67, 0.67):
            block("cushionRail", "walnut", x, 0.705 * sign, 0.73, 1.2, 0.14, 0.085)
            block("inlay", "ivory", x, 0.703 * sign, 0.815, 0.03, 0.026, 0.005)
        y = 0.5 * sign
        block("cueShaft", "maple", 0, y, 0.772, 1.106, 0.024, 0.024)
        block("cueTip", "cobalt", 0.559 * sign, y, 0.772, 0.012, 0.024, 0.024)
        block("grip", "walnut", -0.725 * sign, y, 0.772, 0.344, 0.026, 0.026)
    block("stockBulb", "white", -0.532, 0, 0.772, 0.057, 0.057, 0.057)
    for row in range(5):
        for index in range(row + 1):
            paint = ("red", "blue", "sun", "wine", "orange")[(row + 2 * index) % 5]
            if row == 2 and index == 1:
                paint = "black"
            block(
                "stockBulb",
                paint,
                0.522 + row * 0.060,
                (index - row / 2) * 0.061,
                0.772,
                0.057,
                0.057,
                0.057,
            )


def _merchandise(block, col, sections):
    width = 1.98 * sections
    block("plinth", "slate", 0, 0, 0, width, 0.82, 0.105)
    block("merchandiseBack", col, 0, 0, 0.105, width, 0.086, 1.57)
    for i in range(sections + 1):
        x = (i - sections / 2) * 1.98
        for sign in (-1, 1):
            block("frame", "iron", x, 0.086 * sign, 0.105, 0.044, 0.086, 1.57)
    block("coping", col, 0, 0, 1.675, width + 0.048, 0.33, 0.073)
    paints = ("ochre", "teal", "brick", "ivory", "sage", "rose", "steel")
    n = 4
    span = (width - 0.076) / n
    for row in range(3):
        z = 0.105 + 0.501 * row
        for sign in (-1, 1):
            block("shelf", "mist", 0, 0.291 * sign, z, width, 0.324, 0.047)
            block("priceBand", "ivory", 0, 0.469 * sign, z, width, 0.032, 0.063)
            for j in range(n):
                x = (j - 1.5) * span
                color = paints[(j + row * 2 + sign) % len(paints)]
                block(
                    "productPack",
                    color,
                    x,
                    sign * 0.288,
                    z + 0.047,
                    span - 0.058,
                    0.284,
                    0.266 + 0.05 * ((j + row) % 3),
                )
            block("crateLabel", "ink", 0, sign * 0.491, z + 0.009, 0.168, 0.012, 0.034)


def _garments(block, col):
    for x in (-0.838, 0.838):
        block("base", "iron", x, 0, 0, 0.125, 0.707, 0.058)
        block("pier", col, x, 0, 0.058, 0.058, 0.058, 1.693)
    block("hanger", "brass", 0, 0, 1.751, 1.799, 0.051, 0.047)
    block("shelf", col, 0, 0, 0.162, 1.618, 0.58, 0.046)
    for i, mat in enumerate(
        ("wine", "linen", "teal", "navy", "sage", "ivory", "rust", "steel")
    ):
        x = -0.671 + i * 0.191
        block("hook", "bronze", x, 0, 1.64, 0.026, 0.03, 0.111)
        block("collar", "walnut", x, 0, 1.581, 0.076, 0.427, 0.059)
        length = 1.21 - 0.142 * (i % 4)
        block("garment", mat, x, 0, 1.581 - length, 0.112, 0.41, length)
        for sign in (-1, 1):
            block("sleeve", mat, x, 0.257 * sign, 1.192, 0.085, 0.104, 0.367)
        block("binding", "brass", x, -0.215, 0.802, 0.087, 0.02, 0.054)


def _boutique(block, col):
    block("plinth", "brass", 0, 0, 0, 1.41, 0.81, 0.088)
    block("case", col, 0, 0, 0.088, 1.534, 0.924, 0.668)
    block("top", "marble", 0, 0, 0.756, 1.62, 1.026, 0.066)
    for i, x in enumerate((-0.504, 0, 0.504)):
        z = 0.903 + (i % 2) * 0.166
        block("displayStep", "ivory", x, 0.15, 0.822, 0.464, 0.436, z - 0.822)
        block(
            "sampleCase",
            ("wine", "pine", "mahogany")[i],
            x,
            0.15,
            z,
            0.341,
            0.170,
            0.249,
        )
        block("clasp", "gold", x, 0.057, z + 0.123, 0.065, 0.016, 0.044)
        for side in (-1, 1):
            block(
                "grip", "walnut", x + side * 0.084, 0.15, z + 0.249, 0.023, 0.032, 0.119
            )
        block("grip", "walnut", x, 0.15, z + 0.368, 0.191, 0.032, 0.023)
        block("tray", "ink", x, -0.291, 0.822, 0.362, 0.23, 0.034)
        for j in (-1, 0, 1):
            block(
                "stockRound", "gold", x + 0.097 * j, -0.291, 0.856, 0.063, 0.063, 0.021
            )
            block(
                "stockBulb",
                ("jade", "red", "sky")[j + 1],
                x + 0.097 * j,
                -0.291,
                0.877,
                0.031,
                0.031,
                0.03,
            )


def _food(block, col):
    block("base", "slate", 0, 0.065, 0, 2.31, 0.705, 0.096)
    block("case", col, 0, 0.065, 0.096, 2.38, 0.758, 0.799)
    block("top", "marble", 0, 0.065, 0.895, 2.454, 0.808, 0.077)
    for side in (-1, 1):
        x = side * 1.168
        block("bracket", "iron", x, -0.406, 0.758, 0.047, 0.184, 0.05)
        block("pier", "bronze", x, 0.394, 0.972, 0.06, 0.06, 0.80)
    for offset in (-0.375, -0.472):
        block("servingRail", "silver", 0, offset, 0.808, 2.42, 0.045, 0.038)
    block("glazing", "display_glass", 0, -0.258, 0.972, 2.246, 0.02, 0.509)
    block("binding", "silver", 0, -0.258, 1.481, 2.285, 0.046, 0.056)
    for i, x in enumerate((-0.807, -0.272, 0.272, 0.807)):
        block("servingPan", "silver", x, 0.046, 0.972, 0.492, 0.422, 0.106)
        for j in range(3):
            block(
                "stockBulb",
                ("orange", "leaf", "sand", "rust")[i],
                x - 0.142 + j * 0.142,
                0.046,
                1.078,
                0.133,
                0.317,
                0.058 + 0.017 * (j % 2),
            )
    block("fascia", "ink", 0, 0.358, 1.772, 2.447, 0.201, 0.433)
    for i, x in enumerate((-0.766, 0, 0.766)):
        block(
            "orderMenu",
            ("teal", "wine", "steel")[i],
            x,
            0.2415,
            1.794,
            0.706,
            0.032,
            0.385,
        )
        for j in range(3):
            block(
                "linework",
                "ivory",
                x - 0.03 * j,
                0.2195,
                1.86 + j * 0.103,
                0.506 - j * 0.06,
                0.012,
                0.022,
            )


def _booth(block, col):
    # The two benches face across X. Access is from the open -Y end.
    for side in (-1, 1):
        block("case", "walnut", side * 0.699, 0.034, 0, 0.53, 2.122, 0.336)
        block("seatBack", col, side * 0.896, 0.034, 0.336, 0.136, 2.122, 0.973)
        block("binding", "walnut", side * 0.896, 0.034, 1.309, 0.149, 2.141, 0.042)
        for y in (-0.486, 0.554):
            block("seat", col, side * 0.581, y, 0.336, 0.494, 1.024, 0.135)
    block("plinth", "iron", 0, 0.064, 0, 0.413, 1.182, 0.04)
    for y in (-0.379, 0.507):
        block("leg", "bronze", 0, y, 0.04, 0.113, 0.132, 0.678)
    block("top", "maple", 0, 0.064, 0.718, 0.702, 1.522, 0.066)
    for side in (-1, 1):
        for y in (-0.317, 0.445):
            block("stockRound", "ivory", side * 0.176, y, 0.784, 0.25, 0.25, 0.026)
            block("cup", "teal", side * 0.119, y + 0.229, 0.784, 0.094, 0.094, 0.116)


def _proscenium(block, col):
    # Two low rises keep the central 3.69 × 2.08 m playing area clear.
    block("plinth", "walnut", 0, 0.16, 0, 5.48, 2.16, 0.168)
    for i in range(6):
        block("stageDeck", "oak", 0, -0.74 + i * 0.36, 0.168, 5.48, 0.36, 0.052)
    block("stageStep", col, 0, -1.09, 0, 3.44, 0.34, 0.084)
    block("stageStep", "maple", 0, -1.09, 0.084, 3.44, 0.34, 0.026)
    block("binding", "brass", 0, -0.935, 0.134, 5.46, 0.03, 0.024)
    block("backdrop", "night", 0, 1.20, 0.22, 5.32, 0.08, 2.01)
    for side in (-1, 1):
        x = 2.554 * side
        block("panel", "indigo", x, 0.32, 0.22, 0.184, 1.68, 1.81)
        block("base", "walnut", x, -0.65, 0.22, 0.238, 0.26, 0.166)
        block("pilaster", col, x, -0.65, 0.386, 0.20, 0.26, 1.523)
        block("inlay", "gold", x, -0.797, 0.386, 0.058, 0.034, 1.523)
        block("capital", "brass", x, -0.67, 1.909, 0.238, 0.30, 0.121)
        for i in range(5):
            depth = 0.192 if i % 2 else 0.294
            block(
                "stageFold",
                "wine" if i % 2 else "red",
                side * (1.905 + i * 0.117),
                -0.44 - depth / 2,
                0.22,
                0.117,
                depth,
                1.81,
            )
        block("binding", "gold", 2.139 * side, -0.747, 0.983, 0.585, 0.026, 0.072)
        block("binding", "brass", 2.139 * side, -0.747, 0.256, 0.585, 0.026, 0.034)
    block("beam", "walnut", 0, -0.613, 2.03, 5.404, 0.366, 0.135)
    for i in range(-4, 5):
        bottom = 2.03 + 0.02 * (abs(i) % 3)
        block(
            "stageBorder", "wine", i * 0.58, -0.834, bottom, 0.58, 0.076, 2.165 - bottom
        )
    block("binding", "gold", 0, -0.66, 2.165, 5.456, 0.444, 0.02)
    block("cornice", col, 0, -0.66, 2.185, 5.508, 0.466, 0.054)


def _display(block, col):
    block("plinth", "black_marble", 0, 0, 0, 1.63, 0.726, 0.087)
    block("case", col, 0, 0, 0.087, 1.724, 0.80, 0.636)
    block("binding", "brass", 0, 0, 0.723, 1.756, 0.832, 0.027)
    block("top", "ivory", 0, 0, 0.75, 1.770, 0.842, 0.070)
    for sign in (-1, 1):
        for x in (-0.84, 0.84):
            block("frame", "bronze", x, sign * 0.366, 0.82, 0.038, 0.038, 0.80)
        block("glazing", "display_glass", 0, sign * 0.366, 0.82, 1.642, 0.014, 0.80)
        block("glazing", "display_glass", sign * 0.84, 0, 0.82, 0.014, 0.694, 0.80)
        block("binding", "bronze", 0, sign * 0.366, 1.62, 1.718, 0.038, 0.042)
        block("binding", "bronze", sign * 0.84, 0, 1.62, 0.038, 0.694, 0.042)
    block("glazing", "display_glass", 0, 0, 1.62, 1.642, 0.694, 0.016)
    for x, mat, w, h, base in (
        (-0.525, "patina", 0.282, 0.216, 0.09),
        (0, "clay", 0.398, 0.327, 0.157),
        (0.525, "cobalt", 0.251, 0.263, 0.09),
    ):
        block("relicBase", "slate", x, 0.061, 0.82, 0.435, 0.438, base)
        block("potBody", mat, x, 0.061, 0.82 + base, w, w, h)
        block("potShoulder", mat, x, 0.061, 0.82 + base + h, w, w, 0.093)
        block("potLip", "brass", x, 0.061, 0.913 + base + h, 0.60 * w, 0.60 * w, 0.04)
        block("objectCard", "ink", x, -0.253, 0.82, 0.218, 0.108, 0.018)
        block("linework", "paper", x, -0.253, 0.838, 0.151, 0.017, 0.006)


def _storage(block, col):
    for x in (-1.1, 1.1):
        for y in (-0.409, 0.409):
            block("pier", "iron", x, y, 0, 0.076, 0.09, 2.14)
    for row in range(4):
        z = 0.12 + row * 0.65
        block("shelf", col, 0, 0, z, 2.124, 0.924, 0.059)
        if row == 3:
            break
        block("shelfLip", "bronze", 0, -0.472, z, 2.124, 0.02, 0.059)
        for i, x in enumerate((-0.687, 0, 0.687)):
            h = 0.327 + 0.067 * ((i + row) % 3)
            top = z + 0.059 + h
            block(
                "stockCrate",
                ("oak", "maple", "ash")[(i + row) % 3],
                x,
                0,
                z + 0.059,
                0.621,
                0.752,
                h,
            )
            block("lid", "walnut", x, 0, top, 0.65, 0.778, 0.048)
            for sign in (-1, 1):
                block(
                    "strap", "iron", x + sign * 0.22, -0.386, z + 0.059, 0.036, 0.02, h
                )
            block("crateLabel", "paper", x, -0.382, top - 0.139, 0.205, 0.012, 0.088)


def _rug(block, col):
    # Three 0.80 m lanes. The stepped motif points toward local -Y, so the
    # direction follows the quarter turn and the door-relative reflection.
    thread = "ivory" if col in ("gold", "brass", "honey", "ochre") else "gold"
    block("rugField", col, 0, 0, 0, 2.4, 1.36, 0.012)
    for sign in (-1, 1):
        block("fringe", "linen", 0, sign * 0.706, 0, 2.362, 0.052, 0.007)
        block("wovenEdge", thread, 0, sign * 0.637, 0.012, 2.391, 0.042, 0.006)
    for x in (-1.174, -0.4, 0.4, 1.174):
        block("wovenEdge", thread, x, 0, 0.012, 0.028, 1.232, 0.006)
    for x in (-0.8, 0, 0.8):
        for sign in (-1, 1):
            block(
                "archPattern",
                thread,
                x + sign * 0.303,
                0.131,
                0.012,
                0.028,
                0.790,
                0.006,
            )
            for i in range(3):
                block(
                    "archPattern",
                    thread,
                    x + sign * (0.265 - i * 0.082),
                    -0.308 - i * 0.088,
                    0.012,
                    0.104,
                    0.088,
                    0.006,
                )
        block("archPattern", thread, x, -0.54, 0.012, 0.18, 0.024, 0.006)
        block("wovenEdge", thread, x, 0.51, 0.012, 0.47, 0.027, 0.006)


def _pool(block, kind, col):
    width, depth = SIZES[kind]
    cold = kind == "plungePool"
    w, d = width - 0.08, depth - 0.80
    y = 0.36
    edge = 0.18
    step = 0.98 if cold else 1.36
    front = y - d / 2
    # The elevated vessel never cuts the existing slab. Split the water at
    # the submerged steps so no tread occupies the same volume as the water.
    block("plinth", "slate", 0, y, 0, w, d, 0.06)
    water = "sky" if cold else "water"
    wet_w = w - 2 * edge
    wet_d = d - 2 * edge
    run = 0.72
    tread = step - 0.12
    wing = (wet_w - tread) / 2
    block("waterSurface", water, 0, y + run / 2, 0.06, wet_w, wet_d - run, 0.58)
    for sign in (-1, 1):
        block(
            "waterSurface",
            water,
            sign * (wing + tread) / 2,
            front + edge + run / 2,
            0.06,
            wing,
            run,
            0.58,
        )
    for i, mat in enumerate(("foam", "sky" if not cold else "mist", water)):
        cy = front + edge + 0.12 + 0.24 * i
        top = 0.54 - 0.18 * i
        block("submergedStep", "limestone", 0, cy, 0.06, tread, 0.24, top - 0.06)
        block("shallowWater", mat, 0, cy, top, tread, 0.24, 0.64 - top)
    for tool, mat, z, h in (
        ("poolWall", col, 0.06, 0.52),
        ("inlay", "cobalt" if cold else "jade", 0.58, 0.044),
        ("poolRim", "marble", 0.624, 0.096),
    ):
        for sign in (-1, 1):
            block(tool, mat, sign * (w - edge) / 2, y, z, edge, d, h)
            block(tool, mat, 0, y + sign * (d - edge) / 2, z, w - edge * 2, edge, h)
    for i in range(3):
        block(
            "poolStep",
            "limestone",
            0,
            front - 0.60 + 0.24 * i,
            0,
            step,
            0.24,
            0.18 * (i + 1),
        )
    for sign in (-1, 1):
        x = sign * (step / 2 - 0.05)
        block("poolRail", "bronze", x, front - 0.6, 0.18, 0.05, 0.05, 1.12)
        block("poolRail", "bronze", x, front + 0.09, 0.72, 0.05, 0.05, 0.58)
        block("poolRail", "brass", x, front - 0.255, 1.30, 0.06, 0.78, 0.055)
        for i in range(2):
            block(
                "reflection",
                "foam",
                sign * (tread / 2 + 0.31),
                y - 0.1 + sign * 0.21 * i,
                0.64,
                0.17 + 0.1 * i,
                0.017,
                0.006,
            )
    back = y + d / 2 - 0.09
    block("pier", col, 0, back, 0.72, 0.44, 0.18, 0.46)
    block("capital", "marble", 0, back, 1.18, 0.51, 0.23, 0.07)
    block("nozzle", "bronze", 0, back - 0.24, 0.94, 0.24, 0.30, 0.08)
    block("waterJet", "foam", 0, back - 0.35, 0.64, 0.184, 0.032, 0.30)


def _changing(block, col):
    # A low cubby beneath each hook leaves the seat clear for changing.
    block("panel", col, 0, 0.417, 0, 2.04, 0.062, 1.82)
    for x in (-0.994, -0.332, 0.332, 0.994):
        block("seatSupport", "walnut", x, -0.025, 0, 0.052, 0.822, 0.4)
        block("frame", "oak", x, 0.225, 0.46, 0.052, 0.322, 0.32)
    block("shelf", "oak", 0, 0.225, 0.78, 2.04, 0.322, 0.04)
    block("seat", "oak", 0, -0.035, 0.4, 2.04, 0.842, 0.06)
    block("moulding", "walnut", 0, 0.377, 1.82, 2.08, 0.15, 0.05)
    for j, x in enumerate((-0.662, 0, 0.662)):
        block("hook", "brass", x, 0.312, 1.59, 0.048, 0.148, 0.055)
        block("hook", "brass", x, 0.251, 1.645, 0.048, 0.026, 0.052)
        if j != 1:
            block(
                "towel", ("linen", "sage", "sky")[j], x, 0.31, 0.95, 0.36, 0.085, 0.64
            )
            block("binding", "ivory", x, 0.2595, 1.01, 0.36, 0.016, 0.044)
        for i, mat in enumerate(("linen", "ivory")):
            block("towel", mat, x, 0.219, 0.46 + i * 0.093, 0.37, 0.274, 0.093)


def _rinse(block, col):
    block("panel", col, 0, 0.337, 0, 1.98, 0.106, 1.34)
    block("coping", "limestone", 0, 0.32, 1.34, 2, 0.166, 0.06)
    for x in (-0.86, 0, 0.86):
        block("pier", "stone", x, -0.035, 0, 0.114, 0.55, 0.65)
    block("top", "limestone", 0, -0.048, 0.65, 1.98, 0.664, 0.086)
    for x in (-0.495, 0.495):
        block("basin", "marble", x, -0.05, 0.736, 0.72, 0.46, 0.055)
        for sign in (-1, 1):
            block("rim", "marble", x + sign * 0.33, -0.05, 0.791, 0.06, 0.46, 0.12)
            block("rim", "marble", x, -0.05 + sign * 0.2, 0.791, 0.6, 0.06, 0.12)
        block("drain", "bronze", x, -0.05, 0.791, 0.068, 0.068, 0.01)
        block("inlay", "patina", x, 0.267, 0.946, 0.3, 0.034, 0.30)
        block("nozzle", "brass", x, 0.109, 1.054, 0.07, 0.282, 0.07)
        block("tap", "bronze", x, -0.003, 0.995, 0.07, 0.058, 0.059)


def _steam(block, col):
    for row in range(2):
        y, h = -0.27 + row * 0.54, 0.41 + row * 0.41
        for x in (-0.93, 0.38):
            block("seatSupport", col, x, y, 0, 0.104, 0.48, h)
        for i in range(4):
            block("slat", "maple", -0.275, y - 0.195 + i * 0.13, h, 1.6, 0.113, 0.048)
    for x in (-0.93, 0.38):
        block("seatSupport", col, x, 0.475, 0.868, 0.088, 0.068, 0.52)
    for i in range(3):
        block("slat", "maple", -0.275, 0.419, 0.96 + i * 0.15, 1.6, 0.044, 0.128)
    block("stoneBasket", "iron", 0.81, 0.205, 0, 0.41, 0.52, 0.58)
    for z in (0.09, 0.477):
        block("binding", "bronze", 0.81, -0.072, z, 0.41, 0.034, 0.044)
    for sign in (-1, 1):
        for i in range(3):
            block(
                "saunaStone",
                "slate" if i % 2 else "stone",
                0.81 + sign * 0.096,
                0.045 + i * 0.16,
                0.58,
                0.169,
                0.15,
                0.127 + sign * 0.022 * i,
            )
    block("cup", "copper", 0.81, -0.304, 0, 0.31, 0.31, 0.26)
    block("handle", "oak", 0.81, -0.304, 0.26, 0.366, 0.047, 0.046)


def _exam(block, col):
    block("plinth", "iron", 0, 0, 0, 1.54, 0.62, 0.105)
    block("case", col, 0, 0, 0.105, 1.72, 0.66, 0.5)
    for x in (-0.56, 0, 0.56):
        block("panel", "mist", x, -0.348, 0.14, 0.52, 0.036, 0.424)
        block("handle", "bronze", x, -0.388, 0.45, 0.22, 0.044, 0.032)
    block("frame", "iron", 0, 0, 0.605, 1.99, 0.8, 0.065)
    block("seatPad", "teal", -0.685, 0, 0.67, 0.58, 0.768, 0.125)
    block("seatPad", "teal", 0.302, 0, 0.67, 1.35, 0.768, 0.104)
    block("pillow", "ivory", -0.743, 0, 0.795, 0.35, 0.603, 0.101)
    block("linen", "linen", 0.197, -0.01, 0.774, 1.064, 0.78, 0.018)
    block("drape", "linen", 0.197, -0.409, 0.628, 1.064, 0.018, 0.164)


def _board(block, col):
    for x in (-0.93, 0.93):
        block("base", "walnut", x, 0, 0, 0.167, 0.56, 0.072)
        block("pier", col, x, 0.08, 0.072, 0.077, 0.086, 0.676)
    block("frame", col, 0, 0.08, 0.748, 2.3, 0.118, 1.332)
    block("chalkFace", "pine", 0, 0, 0.828, 2.14, 0.042, 1.172)
    block("shelf", "maple", 0, -0.07, 0.748, 2.3, 0.182, 0.055)
    block("eraser", "walnut", 0.753, -0.08, 0.803, 0.19, 0.091, 0.06)
    for i, width in enumerate((1.02, 0.87, 0.64, 0.76)):
        block(
            "chalkLine",
            "ivory",
            -0.95 + width / 2,
            -0.024,
            1.78 - i * 0.178,
            width,
            0.006,
            0.018,
        )
    for i, h in enumerate((0.26, 0.41, 0.32, 0.54)):
        block("chalkLine", "sage", 0.34 + i * 0.16, -0.024, 1.10, 0.116, 0.006, h)


def _seating(block, kind, col):
    if kind in ("audienceRow", "audienceBank"):
        count = 4 if kind == "audienceRow" else 8
        for i in range(count + 1):
            x = -0.27 * count + i * 0.54
            block("seatSupport", "iron", x, 0, 0, 0.064, 0.56, 0.597)
            block("armRest", "walnut", x, 0, 0.597, 0.072, 0.56, 0.06)
            if i < count:
                block("seat", "walnut", x + 0.27, -0.052, 0.316, 0.476, 0.548, 0.046)
                block("seatPad", col, x + 0.27, -0.052, 0.362, 0.45, 0.54, 0.112)
                block("seatBack", col, x + 0.27, 0.286, 0.316, 0.468, 0.128, 0.724)
                block("binding", "brass", x + 0.27, 0.286, 1.04, 0.45, 0.11, 0.028)
    elif kind == "waitingBench":
        for x in (-0.962, 0.962):
            block("base", "iron", x, 0, 0, 0.126, 0.656, 0.041)
            block("seatSupport", "iron", x, 0, 0.041, 0.068, 0.61, 0.371)
            block("seatSupport", "iron", x, 0.264, 0.412, 0.068, 0.082, 0.548)
            block("armPanel", "iron", x, -0.15, 0.412, 0.068, 0.07, 0.21)
            block("armRest", col, x, -0.055, 0.622, 0.101, 0.442, 0.059)
        block("seatRail", "iron", 0, -0.028, 0.326, 1.856, 0.466, 0.086)
        for i in range(4):
            block("slat", col, 0, -0.242 + i * 0.124, 0.412, 1.856, 0.108, 0.049)
            block("slat", col, 0, 0.197, 0.528 + i * 0.115, 2.014, 0.052, 0.102)
    else:
        for x in (-1.027, 1.027):
            block("armPanel", col, x, 0, 0, 0.086, 0.636, 0.711)
            block("armRest", "walnut", x, 0, 0.711, 0.086, 0.676, 0.06)
        block("seat", col, 0, -0.069, 0.404, 1.968, 0.485, 0.069)
        block("seatBack", col, 0, 0.217, 0.154, 1.968, 0.087, 0.875)
        block("binding", "walnut", 0, 0.217, 1.029, 2.012, 0.116, 0.058)
        block("shelf", "walnut", 0, 0.3025, 0.735, 1.772, 0.084, 0.046)
        for x in (-0.555, 0, 0.555):
            block("book", "wine", x, 0.3, 0.781, 0.166, 0.056, 0.21)
        block("kneeler", "walnut", 0, -0.232, 0.098, 1.968, 0.172, 0.06)
        block("seatPad", "wine", 0, -0.232, 0.158, 1.892, 0.166, 0.044)


def _shrine(block, col):
    block("plinth", "stone", 0, 0, 0, 1.78, 0.938, 0.135)
    block("panel", "wine", 0, 0.365, 0.135, 1.352, 0.093, 1.766)
    for x in (-0.73, 0.73):
        block("pier", col, x, 0.108, 0.135, 0.147, 0.184, 1.64)
        block("capital", "brass", x, 0.108, 1.775, 0.218, 0.221, 0.126)
    block("cornice", col, 0, 0.187, 1.901, 1.747, 0.53, 0.085)
    block("coping", "gold", 0, 0.187, 1.986, 1.79, 0.56, 0.048)
    block("pier", col, 0, -0.073, 0.135, 0.822, 0.513, 0.651)
    block("top", "marble", 0, -0.073, 0.786, 1.272, 0.701, 0.078)
    for x in (-0.46, 0.46):
        block("base", "brass", x, 0.08, 0.864, 0.156, 0.156, 0.04)
        block("stem", "gold", x, 0.08, 0.904, 0.051, 0.051, 0.232)
        block("tray", "brass", x, 0.08, 1.136, 0.107, 0.107, 0.05)
        block("candle", "ivory", x, 0.08, 1.186, 0.07, 0.07, 0.216)
    block("potBody", "bronze", 0, -0.074, 0.864, 0.39, 0.37, 0.301)
    block("potShoulder", "bronze", 0, -0.074, 1.165, 0.39, 0.37, 0.108)
    block("potLip", "gold", 0, -0.074, 1.273, 0.239, 0.22, 0.042)


def _ticket(block, col):
    block("base", "walnut", 0, -0.015, 0, 1.62, 0.788, 0.096)
    block("case", col, 0, -0.015, 0.096, 1.673, 0.834, 0.862)
    block("top", "marble", 0, -0.015, 0.958, 1.751, 0.942, 0.074)
    for sign in (-1, 1):
        x = 0.776 * sign
        block("frame", "walnut", x, -0.142, 1.032, 0.084, 0.2, 0.899)
        block("panel", col, 0.526 * sign, -0.142, 1.032, 0.416, 0.074, 0.899)
        block("rack", "walnut", 0.526 * sign, -0.231, 1.078, 0.327, 0.104, 0.439)
        for i in range(3):
            block(
                "fareTicket",
                ("paper", "sky", "sand")[i],
                0.526 * sign,
                -0.29,
                1.129 + i * 0.123,
                0.244,
                0.014,
                0.089,
            )
    block("tray", "brass", 0, -0.237, 1.032, 0.46, 0.42, 0.02)
    block("fareTicket", "ivory", 0.046, -0.302, 1.052, 0.142, 0.073, 0.009)
    block("fascia", "walnut", 0, -0.142, 1.931, 1.736, 0.254, 0.198)
    block("inlay", "brass", 0, -0.279, 1.974, 1.608, 0.02, 0.11)


def _market(block, col):
    for x in (-0.948, 0.948):
        for y in (-0.627, 0.627):
            block("pier", "walnut", x, y, 0, 0.075, 0.075, 1.982)
        block("beam", "oak", x, 0, 1.982, 0.098, 1.40, 0.082)
    for i in range(7):
        x = 0.294 * (i - 3)
        mat = "ivory" if i % 2 else col
        block("canopy", mat, x, 0, 2.064, 0.294, 1.49, 0.048)
        block("valance", mat, x, -0.724, 1.912, 0.294, 0.042, 0.152)
    block("case", "oak", 0, -0.237, 0, 1.68, 0.746, 0.742)
    block("top", "walnut", 0, -0.237, 0.742, 1.815, 0.89, 0.068)
    for i, x in enumerate((-0.586, 0, 0.586)):
        block("stockCrate", "maple", x, -0.257, 0.81, 0.549, 0.669, 0.152)
        for dx in (-0.13, 0.13):
            for dy in (-0.157, 0.157):
                block(
                    "stockBulb",
                    ("red", "lime", "orange")[i],
                    x + dx,
                    -0.257 + dy,
                    0.962,
                    0.223,
                    0.249,
                    0.22 if i == 1 else 0.168,
                )


def _forge(block, col):
    block("masonry", "brick", -0.265, 0.037, 0, 1.197, 0.924, 0.658)
    block("hearth", "slate", -0.265, 0.037, 0.658, 1.214, 0.954, 0.091)
    block("masonry", col, -0.265, 0.39, 0.749, 1.197, 0.218, 0.621)
    for x in (-0.767, 0.237):
        block("masonry", "brick", x, 0.024, 0.749, 0.193, 0.514, 0.621)
    block("smokeHood", "iron", -0.265, 0.113, 1.37, 1.236, 0.819, 0.207)
    block("smokeHood", "slate", -0.265, 0.208, 1.577, 0.872, 0.59, 0.218)
    block("smokeHood", "iron", -0.265, 0.28, 1.795, 0.426, 0.431, 0.41)
    for i, mat in enumerate(("rust", "orange", "red", "sun", "rust")):
        block(
            "ember",
            mat,
            (i - 2) * 0.146 - 0.265,
            0.053,
            0.749,
            0.131,
            0.36,
            0.079 if i % 2 else 0.046,
        )
    block("base", "walnut", 0.646, -0.16, 0, 0.36, 0.593, 0.539)
    block("anvil", "iron", 0.646, -0.16, 0.539, 0.383, 0.554, 0.078)
    block("anvil", "iron", 0.646, -0.16, 0.617, 0.236, 0.266, 0.148)
    block("anvil", "slate", 0.646, -0.16, 0.765, 0.302, 0.644, 0.113)
