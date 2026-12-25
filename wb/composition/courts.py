"""StreetBlock-1 site construction. Meters, plot-local +Y toward the house."""

from math import ceil, cos, sin, tau

import numpy as np

from wb.parametric.kit import Mesh

from . import streetscape
from .landscape import strip


def levels(block):
    if grade := block.get("grade"):
        points = grade["pointsM"]
        for (a, h), (b, k) in zip(points, points[1:]):
            yield a, b, h, k
        return
    shelves = block["shelves"]
    end = 0
    z0 = shelves[0][2]
    for a, b, z in shelves:
        yield end, a, z0, z
        yield a, b, z, z
        end, z0 = b, z
    yield end, block["alongM"], z0, z0


def surfaces(block, surface):
    """Road and pavement meet on the same profile including the junction."""
    land, road = Mesh(), Mesh()
    h = block["street"]["widthM"] / 2
    v = block["centerM"]
    depth = block["acrossM"]
    rear = block["rearM"]
    deck = block["street"]["deck"]
    surface = surface if surface in ("grass", "sand", "stone", "paving") else "grass"
    for a, b, z0, z1 in levels(block):
        if b - a < 0.0001:
            continue

        def band(col, l, r, lane=False, a=a, b=b, z0=z0, z1=z1):
            if r - l < 0.001:
                return
            if lane:
                strip(land, "stone", a, b, l, r, z0 - 0.06, z1 - 0.06, -0.22)
                if (
                    block.get("path", {}).get("version") == streetscape.VERSION
                    and col in ("stone", "paving")
                    and block["alongM"] <= 100
                    and abs(r - l) <= 10
                ):
                    streetscape.pave(road, col, a, b, l, r, z0, z1)
                else:
                    strip(road, col, a, b, l, r, z0, z1, z0 - 0.06, z1 - 0.06)
            else:
                strip(land, col, a, b, l, r, z0, z1, -0.22)

        if not a and block["turn"]:
            band(deck, 0, depth, True)
            if "path" in block and deck != "road":
                continue
            # The through crossing follows the primary sidewalk.
            for direction in (-1, 1):
                for j in range(7):
                    road.box(
                        "ivory",
                        [0.65 + 0.94 * j, v + direction * (h + 1.22), z0 + 0.006],
                        [0.48, 1.7, 0.012],
                    )
            continue
        band(deck, v - h, v + h, True)
        for side in (-1, 1):
            for lo, hi, col in (
                (h, h + 0.21, "limestone"),
                (h + 0.21, block["walkM"] - 1.45, "stone"),
                (block["walkM"] - 1.45, block["walkM"], "paving"),
            ):
                band(col, *sorted((v + side * lo, v + side * hi)))
            edge = depth - rear if side > 0 else rear
            band(surface, *sorted((v + side * block["walkM"], edge)))
            if rear:
                band("slate", *sorted((edge, edge + side * rear)), True)
            if deck == "road":
                strip(
                    road,
                    "ivory",
                    a,
                    b,
                    v + side * (h - 0.27) - 0.034,
                    v + side * (h - 0.27) + 0.034,
                    z0 + 0.006,
                    z1 + 0.006,
                    z0,
                    z1,
                )
        if deck == "road" and h >= 2.8 and z0 == z1 and b - a >= 5:
            n = max(1, round((b - a) / 4))
            for i in range(n):
                road.box(
                    "ivory",
                    [a + (i + 0.5) * (b - a) / n, v, z0 + 0.005],
                    [0.5 * (b - a) / n, 0.09, 0.01],
                )
    if block.get("path", {}).get("driftM"):
        land, road = skew(land, block), skew(road, block)
    if block["axis"] == "y":
        for mesh in (land, road):
            for group in mesh.blocks.values():
                for vertices, _, normals in group:
                    vertices[:, [0, 1]] = np.c_[depth - vertices[:, 1], vertices[:, 0]]
                    normals[:, [0, 1]] = np.c_[-normals[:, 1], normals[:, 0]]
    return land, road


