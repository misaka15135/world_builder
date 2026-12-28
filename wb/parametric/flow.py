"""Bounded design and task-scoped realization of Parametric-1 layouts."""

from collections import defaultdict

from wb.common import canonical, digest, fields, require, uid
from wb.tasks import parallel

from . import layout, reading
from .plan import FINISHES, VERSION, normalize, quantities, summary


def configure(w, p, finish):
    scale = [a / b for a, b in zip(p["size"], w.size)]
    w.objects[0]["name"] = p["name"]
    w.name = p["name"]
    w.size = list(p["size"])
    if p["kind"] == "town":
        w.description = f"双岸街区，静态建筑外观，运河宽 {28 * scale[1]:.3f} m"
    for o in w.objects:
        if o["parentId"] == "world":
            o["transform"]["scale"] = scale.copy()
    for c in w.constraints:
        for key in ("minM", "maxM"):
            c[key] = [x * s for x, s in zip(c[key], scale)]
    for o, key, colors in w.specs.values():
        if o["kind"] == "house":
            if finish == "terracotta":
                colors.update(tile="tile", clay="rust")
            if finish in ("ivory", "slate"):
                colors.update(tile="slate", clay="navy")
            if finish == "ivory":
                colors["cream"] = "ivory"
        elif p["kind"] == "hall":
            if finish == "burgundy":
                colors.update(teal="wine")
            if finish == "light":
                colors.update(walnut="oak", burr="maple", teal="ivory")
            if finish == "navy":
                colors.update(walnut="mahogany", teal="navy", wine="cobalt")
    for k, n in quantities(p).items():
        require(w.count[k] == n, f"{k} 布局容量不足")
    return w


def arrange(p, style, design):
    excluded = {"kind", "name", "size", "finish", "problem"}
    args = {k: v for k, v in p.items() if k not in excluded}
    if p["kind"] == "hall":
        fields(design, "start")
        require(design["start"] in ("north", "south"), "落座方向无效")
        w = reading.make(**args, back=design["start"] == "north")
    else:
        fields(design, "seed")
        require(
            type(design["seed"]) is int and 0 <= design["seed"] <= 999999,
            "布局种子无效",
        )
        w = layout.make(**args, seed=design["seed"])
    return configure(w, p, style)


def groups_for(w, kind):
    groups = defaultdict(list)
    for i, (o, key, _) in w.specs.items():
        if kind == "hall":
            zone = {
                "hall": "建筑",
                "gallery": "建筑",
                "stacks": "陈设",
                "study": "陈设",
                "light": "灯具",
                "decor": "陈设",
            }[o["parentId"]]
        else:
            zone = (
                "沿街建筑"
                if o["kind"] == "house"
                else "滨水设施"
                if o["parentId"] in ("land", "docks") or key in ("tree", "bench")
                else "公共空间"
            )
        groups[zone].append(i)
    return groups


