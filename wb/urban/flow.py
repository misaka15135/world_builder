"""Urban-1. District E agents design local tools; the supervisor reviews actual pixels."""

import math
import random

from wb.common import Invalid, canonical, digest, require, uid
from wb.composition import landscape
from wb.composition.flow import propose
from wb.parametric.kit import World
from wb.scene import SceneCheck
from wb.tasks import parallel

from . import (
    civic,
    civil,
    density,
    envelope,
    forms,
    highland,
    layout,
    observer,
    plan,
    quality,
    relief,
    terraces,
)

STREET_SIZE = {
    "lamp": [1.8, 0.65, 5.5],
    "flag": [1, 0.6, 4],
    "tree": [1.9, 1.9, 5.2],
    "car": [4.4, 1.85, 1.48],
    "bus": [8.4, 2.1, 3.2],
    "booth": [2.7, 1.8, 3.1],
    "bench": [1.8, 0.65, 1.05],
    "bike": [1.6, 0.7, 1.3],
}


def furniture(w, p, blocks, kit, fixed, seed):
    rng = random.Random(seed)
    street = w.group("group_street", "沿街设施与交通")

    def put(k, x, y, size, body, accent, angle=0, name=None, kind=None):
        if k not in w.catalog:
            w.define(k, forms.feature(k))
        return w.put(
            k,
            [x, y, 0],
            street,
            yaw=angle,
            scale=size,
            colors=dict(body=body, light=accent),
            name=name
            or dict(
                lamp="路灯",
                car="轿车",
                tree="行道树",
                bus="巴士",
                bike="机车",
                bench="长凳",
                flag="灯箱",
                booth="街角售亭",
            )[k],
            kind=kind or "item_" + k,
        )

    for a, x, y, _ in fixed:
        if a["type"] != "building":
            put(
                a["type"],
                x,
                y,
                a["size"],
                a["finish"],
                kit["accent"],
                name=a["name"],
                kind="item_focus_" + a["type"],
            )
    total = sum((c - a + d - b) * 2 for a, b, c, d in blocks)
    interval = max(kit["spacingM"], total / 520)
    W, D, _ = p["size"]
    for x, y, u, v in blocks:
        for horizontal, side, lo, hi, sign, length in [
            (True, y, x, u, 1, D),
            (True, v, x, u, -1, D),
            (False, x, y, v, 1, W),
            (False, u, y, v, -1, W),
        ]:
            if side <= 0 or side >= length:
                continue
            n = max(1, int((hi - lo - 5) / interval))
            for j in range(n):
                k = rng.choice(kit["kit"])
                size = STREET_SIZE[k]
                car = k in ("car", "bus")
                if (hi - lo - 5) / n < size[0] + 0.2:
                    continue
                cross = side + sign * (-1.28 if car else 1.35)
                along = lo + 2.5 + (hi - lo - 5) * (j + 0.5) / n
                body = (
                    rng.choice(["teal", "silver", "red", "gray", "ivory"])
                    if car
                    else "walnut"
                    if k in ("bench", "tree")
                    else "iron"
                )
                a, b = (along, cross) if horizontal else (cross, along)
                put(
                    k,
                    a,
                    b,
                    size,
                    body,
                    kit["accent"],
                    (0 if horizontal else math.pi / 2) + (math.pi if sign < 0 else 0),
                )


