"""ShopProgram-2. A public counter, storage and a task line. Local metres, +Y inward."""

from collections import Counter

from .common import fields, require
from .composition import street_brief

VERSION = "ShopProgram-2"
STATIONS = {
    "mirror": "顾客对镜试戴、试妆或坐式护理，带框镜、扶手椅、抽屉台",
    "rinse": "湿作清洗，水盆、龙头和毛巾",
    "bake": "现代烘烤，双层烤箱、控温钮和盘架",
    "prep": "手工备制，案板、擀杖和料罐",
    "weigh": "称量，托盘、表盘秤和小袋",
    "wrap": "剪裁整理与包装，操作台、纸卷、剪刀与系带",
    "consult": "咨询与登记，桌面、纸笔、台账与坐凳",
    "sort": "分拣与挑选，双层陈列托盘和样品",
    "work": "一般操作与修整，工作面、抽屉和备料格，无维修工具",
    "precision": "精密小件观察、拆装和检修，台式放大镜、分件盘、镊子、精密旋具、软垫和可坐工作位",
    "pigment": "绘画用品展示和选购，多排画笔、颜料罐和试色卡",
    "mechanic": "大件手工机械维修，工具挂板、扳手组、锤子、钳具和零件盘，不含电器或整车",
    "pour": "现代冷热饮品制作，冲调机、出液嘴、把手、磨料器、杯和碟",
    "browse": "书刊、图册或唱片选购，满架彩色书脊和翻阅用摊开书页",
    "exhibit": "大件或精细成品选购，带衬板的立体展示模型，按商品外形设计。适合有独特轮廓的长件、宽件和高件，不适合包装小件",
}
COUNTERS = {
    "pickup": "交接台与账册",
    "show": "双层敞开展售台",
    "pack": "包装台与纸袋",
}
GUIDE = """你负责本栋经营空间复案。专用设备库没有合适成套设备。若是单层开放店铺、对客作业或销售空间，须按本户业务在 stations 选通用实物，分别组织操作线和顾客区。不可因缺少专机而放弃可行的工作台、接待、展示与收纳。独立房间、明确空壳、多层、非营业用途或无法保留用户明确数量才交 {"use":"none"}，走通用分室。只就本栋判断，勿带入邻栋。
适用时交 {"use":"shop","line":["工位编号"],"side":"left","counter":"柜台编号","seats":整数,"samples":"主要实物名称","display":"group","island":"open"}。
line 从临街到后场排列 1 至 maxUnits 个独立操作位，可重复，按实际工作顺序和人数选择互补活动，勿用不相干设备凑数。side 为进门后的工位墙 left 或 right。另一侧有靠前柜台 counters、0至maxSeats个等候座、靠后多层收纳架。seats 仅计额外等候座。samples 写一至两种本业典型小件实物（商品、耗材或样品），供后续设计展示，最多32字符。选不同的主货品，不要用包装、支座替代商品，明确不展示时留空。display 选 group 重点展示或 dense 密集陈列。island 选 open 留空或在 canIsland 时增加中部低柜，retail 选 sales 用于挑选陈列，操作间可选 bench 备料整理，有坐式工位时加岛须 canSeatedIsland。岛台位于操作线一侧，顾客区和中线仍畅通。精细观察和拆装按小型手工具设计，不能用大型机械维修台替代。原话中点名的动作和物品优先于推测工序，按可见实物核对，商品不可缩小成玩具。原尺寸商品超过窗台小件上限时，必须至少一处 exhibit 实物展台，samples 改填可用的小型配套物品。没有配套小件留空。不可将试用、制作、清洗等工位替换为一般咨询或包装。"""
SAMPLE_GUIDE = """为本店自行设计一至两件有辨识度的小型商品、耗材或成品，放在窗台、陈列柜和备货架。只画 samples 中实际物品，按真实尺度，不要机器、文字或人。提交 {"models":[{"name":"实物名称","layers":[["round","色号",宽,深,高,数量]]}]}。
每件用2到6层表现从底到顶的截面变化。每层6项，形体选 round 椭圆柱、bulb 鼓腹椭球、box 倒角块。颜色取 colors。宽深高为本层整体包围框的整数毫米，宽8至320，深4至280，高3至300。数量1至4，沿宽度平分横排，占同一层，自动留缝，多件时单格宽至少10。各层自动居中落在下层，保持接触与稳固，避免上重下轻或悬空。每件总高至多380毫米。形体和材料应能表现用途，用层间差异塑造轮廓、边口、支座和部件。"""
COLORS = "walnut oak maple ivory ink teal cobalt wine ochre red orange bronze gold silver steel lime leaf pine cream honey clay rose sky jade linen plum white black".split()


