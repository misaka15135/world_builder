"""Sales and work zones of TradeFloor-2 and 3. Open single-level halls, local metres."""

from .trade_floor import ceramic, vessel


def goods(c, x, y, z, kind, i, col):
    box = c.box
    tint = ("wine", "sage", "cobalt", "ochre", col)[i % 5]
    if kind == "wood":
        for dx in (-0.15, 0.15):
            for dy in (-0.14, 0.14):
                box("leg", "walnut", x + dx, y + dy, z + 0.136, 0.047, 0.045, 0.272)
        box("sampleBox", "maple", x, y, z + 0.302, 0.43, 0.40, 0.06, 0.016)
        box("inlay", tint, x, y, z + 0.34, 0.36, 0.33, 0.016)
    elif kind == "paper":
        box("sampleFrame", "walnut", x, y, z + 0.025, 0.50, 0.45, 0.05)
        box("samplePrint", "paper", x, y, z + 0.056, 0.46, 0.41, 0.012)
        for j in range(3):
            box(
                "pigment",
                (tint, "ochre", "ink")[j],
                x + 0.127 * (j - 1),
                y,
                z + 0.066,
                0.122,
                0.35 - 0.065 * j,
                0.008,
            )
    elif kind == "cloth":
        for j in range(3):
            box(
                "linen",
                (tint, "linen", col)[j],
                x,
                y,
                z + 0.044 + 0.088 * j,
                0.5 - 0.02 * j,
                0.37,
                0.088,
                0.02,
            )
        box("tag", "ivory", x - 0.07, y + 0.067, z + 0.271, 0.15, 0.07, 0.014)
    elif kind == "clay":
        vessel(ceramic(box, c.frontage["fitout"]), x, y, z, tint, 1.23)


def island(c, s, z, f, col):
    """Stage the hand-off between production, packing and shopfront sales."""
    box = c.box
    x = s * min(1.61, c.x - 3.06)
    length = min(4.1, 2 * c.y - 2.74)
    c.index.item("finishing")
    for sign in (-1, 1):
        box("leg", col, x, sign * (length / 2 - 0.1), z + 0.4, 0.84, 0.12, 0.80)
    box("shelf", "walnut", x, 0, z + 0.25, 0.81, length - 0.32, 0.08)
    box("counter", "maple", x, 0, z + 0.853, 1.07, length, 0.106, 0.016)
    for dx in (-0.487, 0.487):
        box("binding", "walnut", x + dx, 0, z + 0.911, 0.033, length - 0.06, 0.01)
    y = length / 2 - 0.43
    for j in range(3):
        box(
            "tray",
            ("walnut", "oak", col)[j],
            x,
            y - j * 0.52,
            z + 0.38,
            0.63,
            0.42,
            0.18,
        )
    for j in range(1 + int(length >= 2.56)):
        goods(c, x, -y + j * 0.61, z + 0.906, f["stock"], j, col)
    if f["finish"] == "packing":
        box("sheet", "paper", x, y, z + 0.917, 0.81, 0.71, 0.022)
        box("parcel", "ochre", x, y, z + 1.063, 0.57, 0.40, 0.27)
        box("tie", "walnut", x, y, z + 1.207, 0.062, 0.40, 0.018)
        box("tie", "walnut", x, y, z + 1.225, 0.57, 0.047, 0.018)
    else:
        box("displayStep", col, x, y, z + 1.018, 0.70, 0.59, 0.224)
        goods(c, x, y, z + 1.13, f["stock"], 3, col)


def sample_wall(c, s, z, stock, col):
    """Reversible stand on the opposite wall, between seating and supplies."""
    box = c.box
    c.index.item("sampleWall")
    x = -s * (c.x - 0.43)
    for hand in (-1, 1):
        box("leg", "walnut", x, 0.93 * hand, z + 1.04, 0.11, 0.09, 2.08)
    box("case", col, x, 0, z + 0.34, 0.53, 1.77, 0.68)
    box("panel", "linen", x - s * 0.052, 0, z + 1.39, 0.054, 1.77, 1.42)
    for h in (0.68, 1.37, 2.07):
        box("shelf", "oak", x + s * 0.25, 0, z + h + 0.032, 0.55, 1.77, 0.064)
    for j in range(3):
        for level in range(2):
            q = j + level * 3
            v = (j - 1) * 0.55
            goods(c, x + s * 0.266, v, z + 0.744 + 0.69 * level, stock, q, col)
        box(
            "handle",
            "brass",
            x + s * 0.284,
            (j - 1) * 0.55,
            z + 0.51,
            0.038,
            0.22,
            0.043,
        )


def frames(c, s, z, f, col):
    # No hanging furnishings below 2.25 m. A timber rail links the stations.
    if c.pitch < 3.12:
        return
    box = c.box
    for hand in (-1, 1):
        x = hand * (c.x - 0.88)
        c.index.item("taskRail")
        box("beam", "walnut", x, 0, c.pitch - 0.094, 0.18, 2 * c.y - 0.12, 0.188)
        count = len(f["steps"]) if hand == s else min(4, max(1, int(c.y * 0.83)))
        for i in range(count):
            y = (i - (count - 1) / 2) * min(2.9, (2 * c.y - 0.39) / count)
            bottom = max(2.25 + z, min(3.13, c.pitch - 0.76))
            length = c.pitch - 0.188 - bottom - 0.256
            box(
                "drop",
                "iron",
                x,
                y,
                bottom + 0.256 + 0.5 * length,
                0.027,
                0.027,
                length,
            )
            box("shade", col, x, y, bottom + 0.14, 0.50, 0.50, 0.232, 0.017, 0.36)
            box("diffuser", "ivory", x, y, bottom + 0.012, 0.43, 0.43, 0.024)


def dress(c, s, z, f, col):
    if f["finish"] != "none":
        island(c, s, z, f, col)
    if c.y >= 3.24:
        sample_wall(c, s, z, f["stock"], col)
    frames(c, s, z, f, col)
    for i, op in enumerate(f["steps"]):
        if op == "stitch":
            continue
        c.index.item("benchStock")
        x = s * (c.x - 0.63)
        y = (i - (len(f["steps"]) - 1) / 2) * min(
            2.9, (2 * c.y - 0.39) / len(f["steps"])
        )
        c.box("shelf", "oak", x, y, z + 0.266, 0.58, 1.735, 0.068)
        for j in range(3):
            c.box(
                "reserveStock",
                ("slate", col, "walnut")[j],
                x,
                y + (j - 1) * 0.53,
                z + 0.406,
                0.54,
                0.46,
                0.212,
            )
            c.box(
                "tag",
                "linen",
                x - s * 0.277,
                y + (j - 1) * 0.53,
                z + 0.429,
                0.014,
                0.17,
                0.073,
            )
