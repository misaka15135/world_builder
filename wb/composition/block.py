"""StreetBlock-1. Two independently designed frontages. WIR-C2, ENU m and rad."""

from math import floor, pi

from wb import street_life
from wb.common import canonical, digest, fields, number, require, uid
from wb.tasks import parallel

from . import (
    bearings,
    doorstep,
    landscape,
    recovery,
    street_brief,
    street_edge,
    street_grade,
    streetscape,
)

VERSION = "StreetBlock-1"

STREET = """你是道路与地块规划师 D。决定建筑是否适合沿同一条地面街道面对面排列。适用于有明确街道需求的紧凑用地。院落在单体外廓之外另占地。园区、禁路、中央广场围合、跨水、高架、独立山谷、需要多条平行主路或不适合此布局时只返回 {"kind":"free"} 让其他规划师接管。
沿街时返回 {"kind":"street","axis":"x","widthM":6,"corner":true,"service":false,"riseM":0,"deck":"road","planting":"broadleaf","sides":{"原型id":"both"}}。
axis 为主街正向 x 东或 y 北。widthM 宽4至9米。corner 表示在主街起点设相交次街，service 表示需要从次街接通两侧后勤巷。只有主街时两项均为 false。riseM 是顺主街的地形总高差，平地取0，坡地按需要给出高差，实际按坡段长度限幅。deck 为 road、paving 或 stone。planting 选适合气候与时代的路侧植物，palm 棕榈、broadleaf 阔叶、pine 针叶。指定数量的树、禁树或不适合绿化时选 none。
sides 覆盖每个原型 id。沿街正向行进时，left 左侧、right 右侧、both 分列两侧。面向街道的设施与树木分配在步行道外缘，建筑留出主入口。街角服务建筑优先靠近路口。按原文而非设计师推测判断道路、坡度与运货需求。"""

PATH_GUIDE = """ 街道朝向和高程分别设计。另交 driftM 表示主街末端相对起点的横向偏移（米），正向行进时向左为正，向右为负，范围 -20 到20。正交、明确方位或固定场地取0。原话需要斜向走街、偏轴街巷时按街长的约一至两成给非零横移，可正可负。仅有坡度则用 riseM。传统步行街按实际材料选 stone 或 paving，road 含现代车道线和路口斑马线。道路规划必须考虑两侧后门如何进货，后勤运输不能只靠门前人行道。"""

ROW = """你是街道一侧的独立环境建筑师 E。只为 lots 中本侧地块逐一作决定。不能改动其他侧或跨街公共设施。按给出的顺序每户交一行，只返回 {"lots":[["地块id","home","wall","porch","left",3.5,"lowHip",3,"teal","none","hood"]]}。
各列依次为地块id、首层用途、院界、入口附体、附体偏向、前退距米、屋顶、正面开间数、门窗材质、展品、遮篷。
用途 home 居住窗板，retail 顾客服务橱窗，work 作业高窗，plain 沿用原方案。院界 wall 矮墙、picket 木栅、hedge 植篱、open 无院。要求带院时必须有院界。附体可用 porch 门廊、pergola 花架、bay 侧翼小屋、none 无附体。偏向 left 或 right 按从街看向该栋的方向。前退距 1.5到5米，有院至少3米，附体至少3米。临街商铺通常不设院界。
屋顶 keep 保留建筑师方案，或正面山墙 gable、侧面山墙 crossGable、浅四坡 lowHip、四坡 hip、女儿墙 parapet、平顶 flat。开间取 allowedBays 中整数，0 保持原样。房高、室内或明确要求优先，冲突时保留建筑师方案。门窗色从 palette 选。展品仅 retail 可按真实商品选 pots 陶罐、frames 画板、cases 提包、dials 时钟、folios 书册；制作与零售并存时按临街展示要求选 retail。服务行业禁止用以上商品替代设备。非销售型服务使用 none，店内专业服务设备另由室内设计步骤安排。仅明确要求室外滚筒时用 drums 在开放前场建造设备（仅 retail 或 work，院界 open，退距至少 3 米，附体 none）。遮篷 hood、cloth、none。优先体现街角与中段、进货面与生活面之间的差别，除非要求统一，同侧住宅混合使用不同方向的山墙与四坡顶。相邻同类建筑避免重复相同的院界、附体、退距与轮廓组合。"""


