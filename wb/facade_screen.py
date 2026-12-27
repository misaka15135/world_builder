"""FacadeScreen-1. Window-mounted blades, local ENU metres, south-facing."""

from .common import canonical, digest, fields, number, require

VERSION = "FacadeScreen-1"
ROOT = "structure/facade/south/level1/"
TOOLS = ("fin", "louver")


def groups(screen, bays):
    """Assign only window paths, numbered west to east with the door omitted."""
    require(
        isinstance(screen, dict) and screen.get("version") == VERSION, "窗翼版本无效"
    )
    rows = screen.get("groups")
    require(isinstance(rows, list) and 1 <= len(rows) < bays, "每组指定一批窗")
    by_window = {}
    for row in rows:
        fields(row, "windows axis at thickM outM")
        require(
            isinstance(row["windows"], list)
            and 1 <= len(row["windows"]) < bays
            and row["axis"] in ("vertical", "horizontal")
            and isinstance(row["at"], list)
            and 1 <= len(row["at"]) <= 6
            and all(number(v, 0.04, 0.96) for v in row["at"])
            and number(row["thickM"], 0.035, 0.14)
            and number(row["outM"], 0.06, 0.25),
            "窗翼方向、中心比例、厚度或出挑超限",
        )
        for n in row["windows"]:
            require(
                type(n) is int and 1 <= n < bays and n not in by_window,
                "窗号越界或重复",
            )
            by_window[n] = row
    return by_window


def mount(c, panel, index, u, width, low, high, door):
    """Span sill to head or post to post. Stay in front of the glazing bars."""
    front = c.frontage
    require(
        c.p["door"]
        and c.p["windows"]
        and front.get("goods") == "none"
        and not front.get("fitout"),
        "窗翼需要独立的空窗洞",
    )
    bays = c.p["bays"]
    selected = groups(front["screen"], bays)
    if door:
        return
    n = index + 1 if index < bays // 2 else index
    if n not in selected:
        return
    row = selected[n]
    vertical = row["axis"] == "vertical"
    shaded = front["shade"] != "none" and front["mode"] != "home"
    top = high - (0.10 if shaded else 0)
    height = top - low
    span = width if vertical else height
    thick, out = row["thickM"], row["outM"]
    require(not shaded or out <= 0.19, f"窗{n}有篷沿，出挑最多0.19米")
    previous = 0
    for i, position in enumerate(row["at"], 1):
        centre = position * span
        require(
            centre - thick / 2 >= previous + 0.025
            and centre + thick / 2 <= span - 0.025,
            f"窗{n}翼片中心须递增，与框及相邻翼片净距至少0.025米",
        )
        previous = centre + thick / 2
        # Preserve both of the original per-bay Blender clearance probes.
        probes = (0.27 * width, 0.73 * width) if vertical else (0.39 * (high - low),)
        require(
            all(abs(centre - p) > thick / 2 + 0.002 for p in probes),
            f"窗{n}翼片遮挡开洞复核射线，调整中心或厚度",
        )
        panel(
            "fin" if vertical else "louver",
            c.p["accent"],
            u - width / 2 + centre if vertical else u,
            (out - 0.16) / 2,
            low + height / 2 if vertical else low + centre,
            thick if vertical else width,
            out + 0.16,
            height if vertical else thick,
        )
        c.index.nodes[c.index.paths[-1]]["name"] = (
            ("竖向窗翼" if vertical else "水平遮阳板") + " " + str(i)
        )


def attached(cell, frame):
    """Both ends must still meet a physical support after individual edits."""
    axis = 2 if cell[1] == "fin" else 0
    supports = (("sill",), ("lintel", "canopy")) if axis == 2 else (("shopPost",),) * 2
    for side, tools in zip((-1, 1), supports):
        end = cell[3 + axis] + side * cell[6 + axis] / 2
        if not any(
            other[1] in tools
            and abs(end - (other[3 + axis] - side * other[6 + axis] / 2)) < 3e-6
            and all(
                abs(cell[3 + k] - other[3 + k])
                < (cell[6 + k] + other[6 + k]) / 2 - 3e-6
                for k in range(3)
                if k != axis
            )
            for other in frame
        ):
            return False
    return True


def report(c):
    """Read the finished paths after component edits, independently of the proposal."""
    frames, blades = {}, {}
    for path, cell in zip(c.index.paths, c.cells):
        if path.startswith(ROOT + "window"):
            frames.setdefault(path.rpartition("/")[0], []).append(cell)
            if cell[1] in TOOLS:
                blades[path] = cell
    for path, cell in blades.items():
        require(attached(cell, frames[path.rpartition("/")[0]]), "窗翼脱离支承 " + path)
    return dict(
        version=VERSION,
        frame="local ENU m",
        paths=list(blades),
        cellsHash=digest(canonical(blades)),
        centerSizeM={path: cell[3:9] for path, cell in blades.items()},
    )
