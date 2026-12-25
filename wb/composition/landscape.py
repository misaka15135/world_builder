"""Landscape-1. ENU metres. Straight waterways and transverse graded routes."""

import re
from math import ceil, sin

from wb.common import fields, number, require, uid
from wb.geometry import validate_mesh
from wb.parametric.kit import Mesh
from wb.scene import solids

EXAMPLE = "设计一座 160×120×24 米的丘陵大学城，南北向河道，东西向道路经一座高架桥连通两岸，桥面离地 3 米，保留两侧山坡。东岸地标为一座 22×16×10 米的双层学院图书馆，用书卷纹章装饰入口。必须委派每层细分房间，一层接待室和档案室，二层研究室和藏书室，档案区交给下级继续细化。西岸四栋 10×9×8 米双层宿舍只做外观。建筑均用 Blender 建造。独立原型仅图书馆和宿舍两类，山坡、河道和道路桥梁均由场地规划负责。"
SITE = """你是 B 地形规划师，给出 {"surface":"grass","wall":"none","terrain":{"axis":"y","center":50,"waterM":10,"reliefM":5}}。
axis 为河道流向 y 南北或 x 东西，横向中心百分数 center 在30到70。waterM 水面宽0或3米至横向宽度的22%，无河取0。两岸外缘起伏 reliefM 为0至场高的60%。除非要求平坦，保留地形起伏。河道带坡岸，建筑台地高程0。surface 可选 grass sand slabs concrete。"""
ROUTES = """你是 D 跨区域连接规划师，在 B 的岸线和可建台地之间规划贯通道路。只给 {"routes":[{"at":50,"widthM":6,"liftM":3}]}。0至4条互不相交的道路，均垂直河道贯穿整幅。at 是沿河道轴正方向的百分数(10至90)。宽度3至12米。liftM 是桥面比路面抬高的米数，0为平路或平桥，高架至少1米，至多场高减2和横向跨度的6%两者最小值。相邻路边间隔至少1m。不要遗漏用户要求的道路或桥。"""
DESIGN = """你是跨区构建 E，统筹道路、坡道和桥跨，同一线路两岸不得各建一遍。接口及净宽不可变。根据风格选构造，返回 {"deck":"slate","rail":"brass","spacingM":3,"markings":true}。deck 选 road slate stone paving，rail 选 iron steel brass stone，栏杆间距2至5米，markings 为是否制作道路虚线。"""


def dimensions(p, t):
    w, d, h = p["size"]
    return (w, d, h) if t["axis"] == "y" else (d, w, h)


def validate_site(r, p):
    fields(r, "surface wall terrain")
    t = r["terrain"]
    fields(
        t,
        "axis center waterM reliefM"
        + (" bankCover" if "riverService" in p and "bankCover" in t else ""),
    )
    require(
        t.get("bankCover", "clear") in ("clear", "rush", "gravel"),
        "自然护岸选 rush、gravel 或 clear",
    )
    w, d, h = dimensions(p, t)
    require(
        r["wall"] == "none"
        and r["surface"] in ("grass", "sand", "slabs", "concrete")
        and t["axis"] in ("x", "y")
        and number(t["center"], 30, 70)
        and (number(t["waterM"], 3, w * 0.22) or number(t["waterM"], 0, 0))
        and number(t["reliefM"], 0, h * 0.6),
        "地形范围超限",
    )
    if "riverService" in p:
        from . import passage

        passage.site(p, t)
    return r


def road_limits(text):
    """Landscape-1 uses the axis perpendicular to the direction of travel."""
    blocked, required = set(), set()
    ban = False
    pattern = re.compile(
        r"(?P<neg>不要|不需要|禁止|不允许|不应|不能|不|没有|无需|无|取消|去掉|避免)?"
        r"(?:设置|修建|铺设|添加|生成|建造|保留|规划|修|铺|建|设|有|加|含)?"
        r"(?:任何|一条|一段)?(?P<dir>东西|南北)?(?:走向|方向|向)?"
        r"(?:的|贯通|跨区|高架|主干|城市|主|双向|四车道){0,4}"
        r"(?P<type>道路|大街|大道|公路|车道|路网|路|桥梁|桥)"
    )
    for m in pattern.finditer(text):
        direction = m["dir"]
        if direction:
            (blocked if m["neg"] else required).add("y" if direction == "东西" else "x")
        elif m["neg"] and not m["type"].startswith("桥") and "高架" not in m[0]:
            ban = True
    ban |= bool(re.search(r"\b(?:no|without)\s+(?:any\s+)?roads?\b", text, re.I))
    limits = dict(ban=ban, blocked=blocked, required=required)
    if re.search(
        r"(?:不要|不需要|禁止|不允许|不应|不能|不|没有|无需|无|取消|去掉|避免)(?:设置|修建|建设|建造|修|架设|架|建|有|设)?(?:任何|一座)?(?:跨河|过河)?桥(?:梁)?(?!头|旁|下)|\b(?:no|without)\s+(?:any\s+|a\s+)?bridges?\b",
        text,
        re.I,
    ):
        limits["bridgeBan"] = True
    return limits