def eligible(run, p, site, specs, text):
    intent = run.intent or {}
    buildings = [o for o in specs.values() if "building" in o["features"]]
    limits = landscape.road_limits(text)
    return (
        getattr(run.model, "street_blocks", False)
        and intent.get("scope") == "site"
        and p["environment"] == "outdoor"
        and not any(p["aisle"])
        and not site.get("terrain", {}).get("waterM")
        and not limits["ban"]
        and not limits["blocked"]
        and len(limits["required"]) <= 1
        and intent.get("network") != "forbidden"
        and not any(
            link["mode"] in ("water", "span", "sealed", "enclose", "aqueduct")
            for link in intent.get("links", [])
        )
        and 2 <= sum(o["count"] for o in buildings) <= 16
        and all(o["mount"] == "floor" for o in specs.values())
        and all(
            o["size"][2] >= 3 and 5 <= o["size"][0] <= 35 and 4 <= o["size"][1] <= 40
            for o in buildings
        )
        and all(max(o["size"][:2]) <= 8 for o in specs.values() if o not in buildings)
        and sum(o["count"] for o in specs.values()) <= 60
    )


def distribute(r, specs, text):
    if r.get("kind") == "free":
        return None
    fields(
        r,
        "kind axis widthM corner service riseM deck sides"
        + (" planting" if "planting" in r else "")
        + (" driftM" if "driftM" in r else ""),
    )
    require(
        r["kind"] == "street"
        and r["axis"] in ("x", "y")
        and number(r["widthM"], 4, 9)
        and type(r["corner"]) is bool
        and type(r["service"]) is bool
        and number(r["riseM"], -8, 8)
        and number(r.get("driftM", 0), -20, 20)
        and r.get("planting", "none") in ("none", "palm", "broadleaf", "pine")
        and r["deck"] in ("road", "stone", "paving"),
        "核对街道方向、宽度、坡差与材质",
    )
    require(
        not landscape.transverse_axes(text)
        or r["axis"] not in landscape.transverse_axes(text),
        "主街必须沿原话指定的行进方向",
    )
    require(
        not r.get("driftM") or not landscape.transverse_axes(text),
        "明确正交方向时 driftM 取 0",
    )
    sides = r["sides"]
    require(
        isinstance(sides, dict)
        and sides.keys() == specs.keys()
        and all(v in ("left", "right", "both") for v in sides.values()),
        "sides 必须覆盖全部原型，每项填 left、right 或 both",
    )
    lines = {1: [], -1: []}
    props = []
    # Single destinations take the corner slots before repeated dwellings.
    for key, o in sorted(
        specs.items(),
        key=lambda kv: ("building" not in kv[1]["features"], kv[1]["count"]),
    ):
        for j in range(o["count"]):
            side = 1 if sides[key] == "left" else -1
            if sides[key] == "both":
                side = (
                    min(lines, key=lambda v: len(lines[v]))
                    if "building" in o["features"]
                    else (1 if j % 2 == 0 else -1)
                )
            row = dict(
                id=f"{key}_{j + 1}", key=key, index=j, side=side, sizeM=o["size"]
            )
            if "building" in o["features"]:
                from wb.architecture import capacity

                row["allowedBays"] = [0] + [
                    b for b in capacity(o["size"])["bays"] if b >= 3
                ]
                row["column"] = len(lines[side])
                lines[side].append(row)
            else:
                props.append(row)
    return r, lines, props


PALETTE = (
    "oak",
    "walnut",
    "ivory",
    "tile",
    "slate",
    "teal",
    "sage",
    "pine",
    "wine",
    "brick",
    "ochre",
    "iron",
    "steel",
    "cream",
    "cobalt",
)


