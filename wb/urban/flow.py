"""Urban-1. District E agents design local tools; the supervisor reviews actual pixels."""

import math
import random

from wb import contour_farm, open_land, shore_land, venue
from wb.common import Invalid, canonical, digest, require, uid
from wb.composition import landscape
from wb.composition.flow import propose
from wb.parametric.kit import World
from wb.scene import Conflict, SceneCheck
from wb.tasks import parallel

from . import (
    aqueduct,
    batch,
    civic,
    civil,
    density,
    envelope,
    evidence,
    farmstead,
    ferry,
    forms,
    gallery,
    highland,
    hubs,
    landmarks,
    layout,
    marine,
    observer,
    plan,
    quality,
    relief,
    terraces,
    vernacular,
    waterfront,
)
from . import scale as sizing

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


def furniture(w, p, blocks, kit, fixed, seed, approaches=()):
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
                if any(
                    abs(a - r["thresholdM"][0]) < size[0] / 2 + 4
                    and r["walkM"][1] <= b <= r["thresholdM"][1]
                    for r in approaches
                ):
                    continue
                put(
                    k,
                    a,
                    b,
                    size,
                    body,
                    kit["accent"],
                    (0 if horizontal else math.pi / 2) + (math.pi if sign < 0 else 0),
                )


def build(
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
    first,
    occupied=None,
):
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
    if platforms := source.get("marine"):
        w.description = "室外 · 海上浮台与步行栈桥"
        site = w.group("site", "海面与浮台")
        w.define("pontoons", lambda: marine.mesh(platforms, p["size"]))
        floor = w.put(
            "pontoons", [0, 0, 0], site, name="海面、浮台与栈桥", kind="floor"
        )
    elif settlement:
        from . import millrace

        facing = {
            r["b"]
            for r in settlement.get("sitePairs", {}).get("placed", [])
            if r["relation"] == "facing"
        }
        races = millrace.design(
            settlement, p["size"], source.get("envelopes", [])[len(ds) :], fixed, facing
        )
        if source.get("omitDischarge"):
            races = [dict(name=r["name"], connected=False) for r in races]
        if source.get("waterDesign") or races:
            settlement = dict(settlement)
            if races:
                settlement["millRaces"] = races
            source = dict(source, settlement=settlement)
            cache.pop("settlement", None)
        w.description = "室外 · 步行街巷与跨区设施"
        site = w.group("site", "地形与跨区设施")
        if route := settlement.get("aqueduct"):
            x, y = route["startM"]
            u, v = route["endM"]
            w.define("aqueduct", lambda: aqueduct.mesh(route))
            w.put(
                "aqueduct",
                [x, y, 0],
                site,
                yaw=math.atan2(v - y, u - x),
                name="架空引水渠",
                kind="item_aqueduct",
            )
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
        approaches = landmarks.flat_access(p, fixed, blocks)
        if approaches:
            source = dict(source, approaches=approaches)
        furniture(w, p, blocks, street, fixed, seed, approaches)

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
    areas = source.get("openAreas", [])
    banks = (net or settlement or {}).get("openBlocksM", [])
    waters = (
        shore_land.sources(net or settlement, p["size"])
        if (net or settlement) and shore_land.domains(areas)
        else {}
    )
    reserved = {} if banks else open_land.reserve(lots, p["size"], areas, waters)
    open_evidence = [
        dict(
            name=a["name"], use=a["use"], zone=a["zone"], plots=0, areaM2=0, centersM=[]
        )
        for a in areas
    ]
    for region, (x0, y0, x1, y1) in enumerate(banks):
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        width, depth = x1 - x0 - 0.8, y1 - y0 - 0.8
        z = (
            terraces.foundation(surface, x, y, width, depth, 0, p["size"][2] - 4)
            if surface
            else 0
        )
        key = f"open_{region}"
        mesh, stats = open_land.district(
            areas[region],
            seed + region,
            width,
            depth,
            clearance=max(8, p["size"][2] - z),
        )
        contour_farm.scaled(stats, min(1, (p["size"][2] - z) / 8))
        bank = areas[region].get("bank")
        if bank in waters:
            stats.update(shore_land.evidence(mesh, (x, y), waters[bank], bank))
        w.define(key, mesh)
        parent = w.group("group_land" + str(region), areas[region]["name"])
        ident = w.put(
            key,
            [x, y, z],
            parent,
            scale=[1, 1, min(1, (p["size"][2] - z) / 8)],
            name=areas[region]["name"],
            kind="item_land",
        )
        if surface:
            pads[ident] = (x, y, z, width, depth, 0)
        open_evidence[region].update(
            stats,
            plots=1,
            areaM2=round(width * depth, 2),
            centersM=[[round(x, 2), round(y, 2)]],
            objectId=ident,
        )
        stage([ident], areas[region]["name"])
    templates = {}
    bearings = iter((net or settlement or {}).get("bearingRad", []))
    turns = []
    if not settlement:
        facing = set()
    mix = adjust["mix"]
    per_lot = max(1, 2200000 // max(1, len(lots)))
    if settlement:
        adjust = dict(
            adjust, districtFill=min(1.04, max(0.86, adjust["fill"])), focusScale=0.48
        )
    buildings = list(layout.buildings(p, ds, fixed, lots, adjust, seed))
    gallery_plans = source.get("galleryPlans")
    spans = (
        gallery.select(buildings, gallery_plans, source["districtProgram"]["links"])
        if gallery_plans
        else set()
    )
    bridges = []
    native = {}
    for index, (i, x, y, width, depth, h, a, j) in enumerate(buildings):
        run.check()
        # Shared designs must keep their silhouette and finishes across districts.
        sample, style_index = (index, i)
        if a:
            sample, style_index = templates.setdefault(canonical(a), (index, i))
        style = styles[style_index]
        rank = (sample + mix + style_index * 3) % 8

        def pick(key, sequence, style=style):
            values = style[key]
            return values[sequence % len(values)]

        def variant(k, i=style_index, pick=pick):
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
        if a and not settlement and source["focus"]:
            mass, skin, crown, _ = source["focus"][index]
        if not dense and not a and net and net["bankDistancesM"]:
            distance = net["bankDistancesM"][index - len(landmark)]
            scale = 1 - (1 - adjust.get("bankScale", 1)) * max(0, 1 - distance / 45)
            width = sizing.compact(width, scale)
            depth = sizing.compact(depth, scale)
        if not a and settlement and settlement.get("rural", {}).get("common"):
            # Small inward-facing lots cannot carry the same cluster of tall
            # outbuildings as broad district plots.
            h = min(h, max(4.2, 1.05 * min(width, depth)))
        yaw = next(bearings) if (net or settlement) and not a else 0
        if a and a["name"] in facing:
            yaw = math.pi
        region = reserved.get(index - len(landmark)) if not a else None
        if region is not None and not surface and not (net or settlement):
            width, depth = [v - 1.1 for v in lots[index - len(landmark)][2:4]]
        if (
            not a
            and region is None
            and not settlement
            and not gallery_plans
            and p.get("anchorNames")
            and source.get("plannedLandmarks")
        ):
            width, depth, h = landmarks.transition(
                fixed, p["anchorNames"], x, y, width, depth, h, rank
            )
        z = 0
        if not a and settlement and (rise := settlement.get("rural", {}).get("grade")):
            z = rise["padM"][index - len(landmark)]
            h = min(h, p["size"][2] - z)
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
                    sizing.compact(width, shrink),
                    sizing.compact(depth, shrink),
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
                        depth = sizing.compact(depth, slope_scale)
                    else:
                        width = sizing.compact(width, slope_scale)
                    slope_scale = 1.0
                width = sizing.compact(width, slope_scale)
                depth = sizing.compact(depth, slope_scale)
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
        if (
            (settlement or platforms)
            and not a
            and f"item_tower_{index - len(landmark) + 1:04d}" in adjust.get("lower", ())
        ):
            h = max(3.2, h * 0.57)
        if region is not None:
            area = areas[region]
            variant_id = index % 5
            key = f"land_{region}_{variant_id}"
            if key not in w.catalog:
                w.define(key, open_land.plot(area, seed + region * 11 + variant_id))
            ident = w.put(
                key,
                [x, y, z],
                groups[i],
                scale=[
                    width / 16,
                    depth / 16,
                    min(1, (p["size"][2] - z) / 5, width / 9, depth / 9),
                ],
                yaw=yaw,
                name=area["name"],
                kind="item_land",
            )
            if surface:
                pads[ident] = (x, y, z, width, depth, yaw)
            receipt = open_evidence[region]
            receipt["plots"] += 1
            receipt["areaM2"] = round(receipt["areaM2"] + width * depth, 2)
            receipt["centersM"].append([round(x, 2), round(y, 2)])
            continue
        if a and occupied and a["name"] in occupied:
            entry = occupied[a["name"]]
            ident = hubs.place(w, a["name"], entry, [x, y, z], groups[i], yaw)
            native[ident] = entry[0]
            if surface:
                pads[ident] = (x, y, z, width, depth, yaw)
            landmark.append(
                dict(
                    id=ident,
                    name=a["name"],
                    size=a["size"],
                    centerM=[round(x, 2), round(y, 2)],
                    finish=entry[0]["plan"]["wall"],
                    form=[
                        entry[0]["version"],
                        entry[0]["plan"]["roof"],
                        entry[0]["plan"]["bays"],
                    ],
                )
            )
            continue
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
        if (
            not a
            and gallery_plans
            and (gallery_plans[i] or {}).get("context") == "tower"
        ):
            recipe = None
        traits = source.get("traits", {})
        use = a.get("use") if a else None
        if a and a["name"] in source.get("plannedLandmarks", {}):
            recipe = envelope.landmark_recipe(source["plannedLandmarks"][a["name"]])
            use = None
            floors = recipe["levels"]
        elif (recipe or {}).get("version") == envelope.LANDMARK_VERSION:
            recipe = None
        if settlement and not a:
            use = vernacular.nearby(fixed, x, y, p["size"], rank)
            if use == "vineyard":
                h = min(h, 2.35)
            elif not use and "court" in traits and rank < 6:
                use = "court"
        if use and not (recipe or {}).get("version") == farmstead.VERSION:
            recipe = dict(
                use=use,
                roof=(recipe or {}).get("roof", "clay"),
                bays=min(5, (recipe or {}).get("bays", 3)),
            )
        if (
            a
            and recipe
            and recipe.get("apparatus", {}).get("kind") == "paddles"
            and (settlement or net)
            and a["name"] not in facing
        ):
            yaw = waterfront.working_face(settlement or net, p["size"], x, y, depth)
        if recipe:
            if recipe.get("wings"):
                ref = sizing.reference(a) if a else None
                pitch = ref["targetM"][2] if ref else style["pitchM"]
                floors = sizing.storeys(recipe, h, pitch)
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
            catalog[key] = list(code) + ([use] if use else [])
        body = a["finish"] if a else pick("walls", index + i + mix)
        accent = (
            "warm_window"
            if settlement
            else (
                source["focus"][index][3]
                if a and source["focus"]
                else pick("glow", sample // 2 + mix)
            )
        )
        colors = dict(
            wall=body,
            trim=accent if p["night"] else "stone",
            shop=pick("glow", sample) if p["night"] and not settlement else "glass",
            sign=pick("glow", sample + 1)
            if p["night"] and not settlement
            else "bronze",
            window=("warm_window" if sample % 3 else accent) if p["night"] else "glass",
            pane="midglass" if p["night"] else "glass",
        )
        if (recipe or {}).get("version") == envelope.LANDMARK_VERSION:
            colors.update(pane="midglass", trim="limestone")
        elif settlement:
            colors.update(
                trim=style["timber"],
                iron=style["timber"],
                window="warm_window" if p["night"] else "glass",
            )
            if recipe and recipe.get("version") == farmstead.VERSION:
                colors.update(farmstead.palette(recipe))
        elif recipe and p["night"]:
            # Cornices, steps and structural ribs share trim. Glow belongs on
            # lighting and signage, never on entire structural members.
            colors.update(trim="stone", window="warm_window" if sample % 3 else "glass")
        if quiet and p["night"]:
            colors.update(trim="steel", shop="warm_window", window="warm_window")
        detail = (
            gallery.dimensions(gallery_plans[i], width, depth, h)
            if index in spans
            else None
        )
        if detail:
            _, arrival = gallery.preference(gallery_plans[i], x, y)
            ident_parts = [gallery_plans[i], width, depth, h]
            if arrival:
                detail["arrival"] = arrival
                ident_parts.append(arrival)
            key = "gallery_" + digest(canonical(ident_parts))[:16]
            if key not in w.catalog:
                w.define(key, gallery.mesh(gallery_plans[i], width, depth, h, detail))
            catalog[key] = [gallery.VERSION, i, detail["deckLevel"]]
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
        if detail:
            bridges.append(
                dict(instance=ident, district=i, sizeM=[width, depth, h], **detail)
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
                    form=[use, recipe["roof"], recipe["bays"]]
                    if use
                    else list(code[:3])
                    if recipe
                    else [mass, skin, crown],
                )
            )
    if surface:
        net["contourTurnsRad"] = turns
        net["metrics"]["turnedLots"] = sum(abs(t) > 0.01 for t in turns)
    if source.get("waterDesign"):
        receipt = waterfront.layout(w, source)
        source = dict(source, waterEvidence=receipt)
        for row in receipt["instances"]:
            cache.pop(w.specs[row["id"]][1], None)
        if receipt["instances"]:
            stage([r["id"] for r in receipt["instances"]], "布置水陆交界设施")
    stage([floor], "铺设地形、梯台和路网")
    stage(initial, "布置沿街设施与交通")
    for g, d in zip(groups, ds):
        stage([i for i, (o, _, _) in w.specs.items() if o["parentId"] == g], d["name"])
    for ident, recipe in native.items():
        w.specs[ident][0]["geometry"]["architecture"] = recipe
    if gallery_plans:
        source = dict(source, galleries=bridges)
    scene = w.scene()
    service = []
    for o in scene.data["objects"]:
        if o["kind"] != "item_landmark":
            continue
        asset = scene.assets[o["assetRef"]]
        code = catalog.get(asset.tool.removeprefix("compose."), [])
        if len(code) == 6 and code[-1] in farmstead.USES:
            service.append(
                dict(
                    id=o["id"],
                    name=o["name"],
                    use=code[-1],
                    parts=farmstead.tally(asset.mesh),
                )
            )
    if service:
        source = dict(source, farmsteads=service)
    if areas:
        source = dict(source, openEvidence=open_evidence)
    if by_name := source.get("plannedLandmarks"):
        source = dict(source)
        source.pop("plannedLandmarks")
        source["landmarkPrograms"] = {
            row["id"]: by_name[row["name"]]
            for row in landmark
            if row["name"] in by_name
        }
    evidence.verify(p, scene.data["objects"], settlement)
    triangles = sum(
        len(w.ready[k][0].mesh["indices"]) // 3 for _, k, _ in w.specs.values()
    )
    require(triangles <= 3000000, "城市展开网格超出300万三角面")
    cfg = scene.data["settings"]
    cfg.update(
        generator=plan.VERSION,
        lighting="night" if p["night"] else "day",
        layoutRef=digest(canonical([source, adjust])),
        limits="重点建筑按实例记录内部，背景楼和楼间连廊仅外观，无通行模拟"
        if native
        else "乡建地标有静态内部，背景楼仅外观。未模拟交通、载客及照明"
        if service
        else "城市外观与静态设施，发光材质，无交通模拟",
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
    from wb import landmark

    from . import site

    run = flow.run
    hint = getattr(run, "landmark_program", None) or landmark.brief(text)
    scale_context = dict(intent=text, scaleGuide=venue.compact_catalog())
    scale_guide = sizing.GUIDE
    if hint:
        scale_context["landmark"] = landmarks.summary(hint)
        scale_guide += landmarks.GUIDE
    procedural = getattr(run.model, "terrain_protocol", None) == "Site-1"
    natural = procedural or relief.wants(text)
    traits = (run.intent or {}).get("traits", {})
    offshore = "floating" in traits
    waterfront_plan = None
    rural = None
    if procedural and not offshore and getattr(run.model, "waterfront", False):

        def incomplete(exc):
            run.warnings.append("未能核对独立滨水设施，请检查水陆位置与数量")
            return None

        waterfront_plan = propose(
            run,
            "A",
            "propose",
            waterfront.BRIEF
            + waterfront.CROSSING
            + " 另加 adjacent 字符串数组。即使 items 为空也要单独核对临水要求。仅摘录原话明确要求紧靠河道或开阔岸线的单体建筑名，未明确填 []。内陆灌溉、田间沟渠和小水池由用地代理负责，不能据此要求河道、海岸或把周边建筑都判为临水。这些建筑仍由建筑代理处理。",
            dict(intent=text),
            lambda r: waterfront.check(r, text),
            alternative=incomplete,
        )
    areas = []
    if getattr(run.model, "open_land", False) and not offshore:
        areas = propose(
            run,
            "A",
            "propose",
            open_land.BRIEF + shore_land.GUIDE,
            dict(intent=text),
            lambda row: open_land.check_areas(row.get("areas"), text),
            recovery_title="A · 非建筑用地",
        )
    if offshore:
        natural = False
    elif procedural and getattr(run.model, "mobility_brief", False):
        era = propose(
            run,
            "A",
            "propose",
            vernacular.MOBILITY,
            dict(intent=text),
            lambda row: vernacular.mobility(row, text),
            alternative=lambda _: dict(mobility="unknown", quote=""),
        )
        if era["mobility"] != "motor":

            def no_scale(exc):
                run.warnings.append("未能核对聚落规模，请检查住宅数量与路网")
                return None

            era["rural"] = propose(
                run,
                "A",
                "propose",
                vernacular.PATTERN,
                dict(intent=text, areas=areas),
                lambda row: vernacular.settlement(row, text, areas),
                alternative=no_scale,
            )
        run.log("street_mobility", **era)
        traits = vernacular.resolve_mobility(traits, era)
        rural = era.get("rural")
    if rural and (common_area := rural.pop("commonArea", "")):
        areas = [a for a in areas if a["name"] != common_area]
        if rural.get("nearLand") == common_area:
            rural["nearLand"] = ""
        run.log("land_ownership", common=common_area)
    moved = []
    yards = [a for a in areas if a["use"] == "yard"]
    if (
        procedural
        and not offshore
        and getattr(run.model, "open_land", False)
        and (
            yards
            or ("shore" in traits and (waterfront_plan or {}).get("water") == "river")
        )
    ):

        def retain_land(exc):
            run.warnings.append("未能核对作业场和水系边界，请检查场地用途")
            return areas, [], traits

        areas, moved, traits = propose(
            run,
            "B",
            "propose",
            open_land.OWNERSHIP,
            dict(intent=text, yards=yards, shore=traits.get("shore", ""), rural=rural),
            lambda reply: open_land.ownership(
                reply, areas, traits, text, verify_cover=True
            ),
            alternative=retain_land,
        )
        run.intent = dict(run.intent or {}, traits=traits)
        run.log("land_ownership", buildings=moved, shore=traits.get("shore"))
    channel = next(
        (a for a in (run.intent or {}).get("links", []) if a["mode"] == "aqueduct"),
        None,
    )
    boundary_guide = (
        " 护城河使用圆形围合方案 roundWall=true，与两处门桥统一建造，若无另行穿城的河流请填 river=false。城门与护城河不能列入地标。"
        if "moat" in traits
        else ""
    )
    channel_guide = boundary_guide + (
        " 传统城镇的架空引水渠由 D 跨区预留，不占建筑地块，禁止将渠身列入 landmarks。按街区和地标尺度留足空间，未指定时建议场地宽深至少为最大地标边长的六倍。"
        if channel
        else ""
    )
    channel_guide += " plaza 仅交付露天空地和铺装。依赖棚架、摊位或其他活动设施的场所应保留名称并用 building 交给建筑代理。"
    if rural or "historic" in traits:
        channel_guide += farmstead.GUIDE
    if moved:
        channel_guide += (
            " 这些场所必须按原名和原方位列为 building，已从露天用地移除："
            + canonical(moved).decode()
        )
    if areas:
        channel_guide += (
            " 已独立预留非建筑区域，不得将其列作地标或楼房。"
            + canonical(areas).decode()
        )
    if waterfront_plan:
        channel_guide += (
            " 滨水 items 由独立代理在水面和岸边建造，不得将其或替代船台、岸上模型列入 landmarks。adjacent 是仍需在陆地建造的临水建筑，必须按需求保留。保证对应水域，river 要求 civic.river=true。"
            + canonical(waterfront_plan).decode()
        )
    if rural:
        channel_guide += (
            " 此处采用乡野聚落规模，步行小径为主，civic.preindustrial=true 表示使用步行街巷，非时代判定。普通住宅（包含点名屋型或数量的背景民居）均已计入 homes，禁止在 landmarks 重复添加。未指定场地时宽深宜 160–360 米。"
            + canonical(rural).decode()
        )

        if rural.get("common"):
            channel_guide += " 住宅围合中心已归组团建造，树、井或公共空地已随住宅一并交付，禁止再把该中心或其替代模型列为任何地标、建筑、广场或独立用地。"
    channel_guide += " 外露转动机构所需的净空计入地标外廓，给靠风力工作的高置转子预留接近总高的宽度，横向叶斗轴和提升架也要有足够的作业面。"

    program = (
        hubs.identify(run, text, propose)
        if natural
        and not (rural or channel or "historic" in traits or "moat" in traits)
        else None
    )
    channel_guide += hubs.instruction(program)

    def check_plan(row, water=waterfront_plan, open_areas=areas):
        plan.brief(row)
        hubs.verify(row, program)
        waterfront.compatible(water, row["landmarks"])
        open_land.distinct(open_areas, row["landmarks"])
        if (water and water["water"] == "river") or "river" in shore_land.domains(
            open_areas
        ):
            require(
                row.get("civic", {}).get("river"),
                "滨水设施要求河道，请开启 civic.river",
            )
        vernacular.check(row, traits)
        if "farmInterior" in traits:
            farmstead.check_interiors(row["landmarks"])
        if offshore:
            require(
                not any(row.get("civic", {}).values())
                and all(a["type"] == "building" for a in row["landmarks"]),
                "海面浮台只接受单栋建筑，civic 四项均为 false",
            )
        if channel:
            aqueduct.check_landmarks(row["landmarks"])
            c = row.get("civic", {})
            require(
                c.get("preindustrial") or c.get("roundWall"),
                "架空引水渠当前仅支持传统步行城镇或环墙聚落",
            )
        return row

    def initial(row):
        if isinstance(row, dict) and isinstance(row.get("landmarks"), list):
            row["landmarks"] = waterfront.land_only(
                waterfront_plan, open_land.unclaimed(areas, row["landmarks"])
            )
        # preindustrial selects the walkable generator, including early industrial towns.
        if (
            ("historic" in traits or rural)
            and isinstance(row.get("civic"), dict)
            and row["civic"].get("preindustrial") is False
        ):
            row["civic"]["preindustrial"] = True
            run.log(
                "era_route",
                basis=traits.get("historic") or rural["quote"],
                route="settlement",
            )
        if (
            rural
            and rural.get("watercourse")
            and isinstance(row.get("civic"), dict)
            and row["civic"].get("river") is False
        ):
            row["civic"]["river"] = True
            run.log("watercourse", basis=rural["watercourse"])
        if "river" in shore_land.domains(areas) and isinstance(row.get("civic"), dict):
            row["civic"]["river"] = True
        row = landmarks.reserve(row, text, hint)
        check_plan(row)
        open_land.verify_transfers(moved, row["landmarks"])
        if procedural:
            require("civic" in row, "请补充 civic 四个布尔字段")
            civic.check_brief(row, text)
        return sizing.reserve(row, text, program)

    p = propose(
        run,
        "A",
        "propose",
        plan.BRIEF.replace("平地", "山水与曲线道路")
        + scale_guide
        + "。密集山城和复杂立交的大城市通常可安排约220–350栋，覆盖目标0.36–0.43，保留低密度和乡镇需求。"
        + "。山坡、河流、道路、桥梁、立交及绿化由专门的 B/D/跨区 E 负责，不能列入地标。考虑水面和坡地预留合理覆盖率。"
        + (civic.BRIEF + civic.PARCELS + vernacular.GUIDE if procedural else "")
        + (
            " 该场景确认前需选传统街巷流程，preindustrial 必须为 true，该开关包含汽车普及前的早期工业城镇。"
            if "historic" in traits
            else ""
        )
        + " 依据用户的主要活动安排空间。未指明时代和产业设施时，不擅自指定固定的街道、行业配套或建筑风格。"
        + plan.DISTRICT_SCOPE
        + " 若指定不同建筑分居东西或南北两岸，分别用对应的 zone 标明所在岸。"
        + " 未特别要求夜景时优先日景。跨地块的通行路线与成片活动空间交给道路和分区设计，不可塞进单栋建筑或长廊。只有明确要求廊架、骑楼或有顶通道时才列 arcade。"
        + " 除非明确指定专用构筑物的形制，重要公共建筑保留设计空间，省略 use，由负责该栋的建筑师根据用途独立设计。"
        + channel_guide
        if natural
        else plan.BRIEF
        + scale_guide
        + (civic.BRIEF + marine.BRIEF if offshore else ""),
        scale_context,
        initial,
        recovery_title="A · 城市规划",
    )

    def audit(r):
        rows = waterfront.land_only(
            waterfront_plan, open_land.unclaimed(areas, r["landmarks"])
        )
        result = check_plan(landmarks.reserve(dict(p, landmarks=rows), text, hint))
        rows = result["landmarks"]
        open_land.verify_transfers(moved, rows)
        evidence.preserve(p["landmarks"], rows)
        if procedural:
            civic.check_brief(result, text)
        return sizing.reserve(result, text, program)

    p = propose(
        run,
        "A",
        "propose",
        plan.AUDIT
        + scale_guide
        + plan.DISTRICT_SCOPE
        + " 逐行原样保留初稿已有条目和全部字段，允许补充漏项或增加不足数量。"
        + channel_guide
        + (marine.BRIEF if offshore else "")
        + (
            " 防御城墙由跨区任务建造，禁止列为地标。保留已确认的 use 和 nearby。只按同款分组，同一行 count 对应共用造型和饰面，需要不同外形时分别命名。"
            + civic.PARCELS
            + vernacular.GUIDE
            if procedural
            else ""
        )
        + (
            " 清单只含明确要求的建筑和单体物品。河道、山坡、桥、路、照明、片区全部由 B/D 另行处理，严禁作为地标列入。"
            if natural
            else ""
        ),
        dict(scale_context, initial=p),
        audit,
        alternative=lambda _: p,
    )

    p = vernacular.reconcile_homes(run, propose, text, rural, p)

    def summary(p):
        labels = {
            "风格": p["style"],
            "目标覆盖": f"{p['coverage']:.0%}",
            "背景": "分区自动布楼，补充路网及沿街设施",
            "时段": "夜景" if p["night"] else "日景",
            "同款建筑": "同一行的多栋建筑使用相同造型和饰面。不同造型请分行命名。",
        }
        uses = landmarks.select(text, p["landmarks"], hint)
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
                + (" · " + vernacular.LANDMARKS[a["use"]] if a.get("use") else "")
                + (
                    " · 周边配套 " + vernacular.USES[a["nearby"]]
                    if a.get("nearby")
                    else ""
                )
            )
            if use := uses.get(a["name"]):
                labels[f"{i + 1} · 分层用途"] = (
                    "，".join(
                        f"{r['level']} 层 {r['name'] or '按用途细化'}"
                        + (f" 约 {r['areaM2']} m²" if r["areaM2"] else "")
                        for r in use["floors"]
                    )
                    if any(r["name"] for r in use["floors"])
                    else f"{use['use']} · {use['levels']} 层"
                )
            elif guide := sizing.budget(a, program):
                if sizing.below(a["size"], guide["minEnvelopeM"]):
                    minimum = " × ".join(map(str, guide["minEnvelopeM"]))
                    labels[f"{i + 1} · 室内预留"] = (
                        f"外廓偏紧，建议至少 {minimum} m。保留当前尺寸可能限制分室"
                    )
        if program:
            for b in program["buildings"]:
                labels[b["name"] + " · 内部"] = (
                    str(b["levels"])
                    + " 层 · "
                    + ("、".join(b["rooms"]) or "按用途分室")
                )
            if program["gallery"]:
                labels["楼间步廊"] = "分区内双楼静态连廊，未模拟室内通行"
        if p.get("civic"):
            c = p["civic"]
            labels["时代与围合"] = (
                ("传统步行街巷" if c["preindustrial"] else "当代街区")
                + (" · 圆形城墙及门楼" if c["roundWall"] else "")
                + (" · 贯穿河道" if c["river"] else "")
            )
        if hamlet := p.get("rural"):
            pattern = dict(grouped="成簇", scattered="分散", linear="沿路")[
                hamlet.get("pattern", "grouped")
            ]
            labels["背景"] = (
                f"乡野聚落 · {hamlet['clusters']} 个组团，背景住宅最多 {hamlet['homes']} 栋，{pattern}布置"
                + (" · 靠近" + hamlet["nearLand"] if hamlet.get("nearLand") else "")
            )
            if common := hamlet.get("common"):
                labels["住宅围合中心"] = dict(
                    tree="大树", well="水井", court="公共空地"
                )[common]
            labels["目标覆盖"] = "按聚居组团与可用地块控制，保留空地"
            labels["时代与围合"] = labels["时代与围合"].replace(
                "传统步行街巷", "乡野步行小径"
            )
        if natural:
            labels["地形与路网"] = "地形 B · 道路 D · 跨区桥梁 E"
        for i, a in enumerate(p.get("openAreas", [])):
            labels[f"非建筑用地 {i + 1}"] = a["name"] + (
                f" · 目标面积 {a['targetM2']} 平方米"
                if "targetM2" in a
                else f" · 普通地块目标占比 {a['share']:.0%}"
            )
            if a.get("bank") in shore_land.LABELS:
                labels[f"非建筑用地 {i + 1}"] += " · " + shore_land.LABELS[a["bank"]]
        if offshore:
            labels["背景"] = "全海面 · 独立浮台 · 步行栈桥，静态外观，无浮力模拟"
        if channel:
            labels["独立跨区设施"] = "架空引水渠 · 两端设水池，直线跨街，不模拟水流"
        if p.get("waterfront"):
            labels["滨水选址"] = (
                "、".join(
                    [f"{i['name']} × {i['count']}" for i in p["waterfront"]["items"]]
                    + p["waterfront"].get("adjacent", [])
                    + (
                        [span["name"] + "（路网跨河，数量由路网决定）"]
                        if (span := p["waterfront"].get("crossing"))
                        else []
                    )
                )
                + " · 按实际岸线选址，静态模型"
            )
        if "moat" in traits:
            labels["外防线"] = "城墙外设一圈水壕，沿主轴建两座门桥"
        labels["画面复查"] = (
            "精细 · 逐类设计，多轮复查"
            if p["refine"]
            else "标准 · 共用设计规则，地标严重遮挡时再调整一次"
        )
        labels["渲染图"] = (
            "发送三视图给已授权模型复查"
            if getattr(run.model, "vision", False)
            else "仅在本地检查"
        )
        return dict(p, kind="urban", description=labels)

    from wb.review import review

    def checked_draft(row):
        draft = dict(row)
        selected_water = (
            waterfront.check(draft.pop("waterfront"), text)
            if "waterfront" in draft
            else None
        )
        selected = open_land.check_areas(draft.pop("openAreas", []), text)
        selected_rural = vernacular.rural(draft.pop("rural", None), text)
        require(
            not (selected_water or selected_rural) or (procedural and not offshore),
            "滨水设施与分散聚落须使用陆地程序地形",
        )
        if selected_rural:
            civic_plan = draft.get("civic")
            require(
                isinstance(civic_plan, dict)
                and civic_plan.get("preindustrial")
                and not civic_plan.get("roundWall"),
                "分散聚落须选择无环墙的步行街网",
            )
        require(
            not procedural or "civic" in draft,
            "请补充 civic 四个布尔字段",
        )
        refine = draft.pop("refine", None)
        require(type(refine) is bool, "精细复查开关必须为布尔值")
        return dict(
            check_plan(draft, selected_water, selected),
            refine=refine,
            **(dict(waterfront=selected_water) if selected_water else {}),
            **(dict(rural=selected_rural) if selected_rural else {}),
            **(dict(openAreas=selected) if selected else {}),
        )

    from .handbook import Handbook, wants_detail

    if areas:
        p = dict(p, openAreas=areas)
    if waterfront_plan:
        p = dict(p, waterfront=waterfront_plan)
    if rural and not p["civic"]["roundWall"]:
        p = dict(p, rural=rural)
    p, text = review(
        flow, text, dict(p, refine=wants_detail(text)), summary, checked_draft
    )
    refine = p.pop("refine")
    planned, program = landmarks.confirmed(p, text, hint, program)
    if planned:
        p["anchorNames"] = list(planned)
    waterfront_plan = p.get("waterfront")
    areas = p.get("openAreas", [])
    run.log("urban_detail", refine=refine)
    intent = p.get("civic", {})
    period = intent.get("roundWall") or intent.get("preindustrial")

    book = (
        Handbook(flow, p, text, precise=refine)
        if getattr(run.model, "architecture_guides", False)
        else None
    )
    footprint = sizing.report(p, program)
    if planned:
        flows = {r["name"]: r["flow"] for r in footprint["buildings"]}
        footprint["buildings"] = [
            r for r in footprint["buildings"] if r["name"] not in planned
        ] + [
            dict(
                landmarks.summary(info),
                name=name,
                minEnvelopeM=info["sizeM"],
                flow=flows.get(name, "入口连接各室")
                + "。入口前场与街道相接，各层用途按需求表预留",
            )
            for name, info in planned.items()
        ]
    ctx = dict(intent=text, brief=p, footprintGuide=footprint)
    if areas:
        ctx.update(openAreas=areas)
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
            zoning = plan.LAND + sizing.ZONING
            if areas:
                zoning += " openAreas 已分配独立用地和建造代理，不属于背景建筑。districts 中每个区都要建房，不要把农田、林地、公园或空地本身列为建筑分区。"
            if p.get("rural"):
                zoning = (
                    zoning.replace("2–5 个分区", "1–5 个分区")
                    + " 仅列实际建设背景住宅的组团，直接复用指定住宅类型。少量同类住宅可以只设一个分区。地标已经独立建造，不必再设地标专用区。"
                )
            return propose(
                run,
                "B",
                "propose",
                (zoning + " 本场步行聚落，普通住宅约1至3层，避免高楼，地标单列。")
                if period
                else zoning,
                ctx,
                lambda r: plan.districts(r, p),
                recovery_title="B · 城市分区",
            )
        return propose(
            run,
            "D",
            "propose",
            plan.ROADS + sizing.ZONING,
            ctx,
            roads,
            recovery_title="D · 街坊与道路",
        )

    extra = {"traits": traits} if traits else {}
    if planned:
        extra["plannedLandmarks"] = planned
    extra["footprintGuide"] = footprint
    if offshore:
        terrain = dict(kind="ocean", waterlineM=-4.5)
        ctx = dict(ctx, terrain=terrain)
        ds = prepare("B")
        if book:
            ds = book.districts(ds, terrain)

        def platforms(r):
            return r, marine.plan(p, ds, r)

        network, (net, fixed, lots) = propose(
            run,
            "D",
            "propose",
            marine.GUIDE + sizing.ZONING,
            dict(ctx, districts=ds),
            platforms,
            recovery_title="D · 水道和浮台",
        )
        extra["marine"] = net
        graph = dict(junctions=len(net["decksM"]))
        blocks = net["decksM"]
    elif natural:
        terrain_seed = run.site_seed

        pairs = []
        if period and getattr(run.model, "building_sections", False):
            from . import adjacency

            targets = adjacency.targets(p)
            if len(targets) >= 2:
                pairs = propose(
                    run,
                    "B",
                    "propose",
                    adjacency.GUIDE,
                    dict(intent=text, targets=targets),
                    lambda reply: adjacency.check(reply, targets),
                    alternative=lambda exc: [],
                )
                if pairs:
                    ctx = dict(ctx, sitePairs=pairs)

        cross_axis = adjacency.river_axis(pairs, p["landmarks"]) if pairs else None

        def choose_site(t):
            shore_land.compatible(areas, t)
            if cross_axis and t.get("river") and t.get("kind") != "coast":
                t = dict(t, axis=cross_axis)
            if waterfront.needs_water(waterfront_plan):
                domain = waterfront_plan["water"]
                require(
                    (domain != "shore" and t.get("river") is True)
                    or (domain != "river" and t.get("kind") == "coast"),
                    "请为滨水设施提供匹配的河道或开阔岸线",
                )
            if period:
                require(
                    t["kind"]
                    in (
                        ("plain", "hills")
                        if intent["roundWall"]
                        else ("plain", "hills", "mountain", "coast")
                        if p.get("rural")
                        else ("plain", "hills", "coast")
                    ),
                    "环城需平原或丘陵，开放聚落也可选海岸",
                )
                require(t["river"] == intent["river"], "河流与确认方案不一致")
            return (
                site.choose(t, p, text, terrain_seed, traits=traits)
                if procedural
                else relief.validate(t, p, text)
            )

        terrain = propose(
            run,
            "B",
            "propose",
            site.GUIDE
            + " 开阔水域岸线与陆地起伏可以共存。若要求两者，选择 coast，系统将在陆侧生成山坡。"
            + (
                " 有水运联系时优先安排海岸或河流，遵守已确认水系。"
                if run.intent
                and any(link["mode"] == "water" for link in run.intent["links"])
                else ""
            )
            + (
                " 依据 civic.river 决定河道。乡野聚落按自然起伏选择，可选山地，普通内陆城镇选择平原或丘陵。"
                if period
                else ""
            )
            if procedural
            else relief.LAND,
            ctx,
            choose_site,
            recovery_title="B · 河道和坡地",
            default=(
                "按已确认水系保留聚落和用地，使用可容纳方案的基础地貌",
                site.base_choice(p, traits),
            )
            if procedural
            else None,
        )
        if waterfront_plan and not (
            terrain["waterM"] or terrain.get("site", {}).get("kind") == "coast"
        ):
            run.warnings.append(
                "临水偏好没有对应的大型水域，沿用确认的内陆地貌，另行核对用地内的小水系"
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
                if (count := ferry.count(waterfront_plan)) and not p["civic"].get(
                    "roundWall"
                ):
                    r = dict(
                        r,
                        bridges=min(
                            5, count + int(bool(waterfront_plan.get("crossing")))
                        ),
                    )
                for scale in (1, 0.68, 0.42):
                    try:
                        return civic.prepare(
                            p,
                            ds,
                            terrain,
                            r,
                            channel,
                            traits=traits,
                            bend=scale,
                            pairs=pairs,
                        )
                    except Invalid as exc:
                        if (
                            "bends" not in traits
                            or "道路间距" not in str(exc)
                            or scale == 0.42
                        ):
                            raise
            if (
                areas
                and not terrain["waterM"]
                and not r.get("fly")
                and any(a["zone"] == "center" and a["share"] >= 0.1 for a in areas)
            ):
                # Keep peripheral access; leave the centre free of through streets.
                if all(
                    isinstance(r.get(k), list) and len(r[k]) >= 2
                    for k in ("along", "across")
                ):
                    outer = {k: [r[k][0], r[k][-1]] for k in ("along", "across")}
                    try:
                        return relief.fit_network(
                            run, p, ds, terrain, dict(r, **outer), text
                        )
                    except Invalid:
                        run.check()
            return relief.fit_network(run, p, ds, terrain, r, text)

        network, (net, graph, fixed, lots) = propose(
            run,
            "D",
            "propose",
            civic.ROUTES
            + sizing.ZONING
            + (
                " 已有贯穿河道，bridges 取1至5。"
                if terrain["waterM"]
                else " 当前实测无贯穿河道，bridges 只能是0。"
            )
            + (
                " 护城河的两座门桥由系统另建，若无贯穿河流必须填 bridges=0。"
                if "moat" in traits
                else ""
            )
            if period
            else relief.ROUTES
            + sizing.ZONING
            + relief.guidance(p, terrain)
            + (
                " 普通道路避让 openAreas 大片用地，中央公园仅保留外围通路。用户未明确要求时禁止高架，fly=0，liftM=0。"
                if areas
                else ""
            ),
            dict(ctx, districts=ds),
            adapt,
            recovery_title="D · 谷地曲线和跨区线路",
            default=(lambda: civic.route_candidate(p, terrain)) if period else None,
        )
        if period:
            blocks = []
            if ferry.count(waterfront_plan):
                network = dict(network)
                ferry.allocate(p, network, net, graph)
            extra["settlement"] = net
            paired = net.get("sitePairs", {}).get("placed", [])
            for row in pairs:
                if not any(entry["a"] == row["a"] for entry in paired):
                    run.warnings.append(
                        f"{row['a']}与{row['b']}未找到同桥两岸的合适地块，已分开选址"
                        if row["relation"] == "across"
                        else f"{row['a']}与{row['b']}未能共用一个地块，已分开选址"
                    )
            if channel:
                run.log("aqueduct_route", **net["aqueduct"])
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
    if areas:
        extra["openAreas"] = open_land.design(run, propose, root, text, areas, ds)
    if waterfront_plan and waterfront_plan["items"]:
        extra["waterDesign"] = waterfront.design(
            run, propose, root, text, waterfront_plan, terrain
        )

    if natural and not period:
        link = run.part(root, "world", "crossing", "跨区桥梁与匝道")
        extra["linkStyle"] = landscape.design_link(
            run, link, dict(terrain=terrain, routes=network), text, propose
        )
        run.deliver(
            link, link.brief(), {next(iter(link.scope)): extra["linkStyle"]}, uid()
        )
    focus = [dict(a, index=j + 1) for a, _, _, j in fixed if a["type"] == "building"]

    designs, owners = plan.prototypes(focus)
    if len(designs) != len(focus):
        run.log("shared_designs", instances=len(focus), designs=len(designs))

    facades = {}
    active_program = program if not (period or offshore) else None
    if book and not refine and not active_program:
        facades = batch.collect(
            run,
            root,
            "facadeBatch",
            civic.FACADE if period else plan.FACADE,
            dict(
                intent=text,
                style=p["style"],
                night=p["night"],
                scene=book.scene,
                zoning=book.zoning,
                terrain=ctx.get("terrain"),
                footprintGuide=footprint,
            ),
            {
                "d" + str(i): dict(
                    district=d, plots=sum(1 for lot in lots if lot[-1] == i)
                )
                for i, d in enumerate(ds)
            },
            lambda _, r: civic.facade(r) if period else plan.facade(r),
        )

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
                    buildings=designs,
                    footprintGuide=footprint,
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
                lambda r: plan.focus(r, len(designs), distinct=False),
                task,
                alternative=lambda _: [],
            )
            run.deliver(task, task.brief(), {next(iter(task.scope)): result}, uid())
            return result
        name = "沿街设施" if i == len(ds) else ds[i]["name"]
        task = run.part(root, "world", "district" + str(i), name)
        if "d" + str(i) in facades:
            result = facades["d" + str(i)]
        elif period:
            streets = i == len(ds)

            def check_street(reply):
                return civic.street(
                    reply, fortress=bool(net["radiusM"]), crossing=bool(net["bridges"])
                )

            result = propose(
                run,
                "E",
                "build",
                civic.STREET if streets else civic.FACADE,
                dict(ctx, roads=network, districts=ds, assigned=name),
                check_street if streets else civic.facade,
                task,
                recovery_title="E · " + name,
                default=(
                    "沿用规划路网和桥位，先按砂土路和普通石木材料建造，待核对街景",
                    dict(
                        pavement="sand",
                        wall="stone",
                        gateRoof="tile",
                        wallHeightM=10,
                        towers=12,
                        bridge="stone",
                        groves=0.6,
                    ),
                )
                if streets
                else None,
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

    if offshore:
        replies = parallel(
            design, list(range(len(ds))) + ([len(ds) + 1] if focus else [])
        )
        replies.insert(len(ds), dict(kit=[], pavement="paving", transport="walk"))
    else:
        replies = parallel(design, range(len(ds) + 1 + bool(focus and not period)))
    styles, street = replies[: len(ds)], replies[len(ds)]
    if period and (span := (waterfront_plan or {}).get("crossing")):
        if span["material"] != "auto":
            street = dict(street, bridge=span["material"])
    focused = (
        [replies[-1][owner] for owner in owners]
        if focus and not period and replies[-1]
        else []
    )
    if book or planned:
        other = [row for row in designs if row["name"] not in planned]
        rows = (
            book.envelopes(root, ds, other, ctx.get("terrain"), styles)
            if book
            else [[] for _ in range(len(ds) + len(other))]
        )
        drafts = iter(rows[len(ds) :])
        resolved = [
            [envelope.landmark_recipe(planned[row["name"]])]
            if row["name"] in planned
            else next(drafts)
            for row in designs
        ]
        extra["envelopes"] = rows[: len(ds)] + [resolved[owner] for owner in owners]
    if period:
        require(book and all(extra["envelopes"]), "传统建筑必须有独立的翼楼设计")
    occupied = {}
    occupied_program = active_program
    if (
        planned
        and getattr(flow, "builder", None)
        and not (period or offshore)
        and getattr(run.model, "landmark_design", False)
    ):
        rows = (active_program or {}).get("buildings", [])
        exterior = [
            dict(
                name=name,
                levels=info["levels"],
                rooms=[],
                quote=text,
                exteriorOnly=True,
            )
            for name, info in planned.items()
            if not info["interior"] and not any(b["name"] == name for b in rows)
        ]
        if exterior:
            occupied_program = dict(buildings=rows + exterior)
    if active_program:
        extra["districtProgram"] = active_program
        if active_program["gallery"]:
            extra["galleryPlans"] = gallery.design(
                run,
                root,
                ds,
                lots,
                styles,
                active_program,
                text,
                propose,
                buildings=list(
                    layout.buildings(p, ds, fixed, lots, dict(fill=1, front=1), seed)
                ),
            )
    if occupied_program:
        occupied = hubs.prepare(
            flow, root, text, occupied_program, p, book, propose, planned=planned
        )
        extra["occupiedAssets"] = {
            name: entry[1][0].id for name, entry in occupied.items()
        }
    elif program:
        run.warnings.append("所选聚落流程仅交付外部，未建单体内部或楼间连廊")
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
    limit = (4 if vision else 3) if refine else 2
    attempts = []
    winner = None
    for step in range(limit):
        run.check()
        run.stage = f"城市渲染与像素复查 · 第 {step + 1} 轮"
        try:
            candidate = source
            for trial in range(5):
                value = build(
                    run,
                    candidate,
                    fixed,
                    lots,
                    blocks,
                    styles,
                    street,
                    adjust,
                    seed,
                    cache,
                    step == 0 and trial == 0,
                    **(dict(occupied=occupied) if occupied else {}),
                )
                try:
                    SceneCheck().run(value)
                    break
                except Conflict as exc:
                    built = value.data["settings"]["parametric"]
                    if (
                        trial < 4
                        and "floor_0001" in exc.detail["objects"]
                        and any(
                            r["connected"]
                            for r in built.get("settlement", {}).get("millRaces", [])
                        )
                    ):
                        run.log(
                            "discharge_repair", conflict=exc.detail, attempt=trial + 1
                        )
                        candidate = dict(candidate, omitDischarge=True)
                        cache.clear()
                        render_cache.clear()
                        continue
                    town = candidate.get("settlement", {})
                    rural_info = town.get("rural", {})
                    if (
                        trial < 4
                        and rural_info.get("grade")
                        and "floor_0001" in exc.detail["objects"]
                        and not any(
                            k.startswith(("item_pier", "item_vessel"))
                            for k in exc.detail["objects"]
                        )
                    ):
                        run.log("grade_repair", conflict=exc.detail, attempt=trial + 1)
                        base_rural = {
                            k: v for k, v in rural_info.items() if k != "grade"
                        }
                        candidate = dict(
                            candidate,
                            settlement=dict(town, rural=base_rural, gradeDeferred=True),
                        )
                        cache.clear()
                        render_cache.clear()
                        continue
                    receipt = built.get("waterEvidence", {})
                    bad = [
                        v["originM"]
                        for v in receipt.get("instances", [])
                        if v["id"] in exc.detail["objects"]
                    ]
                    if not bad or trial == 4:
                        raise
                    run.log("berth_repair", conflict=exc.detail, attempt=trial + 1)
                    candidate = dict(
                        candidate,
                        excludedBanksM=candidate.get("excludedBanksM", []) + bad,
                    )
                    if trial == 3:
                        candidate["omitBerths"] = True
                    cache.clear()
                    render_cache.clear()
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
            envelope=stats.get("envelopeM"),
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
        if not refine and step == 0:
            correction = quality.visibility_adjustment(
                stats, adjust, period or offshore, packed
            )
            if not correction:
                break
            adjust = correction
            run.log("visibility_adjustment", adjust=adjust)
            continue
        if step == limit - 1 or (step and record["loss"] < 0.025):
            break

        if (natural or offshore) and layouts[winner][0] is not source:
            source, fixed, lots, blocks = layouts[winner]
            styles = source["styles"]
            if not offshore:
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
        if period or offshore:
            incumbent = history[winner]
            lower = sorted(
                set(incumbent["adjust"].get("lower", [])).union(
                    vernacular.sight_correction(incumbent["measurements"])
                )
            )
            if lower:
                adjust["lower"] = lower
                run.log("sight_correction", sourceRound=winner + 1, lower=lower)
        if offshore:
            measured = history[winner]["measurements"]
            evaluation = history[winner]["quality"]
            if (
                evaluation.get("replan")
                or abs(measured["coverage"] - p["coverage"]) > 0.055
                or measured["hiddenLandmarks"]
            ):
                try:
                    suggestion = run.ask(
                        "D",
                        "propose",
                        marine.GUIDE
                        + " 根据实测覆盖率及阻挡情况调整平台阵列或水道间距。保留所有指定设施和水上连接。",
                        dict(
                            ctx,
                            current=source["roads"],
                            measurements=measured,
                            review=evaluation,
                        ),
                    )
                    revised, anchors, parcels = marine.plan(p, ds, suggestion)
                except Invalid as exc:
                    from wb.composition.recovery import recoverable

                    run.check()
                    if not recoverable(exc):
                        raise
                    run.log("route_rollback", reason=str(exc)[:200])
                else:
                    if suggestion != source["roads"]:
                        blocks = revised["decksM"]
                        source = dict(
                            source,
                            marine=revised,
                            roads=suggestion,
                            graph=dict(junctions=len(blocks)),
                        )
                        fixed, lots = anchors, parcels
                        adjust.pop("lower", None)
                        cache.clear()
                        render_cache.clear()
                        run.log("platform_revision", step=step + 1, network=suggestion)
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
    if p.get("rural", {}).get("common") and not cfg.get("settlement", {}).get(
        "rural", {}
    ).get("common"):
        run.warnings.append("未能在既有道路与地块间容纳完整住宅围合，保留普通组团")
    for area, proof in zip(cfg.get("openAreas", areas), cfg.get("openEvidence", [])):
        if area.get("detail", {}).get("uphill", "none") != "none" and not proof.get(
            "terraceReliefM"
        ):
            run.warnings.append(
                area["name"] + " · 分散地块无法满足连续梯级要求，需扩大连片用地"
            )
        if area.get("bank") in shore_land.LABELS:
            run.log("land_bank", name=area["name"], proof=proof)
            if not proof.get("nearBank"):
                run.warnings.append(
                    area["name"] + " · 未能核实连续用地贴近指定岸线，请检查保留的地块"
                )
    for race in cfg.get("settlement", {}).get("millRaces", []):
        run.log("mill_race", **race)
        if not race["connected"]:
            run.warnings.append(
                race["name"] + " · 未找到避开其他用地的安全退水路径，暂保留本地水槽"
            )
    if cfg.get("settlement", {}).get("gradeDeferred"):
        run.warnings.append(
            "坡地宅基与场地冲突，已退回同标高宅基，保留地块间的自然起伏"
        )
    if cfg.get("waterEvidence"):
        run.warnings.extend(waterfront.shortages(cfg["waterEvidence"]))
    cfg.update(
        visual=dict(
            version="Render-4" if packed else "Render-3",
            refine=refine,
            rounds=history,
            selected=index + 1,
        )
    )
    if (
        program
        and program["gallery"]
        and len(cfg.get("galleries", [])) < max(1, program["links"])
    ):
        run.warnings.append(
            "楼间连廊可用地块不足，实际交付 "
            + str(len(cfg.get("galleries", [])))
            + " 跨"
        )
    if active_program:
        run.log(
            "district_delivery",
            occupied=hubs.measure(value.data["objects"]),
            bridges=cfg.get("galleries", []),
        )
    run.log("city_selected", step=index + 1, loss=history[index]["loss"])
    run.deliver(
        root, root.brief(), {"world": value.data["settings"]["layoutRef"]}, uid()
    )
    return value, True
