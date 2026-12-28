"""GameMap-1. Route-first creation from the normal workbench approval flow.

Agents set the brief, spatial constraints and zone treatments. Only the
geometry compiler can author WIR-C2 objects and the measured route evidence.
"""

from wb.common import canonical, digest, uid
from wb.composition.flow import propose
from wb.review import review
from wb.tasks import parallel

from . import VERSION, creative, plan, program
from .fabric import LABELS, Districts


def planning(flow, text):
    run = flow.run
    raw = propose(
        run,
        "A",
        "propose",
        plan.A
        + "\n"
        + creative.BRIEF
        + program.BRIEF
        + "\n尤其注意，只有 theme=custom 才有 purpose 与 siting。常规分区每项只有 name 和 role 两个字段。",
        dict(
            intent=text,
            cityRoles={k: plan.ROLES[k][0] for k in plan.CITY},
            countryRoles={k: plan.ROLES[k][0] for k in plan.COUNTRY},
        ),
        lambda data: program.infer(plan.proposal(data), text),
    )
    p, text = review(flow, text, raw, plan.summary, plan.check_plan)
    custom = p["theme"] == "custom"
    if p.get("compound", {}).get("high"):
        p["summit"] = p["compound"]["role"]
    art_options = plan.palette(p)
    common = dict(intent=text, approved=p)

    def design(role):
        if role == "B":
            hint = (
                " 自定义题材按原文决定高差，范围0到32米，场地会根据坡度限制调整。"
                if custom
                else ""
            )
            if "summit" in p:
                hint += " 地标位于高台，请设计18到32米显著高差，系统将依据实建路线和用地限制最大坡度。"
            return propose(
                run, role, "propose", plan.B + hint, common, lambda r: plan.site(p, r)
            )
        if custom:
            return propose(
                run,
                role,
                "propose",
                creative.LIGHT,
                dict(common, **art_options),
                lambda data: program.treatment(p, creative.art(data), text),
            )
        return propose(
            run,
            role,
            "propose",
            plan.C,
            dict(common, **art_options),
            lambda r: plan.art(art_options, r),
        )

    site, style = parallel(design, "BC")
    guide = plan.road_guide(p)
    traffic = propose(
        run,
        "D",
        "propose",
        guide,
        dict(common, site=site, style=style),
        lambda r: plan.traffic(p, r),
    )
    recipe = dict(version=VERSION, plan=p, site=site, art=style, traffic=traffic)
    ref = digest(canonical(recipe))
    root = run.delegate(None, "统筹区域、路线和地标", ["world"], ref)

    def custom_zone(d, task):
        from . import gateway, plaza, precinct
        from .bespoke import generate as build
        from .streetscape import fit_zone, kinds_for

        kinds = {
            k: v
            for k, v in LABELS.items()
            if k
            not in (
                "mooring",
                "guidepost",
                "camp",
                "hitch",
                "stageStop",
                "logPile",
                "railCart",
                "boat",
                "planter",
                "directory",
                "plazaFountain",
                "plazaSquare",
                "plazaWell",
            )
        }
        setting = dict(p, style=p["style"] + " " + text)
        kinds = kinds_for(setting, kinds)
        compound = p.get("compound", {})
        main = compound.get("role") == d["role"]
        row = propose(
            run,
            "E",
            "build",
            creative.DESIGN + (precinct.BRIEF if main else ""),
            dict(
                intent=text,
                district=d,
                layout=p["layout"],
                kinds=kinds,
                palette=art_options["palette"],
                setting=p.get("setting"),
                compound=compound if main else None,
                style=p["style"],
                treatment=style,
                visits=traffic["order"],
            ),
            lambda row: creative.details(row, kinds),
            task,
        )
        fit_zone(setting, d, row)
        if row["signature"] not in art_options["palette"]:
            row["signature"] = style["accent"]
        if main:
            return precinct.design(p, d, row)
        if gateway.classify(p, d):
            row["sizeM"] = gateway.dimensions(row["sizeM"])
            row["feature"] = "沿实际通行路线设置门洞和门楼"
            return dict(row, anchor=d["role"], variant=0, gateway=True)
        square = plaza.classify(p, d, row)
        if square:
            row["plaza"] = square
            if square["focus"] != "hall":
                row["feature"] = {"fountain": "喷泉广场", "well": "水井广场"}.get(
                    square["focus"], "开放广场"
                )
                return dict(row, anchor=d["role"], variant=0)
            from .plaza import _CIVIC

            subject = _CIVIC.search(d["purpose"]) or _CIVIC.search(d["name"])
            if subject:
                d = dict(
                    d, purpose=subject.group() + "主楼，独立建模。临街入口面向广场。"
                )
                row["feature"] = (
                    subject.group() + "主体、临街门廊与分层窗带，广场和摊位在地块另建。"
                )
                row["levels"] = row.get("levels") or 2
        section = creative.envelope_plan(d, row, text)
        _, _, record = build(
            run,
            task,
            dict(
                intent=text,
                district=d,
                setting=p.get("setting"),
                purpose=d["purpose"] + " · " + row["feature"],
                **(dict(envelopePlan=section) if section else {}),
                sizeM=row["sizeM"],
                style=p["style"],
                palette=list(
                    dict.fromkeys(
                        [
                            row["signature"],
                            style["accent"],
                            style["counter"],
                            style["cap"],
                            style["rock"],
                        ]
                    )
                ),
            ),
        )
        return dict(row, anchor=d["role"], variant=0, model=record)

    def zone(d):
        key = d["role"]
        task = run.part(
            root,
            "world",
            key,
            d["name"] + " · " + (d["purpose"] if custom else plan.ROLES[key][0]),
        )

        def check(row):
            return plan.check_zone(d, art_options, row)

        with run.slots[task.depth]:
            answer = (
                custom_zone(d, task)
                if custom
                else propose(
                    run,
                    "E",
                    "build",
                    plan.E,
                    dict(
                        intent=text,
                        area=d,
                        allowed=list(plan.ROLES[key][1]),
                        accents=art_options["accents"],
                        style=style,
                        plan=p,
                        visits=traffic["order"],
                    ),
                    check,
                    task,
                )
            )
        run.deliver(task, task.brief(), {"world/" + key: answer}, uid())
        return key, dict(d, **answer)

    recipe["zones"] = dict(parallel(zone, p["districts"]))
    run.log("game_plan", version=VERSION, recipe=recipe)
    return recipe, root