def transverse_axes(text):
    return road_limits(text)["required"]


def basic_site(p, text):
    """Propose a conservative strip within the same site for B's review."""
    water = 6 if re.search(r"河|水道|溪流|river|canal", text, re.I) else 0
    relief = (
        min(2, p["size"][2] * 0.4)
        if re.search(r"山坡|丘陵|起伏|坡地|hill", text, re.I)
        else 0
    )
    axis = "x" if re.search(r"东西(?:走向|向)?(?:的)?(?:运河|河|溪)", text) else "y"
    if service := p.get("riverService"):
        axis = service["axis"]
        water = 6
    terrain = dict(axis=axis, center=50, waterM=water, reliefM=relief)
    label = (
        "采用草地，"
        + ("中央河宽 6 米" if water else "无水道")
        + f"，边缘起伏 {relief:g} 米"
    )
    return label, dict(surface="grass", wall="none", terrain=terrain)


def directional_site(run, p, site, text):
    """Terrain is parameterised along water; road links run across that axis."""
    axes = transverse_axes(text)
    if len(axes) != 1:
        return site
    expected = axes.pop()
    t = site["terrain"]
    if t["axis"] == expected:
        return site
    adjusted = dict(site, terrain=dict(t, axis=expected))
    validate_site(adjusted, p)
    run.log(
        "local_repair",
        reason="B 的横向路线与指定道路方向不同",
        change="按用户要求调整线路坐标轴并交 D 重新布置",
    )
    return adjusted


def connect(run, p, site, text, propose):
    t = site["terrain"]
    w, d, h = dimensions(p, t)
    limits = road_limits(text)
    explicit = bool(limits["required"])
    intent = getattr(run, "intent", None) or {}
    banned = limits["ban"] or intent.get("network") == "forbidden"
    modes = {link["mode"] for link in intent.get("links", [])}
    if limits.get("bridgeBan") and t["waterM"]:
        require(not explicit, "明确要求贯通横向车道又禁桥，当前河道不支持隧道")
        run.log("route_policy", reason="禁桥，保留水路和岸内场地", axis=t["axis"])
        return []
    if (
        not explicit
        and intent.get("network") == "optional"
        and modes
        and not modes.intersection({"road", "span"})
    ):
        run.log("route_policy", reason="连接需求不含地面车行或跨区桥梁", axis=t["axis"])
        return []
    blocked = t["axis"] in limits["blocked"]
    require(not (explicit and (banned or blocked)), "道路方向与禁路要求冲突，请核对")
    if banned or blocked:
        run.log("route_policy", reason="排除公路或该方向跨区路线", axis=t["axis"])
        return []

    def check(r):
        fields(r, "routes")
        routes = r["routes"]
        require(isinstance(routes, list) and len(routes) <= 4, "道路上限四条")
        if explicit:
            require(routes, "明确要求的跨区路线不可遗漏")
        spans = []
        for road in routes:
            fields(road, "at widthM liftM")
            require(
                number(road["at"], 10, 90)
                and number(road["widthM"], 3, 12)
                and number(road["liftM"], 0, min(h - 2, w * 0.06))
                and (not road["liftM"] or road["liftM"] >= 1),
                "道路或抬高量无效",
            )
            require(not limits.get("bridgeBan") or not road["liftM"], "明确禁止架桥")
            y = road["at"] * d / 100
            a, b = y - road["widthM"] / 2, y + road["widthM"] / 2
            require(
                0 <= a < b <= d and all(a >= hi + 1 or b <= lo - 1 for lo, hi in spans),
                "路线越界或重叠",
            )
            spans.append((a, b))
        return routes

    route = explicit or re.search(
        r"道路|公路|大街|大道|主干道|桥|road|bridge", text, re.I
    )
    lift = (
        min(3, w * 0.05, h - 2)
        if route and re.search(r"高架|立交|viaduct", text, re.I)
        else 0
    )
    default = [dict(at=50, widthM=4, liftM=lift)] if route else []
    label = (
        (
            "中央设置一条 4 米宽的"
            + ("东西向" if t["axis"] == "y" else "南北向")
            + f"道路，桥面抬高 {lift:g} 米"
        )
        if route
        else "保留场地，不加跨区路线"
    )
    return propose(
        run,
        "D",
        "propose",
        ROUTES,
        dict(intent=text, terrain=t, crossM=w, alongM=d, heightM=h),
        check,
        recovery_title="D · 跨区线路",
        default=(label, dict(routes=default)),
    )