def decisions(reply, lots):
    entries = reply["lots"]
    require(
        isinstance(entries, list) and len(entries) == len(lots), "按地块原顺序各交一行"
    )
    result = []
    for row, lot in zip(entries, lots):
        require(
            isinstance(row, list) and len(row) == 11 and row[0] == lot["id"],
            "地块顺序或列数不正确，每行十一项，当前应为 " + lot["id"],
        )
        _, mode, gate, wing, hand, depth, roof, bays, col, goods, shade = row
        require(
            mode in ("plain", "home", "work", "retail")
            and gate in ("wall", "picket", "hedge", "open")
            and wing in ("porch", "pergola", "bay", "none")
            and hand in ("left", "right")
            and number(depth, 1.5 if gate == "open" and wing == "none" else 3, 5)
            and roof
            in ("keep", "lowHip", "hip", "parapet", "flat", "gable", "crossGable")
            and type(bays) is int
            and bays in lot["allowedBays"]
            and col in PALETTE
            and (
                goods == "none"
                or (
                    mode == "retail"
                    and goods in ("pots", "frames", "cases", "dials", "folios")
                )
                or (
                    goods == "drums"
                    and mode in ("retail", "work")
                    and gate == "open"
                    and wing == "none"
                    and depth >= 3
                )
            )
            and shade in ("none", "hood", "cloth"),
            lot["id"]
            + " 请核对院界、附体、退距、开间和材质限制。有院界或附体时退距至少3米",
        )
        result.append(
            dict(
                lot,
                mode=mode,
                gate=gate,
                wing=wing,
                hand=hand,
                setbackM=depth,
                roof=roof,
                bays=bays,
                color=col,
                goods=goods,
                shade=shade,
            )
        )
    yards = reply.get("yards", {})
    require(
        isinstance(yards, dict) and set(yards) <= {r["id"] for r in result},
        "后院只列本侧地块",
    )
    for row in result:
        yard = yards.get(row["id"], "none")
        require(
            yard == "none"
            or (yard == "loading" and row["mode"] in ("work", "retail"))
            or (yard in ("drying", "arbor") and row["mode"] == "home"),
            "后院设施与本户用途不一致",
        )
        if yard != "none":
            row["yard"] = yard
    pocket = reply.get("pocket", "none")
    require(pocket in ("none", "rest", "garden"), "核对临街空地用途")
    if pocket != "none" and result:
        result[-1]["pocket"] = pocket
    return result


