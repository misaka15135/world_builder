"""Compose-1 site primitives. Finished floor at z=0 and clear interior dimensions."""

from math import ceil

from wb.parametric.kit import Mesh

from . import landscape
from .plan import bounds

SURFACES = ("tiles", "parquet", "checker", "sand", "grass", "concrete", "slabs")
WALLS = ("panels", "arcade", "industrial", "plain", "none")


def ground(size, style, colors):
    w, d, _ = size
    m = Mesh()
    m.box(colors["base"], (w / 2, d / 2, -0.103), (w, d, 0.14))
    if style in ("grass", "sand", "concrete"):
        m.box(colors["floor"], (w / 2, d / 2, -0.0165), (w, d, 0.033))
        return m
    pitch = {"tiles": 1.1, "checker": 1.25, "slabs": 3.2, "parquet": 0.65}[style]
    nx = min(30, ceil(w / pitch))
    ny = min(36, ceil(d / pitch))
    a, b = w / nx, d / ny
    for i in range(nx):
        for j in range(ny):
            x, y = (i + 0.5) * a, (j + 0.5) * b
            if style == "parquet":
                for q in range(3):
                    u, v = (q - 1) * a / 3, 0
                    dx, dy = a / 3, b
                    if (i + j) % 2:
                        u, v, dx, dy = 0, (q - 1) * b / 3, a, b / 3
                    m.box(
                        colors["floor"] if (i + 3 * j + q) % 4 else colors["base"],
                        (x + u, y + v, -0.017),
                        (dx - 0.003, dy - 0.003, 0.034),
                    )
            else:
                accent = (i + j) % 2 if style == "checker" else False
                m.box(
                    colors["base" if accent else "floor"],
                    (x, y, -0.017),
                    (a - 0.012, b - 0.012, 0.034),
                )
    return m


def boundary(size, style, colors):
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
    if grid is not None:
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
        world.put("ground", (0, 0, 0), "site", kind="floor", name="场地铺装")
    if plan["environment"] == "indoor":
        world.define("walls", lambda: boundary(size, design["wall"], palette))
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