GUIDE += street_brief.EQUIPMENT


def validate(r, item, cap):
    if r.get("use") == "none":
        fields(r, "use")
        return None
    # Bind the verified building title here. E need not retype an existing field.
    if "quote" not in r:
        r = dict(r, quote=item["name"][:96])
    r = dict({"island": "open", "display": "group"}, **r)
    fields(r, "use line side counter seats samples quote island display")
    require(
        r["display"] in ("group", "dense")
        and r["island"] in ("open", "sales", "bench"),
        "核对 display 与 island",
    )
    q = r["quote"]
    require(
        isinstance(q, str)
        and 1 <= len(q.strip()) <= 96
        and any(q in item.get(k, "") for k in ("name", "detail")),
        "请引用本栋用途原文",
    )
    require(
        r["use"] == "shop"
        and r["side"] in ("left", "right")
        and isinstance(r["counter"], str)
        and r["counter"] in COUNTERS
        and isinstance(r["samples"], str)
        and len(r["samples"]) <= 32,
        "核对 use、side、counter 和 samples",
    )
    require(
        type(r["seats"]) is int
        and 0 <= r["seats"] <= cap["maxSeats"]
        and isinstance(r["line"], list)
        and 1 <= len(r["line"]) <= cap["maxUnits"]
        and all(isinstance(i, str) and i in STATIONS for i in r["line"]),
        "按 maxUnits 取 line 的工位编号，等候座须在0到maxSeats之间",
    )
    if r["island"] != "open":
        require(
            cap["canIsland"]
            and (
                cap["canSeatedIsland"]
                or not {"mirror", "consult", "precision"}.intersection(r["line"])
            ),
            "中部净宽不足，保留工位，把 island 改为 open",
        )
    return dict(r, version=VERSION, models=[])


def contacts(layer):
    shape, _, w, _, _, n = layer
    step = w / n
    width = (step - (4 if n > 1 else 0)) * {"box": 2 / 3, "round": 0.94, "bulb": 0.56}[
        shape
    ]
    return [(step * (i - (n - 1) / 2), width / 2) for i in range(n)]


def profiles(reply):
    fields(reply, "models")
    models = reply["models"]
    require(isinstance(models, list) and 1 <= len(models) <= 2, "交一至两个样品")
    for model in models:
        fields(model, "name layers")
        layers = model["layers"]
        require(
            isinstance(model["name"], str)
            and 1 <= len(model["name"].strip()) <= 32
            and isinstance(layers, list)
            and 2 <= len(layers) <= 6,
            "每件样品须有名称和2至6层",
        )
        total = 0
        for i, layer in enumerate(layers):
            require(
                isinstance(layer, list) and len(layer) == 6,
                "每层须有形状、色号、宽深高和数量",
            )
            shape, color, w, d, h, n = layer
            if type(w) == type(n) == int and 1 <= n <= 4 and n > 1 and w < 10 * n:
                require(
                    False,
                    f"第{i + 1}层是{n}件，总宽{w}毫米太小。请将本层数量改为1并核对相邻层支承，或增大宽度到{10 * n}毫米以上。",
                )
            require(
                shape in ("box", "round", "bulb")
                and color in COLORS
                and all(type(v) is int for v in (w, d, h, n))
                and 8 <= w <= 320
                and 4 <= d <= 280
                and 3 <= h <= 300
                and 1 <= n <= 4
                and (n == 1 or w >= 10 * n),
                f"第{i + 1}层 {str(layer)[:90]} 无效。用 box、round 或 bulb，颜色取给定色号。整数毫米宽8至320、深4至280、高3至300，数量1至4，多件宽至少为数量的10倍。薄件请叠放为一叠，不要做单页。",
            )
            if i:
                prev = layers[i - 1]
                require(
                    all(
                        any(abs(a - b) + 1 < ra + rb for b, rb in contacts(prev))
                        for a, ra in contacts(layer)
                    ),
                    f"第{i + 1}层有部件接触不到下层，请收窄本层、增宽下层或改为单件",
                )
            total += h
        require(total <= 380, f"总高{total}毫米，须降至380以内")
    return models


