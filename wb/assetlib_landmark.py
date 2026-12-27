"""LandmarkStock-1. Bounded full-fixture matching, WIR-C2 world ENU metres.

Inventory hints never prove capacity, approach clearances or sight lines.
Only independent units may enter the normal visual and geometry review.
"""

import re

from .primary_geometry import fit, subjects

VERSION = "LandmarkStock-1"
MAX_ROOMS = 3
MAX_TRIANGLES = 30000

# Required application labels, accepted categories, user of this facility.
# Cross-category terms are alternatives only within the same exact intent.
FACILITIES = {
    "cinemaScreen": ("电影银幕", "电子设备 公共设施 文体休闲 休闲娱乐", "观众"),
    "audienceRow": ("影厅排椅", "座椅 家具", "观众"),
    "audienceBank": ("影厅排椅", "座椅 家具", "观众"),
    "proscenium": ("演出舞台", "建筑构件 公共设施 文体休闲", "演职人员"),
    "billiardTable": ("台球桌", "文体休闲 休闲娱乐 桌台 家具", "球员"),
    "merchandiseRack": ("商品货架 双面 带货", "陈列用品 收纳家具 家具", "购物者"),
    "retailAisle": ("商品货架 双面 带货", "陈列用品 收纳家具 家具", "购物者"),
    "garmentRail": ("成衣挂架 悬挂服装", "服饰配件 陈列用品 家具 收纳家具", "购物者"),
    "boutiqueDisplay": ("精品展台 提包", "陈列用品 家具", "购物者"),
    "foodCounter": ("餐饮档口 分餐盘", "餐饮设施 餐饮 家具", "就餐者和配餐员"),
    "boothDining": ("餐饮卡座", "餐饮设施 座椅 家具", "就餐者"),
    "ticketBooth": ("售票窗", "公共设施 家具", "购票者和售票员"),
    "storageRack": ("仓储货架 货箱", "收纳家具 工业设施 家具", "理货员"),
    "displayCase": ("玻璃展柜 玻璃 展品", "陈列用品 家具", "参观者"),
    "waitingBench": ("候车长椅", "座椅 公共设施 家具", "等候者"),
    "examBed": ("诊疗床", "床具 家具 工具设备", "医患"),
    "reception": ("接待台", "公共设施 家具 桌台", "访客"),
    "checkout": ("收银台 收银机", "公共设施 家具 桌台", "顾客和收银员"),
    "chalkboard": ("黑板", "办公文具 家具 公共设施", "师生"),
    "archive": ("书架", "收纳家具 家具", "读者"),
    "locker": ("储物柜", "收纳家具 家具", "寄存者"),
    "floorLamp": ("落地灯", "灯具", "使用者"),
    "divider": ("屏风", "家具 装饰陈设", "使用者"),
    "coffeeBar": ("咖啡吧台", "餐饮设施 餐饮 家具", "咖啡师和顾客"),
    "lab": ("实验台", "工具设备 桌台 家具", "实验人员"),
    "workbench": ("工作台", "工具设备 桌台 家具", "技工"),
    "meeting": ("会议桌", "桌台 家具", "参会者"),
    "desk": ("书桌", "桌台 家具", "办公人员"),
    "dining": ("餐桌", "桌台 家具 餐饮设施", "就餐者"),
    "reading": ("阅览桌", "桌台 家具", "读者"),
    "lounge": ("沙发", "家具 座椅", "休息者"),
    "fitness": ("健身器材", "文体休闲 休闲娱乐 工具设备", "健身者"),
    "bed": ("床", "床具 家具", "住宿者"),
    "washroom": ("水槽", "公共设施 家具", "洗漱者"),
}

# No automatic substitution for rows, seating, multi-bay fixtures, user
# equipment or installations whose capacity and geometry are interdependent.
REPLACEABLE = {
    "merchandiseRack",
    "garmentRail",
    "boutiqueDisplay",
    "storageRack",
    "displayCase",
    "locker",
    "divider",
    "floorLamp",
    "chalkboard",
}


def programmes(value, owners):
    result = {}
    for obj in value.data["objects"]:
        if obj["id"] not in owners:
            continue
        recipe = obj["geometry"].get("architecture", {})
        if isinstance(recipe.get("landmark"), dict) and recipe.get("subdivision"):
            result[obj["id"]] = recipe
    return result


