"""Compose-1 site primitives. Finished floor at z=0 and clear interior dimensions."""

from math import ceil

from wb.parametric.kit import Mesh

from . import grain, landscape
from .fixtures import Assembly
from .plan import bounds

SURFACES = ("tiles", "parquet", "checker", "sand", "grass", "concrete", "slabs")
WALLS = ("panels", "arcade", "industrial", "plain", "none")
WINDOWS = ("none", "west", "east", "north")


def ground(size, style, colors):
    w, d, _ = size
    m = grain.Parquet() if style == "parquet" else Assembly()
    m.box(colors["base"] + "@垫层", (w / 2, d / 2, -0.103), (w, d, 0.14))
    if style in ("grass", "sand", "concrete"):
        m.box(colors["floor"] + "@地表", (w / 2, d / 2, -0.0165), (w, d, 0.033))
        return m
    if style == "parquet":
        rows = min(72, ceil(d / 0.20))
        length = w / min(18, max(1, round(w / 1.72)))
        floor = grain.boards(colors["floor"]) + "@木地板"
        for j in range(rows):
            x = 0
            i = 0
            while w - x > 0.004:
                width = min(w - x, length * (1 - j % 3 / 3) if not i else length)
                m.box(
                    floor,
                    (x + width / 2, (j + 0.5) * d / rows, -0.0165),
                    (width - 0.002, d / rows - 0.002, 0.033),
                )
                x += width
                i += 1
        return m
    pitch = {"tiles": 1.1, "checker": 1.25, "slabs": 3.2}[style]
    nx = min(30, ceil(w / pitch))
    ny = min(36, ceil(d / pitch))
    a, b = w / nx, d / ny
    for i in range(nx):
        for j in range(ny):
            x, y = (i + 0.5) * a, (j + 0.5) * b
            accent = (i + j) % 2 if style == "checker" else False
            m.box(
                colors["base" if accent else "floor"]
                + ("@间色砖" if accent else "@地砖"),
                (x, y, -0.0165),
                (a - 0.012, b - 0.012, 0.033),
            )
    return m


def glazed(size, colors, window, style="plain"):
    """Apertures, translucent-look infill, trim and sill outside clear space."""
    w, d, h = size
    m = Assembly()
    base, wall = colors["base"], colors["wall"]
    wall += "@墙面"
    base += "@窗框"
    for side, length in [("west", d), ("east", d), ("north", w)]:

        def panel(color, x, z, width, height, offset=0.13, depth=0.18, side=side):
            if side == "north":
                m.box(color, (x, d + offset, z), (width, depth, height))
            else:
                m.box(
                    color,
                    (-offset if side == "west" else w + offset, x, z),
                    (depth, width, height),
                )

        if side == "north":
            for x in (-0.11, w + 0.11):
                panel(wall, x, h / 2, 0.22, h, 0.11, 0.22)
        if side != window:
            panel(wall, length / 2, h / 2, length, h)
        else:
            sill, top = min(0.72, h * 0.24), min(h - 0.24, h * 0.846)
            height = top - sill
            mid = (top + sill) / 2
            panel(wall, length / 2, sill / 2, length, sill)
            panel(wall, length / 2, (h + top) / 2, length, h - top)
            n = min(20, max(2, round(length / 1.67)))
            width = length / n
            for i in range(n):
                x = (i + 0.5) * width
                panel(
                    "daylight_glass@窗玻璃", x, mid, width - 0.11, height, 0.15, 0.028
                )
                panel(base, x, mid, 0.038, height, 0.094, 0.072)
                panel(base, x, top - 0.22 * height, width - 0.11, 0.043, 0.099, 0.073)
                if i:
                    panel(base, i * width, mid, 0.11, height, 0.106, 0.126)
            for x in (0.0275, length - 0.0275):
                panel(base, x, mid, 0.055, height, 0.106, 0.126)
            panel(
                colors["floor"] + "@窗台",
                length / 2,
                sill - 0.032,
                length,
                0.064,
                0.096,
                0.19,
            )
            panel(base, length / 2, top + 0.033, length, 0.066, 0.076, 0.13)
        if style in ("panels", "industrial", "arcade"):
            # Keep mouldings outside the clear room and below the sill.
            rail = min(0.615, h * 0.194) if side == window else min(1.01, h * 0.28)
            width = length / min(22, max(2, round(length / 0.9)))
            tint = colors["base"] if style != "industrial" else colors["trim"]
            panel(
                tint + "@护墙板",
                length / 2,
                (0.124 + rail) / 2,
                length,
                rail - 0.124,
                0.032,
                0.014,
            )
            for i in range(round(length / width) + 1):
                u = max(0.021, min(length - 0.021, width * i))
                panel(
                    tint + "@竖梃",
                    u,
                    (0.124 + rail) / 2,
                    0.042,
                    rail - 0.124,
                    0.014,
                    0.021,
                )
            panel(tint + "@腰线", length / 2, rail + 0.022, length, 0.044, 0.021, 0.038)
            panel(
                colors["trim"] + "@嵌条",
                length / 2,
                rail + 0.05,
                length,
                0.012,
                0.012,
                0.019,
            )
        for z, t, name in ((0.062, 0.124, "踢脚板"), (h - 0.075, 0.087, "顶线")):
            panel(colors["base"] + "@" + name, length / 2, z, length, t, 0.02, 0.038)
    return m