def generate(flow, text, raw):
    run = flow.run
    p = normalize(raw)
    from wb.review import review

    p, text = review(flow, text, p, summary, normalize)
    kind = p["kind"]

    def prepare(role):
        if role == "B":
            site = dict(extent=p["size"], groundM=0 if kind == "hall" else 2.2)
            result = run.ask(
                "B",
                "propose",
                "校核场地。arguments 必须精确等于 "
                + canonical(site).decode()
                + "，只含 extent 和 groundM 两项。",
                dict(size=p["size"], groundM=site["groundM"]),
            )
            require(result == site, "场地范围或高程不符")
            return site
        result = run.ask(
            "C",
            "propose",
            '返回 {"finish":"风格代码"}。已指定则保持，否则根据意图从 choices 键中选择，默认 classic。',
            dict(intent=text, requested=p["finish"], choices=FINISHES[kind]),
        )
        fields(result, "finish")
        require(
            result["finish"] in list(FINISHES[kind])
            and p["finish"] in ("auto", result["finish"]),
            "风格与确认值不符",
        )
        return result["finish"]

    site, finish = parallel(prepare, "BC")
    guide = (
        '安排桌椅优先从哪端开始布置，返回 {"start":"south"} 或 {"start":"north"}。默认 south。'
        if kind == "hall"
        else '选择决定楼型、楼高、外墙和植被组合的整数种子，范围 0 至 999999。仅返回 {"seed":8254} 格式。'
    )
    design = run.ask(
        "D", "propose", guide, dict(intent=text, site=site, plan=p, finish=finish)
    )
    run.check()
    w = arrange(p, finish, design)
    objects = {o["id"]: o for o in w.objects}
    groups = groups_for(w, kind)
    recipe = dict(version=VERSION, plan=p, site=site, finish=finish, design=design)
    placement = {
        k: [key, o["transform"], colors] for k, (o, key, colors) in w.specs.items()
    }
    ref = digest(canonical([recipe, placement, w.constraints]))
    run.log("layout", ref=ref, recipe=recipe, counts=dict(w.count))
    root = run.delegate(None, p["name"], objects, ref)
    tools = {k: sorted({w.specs[i][1] for i in ids}) for k, ids in groups.items()}
    action = run.ask(
        "E",
        "delegate",
        '将所有分区分别委派，返回 {"groups":["分区名"]}，只列出 zones 全部键各一次。',
        dict(zones=tools, counts=dict(w.count)),
        root,
    )
    fields(action, "groups")
    require(
        isinstance(action["groups"], list)
        and sorted(action["groups"]) == sorted(groups),
        "委派分区不完整",
    )
    jobs = [run.delegate(root, k, groups[k], ref) for k in sorted(groups)]

    def build(task):
        with run.slots[task.depth]:
            keys = tools[task.goal]
            ans = run.ask(
                "E",
                "build",
                '选择构建本区所需的全部原型。只返回 {"tools":["原型编号"]}，原样列出 prototypes 的所有值各一次。重复实例共享网格。',
                dict(prototypes=keys, finish=finish, site=site),
                task,
            )
            fields(ans, "tools")
            require(
                isinstance(ans["tools"], list) and sorted(ans["tools"]) == keys,
                "原型选择越界或缺失",
            )
            token = task.brief()
            assets = w.construct(task.scope, run.check)
            if run.frame:
                run.frame.publish(w, task.scope, assets, task.goal, kind == "hall")
            actual = {i: objects[i]["assetRef"] for i in token["write_scope"]}
            run.deliver(task, token, actual, uid())
            return assets

    for assets in parallel(build, jobs):
        w.assets.update(assets)
    token = root.brief()
    run.deliver(root, token, {i: None for i in token["write_scope"]}, uid())
    value = w.scene()
    cfg = value.data["settings"]
    cfg.update(layoutRef=ref, generator=VERSION, parametric=recipe)
    if kind == "hall":
        c = w.constraints[0]
        cfg["aisleM"] = [b - a for a, b in zip(c["minM"], c["maxM"])]
    return value, True


