"""LandmarkMassing-1. Stepped plates in local ENU metres, public edge on -Y.

Only new editable flat-roofed landmarks opt into this geometry. The two
insets per floor are measured from the original south and north boundaries.
They are part of the stored plan, not additional scale factors.
"""

from math import floor, sqrt

from .common import require, vector

VERSION = "LandmarkMassing-1"
STRATEGIES = ("cascade", "podium", "pavilion", "courtyard")
_DEFAULT = {
    "glass": "podium",
    "terrace": "cascade",
    "frame": "cascade",
    "brick": "courtyard",
    "civic": "pavilion",
    "arcade": "podium",
}


def massing(size, levels, facade, daylight=None, *, strategy=None):
    """Reserve usable setbacks, not a succession of unwalkable ledges."""
    if (
        facade not in _DEFAULT
        or type(levels) is not int
        or not 1 <= levels <= 16
        or not vector(size, 3, 0.01, 1e6)
        or min(size[:2]) < 20
        or size[2] < levels * 2.8 + 0.28 - 1e-6
    ):
        return None
    require(strategy is None or strategy in STRATEGIES, "无法识别地标退台策略")
    if strategy is None:
        strategy = _DEFAULT[facade]
        if daylight and levels >= 3:
            if daylight[-1] == "controlled":
                strategy = "podium"
            elif daylight.count("open") >= 2:
                strategy = "cascade"
    d = size[1]
    porch = min(4.4, max(1.8, d * (0.082 if strategy == "courtyard" else 0.064)))
    limit = floor(d * 0.205 * 1000) / 1000

    def steps(initial, target, count, first):
        distance = min(limit, target) - initial
        # Spread changes between floors, keep a full stair landing on both sides.
        n = min(count, int(distance / 1.75), levels - first)
        if n < 1:
            return [round(initial, 3)] * levels
        at = [first + i * (levels - first) // n for i in range(n)]
        return [
            round(initial + sum(j >= k for k in at) * distance / n, 3)
            for j in range(levels)
        ]

    if strategy == "cascade":
        south = steps(porch, limit, 3, 1)
        north = steps(0, d * 0.068, 1, max(2, levels - 1))
    elif strategy == "pavilion":
        south = steps(porch, d * 0.178, 1, max(1, levels // 2))
        north = steps(0, d * 0.158, 1, max(1, levels // 2))
    elif strategy == "courtyard":
        south = steps(porch, d * 0.145, 1, max(2, levels - 1))
        north = steps(0, limit, 2, 1)
    else:
        south = steps(porch, d * 0.19, 2, max(1, levels // 2))
        north = steps(0, d * 0.09, 1, max(2, levels - 1))
    return dict(
        version=VERSION,
        strategy=strategy,
        circulation="gallery",
        insetsM=[list(p) for p in zip(south, north)],
    )


def validate(c):
    """Validate saved geometry independently of current design defaults."""
    source = c.landmark_massing
    rows = source.get("insetsM", [])
    require(
        source.get("version") == VERSION
        and source.get("strategy") in (*STRATEGIES, "straight")
        and c.landmark_facade in _DEFAULT
        and c.p["roof"] in ("flat", "parapet")
        and not (c.arrival or c.frontage or c.sky_ports or c.motif != "plain")
        and isinstance(rows, list)
        and len(rows) == c.p["levels"]
        and all(vector(pair, 2, 0, c.size[1] * 0.205 + 1e-6) for pair in rows)
        and (
            rows[0][0] >= 1.7
            or source["strategy"] == "straight"
            and not any(map(any, rows))
        )
        and rows[0][1] == 0
        and all(
            b == a or b - a >= 1.7
            for low, high in zip(rows, rows[1:])
            for a, b in zip(low, high)
        ),
        "地标退台方案与当前层数、入口或楼层尺寸不兼容",
    )


def _plant(panel, x, offset, z, width, seed, height):
    """A tapered small tree with a supported crown and layered foliage."""
    trunk = height * 0.34
    panel("stem", "walnut", x, offset, z + trunk / 2, 0.11, 0.11, trunk)
    lower = height * 0.36
    panel(
        "foliage",
        ("leaf", "pine", "cypress")[seed % 3],
        x,
        offset,
        z + trunk + lower / 2,
        width,
        width,
        lower,
        0.79,
    )
    panel(
        "foliage",
        ("moss", "olive", "leaf")[seed % 3],
        x,
        offset,
        z + height * 0.85,
        width * 0.79,
        width * 0.79,
        height * 0.30,
        0.31,
    )


def portico(c, spec, panel, width, module, head):
    """Street jambs frame the actual route to the recessed door. The paving
    rises to the 16 cm finished floor in two steps, without an offset gap.
    """
    total = c.landmark_massing["insetsM"][0][0] + 0.26
    pier = min(0.62, max(0.32, module * 0.064))
    cover = min(2 * c.w - 0.5, max(width + 6.2, min(c.w * 1.38, module * 3.05)))
    clear = width / 2
    # Both columns belong to door1. Keep them on the street alignment; the
    # reveal and portal soffit continue to the recessed interior wall.
    for sign in (-1, 1):
        x = sign * (clear + pier / 2)
        panel("jamb", c.p["accent"], x, total - 0.32, head / 2, pier, 0.54, head)
        panel("inlay", spec.metal, x, total - 0.025, head / 2, pier * 0.43, 0.05, head)
        panel(
            "doorcase",
            spec.metal,
            sign * (clear + 0.066),
            0.1,
            head / 2,
            0.132,
            0.2,
            head,
        )
    panel("threshold", "paving", 0, total - 0.18, 0.04, width, 0.36, 0.08)
    panel(
        "threshold",
        "limestone",
        0,
        (total - 0.36 - 0.32) / 2,
        0.08,
        width,
        total - 0.36 + 0.32,
        0.16,
    )
    for sign in (-1, 1):
        # A pair of shallow benches and planters mark the forecourt edges.
        start = clear + pier
        length = c.w - start
        panel(
            "threshold",
            "paving",
            sign * (c.w + start) / 2,
            (total + 0.2) / 2,
            0.05,
            length,
            total - 0.2,
            0.10,
        )
        panel(
            "threshold",
            "stone",
            sign * (clear + pier / 2),
            (total - 0.59 + 0.20) / 2,
            0.05,
            pier,
            total - 0.79,
            0.10,
        )
        column = sign * (cover / 2 - 0.43)
        panel(
            "pilaster",
            spec.rim,
            column,
            total - 0.47,
            (head + 0.10) / 2,
            0.34,
            0.42,
            head - 0.10,
        )
        panel(
            "binding",
            spec.metal,
            column,
            total - 0.22,
            (head + 0.10) / 2,
            0.14,
            0.08,
            head - 0.10,
        )
        if c.w - cover / 2 > 2.6:
            bed = min(6, c.w - cover / 2 - 1.0)
            x = sign * (c.w - 0.50 - bed / 2)
            panel("planter", "stone", x, total - 0.76, 0.35, bed, 0.86, 0.50)
            count = max(1, int(bed / 1.6))
            for i in range(count):
                _plant(
                    panel,
                    x + bed * ((i + 0.5) / count - 0.5),
                    total - 0.76,
                    0.60,
                    min(1.32, bed / count * 0.89),
                    i + sign,
                    min(1.83 + (i + sign) % 3 * 0.33, c.pitch - 0.66),
                )
            panel("seat", "oak", x, total - 1.41, 0.48, bed, 0.44, 0.12)
    # A visible shadow line, two bronze drip edges and spaced canopy ribs.
    panel(
        "canopy", spec.rim, 0, (total + 0.2) / 2, head + 0.095, cover, total - 0.2, 0.19
    )
    panel("fascia", spec.metal, 0, total - 0.084, head + 0.28, cover, 0.168, 0.18)
    panel("drip", "brass", 0, total - 0.05, head + 0.389, cover, 0.1, 0.038)
    bays = min(22, max(5, round(cover / 1.48)))
    for i in range(bays):
        panel(
            "fin",
            spec.metal,
            cover * ((i + 0.5) / bays - 0.5),
            total / 2,
            head + 0.258,
            0.085,
            total - 0.4,
            0.136,
        )


def terrace(c, spec, panel, width, span, base, j, side):
    """Cover the exposed story below, outside the upper floor and its walls."""
    compact = c.p["levels"] > 8
    # Span is the actual depth of a terrace, measured from this floor's
    # exterior wall to the last floor's drip edge. End posts share no volume.
    panel("slab", "stone", 0, span / 2, base + 0.055, width, span, 0.11)
    finish = "oak" if c.landmark_facade in ("terrace", "arcade") else "paving"
    panel("top", finish, 0, span / 2, base + 0.135, width, span, 0.05)
    n = min(22, max(6, round(width / 3.2)))
    run = width - 0.32
    outer = span - 0.138
    panel("curb", spec.rim, 0, outer, base + 0.24, width, 0.22, 0.16)
    panel("handrail", spec.metal, 0, outer, base + 1.245, width, 0.10, 0.07)
    for i in range(n + 1):
        x = run * (i / n - 0.5)
        panel("post", spec.metal, x, outer, base + 0.765, 0.065, 0.07, 0.89)
        if i < n:
            panel(
                "glazing",
                "display_glass",
                x + run / (2 * n),
                outer,
                base + 0.765,
                run / n - 0.065,
                0.024,
                0.89,
            )
    for sign in (-1, 1):
        x = sign * (width / 2 - 0.16)
        depth = outer - 0.39
        panel(
            "glazing",
            "display_glass",
            x,
            0.28 + depth / 2,
            base + 0.685,
            0.036,
            depth,
            1.05,
        )
        panel(
            "handrail", spec.metal, x, 0.28 + depth / 2, base + 1.245, 0.10, depth, 0.07
        )
    # Plant on one or two flanks, leaving the main elevation visible and
    # preserving a continuous clear strip on the building side.
    count = 2 if width >= 32 else 1
    bed = min(7.5, width * 0.165)
    for i in range(count):
        sign = -1 if (j + i + side // 2) % 2 else 1
        x = sign * width * (0.325 if i else 0.262)
        v = span - 0.915
        panel("planter", "limestone", x, v, base + 0.357, bed, 0.77, 0.394)
        panel("soil", "loam", x, v, base + 0.576, bed - 0.09, 0.69, 0.044)
        count = 3 if bed > 4 else 2
        for k in range(count):
            centre = x + (bed - 0.16) * ((k + 0.5) / count - 0.5)
            _plant(
                panel,
                centre,
                v,
                base + 0.598,
                min(bed / count * 0.84, 1.36),
                i + j + k,
                min(c.pitch - 0.66, 1.55 + ((i + j + k) % 3) * 0.35),
            )
    if span >= 3.1:
        # Open pergola over a seat, opposite the denser planting band.
        x = width * (0.046 if (j + side // 2) % 2 else -0.046)
        v = (span + 0.2) / 2
        w = min(9, width * 0.27)
        d = min(3.15, span - 1.12)
        high = min(3.05, c.pitch - 0.27)
        for sign in (-1, 1):
            for end in (-1, 1):
                panel(
                    "post",
                    spec.metal,
                    x + sign * (w / 2 - 0.15),
                    v + end * (d / 2 - 0.15),
                    base + (high + 0.16) / 2,
                    0.125,
                    0.125,
                    high - 0.16,
                )
            panel(
                "beam",
                spec.metal,
                x,
                v + sign * (d / 2 - 0.15),
                base + high + 0.055,
                w,
                0.14,
                0.11,
            )
        n = min(12 if compact else 18, round(w / 0.47))
        for k in range(n):
            panel(
                "fin",
                "oak",
                x + w * ((k + 0.5) / n - 0.5),
                v,
                base + high + 0.17,
                0.13,
                d,
                0.12,
            )
        panel("seat", "oak", x, v, base + 0.605, w * 0.69, 0.45, 0.09)
        for sign in (-1, 1):
            panel(
                "leg", spec.metal, x + sign * w * 0.29, v, base + 0.36, 0.15, 0.38, 0.4
            )


def _profile(style, strategy, width):
    """Storey-independent section of each supported lantern bay."""
    if strategy == "courtyard" or (style == "brick" and strategy != "pavilion"):
        return [0.51, 0.68, 0.84, 1.0] * (3 if width >= 16 else 2)
    if strategy == "pavilion":
        return [0.34, 0.34, 0.67, 0.67, 1.0, 1.0, 1.0, 0.67, 0.67, 0.34, 0.34]
    if strategy == "cascade":
        return [0.37, 0.37, 0.54, 0.54, 0.54, 0.76, 0.76, 0.76, 1.0, 1.0, 1.0]
    half = min(10, max(3, round(width / 3)))
    return [0.38 + 0.62 * sqrt(1 - (i / half) ** 2) for i in range(-half, half + 1)]


def _lantern(c, spec, sx, sy, cy, bottom, height):
    """Individually framed clerestories over a continuous open light well.
    The raised central roof has no backing slab across the court.
    """
    profile = _profile(c.landmark_facade, c.landmark_massing["strategy"], sx)
    ends = [bottom + r * (height - bottom) for r in profile]
    span = sx / len(ends)
    divisions = min(10, max(2, round(sy / 3.8)))
    for i, top in enumerate(ends):
        x = -sx / 2 + (i + 0.5) * span
        head = top - 0.19
        rise = head - bottom
        for sign in (-1, 1):
            y = cy + sign * (sy / 2 + 0.105)
            # The posts bear the rafters. Tall panes span the independent
            # stepped bays without intruding into the interior sightlines.
            c.box(
                "roofPost",
                spec.metal,
                x - span / 2 + 0.06,
                y,
                bottom + rise / 2,
                0.12,
                0.19,
                rise,
            )
            c.box(
                "glazing",
                "display_glass",
                x + 0.06,
                y,
                bottom + rise / 2,
                span - 0.12,
                0.028,
                rise,
            )
            c.box("coping", spec.metal, x, y, top - 0.095, span, 0.21, 0.19)
            c.box(
                "transomBar",
                spec.rim,
                x + 0.06,
                y + sign * 0.046,
                bottom + rise * 0.64,
                span - 0.12,
                0.064,
                0.074,
            )
        c.box("glazing", "display_glass", x, cy, head + 0.028, span, sy, 0.056)
        c.box("beam", spec.metal, x - span / 2 + 0.06, cy, top - 0.067, 0.12, sy, 0.134)
        for j in range(1, divisions):
            c.box(
                "transomBar",
                spec.rim,
                x + 0.06,
                cy + sy * (j / divisions - 0.5),
                head + 0.093,
                span - 0.12,
                0.074,
                0.074,
            )
        # Close the vertical riser between successive glass plates on its
        # higher side. Adjacent bays touch only along their outer planes.
        for sign in (-1, 1):
            other = i + sign
            low = bottom if not 0 <= other < len(ends) else ends[other] - 0.19
            if low >= head - 0.001:
                continue
            edge = x + sign * (span / 2 - 0.05)
            c.box(
                "glazing",
                "display_glass",
                edge,
                cy,
                (low + head) / 2,
                0.026,
                sy,
                head - low,
            )
            for j in range(1, divisions):
                c.box(
                    "roofPost",
                    spec.metal,
                    edge - sign * 0.048,
                    cy + sy * (j / divisions - 0.5),
                    (low + head) / 2,
                    0.07,
                    0.09,
                    head - low,
                )


def _roof_garden(c, spec, w, a, b, sx, top, height):
    gap = (w - sx) / 2
    width = min(9.6, gap * 0.65)
    length = (b - a) * 0.345
    for side in (-1, 1):
        x = side * (sx / 2 + gap / 2)
        for end in (-1, 1):
            y = (a + b) / 2 + (b - a) * 0.227 * end
            if side == end:
                # Timber pergolas provide shade on the flanks of the lantern.
                high = min(2.76 if side < 0 else 2.35, height - top - 0.30)
                c.box("slab", "oak", x, y, top + 0.065, width, length, 0.13)
                for sign in (-1, 1):
                    for k in (-1, 1):
                        c.box(
                            "post",
                            spec.metal,
                            x + sign * (width / 2 - 0.21),
                            y + k * (length / 2 - 0.25),
                            top + (high + 0.13) / 2,
                            0.14,
                            0.14,
                            high - 0.13,
                        )
                    c.box(
                        "beam",
                        spec.metal,
                        x + sign * (width / 2 - 0.21),
                        y,
                        top + high + 0.065,
                        0.16,
                        length,
                        0.13,
                    )
                n = min(22, max(4, round(length / 0.57)))
                for j in range(n):
                    c.box(
                        "fin",
                        "oak",
                        x,
                        y + length * ((j + 0.5) / n - 0.5),
                        top + high + 0.19,
                        width,
                        0.16,
                        0.12,
                    )
                c.box(
                    "seat",
                    "limestone",
                    x,
                    y,
                    top + 0.34,
                    width * 0.46,
                    length * 0.45,
                    0.42,
                )
            elif end < 0:
                c.box("planter", "stone", x, y, top + 0.22, width, length, 0.44)
                c.box(
                    "soil", "moss", x, y, top + 0.45, width - 0.22, length - 0.22, 0.02
                )
                rows = min(7, max(1, int(length / 2.65)))
                cols = max(1, int(width / 2.75))

                def plant(tool, color, px, py, z, w, d, h, taper=1):
                    c.box(tool, color, px, py, z, w, d, h, taper=taper)

                for r in range(rows):
                    for col in range(cols):
                        px = x + width * ((col + 0.5) / cols - 0.5)
                        py = y + length * ((r + 0.5) / rows - 0.5)
                        _plant(
                            plant,
                            px,
                            py,
                            top + 0.46,
                            min(width / cols, length / rows, 2.25) * 0.84,
                            r + col,
                            min(height - top - 0.50, 1.7 + ((2 * r + col) % 4) * 0.35),
                        )
            else:
                c.box("curb", "slate", x, y, top + 0.245, width, length, 0.49)
                n = min(18, max(5, round(length / 0.95)))
                for j in range(n):
                    c.box(
                        "fin",
                        spec.metal,
                        x,
                        y + length * ((j + 0.5) / n - 0.5),
                        top + 0.625,
                        width * 0.93,
                        length / n * 0.71,
                        0.27,
                    )


def crown(c, z, spec):
    """A smaller roof over the final plate. The court stays over the stair
    axis, even when setbacks displace the centre of the plate.
    """
    w, d, h = c.size
    mass = c.landmark_massing
    front, rear = mass["insetsM"][-1]
    a, b = front - d / 2, d / 2 - rear
    centre = (a + b) / 2
    cy = 0 if mass.get("courtM") else centre
    clear = min(cy - a, b - cy) * 2
    court_x, court_y = mass.get("courtM", (0, 0))
    raised = mass.get("extraRoofM", 0) >= 1.8
    sx = max(court_x + 0.32, min(w * (0.45 if raised else 0.37), 46 if raised else 32))
    sy = max(
        court_y + 0.32, min(clear * (0.56 if raised else 0.48), 38 if raised else 29)
    )
    require(sx + 2.0 < w and sy + 2.0 < clear, "天窗净区不足，请调整顶层退台或中庭")
    flat = c.p["roof"] == "flat"
    top = z + (0.135 if flat else 0.205)
    rise = min(h - top, 1.46)
    deck = c.p["roofColor"]
    if deck in ("tile", "clay", "brick", "red", "rust"):
        deck = "zinc" if c.landmark_facade in ("glass", "frame", "brick") else "stone"

    def frame(tool, color, left, right, south, north, x, y, mid, z0, z1):
        # Offset ring: outer limits are independent of the aperture centre.
        for low, high in ((south, mid - y / 2), (mid + y / 2, north)):
            c.box(
                tool,
                color,
                0,
                (low + high) / 2,
                (z0 + z1) / 2,
                right - left,
                high - low,
                z1 - z0,
            )
        for low, high in ((left, -x / 2), (x / 2, right)):
            c.box(
                tool,
                color,
                (low + high) / 2,
                mid,
                (z0 + z1) / 2,
                high - low,
                y,
                z1 - z0,
            )

    frame(
        "cornice",
        c.p["accent"],
        -w / 2 + 0.075,
        w / 2 - 0.075,
        a + 0.075,
        b - 0.075,
        sx,
        sy,
        cy,
        z,
        z + 0.055,
    )
    frame("cornice", deck, -w / 2, w / 2, a, b, sx, sy, cy, z + 0.055, top)
    frame(
        "parapet",
        spec.rim,
        -w / 2,
        w / 2,
        a,
        b,
        w - 0.72,
        b - a - 0.72,
        centre,
        top,
        top + rise * 0.50,
    )
    frame(
        "coping",
        spec.metal,
        -w / 2,
        w / 2,
        a,
        b,
        w - 0.72,
        b - a - 0.72,
        centre,
        top + rise * 0.50,
        top + rise * 0.60,
    )
    # Lantern. Separate the light well, inset glazing and raised shading grid.
    if raised:
        frame(
            "curb",
            "slate",
            -sx / 2 - 0.25,
            sx / 2 + 0.25,
            cy - sy / 2 - 0.25,
            cy + sy / 2 + 0.25,
            sx,
            sy,
            cy,
            top,
            top + 0.23,
        )
        _lantern(c, spec, sx, sy, cy, top + 0.23, h)
        _roof_garden(c, spec, w, a, b, sx, top, h)
        return True
    frame(
        "curb",
        "slate",
        -sx / 2 - 0.25,
        sx / 2 + 0.25,
        cy - sy / 2 - 0.25,
        cy + sy / 2 + 0.25,
        sx,
        sy,
        cy,
        top,
        top + rise * 0.49,
    )
    frame(
        "transom",
        "glass",
        -sx / 2 - 0.17,
        sx / 2 + 0.17,
        cy - sy / 2 - 0.17,
        cy + sy / 2 + 0.17,
        sx,
        sy,
        cy,
        top + rise * 0.49,
        top + rise * 0.84,
    )
    frame(
        "coping",
        spec.metal,
        -sx / 2 - 0.24,
        sx / 2 + 0.24,
        cy - sy / 2 - 0.24,
        cy + sy / 2 + 0.24,
        sx,
        sy,
        cy,
        top + rise * 0.84,
        h,
    )
    c.box("glazing", "display_glass", 0, cy, top + rise * 0.65, sx, sy, rise * 0.16)
    nx = min(20, max(3, round(sx / 1.64)))
    ny = min(16, max(3, round(sy / 2.3)))
    for i in range(1, nx):
        c.box(
            "roofPost",
            spec.metal,
            sx * (i / nx - 0.5),
            cy,
            top + rise * 0.94,
            0.13 if i % 3 == 0 else 0.074,
            sy,
            rise * 0.12,
        )
    for i in range(1, ny):
        c.box(
            "transomBar",
            "slate",
            0,
            cy + sy * (i / ny - 0.5),
            top + rise * 0.805,
            sx,
            0.097,
            rise * 0.15,
        )
    # Alternating green strips and screened services on opposite flanks.
    gap = (w - sx) / 2
    wide = min(5.8, gap * 0.55)
    run = (b - a) * 0.32
    for side in (-1, 1):
        x = side * (sx / 2 + gap / 2)
        for end in (-1, 1):
            y = centre + (b - a) * 0.218 * end
            garden = end * side > 0 or mass["strategy"] == "cascade" and end < 0
            c.box(
                "planter" if garden else "curb",
                "limestone" if garden else "slate",
                x,
                y,
                top + rise * 0.18,
                wide,
                run,
                rise * 0.36,
            )
            n = min(12, max(4, round(run / (2.4 if garden else 1.1))))
            for k in range(n):
                ht = rise * ((0.32, 0.51, 0.42)[k % 3] if garden else 0.38)
                c.box(
                    "foliage" if garden else "fin",
                    ("olive", "moss", "leaf")[k % 3] if garden else spec.metal,
                    x,
                    y + run * ((k + 0.5) / n - 0.5),
                    top + rise * 0.36 + ht / 2,
                    wide * 0.91,
                    run / n * (0.94 if garden else 0.69),
                    ht,
                )
    return True
