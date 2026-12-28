"""SportsFields-1 for Compose-1. Grounded WIR assemblies, RH ENU metres.

Local X is the long axis before rotation. Dimensions include the perimeter
runoff. Short sites use training layouts. Lines and nets are static solids,
not a certification of competition, safety or gameplay compliance.
"""

from functools import partial
from math import acos, pi, sqrt, tau

from wb.common import require, vector
from wb.parametric.kit import Z, rot

from .fixtures import Assembly
from .sports_equipment import DECK, basket, goal, net

# Painted strokes are broadened slightly for distant site views. The playing
# dimensions, lane centre spacing and equipment heights remain independent.
_PITCH_STROKE = 0.15
_LANE_STROKE = 0.126
_COURT_STROKE = 0.092

DEFAULTS = {
    "athletics_track": [132, 72, 2.62],
    "football_pitch": [111, 74, 2.62],
    "basketball_court": [32, 19, 4.12],
    "volleyball_court": [24, 15, 3.35],
    "tennis_court": [36.57, 18.29, 1.22],
}
MINIMUM = {
    "athletics_track": [58, 34, 2.62],
    "football_pitch": [32, 19, 2.62],
    "basketball_court": [24, 14, 4.12],
    "volleyball_court": [21, 12, 3.35],
    "tennis_court": [28, 14, 1.22],
}

GUIDE = """运动场地用单独的完整工具，落地，features 只填一个工具且值为 1。长宽可互换，含缓冲边界，器材高度以实物为准。
athletics_track 田径操场含分道椭圆跑道、内场草坪和一对球门，建议132×72×2.62米，紧凑训练场至少58×34米。football_pitch 独立足球场111×74×2.62米，可用小场训练规格。篮球场含篮架 basketball_court 32×19×4.12米、排球场含球网 volleyball_court 24×15×3.35米、网球场含球网 tennis_court 36.57×18.29×1.22米。勿另列附属器材或重复内场。"""


def plan_size(tool, size):
    """Fit undersized proposals before site reservation. Preserve orientation."""
    require(
        tool in DEFAULTS and vector(size, 3, 0.001, 1_000_000),
        "无效的运动场地或米制外廓",
    )
    w, d, h = MINIMUM[tool]
    if size[0] < size[1]:
        w, d = d, w
    return [max(w, size[0]), max(d, size[1]), h]


def program(tool):
    """One complete component in the Shape-1 design box."""
    require(tool in DEFAULTS, "未注册的运动场工具")
    return [[tool, "turf", 50, 50, 50, 100, 100, 100]]


def _mat(m, color, x, y, w, d):
    m.box(color, (x, y, DECK - 0.007), (w, d, 0.014))


def _line(m, x, y, w, d, part="界线", color="white"):
    m.box(color + "@" + part, (x, y, DECK + 0.003), (w, d, 0.012))


def _box(m, x, y, w, d, part, stroke=_COURT_STROKE):
    for s in (-1, 1):
        _line(m, x, y + s * d / 2, w + stroke, stroke, part)
        _line(m, x + s * w / 2, y, stroke, d - stroke, part)


def _arc(m, x, y, r, part, angle=tau, start=0, stroke=_COURT_STROKE):
    m.arc(
        "white@" + part,
        (x, y, DECK + 0.003),
        r,
        stroke,
        0.012,
        angle,
        64 if angle == tau else 32,
        axis=Z,
        start=start,
    )


def _spot(m, x, y, r, part):
    m.rod("white@" + part, (x, y, DECK - 0.002), (x, y, DECK + 0.011), r, 12)


