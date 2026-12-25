"""StreetGrade-1. Signed metres along +X or +Y. Plots and junction remain level."""

from math import floor

VERSION = "StreetGrade-1"
GUIDE = """ riseM 必须按正向终点减起点的高程填有符号米数，区间 -8 至 8。向东、向北下坡为负值，向西、向南下坡为正值。即使只有一对相向地块，坡路也要有非零升降。原文没有纵坡、坡地或高差要求时取0，不要把平面斜向等同于上坡。"""


def reserve(street, p, along, minimum, height):
    """Use both approaches as ramps, even for one pair of opposite lots."""
    delta = street["riseM"]
    if not delta or street.get("profileVersion") != VERSION:
        return 0.0, 0.0
    available = max(0.0, along - minimum) / 2
    # 4 m gaps are already reserved between terraces. Do not stretch small
    # parcels merely to match an implausibly steep or long suggested hill.
    reach = min(10, max(4, abs(delta) * 5))
    if p["fixedSite"]:
        reach = min(reach, available)
        delta = max(-height, min(height, delta)) if height > 0 else 0
    if reach < 0.1:
        reach = 0.0
    return reach, delta


def profile(street, shelves, reach, delta, length):
    """Round down once. Interpolate heights by ramp run, excluding plateaux."""
    segments = [[s[1], t[0]] for s, t in zip(shelves, shelves[1:])]
    if reach:
        segments.insert(0, [shelves[0][0] - reach, shelves[0][0]])
        segments.append([shelves[-1][1], shelves[-1][1] + reach])
    run = sum(b - a for a, b in segments)
    magnitude = floor(1000 * min(abs(delta), run * 0.10) + 1e-7) / 1000
    rise = -magnitude if delta < 0 else magnitude
    base = 0.125 + max(0, -rise)
    z = base
    points = [[0, base]]
    for a, b in segments:
        if a > points[-1][0] + 1e-7:
            points.append([a, z])
        z += (b - a) * rise / run
        points.append([b, z])
    if length > points[-1][0] + 1e-7:
        points.append([length, z])
    # Match Mesh.add positions before placing buildings, props and trees.
    points = [[u, round(h, 6)] for u, h in points]
    for row in shelves:
        row[2] = next(h for u, h in reversed(points) if u <= row[0] + 1e-7)
    return dict(
        version=VERSION,
        requestedM=street["riseM"],
        riseM=rise,
        pointsM=points,
        rampRunM=run,
        limited=abs(rise - street["riseM"]) > 1e-6,
    )