def assessment(run, value, recipe, text):
    """Q selects a grounded view and may commission one bounded infill pass."""
    from wb.urban.observer import png, render

    game = value.data["settings"]["gameMap"]
    images = None
    if getattr(run.model, "vision", False):
        run.stage = "Q · 从实建网格生成俯视图"
        rgb, _, _ = render(value, True, run.check, {}, width=648)
        images = [png(rgb)]
    choices = (
        ["grove", "stones", "camp"]
        if game["theme"] == "frontier"
        else ["street", "trees", "service"]
    )
    guide = """按实建数量和可用的地图俯视图检查分区可识别性、主次道路和疏密。北上东右。选一处最适合初次看图的地标。仅提交 {focus:地点id,diagnosis:不超过120字的一条实物观察,zone:可选加密地点id,detail:从 choices 选一项或 keep 保留}。只在需要时增加小规模成组细节。grove 松林，stones 岩丛，camp 废营地，street 摊棚与座椅，trees 行道树，service 工作区箱桶。无法从俯视图确认的行走视线、净空、夜间曝光不要推断。"""
    if game["theme"] == "custom":
        choices = ["ensemble"]
        guide += " 本次为自由方案，detail 只能选 ensemble（按地点追加符合其用途的配景）或 keep（无需加密）。"
    if not images:
        guide += "当前没有图片，依据实物统计。"
    focus = list(recipe["zones"])
    identifiers = {row["name"]: key for key, row in recipe["zones"].items()}
    identifiers.update({a["object"]: a["id"] for a in game["places"]})
    context = dict(
        intent=text,
        theme=game["theme"],
        count=value.data["settings"]["counts"],
        built=value.data["settings"].get("mapProgram"),
        places=game["places"],
        choices=[*choices, "keep"],
        zones={
            k: {field: v for field, v in d.items() if field != "model"}
            for k, d in recipe["zones"].items()
        },
        allowedIds=focus,
    )
    # A repair asks for identifiers again without rebuilding the terrain or landmarks.
    for _ in range(2):
        ans = run.ask(
            "Q",
            "assess",
            guide + " focus 和 zone 均从 allowedIds 取值。",
            context,
            images=images,
        )
        if isinstance(ans, dict) and all(
            isinstance(ans.get(k), str) for k in ("focus", "diagnosis", "detail")
        ):
            for key in ("focus", "zone"):
                a = ans.get(key)
                ans[key] = identifiers.get(a, a) if isinstance(a, str) else ""
            if ans["detail"] == "keep":
                ans["zone"] = ans["focus"]
            if (
                ans["focus"] in focus
                and ans["zone"] in focus
                and ans["detail"] in (*choices, "keep")
                and 0 < len(ans["diagnosis"]) <= 500
            ):
                return {k: ans[k] for k in ("focus", "diagnosis", "zone", "detail")}
        context["correction"] = (
            "上次给出的地点或细节无效。必须使用已列出的英文 id 以及 detail 对应的英文键。"
        )
    run.log("map_review_skipped", reason="复查未给出可用的地点或改动")
    return dict(
        focus=focus[0],
        zone=focus[0],
        diagnosis="复查意见无效，保留实建结果。",
        detail="keep",
    )