def seed_banks(site, seed):
    """Randomise bank width and ridge harmonics without altering the negotiated channel."""
    import random

    rng = random.Random(seed)
    t = site["terrain"]
    controls = dict(
        version="Bank-1",
        seed=seed,
        edgeRatio=round(rng.uniform(0.085, 0.13), 5),
        waves=[
            round(rng.uniform(a, b), 4)
            for a, b in [(7, 15), (15, 26), (0, 6.28), (0, 6.28)]
        ],
    )
    return dict(site, terrain=dict(t, bankProfile=controls))


def bands(p):
    t = p["terrain"]
    w, d, h = dimensions(p, t)
    mid = w * t["center"] / 100
    half = t["waterM"] / 2
    bank = half + 1.5 if half else 0
    return (
        w,
        d,
        h,
        mid,
        half,
        bank,
        w * t.get("bankProfile", {}).get("edgeRatio", 0.105) if t["reliefM"] else 0,
    )


def reserved(p):
    w, d, h, mid, half, bank, edge = bands(p)

    def rect(a, b, c, e):
        return [a, b, 0, c, e, h] if p["terrain"]["axis"] == "y" else [b, a, 0, e, c, h]

    if edge:
        yield rect(0, 0, edge, d)
        yield rect(w - edge, 0, w, d)
    if half:
        yield rect(mid - bank, 0, mid + bank, d)
    for at in p.get("ferryAt", []):
        y = d * at / 100
        yield rect(mid - half - 5.65, y - 3, mid + half + 5.65, y + 3)
    for r in p["routes"]:
        y = d * r["at"] / 100
        v = r["widthM"] / 2
        yield rect(0, y - v, w, y + v)


def strip(m, col, a, b, y0, y1, lo, hi, base, base2=None):
    # Sloped closed prism. Both ends share the next segment's cross-section.
    if base2 is None:
        base2 = base
    m.add(
        col,
        [
            (a, y0, base),
            (b, y0, base2),
            (b, y1, base2),
            (a, y1, base),
            (a, y0, lo),
            (b, y0, hi),
            (b, y1, hi),
            (a, y1, lo),
        ],
        [
            (0, 2, 1),
            (0, 3, 2),
            (4, 5, 6),
            (4, 6, 7),
            (0, 1, 5),
            (0, 5, 4),
            (1, 2, 6),
            (1, 6, 5),
            (2, 3, 7),
            (2, 7, 6),
            (3, 0, 4),
            (3, 4, 7),
        ],
    )


def ground(world, p, palette):
    w, d, h, mid, half, bank, edge = bands(p)
    m = Mesh()
    land = (
        p["groundCover"] if p["groundCover"] in ("sand", "grass") else palette["floor"]
    )
    if half:
        strip(m, land, 0, mid - bank, 0, d, 0, 0, -1.6)
        strip(m, land, mid + bank, w, 0, d, 0, 0, -1.6)
        strip(m, "stone", mid - bank, mid - half, 0, d, 0, -1.2, -1.6)
        strip(m, "stone", mid + half, mid + bank, 0, d, -1.2, 0, -1.6)
        strip(m, "sand", mid - half, mid + half, 0, d, -1.2, -1.2, -1.6)
        if "riverService" in p:
            from . import passage

            passage.revetment(m, p)
        river = Mesh()
        strip(river, "water", mid - half, mid + half, 0, d, -0.35, -0.35, -1.2)
        put(world, p, river, "river", "贯通河道")
    else:
        strip(m, land, 0, w, 0, d, 0, 0, -0.4)
    put(world, p, m, "floor", "可建台地与河床")
    if edge:
        # Closed hillside sections, cut back at both ends of every road.
        gaps = [(0, 0), (d, d)]
        for r in p["routes"]:
            y = d * r["at"] / 100
            gaps.append((y - r["widthM"] / 2, y + r["widthM"] / 2))
        gaps.sort()
        for side in (0, 1):
            hills = Mesh()
            for (_, a), (b, _) in zip(gaps, gaps[1:]):
                if b - a < 0.1:
                    continue
                hillside(
                    hills,
                    w,
                    edge,
                    side,
                    a,
                    b,
                    p["terrain"]["reliefM"],
                    land,
                    h,
                    p["terrain"].get("bankProfile"),
                )
            put(world, p, hills, "hillside", "坡地")


