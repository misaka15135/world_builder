"""Primary-4. E-owned substitution, pose and accessory transfers in a Compose-1 scene."""

from copy import deepcopy
from math import log

from . import primary_carry as carry
from .assetlib_preview import inspection_panel, placed_view, render
from .assetlib_scene import stamp
from .common import Invalid, digest, require, uid, vector
from .primary_geometry import VERSION, fit, replace, side_distances, subjects

PLAN = """你负责实景主体美术。现有初稿已检查，可在原地用优质库存替换至多三件独立主体，保留用户原话、数量、外包尺寸、落地位置和周边。按整体观感收益选单件原型或房内独立成组的对象，尤其结构粗略、近景重要的主体。仅选出现在 subjects 的编号。有 transfer 的主体将全部保留上方物件并可迁移下层独立件，其他组会移除全部 features，不能删除组合内的其他必需实物、设备或多件布置。有配件分工时为后续试放保留支承。一个建筑实例本轮最多一个组。用 coverage 自主选要查的类别和关键词。仅返回 jobs 数组，每项含 subject 编号、category 精确类别、query 单个核心检索词、reason 设计依据。无收益可返回空数组。"""
DESIGN = """你是该主体的唯一建造 E。原件在场，直接比较本机资产。按用户用途、形状、尺寸比例、风格、材质细节与使用朝向作决定。初查由上级 E 指定，可另查。grade 表示贴图覆盖，不保证用途。stretch 是按原世界包络匹配后最长与最短缩放倍率之比，越接近 1 越自然。旋转为世界 Z 轴逆时针度数，0 对应库原件姿态，90 或 270 会交换长宽。原稿尺寸、数量、周边和位置不可改。不能以单件覆盖含其他必要物或多件组合的旧组。
只返回一个 tool 和 reason 及该工具必要参数。search 需要 category 和 query。look 选 ids 数组中一到三件，Q 会在现有授权内描述原件实图。trial 用明确看过的 id、angle 取 0/90/180/270、view 取 iso/front/side 之一，你授权按该方向适配原包络。工具先做碰撞试建，再请 Q 同位对照新旧实物。你读完后可 submit 交 F 验收，试另一件或换朝向，或 keep 保留原稿。没有合适实物可 keep。已否决同稿不可再送。"""
COMPARE = """独立看两张同位置的局部剖视图，依次是旧稿和试稿。指出该位置实物看起来是什么，材质和造型是否改善，丢失哪些功能部件，朝向是否可用，是否与相邻物重复。周边只显示基础色，剖视裁掉了上方遮挡，不能证明入口视线。仅按可见证据作答，不推测图外内容。返回 before、after、loss、difference 四个简短字符串和 improved 布尔值。主体辨识不清、重要部件丢失或无实际提升时 improved 为 false。"""
CHECK = """你独立检查单件替换。根据用户原话、实测几何和双图观察，核对实际用途、数量、功能件、尺寸、使用方向与主体美术改善。若破坏原有活动、缺少用户点名的功能件、比例失真或视觉无提升，应拒绝。不要将内部方案、库存标签当用户要求。不得替用户增加硬约束。只判该主体，其他未完任务留整场复核。仅返回 pass 布尔值、issues 字符串数组和 suggestions 字符串数组。通过时 issues 为空，否决须列具体问题，建议至多三条，每条至多200字。"""
SINGLE = """仅看匿名单件图，不使用库名或题面。用一段话描述形态、使用侧、部件数量、支承面、用途线索及不确定处。返回 observation 字符串。"""


def reason(v):
    require(isinstance(v, str) and 0 < len(v.strip()) <= 650, "需给出简明依据")
    return v


def checked(run):
    from .local_placement import fatal

    def verify(exc):
        fatal(run, exc)
        return str(exc)[:230]

    return verify


def invoke(run, task, guide, ctx):
    for attempt in range(2):
        try:
            reply = run.ask("E", "propose", guide, ctx, task)
            require(isinstance(reply, dict), "需要单个操作对象")
            return reply
        except Invalid as exc:
            problem = checked(run)(exc)
            if attempt or "格式" not in problem:
                raise
            ctx = dict(ctx, correction=problem + "，只交一项合法 JSON，原方案不变。")