def select(run, task, row, item, text, propose):
    check_guide = """独立审查本户设备组合。以 intent 原话为准，专查工位与实际用途和时代的对应关系。用户明确点名本栋活动或器具，available 有对应工位而 proposed 无法执行时须否决，指出缺项和可用编号。禁止用一般桌柜或名称代替有条件实现的活动，也不能引入异业设备。楼层、独立房间或空壳与开放营业厅冲突也要退回。不要扩张要求至未指定的配套、原型细节中的推测、外立面、其他楼栋或货物造型。返回 {"action":"check","arguments":{"pass":true,"issues":[]}}，失败置false并说明原因。"""

    cap = dict(
        canIsland=row["sizeM"][0] >= 8.6 and row["sizeM"][1] >= 6.1,
        canSeatedIsland=row["sizeM"][0] >= 10.5 and row["sizeM"][1] >= 6.1,
        maxUnits=min(6, int((row["sizeM"][1] - 1.56) / 1.72)),
        maxSeats=min(4, int((row["sizeM"][1] - 3.68) / 0.64)),
    )

    brief = row.get("brief", {})
    retail = brief.get("operation") == "goods"
    oversize = False
    if (
        retail
        and brief.get("product")
        and getattr(getattr(run, "model", None), "street_bearings", False)
    ):
        from . import exhibit

        whd = exhibit.envelope(run, task, brief, propose)
        if whd:
            oversize = any(a > b for a, b in zip(whd, [320, 280, 380]))
            cap.update(goodsWidthDepthHeightMM=whd, requiresExhibit=oversize)
            run.log(
                "product_size",
                lot=row["id"],
                product=brief["product"],
                sizeMM=whd,
                requiresExhibit=oversize,
            )
        else:
            run.warnings.append(row["id"] + " · 未核对代表商品尺寸，需复核展示比例")
    stations = {
        k: v
        for k, v in STATIONS.items()
        if not retail
        or k not in ("mechanic", "precision", "bake", "rinse", "pour", "prep")
    }
    local_item = (
        dict(name=item["name"], sizeM=row["sizeM"], order=brief) if retail else item
    )

    def check(reply):
        f = validate(reply, item, cap)
        if not f:
            return
        require(
            not oversize or "exhibit" in f["line"],
            "代表商品尺寸超过小件模型容量，须在 line 保留 exhibit 工位，可换掉一般工作台。",
        )
        require(
            all(k in stations for k in f["line"]),
            "按顾客选购设计。只能使用 stations 中的实物，销售成品不推测生产或维修。",
        )
        kit = dict(
            work=[STATIONS[s] for s in f["line"]],
            counter=COUNTERS[f["counter"]],
            samples=f["samples"],
            island=f["island"],
            waiting=f["seats"],
        )
        verdict = run.ask(
            "F",
            "check",
            check_guide + street_brief.EQUIPMENT,
            dict(
                intent=text,
                thisLot=street_brief.equipment(row),
                building=local_item,
                proposed=kit,
                available=stations,
            ),
        )
        passed = verdict["pass"] and not verdict["issues"]
        run.log(
            "equipment_review",
            lot=row["id"],
            proposed=kit,
            accepted=passed,
            issues=verdict["issues"][:3],
        )
        require(
            passed, "换用相符的工位或通用操作台。" + " ".join(verdict["issues"])[:196]
        )
        return f

    def failed(exc):
        run.warnings.append(row["id"] + " · 店内操作线未通过，保留一般建筑设计")

    f = propose(
        run,
        "E",
        "propose",
        GUIDE
        + (
            " 代表商品体量超过小件陈列上限，line 必须选择 exhibit。配套样品为可选项。"
            if oversize
            else ""
        ),
        dict(
            intent=text,
            thisLot=street_brief.equipment(row),
            building=local_item,
            stations=stations,
            counters=COUNTERS,
            **cap,
        ),
        check,
        task,
        alternative=failed,
    )
    if not f:
        return
    if "exhibit" in f["line"]:
        from . import exhibit, shop_stations

        layered = getattr(getattr(run, "model", None), "street_bearings", False)
        product = brief.get("product") or item["name"]

        def missed(exc):
            run.warnings.append(row["id"] + " · 商品造型未通过，展台留空")
            return None

        def check_model(reply):
            if layered:
                model = exhibit.validate(reply, product)
                size = exhibit.fit(
                    model, 0.688 if model["sizeMM"][0] <= 680 else 1.418, 1.49, 0.42
                )
                require(
                    exhibit.count_drawn(model, size) == len(model["parts"]),
                    "立式展台等比缩放后有部件薄于1.1毫米，细件稍加厚或合并",
                )
                verdict = run.ask(
                    "F",
                    "check",
                    "核实展示模型轮廓。sizeMM 是实际宽高和展示进深，parts 依次为名称、立体轮廓、色、真实投影的左下右上位置，原点左下，坐标已换算为毫米。waist 是双弧收腰体，ring 是空心圆环，ovalRing 是椭圆环，rise 从左下到右上，fall 从左上到右下。边界框只是范围，程序会按指定曲线生成实体。depthLayers 越大越靠近观者，叠放属正常。preview 为正面等比例方格采样，从上到下，点为空白，A 至 X 对应 parts 顺序。采样遗漏细件时以毫米数据为准。按实物主要部件比例、相对位置与可识别外观核对，不把无法从单视角验证的推测当作缺陷。否决整体轮廓不符、严重错位或缺少关键结构的提案，只描述相对位置与调整方向，可按实际毫米说明。不要要求单侧弧形、明确的弯折器物绝对轴对称。不苛求不可见部位和细部、可运转性、完整三维实体或真实厚度。只返回 pass 布尔值和 issues 字符串数组。",
                    dict(
                        product=product,
                        sizeMM=model["sizeMM"],
                        parts=exhibit.physical(model),
                        depthLayers=model["layers"],
                        preview=exhibit.projection(model),
                    ),
                )
                passed = verdict["pass"] and not verdict["issues"]
                run.log(
                    "product_review",
                    lot=row["id"],
                    accepted=passed,
                    issues=verdict["issues"][:2],
                    model=model,
                )
                require(
                    passed, "修正商品比例和形体。" + " ".join(verdict["issues"])[:240]
                )
                return model
            model = shop_stations.sections(reply, product)
            verdict = run.ask(
                "F",
                "check",
                "独立核实商品轮廓。sections 仅为部件意图，必须通过实际相应层的尺寸比对。只按 product 的常见实物、选购展示用途核对从底至顶的截面。layers 为形状、色、宽深高毫米和正面细节。若只是相近宽度色块叠成的柱子、漏掉有辨识度的大部件、方向或比例显著错误，必须否决并给出缺失部件与合理的宽高毫米区间。不要强求细小零件、支架、附件或不可表达的曲面细节。只返回 pass 布尔值和 issues 字符串数组。",
                dict(
                    product=model["name"],
                    layers=model["layers"],
                    sections=model["sections"],
                    totalHeightMM=sum(l[4] for l in model["layers"]),
                ),
            )
            passed = verdict["pass"] and not verdict["issues"]
            run.log(
                "product_review",
                lot=row["id"],
                accepted=passed,
                issues=verdict["issues"][:2],
            )
            require(passed, "修正商品轮廓和尺寸。" + " ".join(verdict["issues"])[:240])
            return model

        f["exhibit"] = propose(
            run,
            "E",
            "propose",
            exhibit.GUIDE if layered else shop_stations.GUIDE,
            dict(
                building=item["name"],
                product=product,
                colors=COLORS,
            ),
            check_model,
            task,
            alternative=missed,
        )
    if f["samples"].strip():

        def omit(exc):
            run.warnings.append(row["id"] + " · 样品未通过，保留已核对的操作与对客设施")
            return []

        def checked_samples(data):
            # One unsuitable secondary proposal must not erase a usable primary.
            from .common import Invalid

            try:
                return profiles(data)
            except Invalid as exc:
                models = data.get("models", [])
                if (
                    isinstance(models, list)
                    and len(models) == 2
                    and set(data) == {"models"}
                ):
                    for m in models:
                        try:
                            selected = profiles(dict(models=[m]))
                        except Invalid:
                            continue
                        run.log(
                            "sample_subset",
                            lot=row["id"],
                            kept=m["name"],
                            reason=str(exc)[:128],
                        )
                        run.warnings.append(
                            row["id"] + " · 仅保留通过尺寸及接触检查的一种样品"
                        )
                        return selected
                raise

        f["models"] = propose(
            run,
            "E",
            "propose",
            SAMPLE_GUIDE,
            dict(building=item["name"], samples=f["samples"], colors=COLORS),
            checked_samples,
            task,
            alternative=omit,
        )
    run.log(
        "shop_program",
        lot=row["id"],
        stations=f["line"],
        counter=f["counter"],
        samples=[m["name"] for m in f["models"]],
    )
    return f