def skew(mesh, block):
    """Displace road and sidewalk together, leaving both service lanes fixed."""
    from .block import offset

    m = Mesh()
    for color, groups in mesh.blocks.items():
        for points, faces, _ in groups:
            moved = points.copy()
            for v in moved:
                if abs(v[1] - block["centerM"]) <= block["walkM"] + 1e-6:
                    v[1] += offset(block["path"], v[0])
            m.add(color, moved, faces)
    return m


def rear_yard(box, row, hand, y):
    """RearLane-1. Freestanding furnishings beside the central service strip."""
    use = row["yard"]
    col = row["color"]
    x = hand * 1.98
    if use == "loading":
        for side in (-1, 1):
            for v in (-1.28, 1.28):
                box("stone", side * 2.69, y + v, 0, 0.28, 0.28, 0.24)
                box("iron", side * 2.69, y + v, 0.24, 0.115, 0.115, 2.22)
            box(col, side * 2.69, y, 2.46, 0.17, 2.82, 0.16)
        for v in (-1.26, 0, 1.26):
            box("steel", 0, y + v, 2.46, 5.20, 0.105, 0.14)
        box("slate", 0, y, 2.62, 5.92, 3.04, 0.10)
        for i in range(-8, 9):
            box(col, i * 0.339, y, 2.72, 0.033, 3.04, 0.036)
        box("oak", x, y, 0, 0.68, 1.32, 0.14)
        for i in range(3):
            box("ochre", x, y - 0.41 + i * 0.41, 0.14, 0.58, 0.37, 0.38)
            box("linen", x, y - 0.41 + i * 0.41, 0.52, 0.08, 0.37, 0.012)
        for v in (-0.37, 0.37):
            for u in (-0.23, 0.23):
                box("iron", -x + u, y + v, 0, 0.11, 0.145, 0.16)
        box("steel", -x, y, 0.16, 0.68, 1.08, 0.10)
        for u in (-0.25, 0.25):
            box(col, -x + u, y - 0.47, 0.26, 0.05, 0.05, 0.68)
        box("iron", -x, y - 0.47, 0.94, 0.56, 0.06, 0.06)
    elif use == "drying":
        for v in (-1.12, 1.12):
            box("walnut", x, y + v, 0, 0.09, 0.09, 1.87)
        box("iron", x, y, 1.87, 0.036, 2.31, 0.036)
        for i, color in enumerate(("linen", col, "ivory")):
            at = y + (i - 1) * 0.64
            l = (0.8, 1.19, 0.94)[i]
            box(color, x, at, 1.87 - l, 0.026, 0.53, l)
            for edge in (-1, 1):
                box("oak", x, at + 0.19 * edge, 1.906, 0.055, 0.046, 0.064)
    else:
        for u in (-0.74, 0.74):
            for v in (-1.11, 1.11):
                box("oak", x + u, y + v, 0, 0.12, 0.12, 2.31)
            box("walnut", x + u, y, 2.31, 0.14, 2.65, 0.13)
        for i in range(9):
            box(col, x, y + (i - 4) * 0.31, 2.44, 1.84, 0.10, 0.115)
        box("paving", x, y, 0, 1.29, 1.84, 0.05)
        for v in (-0.57, 0.57):
            box("stone", x + hand * 0.34, y + v, 0.05, 0.38, 0.12, 0.37)
        box("oak", x + hand * 0.34, y, 0.42, 0.53, 1.62, 0.09)


