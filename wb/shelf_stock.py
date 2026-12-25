"""ShelfStock-1. Static samples in an existing bay. +X along shelf, -Y front, +Z up, m."""

from .common import fields, number, require
from .parametric.kit import COLORS

VERSION = "ShelfStock-1"
GROUP = "ShelfStock-2"
MAX_UNITS = 64


def limits(size):
    w, d, h = size
    return (
        [min(8, int(1.70 / (w + 0.04))), min(8, int(0.37 / h))] if d <= 0.45 else [0, 0]
    )


LAYOUT = "ShelfLayout-1"


def ranges(row):
    width, depth, _ = row["sizeM"]
    n = row["across"]
    max_gap = (1.66 - width * n) / (n - 1) if n > 1 else 0
    return dict(
        gapM=[0.04 if n > 1 else 0, round(max_gap, 6)],
        insetM=[0, round(0.45 - depth, 6)],
        offset=[-1, 1],
    )


def cells(rows):
    require(isinstance(rows, list) and 1 <= len(rows) <= 4, "每柜指定一至四个层位")
    used = set()
    result = []
    for row in rows:
        custom = isinstance(row, dict) and "layout" in row
        fields(
            row,
            "shelf source sizeM material across layers offset"
            + (" layout" if custom else ""),
        )
        k, source, size, mat, n, m, offset = (
            row[t] for t in "shelf source sizeM material across layers offset".split()
        )
        require(
            type(k) is int
            and 1 <= k <= 4
            and k not in used
            and isinstance(source, str)
            and source.startswith("level1/")
            and len(source) <= 180
            and isinstance(size, list)
            and len(size) == 3
            and all(number(v, 0.006, 1.66) for v in size)
            and isinstance(mat, str)
            and mat in COLORS
            and number(offset, -1, 1),
            "层位重复或来源、尺度、材料、横向靠位无效",
        )
        used.add(k)
        a, b = limits(size)
        require(
            type(n) is int and type(m) is int and 1 <= n <= a and 1 <= m <= b,
            f"第{k}层最多横排{a}列、每列{b}件",
        )
        w, d, h = size
        gap, inset = 0.04, 0
        if custom:
            layout = row["layout"]
            fields(layout, "version gapM insetM")
            gap, inset = layout["gapM"], layout["insetM"]
            bounds = ranges(row)
            require(
                layout["version"] == LAYOUT
                and number(gap, *bounds["gapM"])
                and number(inset, *bounds["insetM"]),
                "层间排布超出层板净空",
            )
        span = 1.66 - n * w - (n - 1) * gap
        for i in range(n):
            x = (i - (n - 1) / 2) * (w + gap) + offset * span / 2
            if not custom:
                # Preserve original coordinates bit-for-bit on WIR reopen.
                x = (i - (n - 1) / 2) * (w + 0.04) + offset * (
                    1.70 - n * (w + 0.04)
                ) / 2
            for j in range(m):
                result.append(
                    (
                        mat,
                        x,
                        -0.26 + d / 2 + inset,
                        0.15 + (k - 1) * 0.46 + j * h,
                        w,
                        d,
                        h,
                    )
                )
    require(len(result) <= MAX_UNITS, "每柜总件数超过64")
    return result


def furnish(c, recipe, col, block):
    fields(recipe, "version rows")
    require(recipe["version"] in (VERSION, GROUP), "层架版本无效")
    c.index.nodes[c.index.unit]["name"] = "开放层架"
    for k in range(5):
        block("shelf", col, 0, -0.04, 0.08 + 0.46 * k, 1.7, 0.48, 0.07)
    for params in cells(recipe["rows"]):
        if recipe["version"] == VERSION:
            block("stockUnit", *params)


def rack(c, room, z):
    """Build the E-selected free-standing support inside a measured wall site."""
    from .assembly_faces import turn
    from .common import vector

    site = room["exchangeSite"]
    fields(site, "centerM wall limitM")
    wall = site["wall"]
    require(
        wall in ("north", "south", "east", "west")
        and vector(site["centerM"], 2)
        and vector(site["limitM"], 3)
        and all(v >= n for v, n in zip(site["limitM"], (1.84, 0.56, 1.95))),
        "交接架空地不足",
    )
    x, y = site["centerM"]
    a, b, u, v = room["boundsM"]

    def block(kind, mat, dx, dy, bottom, w, d, h):
        i, j = turn(wall, dx, dy)
        if wall in ("east", "west"):
            w, d = d, w
        require(
            a <= x + i - w / 2
            and x + i + w / 2 <= u
            and b <= y + j - d / 2
            and y + j + d / 2 <= v,
            "交接架越界",
        )
        c.box(kind, mat, x + i, y + j, z + bottom + h / 2, w, d, h)

    c.index.item("exchangeRack")
    c.counts["furnitureGroups"] += 1
    col = room["color"]
    for s in (-1, 1):
        block("case", col, s * 0.885, -0.04, 0, 0.07, 0.48, 1.95)
    block("case", col, 0, 0.24, 0, 1.84, 0.08, 1.95)
    require(c.index.unit in room["shelfStock"], "交接架缺少分层内容")
    furnish(c, room["shelfStock"][c.index.unit], col, block)