def boundary(size, style, colors, window="none"):
    if window != "none":
        return glazed(size, colors, window, style)
    w, d, h = size
    m = Mesh()
    base, trim, wall = colors["base"], colors["trim"], colors["wall"]
    m.box(wall, (w / 2, d + 0.18, h / 2), (w + 0.6, 0.18, h))
    for x in (-0.18, w + 0.18):
        m.box(wall, (x, d / 2, h / 2), (0.18, d, h))
    for z, t, color in [
        (0.12, 0.24, base),
        (0.32, 0.035, trim),
        (0.22 * h, 0.07, trim),
        (0.88 * h, 0.1, trim),
        (h - 0.13, 0.25, base),
    ]:
        m.box(color, (w / 2, d + 0.052, z), (w, 0.10, t))
        for x in (-0.052, w + 0.052):
            m.box(color, (x, d / 2, z), (0.10, d, t))
    for axis, length in enumerate((w, d)):
        count = max(2, min(24, ceil(length / min(3, h * 0.45))))
        step = length / count
        for i in range(count):
            u = (i + 0.5) * step

            def strip(col, offset, width, z, t, u=u, axis=axis):
                if not axis:
                    m.box(col, (u + offset, d + 0.067, z), (width, 0.055, t))
                else:
                    for x in (-0.067, w + 0.067):
                        m.box(col, (x, u + offset, z), (0.055, width, t))

            strip(base, 0, step * 0.88, h * 0.127, h * 0.155)
            if style == "plain":
                continue
            for s in (-1, 1):
                strip(base, s * 0.458 * step, 0.075, h * 0.55, h * 0.66)
                strip(trim, s * 0.416 * step, 0.019, h * 0.55, h * 0.64)
            if style == "arcade":
                r = 0.38 * step
                z = h * 0.855 - r
                if not axis:
                    m.arc(trim, (u, d + 0.047, z), r, 0.057, 0.06)
                else:
                    from wb.parametric.kit import X

                    for x in (-0.047, w + 0.047):
                        m.arc(trim, (x, u, z), r, 0.057, 0.06, axis=X)
            else:
                for z in (0.254, 0.844):
                    strip(trim, 0, 0.83 * step, h * z, 0.022)
                if style == "industrial":
                    for j in range(7):
                        strip(base, (j - 3) * step * 0.11, 0.055, h * 0.549, 0.55 * h)
    return m


def ceiling(size, colors):
    w, d, h = size
    m = Mesh()
    m.box(colors["wall"], (w / 2, d / 2, h + 0.15), (w, d, 0.1))
    for axis, length in enumerate((w, d)):
        count = max(2, min(24, ceil(length / 2.8)))
        for i in range(count + 1):
            u = length * i / count
            for z, s, t, key in (
                (0.06, 0.135, 0.084, "base"),
                (0.012, 0.032, 0.015, "trim"),
            ):
                if not axis:
                    m.box(colors[key], (u, d / 2, h + z), (s, d, t))
                else:
                    m.box(colors[key], (w / 2, u, h + z), (w, s, t))
    return m


def add_site(world, plan, design, palette, grid=None):
    world.group("site", "场地与围护")
    size = plan["size"]
    if plan.get("publicSpace"):
        from .public_space import Section

        Section(plan).add(world, design, palette)
    elif grid is not None:
        from .upland import mesh

        color = design["surface"]
        world.define(
            "ground",
            mesh(grid, color if color in ("grass", "sand") else palette["floor"]),
        )
        world.put("ground", (0, 0, 0), "site", kind="floor", name="自然地表")
    elif plan.get("terrain"):
        landscape.ground(world, plan, palette)
    else:
        world.define("ground", lambda: ground(size, design["surface"], palette))
        world.put(
            "ground",
            (0, 0, 0),
            "site",
            kind="floor",
            name="室内地板" if plan["environment"] == "indoor" else "场地铺装",
        )
    if plan["environment"] == "indoor":
        world.define(
            "walls",
            lambda: boundary(
                size, design["wall"], palette, design.get("window", "none")
            ),
        )
        world.put("walls", (0, 0, 0), "site", kind="wall", name="围护与墙饰")
        world.define("roof", lambda: ceiling(size, palette))
        world.put("roof", (0, 0, 0), "site", kind="ceiling", name="顶棚")
    if r := bounds(plan):
        world.constraints.append(
            dict(
                id="aisle",
                type="keep_clear",
                frame="world",
                minM=r[:3],
                maxM=r[3:],
                required=True,
                requirementId="route",
            )
        )