def preferences(data, key):
    tokens = data.get(key, [])
    require(
        isinstance(tokens, list)
        and len(tokens) <= 8
        and all(isinstance(t, str) and 0 < len(t) <= 32 for t in tokens),
        "偏好特征需为最多八个短词的数组",
    )
    return list(dict.fromkeys(t.casefold() for t in tokens))


def matched(h, words):
    vocabulary = {t for group in h["labels"] for t in group.split()}
    return [word for word in words if word in vocabulary]


def options(cat, row, category, query, want=(), avoid=()):
    require(
        isinstance(category, str)
        and category
        and isinstance(query, str)
        and len(query) <= 80,
        "须指定库内类别和单件词",
    )
    if intent := row.get("stockIntent"):
        require(
            category == intent["category"] and query == intent["query"],
            "地标候选限于已核对的功能类别和设备",
        )
        hits = row["_stockHits"]
        exact = {h["ref"] for h in hits}
    else:
        hits = cat.search(category=category, limit=1000)["hits"]
        exact = (
            {
                h["ref"]
                for h in cat.search(category=category, query=query, limit=1000)["hits"]
            }
            if query
            else set()
        )

    def score(h):
        grade = h.get("quality", {}).get("grade", "")
        d = h["sizeM"]
        ratios = [fit(row["sizeM"], d, a) for a in (0, 90)]
        distortion = min(r["stretch"] for r in ratios)
        distance = min(sum(abs(log(x)) for x in r["scale"]) for r in ratios)
        return (
            distortion > 1.7,
            len(matched(h, avoid)),
            -len(matched(h, want)),
            h["ref"] not in exact,
            grade != "A",
            log(distortion) + 0.18 * distance,
        )

    hits = [h for h in hits if min(h["sizeM"]) > 1e-6]
    chosen = []
    seen = set()
    for h in sorted(hits, key=score):
        if h["geometrySHA256"] in seen:
            continue
        seen.add(h["geometrySHA256"])
        chosen.append(h)
        if len(chosen) >= (3 if row.get("stockIntent") else 9):
            break
    return chosen, exact