PARTS = {
    "mirror": dict(counter=1, mirrorGlass=1, armRest=2, seatPad=1, backrest=1),
    "rinse": dict(counter=1, basin=1, tap=2, linen=2),
    "bake": dict(oven=2, ovenWindow=2, handle=2, dialSide=4, tray=2),
    "prep": dict(counter=1, board=1, rollingPin=1, handle=2, jar=2),
    "weigh": dict(counter=1, scale=1, dialSide=1, pan=1, bag=2),
    "wrap": dict(counter=1, rollerSide=1, shear=2, ribbon=1),
    "consult": dict(counter=1, book=1, pen=1, stool=1),
    "sort": dict(tray=2, leg=2, rim=4),
    "work": dict(counter=1, drawer=2, handle=2, bin=2),
    "precision": dict(counter=1, lens=1, tweezer=2, fineDriver=4, organizer=1, stool=1),
    "pigment": dict(counter=1, paintBrush=8, paintPot=8, swatch=6),
    "mechanic": dict(counter=1, pegboard=1, wrench=4, hammerHead=1, toolGrip=2, tray=1),
    "pour": dict(counter=1, brewer=1, nozzle=2, cup=3, hopper=1),
    "browse": dict(shelf=3, spine=21, page=2, readingBoard=1),
    "exhibit": dict(top=1, lining=1, stockPlinth=2),
}