def _pitch(m, length, width):
    """Striped grass, opposing goals, marked boxes and a clear centre circle."""
    # Reserve extra apron on square or very long parcels rather than stretching
    # the goals apart until penalty areas overlap their own penalty arcs.
    length = min(length, width * 2.3)
    width = min(width, length * 0.75)
    a, b = length / 2, width / 2
    stripes = 12
    for i in range(stripes):
        color = ("turf", "grass")[i % 2]
        _mat(
            m,
            color + "@草坪剪纹",
            length * ((i + 0.5) / stripes - 0.5),
            0,
            length / stripes,
            width,
        )
    _box(m, 0, 0, length, width, "足球边线", _PITCH_STROKE)
    _line(m, 0, 0, _PITCH_STROKE, width, "中线")
    r = min(9.15, width * 0.154, length * 0.135)
    _arc(m, 0, 0, r, "中圈", stroke=_PITCH_STROKE)
    _spot(m, 0, 0, 0.164, "中点")
    goal_width = min(7.32, width * 0.25)
    box_depth = min(16.5, length * 0.173)
    box_width = min(40.32, width * 0.65)
    area = min(5.5, box_depth / 3)
    penalty = box_depth * 2 / 3
    for s in (-1, 1):
        end = s * a
        _box(
            m, end - s * box_depth / 2, 0, box_depth, box_width, "罚球区", _PITCH_STROKE
        )
        _box(
            m,
            end - s * area / 2,
            0,
            area,
            goal_width + 2 * area,
            "球门区",
            _PITCH_STROKE,
        )
        _spot(m, end - s * penalty, 0, 0.155, "罚球点")
        phi = acos(min(0.98, (box_depth - penalty) / r))
        _arc(
            m,
            end - s * penalty,
            0,
            r,
            "罚球弧",
            2 * phi,
            (pi if s > 0 else 0) - phi,
            _PITCH_STROKE,
        )
        for t in (-1, 1):
            start = (pi if s > 0 else 0) + (0 if s * t > 0 else -pi / 2)
            _arc(m, end, t * b, min(1, width * 0.032), "角球弧", pi / 2, start, 0.085)
        goal(m, s, a, goal_width)


def _number(m, x, y, n):
    """Seven-segment lane numerals laid in the straights before the finish."""
    code = ("bc", "abdeg", "abcdg", "bcfg", "acdfg", "acdefg", "abc", "abcdefg")[n - 1]
    for key, u, v, w, h in (
        ("a", 0, 0.34, 0.40, 0.082),
        ("b", 0.18, 0.17, 0.073, 0.31),
        ("c", 0.18, -0.17, 0.073, 0.31),
        ("d", 0, -0.34, 0.40, 0.082),
        ("e", -0.18, -0.17, 0.073, 0.31),
        ("f", -0.18, 0.17, 0.073, 0.31),
        ("g", 0, 0, 0.40, 0.082),
    ):
        if key in code:
            _line(m, x + u, y + v, w, h, "跑道编号")


def _athletics(m, long, short):
    # The closed track consists of tangential straights and circular bends.
    # A rectangle inscribed into the clear infield can't cut the inner lanes.
    width = min(short, long * 0.64, 96)
    length = min(long, 178)
    outer = width / 2 - 1.3
    a = (length - width) / 2
    lanes = 8 if width >= 66 else 6 if width >= 46 else 4
    lane_width = 1.22
    inside = outer - lanes * lane_width
    for i in range(lanes):
        r = inside + (i + 0.5) * lane_width
        mat = ("red", "clay")[i % 2] + "@塑胶跑道"
        for s in (-1, 1):
            _mat(m, mat, 0, s * r, 2 * a, lane_width)
            m.arc(
                mat,
                (s * a, 0, DECK - 0.007),
                r,
                lane_width,
                0.014,
                pi,
                56,
                axis=Z,
                start=-s * pi / 2,
            )
        _number(m, a - 2.5, -r, i + 1)
        for sign in (-1, 1):
            _line(m, sign * (a - 0.73), -sign * r, 0.106, lane_width, "起终点")
            _line(m, sign * (a - 6.0), sign * r, 0.144, 0.31, "接力标识", "sun")
    for i in range(lanes + 1):
        r = inside + i * lane_width
        for s in (-1, 1):
            _line(m, 0, s * r, 2 * a, _LANE_STROKE, "直道分道线")
            m.arc(
                "white@弯道分道线",
                (s * a, 0, DECK + 0.003),
                r,
                _LANE_STROKE,
                0.012,
                pi,
                56,
                axis=Z,
                start=-s * pi / 2,
            )
    safe = inside - 1.34
    b = min(34, safe * 0.83)
    half = min(52.5, a + sqrt(safe**2 - b**2), a + safe - 2)
    _pitch(m, 2 * half, 2 * b)


