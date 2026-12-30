"""Seating-1. Static groups in local XY metres, +Z up, student gaze along -Y.

Each group has one editable WIR path. Footprints include all chair backs, but
circulation is provided by the enclosing room. No simulated chair movement.
"""

from collections import Counter, defaultdict

KITS = {
    "studyRow": "双席学习排，面向同一侧，两张独立课桌，各有椅子和课本",
    "studyBank": "四席学习排，面向同一侧，四张独立课桌，各有椅子和课本，排中无过道",
    "readingRow": "四席共用阅览长桌，双侧对坐，含书本和阅读灯",
    "diningRow": "六席公共餐桌，双侧各三把椅子，配餐盘和餐具",
}
SIZES = {
    "studyRow": (1.52, 1.16),
    "studyBank": (3.16, 1.16),
    "readingRow": (2.10, 1.78),
    "diningRow": (2.32, 1.68),
}
NAMES = dict(
    studyRow="双席课桌椅",
    studyBank="四席课桌椅",
    readingRow="四席阅览桌椅",
    diningRow="六席餐桌椅",
    bookCover="书封",
    mealTray="餐盘",
    deskFoot="桌脚横座",
    tieBar="桌架横梁",
)
PLACES = dict(studyRow=2, studyBank=4, readingRow=4, diningRow=6)
SHARED = ("readingRow", "diningRow")
BENCHES = frozenset(("waitingBench", "steamBench", "pew", "changingBench", "bench"))


def summary(by_kit):
    """Seats in one measured space. Keep the legacy total for older readers."""
    total = sum(by_kit.values())
    estimated = sum(n for kind, n in by_kit.items() if kind in BENCHES)
    return dict(
        seats=total,
        independentSeats=total - estimated,
        estimatedSeats=estimated,
        seatsByKit=dict(by_kit),
    )


def _chair(block, x, y, side, finish):
    for dx in (-0.17, 0.17):
        for dy in (-0.155, 0.155):
            block("seatSupport", "iron", x + dx, y + dy, 0, 0.036, 0.036, 0.413)
    block("seat", "maple", x, y, 0.413, 0.434, 0.407, 0.045)
    block("seatBack", finish, x, y + side * 0.183, 0.458, 0.402, 0.041, 0.345)


def _book(block, x, y, variant):
    cover = ("teal", "wine", "indigo", "ochre")[variant % 4]
    block("bookCover", cover, x, y, 0.75, 0.274, 0.215, 0.014)
    block("folio", "paper", x, y, 0.764, 0.252, 0.196, 0.016)


def _table(block, x, y, w, d, col):
    for side in (-1, 1):
        a = x + side * (w / 2 - 0.072)
        block("deskFoot", "iron", a, y, 0, 0.065, d - 0.048, 0.039)
        block("leg", "steel", a, y, 0.039, 0.048, 0.112, 0.667)
    block("tieBar", "iron", x, y, 0.618, w - 0.192, 0.062, 0.088)
    block("top", col, x, y, 0.706, w, d, 0.044)


def furnish(block, kind, col):
    if kind in ("studyRow", "studyBank"):
        # Preserve the two-desk pitch inside each pair. No aisle between pairs.
        for i, centre in enumerate((0,) if kind == "studyRow" else (-0.82, 0.82)):
            for j, dx in enumerate((-0.38, 0.38)):
                x = centre + dx
                _table(block, x, -0.289, 0.714, 0.535, col)
                _chair(block, x, 0.285, 1, "teal")
                _book(block, x + dx * 0.19, -0.251 - j * 0.058, 2 * i + j)
        return

    dining = kind == "diningRow"
    _table(block, 0, 0, 2.244 if dining else 2.024, 0.80 if dining else 0.86, col)
    for side in (-1, 1):
        for j, x in enumerate((-0.73, 0, 0.73) if dining else (-0.485, 0.485)):
            if dining:
                _chair(block, x, side * 0.609, side, "cherry" if j == 1 else "clay")
                block("mealTray", "slate", x, side * 0.211, 0.75, 0.45, 0.285, 0.018)
                block("tableware", "ivory", x, side * 0.211, 0.768, 0.254, 0.207, 0.037)
            else:
                _chair(block, x, side * 0.658, side, "pine")
                _book(block, x + side * 0.087, side * 0.248, 1 + side + j)
                block(
                    "binding",
                    "brass",
                    x + side * 0.087,
                    side * 0.248,
                    0.78,
                    0.011,
                    0.196,
                    0.006,
                )
    if not dining:
        for x in (-0.485, 0.485):
            block("base", "bronze", x, 0, 0.75, 0.208, 0.126, 0.032)
            block("stem", "brass", x, 0, 0.782, 0.031, 0.031, 0.292)
            block("shade", "jade", x, 0, 1.098, 0.45, 0.162, 0.093)
            block("binding", "opal", x, 0, 1.074, 0.401, 0.125, 0.024)


def count(kind, parts):
    """Count built seats in a Components-1 unit, including legacy fixture stock.

    Continuous benches use 0.60 m per person. A row of timber slats is a
    single surface, independent of orientation and number of slats.
    """
    tools = Counter(p[1] for p in parts)
    if kind in ("audienceRow", "audienceBank"):
        # Stock has upholstered seats only. Native rows also have a base.
        return min(tools["seat"] or tools["seatPad"], tools["seatBack"])
    if kind == "bleachers":
        return min(tools["tierSeat"], tools["tierBack"])
    if kind in ("waitingBench", "steamBench"):
        tiers = {}
        for p in parts:
            if p[1] == "slat" and p[8] < min(p[6:8]):
                tiers[p[5]] = max(tiers.get(p[5], 0), max(p[6:8]))
        return sum(int(width / 0.60) for width in tiers.values())
    if kind in ("pew", "changingBench", "bench"):
        surface = "top" if kind == "bench" else "seat"
        return sum(int(max(p[6:8]) / 0.60) for p in parts if p[1] == surface)
    if kind == "chair":
        return int(bool(tools["top"] or tools["seat"] or tools["chair"]))
    if kind in KITS:
        return min(tools["seat"], tools["seatBack"])
    return tools["seat"]


def measure(c, ids):
    """Use actual unit ownership, including room edits and externally sourced kits."""
    units = defaultdict(list)
    for i in ids:
        path = c.index.paths[i].rsplit("/", 1)[0]
        units[path].append(c.cells[i])
    counts = Counter()
    for path, parts in units.items():
        kind = c.index.nodes[path]["kind"]
        if number := count(kind, parts):
            counts[kind] += number
    return counts