def district_inventory(flow, value, text):
    """Read-only inventory for finished urban buildings. No free placement."""
    if not getattr(flow, "local_catalog", None) or re.search(
        r"外部资产|共享库|外部库|资产库|模型库|指定素材|asset library", text, re.I
    ):
        return None
    owners = {o["id"] for o in value.data["objects"] if o["kind"] == "item_landmark"}
    recipes = programmes(value, owners)
    if not recipes:
        return None
    briefs = intents(recipes)
    flow.run.check()
    from .common import Invalid

    try:
        catalog = (
            bundled_catalog(flow)
            if any(r.get("fixtureStock") for r in recipes.values())
            else flow.local_catalog
        )
        hits = catalog.fixture_hits(briefs, max_triangles=MAX_TRIANGLES)
    except (Invalid, OSError):
        flow.run.check()
        flow.run.warnings.append("共享库设施元数据暂不可读，保留实建构件。")
        return None
    counts = {k: len(hits[k]) for k in briefs}
    result = dict(
        version=VERSION,
        status="inventory_only",
        accepted=False,
        metadataHits=counts,
        scope="已实建地标的可选室内设施。只读比对，未添加外部资产。楼层与通街关系由最终场景单独核验。",
    )
    if installed := {
        key: r["evidence"]["stockUnits"]
        for key, r in recipes.items()
        if r.get("evidence", {}).get("stockUnits")
    }:
        result.update(
            version="LandmarkStock-2",
            status="built_in_place",
            installed=installed,
            scope="楼层内按真实资产样件构造可编辑陈设，由建筑建模和场景复核共同验收。本阶段只读核对库存，未另行试放。",
        )
    flow.run.log("landmark_stock_search", **result)
    return result


def intents(recipes, priority=()):
    """Deduplicate repeated rows across floors, preferring named activities."""
    result = {}
    for owner, recipe in recipes.items():
        programme = recipe["landmark"]
        floors = {"level" + str(f["level"]): f for f in programme.get("floors", [])}
        assigned = [p["request"] for p in priority if owner in p["instances"]]
        for level, rooms in recipe["subdivision"].items():
            floor = floors.get(level, {})
            activities = {a["kit"]: a for a in floor.get("activities", [])}
            for room in rooms:
                kinds = [room.get("fixture"), *room.get("suite", [])]
                counts = room.get("quantities", [1] * len(kinds))
                for kit, amount in zip(kinds, counts):
                    if kit not in FACILITIES:
                        continue
                    query, categories, user = FACILITIES[kit]
                    activity = activities.get(kit, activities.get(kinds[0], {}))
                    primary = kit in activities
                    named = primary and floor.get("quote")
                    if any(query.split()[0] in text for text in assigned):
                        named = True
                    rank = 1 if named else 2 if primary or kit == kinds[0] else 3
                    brief = dict(
                        owner=owner,
                        level=level,
                        room=room["id"],
                        kit=kit,
                        activity=activity.get("use")
                        or room.get("purpose")
                        or room["name"],
                        floorUse=floor.get("name", ""),
                        user=user,
                        priority=rank,
                        query=query,
                        categories=categories.split(),
                        replaceable=kit in REPLACEABLE and not room.get("portableKit"),
                    )
                    old = result.get(kit)
                    if old and (old["priority"], not old["replaceable"]) <= (
                        rank,
                        not brief["replaceable"],
                    ):
                        old["units"] += amount
                    else:
                        brief["units"] = amount + (old["units"] if old else 0)
                        result[kit] = brief
    return dict(sorted(result.items(), key=lambda pair: pair[1]["priority"]))


def fits(size, actual, angle):
    if min(actual) <= 1e-6:
        return False
    factors = fit(size, actual, angle)
    return (
        factors["stretch"] <= 1.3
        and min(factors["scale"]) >= 0.7
        and max(factors["scale"]) <= 1.4
    )


def inventory(work, value, recipes):
    """One catalog snapshot and one geometry pass, irrespective of floor count."""
    briefs = intents(recipes, getattr(work, "priority", ()))
    run = work.run
    run.check()
    hits = work.catalog.fixture_hits(briefs, max_triangles=MAX_TRIANGLES)
    targets = {}
    budget = min(MAX_ROOMS, len(work.primary_ids))
    chosen = set()
    for kit, brief in briefs.items():
        key = (brief["owner"], brief["room"])
        if not (brief["replaceable"] and hits[kit] and len(chosen) < budget):
            continue
        if key in chosen:
            continue
        chosen.add(key)
        path = brief["room"] + "/" + kit + "1"
        targets.setdefault(brief["owner"], {})[path] = kit
    groups = {}
    eligible = {}
    if targets:
        run.check()
        measured = subjects(value, targets, targets=targets)
        for key, row in measured.items():
            owner, path = row["owner"], row["path"]
            kit = targets[owner][path]
            brief = briefs[kit]
            compatible = [
                h
                for h in hits[kit]
                if any(fits(row["sizeM"], h["sizeM"], a) for a in (0, 90))
            ]
            if not compatible:
                continue
            category = next(
                c
                for c in brief["categories"]
                if any(h["category"] == c for h in compatible)
            )
            stock = [h for h in compatible if h["category"] == category]
            eligible[kit] = len(stock)
            row.update(stockIntent=dict(brief, category=category), _stockHits=stock)
            groups[(owner, brief["room"])] = {"lm" + key: row}
    run.log(
        "landmark_stock_search",
        version=VERSION,
        maxTriangles=MAX_TRIANGLES,
        roomBudget=budget,
        intents=[
            dict(brief, matches=len(hits[k]), candidates=eligible.get(k, 0))
            for k, brief in briefs.items()
        ],
    )
    return groups


