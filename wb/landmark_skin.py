"""LandmarkShell-1. Local ENU metres, entrance on the -Y face.

Urban previews carry an opaque structural core and glazed surface detail.
Architecture-1 makes the actual openings with transparent window panes.
"""

from dataclasses import dataclass
from math import ceil, sqrt

import numpy as np

from . import landmark_mass
from .common import require, vector

VERSION = "LandmarkShell-1"
STRATEGIES = landmark_mass.STRATEGIES
massing = landmark_mass.massing


@dataclass(frozen=True)
class Style:
    bay: float
    opening: float
    sill: float
    head: float
    panel: float
    metal: str
    rim: str
    roof: str


STYLES = {
    "glass": Style(5.4, 0.94, 0.20, 0.39, 1.70, "silver", "steel", "slate"),
    "terrace": Style(6.4, 0.88, 0.40, 0.60, 2.10, "bronze", "ivory", "stone"),
    "civic": Style(4.8, 0.63, 0.58, 0.66, 1.56, "bronze", "limestone", "patina"),
    "brick": Style(3.8, 0.64, 0.74, 0.58, 1.18, "iron", "clay", "slate"),
    "frame": Style(6, 0.83, 0.50, 0.54, 1.90, "iron", "zinc", "steel"),
    "arcade": Style(4.6, 0.76, 0.42, 0.65, 1.60, "walnut", "limestone", "tile"),
}


def _daylight(floor):
    # Principal activity, independent of the building name and floor number.
    primary = max(
        floor.get("activities", []), key=lambda a: a.get("areaM2", 0), default={}
    )
    kit = primary.get("kit")
    if kit in ("cinemaScreen", "proscenium", "storageRack", "displayCase"):
        return "controlled"
    if kit in ("examBed", "bed", "lab"):
        return "private"
    if kit in ("boothDining", "reading", "coffeeBar", "waitingBench"):
        return "open"
    return "normal"


def daylight_plan(brief, levels):
    floors = {r["level"]: r for r in brief.get("floors", [])}
    return [_daylight(floors.get(k + 1, {})) for k in range(levels)]


def recipe(brief):
    """Persist only geometric choices. The full brief belongs to the instance."""
    size = brief["sizeM"]
    levels = brief["levels"]
    require(
        vector(size, 3, 0.001, 1e6)
        and min(size[:2]) >= 6
        and type(levels) is int
        and 1 <= levels <= 16
        and size[2] >= 2.8 * levels + 0.46,
        "地标外廓无法容纳约定楼层与顶盖",
    )
    facade = brief["facade"]
    require(facade in STYLES, "地标立面类型无法识别")
    daylight = brief.get("daylight")
    if daylight is None:
        daylight = daylight_plan(brief, levels)
    require(
        isinstance(daylight, list)
        and len(daylight) == levels
        and all(v in ("controlled", "private", "open", "normal") for v in daylight),
        "地标采光分层与层数不符",
    )
    return dict(
        version=VERSION,
        sizeM=list(size),
        levels=levels,
        facade=facade,
        daylight=daylight,
        roof=STYLES[facade].roof,
    )


def _point(side, u, v, z):
    return ((u, -v, z), (v, u, z), (-u, v, z), (-v, -u, z))[side]


def measured_core(mesh, xyz):
    """Recognise one intact urban core and disjoint surface blocks in metres.

    Check the actual packed vertices and indices. A changed or imported asset
    falls back to the general manifold decomposition used by Retained-1.
    """
    from .urban.forms import FACES, VERT

    if (
        mesh["parts"][0]["name"] != "wall"
        or mesh["parts"][0]["count"] != FACES.size
        or len(xyz) % len(VERT)
    ):
        return None
    blocks = xyz.reshape(-1, len(VERT), 3)
    offsets = (np.arange(len(blocks)) * len(VERT))[:, None, None]
    if not np.array_equal(mesh["indices"], (FACES + offsets).ravel()):
        return None
    lo, hi = blocks.min(1), blocks.max(1)
    if not np.array_equal(blocks, np.where(VERT > 0, hi[:, None], lo[:, None])):
        return None
    if min(hi[0, :2] - lo[0, :2]) < 4.28 or lo[0, 2] > lo[:, 2].min() + 1e-7:
        return None
    overlap = np.minimum(hi[1:], hi[0]) - np.maximum(lo[1:], lo[0])
    if np.any(np.all(overlap > 1e-7, axis=1)):
        return None
    return lo[0], hi[0]