def court(row):
    """The entrance axis and front path remain clear of walls and side wings."""
    m = Mesh()
    width, depth, height = row["sizeM"]
    half = width / 2 + 0.64
    back = row["setbackM"]
    col = row["color"]
    gate = row["gate"]
    hand = 1 if row["hand"] == "right" else -1

    def box(c, x, y, z, w, d, h):
        m.box(c, [x, y, z + h / 2], [w, d, h])

    def post(x, y):
        box("stone", x, y, 0, 0.27, 0.27, 0.2)
        box("cream", x, y, 0.2, 0.205, 0.205, 0.93)
        box(col, x, y, 1.13, 0.29, 0.29, 0.09)

    def fence(start, length, side, along):
        def bar(color, u, z, w, d, h):
            x, y = (side * half, start + u) if along else (side * (start + u), 0.19)
            box(color, x, y, z, d if along else w, w if along else d, h)

        bar("stone", length / 2, 0, length, 0.18, 0.19)
        if gate == "wall":
            bar("cream", length / 2, 0.19, length, 0.14, 0.5)
            bar(col, length / 2, 0.69, length, 0.22, 0.075)
        if gate == "picket":
            for z in (0.29, 0.66):
                bar("walnut", length / 2, z, length, 0.055, 0.067)
            n = ceil(length / 0.20)
            for j in range(n):
                x, y = (
                    (side * (half - 0.0625), start + (j + 0.5) * length / n)
                    if along
                    else (side * (start + (j + 0.5) * length / n), 0.1275)
                )
                box(
                    col,
                    x,
                    y,
                    0.19,
                    0.07 if along else 0.115,
                    0.115 if along else 0.07,
                    0.72,
                )
        if gate == "hedge":
            n = ceil(length / 0.64)
            for j in range(n):
                bar(
                    "pine" if j % 3 else "olive",
                    (j + 0.5) * length / n,
                    0.19,
                    length / n,
                    0.32,
                    0.66 + 0.045 * (j % 4),
                )

    if gate != "open":
        for s in (-1, 1):
            post(s * half, 0.19)
            post(s * 1.06, 0.19)
            fence(1.21, half - 1.36, s, False)
            fence(0.34, back + depth - 0.34, s, True)
    # Small paving joints avoid a continuous carpet running through the house.
    extension = row.get("apronM", 0)
    if extension:
        # Cover the shallow triangular gap to the slanted sidewalk at both edges.
        reach = extension * (1 + 0.82 / (width / 2 + 0.85))
        box("limestone", 0, -reach / 2, 0, 1.64, reach, 0.055)
    n = ceil(back / 0.64)
    for i in range(n):
        box(
            "paving" if i % 3 else "limestone",
            0,
            back * (i + 0.5) / n,
            0,
            1.64,
            back / n - 0.016,
            0.055,
        )
    if gate != "open":
        # A raised planter sits entirely on the side opposite the porch.
        x = -hand * (half - 0.87)
        y = back * 0.42
        box("clay", x, y, 0, 0.88, 1.16, 0.29)
        box("walnut", x, y, 0.29, 0.77, 1.07, 0.065)
        for i in (-1, 0, 1):
            m.ball(
                ("leaf", "olive", "pine")[i + 1],
                [x + 0.09 * i, y + i * 0.31, 0.61],
                [0.34, 0.28, 0.31 + 0.04 * i],
                n=8,
                flat=True,
            )
    top = min(2.75, height - 0.3)
    wing = row["wing"]
    if wing == "porch":
        w = min(4.8, width - 1.0)
        d = min(2.0, back - 0.85)
        for s in (-1, 1):
            x = hand * 0.28 + s * (w / 2 - 0.22)
            for y in (back - d + 0.23, back - 0.52):
                box("stone", x, y, 0, 0.27, 0.27, 0.29)
                box(col, x, y, 0.29, 0.16, 0.16, top - 0.29)
        box("walnut", hand * 0.28, back - d / 2 - 0.14, top, w, d - 0.23, 0.14)
        box(
            "tile" if col in ("oak", "walnut", "cream") else col,
            hand * 0.28,
            back - d / 2 - 0.14,
            top + 0.14,
            w + 0.15,
            d - 0.15,
            0.11,
        )
    if wing in ("pergola", "bay"):
        x = hand * (half / 2 + 0.36)
        w = half - 1.65
        d = back - 1.05
        mid = back - 0.25 - d / 2
        if wing == "pergola":
            for s in (-1, 1):
                u = x + s * (w / 2 - 0.14)
                for t in (-1, 1):
                    box(col, u, mid + t * (d / 2 - 0.18), 0, 0.14, 0.14, top)
                box("walnut", u, mid, top, 0.17, d, 0.12)
            n = ceil(d / 0.38)
            for j in range(n):
                box(col, x, mid + d * ((j + 0.5) / n - 0.5), top + 0.12, w, 0.14, 0.14)
            box("stone", x, mid, 0, w - 0.54, d - 0.61, 0.18)
        else:
            box("stone", x, mid, 0, w, d, 0.32)
            box("cream", x, mid, 0.32, w - 0.13, d - 0.13, top - 0.32)
            box(col, x, mid, top, w + 0.15, d + 0.15, 0.12)
            box("slate", x, mid, top + 0.12, w + 0.05, d + 0.05, 0.11)
            box("walnut", x, mid - d / 2 + 0.04, 0.75, w * 0.68, 0.05, 1.35)
            for s in (-1, 1):
                box(
                    "midglass",
                    x + s * w * 0.15,
                    mid - d / 2,
                    0.86,
                    w * 0.26,
                    0.03,
                    1.12,
                )
    if row.get("doorstep"):
        from . import doorstep

        doorstep.furnish(m, box, row)
    if row["goods"] == "drums":
        # Keep the centre path free for entry and the working face toward the street.
        x = hand * (half / 2 + 0.42)
        y = back - 0.99
        n = min(4, int((half - 1.3) / 0.8))
        box("stone", x, y, 0, n * 0.8 + 0.12, 0.88, 0.12)
        for j in range(n):
            u = x + (j - (n - 1) / 2) * 0.8
            box("ivory", u, y, 0.12, 0.77, 0.76, 1.08)
            for i, (color, radius) in enumerate(
                (("iron", 0.32), ("steel", 0.29), ("glass", 0.225))
            ):
                v = y - 0.38 - i * 0.032
                m.rod(color, [u, v, 0.58], [u, v - 0.032, 0.58], radius, 20)
            box(col, u, y - 0.4, 0.98, 0.68, 0.04, 0.16)
            box("green_glass", u + 0.15, y - 0.435, 1.02, 0.21, 0.03, 0.075)
        box("steel", x, y, 1.2, n * 0.8 + 0.06, 0.84, 0.07)
    rear = row["rearDepthM"]
    if rear:
        y = back + depth + rear / 2
        service = row["mode"] in ("work", "retail")
        box("paving", 0, y, 0, 3.2 if service else 1.5, rear - 0.06, 0.04)
        if row.get("yard"):
            rear_yard(box, row, hand, y)
        elif service and rear >= 1.5:
            x = hand * 1.98
            for i in range(2):
                box("oak", x, y, i * 0.53, 0.82, 0.89, 0.53)
                for s in (-1, 1):
                    box("iron", x + s * 0.23, y + 0.45, 0.53 * i, 0.06, 0.01, 0.53)
        if row["mode"] == "home" and rear > 2.8 and row["planting"] == "broadleaf":
            x = hand * (half - 1.18)
            top = min(height - 1.25, 2.35 + 0.36 * (row["column"] % 3))
            m.rod("walnut", [x, y, 0], [x, y, top], 0.15, 9, 0.072)
            for i in (-1, 0, 1):
                u = x + i * 0.39
                m.rod(
                    "walnut", [x, y, top - 0.84], [u, y + i * 0.3, top], 0.07, 7, 0.045
                )
                m.ball(
                    ("pine", "leaf", "olive")[i + 1],
                    [u, y + i * 0.3, top + 0.32 * (1 - abs(i))],
                    [0.68, 0.72, 0.89],
                    n=9,
                    flat=True,
                )
    return m


