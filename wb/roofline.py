"""Roofline-1. A continuous coping or a ventilated roof lantern, local ENU m."""

CAPS = {
    "parapet": 0.98,
    "monitor": 1.48,
    "lowHip": 1.16,
    "gable": 1.36,
    "crossGable": 1.36,
}


def ring(c, tool, color, w, d, sx, sy, bottom, thickness):
    """Leave an open central rectangle sx by sy. The four solids meet at edges."""
    for side in (-1, 1):
        c.box(
            tool,
            color,
            0,
            side * (d + sy) / 4,
            bottom + thickness / 2,
            w,
            (d - sy) / 2,
            thickness,
        )
        c.box(
            tool,
            color,
            side * (w + sx) / 4,
            0,
            bottom + thickness / 2,
            (w - sx) / 2,
            sy,
            thickness,
        )


def parapet(c, z):
    w, d, _ = c.size
    ring(
        c,
        "parapet",
        c.p["wall"],
        w - 0.46,
        d - 0.46,
        w - 0.86,
        d - 0.86,
        z + 0.28,
        0.38,
    )
    ring(
        c,
        "coping",
        c.p["accent"],
        w - 0.36,
        d - 0.36,
        w - 0.96,
        d - 0.96,
        z + 0.66,
        0.09,
    )
    # Raised centre over the principal axis, inside the allocated height.
    c.box("parapet", c.p["wall"], 0, 0.33 - d / 2, z + 0.82, w * 0.44, 0.2, 0.14)
    c.box(
        "coping", c.p["accent"], 0, 0.33 - d / 2, z + 0.935, w * 0.44 + 0.12, 0.29, 0.09
    )


def monitor_clearance(c, ceiling, extent_x, extent_y):
    """Extra headroom under the actual roof opening, not the outer curb."""
    if (
        c.p["roof"] == "monitor"
        and abs(ceiling - c.pitch * c.p["levels"]) < 1e-5
        and extent_x < c.size[0] * 0.19
        and extent_y < c.size[1] * 0.29
    ):
        return 1.08
    return 0


def suspension(c, ceiling, x, y, half_w, half_d):
    """Measure a vertical hanger against the roof in final building coordinates."""
    if not (
        getattr(c, "wings", None)
        or (getattr(c, "public_profile", None) or {}).get("roof")
    ):
        return monitor_clearance(c, ceiling, abs(x) + half_w, abs(y) + half_d)
    if abs(ceiling - c.pitch * c.p["levels"]) > 1e-5:
        return 0
    # The bar has moved north after generating the front wings. At this point
    # all supports are in building space, including ledges over the openings.
    base = min(
        (
            row[5] - row[8] / 2
            for row in c.cells
            if row[0] == "roof"
            and abs(x - row[3]) < row[6] / 2 + half_w - 1e-6
            and abs(y - row[4]) < row[7] / 2 + half_d - 1e-6
            and row[5] - row[8] / 2 >= ceiling - 2e-6
        ),
        default=ceiling,
    )
    return max(0, base - ceiling)


def monitor(c, z):
    w, d, _ = c.size
    trim, roof = c.p["accent"], c.p["roofColor"]
    sx, sy = w * 0.38, d * 0.58
    ring(c, "cornice", trim, w - 0.18, d - 0.18, sx, sy, z, 0.12)
    ring(c, "cornice", roof, w, d, sx, sy, z + 0.12, 0.16)
    ring(c, "curb", trim, sx + 0.3, sy + 0.3, sx, sy, z + 0.28, 0.18)
    for across, length, depth in ((True, sx, sy), (False, sy, sx)):
        n = min(18, max(2, round(length / 1.25)))
        for side in (-1, 1):

            def point(u, v, *, across=across):
                return (u, v, z + 0.77) if across else (v, u, z + 0.77)

            for i in range(n + 1):
                u = (length + 0.136) * (i / n - 0.5)
                if across or 0 < i < n:
                    c.box(
                        "roofPost",
                        trim,
                        *point(u, side * (depth / 2 + 0.068)),
                        0.088,
                        0.088,
                        0.62,
                    )
                if i < n:
                    mid = u + (length + 0.136) / (2 * n)
                    c.rays.append(
                        [
                            "clerestory",
                            point(mid, side * (depth / 2 + 0.23)),
                            point(mid, side * (depth / 2 - 0.08)),
                        ]
                    )
                    c.counts["clerestory"] += 1
    c.box("roofCap", trim, 0, 0, z + 1.14, sx + 0.62, sy + 0.62, 0.12)
    c.box("roofCap", roof, 0, 0, z + 1.34, sx + 0.6, sy + 0.6, 0.28, 0.013, 0.79)