def compact_review(value, evidence, changes, target):
    """Keep full diagnostics locally. Send aggregate measurements to F."""
    objs = value.data["objects"]
    compact = {
        k: v for k, v in evidence.items() if k not in ("bounds", "checks", "mounts")
    }
    compact.update(
        measuredObjects=len(evidence["bounds"]),
        checks=[c for c in evidence["checks"] if c["rule"] == "count"],
        spaces=[
            dict(
                id=r["id"],
                minM=r["minM"],
                maxM=r["maxM"],
                heightM=round(r["maxM"][2] - r["minM"][2], 6),
                maxPartIntrusionM3=max(
                    (
                        c["maxPartIntrusionM3"]
                        for c in evidence["checks"]
                        if c["rule"] == r["id"]
                    ),
                    default=0.0,
                ),
            )
            for r in value.data["constraints"]
        ],
        mountCount=len(evidence["mounts"]),
        clearance="pass",
        nodes=len(objs),
        changed=len(changes),
        meshCount=len(value.subset()),
        triangles=sum(
            len(value.assets[o["assetRef"]].mesh["indices"]) // 3
            for o in objs
            if o["assetRef"]
        ),
    )
    cfg = value.data["settings"]
    if cfg.get("generator") == "GameMap-1":
        from wb.game_map.flow import compact as map_settings

        cfg = map_settings(cfg)
    if cfg.get("generator") == "OpenLand-1":
        for obj in objs:
            if state := obj["geometry"].get("landRegions"):
                cfg = dict(
                    cfg,
                    parametric=dict(
                        cfg["parametric"],
                        areas=state["areas"],
                        measurements=state["measurements"],
                        waterColor=state["waterColor"],
                    ),
                )
    if cfg.get("generator") == "Urban-1":
        src = cfg["parametric"]
        visual = src["visual"]
        if src.get("districtProgram"):
            from wb.landmark_proof import floor_proof
            from wb.urban import hubs
            from wb.urban.landmarks import entrance_evidence

            proofs = {}
            for obj in objs:
                if obj["kind"] == "item_landmark" and obj["geometry"].get(
                    "architecture", {}
                ).get("landmark"):
                    facts = floor_proof(value, obj)
                    access = entrance_evidence(value, obj)
                    if facts or access:
                        proofs[obj["id"]] = dict(floors=facts, approach=access)
            if proofs:
                compact["landmarkProof"] = proofs
            compact["districtProgram"] = src["districtProgram"]
            compact["occupied"] = hubs.measure(objs)
            compact["upperWalkways"] = dict(
                count=len(src.get("galleries", [])),
                sample=src.get("galleries", [])[:4],
                limits="仅分区双楼外部步廊，未核对室内通行",
            )
        if src.get("openEvidence"):
            updated = {
                o["id"]: o["geometry"]["districtLand"]["measured"]
                for o in objs
                if "districtLand" in o["geometry"]
            }
            compact["openAreas"] = [
                updated.get(r.get("objectId"), r) for r in src["openEvidence"]
            ]
        if src.get("farmsteads"):
            from wb.urban import farmstead

            by_id = {o["id"]: o for o in objs}
            built = [
                dict(
                    r,
                    parts=farmstead.tally(
                        value.assets[by_id[r["id"]]["assetRef"]].mesh
                    ),
                )
                for r in src["farmsteads"]
            ]
            compact["farmsteads"] = dict(
                built=built,
                legend="实建实体计数。manger 每个畜栏的槽底，gate 入口门扇，hatch 高处装料门扇，bunk 旅店床垫，binWall 谷仓料斗的左右侧板，bale 浅色草捆。仅静态，未验证通行和活动。",
            )
        if src.get("waterEvidence"):
            compact["waterfront"] = src["waterEvidence"]
        cfg = {
            **cfg,
            "parametric": {
                k: src[k]
                for k in (
                    "version",
                    "plan",
                    "landmarks",
                    "districts",
                    "styles",
                    "street",
                    "roads",
                    "triangles",
                )
            },
        }
        from wb.urban.evidence import compact_landmarks, compact_view, water_evidence

        compact["water"] = water_evidence(value, src)
        grouped = len(src["landmarks"]) > 8
        if grouped:
            cfg["parametric"]["landmarks"] = compact_landmarks(src["landmarks"])
        compact["view"] = compact_view(
            visual["rounds"][visual["selected"] - 1]["measurements"]
        )
        compact["junctions"] = src["graph"]["junctions"]
        if book := src.get("handbook"):
            compact["architecture"] = dict(
                # Inferred design notes may contain dimension suggestions that
                # were never confirmed. Keep them in WIR, outside F's obligations.
                guideCount=len(book["guides"]),
                variants=[len(rows) for rows in src["envelopes"]],
                built=sum(v[0] == "Envelope-1" for v in src["forms"].values()),
            )
            if book.get("sections"):
                compact["architecture"]["sections"] = book["sections"]
                if not src.get("settlement"):
                    compact["architecture"]["landmarkForms"] = {
                        a["name"]: row
                        for a, row in zip(
                            src["landmarks"], src["envelopes"][len(src["districts"]) :]
                        )
                    }
        if town := src.get("settlement"):
            if town.get("squares"):
                names = [
                    v["name"]
                    for v in src["plan"]["landmarks"]
                    for _ in range(v["count"])
                ]
                compact["squares"] = [
                    dict(name=names[i], boundsM=town["plazas"][i])
                    for i in town["squares"]
                ]
            if town.get("sitePairs"):
                compact["sitePairs"] = town["sitePairs"]
            compact["settlement"] = dict(
                terrain=town["terrain"],
                enclosure=town.get("enclosure"),
                moat=town.get("moat"),
                bridges=len(town["bridges"]),
                bridgeMaterial=src["street"]["bridge"],
                riverCrossings=src["graph"].get("riverCrossings"),
                countryside=town["countryside"],
                roadCount=len(town["roads"]),
                buildingCount=compact["view"]["buildings"],
                materials=sorted({key for o in objs for key in o["materialSlots"]}),
                landmarkForms=src["envelopes"][len(src["districts"]) :],
            )
            if town.get("millRaces"):
                compact["settlement"]["millRaces"] = town["millRaces"]
            if town.get("rural"):
                compact["settlement"]["rural"] = {
                    k: v for k, v in town["rural"].items() if k != "lotsM"
                }
            if grouped:
                forms = compact["settlement"]["landmarkForms"]
                by_id = {a["id"]: form for a, form in zip(src["landmarks"], forms)}
                compact["settlement"]["landmarkForms"] = [
                    by_id[a["instances"][0][0]] for a in cfg["parametric"]["landmarks"]
                ]
        if net := src.get("relief"):
            g = src["graph"]
            compact["relief"] = dict(
                terrain=net["terrain"],
                levels=g.get("levels"),
                elevation=net.get("metrics"),
                slopePatches=len(net["hills"]),
                blocks=g["blocks"],
                gradeSeparated=g["gradeSeparated"],
                riverCrossings=g["riverCrossings"],
                ramps=g["ramps"],
                rampGrades=[a["grade"] for a in net["ramps"]],
                groundConnected=True,
                curveSamples=[len(a["pointsM"]) for a in net["roads"]],
                linkStyle=src["linkStyle"],
            )
        if "quality" in visual["rounds"][0]:
            compact["visualAssessment"] = visual["rounds"][visual["selected"] - 1][
                "quality"
            ]
        compact["landmarkItems"] = [
            dict(
                name=o["name"],
                sizeM=o["transform"]["scale"],
                bottomCenterM=o["transform"]["translationM"],
            )
            for o in objs
            if o["kind"].startswith("item_focus_")
        ]
    if cfg.get("generator") == "Compose-1":
        source = cfg["parametric"]
        alignment = source.get("design", {})
        for o in objs:
            if (envelope := o["geometry"].get("envelope")) and envelope["recipe"].get(
                "version"
            ) == "Farmstead-1":
                from wb.urban import farmstead

                compact.setdefault("serviceBuildings", []).append(
                    dict(
                        id=o["id"],
                        use=envelope["recipe"]["use"],
                        parts=farmstead.tally(value.assets[o["assetRef"]].mesh),
                    )
                )
        if source.get("passage"):
            compact["passage"] = dict(
                source["passage"],
                limits="实测核对两侧栈台与船只水线，仅静态，不证明可登船或航行。",
            )
        if alignment.get("entryCourt"):
            from wb.composition import entry_court

            compact["entryCourt"] = entry_court.verify(value, alignment["entryCourt"])
        if alignment.get("version") == "StreetBlock-1":
            from wb import street_life
            from wb.composition import courts, doorstep, street_edge

            street_objects = {o["id"]: o for o in objs}
            if alignment.get("edges"):
                compact["streetEdges"] = list(
                    street_edge.verify(street_objects, alignment["edges"])
                )
            if "grade" in alignment:
                _, road = courts.surfaces(alignment, "grass")
                mesh, _ = road.pack("street", "compose")
                from wb.scene import trs as street_trs

                g = street_objects.get(source["network"]["road"], {})
                compact["streetGrade"] = (
                    alignment["grade"] | {"meshMatched": True}
                    if g.get("assetRef") == mesh.id
                    and g.get("transform") == street_trs([0, 0, 0], 0)
                    else dict(meshMatched=False)
                )

            if "bearings" in alignment["street"]:
                from wb.composition import bearings

                compact["streetBearings"] = bearings.measure(
                    alignment,
                    street_objects,
                    compact.get("streetGrade", {}).get("meshMatched", False),
                )
            for o in objs:
                front = o["geometry"].get("architecture", {}).get("streetFront", {})
                actual = (
                    o["geometry"]
                    .get("architecture", {})
                    .get("evidence", {})
                    .get("streetFront", {})
                )
                if actual.get("canopyPanels"):
                    from wb.parametric.kit import COLORS

                    compact.setdefault("canopies", []).append(
                        dict(
                            instance=o["id"],
                            name=o["name"],
                            shadedBays=actual["shadedBays"],
                            panels=actual["canopyPanels"],
                            sRGB={
                                k: "#" + COLORS[k]
                                for k in actual["canopyPanels"]
                                if k in COLORS
                            },
                        )
                    )
                if front.get("fitout"):
                    compact.setdefault("streetInteriors", []).append(
                        dict(
                            id=o["id"],
                            name=o["name"],
                            **street_life.measure(
                                value.assets[o["assetRef"]].mesh, front
                            ),
                        )
                    )
            if alignment.get("path"):
                compact["streetPath"] = dict(
                    alignment["path"],
                    axis=alignment["axis"],
                    riseM=alignment["riseM"],
                    pocket=alignment.get("pocket"),
                )
            compact["streetLots"] = [
                dict(
                    instance=r["objectId"],
                    court=r["courtId"],
                    edge=r["gate"],
                    wing=r["wing"],
                    yard=r.get("yard", "none"),
                    setbackM=r["setbackM"],
                    gateM=r["gatePose"][:3],
                    initial=r.get("built"),
                    **(
                        {"doorstep": doorstep.verify(street_objects, r)}
                        if r.get("doorstep")
                        else {}
                    ),
                )
                for r in alignment["lots"]
            ]
        cfg = {
            **cfg,
            "parametric": {
                k: source.get(k)
                for k in ("version", "plan", "site", "palette", "network")
            },
        }
        if book := source.get("handbook"):
            compact["designRules"] = dict(
                sharedMaterials=book.get("sharedMaterials", {}),
                scene=[
                    v["guide"]["rules"]
                    for v in book["guides"].values()
                    if v["level"] == "场景"
                ],
            )
        compact["parts"] = {
            k: dict(
                toolCounts={
                    t: sum(op[8][1] if len(op) == 9 else 1 for op in ops if op[0] == t)
                    for t in sorted({op[0] for op in ops})
                },
                operations=len(ops),
                materials=sorted({op[1] for op in ops}),
            )
            for k, ops in source["programs"].items()
            if isinstance(ops, list)
        }
        from wb.composition import measured

        compact["buildings"] = {}
        for o in objs:
            recipe = o["geometry"].get("architecture")
            if recipe and (not target or o["id"] == target):
                if recipe.get("subdivision"):
                    actual = measured.retained_floors(value.assets[o["assetRef"]].mesh)
                    if actual:
                        compact.setdefault("retainedFloors", {})[o["id"]] = actual
                compact["buildings"].setdefault(
                    o["kind"],
                    dict(
                        plan=recipe["plan"],
                        strategy=recipe.get("strategy"),
                        rooms={
                            k: [r["name"] for r in group]
                            for k, group in recipe.get("subdivision", {}).items()
                        },
                        measured={
                            k: v
                            for k, v in recipe["evidence"].items()
                            if k != "layers"
                            and (
                                k != "rooms"
                                or (target and not recipe.get("interiorVersion"))
                            )
                        },
                    ),
                )
        compact.update(measured.facts(value, source, evidence["bounds"]))
        if record := source.get("campusSite"):
            compact["grounds"] = {
                k: record[k]
                for k in ("version", "gateM", "reached", "missing", "counts", "limits")
            }
            compact["grounds"]["lengthsM"] = [r["lengthM"] for r in record["paths"]]
        if (
            len(str(compact["buildings"])) + len(str(compact.get("retainedFloors", {})))
            > 16000
        ):
            measured.summarize_buildings(compact)
    targets = []
    for o in objs:
        if o["id"] != target:
            continue
        geometry = o["geometry"]
        if recipe := geometry.get("architecture"):
            # Aperture geometry remains in WIR. Review the measured result by
            # storey instead of paying for a second copy of every XYZ vector.
            if infill := recipe.get("retained", {}).get("infill"):
                retained = recipe["retained"]
                recipe = dict(
                    recipe,
                    retained=dict(
                        retained,
                        infill={k: v for k, v in infill.items() if k != "windowsM"},
                    ),
                )
                if proof := infill.get("windowCheck"):
                    compact["windowCheck"] = proof
            if reference := recipe.get("interiorStudy", {}).get("venue"):
                compact["venueReview"] = dict(
                    use=reference["use"],
                    flow=reference["flow"],
                    anchors=reference["anchors"],
                    sizeM=recipe["sizeM"],
                    actual={
                        level: row["groups"]
                        for level, row in recipe["evidence"]
                        .get("interiorLevels", {})
                        .items()
                    },
                    limits="核对实际成组实物与用途是否相符，参考实物不等于用户要求。"
                    + (
                        "原外壳入口已开洞，未验证整个街区到门的通路。"
                        if recipe.get("retained", {}).get("entrance")
                        else "未验证室内门与原外墙贯通。"
                    ),
                )
            # Measurements are already in compact.buildings; omit layer hashes
            # and repeated tool lists so deep room edits remain reviewable.
            geometry = dict(
                geometry,
                architecture={
                    k: v
                    for k, v in recipe.items()
                    if k not in ("evidence", "overrides", "fittings")
                    and not (k == "subdivision" and recipe.get("interiorVersion"))
                },
            )
        targets.append(dict(o, geometry=geometry))
    return dict(
        evidence=compact,
        settings=cfg,
        reserved=value.data["constraints"],
        targetObjects=targets,
        notes="已对所有实例完成本地边界、引用、相交及保留空间检查。counts 为各类实测对象数，rug 为地毯分片，数量为零时可省略。plan 是初始生成参数，单对象修改以本次目标为准。",
    )