def planting(kind, h):
    """A recessed tree bed and compact canopy inside the verge."""
    m = Mesh()
    m.box("walnut", [0, 0, 0.025], [1.18, 1.18, 0.05])
    for side in (-1, 1):
        m.box("stone", [0.64 * side, 0, 0.055], [0.1, 1.38, 0.11])
        m.box("stone", [0, 0.64 * side, 0.055], [1.18, 0.1, 0.11])
    m.rod("oak", [0, 0, 0.05], [0, 0, h], 0.18, 10, 0.1)
    if kind == "palm":
        for j in range(10):
            a = j * tau / 10
            u = np.array([cos(a), sin(a), 0.0])
            start = np.array([0, 0, h - 0.21])
            mid = start + 0.66 * u + [0, 0, 0.57 + 0.15 * (j % 2)]
            end = mid + 0.57 * u - [0, 0, 0.36 + 0.36 * (j % 2)]
            m.rod("leaf", start, mid, 0.045, 7, 0.14)
            m.rod("olive" if j % 3 else "pine", mid, end, 0.14, 7, 0.018)
    elif kind == "pine":
        for j in range(3):
            m.rod(
                ("pine", "olive", "pine")[j],
                [0, 0, h - 1.61 + 0.75 * j],
                [0, 0, h - 0.13 + 0.75 * j],
                1.16 - j * 0.25,
                10,
                0.04,
            )
    else:
        for j in range(5):
            x, y = 0.52 * cos(j * tau / 5), 0.52 * sin(j * tau / 5)
            end = [x, y, h - 0.42 + 0.24 * (j % 3)]
            m.rod("oak", [0, 0, h - 1.14], end, 0.08, 7, 0.045)
            m.ball(
                ("pine", "olive", "leaf")[j % 3],
                end,
                [0.73, 0.73, 0.86],
                n=9,
                flat=True,
            )
        m.ball("leaf", [0, 0, h + 0.45], [0.86, 0.84, 0.91], n=9, flat=True)
    return m


