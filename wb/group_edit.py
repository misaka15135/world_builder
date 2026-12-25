"""GroupEdit-1. Resolve the parent scope, then delegate disjoint instance families."""

from collections import defaultdict
from copy import deepcopy

from . import finish_brief
from .common import canonical, digest, fields, number, require, uid
from .composition.flow import KeepExisting, propose
from .parametric.kit import EDIT_COLORS, surface
from .scene import Scene, table
from .urban import envelope, farmstead

ROOFS = ("gable", "hip", "flat", "spire", "dome", "windcatcher", "vault", "shell")
SCOPE = """你负责选中组的修改范围。仅在用户要求平移或旋转整个组时返回 {"moveM":[东移米数,北移米数],"turnDeg":逆时针相对角度,"problem":""}。
修改组内成员时只返回 {"kinds":{"item_tower":["main"]},"problem":""}，每类只列用户明确要求改变的字段，不列要求保留的属性。main 为主材质或墙色，trim 饰线颜色，window 窗色，roof 仅屋面颜色，shape 仅屋顶形状，detail 立面风格，bays 开间数量，heightFactor 高度倍数，blade 仅水轮全部叶斗或风车帆布的材质，不能用 detail 替代。仅变屋顶形状时不列 roof。请从 families 选用户授权的种类，可选多个。item_tower 是普通楼房，item_landmark 是地标。不能把仅限部分、单个或排除某些成员的要求扩大到整类。可按种类改主材质，分区普通建筑可改外墙、屋顶、立面细节和高度。注意混合分区：item_tower 代表普通住宅等背景楼房，item_landmark 是用户单列的地标。若只指住宅、民居或配套房，不能因同属一组就把作坊或其他地标纳入。一次选择多类时另给 authority 对象，键与 kinds 完全相同，每个值逐字摘录授权该类别的原文。若只要求更改独立建筑的内部请单选建筑。不能满足时说明 problem。"""
DESIGN = """你是该组中当前一类成员的责任 E。只在指定种类和能力范围内按用户原话修改。只返回 {"patch":{"main":"cream"},"problem":""}。只写要求改变的属性。blade 只改水轮叶斗或风车帆布的材质，main 主材质（建筑墙面），trim 装饰线，window 窗玻璃，roof 屋顶材质均从 colors 选。heightFactor 为相对原高度倍数 0.5 到 1.5，底面及朝向不变。shape 将各翼屋面改为 gable 双坡、hip 四坡、flat 露台、spire 尖顶、dome 穹顶、vault 桶拱、shell 扇形曲面或 windcatcher 风塔。detail 为 timber 木构、arcade 拱廊、bands 横带或 plain 简洁，bays 开间数2到5。必须逐一填写 allowed 中每个字段，不得超出 allowed，不得臆造额外修改。不能满足写明 problem。"""


def families(children):
    groups = defaultdict(list)
    for child in children:
        groups[child["kind"]].append(child)
    return groups


def scope(reply, groups):
    fields(reply, "kinds problem")
    kinds = reply["kinds"]
    require(reply["problem"] == "", "组内修改无法满足 " + str(reply["problem"])[:200])
    require(
        isinstance(kinds, dict)
        and 0 < len(kinds) <= 7
        and all(isinstance(k, str) and k in groups for k in kinds)
        and all(
            isinstance(v, list) and v and all(isinstance(x, str) for x in v)
            for v in kinds.values()
        ),
        "仅允许所选组内的成员种类，一次最多7类",
    )
    return reply


def group_scope(reply, groups, text):
    proposal = dict(reply)
    evidence = proposal.pop("authority", {})
    result = scope(proposal, groups)
    types = result["kinds"]
    if len(types) > 1:
        require(
            isinstance(evidence, dict)
            and evidence.keys() == types.keys()
            and all(
                isinstance(q, str) and q.strip() and q in text
                for q in evidence.values()
            ),
            "修改多类成员要分别提供 authority 原文，请排除未被点名的类别",
        )
    return result