def plan(run, p, site, specs, text, propose):
    if not eligible(run, p, site, specs, text):
        return None
    decision = propose(
        run,
        "D",
        "propose",
        STREET
        + (PATH_GUIDE if getattr(run.model, "trade_floor", False) else "")
        + (street_grade.GUIDE if getattr(run.model, "street_design", False) else ""),
        dict(intent=text, site=site, plan=p, requiredSideKeys=list(specs)),
        lambda r: distribute(r, specs, text),
        alternative=lambda exc: None,
    )
    if not decision:
        return None
    street, lines, props = decision
    if getattr(run.model, "street_design", False) or street["riseM"] < 0:
        street = dict(street, profileVersion=street_grade.VERSION)
        street.setdefault("driftM", 0)
        if getattr(run.model, "street_design", False):
            street = street_brief.reconcile(run, street, lines, specs, text, propose)
            if getattr(run.model, "street_bearings", False):
                street, lines = bearings.reconcile(
                    run, street, lines, specs, text, propose
                )
    root = run.delegate(
        None, "沿街地块分配", ["fronts"], digest(canonical([p, street]))
    )

    def design(side):
        rows = lines[side]
        if not rows:
            return []
        title = "左侧" if side == 1 else "右侧"
        task = run.part(
            root,
            "fronts",
            "left" if side == 1 else "right",
            "街道" + title + " · 逐户退界与附体",
        )

        def fallback(exc):
            run.warnings.append(title + "逐户设计未通过，保留建筑原型与开放退界")
            return decisions(
                dict(
                    lots=[
                        [
                            r["id"],
                            "plain",
                            "open",
                            "none",
                            "left",
                            2,
                            "keep",
                            0,
                            "oak",
                            "none",
                            "none",
                        ]
                        for r in rows
                    ]
                ),
                rows,
            )

        modern = getattr(run.model, "street_design", False)
        extras = {
            k: spec for k, spec in specs.items() if "building" not in spec["features"]
        }

        retained = []

        def check_row(reply):
            decided = decisions(reply, rows)
            if modern:
                doorstep.assign(reply, decided, text, street)
                retained.append([dict(row) for row in decided])
                street_edge.finish(reply, decided, street)
            return decided

        def retain_base(exc):
            if retained:
                run.warnings.append(
                    title + "材质或坡侧景观未通过，保留已核对的院界、入口和屋面"
                )
                return retained[-1]
            return fallback(exc)

        result = propose(
            run,
            "E",
            "propose",
            ROW
            + " 低层坡屋顶优先 gable、crossGable、hip，避免不必要的浅坡。明确要求布篷或遮阳篷时选 cloth，按原文指定色选择门窗色，不能套用到相邻地块。"
            + (street_edge.GUIDE if modern else "")
            + (
                (doorstep.ASSIGNED if "brief" in rows[0] else doorstep.GUIDE)
                if modern
                else ""
            )
            + (
                streetscape.GUIDE
                if "driftM" in street
                and street.get("planting", "none") != "none"
                and len(rows) < len(lines[-side])
                and street.get("bearings", {}).get("space", "none") == "none"
                else ""
            )
            + (
                " 沿街背后有后勤巷，另交 yards 对象，为本侧每个地块 id 指定静态后院用途。work 和 retail 按物流选 loading 带棚卸货位，home 结合气候与住户选择 drying 晾晒架或 arbor 格栅凉棚。邻户按需要变化。未使用或不符合时代选 none。"
                if street["service"] and getattr(run.model, "street_life", False)
                else ""
            ),
            dict(
                intent=text,
                street=street,
                side=title,
                lots=rows,
                types={r["key"]: specs[r["key"]] for r in rows},
                palette=PALETTE,
                style=p["style"],
                **(
                    {
                        "otherProps": extras,
                        "wallPalette": street_edge.WALL,
                        "roofPalette": street_edge.TOP,
                    }
                    if modern
                    else {}
                ),
            ),
            check_row,
            task,
            alternative=retain_base,
        )
        if modern:
            for lot in result:
                street_brief.retain_exterior(lot, specs[lot["key"]])
        if getattr(run.model, "street_life", False):
            for row in result:
                street_life.select(run, task, row, specs[row["key"]], text, propose)
        run.deliver(
            task,
            task.brief(),
            {next(iter(task.scope)): digest(canonical(result))},
            uid(),
        )
        run.log("street_row", task=task.id, side=title, lots=result)
        return result

    lots = [v for rows in parallel(design, [1, -1]) for v in rows]
    for lot in lots:
        if lot.get("brief", {}).get("entry", "none") != "none" and not lot.get(
            "doorstep"
        ):
            run.warnings.append(lot["id"] + " · 门前设施未能布置，保留原型与出入空间")
    run.deliver(root, root.brief(), {"fronts": digest(canonical(lots))}, uid())
    result = fit(p, specs, street, lots, props)
    if result and bearings.reserve(street, lots) and not result[0].get("pocket"):
        run.warnings.append("街道没有足够用地或净高，未建独立休憩空间")
    if result and "grade" in result[0]:
        profile = result[0]["grade"]
        run.log("street_grade", **profile)
        if not profile["riseM"]:
            run.warnings.append("固定场地缺少坡段或净高，未实现纵坡")
    if not result:
        run.log("street_deferred", reason="固定场地或路侧带不能容纳全部原型")
    return result