def add(world, block, site):
    world.group("site", "街面、步道与各户前场")
    land, road = surfaces(block, site["surface"])
    world.define("ground", land)
    world.put("ground", (0, 0, 0), "site", kind="floor", name="街道台地")
    world.define("street", road)
    ident = world.put(
        "street",
        (0, 0, 0),
        "site",
        kind="road",
        name="街面与交叉口" if block["turn"] else "沿街车道",
    )
    if edges := block.get("edges"):
        from . import street_edge

        street_edge.add(world, edges)
    if pocket := block.get("pocket"):
        world.define("pocket", streetscape.build(pocket))
        x, y, z, yaw = pocket["pose"]
        pocket["objectId"] = world.put(
            "pocket", [x, y, z], "site", yaw=yaw, kind="forecourt", name="街角休憩地"
        )
    for i, tree in enumerate(block["trees"]):
        key = f"verge_{i}"
        world.define(key, planting(tree["kind"], tree["heightM"]))
        x, y, z, yaw = tree["pose"]
        tree["objectId"] = world.put(
            key, [x, y, z], "site", yaw=yaw, kind="verge", name="路侧树池"
        )
    for row in block["lots"]:
        key = "court_" + row["id"]
        world.define(key, court(row))
        x, y, z, yaw = row["gatePose"]
        row["courtId"] = world.put(
            key,
            [x, y, z],
            "site",
            yaw=yaw,
            kind="forecourt",
            name=row["id"] + " · 入口前场",
        )
    return dict(
        version=block["version"],
        road=ident,
        axis=block["axis"],
        widthM=block["street"]["widthM"],
        riseM=block["riseM"],
        profileM=block["shelves"],
        **({"grade": block["grade"]} if "grade" in block else {}),
        **({"path": block["path"]} if "path" in block else {}),
        sidewalkM=1.45,
        crossStreet=block["turn"],
        rearLanesM=block["rearM"],
        links=[dict(road=ident, axis=block["axis"], offsetM=block["centerM"])],
    )