def source(cfg, obj, asset):
    saved = obj["geometry"].get("envelope")
    if saved:
        return saved
    code = cfg.get("forms", {}).get(asset.tool.removeprefix("compose."))
    if not code or code[0] != "Envelope-1":
        return None
    for rows in cfg.get("envelopes", []):
        for recipe in rows:
            if digest(canonical(recipe))[:16] == code[1]:
                return dict(
                    recipe=recipe, mirror=code[2], levels=code[3], budget=code[4]
                )
    return None


def check(reply, allowed):
    fields(reply, "patch problem")
    require(reply["problem"] == "", "组内设计无法满足 " + str(reply["problem"])[:200])
    patch = reply["patch"]
    require(
        isinstance(patch, dict) and patch and patch.keys() == allowed,
        "patch 的字段应与 allowed 完全一致",
    )
    for k, v in patch.items():
        if k == "heightFactor":
            require(number(v, 0.5, 1.5), "高度倍数须在0.5到1.5之间")
        elif k == "shape":
            require(v in ROOFS, "屋面类型无效")
        elif k == "detail":
            require(v in ("timber", "arcade", "bands", "plain"), "立面细节无效")
        elif k == "bays":
            require(type(v) is int and 2 <= v <= 5, "开间数为2至5")
        else:
            require(isinstance(v, str) and v in EDIT_COLORS, "材质必须取自颜色清单")
    return patch


def material_slot(names, form, key):
    if key == "main":
        return names.get("wall", 0)
    if key == "roof":
        return names["cover" if "cover" in names else form["recipe"]["roof"]]
    if key == "window":
        return names.get("window", names.get("pane"))
    return names[key]


def finish_result(rows, forms, assets, patch, changed):
    """Read back the final slots. A no-op alone is not proof of compliance."""
    if not patch or not patch.keys() <= {"main", "roof", "window", "trim"}:
        return {}
    for obj, form in zip(rows, forms, strict=True):
        mesh = assets[obj["assetRef"]].mesh
        names = {p["name"]: p["slot"] for p in mesh["parts"]}
        for key, value in patch.items():
            idx = material_slot(names, form, key)
            require(
                obj["materialSlots"][idx] == value
                and all(
                    str(p["first"]) not in obj["geometry"].get("partColors", {})
                    for p in mesh["parts"]
                    if p["slot"] == idx
                ),
                "成员饰面与要求冲突，请分开处理共享的材质槽",
            )
    return dict(finishMatched=len(rows), alreadyMatched=len(rows) - changed)


def modify(obj, assets, form, patch, cache):
    asset = assets[obj["assetRef"]]
    slots = obj["materialSlots"]
    names = {p["name"]: p["slot"] for p in asset.mesh["parts"]}
    geo = obj["geometry"]
    if {"shape", "detail", "bays"} & patch.keys() or (
        "blade" in patch and "blade" not in names
    ):
        require(not geo.get("partColors"), "实例含独立饰面，不能自动重排其几何分区")
        form = deepcopy(form)
        r = form["recipe"]
        if r.get("version") == farmstead.VERSION and "bays" in patch:
            require(
                patch["bays"]
                <= farmstead.constraints(dict(size=r["sizeM"], use=r["use"]))[
                    "maxBays"
                ],
                "本栋有效宽深不能容纳该开间数",
            )
            r["reason"] = "按局部修改调整开间，其余用途与朝向不变"
        if "blade" in patch:
            require(
                r.get("apparatus", {}).get("kind") in ("paddles", "sails"),
                "该建筑没有可单独处理的转子叶片",
            )
            r["apparatus"]["separateBlade"] = True
        if "shape" in patch:
            for wing in r["wings"]:
                require(
                    len(wing) == 6 or patch["shape"] != "windcatcher",
                    "请保留非矩形主体，改选兼容的屋面",
                )
                wing[5] = patch["shape"]
        for k in ("detail", "bays"):
            if k in patch:
                r[k] = patch[k]
        key = digest(canonical(form))
        if key not in cache:
            model = envelope.budgeted(r, form["levels"], form["mirror"], form["budget"])
            cache[key] = model.pack("district_" + key[:14], "compose")
        new, labels = cache[key]
        if new.id != asset.id:
            assets[new.id] = new
            slots = [slots[names[k]] if k in names else k for k in labels]
            names = {k: i for i, k in enumerate(labels)}
            obj.update(assetRef=new.id, materialSlots=slots)
            geo["envelope"] = form
            asset = new
    for key in ("main", "trim", "window", "roof", "blade"):
        if key not in patch:
            continue
        idx = material_slot(names, form, key)
        slots[idx] = patch[key]
        for p in asset.mesh["parts"]:
            if p["slot"] == idx:
                geo.get("partColors", {}).pop(str(p["first"]), None)
    if "heightFactor" in patch:
        obj["transform"]["scale"][2] *= patch["heightFactor"]


