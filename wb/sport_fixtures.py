"""Venue-1 sports fittings. Room-local metres, +Z up, approach from -Y.

The reserved rectangles include movement clearance. Each named part is a
closed, independently editable WIR cell. Nets and fitness devices are static.
"""

KITS = {
    "badmintonCourt": "室内羽毛球场，含单双打标线、网柱、球网与周边留白，须有宽敞净区",
    "tableTennis": "球台、网架和乒乓球拍，预留两端挥拍空间",
    "weightBench": "卧推训练凳和两端带配重的杠铃架，含防滑垫",
    "treadmill": "跑步机，带跑带、扶手与仪表台",
    "bleachers": "三层阶梯看台与护栏，朝向运动区",
}

SIZES = {
    "badmintonCourt": (15.6, 7.6),
    "tableTennis": (5.42, 3.28),
    "weightBench": (2.64, 2.32),
    "treadmill": (1.28, 2.48),
    "bleachers": (3.8, 1.96),
}

NAMES = dict(
    badmintonCourt="羽毛球场",
    tableTennis="乒乓球台",
    weightBench="卧推架",
    treadmill="跑步机",
    bleachers="阶梯看台",
    sportMat="运动地垫",
    courtStripe="场地标线",
    netPost="网柱",
    meshCord="网绳",
    netTape="球网包带",
    gameTable="球台面板",
    paddle="球拍",
    trainingBall="训练球",
    gymPad="训练凳软垫",
    barbell="杠铃杆",
    weightPlate="配重片",
    runningBelt="跑带",
    handGrip="防滑握把",
    sportPanel="训练仪表",
    tierDeck="看台踏步",
    tierSeat="看台座板",
    tierBack="看台靠背",
    sportFrame="训练架",
    sportRail="护栏",
    sportFoot="防滑支脚",
)