def generate(flow, text):
    run = flow.run
    recipe, root = planning(flow, text)
    run.stage = "D · 锁定路网、河岸和通行高度"
    fabric = Districts(recipe, run.check)
    fabric.terrain()
    run.stage = "E · 分配临街地块与街头设施"
    fabric.populate()
    w = fabric.data
    run.stage = "E · 构建可复用的地图网格"
    w.assets.update(w.construct(w.specs, run.check))
    if run.frame:
        ground = [
            i for i, (o, *_) in w.specs.items() if o["parentId"] == "group_ground"
        ]
        run.frame.publish(w, ground, w.assets, "路网、坡度与水面")
        run.frame.publish(w, set(w.specs) - set(ground), w.assets, "地标与街道布置")
    value = fabric.finalize(recipe)
    ans = assessment(run, value, recipe, text)
    added = 0
    if ans["detail"] != "keep":
        before = set(w.specs)
        types = {
            "street": ["stall", "bench", "market"],
            "trees": [fabric.trees, "scrub"],
            "service": ["cargo", "container", "truck"],
            "grove": ["pine", "scrub"],
            "stones": ["rock", "cactus"],
            "camp": ["cargo", "wagon", "fence"],
        }
        # New placements are excluded from the already committed slope plinths.
        fabric.infill = True
        if ans["detail"] == "ensemble":
            types["ensemble"] = recipe["zones"][ans["zone"]]["objects"]
        if types[ans["detail"]]:
            added = fabric.cluster(ans["zone"], types[ans["detail"]], 14, 54)
        if added:
            extra = set(w.specs) - before
            w.assets.update(w.construct(extra, run.check))
            if run.frame:
                run.frame.publish(w, extra, w.assets, "实景复查后的补充陈设")
            value = fabric.finalize(recipe)
    cfg = value.data["settings"]
    cfg["gameMap"]["focus"] = ans["focus"]
    cfg["mapReview"] = dict(ans, added=added)
    run.log("map_review", **cfg["mapReview"])
    run.deliver(root, root.brief(), {"world": digest(canonical(value.data))}, uid())
    run.stage = "检查整图范围、行进净空与地表支承"
    return value, True


def compact(settings):
    game = settings["gameMap"]
    return dict(
        generator=VERSION,
        plan=settings["parametric"]["plan"],
        sizeM=settings["sizeM"],
        appearance=settings["parametric"]["art"],
        lighting=game["time"],
        traffic=settings["parametric"]["traffic"],
        districtWork=[
            dict(
                name=z["name"],
                feature=z["feature"],
                kind=z["anchor"],
                source=program.source(z),
                materials=z.get("model", {}).get("materials", []),
                parts=[o[0] for o in z.get("model", {}).get("ops", []) if o],
            )
            for z in settings["parametric"]["zones"].values()
        ],
        previewAssessment=settings.get("mapReview"),
        built=settings.get("mapProgram"),
        limits=game["limits"],
    )
