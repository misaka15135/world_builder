"""One raised water channel on the dry settlement plateau. ENU metres, no hydraulics."""

import math
import re

import numpy as np
import shapely as sh

from wb.common import require
from wb.parametric.kit import Mesh


def check_landmarks(rows):
    for a in rows:
        require(
            not re.search(
                r"(?:引水渠|高架水渠|输水渡槽|渡槽|aqueduct)(?:本体|主体)?$",
                a["name"],
                re.I,
            ),
            "引水渠由跨区任务预留，请从地标表移除渠身，保留单体建筑",
        )


def _chain(length, available):
    """Shortest path through legal pier stations, with a preference for even bays."""
    n = len(available) - 1
    step = length / n
    cost = {0: 0}
    prev = {}
    for i in range(1, n + 1):
        if not available[i]:
            continue
        choices = [
            (cost[j] + 1 + ((i - j) * step - 13) ** 2 / 16, j)
            for j in range(
                max(0, i - math.floor(22 / step)), i - math.ceil(7 / step) + 1
            )
            if j in cost
        ]
        if choices:
            cost[i], prev[i] = min(choices)
    if n not in prev:
        return []
    path = [n]
    while path[-1]:
        path.append(prev[path[-1]])
    return [i * step for i in reversed(path)]


def _heading(link):
    direction = None
    for key, sign in (("from", 1), ("to", -1)):
        match = re.search(r"^([东西南北])(?:侧|端|部|岸|边|郊|面|门|方)", link[key])
        if match:
            side = match[1]
            heading = side in "南北", sign * (1 if side in "西南" else -1)
            require(
                direction in (None, heading),
                "直线引水渠不能连接指定方位，请选择相对的两端",
            )
            direction = heading
    return direction or (None, 1)


def reserve(size, dry, ways, link, preferred):
    """Reserve the full strip before allocating any plots. Only arches may cross streets."""
    w, d, h = size
    vertical, sign = _heading(link)
    axes = [vertical] if vertical is not None else [preferred, not preferred]
    clear = dry.difference(ways.buffer(0.35))
    sh.prepare(clear)
    sh.prepare(dry)
    for fraction in (0.74, 0.64, 0.54, 0.44):
        for along_y in axes:
            length = (d if along_y else w) * fraction
            dx, dy = (0, sign) if along_y else (sign, 0)
            for shift in (-0.21, 0.21, -0.14, 0.14, -0.26, 0.26, -0.08, 0.08, 0):
                x = w * (0.5 + (shift if along_y else 0)) - dx * length / 2
                y = d * (0.5 + (0 if along_y else shift)) - dy * length / 2
                end = [x + dx * length, y + dy * length]
                axis = sh.LineString([(x, y), end])
                strip = axis.buffer(3.6, cap_style="square")
                if not dry.covers(strip) or not axis.crosses(ways):
                    continue
                stations = np.linspace(0, length, math.ceil(length) + 1)
                u, v = x + dx * stations, y + dy * stations
                margin = np.full(len(stations), 1.6)
                margin[[0, -1]] = 3.2
                ok = sh.covers(
                    clear, sh.box(u - margin, v - margin, u + margin, v + margin)
                )
                if not (ok[0] and ok[-1]):
                    continue
                path = _chain(length, ok)
                if not path:
                    continue
                return strip, dict(
                    startM=[x, y],
                    endM=end,
                    endpoints=[link["from"], link["to"]],
                    piersM=path,
                    heightM=min(22, h - 0.2, max(9.5, length * 0.075)),
                    crossings=len(sh.get_parts(axis.intersection(ways))),
                )
    require(False, "引水渠缺少连续干地或无可用桥墩位置，请调整街宽、街距或水岸位置")


def mesh(route):
    """Build in a local frame with the channel running along +X."""
    m = Mesh()
    path, h = route["piersM"], route["heightM"]
    deck = h - 1.65
    spring = max(5.2, deck * 0.49)
    for x in path:
        m.box("stone", (x, 0, 0.36), (2.9, 3.1, 0.72))
        m.box("limestone", (x, 0, deck / 2), (2, 2.5, deck))
        m.box("stone", (x, 0, spring - 0.24), (2.5, 2.85, 0.48))
    for a, b in zip(path, path[1:]):
        half = (b - a) / 2 - 1
        rise = min(half, deck - spring - 0.65)
        cx = (a + b) / 2
        edge = [
            (
                cx - half * math.cos(i * math.pi / 14),
                spring + rise * math.sin(i * math.pi / 14),
            )
            for i in range(15)
        ]
        for i, ((x, z), (u, v)) in enumerate(zip(edge, edge[1:])):
            m.profile("limestone", [(x, z), (u, v), (u, deck), (x, deck)], 0, 2.4)
            m.profile(
                "stone" if i % 2 else "ivory",
                [(x, z), (u, v), (u, v + 0.52), (x, z + 0.52)],
                0,
                2.62,
            )
    length = path[-1]
    m.box("stone", (length / 2, 0, deck + 0.34), (length, 3, 0.68))
    m.box("water", (length / 2, 0, deck + 0.89), (length - 5, 1.86, 0.42))
    for sign in (-1, 1):
        m.box(
            "limestone", (length / 2, 1.2 * sign, deck + 1.14), (length - 5, 0.54, 0.94)
        )
    for x in (0, length):
        m.box("stone", (x, 0, (deck + 0.68) / 2), (5.8, 5.8, deck + 0.68))
        m.box("water", (x, 0, deck + 0.89), (5, 5, 0.42))
        for sign in (-1, 1):
            m.box("limestone", (x, 2.7 * sign, deck + 1.15), (5.8, 0.4, 1))
        outer = -1 if x == 0 else 1
        for side in (-1, 1):
            m.box(
                "limestone",
                (x - 2.7 * outer, 1.985 * side, deck + 1.15),
                (0.4, 1.03, 1),
            )
        m.box("limestone", (x + 2.7 * outer, 0, deck + 1.15), (0.4, 5, 1))
    return m
