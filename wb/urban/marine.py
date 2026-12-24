"""Static modular pontoons. ENU metres, deck datum 0, waterline -4.5."""

from wb.common import fields, number, require

from . import layout
from .forms import Shapes

BRIEF = """ 本项目是海上浮台群，无陆地、地面公路或河道。civic 四项均为 false。只列单体 building 地标，各平台、栈桥和水道交给 B/D，不列作地标。不同用途由分区负责，保留能源和中心等具名设施。未指定时场地宽深宜为最大建筑边长的六倍以上，建议目标覆盖率0.22至0.30。"""
GUIDE = """设计海上浮台阵列和通航水道。仅输出 {"columns":3,"rows":3,"channelM":24,"walkM":5}。行列各2至4，水道宽12至60米，步行栈桥宽3至8米。对照场地规模及地标外廓计算尺寸，中央地标优先奇数行列。"""


def plan(p, ds, request):
    fields(request, "columns rows channelM walkM")
    nx, ny, gap, width = (request[k] for k in ("columns", "rows", "channelM", "walkM"))
    require(
        all(type(n) is int and 2 <= n <= 4 for n in (nx, ny))
        and number(gap, 12, 60)
        and number(width, 3, 8),
        "请核对平台行列、水道和步行栈桥宽度",
    )
    w, d, _ = p["size"]
    dx, dy = w / nx, d / ny
    require(min(dx, dy) - gap >= 30, "单座浮台宽深至少30米，请减少行列或水道宽度")

    # Reserve a shared clear channel between every pair of strips. Distribute
    # only surplus width, giving larger districts and the core more room.
    def strips(total, n, axis):
        spare = total - n * (30 + gap)
        weights = [1.45 if 2 * i == n - 1 else 1 for i in range(n)]
        for district in ds:
            i = min(n - 1, int(district["center"][axis] * n / 100))
            weights[i] += 0.55 * district["plot"]
        pos = gap / 2
        for weight in weights:
            end = pos + 30 + spare * weight / sum(weights)
            yield pos, end
            pos = end + gap

    decks = []
    links = []
    for j, (y, v) in enumerate(strips(d, ny, 1)):
        for i, (x, u) in enumerate(strips(w, nx, 0)):
            decks.append([x, y, u, v])
            idx = len(decks) - 1
            if i:
                links.append([idx - 1, idx])
            if j:
                links.append([idx - nx, idx])
    fixed, space = layout.reserve(p, decks)
    lots = layout.parcels(space, p, ds)
    require(lots, "浮台没有常规建筑空间，请减少平台数")
    net = dict(decksM=decks, links=links, walkM=width, waterlineM=-4.5, channelM=gap)
    return net, fixed, lots


def mesh(net, size):
    m = Shapes()
    w, d, _ = size
    m.block("water", w / 2, d / 2, net["waterlineM"] - 0.5, w, d, 1)
    for x, y, u, v in net["decksM"]:
        a, b = (x + u) / 2, (y + v) / 2
        w, d = u - x, v - y
        m.block("navy", a, b, -3.35, w - 2, d - 2, 5.1)
        m.block("steel", a, b, -0.55, w, d, 0.5)
        m.block("silver", a, b, -0.15, w, d, 0.3)
        for side in (-1, 1):
            m.block("ochre", a, b + side * (d / 2 - 0.55), -0.8, w, 1.1, 1.1)
            m.block("ochre", a + side * (w / 2 - 0.55), b, -0.8, 1.1, d - 2.2, 1.1)
            for t in (-0.34, 0, 0.34):
                m.block(
                    "iron", a + w * t, b + side * (d / 2 - 0.85), -2.48, 2.3, 1.7, 2.25
                )
                m.block(
                    "iron", a + side * (w / 2 - 0.85), b + d * t, -2.48, 1.7, 2.3, 2.25
                )
    for i, j in net["links"]:
        x, y, u, v = net["decksM"][i]
        X, Y, _, _ = net["decksM"][j]
        along = X > u
        a, b = ((u + X) / 2, (y + v) / 2) if along else ((x + u) / 2, (v + Y) / 2)
        length, width = net["channelM"], net["walkM"]
        m.block(
            "paving",
            a,
            b,
            -0.32,
            length if along else width,
            width if along else length,
            0.64,
        )
        for sign in (-1, 1):
            q = sign * (width / 2 - 0.14)
            cx, cy = (a, b + q) if along else (a + q, b)
            m.block(
                "steel",
                cx,
                cy,
                0.92,
                length if along else 0.18,
                0.18 if along else length,
                0.18,
            )
            n = max(2, round(length / 3))
            for k in range(n):
                t = length * ((k + 0.5) / n - 0.5)
                m.block(
                    "steel",
                    cx + (t if along else 0),
                    cy + (0 if along else t),
                    0.42,
                    0.2,
                    0.2,
                    0.84,
                )
    return m


def inspect(scene):
    cfg = scene.data["settings"]
    net = cfg["parametric"]["marine"]
    decks = net["decksM"]
    connected = {0}
    for _ in decks:
        for i, j in net["links"]:
            if i in connected or j in connected:
                connected.update((i, j))
    require(connected == set(range(len(decks))), "孤立浮台未接入栈桥")
    supported = 0
    for obj in scene.data["objects"]:
        if obj["kind"] not in ("item_landmark", "item_tower"):
            continue
        tr = obj["transform"]
        x, y, z = tr["translationM"]
        w, d, _ = tr["scale"]
        require(
            z == 0
            and any(
                a <= x - w / 2 and b <= y - d / 2 and x + w / 2 <= c and y + d / 2 <= e
                for a, b, c, e in decks
            ),
            obj["id"] + " 不在浮台内",
        )
        supported += 1
    return dict(
        platforms=len(decks),
        connected=len(connected),
        walkways=len(net["links"]),
        supportedBuildings=supported,
        channelM=net["channelM"],
        underpassM=round(-0.64 - net["waterlineM"], 2),
    )
