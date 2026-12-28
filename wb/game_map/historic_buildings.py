"""MapBuildings-1. Timber and masonry street facades, local ENU metres.

Street at -Y, eaves and awnings within the parcel. The solid main storeys,
thresholds and unobstructed doorways are measured by MapChambers-1.
"""

from .building_parts import ACCENTS, box, canopy, roof, row

_FLOORS = {
    "guildHouse": (2, 3, 2),
    "guildShop": (2, 2, 3),
    "guildHall": (1, 2, 1),
    "croft": (1, 1, 1),
    "eaveHouse": (1, 2, 2),
    "terraceHouse": (1, 3, 2),
}


def _door(m, x, front, w, h, timber):
    box(m, timber, x, front - 0.06, 0.16, w + 0.27, 0.16, h + 0.14)
    box(m, "oak", x, front - 0.16, 0.16, w, 0.08, h)
    box(m, "stone", x, front - 0.32, 0.16, w + 0.31, 0.49, 0.066)
    box(m, timber, x, front - 0.2, 0.16, 0.055, 0.045, h)
    for sign in (-1, 1):
        for dz in (0.48, h - 0.2):
            box(m, timber, x + sign * 0.35 * w, front - 0.21, dz, 0.3 * w, 0.05, 0.09)


def _window(m, x, face, bottom, width, h, timber, paint):
    box(m, timber, x, face - 0.064, bottom, width + 0.16, 0.16, h + 0.16)
    box(m, "glass", x, face - 0.155, bottom + 0.08, width, 0.048, h)
    box(m, "cream", x, face - 0.18, bottom + 0.08, 0.065, 0.045, h)
    box(m, "cream", x, face - 0.18, bottom + 0.08 + h * 0.62, width, 0.045, 0.064)
    box(m, timber, x, face - 0.105, bottom - 0.07, width + 0.38, 0.30, 0.12)
    if paint:
        for s in (-1, 1):
            box(
                m,
                paint,
                x + s * (width / 2 + 0.26),
                face - 0.054,
                bottom + 0.07,
                0.32,
                0.115,
                h,
            )


def _shaded_front(m, w, d, v, kind):
    from .historic_roofs import hip, terrace

    deep = kind == "eaveHouse"
    front, back = -d / 2 + 1.98, d / 2 - 1.04
    y = (front + back) / 2
    width, depth = w - (2.10 if deep else 0.89), back - front
    floors = _FLOORS[kind][v]
    timber = ("walnut", "bark", "mahogany")[v]
    accent = ACCENTS[kind][v]
    wall = ("ivory", "cream", "limestone")[v] if deep else accent
    paint = ("wine", "red", "burr")[v] if deep else ("teal", "burr", "pine")[v]
    box(m, "stone", 0, 0, 0, w, d, 0.16)
    box(m, "stone", 0, y, 0.16, width + 0.28, depth + 0.28, 0.41)
    bays = 5 if v == 1 else 3
    span = width / bays
    xs = list(row(bays, width))
    entry = bays // 2 if v != 2 else 0
    _door(m, xs[entry], front, 1.74, 2.39, timber)
    for j in range(floors):
        z = 0.16 + j * 3.64
        box(m, wall, 0, y, z, width, depth, 3.64)
        box(
            m,
            timber if deep else "stone",
            0,
            y,
            z + 3.42,
            width + 0.24,
            depth + 0.29,
            0.22,
        )
        for i, x in enumerate(xs):
            if i != entry or j:
                _window(m, x, front, z + 0.92, span * 0.58, 1.43, timber, None)
                for t in (-1, 1):
                    box(
                        m,
                        paint,
                        x + t * span * 0.15,
                        front - 0.18,
                        z + 0.98,
                        0.06,
                        0.08,
                        1.48,
                    )
                if not deep:
                    box(m, paint, x, front - 0.23, z + 2.54, span * 0.74, 0.62, 0.14)
            box(m, "glass", x, back + 0.05, z + 1.24, span * 0.45, 0.12, 1.13)
        for s in (-1, 1):
            for t in row(3 if deep else 2, depth * 0.88, y):
                box(m, timber, s * (width / 2 + 0.037), t, z + 1.06, 0.13, 1.07, 1.39)
                box(m, "glass", s * (width / 2 + 0.097), t, z + 1.17, 0.08, 0.87, 1.17)
        if deep:
            box(m, timber, 0, front - 0.86, z + 3.19, width + 0.74, 1.93, 0.17)
            box(m, accent, 0, front - 0.88, z + 3.36, width + 0.89, 2.01, 0.15)
            for i in range(bays + 1):
                x = i * span - width / 2
                box(m, paint, x, front - 1.24, z, 0.22, 0.22, 3.2)
                box(m, timber, x, front - 1.24, z + 2.97, 0.59, 0.67, 0.24)
                if j == 0:
                    box(m, "stone", x, front - 1.24, z, 0.45, 0.45, 0.28)
    top = 0.16 + 3.64 * floors
    if deep:
        hip(m, w, d, top, v, accent, timber)
    else:
        terrace(m, width, depth, y, top, v, wall, timber)


