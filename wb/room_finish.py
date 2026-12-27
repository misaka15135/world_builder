"""RoomFinish-2. Built ceiling, wall panels and floor inlays in local metres.

Fit against the actual kit geometry. Never reserve a circulation rectangle or
move furniture to make an optional finishing detail fit.
"""

import math

import numpy as np


def furnish(c, room, floor, start):
    version = room.get("finishVersion")
    if version not in ("RoomFinish-1", "RoomFinish-2") or "entrySlots" in room:
        return
    left, front, right, back = room["boundsM"]
    w, d = right - left, back - front
    if min(w, d) < 2.35 or len(c.cells) > c.cell_limit - 340:
        return
    x = (left + right) / 2
    top = floor + c.pitch - 0.16
    kits = {room["fixture"], *room.get("suite", ())}
    historic = room.get("technology") == "traditional"
    practical = bool(
        kits & {"workbench", "lab", "storageRack", "locker", "examBed", "kitchen"}
    )
    soft = bool(kits & {"bed", "lounge", "dining", "pair", "reading", "boothDining"})
    trim, accent, lamp = (
        ("walnut", "brass", "opal")
        if soft or historic
        else ("ink", "bronze", "work_light")
    )
    warm = "oak" if historic or soft else "zinc"
    saved = c.index.unit
    c.index.unit = None
    # Boxes already emitted include the current room's ceiling suspension,
    # machinery, partitions and high storage. The new bands occupy mutually
    # disjoint envelopes.
    bounds = np.asarray([row[3:9] for row in c.cells[start:]], dtype=float).reshape(
        -1, 6
    )
    lo = bounds[:, :3] - bounds[:, 3:] * 0.5
    hi = bounds[:, :3] + bounds[:, 3:] * 0.5

    def fits(center, extent):
        half = np.asarray(extent) * 0.5 + 0.005
        return not np.any(np.all((hi > center - half) & (lo < center + half), axis=1))

    def add(tag, mat, p, size):
        c.box(tag, mat, *p, *size, 0)

    if c.pitch >= 2.89:
        # Timber ribs for warm rooms, narrow light trays over work areas.
        span = w - 0.48
        n = max(2, min(7, math.ceil(d / 2.7)))
        drop = min(0.30, max(0.098, (c.pitch - 2.66) * 0.115))
        for j in range(n):
            v = front + 0.22 + (j + 0.5) * (d - 0.44) / n
            if not fits((x, v, top - drop / 2), (span, 0.245, drop + 0.09)):
                continue
            add("joist", trim, (x, v, top - drop / 2), (span, 0.16, drop))
            if practical and not historic:
                add(
                    "guideLamp",
                    lamp,
                    (x, v, top - drop - 0.018),
                    (span * 0.79, 0.074, 0.036),
                )
            else:
                add(
                    "guideLine",
                    warm,
                    (x, v, top - drop - 0.018),
                    (span - 0.02, 0.105, 0.036),
                )
                for s in (-1, 1):
                    add(
                        "guideTray",
                        accent,
                        (x + s * (span / 2 - 0.24), v, top - drop - 0.048),
                        (0.154, 0.112, 0.023),
                    )
    # A narrow runner or an inset wayfinding line crossing the entrance.
    door = back - 0.32 if room.get("northDoor") else front + 0.32
    span = min(w - 0.68, 2.38 if soft else 1.78)
    if fits((x, door, floor + 0.012), (span + 0.04, 0.31, 0.025)):
        add("guideLine", accent, (x, door, floor + 0.003), (span, 0.044, 0.006))
        for s in (-1, 1):
            add(
                "guideLine",
                trim,
                (x, door + s * 0.07, floor + 0.003),
                (span, 0.023, 0.006),
            )

    if (
        version == "RoomFinish-2"
        and not room.get("omitAutoRug")
        and kits & {"bed", "reading", "lounge", "pair"}
        and not kits & {"washroom", "examBed", "workbench", "lab", "kitchen"}
        and w * d >= 19
    ):
        # Keep an open floor island in scale with a seating or sleeping area.
        # Test the whole footprint up to shin height, including the trim.
        for shift, scale in ((0, 1), (-0.13, 0.75), (0.13, 0.75)):
            u = x + shift * w
            v = 0.5 * (front + back)
            a = min(3.42, w * 0.55) * scale
            b = min(4.4, d * 0.52) * scale
            if min(a, b) < 1.38 or not fits(
                (u, v, floor + 0.24), (a + 0.08, b + 0.08, 0.46)
            ):
                continue
            field, border = ("wine", "honey") if historic else ("teal", "cream")
            add("carpet", field, (u, v, floor + 0.007), (a, b, 0.014))
            for inset, width, color in (
                (0.065, 0.037, border),
                (0.15, 0.025, "bronze"),
            ):
                dx, dy = a / 2 - inset, b / 2 - inset
                for s in (-1, 1):
                    add(
                        "routeInlay",
                        color,
                        (u + s * dx, v, floor + 0.016),
                        (width, 2 * dy + width, 0.004),
                    )
                    add(
                        "routeInlay",
                        color,
                        (u, v + s * dy, floor + 0.016),
                        (2 * dx - width, width, 0.004),
                    )
            break

    # Hang relief panels only on real interior partitions with empty space
    # in front of them. External walls remain available for windows.
    for edge, sign in ((left, 1), (right, -1)):
        if abs(edge) >= c.size[0] / 2 - 0.22 or (
            edge == right and room.get("sharedAisle")
        ):
            continue
        if not any(
            v[1] == "partition"
            and abs(v[3] - edge) < 0.001
            and v[7] >= d - 0.01
            and v[8] > 2.12
            for v in c.cells[start:]
        ):
            continue
        n = max(1, min(3, math.floor((d - 0.7) / 3.0)))
        step = (d - 0.8) / n
        for j in range(n):
            v = front + 0.4 + step * (j + 0.5)
            if version == "RoomFinish-2" and n > 1 and j % 2 == (sign < 0):
                continue
            horizontal = min(step - 0.34, 1.96 if practical else 1.36)
            if horizontal < 0.78:
                continue
            height = min(0.96, horizontal * 0.68)
            h = floor + 1.53
            if not fits(
                (edge + sign * 0.186, v, h), (0.244, horizontal + 0.08, height + 0.12)
            ):
                continue

            def relief(
                tag, mat, offset, depth, a, b, sx, sy, *, edge=edge, sign=sign, v=v, h=h
            ):
                add(tag, mat, (edge + sign * offset, v + a, h + b), (depth, sx, sy))

            relief("displayFrame", trim, 0.071, 0.042, 0, 0, horizontal, height)
            ground = "teal" if practical else "cream"
            relief(
                "displayGround",
                ground,
                0.101,
                0.018,
                0,
                0,
                horizontal - 0.1,
                height - 0.1,
            )
            if version == "RoomFinish-2" and not practical and sign < 0:
                # A waterfront silhouette in three planes of colour on the
                # wall opposite the geometric print.
                for material, z, span in (
                    ("teal", -0.26, 0.21),
                    ("olive", -0.105, 0.1),
                    ("honey", 0.085, 0.28),
                    ("ochre", 0.29, 0.13),
                ):
                    relief(
                        "displayInlay",
                        material,
                        0.115,
                        0.01,
                        0,
                        z * height,
                        horizontal - 0.24,
                        span * height,
                    )
                for y, span in ((-0.29, 0.22), (-0.19, 0.34), (0.28, 0.17)):
                    relief(
                        "displayInlay",
                        "walnut",
                        0.124,
                        0.008,
                        y * horizontal,
                        (span / 2 - 0.18) * height,
                        horizontal * 0.08,
                        span * height,
                    )
                continue
            # Abstract landscape inlay, or a pinboard with overlapping rows
            # avoided by giving each card a separate column.
            colors = (
                ("paper", "honey", "paper", "cream")
                if practical
                else ("olive", "bronze", "teal", "ochre", "pine")
            )
            pitch = (horizontal - 0.22) / len(colors)
            for col, color in enumerate(colors):
                xx = (col - (len(colors) - 1) / 2) * pitch
                size = height * (0.29 + 0.14 * ((j + 2 * col) % 3))
                zz = (
                    height * 0.045 * (1 - col % 3)
                    if practical
                    else size / 2 - height * 0.303
                )
                relief("displayInlay", color, 0.115, 0.01, xx, zz, pitch * 0.78, size)
                if practical:
                    relief(
                        "indexMark",
                        trim,
                        0.123,
                        0.006,
                        xx,
                        zz + size * 0.31,
                        pitch * 0.57,
                        0.026,
                    )
    c.index.unit = saved