def hillside(mesh, w, edge, side, a, b, relief, land, ceiling, profile=None):
    # A single watertight triangulated height field with a skirt and bottom.
    f, g, ph, qh = profile["waves"] if profile else (12, 20, 0, 0)
    nx, ny = 9, min(80, max(5, ceil((b - a) / 2.2)))
    points = []
    faces = []

    def index(i, j):
        return j * (nx + 1) + i

    for j in range(ny + 1):
        for i in range(nx + 1):
            u, v = i / nx, j / ny
            x, y = (w - edge if side else 0) + u * edge, a + v * (b - a)
            r = u if side else 1 - u
            ridge = (
                0.65
                + 0.18 * sin(f * v + r * 4 + side + ph)
                + 0.13 * sin(g * v - r * 5 + qh)
            )
            fade = min(1, 5 * v, 5 * (1 - v))
            z = 0.012 + (relief - 0.012) * r**0.84 * ridge * fade
            points.append((x, y, z))
            if i and j:
                q = index(i - 1, j - 1)
                faces.extend([(q, q + 1, q + nx + 2), (q, q + nx + 2, q + nx + 1)])
    border = (
        [index(i, 0) for i in range(nx)]
        + [index(nx, j) for j in range(ny)]
        + [index(i, ny) for i in range(nx, 0, -1)]
        + [index(0, j) for j in range(ny, 0, -1)]
    )
    origin = len(points)
    points.extend((points[k][0], points[k][1], 0) for k in border)
    middle = len(points)
    points.append(((w - edge if side else 0) + edge / 2, (a + b) / 2, 0))
    for i, t in enumerate(border):
        j = (i + 1) % len(border)
        u = border[j]
        faces.extend(
            [
                (origin + i, origin + j, u),
                (origin + i, u, t),
                (middle, origin + j, origin + i),
            ]
        )
    mesh.add("olive" if land == "grass" else land, points, faces)
    if land != "grass" or min(edge, (b - a) / ny) < 1.5:
        return
    # The trunks share sampled surface vertices, leaving route mouths open.
    for j in range(2, ny - 1, 2):
        i = 2 + (j * 7 + side) % 6
        x, y, z = points[index(i, j)]
        scale = min((ceiling - z) / 4, edge / 6, 0.84 + 0.28 * sin(j * 4.1))
        if scale < 0.35:
            continue
        mesh.rod("walnut", [x, y, z], [x, y, z + scale], 0.13 * scale, 8)
        for k, (low, high, r1, r2) in enumerate(
            [(1, 1.9, 0.98, 0.54), (1.9, 2.8, 0.82, 0.34), (2.8, 4, 0.56, 0.025)]
        ):
            mesh.rod(
                ("pine", "leaf", "pine")[k],
                [x, y, z + low * scale],
                [x, y, z + high * scale],
                r1 * scale,
                9,
                r2 * scale,
            )


def pack(p, m, key, namespace):
    if p["terrain"]["axis"] == "x":
        for blocks in m.blocks.values():
            for xyz, f, n in blocks:
                xyz[:, [0, 1]] = xyz[:, [1, 0]]
                n[:, [0, 1]] = n[:, [1, 0]]
                f[:, [1, 2]] = f[:, [2, 1]]
    pair = m.pack(key, namespace)
    solids(pair[0].mesh, validate_mesh(pair[0].mesh, len(pair[1])))
    return pair


def put(world, p, m, kind, name):
    key = "network_" + kind + str(world.count[kind])
    pair = pack(p, m, key, world.namespace)
    world.define(key, m)
    world.ready[key] = pair
    return world.put(key, [0, 0, 0], "site", kind=kind, name=name)