def fit(p, specs, street, lots, props):
    """Fit opposing parcels to level shelves and connect them by graded strips."""
    # Leave the two design submissions intact for review and digest checks.
    lots = [dict(row) for row in lots]
    axis = street["axis"]
    along, across, h = (
        p["size"] if axis == "x" else [p["size"][1], p["size"][0], p["size"][2]]
    )
    turn = street["corner"] or street["service"]
    apron = 7 if turn else 1
    n = max(v["column"] for v in lots) + 1
    area = bearings.reserve(street, lots)
    if area:
        n = max(n, area["column"] + 1)
    gap = 4
    min_front = 2 * max([0] + [v["sizeM"][0] for v in props]) + 2.2
    widths = [
        max(
            [min_front, 9 if area and j == area["column"] else 0]
            + [r["sizeM"][0] + 2.4 for r in lots if r["column"] == j]
        )
        for j in range(n)
    ]
    extras = max([0] + [v["sizeM"][1] for v in props])
    verge = extras + 0.65 if extras else 0.8
    planting = street.get("planting", "none")
    if planting != "none" and not p["fixedSite"]:
        verge = max(verge, 2.8)
    minimum = sum(widths) + (n - 1) * gap + apron + 1
    tallest = max(o["size"][2] for o in specs.values())
    if area:
        tallest = max(tallest, 5.65 if area["use"] == "garden" else 1.4)
    reach, delta = street_grade.reserve(street, p, along, minimum, h - tallest - 0.125)
    minimum += 2 * reach
    drift = street.get("driftM", 0)
    grade = 0
    if drift and p["fixedSite"]:
        return None
    if drift:
        length = max(minimum, along) - apron
        drift = max(-length * 0.24, min(length * 0.24, drift))
        grade = drift / length
        # An axis-aligned prop needs the full curb offset across its width.
        for prop in props:
            w, d, _ = prop["sizeM"]
            verge = max(verge, d + abs(grade) * w + 0.18)
    half = street["widthM"] / 2
    walk = half + verge + 1.6
    rear = 4 if street["service"] else 0
    margins = {
        s: walk
        + rear
        + max(
            [2]
            + [
                r["sizeM"][1]
                + r["setbackM"]
                + (3.6 if rear and r.get("yard") and not p["fixedSite"] else 1)
                for r in lots
                if r["side"] == s
            ]
        )
        for s in (1, -1)
    }
    if area:
        side = area["side"]
        margins[side] = max(margins[side], walk + rear + 9.3)
    if drift:
        for s in (-1, 1):
            margins[s] += abs(drift) / 2 + abs(grade) * max(
                [0] + [r["sizeM"][0] / 2 + 0.85 for r in lots if r["side"] == s]
            )
    if p["fixedSite"] and (
        along < minimum or across < sum(margins.values()) or tallest + 0.125 > h
    ):
        if area:
            restored = fit(
                p,
                specs,
                dict(street, bearings=dict(street["bearings"], space="none")),
                [{k: v for k, v in l.items() if k != "pocket"} for l in lots],
                props,
            )
            if restored:
                restored[0]["street"] = street
            return restored
        return None
    along = max(along, minimum)
    across = max(across, sum(margins.values()))
    centre = margins[-1] + (across - sum(margins.values())) / 2
    rise = floor(8 * min(street["riseM"], 0.375 * (n - 1))) / 8
    graded = (
        street.get("profileVersion") == street_grade.VERSION and street["riseM"] != 0
    )
    if graded:
        rise = 0

    path = dict(version=streetscape.VERSION, startM=apron, endM=along, driftM=drift)

    def pose(u, v, z, side):
        angle = 0 if side == 1 else pi
        return [u, v, z, angle] if axis == "x" else [across - v, u, z, angle + pi / 2]

    pos = {k: [None] * o["count"] for k, o in specs.items()}
    shelves = []
    start = apron + reach
    for j, width in enumerate(widths):
        stop = start + width + (along - minimum) / n
        z = 0.125 + round(rise * 8 * j / max(1, n - 1)) / 8
        shelves.append([start, stop, z])
        start = stop + gap
    if graded:
        longitudinal = street_grade.profile(street, shelves, reach, delta, along)
        rise = longitudinal["riseM"]
    if p["fixedSite"] and tallest + 0.125 + abs(rise) > h + 1e-7:
        return None
    h = max(h, tallest + 0.125 + abs(rise))
    size = [along, across, h] if axis == "x" else [across, along, h]
    for lot in lots:
        a, b, z = shelves[lot["column"]]
        s = lot["side"]
        u = (a + b) / 2
        gapM = abs(grade) * (lot["sizeM"][0] / 2 + 0.85) if drift else 0
        curb = centre + offset(path, u) + s * (walk + gapM)
        if drift:
            lot["apronM"] = gapM
        v = curb + s * (lot["setbackM"] + lot["sizeM"][1] / 2)
        pos[lot["key"]][lot["index"]] = pose(u, v, z, s)
        edge = across - centre if s == 1 else centre
        lot["rearDepthM"] = (
            round(
                edge - s * (curb - centre) - lot["setbackM"] - lot["sizeM"][1] - rear, 6
            )
            if rear
            else 0
        )
        lot["gatePose"] = pose(u, curb, z, s)
        if lot.get("yard") and lot["rearDepthM"] < 3.4:
            lot["deferredYard"] = lot.pop("yard")
    # Place curbside objects on flat strips. Preserve an unobstructed gate axis.
    occupied = {s: [] for s in (1, -1)}
    for row in sorted(props, key=lambda r: -r["sizeM"][0]):
        w, d, _ = row["sizeM"]
        if drift and d + abs(grade) * w > verge - 0.12:
            return None
        candidates = []
        for s in (row["side"], -row["side"]):
            if s != row["side"] and street["sides"][row["key"]] != "both":
                continue
            for j, (a, b, z) in enumerate(shelves):
                for u in (a + 0.16 + w / 2, b - 0.16 - w / 2):
                    if (
                        u - w / 2 < a
                        or u + w / 2 > b
                        or abs(u - (a + b) / 2) < w / 2 + 0.83
                    ):
                        continue
                    if all(
                        abs(u - x) > (w + span) / 2 + 0.15 for x, span in occupied[s]
                    ):
                        candidates.append((len(occupied[s]), j, s, u, z))
            if candidates:
                break
        if not candidates:
            return None
        _, j, s, u, z = min(candidates)
        occupied[s].append((u, w))
        pos[row["key"]][row["index"]] = pose(
            u, centre + offset(path, u) + s * (half + verge / 2), z, s
        )
    trees = []
    for lot in lots:
        a, b, z = shelves[lot["column"]]
        s = lot["side"]
        lot["planting"] = planting
        if planting == "none" or verge < 2.8 or h - z < 5.8:
            continue
        ends = (a + 1.48, b - 1.48)
        for u in ends if s == 1 else ends[::-1]:
            if abs(u - (a + b) / 2) < 2.25 or any(
                abs(u - x) < span / 2 + 1.48 for x, span in occupied[s]
            ):
                continue
            trees.append(
                dict(
                    kind=planting,
                    pose=pose(
                        u, centre + offset(path, u) + s * (half + verge / 2), z, s
                    ),
                    heightM=round(3.0 + ((3 * lot["column"] + s) % 5) * 0.32, 2),
                )
            )
            break
    block = dict(
        trees=trees,
        version=VERSION,
        street=street,
        shelves=shelves,
        lots=lots,
        axis=axis,
        alongM=along,
        acrossM=across,
        centerM=centre,
        walkM=walk,
        vergeM=verge,
        rearM=rear,
        turn=turn,
        riseM=shelves[-1][2] - shelves[0][2],
    )
    if graded:
        block.update(grade=longitudinal, riseM=rise)
    if "driftM" in street:
        block["path"] = path
        streetscape.propose(block, h, pose, area)
        street_edge.plan(block, h, pose)
    return block, dict(p, size=size), pos