def bundled_catalog(flow):
    """A transient union. Never change the user's library, pin or project index."""
    from .assetlib_catalog import Catalog
    from .fixture_stock import mount

    return Catalog(flow.project, library=mount(getattr(flow, "asset_library", None)))


def select_stock(flow, task, floors, text, pitch, study):
    """Match the design to trusted editable assemblies before building, in metres."""
    from .common import Invalid
    from .interior_design import SIZES

    run = flow.run
    if (
        not getattr(run.model, "landmark_design", False)
        or study.get("technology") == "traditional"
        or re.search(
            r"(不使用|不要|禁用|不用|不查|禁止|关闭).{0,6}(外部|资产|共享|素材|检索)",
            text,
        )
        or getattr(run, "approved_changes", None)
    ):
        return {}
    programme = study.get("landmark")
    if not programme:
        return {}
    from .fixture_stock import select

    run.check()
    briefs = intents({"building": dict(landmark=programme, subdivision=floors)})
    try:
        hits = bundled_catalog(flow).fixture_hits(briefs, max_triangles=MAX_TRIANGLES)
        offered = select(list(briefs))
    except (Invalid, OSError) as exc:
        run.check()
        run.log("landmark_stock_unavailable", reason=str(exc)[:150])
        run.warnings.append("地标家具扩展库不可用，保留原设计的本地构件。")
        return {}
    candidates = {}
    for kit, row in offered.items():
        if (
            kit not in briefs
            or kit not in SIZES
            or not any(hit["ref"] == row["id"] for hit in hits[kit])
        ):
            continue
        w, d = SIZES[kit]
        if row["sizeM"][2] > pitch - 0.6 or any(
            abs(x) * 2 + a > w + 1e-4 or abs(y) * 2 + b > d + 1e-4
            for _, _, x, y, z, a, b, h in row["cells"]
        ):
            continue
        candidates[kit] = row
    if not candidates:
        run.log("landmark_stock_no_fit", kits=list(briefs))
        return {}
    menu = [
        dict(
            kit=k,
            name=v["name"],
            use=briefs[k]["activity"],
            sizeM=v["sizeM"],
            groups=briefs[k]["units"],
        )
        for k, v in candidates.items()
    ]
    result = run.ask(
        "E",
        "propose",
        '按空间用途、时代和动线挑选一批真实家具样件替换已有同类陈设。只返回 {"kits":["候选键"]}。'
        "fixtureChoices 是已通过占地和方向预检的构件，选用后保留原先的位置、数量、使用面和通道。"
        "优先在主要功能区使用符合实物形态、能提升辨识度的样件。不同活动分别选择，最多十二类。"
        "风格或用途冲突的保留原设计。不可增设清单以外的新功能。",
        dict(intent=text, fixtureChoices=menu),
        task,
    )
    keys = result.get("kits") if isinstance(result, dict) else None
    selected = {}
    budget = 3400
    if isinstance(keys, list):
        for kit in keys[:12]:
            if not isinstance(kit, str) or kit in selected or kit not in candidates:
                continue
            row = candidates[kit]
            count = max(1, len(row["cells"]))
            remaining = max(1, min(12, len(keys)) - len(selected))
            limit = min(10, briefs[kit]["units"], budget // remaining // count)
            if limit < 1:
                continue
            targets = []
            # Stable per-room targets mean that a future single-room edit
            # cannot silently transfer a variation to a different storey.
            for pos in range(1, 17):
                for rooms in floors.values():
                    for room in rooms:
                        kinds = [room["fixture"], *room.get("suite", [])]
                        numbers = room.get("quantities", [1] * len(kinds))
                        if kit in kinds and numbers[kinds.index(kit)] >= pos:
                            targets.append(f"{room['id']}/{kit}{pos}")
                if len(targets) >= limit:
                    break
            selected[kit] = dict(row, slots=targets[:limit])
            budget -= count * len(targets[:limit])
    run.log(
        "landmark_stock_plan",
        task=task.id,
        version="LandmarkStock-2",
        matches={k: len(v) for k, v in hits.items()},
        offered=list(candidates),
        selected={k: len(v["slots"]) for k, v in selected.items()},
    )
    return selected