def _basketball(m, long, short):
    a, b = min(14, long / 2 - 2), min(7.5, short / 2 - 2)
    _mat(m, "teal@篮球场面", 0, 0, 2 * a, 2 * b)
    _box(m, 0, 0, 2 * a, 2 * b, "篮球边线")
    _line(m, 0, 0, _COURT_STROKE, 2 * b, "中线")
    _arc(m, 0, 0, 1.8, "中圈")
    for s in (-1, 1):
        # Keep the hoop centre and throw line fixed even on smaller practice courts.
        x = s * (a - 1.575)
        free = s * (a - 5.80)
        m.box("tile@限制区", (s * (a - 2.90), 0, DECK - 0.001), (5.80, 4.90, 0.008))
        _box(m, s * (a - 2.90), 0, 5.80, 4.90, "限制区线")
        _arc(m, free, 0, 1.8, "罚球圈")
        _arc(m, x, 0, 1.25, "篮下弧", pi, pi / 2 if s > 0 else -pi / 2)
        r = min(6.75, b - 0.46)
        d = r - 0.15
        phi = pi / 2 - acos(d / r)
        _arc(m, x, 0, r, "三分弧", 2 * phi, (pi if s > 0 else 0) - phi)
        run = 1.575 + sqrt(r * r - d * d)
        for sign in (-1, 1):
            _line(m, s * (a - run / 2), sign * d, run, _COURT_STROKE, "底角三分线")
            for j in range(4):
                _line(m, s * (a - 1.76 - 0.91 * j), sign * 2.55, 0.065, 0.23, "站位线")
        basket(m, s, a)


def _racquet_or_net(m, tennis):
    a, b = (11.885, 5.485) if tennis else (9, 4.5)
    _mat(m, "blue@网球场面" if tennis else "tile@排球场面", 0, 0, 2 * a, 2 * b)
    _box(m, 0, 0, 2 * a, 2 * b, "比赛界线")
    if tennis:
        for s in (-1, 1):
            _line(m, 0, s * 4.115, 2 * a, _COURT_STROKE, "单打边线")
            _line(m, s * 6.40, 0, _COURT_STROKE, 8.23, "发球线")
            _line(m, s * (a - 0.095), 0, 0.19, 0.055, "中心标志")
        _line(m, 0, 0, 12.8, _COURT_STROKE, "中线")
    else:
        _line(m, 0, 0, _COURT_STROKE, 2 * b, "中线")
        for s in (-1, 1):
            _line(m, s * 3, 0, _COURT_STROKE, 2 * b, "进攻线")
            for j in range(4):
                for t in (-1, 1):
                    _line(m, s * 3, t * (b + 0.24 + j * 0.27), 0.055, 0.15, "延长线")
    net(m, tennis)


def build(tool, size):
    """Generate an exact planned footprint without scaling hoops or net height."""
    fitted = plan_size(tool, size)
    require(
        all(abs(a - b) < 1e-6 for a, b in zip(size, fitted)),
        f"{tool} 需先预留运动场地和器材的实际米制外廓 {fitted}",
    )
    long, short = max(size[:2]), min(size[:2])
    m = Assembly()
    surface = {
        "athletics_track": "sward",
        "football_pitch": "leaf",
        "basketball_court": "steel",
        "volleyball_court": "teal",
        "tennis_court": "jade",
    }[tool]
    m.box(surface + "@场地缓冲带", (0, 0, 0.059), (long, short, 0.118))
    if tool == "athletics_track":
        _athletics(m, long, short)
    elif tool == "football_pitch":
        _pitch(m, min(long - 6, 105), min(short - 4, 68))
    elif tool == "basketball_court":
        _basketball(m, long, short)
    else:
        _racquet_or_net(m, tool == "tennis_court")
    if size[0] < size[1]:
        turn = rot(pi / 2)
        for group in m.blocks.values():
            for xyz, _, normals in group:
                xyz[:] = xyz @ turn.T
                normals[:] = normals @ turn.T
    return m


TOOLS = {k: partial(build, k, size) for k, size in DEFAULTS.items()}