def build(run, source, fixed, lots, blocks, styles, street, adjust, seed, cache, first):
    p = source["plan"]
    ds = source["districts"]
    w = World(p["name"], p["size"], "室外 · 多分区街网")
    w.namespace = "compose"
    w.night = p["night"]
    pads = {}
    surface = None
    net = source.get("relief")
    dense = net and net.get("districtVersion")
    settlement = source.get("settlement")
    if settlement:
        w.description = "室外 · 步行街巷与跨区设施"
        site = w.group("site", "地形与跨区设施")
        w.define(
            "settlement", lambda: civic.terrain(settlement, p["size"], street, seed)
        )
        floor = w.put(
            "settlement",
            [0, 0, 0],
            site,
            name="街巷、桥梁与城防" if settlement["radiusM"] else "街巷与郊野",
            kind="floor",
        )
    elif net and net["version"] == "Relief-2":
        source, surface = highland.drape(source, fixed, adjust)
        net = source["relief"]
        w.description = "室外 · 连续地形与分层路网"
        floor = terraces.begin(
            w,
            net,
            street,
            fixed,
            seed,
            adjust,
            STREET_SIZE,
            source["linkStyle"],
            surface,
            pads,
        )
    elif net:
        w.description = "室外 · 谷地与跨区路网"
        floor = civil.assemble(
            w, p, net, street, fixed, seed, adjust, STREET_SIZE, source["linkStyle"]
        )
    else:
        site = w.group("site", "路网与街坊")
        w.define("streets", lambda: forms.paving(p, blocks, street))
        floor = w.put(
            "streets", [0, 0, 0], site, name="路口、标线与人行道", kind="floor"
        )
        furniture(w, p, blocks, street, fixed, seed)

    def stage(ids, label):
        for key in {w.specs[i][1] for i in ids}:
            if key in cache and key != "terrain":
                w.ready[key] = cache[key]
        assets = w.construct(ids, run.check)
        cache.update(w.ready)
        w.assets.update(assets)
        if run.frame and first:
            run.frame.publish(w, ids, assets, label)

    initial = set(w.specs) - {floor}
    groups = [w.group("group_district" + str(i), d["name"]) for i, d in enumerate(ds)]
    catalog = {}
    landmark = []
    used = set()
    bearings = iter((net or settlement or {}).get("bearingRad", []))
    turns = []
    mix = adjust["mix"]
    per_lot = max(1, 2200000 // max(1, len(lots)))
    if settlement:
        adjust = dict(
            adjust, districtFill=min(1.04, max(0.86, adjust["fill"])), focusScale=0.48
        )
    for index, (i, x, y, width, depth, h, a, j) in enumerate(
        layout.buildings(p, ds, fixed, lots, adjust, seed)
    ):
        run.check()
        style = styles[i]

        def pick(key, sequence, style=style):
            values = style[key]
            return values[sequence % len(values)]

        # Different periods prevent a repeated surface from locking a single silhouette.
        rank = (index + mix + i * 3) % 8

        def variant(k, i=i, pick=pick):
            return (
                pick("masses", k),
                pick("skins", k // 2 + i),
                pick("crowns", k // 3 + k),
            )

        if settlement:
            mass, skin, crown = "slab", "shutters", "gable"
            if not a:
                h = min(h, style["pitchM"] * (2.3 + (rank % 4) * 0.42))
        else:
            mass, skin, crown = variant(rank)
        if a and not settlement:
            for z in range(12):
                mass, skin, crown = variant(index + mix + z)
                if (mass, skin, crown) not in used:
                    break
            if source["focus"]:
                mass, skin, crown, _ = source["focus"][index]
            used.add((mass, skin, crown))
        if not dense and not a and net and net["bankDistancesM"]:
            distance = net["bankDistancesM"][index - len(landmark)]
            scale = 1 - (1 - adjust.get("bankScale", 1)) * max(0, 1 - distance / 45)
            width *= scale
            depth *= scale
        yaw = next(bearings) if (net or settlement) and not a else 0
        z = 0
        if surface:
            if not a:
                factor, shrink = highland.cluster((x, y), adjust, p)
                h = max(4, h * factor)
                if dense:
                    # Scale height at the river, preserve the occupied street frontage.
                    if net["bankDistancesM"]:
                        bank = net["bankDistancesM"][index - len(landmark)]
                        h = max(4, h * min(1, 0.33 + max(0, bank - net["parkM"]) / 68))
                    shrink = 1.0
                yaw, width, depth, turn = highland.orient(
                    surface,
                    x,
                    y,
                    yaw,
                    width * shrink,
                    depth * shrink,
                    lots[index - len(landmark)],
                )
                turns.append(round(turn, 5))
                corners = terraces.pad(x, y, yaw, width, depth)
                rise = float(max(surface(*corners.T)) - min(surface(*corners.T)))
                # Keep deep retaining cuts out of the ridgeline, leaving room for trees.
                slope_scale = min(1, max(0.62, 4.2 / max(0.1, rise)))
                if dense:
                    # Cut across the fall line only. Keep the full contour frontage.
                    slope_scale = max(0.74, min(1, 7.5 / max(0.1, rise)))
                    if depth < width:
                        depth *= slope_scale
                    else:
                        width *= slope_scale
                    slope_scale = 1.0
                width *= slope_scale
                depth *= slope_scale
                h = max(4, h * slope_scale)
            z = terraces.foundation(
                surface, x, y, width, depth, yaw, p["size"][2] - (h if a else 4)
            )
            if not a:
                if dense:
                    h = density.viewshed(
                        x,
                        y,
                        z,
                        width,
                        depth,
                        h,
                        fixed,
                        surface,
                        p["size"],
                        adjust.get("sight", 0.35),
                    )
                h = min(h, p["size"][2] - z)
        floors = max(2, min(32, round(h / style["pitchM"])))
        if not a:
            floors = min((2, 3, 4, 5, 8, 12, 17, 23, 30), key=lambda n: abs(n - floors))
            if floors <= 4 and not settlement:
                if mass in ("shaft", "split", "step", "terrace"):
                    mass = "slab"
                if "gable" in style["crowns"] and rank % 4 != 0:
                    crown = "gable"
                if "shutters" in style["skins"] and rank % 3:
                    skin = "shutters"
        quiet = (
            dense
            and not a
            and any(
                b["type"] == "building"
                and math.hypot(cx - x, cy - y) < max(46, b["size"][2] * 0.84)
                for b, cx, cy, _ in fixed
            )
        )
        ad = (
            not settlement
            and not quiet
            and not a
            and (rank + 0.5) / 8 < style["signRate"] * adjust["lights"]
        )
        lit = round(min(0.86, (0.23 if p["night"] else 0.025) * adjust["lights"]), 2)
        code = (mass, skin, crown, floors, ad, lit, rank)
        variants = (
            source["envelopes"][len(ds) + index if a else i]
            if source.get("envelopes")
            else []
        )
        recipe = variants[rank % len(variants)] if variants else None
        if recipe:
            code = (
                "Envelope-1",
                digest(canonical(recipe))[:16],
                rank % 2,
                min(4, floors),
                3000000 if a else per_lot,
            )
        key = "city_" + digest(canonical(list(code)))[:14]
        if key not in w.catalog:
            if recipe:
                w.define(
                    key,
                    lambda r=recipe, n=floors, m=rank % 2, budget=code[4]: (
                        envelope.budgeted(r, min(n, 4), m, budget)
                    ),
                )
            else:
                w.define(key, lambda code=code: forms.tower(code))
            catalog[key] = list(code)
        body = a["finish"] if a else pick("walls", index + i + mix)
        accent = (
            "warm_window"
            if settlement
            else (
                source["focus"][index][3]
                if a and source["focus"]
                else pick("glow", index // 2 + mix)
            )
        )
        colors = dict(
            wall=body,
            trim=accent if p["night"] else "stone",
            shop=pick("glow", index) if p["night"] and not settlement else "glass",
            sign=pick("glow", index + 1) if p["night"] and not settlement else "bronze",
            window=("warm_window" if index % 3 else accent) if p["night"] else "glass",
            pane="midglass" if p["night"] else "glass",
        )
        if settlement:
            colors.update(
                trim=style["timber"],
                iron=style["timber"],
                window="warm_window" if p["night"] else "glass",
            )
        if quiet and p["night"]:
            colors.update(trim="steel", shop="warm_window", window="warm_window")
        ident = w.put(
            key,
            [x, y, z],
            groups[i],
            scale=[width, depth, h],
            yaw=yaw,
            colors=colors,
            name=a["name"] if a else ds[i]["name"] + "楼 " + str(index + 1),
            kind="item_landmark" if a else "item_tower",
        )
        if surface:
            pads[ident] = (x, y, z, width, depth, yaw)
        if a:
            landmark.append(
                dict(
                    id=ident,
                    name=a["name"],
                    size=a["size"],
                    centerM=[round(x, 2), round(y, 2)],
                    finish=body,
                    form=list(code[:3]) if recipe else [mass, skin, crown],
                )
            )
    if surface:
        net["contourTurnsRad"] = turns
        net["metrics"]["turnedLots"] = sum(abs(t) > 0.01 for t in turns)
    stage([floor], "铺设地形、梯台和路网")
    stage(initial, "布置沿街设施与交通")
    for g, d in zip(groups, ds):
        stage([i for i, (o, _, _) in w.specs.items() if o["parentId"] == g], d["name"])
    scene = w.scene()
    triangles = sum(
        len(w.ready[k][0].mesh["indices"]) // 3 for _, k, _ in w.specs.values()
    )
    require(triangles <= 3000000, "城市展开网格超出300万三角面")
    cfg = scene.data["settings"]
    cfg.update(
        generator=plan.VERSION,
        lighting="night" if p["night"] else "day",
        layoutRef=digest(canonical([source, adjust])),
        limits="城市外观与静态设施，发光材质，无交通模拟",
        parametric=dict(
            source,
            forms=catalog,
            adjust=adjust,
            landmarks=landmark,
            triangles=triangles,
        ),
    )
    return scene


def generate(flow, text):
    run = flow.run
    import secrets

    from . import site

    procedural = getattr(run.model, "terrain_protocol", None) == "Site-1"
    natural = procedural or relief.wants(text)

    def initial(row):
        plan.brief(row)
        if procedural:
            require("civic" in row, "请补充 civic 四个布尔字段")
            civic.check_brief(row, text)
        return row

    p = propose(
        run,
        "A",
        "propose",
        plan.BRIEF.replace("平地", "山水与曲线道路")
        + "。密集山城和复杂立交的大城市通常可安排约220–350栋，覆盖目标0.36–0.43，保留低密度和乡镇需求。"
        + "。山坡、河流、道路、桥梁、立交及绿化由专门的 B/D/跨区 E 负责，不能列入地标。考虑水面和坡地预留合理覆盖率。"
        + (civic.BRIEF if procedural else "")
        if natural
        else plan.BRIEF,
        dict(intent=text),
        initial,
        recovery_title="A · 城市规划",
    )

    def audit(r):
        rows = r["landmarks"]
        result = plan.brief(dict(p, landmarks=rows))
        for kind in {a["type"] for a in p["landmarks"]}:
            require(
                sum(a["count"] for a in rows if a["type"] == kind)
                >= sum(a["count"] for a in p["landmarks"] if a["type"] == kind),
                "复核不能漏掉原清单物品",
            )
        if procedural:
            civic.check_brief(result, text)
        return result

    p = propose(
        run,
        "A",
        "propose",
        plan.AUDIT
        + (" 防御城墙由跨区任务建造，禁止列为地标。" if procedural else "")
        + (
            " 清单只含明确要求的建筑和单体物品。河道、山坡、桥、路、照明、片区全部由 B/D 另行处理，严禁作为地标列入。"
            if natural
            else ""
        ),
        dict(intent=text, initial=p),
        audit,
        alternative=lambda _: p,
    )

    def summary(p):
        labels = {
            "风格": p["style"],
            "目标覆盖": f"{p['coverage']:.0%}",
            "背景": "分区自动布楼，补充路网及沿街设施",
            "时段": "夜景" if p["night"] else "日景",
        }
        for i, a in enumerate(p["landmarks"]):
            labels[f"{i + 1} · {a['name']}"] = (
                f"{a['count']} 件 · "
                + " × ".join(map(str, a["size"]))
                + " m · "
                + dict(
                    north="北侧",
                    south="南侧",
                    west="西侧",
                    east="东侧",
                    center="中央",
                    free="自由",
                    flanks="两侧",
                )[a["zone"]]
            )
        if p.get("civic"):
            c = p["civic"]
            labels["时代与围合"] = (
                ("传统步行街巷" if c["preindustrial"] else "当代街区")
                + (" · 圆形城墙及门楼" if c["roundWall"] else "")
                + (" · 贯穿河道" if c["river"] else "")
            )
        if natural:
            labels["地形与路网"] = "地形 B · 道路 D · 跨区桥梁 E"
        labels["质量复查"] = (
            "发送三视图及同视角对比图给 DeepSeek"
            if natural and getattr(run.model, "vision", False)
            else "三视图发给 DeepSeek"
            if getattr(run.model, "vision", False)
            else "本地像素与文字"
        )
        return dict(p, kind="urban", description=labels)

    from wb.review import review

    p, text = review(flow, text, p, summary, plan.brief)
    intent = p.get("civic", {})
    period = intent.get("roundWall") or intent.get("preindustrial")
    from .handbook import Handbook

    book = (
        Handbook(flow, p, text)
        if getattr(run.model, "architecture_guides", False)
        else None
    )
    ctx = dict(intent=text, brief=p)
    if book:
        ctx.update(sceneGuide=book.scene, zoningGuide=book.zoning)

    def roads(r):
        result = layout.fit_roads(r, p)
        if result[0] != r:
            run.log(
                "road_fit",
                initial=r,
                adjusted=result[0],
                reason="按地标外廓及街坊净宽调整道路",
            )
        return result

    def prepare(role):
        if role == "B":
            return propose(
                run,
                "B",
                "propose",
                (plan.LAND + " 本场步行聚落，普通住宅约1至3层，避免高楼，地标单列。")
                if period
                else plan.LAND,
                ctx,
                lambda r: plan.districts(r, p),
                recovery_title="B · 城市分区",
            )
        return propose(
            run, "D", "propose", plan.ROADS, ctx, roads, recovery_title="D · 街坊与道路"
        )

    extra = {}
    if natural:
        terrain_seed = secrets.randbits(48)

        def choose_site(t):
            if period:
                require(
                    t["kind"]
                    in (
                        ("plain", "hills")
                        if intent["roundWall"]
                        else ("plain", "hills", "coast")
                    ),
                    "环城需平原或丘陵，开放聚落也可选海岸",
                )
                require(t["river"] == intent["river"], "河流与确认方案不一致")
            return (
                site.choose(t, p, text, terrain_seed)
                if procedural
                else relief.validate(t, p, text)
            )

        terrain = propose(
            run,
            "B",
            "propose",
            site.GUIDE
            + (" 依据 civic.river 决定河道，内陆聚落选择平原或丘陵。" if period else "")
            if procedural
            else relief.LAND,
            ctx,
            choose_site,
            recovery_title="B · 河道和坡地",
        )
        if period:
            if (
                terrain["waterM"]
                and intent["roundWall"]
                and not any(
                    k in text for k in ("笔直", "直线", "直河", "运河", "straight")
                )
            ):
                # Smooth S bend through both halves, varied by the site seed.
                rng = random.Random(terrain_seed)
                sign = rng.choice([-1, 1])
                terrain["spine"] = [
                    round(50 + sign * v + rng.uniform(-2, 2), 3)
                    for v in (1, 15, 0, -15, 1)
                ]
            terrain["waterM"] = min(terrain["waterM"], min(p["size"][:2]) * 0.048)
        ctx = dict(ctx, terrain=terrain)
        ds = prepare("B")
        if book:
            ds = book.districts(ds, terrain)

        def adapt(r):
            if period:
                return civic.prepare(p, ds, terrain, r)
            return relief.fit_network(run, p, ds, terrain, r, text)

        network, (net, graph, fixed, lots) = propose(
            run,
            "D",
            "propose",
            civic.ROUTES if period else relief.ROUTES + relief.guidance(p, terrain),
            dict(ctx, districts=ds),
            adapt,
            recovery_title="D · 谷地曲线和跨区线路",
        )
        if period:
            blocks = []
            extra["settlement"] = net
        else:
            blocks = net["blocks"]
            extra["relief"] = net
    else:
        ds, (network, blocks, fixed, space) = parallel(prepare, "BD")
        lots = layout.parcels(space, p, ds)
        graph = plan.graph(network, p)
    if book:
        book.buildings(ds)
        extra["handbook"] = book.data
    ref = digest(canonical([p, ds, network] + ([terrain] if procedural else [])))
    seed = int(ref[:8], 16)
    root = run.delegate(None, "统筹城市分区、街景与画面复查", ["world"], ref)

    if natural and not period:
        link = run.part(root, "world", "crossing", "跨区桥梁与匝道")
        extra["linkStyle"] = landscape.design_link(
            run, link, dict(terrain=terrain, routes=network), text, propose
        )
        run.deliver(
            link, link.brief(), {next(iter(link.scope)): extra["linkStyle"]}, uid()
        )
    focus = [dict(a, index=j + 1) for a, _, _, j in fixed if a["type"] == "building"]

    def design(i):
        if i == len(ds) + 1:
            task = run.part(root, "world", "focus", "重点建筑差异化设计")
            result = propose(
                run,
                "E",
                "build",
                plan.FOCUS,
                dict(
                    intent=text,
                    buildings=focus,
                    **(
                        dict(
                            sceneGuide=book.scene,
                            typeGuides={
                                a["name"]: book.types[a["name"]] for a in focus
                            },
                        )
                        if book
                        else {}
                    ),
                    mass=plan.MASS,
                    skin=plan.SKIN,
                    crown=plan.CROWN + ["clock"],
                    glow=plan.GLOW,
                ),
                lambda r: plan.focus(r, len(focus)),
                task,
                alternative=lambda _: [],
            )
            run.deliver(task, task.brief(), {next(iter(task.scope)): result}, uid())
            return result
        name = "沿街设施" if i == len(ds) else ds[i]["name"]
        task = run.part(root, "world", "district" + str(i), name)
        if period:
            result = propose(
                run,
                "E",
                "build",
                civic.STREET if i == len(ds) else civic.FACADE,
                dict(ctx, roads=network, districts=ds, assigned=name),
                civic.street if i == len(ds) else civic.facade,
                task,
            )
        elif i == len(ds):
            result = propose(
                run,
                "E",
                "build",
                plan.STREET,
                dict(ctx, roads=network, districts=ds),
                plan.street,
                task,
                alternative=lambda exc: plan.street(
                    dict(
                        kit=["lamp", "tree", "bench", "car"],
                        spacingM=max(8, min(22, p["lotM"] * 0.6)),
                        pavement="slate" if p["night"] else "stone",
                        mark="ivory",
                        accent="neon_cyan" if p["night"] else "warm_window",
                    )
                ),
                recovery_title="E · " + name,
            )
        else:
            result = propose(
                run,
                "E",
                "build",
                plan.FACADE,
                dict(
                    ctx,
                    district=ds[i],
                    **(
                        dict(buildingGuide=book.types[ds[i]["name"] + "常规建筑"])
                        if book
                        else {}
                    ),
                    neighbors=[d["name"] for d in ds],
                    plots=sum(1 for l in lots if l[-1] == i),
                ),
                plan.facade,
                task,
                recovery_title="E · " + name,
            )
        run.deliver(task, task.brief(), {next(iter(task.scope)): result}, uid())
        return result

    replies = parallel(design, range(len(ds) + 1 + bool(focus and not period)))
    styles, street = replies[: len(ds)], replies[len(ds)]
    focused = replies[-1] if focus and not period else []
    if book:
        extra["envelopes"] = book.envelopes(root, ds, focus, ctx.get("terrain"), styles)
    if period:
        require(book and all(extra["envelopes"]), "传统建筑必须有独立的翼楼设计")
    source = dict(
        version=plan.VERSION,
        **extra,
        plan=dict(p, kind="urban"),
        districts=ds,
        styles=styles,
        focus=focused,
        street=street,
        roads=network,
        graph=graph,
        seed=seed,
    )
    run.log(
        "city_plan",
        blocks=len(blocks),
        intersections=graph["junctions"],
        plots=len(lots),
    )
    cache = {}
    render_cache = {}
    history = []
    valid = []
    best = None
    adjust = dict(fill=1, front=1, lights=1, mix=0)
    packed = natural and not period and bool(source["relief"].get("districtVersion"))
    if packed:
        adjust.update(districtFill=density.fill(p, lots), sight=0.35)
    layouts = []
    vision = natural and getattr(run.model, "vision", False)
    limit = 4 if vision else 3
    attempts = []
    winner = None
    for step in range(limit):
        run.check()
        run.stage = f"城市渲染与像素复查 · 第 {step + 1} 轮"
        try:
            value = build(
                run,
                source,
                fixed,
                lots,
                blocks,
                styles,
                street,
                adjust,
                seed,
                cache,
                step == 0,
            )
            SceneCheck().run(value)
            views = {}
            stats, frames = observer.inspect(value, run.check, render_cache, views)
        except Invalid as exc:
            run.check()
            if best is None:
                raise
            run.log("city_rollback", reason=str(exc)[:300])
            break
        loss = observer.loss(p, stats)
        evaluation = quality.assess(
            run,
            text
            + ("。核对场景建造技能：" + "、".join(book.scene["rules"]) if book else ""),
            step + 1,
            frames,
            terrain=vision,
            measurements=stats if packed else None,
        )
        record = dict(
            step=step + 1,
            measurements=stats,
            adjust=adjust,
            pixelLoss=loss,
            quality=evaluation,
            layoutRef=value.data["settings"]["layoutRef"],
            **(
                dict(routes=source["roads"], spine=source["relief"]["terrain"]["spine"])
                if natural and not period
                else {}
            ),
        )
        if natural and not period:
            record["terrainMetrics"] = value.data["settings"]["parametric"]["relief"][
                "metrics"
            ]
        if (
            vision
            and winner is not None
            and evaluation["mode"] == "vision"
            and history[winner]["quality"]["mode"] == "vision"
        ):
            record["comparison"] = quality.compare(
                run, text, history[winner], record, attempts[winner], views
            )
        attempts.append(views)
        history.append(record)
        valid.append(value)
        layouts.append((source, fixed, lots, blocks))
        winner = quality.choose(history) if vision else quality.rank(history)
        run.log("visual_review", **record)
        if hasattr(run, "capture"):
            run.capture(step + 1, frames)
        best = (history[winner]["loss"], winner, valid[winner])
        if step == limit - 1 or (step and record["loss"] < 0.025):
            break

        if natural and layouts[winner][0] is not source:
            source, fixed, lots, blocks = layouts[winner]
            styles = source["styles"]
            ctx = dict(
                ctx, terrain=source["settlement" if period else "relief"]["terrain"]
            )
            cache.clear()
            render_cache.clear()
            run.log(
                "route_rollback",
                reason="改线后综合损失增加，恢复较优路网",
                step=winner + 1,
            )

        def local(exc, stats=stats, adjust=adjust, step=step):
            now = stats["coverage"]
            return dict(
                diagnosis="根据俯视占地与遮挡测量调整，复查服务不可用",
                fill=max(
                    0.75,
                    min(
                        1.5, adjust["fill"] * math.sqrt(p["coverage"] / max(now, 0.02))
                    ),
                ),
                front=0.7 if stats["hiddenLandmarks"] else 1,
                lights=1.45 if p["night"] else 1,
                mix=step + 1,
            )

        adjust = propose(
            run,
            "E",
            "propose",
            plan.REVIEW
            + " 若有 Quality Agent 的 quality.revision，结合三视图意见优先修正，说明采纳或不采纳原因。",
            dict(
                ctx,
                rounds=[
                    {k: v for k, v in row.items() if k not in ("routes", "layoutRef")}
                    for row in history[-2:]
                ],
                preferredRound=winner + 1,
                street=street,
                styles=styles,
            ),
            plan.review,
            root,
            alternative=local,
        )
        if packed and winner != step:
            # Critique the layout actually being modified. Never transfer blocker
            # IDs from the rejected scheme into the incumbent's coordinates.
            evaluation = history[winner]["quality"]
        if evaluation["mode"] == "vision":
            adjust.update(
                {
                    k: evaluation[k]
                    for k in ("planting", "railLight", "focusScale", "bankScale")
                }
            )
            run.log("quality_dispatch", step=step + 1, adjust=adjust)
            if vision:
                source = quality.coordinate(
                    run,
                    root,
                    source,
                    text,
                    evaluation,
                    adjust,
                    step + 1,
                    record.get("comparison"),
                )
                styles = source["styles"]
            if (
                natural
                and not period
                and (
                    evaluation["replan"]
                    or any(v["agent"] == "D" for v in evaluation.get("orders", []))
                )
            ):
                try:
                    network, (net, graph, fixed, lots) = relief.revise(
                        run,
                        source,
                        text,
                        dict(evaluation, comparison=record.get("comparison")),
                    )
                except Invalid as exc:
                    from wb.composition.recovery import recoverable

                    run.check()
                    if not recoverable(exc):
                        raise
                    run.log("route_rollback", reason=str(exc)[:200])
                else:
                    blocks = net["blocks"]
                    source = dict(source, relief=net, graph=graph, roads=network)
                    ctx = dict(ctx, terrain=net["terrain"])
                    cache.clear()
                    render_cache.clear()
                    run.log(
                        "route_revision",
                        blocks=len(blocks),
                        plots=len(lots),
                        step=step + 1,
                    )
        if packed:
            revised = density.revise(
                run,
                source,
                text,
                history[winner]["measurements"],
                adjust,
                evaluation,
                step + 1,
                lots,
            )
            if revised:
                source, fixed, lots, blocks = revised
                cache.clear()
                render_cache.clear()
    _, index, value = best
    cfg = value.data["settings"]["parametric"]
    cfg.update(
        visual=dict(
            version="Render-4" if packed else "Render-3",
            rounds=history,
            selected=index + 1,
        )
    )
    run.log("city_selected", step=index + 1, loss=history[index]["loss"])
    run.deliver(
        root, root.brief(), {"world": value.data["settings"]["layoutRef"]}, uid()
    )
    return value, True