def playing_area(bounds, north, request, cap, accessible):
    """Centre the playing area and face paired bleachers into it from the sides."""
    sport = "badmintonCourt" if "badmintonCourt" in request else "tableTennis"
    if set(request) - {sport, "bleachers"} or sum(request.values()) > cap:
        return None
    a, b, d, e = bounds
    width, depth = d - a, e - b
    n = request[sport]
    seats = request.get("bleachers", 0)
    for turn in (0, 1):
        w, h = SIZES[sport][:: (-1 if turn else 1)]
        # A door may open into the table's free motion allowance, but never
        # against a solid object. The court keeps a separate entrance apron.
        entry = 1.76 if sport == "badmintonCourt" else 0.76
        for cols in range(n, 0, -1):
            rows = (n + cols - 1) // cols
            span = cols * (w + 0.64) - 0.64
            run = rows * (h + 0.72) - 0.72
            side = 1.2 + SIZES["bleachers"][1] + 0.28 if seats else 0.24
            if span + side * 2 > width or run + entry + 0.26 > depth:
                continue
            cx, cy = width / 2, max(depth / 2, entry + run / 2)
            poses = []
            for i in range(n):
                j, k = divmod(i, cols)
                x = cx + (k - (min(cols, n - j * cols) - 1) / 2) * (w + 0.64)
                poses.append((sport, x, cy + (j - (rows - 1) / 2) * (h + 0.72), turn))
            sw, sd = SIZES["bleachers"]
            pairs = (seats + 1) // 2
            if pairs * (sw + 0.36) > depth:
                continue
            for j in range(seats):
                s = 1 if j % 2 else -1
                x = cx + s * (span / 2 + 1.2 + sd / 2)
                y = depth / 2 + (j // 2 - (pairs - 1) / 2) * (sw + 0.36)
                poses.append(("bleachers", x, y, -s))
            obstacles = []
            for kind, x, y, t in poses:
                sx, sy = SIZES[kind][:: (-1 if t else 1)]
                obstacles.append(
                    ((x - sx / 2, y - sy / 2, x + sx / 2, y + sy / 2), kind, t)
                )
            if accessible(width, depth, obstacles):
                return [
                    (k, a + x, e - y if north else b + y, t) for k, x, y, t in poses
                ]
    return None


def _court(block, col):
    # Court lines and net stay together under room rotation.
    z = 0.018
    block("sportMat", "teal", 0, 0, 0, 15.24, 7.28, z)

    def stripe(x, y, w, d):
        block("courtStripe", "white", x, y, z, w, d, 0.004)

    for s in (-1, 1):
        stripe(6.7 * s, 0, 0.06, 6.16)
        for y in (2.59, 3.05):
            stripe(0, y * s, 13.34, 0.06)
        for x in (1.98, 5.94):
            stripe(x * s, 0, 0.06, 5.12)
            for side in (-1, 1):
                stripe(x * s, side * 2.82, 0.06, 0.4)
        for left, right in ((2.01, 5.91), (5.97, 6.67)):
            stripe(s * (left + right) / 2, 0, right - left, 0.06)
        y = s * 3.32
        block("sportFoot", "slate", 0, y, z, 0.39, 0.32, 0.08)
        block("netPost", "silver", 0, y, z + 0.08, 0.08, 0.08, 1.47)
    block("netTape", "white", 0, 0, z + 1.48, 0.05, 6.56, 0.07)
    for j in range(7):
        block("meshCord", "navy", 0, 0, z + 0.79 + j * 0.107, 0.014, 6.56, 0.021)
    for j in range(-7, 8):
        block("meshCord", "navy", 0.014, j * 0.422, z + 0.79, 0.014, 0.014, 0.69)


def _table(block, col):
    for s in (-1, 1):
        for t in (-1, 1):
            block("sportFoot", "slate", s * 0.94, t * 0.55, 0, 0.145, 0.141, 0.073)
            block("sportFrame", "steel", s * 0.94, t * 0.55, 0.073, 0.068, 0.068, 0.627)
        block("sportFrame", "silver", s * 0.94, 0, 0.26, 0.058, 1.032, 0.056)
        block("sportFrame", "navy", 0, s * 0.55, 0.35, 1.812, 0.046, 0.065)
    block("gameTable", "blue", 0, 0, 0.7, 2.74, 1.525, 0.06)
    for s in (-1, 1):
        block("courtStripe", "white", s * 1.358, 0, 0.76, 0.024, 1.525, 0.003)
        block("courtStripe", "white", 0, s * 0.7505, 0.76, 2.692, 0.024, 0.003)
        block("netPost", "iron", 0, s * 0.7865, 0.71, 0.05, 0.048, 0.205)
        block(
            "paddle",
            "wine" if s < 0 else "red",
            s * 0.86,
            s * 0.28,
            0.76,
            0.151,
            0.144,
            0.019,
        )
        block("handGrip", "maple", s * 0.994, s * 0.28, 0.76, 0.117, 0.032, 0.017)
    block("courtStripe", "white", 0, 0, 0.76, 2.692, 0.01, 0.003)
    block("meshCord", "night", 0, 0, 0.766, 0.018, 1.525, 0.133)
    block("netTape", "white", 0, 0, 0.899, 0.025, 1.525, 0.016)
    block("trainingBall", "sun", -0.63, -0.22, 0.76, 0.04, 0.04, 0.04)


def _weights(block, col):
    block("sportMat", "slate", 0, 0, 0, 2.34, 2.02, 0.026)
    for s in (-1, 1):
        block("sportFoot", "iron", s * 0.53, 0.39, 0.026, 0.14, 1.04, 0.062)
        block("sportFrame", "silver", s * 0.53, 0.54, 0.088, 0.079, 0.095, 1.065)
        block("sportFrame", "navy", s * 0.53, 0.54, 1.153, 0.112, 0.143, 0.084)
        for i, (r, c) in enumerate(
            ((0.22, "cobalt"), (0.195, "red"), (0.154, "black"))
        ):
            # Split each weight at the bar axis to retain a continuous shaft.
            for t in (-1, 1):
                block(
                    "weightPlate",
                    c,
                    s * (0.822 + i * 0.061),
                    0.54,
                    1.258 + (0.021 if t > 0 else -r),
                    0.058,
                    2 * r,
                    r - 0.021,
                )
    block("barbell", "silver", 0, 0.54, 1.237, 2.08, 0.042, 0.042)
    for y in (-0.51, 0.43):
        block("sportFoot", "iron", 0, y, 0.026, 0.59, 0.12, 0.058)
        block("sportFrame", "steel", 0, y, 0.084, 0.082, 0.092, 0.31)
    block("gymPad", "night", 0, -0.05, 0.394, 0.37, 1.38, 0.092)
    block("gymPad", col, 0, 0.501, 0.486, 0.35, 0.241, 0.044)


def _treadmill(block, col):
    block("sportFrame", "slate", 0, 0, 0, 0.91, 1.95, 0.126)
    block("runningBelt", "night", 0, -0.09, 0.126, 0.645, 1.77, 0.036)
    block("sportFrame", "steel", 0, 0.885, 0.126, 0.91, 0.18, 0.112)
    for s in (-1, 1):
        x = s * 0.392
        block("sportFrame", "silver", x, -0.09, 0.126, 0.118, 1.77, 0.076)
        block("sportFrame", "steel", x, 0.691, 0.202, 0.076, 0.082, 0.968)
        block("handGrip", "night", x, 0.366, 1.025, 0.068, 0.568, 0.065)
        block("courtStripe", "white", s * 0.27, -0.09, 0.162, 0.018, 1.69, 0.004)
    block("sportPanel", "slate", 0, 0.672, 1.17, 0.892, 0.345, 0.096)
    block("sportPanel", "navy", 0, 0.744, 1.266, 0.54, 0.085, 0.249)
    for i in range(7):
        block(
            "sportPanel",
            "sky",
            (i - 3) * 0.052,
            0.6965,
            1.329,
            0.031,
            0.01,
            0.05 + (i * 3 % 5) * 0.019,
        )
    for s in (-1, 1):
        block(
            "sportPanel",
            "red" if s < 0 else "jade",
            s * 0.212,
            0.576,
            1.266,
            0.095,
            0.06,
            0.019,
        )


def _seats(block, col):
    for i in range(3):
        y = (i - 1) * 0.56
        h = 0.33 + 0.312 * i
        block("tierDeck", "slate", 0, y, 0, 3.45, 0.56, h)
        for x in (-1.23, -0.41, 0.41, 1.23):
            block("tierSeat", "blue" if i != 1 else "sky", x, y, h, 0.59, 0.419, 0.072)
            block("tierBack", "cobalt", x, y + 0.181, h + 0.072, 0.59, 0.057, 0.276)
    for s in (-1, 1):
        block("sportRail", "silver", s * 1.632, 0.764, 0.954, 0.05, 0.045, 0.868)
    block("sportRail", "silver", 0, 0.764, 1.822, 3.35, 0.05, 0.042)


BUILD = dict(
    badmintonCourt=_court,
    tableTennis=_table,
    treadmill=_treadmill,
    weightBench=_weights,
    bleachers=_seats,
)