def card(h, row, match, want=(), avoid=()):
    factors = [fit(row["sizeM"], h["sizeM"], a) for a in (0, 90)]
    angles = [a for a in (0, 90, 180, 270) if factors[(a // 90) % 2]["stretch"] <= 1.7]
    if row.get("stockIntent"):
        from .assetlib_landmark import fits

        angles = [a for a in angles if fits(row["sizeM"], h["sizeM"], a)]
    return dict(
        fittingAngles=angles,
        grade=h["quality"]["grade"],
        terms=[t.split()[0] for t in h["labels"][:12]],
        wanted=matched(h, want),
        warning=matched(h, avoid),
        front0=h.get("facets", {}).get("front", "unknown"),
        exact=match,
        sizeM=[round(v, 3) for v in h["sizeM"]],
        triangles=h["triangles"],
        stretch0=factors[0]["stretch"],
        stretch90=factors[1]["stretch"],
    )


def inspect(run, cat, hit):
    from .primary_layout import observed

    require(
        cat.live_records([hit["ref"]]).get(hit["ref"]) == hit["recordSHA256"],
        "候选库存已变化",
    )
    model = cat.candidate(hit["ref"])
    png = render(model, view="iso")
    answer = run.ask("Q", "assess", SINGLE, dict(view="iso"), images=[png])
    return dict(
        observation=observed(answer),
        image=digest(png),
        top=carry.preview(model),
    )


def paired_views(view, front, angle):
    sides = ("E", "N", "W", "S")
    normal = (
        ("side", "north", "west", "front")[(sides.index(front) + angle // 90) % 4]
        if front in sides
        else "front"
    )
    return [view, normal if view != normal else "iso"]


def compare(run, cat, value, trial, receipt, view, front="unknown", angle=0):
    _, _, model = cat.resolve(receipt["instance"], receipt["revision"])
    crop = dict(receipt, section=True, focusBox=True)
    views = [view]
    caption = ""
    if "transfer" in receipt:
        crop["worldBoundsM"] = receipt["transfer"]["frameM"]
        views = paired_views(view, front, angle)
        imgs = [inspection_panel(v, crop, model, views) for v in (value, trial)]
        caption = " 原稿和试稿各一张双联图，左右是 views 所列同一实物的两个视角。比对功能件、下层和顶面时交叉核实两列，无法确认的具体部件写明。"
    else:
        imgs = [
            placed_view(v, crop, model, view=view, size=448) for v in (value, trial)
        ]
    require(imgs[0] != imgs[1], "没有可见差异，换视角或保留")
    wide = dict(crop, focusBox=False)
    if receipt["site"].get("path") == "@floor":
        x, y, u, v = receipt["site"]["boundsXY_M"]
        z = receipt["site"]["zM"]
        wide.update(
            room=True,
            worldBoundsM=[[x, y, z], [u, v, z + max(2.25, receipt["worldSizeM"][2])]],
        )
    imgs.append(placed_view(trial, wide, model, view="iso", size=512))
    seen = run.ask(
        "Q",
        "assess",
        COMPARE
        + caption
        + " 前两张依次为原稿与试稿的包络剖视，第三张是试稿的周边斜视。核对朝向、遮挡和可见材料。只凭亮度或颜色不能确定材料。另返回 useSide，为试稿使用者应站在哪一侧，取 E/N/W/S/any/unknown，东/北/西/南/多侧皆可/不确定。",
        dict(
            view=view,
            views=views,
            cameras=dict(
                iso="从东南向西北",
                side="从东向西",
                front="从南向北",
                north="从北向南",
                west="从西向东",
            ),
            worldBoundsM=receipt["worldBoundsM"],
        ),
        images=imgs,
    )
    require(type(seen.get("improved")) is bool, "观察结论不完整")
    return dict(
        **{k: reason(seen.get(k)) for k in ("before", "after", "loss", "difference")},
        improved=seen["improved"],
        useSide=seen.get("useSide")
        if seen.get("useSide") in ("E", "N", "W", "S", "any")
        else "unknown",
        view=view,
        views=views,
        images=[digest(img) for img in imgs],
    )


class TransferCancelled(Invalid):
    """An explicit withdrawal of the current stock+orientation by E."""


def settle(run, task, text, value, row, hit, shifts, levels):
    """A scoped E subtask on one candidate, with persistent partial placements."""
    info = carry.brief(row)
    remaining = dict(info["loose"])
    stacks = []
    last = {}
    for step in range(min(6, len(remaining) + 2)):
        free = carry.regions(row, shifts, stacks)
        ctx = dict(
            request=text,
            primary=info,
            stock=hit,
            tableM=row["sizeM"],
            remaining=remaining,
            free=free,
            levels=levels,
            placed=stacks,
            offsetsM=shifts,
            last=last,
        )
        op = invoke(
            run,
            task,
            "已选定试装主体。你仅负责重新布置 remaining 独立件，不能丢失。台面原有 groups 位置是相对台面中心米。"
            "若有 levels 可选 tool=layer，给 level 编号和 uv 区间内两数，撤销本次 placed 临时叠放，将全部下层物件保持相对关系放到所选真实层板。留意层高和实际开口，独立支承仍需实测。"
            "free 给出各底件避开其他组后可用的顶面中心区间，尚未证实支承。可将相容单件叠放。"
            "每次仅交一个操作。tool=stack 给 ids 一叠的所有编号，按从下到上或加 order=wideFirst 令宽大物在下。"
            "给 region 选择该底件对应的区间编号，uv 两个 0 到 1 的数指定区间内位置，中点为 [0.5,0.5]。"
            "也可直接给相对台面中心米 xyM。tool=shift 给 offsetsM 调整指定台面组并重新取区间。tool=cancel 放弃此件。说明 reason。",
            ctx,
        )
        run.log(
            "transfer_action",
            task=task.id,
            order=op,
            free=free,
            levels=levels,
            remaining=sorted(remaining),
        )
        try:
            if op.get("tool") == "cancel":
                raise TransferCancelled("代理决定放弃该件迁移")
            if op.get("tool") == "layer":
                k = op.get("level", op.get("region"))
                uv = op.get("uv")
                require(
                    isinstance(k, str) and k in levels and vector(uv, 2, 0, 1),
                    "需给出未使用的层板和区间内 uv",
                )
                a, b = levels[k]["deltaRangeM"]
                delta = [x + (y - x) * v for x, y, v in zip(a, b, uv, strict=True)]
                placement = [
                    dict(ids=list(info["loose"]), tierM=levels[k]["zM"], deltaM=delta)
                ]
                carry.offsets(value, row, shifts, placement)
                run.log(
                    "transfer_order", task=task.id, offsetsM=shifts, stacks=placement
                )
                return shifts, placement
            if op.get("tool") == "shift":
                changes = op.get("offsetsM")
                require(
                    not stacks and isinstance(changes, dict) and changes,
                    "放下独立件后不能再移动原组",
                )
                carry.regions(row, changes, [])
                shifts = {**shifts, **changes}
            else:
                require(op.get("tool") == "stack", "需要 stack、shift 或 cancel")
                stack = carry.resolve_stack(op, free, info["loose"], remaining)
                stacks.append(stack)
                for k in stack["ids"]:
                    del remaining[k]
                if not remaining:
                    carry.offsets(value, row, shifts, stacks)
                    run.log(
                        "transfer_order", task=task.id, offsetsM=shifts, stacks=stacks
                    )
                    return shifts, stacks
            last = {}
        except Invalid as exc:
            if not remaining or op.get("tool") == "cancel":
                raise
            last = dict(error=checked(run)(exc), order=op)
    require(False, "附件未完成独立落点选择")


def design(run, task, catalog, text, value, row, job, child, *, room_check=None):
    run.check()
    scope = {
        k: row[k] for k in ("owner", "path", "name", "sizeM", "features", "boundsM")
    }
    intent = row.get("stockIntent")
    if intent:
        scope["stockIntent"] = intent
        job = dict(job, category=intent["category"], query=intent["query"])
    base = stamp(value)
    face_lock = row.get("useFace")
    if face_lock:
        scope["preserveUseSide"] = face_lock

    def allowed(card, a):
        front = card.get("front0")
        return (
            not face_lock
            or front not in tuple("ENWS")
            or "ENWS"[("ENWS".index(front) + a // 90) % 4] == face_lock
        )

    scope["sides"] = side_distances(value, row)
    scope["transfer"] = carry.brief(row)
    scope["neighbors"] = {
        obj["id"]: obj["name"]
        for obj in value.data["objects"]
        if any(gap["limit"] == obj["id"] for gap in (scope["sides"] or {}).values())
    }
    report = dict(subject=scope, source=base, accepted=False, attempts=0, task=task.id)
    handles = {}
    found = {}
    seen = {}
    tried = {}
    cancelled = set()
    versions = {}
    draft = None
    last = {}

    def search(category, query, order):
        want, avoid = preferences(order, "want"), preferences(order, "avoid")
        hits, exact = options(catalog, row, category, query, want, avoid)
        cards = {}
        for h in hits:
            key = handles.setdefault(h["ref"], "c" + str(len(handles) + 1))
            found[key] = h
            cards[key] = card(h, row, h["ref"] in exact, want, avoid)
        run.log(
            "primary_search",
            task=task.id,
            category=category,
            query=query,
            want=want,
            avoid=avoid,
            results=cards,
        )
        return cards

    cards = search(job.get("category"), job.get("query", ""), job)
    for step in range(1, 10):
        run.check()
        menu = ["keep"]
        if step < 7 and (not intent or cards.keys() - seen.keys()):
            menu += ["look"] if intent else ["search", "look"]
        ready = {
            k: [
                a
                for a in card(found[k], row, False)["fittingAngles"]
                if (k, a) not in cancelled and allowed(seen[k], a)
            ]
            for k in seen
        }
        ready = {k: angles for k, angles in ready.items() if angles}
        if ready and step < 9 and report["attempts"] < 2:
            menu += ["trial"]
        if draft:
            menu += ["submit"]
        ctx = dict(
            request=text,
            primary=scope,
            proposal=job,
            candidates=cards,
            viableTrials=ready,
            observed=seen,
            abandoned=[dict(id=i, angle=a) for i, a in sorted(cancelled)],
            last=last,
            tools=menu,
            tested=[
                dict(
                    id=i,
                    angle=a,
                    offsetsM=dict(m),
                    stacks=[dict(ids=g, coordinates=p) for g, p in stacks],
                )
                for i, a, m, stacks in tried
            ],
            remaining=10 - step,
            trial=draft[1] if draft else None,
            limits="stretch 最大 1.7。sides 是东西南北各面中部60%到地面边界或家具外框的净距米，不能证明动线。选择使用面朝向时避开贴墙和受阻侧。tested 已测过，不可原样再试。仅原话是硬要求，原稿的风格、附加细节可以改变。",
        )
        if intent:
            ctx["limits"] = (
                "只试装当前精确匹配的完整设备。保留使用者所需的部件、操作侧和容量，"
                "仅可选 fittingAngles，三轴比例限制 0.7 至 1.4，stretch 最大 1.3。"
                "无法核实时选 keep。"
            )
        guide = (
            DESIGN
            + " 此次已按 stockIntent 精确检索。只能用 tools 给出的操作，禁止另查或拆分。"
            "trial 必须选 viableTrials 已核对的编号和角度。front0 是世界零度使用侧线索。"
            if intent
            else DESIGN
            + " trial 必须从 viableTrials 中选择实物编号和一个可行角度。fittingAngles 为空表示无法在当前尺寸使用，改查同类其他件。"
            + " search 另可给 want 正向和 avoid 避免的特征短词数组，各最多八个。在同类中比较，不匹配项仍会返回。front0 是库内标注的零度使用侧，仅为线索。look 的 top.coverage 为原件最高水平面的面积占比。"
            " 若 transfer 非空，工具会将所有 groups 保留在新顶面，removed 是将拆除部分，核对有无不可丢失的功能。组坐标相对原中心。trial 可附 offsetsM 对象，键是各组编号，值是世界 XY 平移米数数组。未列组原位保留。loose 下层独立件将在 trial 后另行调用工具让你重排，不会被删除。look 的 shelfCount 按转角测量可容纳整组的候选层板数，未验证穿插和支承。优先选择有真实支承面、符合所需功能和比例的实物。"
        )
        op = invoke(run, task, guide, ctx)
        try:
            tool = op.get("tool")
            require(tool in menu, "请从 tools 中选择可执行操作")
            inherited = not op.get("reason") and tool in ("look", "search", "trial")
            why = reason(job.get("reason") if inherited else op.get("reason"))
            run.log(
                "primary_action",
                task=task.id,
                step=step,
                order=op,
                reasonSource="assignment" if inherited else "operation",
            )
            if tool == "keep":
                report["reason"] = why
                break
            if tool == "search":
                cards = search(op.get("category"), op.get("query", ""), op)
                last = dict(count=len(cards))
            elif tool == "look":
                ids = op.get("ids")
                require(
                    isinstance(ids, list)
                    and 1 <= len(ids) <= 3
                    and all(isinstance(i, str) and i in cards for i in ids),
                    "请选择当前页一至三个编号",
                )
                for i in ids:
                    if i not in seen:
                        seen[i] = dict(cards[i], **inspect(run, catalog, found[i]))
                        if row.get("transfer", {}).get("loose"):
                            model = catalog.candidate(found[i]["ref"])
                            seen[i]["shelfCount"] = {
                                str(a): len(carry.tiers(model, row, a))
                                for a in (0, 90, 180, 270)
                            }
                last = dict(viewed=ids)
            elif tool == "trial":
                i, angle, view = op.get("id"), op.get("angle"), op.get("view")
                if (
                    i is None
                    and isinstance(op.get("ids"), list)
                    and len(op["ids"]) == 1
                ):
                    i = op["ids"][0]
                require(
                    isinstance(i, str)
                    and i in seen
                    and view in ("iso", "front", "side"),
                    "先 look 然后提交 id、angle 与 view",
                )
                hit = found[i]
                spec = fit(row["sizeM"], hit["sizeM"], angle)
                require(
                    allowed(seen[i], angle)
                    and (not intent or angle in ready.get(i, [])),
                    "试装转角与原有使用面或设备比例冲突，请从 viableTrials 选取",
                )
                require(spec["stretch"] <= 1.7, "该朝向会造成过度拉伸，需改选或转向")
                shifts = op.get("offsetsM", {})
                stacks = []
                if row.get("transfer", {}).get("loose"):
                    require(
                        (i, angle) not in cancelled,
                        "该方向的附件迁移已主动放弃，换一候选、朝向或保留原稿",
                    )
                    try:
                        shifts, stacks = settle(
                            run,
                            task,
                            text,
                            value,
                            row,
                            seen[i],
                            shifts,
                            carry.tiers(catalog.candidate(hit["ref"]), row, angle),
                        )
                    except TransferCancelled:
                        cancelled.add((i, angle))
                        raise
                carry.offsets(value, row, shifts, stacks)
                token = (
                    i,
                    angle,
                    tuple((k, tuple(d)) for k, d in sorted(shifts.items()) if any(d)),
                    tuple(
                        sorted(
                            (
                                tuple(g["ids"]),
                                tuple(
                                    g["xyM"]
                                    if "xyM" in g
                                    else [*g["deltaM"], g["tierM"]]
                                ),
                            )
                            for g in stacks
                        )
                    ),
                )
                require(token not in tried, "同稿已实测，请实质变更或保留")
                require(
                    catalog.live_records([hit["ref"]]).get(hit["ref"])
                    == hit["recordSHA256"],
                    "原件版本已变化",
                )
                draft = None
                if i not in versions:
                    choice = catalog.decide({hit["ref"]: why}, hit["ref"])
                    versions[i] = catalog.reuse(choice["decision"])
                rev = versions[i]
                if not all(
                    abs(a - b) < 1e-8 for a, b in zip(rev["scale"], spec["scale"])
                ):
                    rev = catalog.revise(
                        rev["instance"], rev["version"], size_m=spec["sizeM"]
                    )
                    versions[i] = rev
                report["attempts"] += 1
                tried[token] = None
                trial, receipt = replace(
                    catalog,
                    value,
                    row,
                    rev,
                    angle,
                    child,
                    offsets_m=shifts,
                    stacks=stacks,
                )
                proof = dict(
                    id=i,
                    angle=angle,
                    stretch=spec["stretch"],
                    grade=seen[i]["grade"],
                    mesh=receipt["meshId"],
                    objectId=receipt["objectId"],
                    scene=receipt["scene"],
                    supportGapM=receipt["supportGapM"],
                    matchedBounds=receipt["matchedBounds"],
                    collision=receipt["collision"],
                    triangles=receipt["triangles"],
                    textures=len(receipt["textureIds"]),
                    sourceRef=hit["ref"],
                    transfer=receipt.get("transfer"),
                    version=rev["version"],
                )
                run.log(
                    "primary_trial",
                    task=task.id,
                    order=op,
                    placement=receipt,
                    proof=deepcopy(proof),
                )
                proof["observation"] = compare(
                    run, catalog, value, trial, receipt, view, seen[i]["front0"], angle
                )
                side = proof["observation"]["useSide"]
                proof["useGap"] = (scope["sides"] or {}).get(side)
                proof["stockTerms"] = seen[i]["terms"]
                direction = seen[i]["front0"]
                if direction in ("E", "N", "W", "S"):
                    face = "ENWS"[("ENWS".index(direction) + angle // 90) % 4]
                    proof["taggedSide"] = face
                    proof["taggedGap"] = (scope["sides"] or {}).get(face)
                proof["isolated"] = seen[i]["observation"]
                run.log("primary_observation", task=task.id, proof=deepcopy(proof))
                tried[token] = proof
                blocked = {
                    s: g
                    for s, g in (
                        (side, proof["useGap"]),
                        (proof.get("taggedSide"), proof.get("taggedGap")),
                    )
                    if g and g["gapM"] < 0.40
                }
                if intent and face_lock and side not in (face_lock, "any"):
                    last = dict(
                        rejected="未能核实设备操作侧与实际使用方向一致，请换向或保留",
                        side=side,
                        expected=face_lock,
                    )
                elif blocked:
                    last = dict(
                        rejected="观察到的使用侧过窄，须核对方向再试或保留原稿",
                        side=side,
                        measurement=blocked,
                    )
                elif proof["observation"]["improved"]:
                    draft = trial, proof
                    last = dict(
                        next="收到可见改善证据。自主决定提交复核、实质变更或保留。"
                    )
                else:
                    last = dict(rejected=proof["observation"])
            elif tool == "submit":
                trial, proof = draft
                draft = None
                if room_check:
                    context = room_check(trial, proof)
                    if not context["safe"]:
                        last = dict(
                            rejected=context,
                            reason="房间同位检查拒绝。更换朝向或另选实物，禁止重复。",
                        )
                        continue
                    proof["roomView"] = context
                evidence = deepcopy(proof)
                evidence["observation"].pop("improved")
                baseline = deepcopy(scope)
                if room_check:
                    from .scene import table

                    obj = table(trial.data["objects"])[proof["objectId"]]
                    require(
                        obj["assetRef"] == proof["mesh"]
                        and stamp(trial) == proof["scene"],
                        "新主体证据未绑定",
                    )
                    old_parts = (baseline.get("transfer") or {}).pop("removed", [])
                    evidence["replacement"] = dict(
                        priorPartsReplaced=old_parts,
                        installed=dict(
                            instance=obj["id"],
                            mesh=obj["assetRef"],
                            triangleCount=len(
                                trial.assets[obj["assetRef"]].mesh["indices"]
                            )
                            // 3,
                            observed=evidence["observation"].get("after"),
                        ),
                        unchangedGroundParts=row.get("floorPeers", []),
                        instruction="priorPartsReplaced 只列被新主体替代的旧部件。installed 是试稿中独立在场的网格，transfer 仅指额外随动附件。依据实际观察判断原功能保留或损失。",
                    )

                answer = run.ask(
                    "F",
                    "check",
                    CHECK
                    + " 核对原话中明确的材质和方向要求。matchedBounds 为 true 表示已按原件世界外包长宽高逐轴验证，不能用近景大小猜测尺寸。roomView 是实际所在房间的前后观察。stockTerms 仅用来发现矛盾，不是实物证明。若原话点名的材料与观察冲突，或不能由实物观察和资料共同支持，应列入 issues，不得仅凭同类或颜色放行。",
                    dict(request=text, original=baseline, measured=evidence),
                )
                from .model import review_arguments

                decision = review_arguments(answer, {})
                accepted = decision["pass"] and not decision["issues"]
                note = "；".join(decision["issues"])[:650] or (
                    "独立复核通过" if accepted else "独立复核未通过"
                )
                run.log(
                    "primary_review",
                    task=task.id,
                    scene=proof["scene"],
                    passed=accepted,
                    decision=decision,
                    reason=note,
                )
                if not accepted:
                    last = dict(
                        rejected=note, suggestions=decision.get("suggestions", [])
                    )
                    continue
                require(
                    stamp(value) == base and stamp(trial) == proof["scene"],
                    "试放证据已过期",
                )
                report.update(accepted=True, proof=proof, reason=why, review=note)
                return trial, report
        except (Invalid, OSError) as exc:
            last = dict(error=checked(run)(exc))
            run.log("primary_problem", task=task.id, step=step, problem=last)
    report.setdefault("reason", str(last)[:220] or "未获复核")
    return value, report


def improve(work, value):
    run = work.run
    owners = {key: task for task, _, old in work.pending for key in old}
    results = []
    if not getattr(run.model, "vision", False):
        run.log("primary_unavailable", reason="未授权实物对照")
        return value, results
    try:
        from . import assetlib_landmark, storey_assets

        recipes = (
            {} if run.approved_changes else assetlib_landmark.programmes(value, owners)
        )
        ordinary = {key: task for key, task in owners.items() if key not in recipes}
        pool = subjects(value, ordinary) if ordinary else {}
        groups = storey_assets.inventory(value, pool)
        if recipes and all(r["path"] for r in pool.values()):
            groups.update(assetlib_landmark.inventory(work, value, recipes))
        if (
            groups
            and all(r["path"] for r in pool.values())
            and not run.approved_changes
        ):
            return storey_assets.improve(work, value, owners, groups)
        if not pool:
            return value, results
        from . import primary_layout

        work.layout = primary_layout.survey(work, value, pool)
        compact = {
            k: {
                **{"transfer": carry.brief(r)},
                **{
                    field: r[field]
                    for field in ("owner", "path", "name", "sizeM", "features")
                },
            }
            for k, r in list(pool.items())[:36]
        }
        reply = run.ask(
            "E",
            "delegate",
            PLAN
            + " 补充规则：transfer 非空的组只拆除 removed，组中附属物自动保留并可由你在新实面重排。重点比较实物更换后整场视觉和使用收益。每项可给 want 和 avoid 两个短词数组，从类内候选中优先查合适的功能件、风格、结构与材质。priority 给出前期查库分工。优先兑现用户点名的主体，再考虑自拟装饰。若不适合须保留初稿。",
            dict(
                request=work.text,
                subjects=compact,
                priority=work.priority,
                layout=getattr(work, "layout", {}),
                coverage=[
                    {
                        "category": b["category"],
                        "grades": b["grades"],
                        "traits": b["keywords"],
                    }
                    for b in work.catalog.coverage()
                ],
            ),
            work.parent,
        )
        jobs = reply.get("jobs")
        require(
            isinstance(jobs, list) and len(jobs) <= 36,
            "主体任务数量无效",
        )
    except (Invalid, OSError) as exc:
        run.log("primary_unavailable", reason=checked(run)(exc))
        return value, results
    used = set()
    for job in jobs:
        index = len(used)
        if index >= len(work.primary_ids):
            run.log("primary_deferred", job=job, reason="按 E 提交顺序已达本轮上限")
            continue
        if (
            not isinstance(job, dict)
            or not isinstance(job.get("subject"), str)
            or job["subject"] not in compact
        ):
            continue
        row = pool[job["subject"]]
        key = row["owner"]
        if key in used:
            continue
        used.add(key)
        child = work.primary_ids[index] if row["path"] else None
        host = owners[key]
        try:
            task = run.part(host, key, "stockTrial", reason(job.get("reason")))
        except Invalid as exc:
            run.log("primary_unavailable", reason=checked(run)(exc))
            continue
        try:
            proposal, report = design(
                run, task, work.catalog, work.text, value, row, job, child
            )
            require(work.project.base == run.base, "项目已发生变化")
            value = proposal
        except (Invalid, OSError) as exc:
            report = dict(
                subject=job["subject"], accepted=False, reason=checked(run)(exc)
            )
        results.append(report)
        run.log("primary_retained", task=task.id, version=VERSION, result=report)
        run.deliver(task, task.brief(), {next(iter(task.scope)): report}, uid())
    if not run.approved_changes:
        from . import primary_pair

        if any(not row["path"] for row in pool.values()):
            active = {row["owner"] for row in pool.values()}
            for row in subjects(value, owners, buildings=False, thin=True).values():
                if row["owner"] not in active and row["sizeM"][2] < 0.04:
                    pool["m" + str(len(pool) + 1)] = row
        value, work.pair = primary_pair.improve(work, value, pool, results)
        if work.pair:
            run.log("pair_retained", result=work.pair)
    return value, results


def existing(flow, value, text, target):
    """Offer a selected replacement only for explicit redesign, with normal user confirmation."""
    from .assetlib_catalog import Catalog
    from .composition.flow import KeepExisting
    from .composition.revision import spatial_request
    from .scene import table

    run = flow.run
    obj = table(value.data["objects"])[target]
    if (
        not getattr(flow, "asset_library", None)
        or not getattr(run.model, "vision", False)
        or flow.component
        or run.approved_changes
        or not obj["assetRef"]
        or not value.assets[obj["assetRef"]].tool.startswith("compose.shape_")
        or spatial_request(value.data, obj, text)
        or value.data["settings"]
        .get("parametric", {})
        .get("plan", {})
        .get("environment")
        != "indoor"
    ):
        return None
    goal = run.ask(
        "A",
        "propose",
        "判断本次所选单件的编辑范围。仅当用户明确要求更换模型、从库替换实物、重新设计整个造型时 replace=true。仅调色、材质、尺寸、移动、移除、增加、局部细节或意图不清一律 false。只返回 replace 布尔值。",
        dict(request=text, selected=obj["name"]),
    )
    if goal.get("replace") is not True:
        return None
    cat = Catalog(flow.project, library=flow.asset_library)
    rows = subjects(value, [target], buildings=False)
    if not rows:
        raise KeepExisting("该件含子件、挂接关系或无有效落地面，未替换。")
    task = run.delegate(None, text, {target}, stamp(value))
    ask = run.ask(
        "E",
        "delegate",
        PLAN,
        dict(
            request=text,
            subjects={"m1": {k: rows["m1"][k] for k in ("name", "sizeM", "features")}},
            coverage=cat.browse()["categories"],
        ),
        task,
    )
    jobs = ask.get("jobs")
    if (
        not isinstance(jobs, list)
        or len(jobs) != 1
        or not isinstance(jobs[0], dict)
        or jobs[0].get("subject") != "m1"
    ):
        raise KeepExisting("没有合适的库件提案。")
    new, result = design(run, task, cat, text, value, rows["m1"], jobs[0], None)
    run.log("primary_retained", task=task.id, version=VERSION, result=result)
    run.deliver(task, task.brief(), {target: result}, uid())
    if not result["accepted"]:
        raise KeepExisting("库件替换未通过复验，保留原对象。")
    require(new.diff(value.data, target) == [target], "替换超出指定对象")
    require(flow.confirm(dict(target=target, external=result)), "修改已取消")
    flow.component_evidence = dict(primary=result)
    return new, False
