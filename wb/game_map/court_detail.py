"""CourtKit-1. Outdoor furniture and sheltered perimeter walks in RH ENU metres."""

import math

import numpy as np

from wb.parametric.kit import Mesh, X

from .network import xyz


def _bays(span):
    width = span - 0.4
    count = max(2, round(width / 3.4))
    return width, count, width / count


def gallery(span, style):
    """An open arcade with a 2.4 m walking strip. Local X follows the wing."""
    m = Mesh()
    width, count, step = _bays(span)
    roof = "clay" if style == "cloister" else "patina"
    for sign in [-1, 1]:
        y = sign * 1.39
        for i in range(count + 1):
            x = i * step - width / 2
            m.turn(
                "limestone",
                (x, y, 0),
                [
                    (0.32, 0),
                    (0.32, 0.18),
                    (0.21, 0.33),
                    (0.155, 2.56),
                    (0.29, 2.74),
                    (0.29, 2.94),
                ],
                n=8,
            )
            if i:
                m.arc("stone", (x - step / 2, y, 2.82), step / 2, 0.26, 0.36, n=12)
        m.box("limestone", (0, y, 2.85 + step * 0.5), (width + 0.4, 0.48, 0.34))
    h = 3 + step * 0.5
    m.box("walnut", (0, 0, h), (width + 0.4, 3.45, 0.27))
    m.profile(
        roof, [(-1.83, h + 0.1), (1.83, h + 0.1), (0, h + 1.25)], 0, width + 0.6, axis=X
    )
    return m


def standard():
    m = Mesh()
    m.turn(
        "stone",
        (0, 0, 0),
        [
            (0.65, 0),
            (0.65, 0.24),
            (0.45, 0.34),
            (0.39, 1.16),
            (0.46, 1.3),
            (0.46, 1.43),
        ],
        n=8,
    )
    m.rod("walnut", (0, 0, 1.4), (0, 0, 7.78), 0.085, top=0.061)
    m.ball("brass", (0, 0, 7.82), (0.14, 0.14, 0.24), n=8)
    m.rod("brass", (-0.97, 0, 7.34), (0.97, 0, 7.34), 0.052, n=8)
    for s in [-1, 1]:
        m.beam("brass", (s * 0.79, 0, 7.32), (0, 0, 7.72), 0.045)
    m.profile(
        "wine",
        [(-0.8, 4.34), (0, 3.5), (0.8, 4.34), (0.8, 7.34), (-0.8, 7.34)],
        -0.122,
        0.05,
    )
    for sign in [-1, 1]:
        m.box("brass", (sign * 0.685, -0.157, 5.88), (0.043, 0.023, 2.89))
    m.box("brass", (0, -0.16, 5.69), (0.54, 0.046, 0.54), r=math.pi / 4)
    return m


def bed():
    m = Mesh()
    m.box("limestone", (0, 0, 0.24), (2.2, 5, 0.48))
    m.box("slate", (0, 0, 0.49), (2.32, 5.09, 0.15))
    m.box("loam", (0, 0, 0.575), (2.05, 4.82, 0.048))
    m.box("turf", (0, 0, 0.74), (1.85, 4.64, 0.4))
    for i in (-1, 1):
        m.turn(
            "turf",
            (0, i * 1.42, 0.87),
            [(0.41, 0), (0.76, 0.58), (0.66, 1.5), (0.09, 3.55)],
            n=9,
        )
    return m


def furnish(f, role):
    """Use the actual free strips inside this reserved site, outside the axis."""
    from .fabric import footprint

    style = f.zones[role]["precinct"]["style"]
    parts = [f.units[i] for i in f.court["parts"]]
    strips = [part for part in parts if part["type"] == "precinctWing"]
    x = f.centres[role][0]
    tags = {}

    def put(k, mesh, name, u, v, z, yaw):
        if k not in tags:
            model = mesh()
            vertices = np.vstack(
                [p for group in model.blocks.values() for p, _, _ in group]
            )
            size = np.ptp(vertices, axis=0).tolist()
            tag = "precinctDetail_" + str(len(tags))
            f.data.define(tag, model)
            tags[k] = tag, size
        tag, size = tags[k]
        box = footprint(u, v, *size[:2], yaw, 0.08)
        a, b, c, d = box
        if a < x + 2.8 and c > x - 2.8:
            return
        if any(
            a < h and c > l and b < t and d > s
            for l, s, h, t in [p["bounds"] for p in parts]
        ):
            return
        ident = f.data.put(
            tag,
            xyz(u, v, z),
            f.parent[role],
            yaw=yaw,
            name=name,
            kind="item_precinctDetail",
        )
        f.units[ident] = dict(
            type="precinctDetail", region=role, bounds=box, size=size, center=[u, v, z]
        )
        if isinstance(k, tuple) and k[0] == "gallery":
            # The columns run north-south after the quarter turn. Mask the
            # actual bases so the path can extend under the vaulted passage.
            span, count, step = _bays(k[1])
            f.units[ident]["footings"] = [
                footprint(u + sign * 1.39, v + i * step - span / 2, 0.64, 0.64, 0)
                for sign in (-1, 1)
                for i in range(count + 1)
            ]
        parts.append(f.units[ident])

    for wing in strips:
        u, v, z = wing["center"]
        sign = 1 if u > x else -1
        width, depth, _ = wing["size"]
        edge = u - sign * depth / 2
        if style in ("cloister", "palace"):
            put(
                ("gallery", width),
                lambda span=width: gallery(span, style),
                "庭院柱廊",
                edge - sign * 2.13,
                v,
                z,
                math.pi / 2,
            )
        if style == "fortified":
            for j in (-1, 1):
                put(
                    "standard",
                    standard,
                    "庭院旗帜",
                    edge - sign * 3.4,
                    v + j * width * 0.34,
                    z,
                    0,
                )
        else:
            for j in (-1, 1):
                put(
                    "bed",
                    bed,
                    "庭院树池",
                    edge - sign * (6.8 if style != "campus" else 4.2),
                    v + j * width * 0.292,
                    z,
                    0,
                )