def offset(path, u):
    """Lateral offset in metres along the street before the axis transform."""
    if not path or not path["driftM"]:
        return 0
    fraction = (u - path["startM"]) / (path["endM"] - path["startM"])
    return path["driftM"] * (max(0, min(1, fraction)) - 0.5)


def corridors(block, bounds=None):
    d = block["acrossM"]
    length = block["alongM"]
    half = block["street"]["widthM"] / 2
    v = block["centerM"]
    # For a slanted segment, intersect the longitudinal object interval
    # before taking the lateral envelope. A whole-road AABB rejects tree pits.
    i = int(block["axis"] == "y")
    a, b = (bounds[0][i], bounds[1][i]) if bounds is not None else (0, length)
    lo, hi = sorted(offset(block.get("path"), u) for u in (a, b))
    rects = [(0, v + lo - half, length, v + hi + half)]
    if block["turn"]:
        rects.append((0, 0, 7, d))
    if rear := block["rearM"]:
        rects.extend([(0, 0, length, rear), (0, d - rear, length, d)])
    for x0, y0, x1, y1 in rects:
        if block["axis"] == "y":
            x0, y0, x1, y1 = d - y1, x0, d - y0, x1
        yield [x0, y0, 0, x1, y1, 0]


def variant(recipe, row, item):
    """Keep a partitioned floor plan and its furniture, including stair orientation."""
    from copy import deepcopy

    from wb import architecture, frontage

    if recipe.get("sheltered") or recipe.get("overrides"):
        return recipe
    revised = deepcopy(recipe)
    p = revised["plan"]
    if finish := row.get("finish"):
        p.update(wall=finish["wall"], roofColor=finish["roofColor"])
    cap = architecture.capacity(revised["sizeM"])
    roof = row["roof"]
    if roof == "hip" and cap["maxLevels"][roof] < p["levels"]:
        roof = "lowHip"
    # A row may comprise individually named houses. Protect bespoke rooms,
    # irrespective of whether the planner grouped the houses into a prototype.
    if p["rooms"] and (
        (row["mode"] != "home" and not row.get("fitout"))
        or recipe.get("subdivision")
        or recipe.get("interiorStudy")
        or recipe.get("streetFront")
        or any(recipe.get("fittings", []))
    ):
        return revised if row.get("finish") else recipe
    if roof != "keep" and cap["maxLevels"][roof] >= p["levels"]:
        p["roof"] = roof
    if (
        row["bays"]
        and row["bays"] in cap["bays"]
        and (not p["rooms"] or row.get("fitout"))
    ):
        p["bays"] = row["bays"]
    if row["mode"] != "plain" and p["bays"] >= 3 and p["windows"] and p["door"]:
        revised["streetFront"] = dict(
            version=frontage.VERSION,
            mode=row["mode"],
            goods="none" if row["goods"] == "drums" else row["goods"],
            rearDoor=bool(
                row["rearDepthM"]
                and row["mode"] in ("work", "retail")
                and (not p["rooms"] or row.get("fitout"))
            ),
            color=row["color"],
            shade=row["shade"],
            **({"fabric": row["fabric"]} if row.get("fabric") else {}),
            staging="tiered",
            quote=item["name"][:96],
        )
        street_life.prepare(revised, row, revised["streetFront"])
        if row.get("fitout") and not revised["streetFront"].get("fitout"):
            return recipe
    return revised