def front(m, w, d, v, *, kind):
    if kind in ("eaveHouse", "terraceHouse"):
        return _shaded_front(m, w, d, v, kind)
    # Reserve more pavement in front of a trader's canopy or a loading bay.
    shop, hall = kind == "guildShop", kind == "guildHall"
    setback = 1.94 if shop or hall else 0.94
    front, back = -d / 2 + setback, d / 2 - 0.56
    width, depth = w - 0.94, back - front
    y = (front + back) / 2
    floors = _FLOORS[kind][v]
    pitch = (4.45 if floors == 1 else 3.87) if hall else 3.57
    wall = ("ivory", "limestone", "ash")[v]
    cover = ACCENTS[kind][v]
    timber = ("walnut", "bark", "mahogany")[v]
    paint = ("teal", "wine", "pine")[v]
    box(m, "stone", 0, 0, 0, w, d, 0.16)
    box(m, "stone", 0, y, 0.16, width + 0.24, depth + 0.22, 0.43)
    bays = 3 if width < 10 or hall else 5
    xs = list(row(bays, width))
    entry = 1 if hall or v == 0 else (0 if v == 1 else 2)
    door = xs[entry]
    _door(m, door, front, 3.1 if hall else 1.52, 3.18 if hall else 2.36, timber)
    for j in range(floors):
        z = 0.16 + j * pitch
        box(m, "stone" if j == 0 and hall else wall, 0, y, z, width, depth, pitch)
        # Wrap the floor bands around the returns so end houses have depth.
        box(m, timber, 0, y, z + pitch - 0.2, width + 0.25, depth + 0.24, 0.2)
        for i in range(bays + 1):
            x = width * (i / bays - 0.5)
            box(m, timber, x, front - 0.045, z, 0.155, 0.14, pitch)
            if j > 0 and i in (0, bays):
                s = 1 if i == 0 else -1
                m.beam(
                    timber,
                    (x, front - 0.05, z + 0.96),
                    (x + s * width / bays, front - 0.05, z + 0.09),
                    0.13,
                    0.15,
                )
        for i, x in enumerate(xs):
            if i != entry or j:
                stall = (shop or hall) and j == 0
                _window(
                    m,
                    x,
                    front,
                    z + (1.26 if hall else 0.98),
                    width / bays * (0.73 if stall else 0.45),
                    1.57 if hall else 1.26,
                    timber,
                    None if stall else paint,
                )
            box(m, "glass", x, back + 0.04, z + 1.08, 0.96, 0.09, 1.12)
        for s in (-1, 1):
            for py in row(3 if hall else 2, depth * 0.92, y):
                box(m, "glass", s * (width / 2 + 0.032), py, z + 1.09, 0.09, 0.85, 1.14)
                box(m, timber, s * (width / 2 + 0.06), py, z + 0.95, 0.2, 1.1, 0.16)
    z = 0.16 + floors * pitch
    rise = min(5.15, width * (0.48, 0.41, 0.54)[v])
    roof(
        m,
        0,
        y,
        z,
        width + 0.48,
        depth,
        rise,
        wall,
        cover,
        timber,
        fold=0.59 if v == 2 else 0,
        ribs=3 if hall else 0,
    )
    _window(m, 0, front, z + 0.51, 1.03, 1.04, timber, paint)
    for s in (-1, 1):
        m.beam(
            timber,
            (s * width * 0.43, front - 0.05, z),
            (s * 0.69, front - 0.05, z + rise * 0.64),
            0.14,
            0.14,
        )
    # Chimney extends through the actual pitched roof. Vary both ridge side
    # and longitudinal position to break up long rows seen from overhead.
    u = width * (-0.19 if v == 1 else 0.21)
    t = y + depth * (0.2, -0.2, 0.32)[v]
    box(m, "stone", u, t, z - 0.06, 0.69, 0.78, rise + 0.59)
    box(m, timber, u, t, z + rise + 0.52, 0.82, 0.92, 0.16)
    if shop:
        awning = width * (2 / 3 if v else 0.9)
        offset = -door / 2 if v else 0
        canopy(m, offset, front, 3.17, awning, 1.52, (paint, "cream"), 9)
        for x in xs:
            if x != door:
                box(m, "oak", x, front - 0.44, 0.16, width / bays * 0.71, 0.87, 0.83)
                box(m, timber, x, front - 0.45, 0.98, width / bays * 0.79, 0.97, 0.09)
    elif hall:
        canopy(m, 0, front, 4.03 if floors == 1 else 3.69, 5.45, 1.52, (cover,), 1)
        for x in (-2.52, 2.52):
            box(
                m,
                timber,
                x,
                front - 1.43,
                0.16,
                0.21,
                0.22,
                3.49 if floors == 1 else 3.15,
            )
