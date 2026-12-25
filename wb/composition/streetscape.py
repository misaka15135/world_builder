"""StreetPath-2. Masonry courses, end lots and street-side planting in local metres."""

from math import ceil

from wb.parametric.kit import Mesh

from .landscape import strip

VERSION = "StreetPath-2"
GUIDE = """ 本侧房屋尽头与对街相对处还剩一段边角用地，只设计一处室外空地，另交 pocket。按住户、工作和街道活动选择 rest 设坐凳和低矮花池，garden 设林下步道与花池，none 保持空地。未获种植许可、禁用设施或需保持空旷时选 none。无需增建建筑。"""


def pave(m, deck, a, b, l, r, z0, z1):
    """Stagger the joints along the street. All slab tops follow the same grade."""
    strip(m, "road", a, b, l, r, z0 - 0.012, z1 - 0.012, z0 - 0.06, z1 - 0.06)
    count = max(1, round((r - l) / 0.68))
    joints = max(1, round((b - a) / 1.24))
    width = (r - l) / count
    step = (b - a) / joints

    def top(x):
        return z0 + (z1 - z0) * (x - a) / (b - a)

    for j in range(count):
        v = l + width * j
        for i in range(joints + (j % 2)):
            u = a + (i - (j % 2) * 0.5) * step
            left = max(a, u) + 0.009
            right = min(b, u + step) - 0.009
            if right - left < 0.015:
                continue
            h, k = top(left), top(right)
            other = "paving" if deck == "stone" else "stone"
            col = other if (i * 47 + j * 23 + i * j * 3 + round(a)) % 17 < 3 else deck
            strip(
                m,
                col,
                left,
                right,
                v + 0.009,
                v + width - 0.009,
                h,
                k,
                h - 0.012,
                k - 0.012,
            )


def propose(block, height, pose, area=None):
    """Reserve at most one use on the first unoccupied shelf of the shorter row."""
    from .block import offset

    rows = block["lots"]
    if not block.get("path"):
        return
    options = rows
    if area:
        options = [
            dict(
                id="street",
                side=area["side"],
                column=area["column"] - 1,
                pocket=area["use"],
                planting=block["street"].get("planting", "none"),
            )
        ]
    for lot in options:
        use = lot.get("pocket", "none")
        if area and lot["planting"] == "none":
            use = "rest"
        if use == "none" or (not area and lot["planting"] == "none"):
            continue
        side = lot["side"]
        column = lot["column"] + 1
        if column >= len(block["shelves"]) or any(
            r["side"] == side and r["column"] >= column for r in rows
        ):
            continue
        a, b, z = block["shelves"][column]
        u = (a + b) / 2
        path = block["path"]
        q = abs(path["driftM"]) / (path["endM"] - path["startM"])
        width = min(12, b - a - 1)
        v = block["centerM"] + offset(path, u) + side * (block["walkM"] + width * q / 2)
        free = (block["acrossM"] - v if side == 1 else v) - block["rearM"]
        depth = min(12, free - (1.25 if area else 0.85))
        if width < 6 or depth < 6 or height - z < (4.85 if use == "garden" else 1.35):
            lot["deferredPocket"] = lot.pop("pocket")
            return
        block["pocket"] = dict(
            **(dict(request=area) if area else {}),
            version=VERSION,
            decisionLot=lot["id"],
            use=use,
            pose=pose(u, v, z, side),
            widthM=width,
            depthM=depth,
            apronM=q * (width / 2 + 0.86),
            planting=lot["planting"],
        )
        return


def bed(m, x, y, w, d, tint):
    m.box("stone", [x, y, 0.18], [w, d, 0.36])
    m.box("limestone", [x, y, 0.4], [w + 0.04, d + 0.04, 0.08])
    m.box("walnut", [x, y, 0.45], [w - 0.22, d - 0.22, 0.02])
    n = ceil(d / 0.46)
    for i in range(n):
        t = y + d * ((i + 0.5) / n - 0.5)
        u = x + (-1) ** i * 0.08
        m.ball(
            ("pine", "leaf", "olive")[i % 3],
            [u, t, 0.63],
            [0.34, 0.30, 0.24 + 0.055 * (i % 3)],
            n=7,
            flat=True,
        )
        for j in range(2):
            m.ball(
                tint,
                [u + (0.085 if j else -0.11), t + j * 0.11, 0.84 + 0.044 * (i % 3)],
                [0.094, 0.083, 0.092],
                n=5,
                flat=True,
            )


def build(pocket):
    from .courts import planting

    m = Mesh()
    w, d = pocket["widthM"], pocket["depthM"]
    extra = pocket["apronM"]
    n = ceil((d + extra) / 0.85)
    for j in range(n):
        a = (d + extra) / n
        m.box(
            "paving" if j % 4 else "limestone",
            [0, -extra + a * (j + 0.5), 0.02],
            [1.72, a - 0.018, 0.04],
        )
    m.box("paving", [0, d * 0.54, 0.06], [w - 0.64, 2.16, 0.04])
    for hand in (-1, 1):
        m.box(
            "stone", [hand * (w / 4 + 0.27), d * 0.54, 0.02], [w / 2 - 1.18, 2.16, 0.04]
        )
    for side in (-1, 1):
        x = side * (w / 4 + 0.34)
        bed(m, x, 1.29, 1.14, 1.66, "rose" if side < 0 else "honey")
        y = d * 0.55
        if pocket["use"] == "garden":
            tree = planting(pocket["planting"], 3.32 + 0.3 * side)
            for col, blocks in tree.blocks.items():
                for xyz, faces, normals in blocks:
                    m.add(col, xyz + [x, d - 0.99, 0.0], faces, normals)
        else:
            bed(m, x, d - 1, 1.42, 1.34, "honey")
        for hand in (-1, 1):
            m.box("iron", [x + hand * 0.65, y, 0.26], [0.085, 0.46, 0.36])
        for i in range(4):
            m.box("oak", [x, y + (i - 1.5) * 0.13, 0.48], [1.74, 0.116, 0.08])
        for hand in (-1, 1):
            m.box("iron", [x + hand * 0.65, y + 0.216, 0.75], [0.085, 0.05, 0.46])
        for j in range(2):
            m.box("walnut", [x, y + 0.155, 0.75 + 0.15 * j], [1.74, 0.072, 0.13])
    return m