def measure(kinds, groups, f, centers):
    units = {}
    for path, g in groups.items():
        name = kinds[path]
        key = path.rsplit("/", 1)[-1]
        if name.startswith("station_"):
            op = name.removeprefix("station_")
            if op == "exhibit" and f.get("exhibit", {}) and "parts" in f["exhibit"]:
                from . import exhibit

                m = f["exhibit"]
                copies = 2 if m["sizeMM"][0] <= 680 else 1
                if (
                    g["lining"]
                    and g["stockPlinth"] == copies
                    and sum(
                        g[k]
                        for k in (
                            "stockBox",
                            "dialSide",
                            "hoopSide",
                            "riseBarSide",
                            "fallBarSide",
                            "waistSide",
                        )
                    )
                    >= len(m["parts"]) * copies
                ):
                    units[key] = dict(
                        activity=STATIONS[op],
                        centerM=centers[path],
                        copies=copies,
                        model=exhibit.representative(m),
                    )
                continue
            if op == "exhibit" and (
                not f.get("exhibit")
                or sum(g[k] for k in ("stockBox", "stockBulb", "stockRound"))
                < len(f["exhibit"]["layers"]) * 2
            ):
                continue
            if op in PARTS and g >= Counter(PARTS[op]):
                units[key] = dict(activity=STATIONS[op], centerM=centers[path])
    counter = next(
        (
            p
            for p, g in groups.items()
            if kinds[p] == "serviceCounter"
            and g["counter"]
            and g[{"show": "shelf", "pickup": "book", "pack": "bag"}[f["counter"]]]
        ),
        None,
    )
    return dict(
        units=len(units),
        activities=units,
        plannedUnits=len(f["line"]),
        customerCounter=dict(type=COUNTERS[f["counter"]], centerM=centers[counter])
        if counter
        else None,
        racks=sum(
            kinds[p] == "shopStorage" and g >= Counter(leg=2, shelf=4)
            for p, g in groups.items()
        ),
        sampleParts=sum(
            g[k]
            for g in groups.values()
            for k in ("stockRound", "stockBulb", "stockBox")
        ),
        centerIslands=[
            dict(key=p.rsplit("/", 1)[-1], centerM=centers[p])
            for p, g in groups.items()
            if kinds[p] in ("salesIsland", "prepIsland")
            and g >= Counter(top=1, leg=2, shelf=1)
        ],
        sampleLabels=[m["name"] for m in f["models"]],
        **({"exhibitLabel": f["exhibit"]["name"]} if f.get("exhibit") else {}),
    )