def _elevation(
    draw,
    style,
    side,
    length,
    span,
    bays,
    levels,
    pitch,
    depth,
    *,
    native=None,
    compact=False,
    porch=None,
    daylight=None,
):
    """One skin in tangential/outward coordinates. Bay centre lines are stable
    across floors. Keep the opening, transom, vertical fins and fascia in
    separate layers so glazing and structure are independently editable.
    """
    spec = STYLES[style]
    module = length / bays
    wall = native.p["wall"] if native else "wall"
    trim = native.p["accent"] if native else "trim"
    metal = spec.metal
    detailed = not compact and (not native or native.p["trim"] != "none")
    face = "structure/facade/" + ("south", "east", "north", "west")[side]
    if native:
        native.index.group(face)
    mass = getattr(native, "landmark_massing", None)
    if mass and mass["strategy"] == "straight":
        mass = None
    full_length, full_span = length, span
    shift = 0
    step = 0
    clip = False

    def panel(tool, col, x, offset, z, w, d, h, taper=1):
        if clip and offset >= 0 and z - h / 2 < base + 0.16:
            # The new terrace cap fills this strip up to the wall face.
            # Start surface trims at its finished elevation.
            top_edge = z + h / 2
            h = top_edge - (base + 0.16)
            if h <= 0.001:
                return
            z = top_edge - h / 2
        wh = (d, w) if side % 2 else (w, d)
        if taper != 1:
            draw(
                tool,
                col,
                *_point(side, x + shift, span + offset, z),
                *wh,
                h,
                taper=taper,
            )
        else:
            draw(tool, col, *_point(side, x + shift, span + offset, z), *wh, h)

    for j in range(levels):
        if mass:
            rows = mass["insetsM"]
            south, north = rows[j]
            if side % 2:
                length = full_length - south - north
                module = length / bays
                shift = (south - north) / 2 * (1 if side == 1 else -1)
            else:
                inset = rows[j][side // 2]
                span = full_span - inset
                step = inset - rows[j - 1][side // 2] if j else 0
                clip = step > 0
        base = j * pitch + (0 if native else 0.04)
        top = base + pitch
        front = face + f"/level{j + 1}"
        if native:
            native.index.group(front, f"{j + 1}F", face, "facadeLevel")
        exposure = daylight[j] if daylight else "normal"
        gap = 1 - (
            spec.opening
            if j or style in ("arcade", "civic")
            else max(spec.opening, 0.83)
        )
        if exposure == "open":
            gap = min(gap, 0.13)
        elif exposure == "private":
            gap = max(gap, 0.36)
        for i in range(bays):
            x = -length / 2 + (i + 0.5) * module
            entry = (
                not side
                and not j
                and i == bays // 2
                and (not native or native.p["door"])
            )
            window = not entry and (not native or native.p["windows"])
            kind = "door" if entry else "window" if window else "bay"
            end_bay = i in (0, bays - 1) and j and bays >= 5 and module > 2.5
            aperture = (1 - gap) * (0.68 if end_bay else 1)
            w = module * aperture
            if entry:
                w = min(7.2, module * 0.76)
            bottom = (
                base if entry else base + (spec.sill if j else min(0.33, spec.sill))
            )
            head = top - spec.head
            if entry:
                head = min(top - 0.54, base + 4.8)
            elif exposure in ("controlled", "private"):
                bottom = base + pitch * (0.56 if exposure == "controlled" else 0.32)
            height = head - bottom
            mid = (head + bottom) / 2
            # A full-size opening belongs to a single bay. The glazing grid
            # inside it varies with its span, not with the size of the model.
            lights = max(2, min(15 if native else 7, ceil(w / spec.panel)))
            if compact:
                lights = min(2 if native else 3, lights)
            if native:
                idx = native.index
                idx.front = idx.numbered(front, kind)
                if not (entry or window):
                    panel("wall", wall, x, -0.16, base + pitch / 2, module, 0.32, pitch)
                    continue
                native.counts[kind] += 1
                native.tools.add(kind)
                if window:
                    idx.links[idx.front] = (idx.front, f"level{j + 1}", side, x + shift)
                for sign in (-1, 1):
                    panel(
                        "reveal" if entry and mass else "jamb",
                        wall,
                        x + sign * (module + w) / 4,
                        -0.16,
                        base + pitch / 2,
                        (module - w) / 2,
                        0.32,
                        pitch,
                    )
                if window:
                    panel(
                        "wall",
                        wall,
                        x,
                        -0.16,
                        (base + bottom) / 2,
                        w,
                        0.32,
                        bottom - base,
                    )
                panel("lintel", wall, x, -0.16, (head + top) / 2, w, 0.32, top - head)
                for sign in (-1, 1):
                    offset = (1 if lights % 2 else 0.5) / lights
                    px = x + shift + sign * w * (0.23 if entry else offset)
                    z = bottom + 0.39 * height
                    native.rays.append(
                        [
                            kind,
                            _point(side, px, span + 0.3, z),
                            _point(side, px, span - 0.34, z),
                        ]
                    )
                if window:
                    panel("glazing", "display_glass", x, -0.14, mid, w, 0.018, height)
            else:
                shade = (
                    "window"
                    if abs(x) < length * 0.16 or (i // 3 + j) % 3 == 1
                    else "pane"
                )
                panel(
                    "glazing",
                    "midglass" if entry else shade,
                    x,
                    0.014,
                    mid,
                    w,
                    0.028,
                    height,
                )
            if entry:
                if mass:
                    landmark_mass.portico(native, spec, panel, w, module, head)
                    continue
                # Full opening for native circulation. Static previews show
                # closed doors and pull bars on the retained wall.
                jamb = min(0.18, module * 0.065, (1 - spec.opening) * module * 0.25)
                for sign in (-1, 1):
                    panel(
                        "doorcase",
                        metal,
                        x + sign * (w + jamb) / 2,
                        0.10,
                        mid,
                        jamb,
                        0.20,
                        height,
                    )
                    if not native:
                        panel(
                            "mullion",
                            "bronze",
                            x + sign * 0.125,
                            0.061,
                            base + 1.04,
                            0.055,
                            0.065,
                            0.82,
                        )
                if not native:
                    panel("mullion", metal, x, 0.050, mid, 0.065, 0.044, height)
                canopy = porch or depth
                cover = min(module * 0.96, w + 2.4)
                panel(
                    "canopy", spec.rim, x, canopy / 2, head + 0.075, cover, canopy, 0.15
                )
                panel(
                    "binding",
                    "brass",
                    x,
                    canopy - 0.034,
                    head + 0.176,
                    cover,
                    0.068,
                    0.052,
                )
                if not native and canopy >= 0.8:
                    panel(
                        "threshold", "stone", x, canopy / 2, 0.02, cover, canopy, 0.04
                    )
                    for sign in (-1, 1):
                        panel(
                            "pilaster",
                            metal,
                            x + sign * (cover / 2 - 0.13),
                            canopy - 0.22,
                            mid,
                            0.14,
                            0.14,
                            height,
                        )
                continue
            if exposure == "controlled":
                # A solid spandrel below a high strip window protects a
                # sensitive programme without blanking out the whole storey.
                h = bottom - base - 0.28
                panel("cladding", spec.rim, x, 0.065, base + h / 2 + 0.11, w, 0.13, h)
                panel("binding", metal, x, 0.15, base + h * 0.32, w, 0.04, 0.065)
                if native and detailed and not compact and w > 3:
                    # The folded metal screen stays below the clerestory.
                    teeth = min(10, max(3, round(w / 0.82)))
                    for k in range(teeth):
                        height_m = h * (
                            0.31 + 0.23 * (1 - abs(2 * (k + 0.5) / teeth - 1))
                        )
                        panel(
                            "fin",
                            "bronze" if i % 3 == 1 else metal,
                            x + w * ((k + 0.5) / teeth - 0.5),
                            0.16,
                            base + h * 0.41 + height_m / 2,
                            0.13,
                            0.06,
                            height_m,
                        )
            transom = bottom + height * (0.77 if style != "brick" else 0.67)
            if not compact:
                panel(
                    "transom",
                    metal,
                    x,
                    -0.085 if native else 0.05,
                    transom,
                    w,
                    0.075 if native else 0.044,
                    0.072,
                )
            for k in range(1, lights):
                panel(
                    "mullion",
                    metal,
                    x + w * (k / lights - 0.5),
                    0 if native else 0.10,
                    mid,
                    0.145 if module > 8 and k % 3 == 0 else 0.064,
                    0.088 if native else 0.056,
                    height,
                )
            if detailed and (style in ("brick", "arcade", "civic") or not j):
                panel(
                    "sill",
                    spec.rim,
                    x,
                    0.088,
                    bottom - 0.051,
                    w + min((module - w) * 0.20, 0.19),
                    0.176,
                    0.102,
                )
            if style in ("brick", "arcade") and detailed:
                panel(
                    "lintel",
                    trim,
                    x,
                    0.10,
                    head + 0.071,
                    w + min((module - w) * 0.20, 0.22),
                    0.20,
                    0.142,
                )
                panel("keystone", "limestone", x, 0.10, head + 0.192, 0.19, 0.20, 0.10)
                if style == "arcade" and not j:
                    # Stepped arch blocks above the transom, clear of glazing
                    # and below the straight lintel of the structural opening.
                    for k in range(1, 5):
                        drop = min(height * 0.32, w * 0.33) * (
                            1 - sqrt(1 - (k / 4) ** 2)
                        )
                        for sign in (-1, 1):
                            panel(
                                "trim",
                                spec.rim,
                                x + sign * w * (k - 0.5) / 8,
                                0.165,
                                head - drop / 2,
                                w / 8,
                                0.07,
                                drop,
                            )
            if style == "terrace" and j and detailed and exposure != "controlled":
                # The urban envelope has room for a projecting balcony.
                # Shallow editable shells use a French railing within the reveal.
                out = depth - 0.026
                panel("sill", spec.rim, x, depth / 2, base + 0.075, w, depth, 0.15)
                panel("handrail", metal, x, out, base + 0.91, w, 0.052, 0.06)
                for k in (-1, 0, 1):
                    panel(
                        "post",
                        metal,
                        x + k * (w / 2 - 0.04),
                        out,
                        base + 0.515,
                        0.058,
                        0.052,
                        0.73,
                    )

        if native:
            native.index.front = native.index.group(front + "/articulation", "层间构造")
        # Piers sit in the joint between apertures. A recess below the slab
        # separates successive storeys and keeps the cornice clear of openings.
        for i in range(1, bays):
            if not side and not j and i in (bays // 2, bays // 2 + 1):
                continue
            x = -length / 2 + i * module
            wall_gap = gap * module
            thick = min(wall_gap * 0.57, 0.68 if style in ("civic", "arcade") else 0.21)
            if style == "terrace" and i % 2:
                continue
            if style == "glass":
                thick = min(thick, 0.095)
            pier = style in ("arcade", "civic")
            setback = depth if style != "brick" else depth * 0.64
            height = pitch - (0.58 if pier else 0.33)
            panel(
                "pilaster" if pier else "fin",
                spec.rim if pier else metal,
                x,
                setback / 2,
                base + height / 2,
                thick,
                setback,
                height,
            )
            if pier:
                panel(
                    "capital",
                    trim,
                    x,
                    setback / 2,
                    top - 0.455,
                    thick * 1.32,
                    setback,
                    0.25,
                )
        panel("course", spec.rim, 0, depth / 2, top - 0.175, length, depth, 0.25)
        panel("binding", metal, 0, depth / 2, top - 0.025, length, depth, 0.05)
        if step > 0:
            clip = False
            native.index.front = native.index.group(front + "/terrace", "室外露台")
            landmark_mass.terrace(
                native, spec, panel, native.size[0], step + 0.26, base, j, side
            )
    if (
        not side
        and not mass
        and levels > 1
        and bays >= 5
        and length >= 18
        and (not native or native.p["door"])
    ):
        # Frame a multi-bay portico. The portal sits beyond the fins, leaving a
        # continuous covered route between the sidewalk and the clear door.
        if native:
            native.index.front = native.index.group(face + "/portal", "主入口门廊")
        front_depth = 0.255 if native else porch
        if front_depth > depth + 0.03:
            back = depth
            projection = front_depth - back
            center = back + projection / 2
            half = module * (2.5 if bays >= 15 else 1.5)
            rise = pitch * levels + (0 if native else 0.04)
            trim_width = min(1.35, module * 0.24)
            margin = min(0.62, pitch * 0.15)
            for sign in (-1, 1):
                panel(
                    "pilaster",
                    trim,
                    sign * half,
                    center,
                    (rise - margin) / 2,
                    trim_width,
                    projection,
                    rise - margin,
                )
                panel(
                    "fin",
                    "bronze",
                    sign * (half - trim_width * 0.62),
                    center,
                    (rise - margin) / 2,
                    trim_width * 0.24,
                    projection,
                    rise - margin,
                )
            panel(
                "lintel",
                trim,
                0,
                center,
                rise - margin / 2,
                2 * half + trim_width,
                projection,
                margin,
            )
            # A second canopy is separated from the door's own drip edge.
            if not native or daylight:
                panel(
                    "canopy",
                    "bronze",
                    0,
                    center,
                    pitch - 0.09,
                    2 * half - trim_width * 1.48,
                    projection,
                    0.24,
                )
    if native:
        native.index.front = ""


def decorate(c, facade):
    """Replace all four ordinary elevation passes, before roof and floor creation."""
    if getattr(c, "landmark_massing", None):
        landmark_mass.validate(c)
    # A dedicated street front or a bridge port owns only its own elevation.
    ordinary = {
        0: c.frontage or c.arrival or c.motif != "plain",
        1: c.sky_ports.get("east"),
        2: c.frontage.get("rearDoor"),
        3: c.sky_ports.get("west"),
    }
    for side in range(4):
        if facade not in STYLES or c.p["roof"] == "battlement" or ordinary[side]:
            c.facade(side)
            continue
        lateral = side % 2
        _elevation(
            c.box,
            facade,
            side,
            2 * (c.y if lateral else c.w),
            c.w if lateral else c.d,
            c.p["sides" if lateral else "bays"],
            c.p["levels"],
            c.pitch,
            0.20 if side == 0 else 0.25,
            native=c,
            daylight=c.landmark_daylight,
            compact=(c.p["bays"] + c.p["sides"]) * c.p["levels"] > 145,
        )


def crown(c, z):
    """Make a recessed, glazed roof within the existing flat or parapet cap."""
    from .roofline import ring

    style, roof = c.landmark_facade, c.p["roof"]
    w, d, height = c.size
    if style not in STYLES or roof not in ("flat", "parapet") or min(w, d) < 8:
        return False
    if getattr(c, "landmark_massing", None):
        return landmark_mass.crown(c, z, STYLES[style])
    # The clear aperture is through both courses. A grille and the glazing
    # occupy their own horizontal planes, including on the 28 cm flat roof.
    spec = STYLES[style]
    aspect = {
        "frame": (0.40, 0.54),
        "glass": (0.31, 0.63),
        "civic": (0.42, 0.42),
        "brick": (0.25, 0.58),
        "terrace": (0.32, 0.36),
        "arcade": (0.37, 0.50),
    }
    sx, sy = (size * f for size, f in zip((w, d), aspect[style]))
    top = z + (0.14 if roof == "flat" else 0.22)
    rise = height - top
    deck = c.p["roofColor"]
    if deck in ("tile", "clay", "brick", "red", "rust"):
        deck = "zinc" if style in ("frame", "glass", "brick") else "stone"
    ring(c, "cornice", c.p["accent"], w - 0.18, d - 0.18, sx, sy, z, 0.055)
    ring(c, "cornice", deck, w, d, sx, sy, z + 0.055, top - z - 0.055)
    # Continuous perimeter coping and a second curb around the light well.
    rim = min(0.42, min(w, d) * 0.025)
    ring(c, "parapet", spec.rim, w, d, w - 2 * rim, d - 2 * rim, top, rise * 0.48)
    ring(
        c,
        "coping",
        spec.metal,
        w,
        d,
        w - 2 * rim,
        d - 2 * rim,
        top + rise * 0.48,
        rise * 0.18,
    )
    ring(c, "curb", "slate", sx + 0.38, sy + 0.38, sx, sy, top, rise * 0.75)
    ring(
        c,
        "coping",
        spec.metal,
        sx + 0.38,
        sy + 0.38,
        sx,
        sy,
        top + rise * 0.75,
        rise * 0.25,
    )
    c.box("glazing", "display_glass", 0, 0, top + rise * 0.58, sx, sy, rise * 0.16)
    nx = max(3, min(18, round(sx / 1.85)))
    ny = max(3, min(14, round(sy / 2.65)))
    for i in range(1, nx):
        c.box(
            "roofPost",
            spec.metal,
            sx * (i / nx - 0.5),
            0,
            top + rise * 0.91,
            0.14 if i % 3 == 0 else 0.082,
            sy,
            rise * 0.18,
        )
    for j in range(1, ny):
        c.box(
            "transomBar",
            "steel",
            0,
            sy * (j / ny - 0.5),
            top + rise * 0.74,
            sx,
            0.095,
            rise * 0.16,
        )
    # The service strips flank the skylight. Vary their run and siting, leaving
    # a clear maintenance aisle around the lantern and behind the parapet.
    for sign in (-1, 1):
        x = sign * w * 0.356
        length = d * (0.48 if sign < 0 or style == "civic" else 0.34)
        y = 0 if style == "civic" else sign * d * 0.085
        width = min(5.2, w * 0.15)
        c.box("curb", "slate", x, y, top + rise * 0.18, width, length, rise * 0.36)
        count = min(18, max(4, round(length / 1.15)))
        for i in range(count):
            c.box(
                "fin",
                "olive" if style == "terrace" else spec.metal,
                x,
                y + length * ((i + 0.5) / count - 0.5),
                top + rise * 0.52,
                width * 0.91,
                length / count * 0.70,
                rise * 0.32,
            )
    return True


def build(brief, *, compact=False):
    """Return a unit envelope, scaled once at placement. Preserve a continuous
    floor block inside the facade. All secondary roof elements are separate
    narrow solids so a later interior never inherits a mechanical penthouse.
    """
    from .urban.forms import FACES, NORMAL, VERT, Shapes

    cfg = recipe(brief)
    width, depth, height = cfg["sizeM"]
    levels = cfg["levels"]
    style = cfg["facade"]
    spec = STYLES[style]
    model = Shapes()
    setback = min(
        {"terrace": 1.2, "arcade": 0.92, "civic": 0.84}.get(style, 0.51),
        min(width, depth) * 0.045,
    )
    porch = min(2.45, depth * 0.075)
    center = (porch - setback) / 2
    w, d = width - 2 * setback, depth - setback - porch
    cap = min(max(0.46, height * 0.07), 1.85, max(0, height - levels * 2.8 - 0.461))
    if cap < 0.04:
        cap = 0
    top = height - cap
    pitch = (top - 0.46) / levels

    extent = np.array(cfg["sizeM"])

    def draw(tool, color, x, y, z, a, b, h):
        # Snap shared contact planes once. Independent centre/half-span
        # evaluation can otherwise round a half-unit tie in opposite ways.
        limits = np.array([x, y + center, z]) + np.array([[-0.5], [0.5]]) * [a, b, h]
        lo, hi = np.round(np.round(limits / extent, 11), 6)
        model.blocks[color].append((np.where(VERT > 0, hi, lo), FACES, NORMAL))

    draw("core", "wall", 0, 0, top / 2, w, d, top)
    full = min(20, max(4, (60 if compact else 85) // levels))
    for side in range(4):
        length, span = (d, w / 2) if side % 2 else (w, d / 2)
        count = max(3, min(full, round(length / spec.bay)))
        if side in (0, 2) and count % 2 == 0:
            count -= 1
        _elevation(
            draw,
            style,
            side,
            length,
            span,
            count,
            levels,
            pitch,
            setback,
            compact=compact or levels > 9,
            porch=porch,
            daylight=cfg["daylight"],
        )

    if cap:
        # Recessed roof plane and raised four-sided parapet. Long clerestories
        # follow the principal grid and break up a blank roof from above.
        rim = min(0.24, cap * 0.5)
        for sign in (-1, 1):
            draw(
                "coping",
                spec.roof,
                0,
                sign * (d - 0.20) / 2,
                top + rim / 2,
                w,
                0.20,
                rim,
            )
            draw(
                "coping",
                spec.roof,
                sign * (w - 0.20) / 2,
                0,
                top + rim / 2,
                0.20,
                d - 0.40,
                rim,
            )
        # The roof light is made up of short supported glazing panels. The
        # central ridge and the side screens stay lower than the approved cap.
        light_width = min(w * (0.48 if style in ("brick", "civic") else 0.3), 38)
        run = min(d * (0.38 if style in ("civic", "terrace") else 0.63), 64)
        half = min(7, max(1, ceil(light_width / 5)))
        strip = light_width / (2 * half + 1)
        rows = max(1, round(run / (7 if compact else 4)))
        for k in range(-half, half + 1):
            x = k * strip
            profile = 1 - abs(k / half) * 0.52
            if style == "brick":
                profile = 1 if k % 3 == 0 else 0.62
            elif style == "civic":
                profile = 1 - 0.47 * (k / half) ** 2
            h = cap * profile
            draw("frame", spec.metal, x, 0, top + h * 0.45, strip, run, h * 0.9)
            for j in range(rows):
                y = (j - (rows - 1) / 2) * run / rows
                draw(
                    "glass",
                    "glass" if style != "brick" else "steel",
                    x,
                    y,
                    top + h * 0.95,
                    strip * 0.93,
                    run / rows * 0.95,
                    h * 0.1,
                )
        if min(w, d) >= 15:
            bank = min(3.2, w * 0.085)
            length = min(14, d * 0.23)
            for sign in (-1, 1):
                for end in (-1, 1):
                    x, y = sign * w * 0.358, end * d * 0.235
                    draw(
                        "screen",
                        spec.roof,
                        x,
                        y,
                        top + cap * 0.19,
                        bank,
                        length,
                        cap * 0.38,
                    )
                    for j in range(5):
                        draw(
                            "screen",
                            "olive" if style == "terrace" else spec.metal,
                            x,
                            y + (j - 2) * length / 5,
                            top + cap * 0.5,
                            bank * 0.83,
                            length * 0.15,
                            cap * 0.24,
                        )
    return model