def check_rooms(before, after):
    previous = before.get("interiorLevels", {})
    current = after.get("interiorLevels", {})
    require(previous.keys() == current.keys(), "沿街变体的分层不一致")
    for key, level in previous.items():
        now = current[key]
        require(
            now["unique"]
            and level["groups"] == now["groups"]
            and level.get("spaces") == now.get("spaces"),
            "沿街变体的分室或家具分组出现变化",
        )
        if "missingRequested" in level:
            now["missingRequested"] = level["missingRequested"]


def install(flow, w, rows, ids, item, recipe, pair, individual):
    from wb import architecture, components
    from wb.common import Invalid
    from wb.component_edit import preflight

    cache = {}
    for row in rows:
        ident = ids[row["index"]]
        row["objectId"] = ident
        if not isinstance(recipe, dict):
            continue
        new = variant(recipe, row, item)
        key = digest(canonical([new["plan"], new.get("streetFront")]))
        if key not in cache:
            if new == recipe:
                cache[key] = recipe, pair
            else:
                try:
                    flow.run.check()
                    c = components.restore(new)
                    preflight(c)
                    asset, slots, evidence = architecture.realize(
                        c, flow.builder, flow.run.active
                    )
                    require(
                        evidence["triangles"] * item["count"] <= 2400000,
                        "沿街变体超过预算",
                    )
                    check_rooms(recipe["evidence"], evidence)
                    new["evidence"] = evidence
                    cache[key] = new, (components.attach(c, asset), slots)
                except Invalid as exc:
                    if not recovery.recoverable(exc):
                        raise
                    flow.run.warnings.append(
                        "沿街变体未通过，保留本栋原型 · "
                        + row["id"]
                        + " · "
                        + str(exc)[:96]
                    )
                    cache[key] = recipe, pair
        actual, built = cache[key]
        if row.get("fitout") and not actual.get("streetFront", {}).get("fitout"):
            flow.run.warnings.append(
                row["id"] + " · 专用店内设备未落地，请复核层数、分室和开间"
            )
        canopy = actual["evidence"].get("streetFront", {}).get("canopyPanels", {})
        if row.get("fabric") and row["fabric"]["color"] not in canopy:
            flow.run.warnings.append(
                row["id"] + " · 未核实遮篷的指定颜色，请对照立面检查"
            )
        if row.get("pitched") and actual["plan"]["roof"] not in (
            "gable",
            "hip",
            "crossGable",
            "lowHip",
        ):
            flow.run.warnings.append(row["id"] + " · 坡屋顶未落实，保留原有屋面")
        individual[ident] = actual
        name = "shape_lot_" + ident
        obj, _, colors = w.specs[ident]
        w.specs[ident] = obj, name, colors
        w.ready[name] = built
        row["built"] = dict(
            roof=actual["plan"]["roof"],
            wall=actual["plan"]["wall"],
            roofColor=actual["plan"]["roofColor"],
            bays=actual["plan"]["bays"],
            levels=actual["plan"]["levels"],
            front=actual.get("streetFront", {}).get("mode", "plain"),
            **({"canopyPanels": canopy} if canopy else {}),
            rearDoor=bool(actual.get("streetFront", {}).get("rearDoor")),
        )
        flow.run.log(
            "lot_built",
            lot=row["id"],
            instance=ident,
            actual=row["built"],
            asset=built[0].id,
        )