def edit(flow, text, data, obj, groups, kinds):
    run = flow.run
    target = obj["id"]
    layout = data["settings"]["layoutRef"]
    cfg = data["settings"].get("parametric", {})
    ids = [c["id"] for k in kinds for c in groups[k]]
    single = obj["kind"] != "group"
    parent = run.delegate(
        None, "单栋外观调整" if single else "组内协同修改", [target, *ids], layout
    )
    results = []
    approved = {}
    known = set(table(data["materials"]))
    cache = {}
    for kind in kinds:
        rows = groups[kind]
        require(
            all(
                c["geometry"]["type"] == "instance"
                and not c["geometry"].get("architecture")
                for c in rows
            ),
            "包含已分层建筑，请单选建筑或选择其他类别，避免覆盖已有内部",
        )
        child = (
            parent
            if single
            else run.delegate(
                parent, "负责组内 " + kind, [c["id"] for c in rows], layout
            )
        )
        forms = [source(cfg, c, flow.assets[c["assetRef"]]) for c in rows]
        names = [
            {p["name"] for p in flow.assets[c["assetRef"]].mesh["parts"]} for c in rows
        ]
        allowed = {"main"}
        if all("trim" in n for n in names):
            allowed.add("trim")
        if all(n & {"window", "pane"} for n in names):
            allowed.add("window")
        if kind == "item_tower" and (target.startswith("group_district") or single):
            allowed.add("heightFactor")
        if all(forms):
            if all(
                "cover" in n or f["recipe"]["roof"] in n for f, n in zip(forms, names)
            ):
                allowed.add("roof")
            if not any(c["geometry"].get("partColors") for c in rows):
                if all("wings" in f["recipe"] for f in forms):
                    allowed.update(("shape", "detail", "bays"))
                elif all(
                    f["recipe"].get("version") == farmstead.VERSION for f in forms
                ):
                    allowed.add("bays")
                if all(
                    f["recipe"].get("apparatus", {}).get("kind") in ("paddles", "sails")
                    for f in forms
                ):
                    allowed.add("blade")
        requested = set(kinds[kind])
        require(
            requested <= allowed,
            "该类成员不支持 "
            + ", ".join(sorted(requested - allowed))
            + "，请检查成员的外观配方或独立饰面",
        )
        ctx = dict(
            intent=text,
            group=obj["name"],
            kind=kind,
            count=len(rows),
            selectedKinds=kinds,
            allowed=sorted(requested),
            **finish_brief.context(text, {m for c in rows for m in c["materialSlots"]}),
            style=cfg.get("plan", {}).get("style"),
            sample=[
                dict(name=c["name"], materials=c["materialSlots"], form=f)
                for c, f in list(zip(rows, forms))[:3]
            ],
        )

        units = []
        if "bays" in requested:
            for form in forms:
                r = form["recipe"]
                if r.get("version") == farmstead.VERSION:
                    units.append(
                        dict(
                            use=r["use"],
                            activeSides=r["side"],
                            currentBays=r["bays"],
                            maxBays=min(
                                5,
                                farmstead.constraints(
                                    dict(size=r["sizeM"], use=r["use"])
                                )["maxBays"],
                            ),
                        )
                    )
        if units:
            ctx["bayUnits"] = units

        def checked(reply, allowed=requested, forms=forms):
            patch = check(reply, allowed)
            if "bays" in patch:
                for form in forms:
                    r = form["recipe"]
                    if r.get("version") == farmstead.VERSION:
                        limit = farmstead.constraints(
                            dict(size=r["sizeM"], use=r["use"])
                        )["maxBays"]
                        require(
                            patch["bays"] <= limit,
                            f"该栋每侧最多 {limit} 间，不可擅自减少申请量",
                        )
            finish_brief.check(
                text,
                [
                    v
                    for k, v in patch.items()
                    if k in ("main", "trim", "roof", "window", "blade")
                ],
            )
            return patch

        patch = propose(
            run,
            "E",
            "propose",
            DESIGN
            + finish_brief.GUIDE
            + (
                " 以 bayUnits 为准，byre、granary、hayloft 的 bays 总是单侧数量。左右各 N 个开间提交 bays=N，不可将两边相加。旅店按一排房间的总数。原开间数 currentBays 只供比较，不得把申请量改成 maxBays。无法放下时填 problem。"
                if units
                else ""
            ),
            ctx,
            checked,
            child,
            recovery_title="E · 调整选中成员",
        )
        outputs = {}
        changed = rebuilt = 0
        for c, form in zip(rows, forms):
            run.check()
            before = canonical(c)
            ref = c["assetRef"]
            modify(c, flow.assets, form, patch, cache)
            if (
                form
                and form["recipe"].get("version") == farmstead.VERSION
                and ref != c["assetRef"]
            ):
                proof = farmstead.tally(flow.assets[c["assetRef"]].mesh)
                c["geometry"]["envelope"]["measuredParts"] = proof
            for color in c["materialSlots"]:
                if color not in known:
                    data["materials"].append(surface(color))
                    known.add(color)
            outputs[c["id"]] = digest(canonical(c))
            if before != canonical(c):
                approved[c["id"]] = outputs[c["id"]]
                changed += 1
                rebuilt += int(ref != c["assetRef"])
        run.deliver(child, child.brief(), outputs, uid())
        results.append(
            dict(
                kind=kind,
                count=len(rows),
                changed=changed,
                rebuilt=rebuilt,
                patch=patch,
                **(
                    {
                        "measuredParts": [
                            c["geometry"]["envelope"]["measuredParts"] for c in rows
                        ]
                    }
                    if units
                    and all(
                        "measuredParts" in c["geometry"].get("envelope", {})
                        for c in rows
                    )
                    else {}
                ),
                **finish_result(rows, forms, flow.assets, patch, changed),
            )
        )
    if not approved and run.choose:
        verified = all(r.get("finishMatched") == r["count"] for r in results)
        reason = (
            "已逐件核对，目标材质与现状相同" if verified else "本次方案没有产生实际变化"
        )
        run.alternative(
            "所选范围没有改动",
            reason,
            dict(keep="保留现状与输入，返回调整要求"),
            operations=results,
        )
        raise KeepExisting(reason)
    require(approved, "所选成员已符合要求，没有实际变化")
    triangles = sum(
        len(flow.assets[c["assetRef"]].mesh["indices"]) // 3
        for c in data["objects"]
        if c["assetRef"]
    )
    require(
        triangles <= 3000000 or not any(r["rebuilt"] for r in results),
        "修改后场景超过300万三角面，请减少开间或简化细节",
    )
    require(
        flow.confirm(
            dict(
                target=target,
                groupName=obj["name"],
                scope="仅修改所列成员，组外对象、位置和共享原型保持原样",
                after=results,
                members=sorted(approved),
                affected=len(approved),
            )
        ),
        "修改已取消",
    )
    if not single:
        run.deliver(parent, parent.brief(), {target: results}, uid())
    flow.component_evidence = dict(
        group=target,
        selectedCounts={kind: len(groups[kind]) for kind in kinds},
        outsideRequest={
            kind: dict(count=len(rows), example=rows[0]["name"])
            for kind, rows in groups.items()
            if kind not in kinds
        },
        operations=results,
        changed=len(approved),
        triangles=triangles,
    )
    return Scene(data, flow.assets, None if single else approved), True