def build(run, root, world, p, text, propose, ids):
    if not ids:
        return
    task = run.delegate(root, "跨区道路与桥梁", ids.values(), root.layout)

    style = design_link(run, task, p, text, propose)
    w, d, h, mid, half, bank, edge = bands(p)
    changes = {}
    links = []
    for i, r in enumerate(p["routes"]):
        y = d * r["at"] / 100
        v = r["widthM"] / 2
        lift = r["liftM"]
        top = lift + 0.14
        # Piers rest on dry land. No support may intrude into the waterway.
        radius = bank + 1 if half else w * 0.08
        a, b = mid - radius, mid + radius
        ramp = min(lift * 7, a * 0.89, (w - b) * 0.89)
        start, end = a - ramp, b + ramp
        road = Mesh()
        bridge = Mesh()
        segments = [
            (0, start, 0.14, 0.14),
            (start, a, 0.14, top),
            (a, b, top, top),
            (b, end, top, 0.14),
            (end, w, 0.14, 0.14),
        ]
        for j, (x0, x1, z0, z1) in enumerate(segments):
            if x1 - x0 < 0.001:
                continue
            central = j == 2 and (half or lift)
            m = bridge if central else road
            strip(m, style["deck"], x0, x1, y - v, y + v, z0, z1, z0 - 0.14, z1 - 0.14)
            if style["markings"]:
                n = min(160, max(1, ceil((x1 - x0) / 4)))
                for k in range(n):
                    u, t = (k + 0.2) / n, (k + 0.8) / n
                    z, l = z0 + (z1 - z0) * u, z0 + (z1 - z0) * t
                    strip(
                        m,
                        "ivory",
                        x0 + (x1 - x0) * u,
                        x0 + (x1 - x0) * t,
                        y - 0.06,
                        y + 0.06,
                        z + 0.01,
                        l + 0.01,
                        z,
                        l,
                    )
            if central or z0 != z1:
                n = min(256, max(1, ceil((x1 - x0) / style["spacingM"])))
                for s in (-1, 1):
                    yy = y + s * (v - 0.14)
                    strip(
                        m,
                        style["rail"],
                        x0,
                        x1,
                        yy - 0.07,
                        yy + 0.07,
                        z0 + 1.04,
                        z1 + 1.04,
                        z0 + 0.93,
                        z1 + 0.93,
                    )
                    for k in range(n):
                        f = (k + 0.5) / n
                        x = x0 + (x1 - x0) * f
                        z = z0 + (z1 - z0) * f
                        dz = 0.06 * (z1 - z0) / (x1 - x0)
                        strip(
                            m,
                            style["rail"],
                            x - 0.06,
                            x + 0.06,
                            yy - 0.06,
                            yy + 0.06,
                            z + 0.93 - dz,
                            z + 0.93 + dz,
                            z - dz,
                            z + dz,
                        )
                        if j != 2:
                            strip(
                                m,
                                "stone",
                                x - 0.15,
                                x + 0.15,
                                yy - 0.1,
                                yy + 0.1,
                                z - 0.14 - 2.5 * dz,
                                z - 0.14 + 2.5 * dz,
                                0,
                            )
        if lift:
            for x in (a + 0.45, b - 0.45):
                bridge.box("stone", [x, y, lift / 2], [0.7, 2 * v - 0.4, lift])
        link = dict(
            axis="x" if p["terrain"]["axis"] == "y" else "y",
            offsetM=y,
            spanM=[a, b],
            deckM=top,
            regions=["west", "east"]
            if p["terrain"]["axis"] == "y"
            else ["south", "north"],
        )
        for kind, m in (("road", road), ("bridge", bridge)):
            if not m.blocks:
                continue
            key = kind + "_" + str(i + 1)
            ident = ids[key]
            pair = pack(p, m, key, world.namespace)
            world.ready[key] = pair
            changes[ident] = pair[0].id
            link[kind] = ident
        links.append(link)
    run.deliver(task, task.brief(), changes, uid())
    return dict(version="Landscape-1", style=style, links=links)


def reserve(world, p):
    ids = {}
    for i, r in enumerate(p["routes"]):
        for kind in ("road", "bridge"):
            if kind == "bridge" and not (p["terrain"]["waterM"] or r["liftM"]):
                continue
            key = kind + "_" + str(i + 1)
            world.define(key, None)
            ids[key] = world.put(
                key,
                [0, 0, 0],
                "site",
                kind=kind,
                name=("贯通道路" if kind == "road" else "跨区桥梁") + str(i + 1),
            )
    return ids


def design_link(run, task, p, text, propose):
    def check(r):
        fields(r, "deck rail spacingM markings")
        require(
            r["deck"] in ("road", "slate", "stone", "paving")
            and r["rail"] in ("iron", "steel", "brass", "stone")
            and number(r["spacingM"], 2, 5)
            and type(r["markings"]) is bool,
            "道路构造无效",
        )
        return r

    return propose(
        run,
        "E",
        "build",
        DESIGN,
        dict(intent=text, terrain=p["terrain"], routes=p["routes"]),
        check,
        task,
        recovery_title="E · 道路与桥梁构造",
        default=(
            "保留线路宽度和高程，采用石板路面、铁栏杆及路面标线",
            dict(deck="slate", rail="iron", spacingM=3, markings=True),
        ),
    )
