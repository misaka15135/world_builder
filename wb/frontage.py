"""Frontage-1. Ground-floor joinery within an Architecture-1 envelope, local ENU m."""

import re

from . import facade_screen
from .common import canonical, digest, fields, require, uid
from .parametric.kit import COLORS

VERSION = "Frontage-1"
FABRIC = {
    "墨绿": "pine",
    "深绿": "pine",
    "蓝绿": "teal",
    "青绿": "jade",
    "绿": "jade",
    "酒红": "wine",
    "砖红": "red",
    "红": "red",
    "深蓝": "navy",
    "蓝": "cobalt",
    "米白": "ivory",
    "白": "white",
    "米黄": "cream",
    "黄": "ochre",
    "黑": "ink",
    "粉": "rose",
    "green": "jade",
    "red": "red",
    "blue": "cobalt",
    "white": "white",
}


def cloth(item):
    """Bind a named awning color only to its own confirmed building brief."""
    colors = "|".join(FABRIC)
    cover = r"(?:遮阳篷|遮阳棚|遮篷|布篷|雨篷|腰篷|awning)"
    for clause in re.split(
        r"[，,。；;\n]", item.get("name", "") + "，" + item.get("detail", "")
    ):
        if re.search(r"不|别|无|禁|without|\bno\b", clause, re.I):
            continue
        if m := re.search(
            rf"({colors})(?:色)?的?\s*(?:条纹|帆布|布艺|布质)?{cover}", clause, re.I
        ):
            return {"version": "Cloth-1", "color": FABRIC[m[1].lower()]}
    return None


GOODS = {
    "none": "无商品",
    "folios": "书册与装帧品",
    "frames": "画幅、图板、平面作品",
    "cases": "有提手和搭扣的包或小箱",
    "dials": "指针计时器、仪表",
    "pots": "陶罐、器皿",
}
GUIDE = """只设计本栋首层临街面。按原文与本栋确认用途选择入口、开口、陈列和遮阳。只交
{"mode":"plain","goods":"none","shade":"none","color":"teal","quote":"用途原文"}。
mode 选 retail 对客展示或零售（低窗台、大橱窗和门头），work 生产车间或采光工作室（高窗与密格），
home 私密生活（窗板、窄窗与门套），plain 普通立面或不适用。前店后工时按临街一侧选。
goods 仅 retail 从 displays 选最接近真实成品的一类，无适合品类用 none。不可给住宅陈列货品。
有成品时加 staging 选择展示节奏，tiered 高低成组、focus 少量重点、row 等距连续。除非批量销售，优先选择高低成组或少量重点。
shade 选 cloth 分格布篷、hood 硬质雨篷、none 无篷。plain 不带篷。color 从 palette 选门面色，呼应墙与檐口并兼顾反差。
quote 只摘 intent 或 building.detail 内本栋用途的一小段连续原文。不要把屋内家具当作建筑外侧的构造。
再看临街活动、体量、开间、入口与屋顶关系。在同一对象补 trial 和 trialReason（240字内说明选择依据、假设和未证实之处）。当前只有案头信息，室内尚未建成，不能断言用途可见。
是否验证视线与是否修改立面分开考虑。trial="verify" 保留构造，请求完工后自选实物核对街面、斜看和门前，可补看使用面在门外和进门正视的情况。plain 也可申请，需完工后有可绑定的独立入口。说明想核实什么。trial="keep" 主动保留基础立面且不再观察，说明不观察的依据和局限。trial="screen" 请求实测窗洞、同壳体多案试建窗翼并复决，仅能细分开间，需非 plain 且 goods=none。不要为试验改变用途、取消陈列或强加临街展示要求。"""


def decision(row):
    """Separate the optional instruction from the persisted Frontage-1 recipe."""
    omitted = "trial" not in row and "trialReason" not in row
    trial = row.pop("trial", None)
    reason = row.pop("trialReason", "")
    allowed = row.get("mode") != "plain" and row.get("goods") == "none"
    if omitted:
        status = "unmentioned"
    elif (
        trial not in ("keep", "verify", "screen")
        or not isinstance(reason, str)
        or len(reason) > 240
        or (trial != "screen" and not reason.strip())
    ):
        status = "invalid"
    elif trial == "keep":
        status = "kept"
    elif trial == "screen" and not allowed:
        status = "outOfScope"
    else:
        status = "pending" if trial == "verify" else "requested"
    return dict(
        version="FacadeDecision-1",
        basis="briefAndShell",
        screenAllowed=allowed,
        trial=trial if isinstance(trial, str) else None,
        status=status,
        reason=reason[:240] if isinstance(reason, str) else "",
    )


def design(run, propose, task, owner, text, item, plan, pitch, *, on_decision=None):
    child = run.part(task, owner, "frontage", item["name"] + " · 沿街首层与入口")

    def check(row):
        trial = decision(row)
        fields(
            row,
            "mode goods shade color quote" + (" staging" if "staging" in row else ""),
        )
        mode, goods, shade = row["mode"], row["goods"], row["shade"]
        require(
            mode in ("retail", "work", "home", "plain")
            and goods in GOODS
            and (mode == "retail" or goods == "none")
            and shade in ("cloth", "hood", "none")
            and (mode != "plain" or shade == "none")
            and row.get("staging", "tiered") in ("tiered", "focus", "row")
            and row["color"] in COLORS,
            "核对 mode、goods、shade 和 color，只有 retail 可选展品，plain 不加篷。staging 选 tiered、focus 或 row",
        )
        quote = row["quote"]
        require(
            isinstance(quote, str)
            and 0 < len(quote.strip()) <= 96
            and (quote in text or quote in str(item.get("detail", ""))),
            "quote 只取 intent 或 building.detail 中至多96字连续原文",
        )
        if goods != "none":
            row.setdefault("staging", "tiered")
        if mode == "retail":
            row["glazing"] = "DisplayGlass-1"
        if mode != "plain" and (fabric := cloth(item)):
            row.update(shade="cloth", fabric=fabric)
        return (dict(row, version=VERSION) if mode != "plain" else {}), trial

    def fallback(exc):
        run.warnings.append("未取得有效的首层立面方案，沿用原开间 · " + str(exc)[:100])
        return {}, dict(
            version="FacadeDecision-1", status="invalid", reason=str(exc)[:120]
        )

    result, trial = propose(
        run,
        "E",
        "delegate",
        GUIDE,
        dict(
            intent=text,
            building=item,
            shell=plan,
            bayWidthM=round((item["size"][0] - 0.52) / plan["bays"], 3),
            pitchM=round(pitch, 3),
            displays=GOODS,
            palette=sorted(COLORS),
        ),
        check,
        child,
        alternative=fallback,
    )
    if trial["status"] == "requested":
        from . import facade_trials

        result = facade_trials.study(run, propose, child, text, item, plan, result)
    run.deliver(
        child,
        child.brief(),
        {next(iter(child.scope)): digest(canonical(result))},
        uid(),
    )
    trial.update(
        owner=owner,
        parent=task.id,
        task=child.id,
        frontageHash=digest(canonical(result)),
    )
    run.log("frontage_design", task=child.id, design=result, decision=trial)
    if on_decision:
        on_decision(trial.copy())
    return result


def merchandise(block, goods, x, base, index):
    """One small display piece. block takes centre x, depth offset, bottom and size."""
    tint = ("wine", "teal", "ochre", "cobalt")[index % 4]
    w = 0.36 + 0.04 * (index % 3)
    h = 0.22 + 0.038 * (index % 3)
    if goods == "cases":
        block("sampleCase", tint, x, 0, base, w, 0.17, h)
        block("clasp", "brass", x, -0.097, base + h * 0.57, 0.065, 0.024, 0.05)
        for s in (-1, 1):
            block("grip", "walnut", x + s * 0.075, 0, base + h, 0.022, 0.034, 0.07)
        block("grip", "walnut", x, 0, base + h + 0.07, 0.172, 0.034, 0.022)
    elif goods == "folios":
        for j in range(3 + index % 2):
            block(
                "folio",
                tint if j % 2 == 0 else "linen",
                x + j * 0.017,
                0,
                base + 0.055 * j,
                w - 0.032 * j,
                0.22,
                0.055,
            )
    elif goods == "frames":
        block("sampleFrame", "walnut", x, 0, base, w, 0.09, h + 0.14)
        block("mountBoard", "linen", x, -0.055, base + 0.03, w - 0.06, 0.02, h + 0.08)
        block("samplePrint", tint, x, -0.07, base + 0.08, w - 0.16, 0.01, h - 0.02)
    elif goods == "dials":
        block("clockCase", "walnut", x, 0, base, 0.38, 0.16, 0.4)
        block("clockFace", "ivory", x, -0.09, base + 0.045, 0.31, 0.02, 0.31)
        block("pointer", "ink", x, -0.11, base + 0.20, 0.022, 0.02, 0.13)
        block(
            "pointer",
            "ink",
            x + 0.045 * (-1) ** index,
            -0.11,
            base + 0.18,
            0.11,
            0.02,
            0.02,
        )
    elif goods == "pots":
        block("vessel", tint, x, 0, base, 0.26, 0.2, h)
        block("neck", tint, x, 0, base + h, 0.13, 0.12, 0.06)
        block("lip", "brass", x, 0, base + h + 0.06, 0.17, 0.15, 0.025)


def bay(c, panel, point, span, step, u, door, index):
    """Apertures, recessed glazing bars, stallrisers and hoods, front normal -Y."""
    row = c.frontage
    mode, col = row["mode"], row["color"]
    rim, mat = c.p["accent"], c.p["wall"]
    pitch = c.pitch
    width = min(step - 0.32, {"retail": 3.6, "work": 2.85, "home": 1.33}[mode])
    if mode == "home":
        width = min(width, step - 0.62)
    low = {"retail": 0.54, "work": 1.04, "home": 0.94}[mode]
    if door:
        width = min(step - 0.34, 2.3 if mode != "home" else 1.38)
        low = 0
    high = min(pitch - 0.46, 3.24)
    kind = "door" if door else "window"
    c.counts[kind] += 1
    c.tools.add(kind)
    for side in (-1, 1):
        panel(
            "jamb",
            mat,
            u + side * (step + width) / 4,
            -0.16,
            pitch / 2,
            (step - width) / 2,
            0.32,
            pitch,
        )
        panel(
            "shopPost",
            col,
            u + side * (width / 2 + 0.063),
            0.065,
            high / 2,
            0.126,
            0.13,
            high,
        )
    panel("lintel", mat, u, -0.16, (pitch + high) / 2, width, 0.32, pitch - high)
    if mode == "home":
        panel("drip", rim, u, 0.10, high + 0.055, width + 0.3, 0.20, 0.11)
    else:
        panel("fascia", col, u, 0.06, high + 0.20, step, 0.12, 0.40)
        panel("drip", rim, u, 0.10, high + 0.43, step, 0.20, 0.06)
        panel(
            "binding",
            "brass" if mode == "retail" else rim,
            u,
            0.13,
            high + 0.33,
            step,
            0.02,
            0.026,
        )
    if row.get("fitout", {}).get("use") == "craft":
        from . import trade_floor

        if door:
            trade_floor.emblem(panel, u, high, row["fitout"], col)
        else:
            trade_floor.window(panel, row["fitout"], u, low, width, high, index, col)
    elif row.get("fitout", {}).get("use") == "shop":
        from . import shop_fittings

        if door:
            shop_fittings.fascia(panel, row["fitout"], u, high, step, col)
        else:
            shop_fittings.window(panel, row["fitout"], u, low, width, high, index, col)
    elif door and mode != "home" and row.get("fitout"):
        from . import street_life

        if row["fitout"]["version"] == street_life.VERSION:
            street_life.sign(panel, u, high, step, row["fitout"])
    if door:
        panel("threshold", rim, u, -0.045, 0.08, width, 0.55, 0.16)
        if c.p["rooms"] and c.size[0] >= 8 and c.size[1] >= 8:
            for side in (-1, 1):
                panel(
                    "reveal",
                    col,
                    u + side * (width / 2 + 0.055),
                    -0.55,
                    (high + 0.16) / 2,
                    0.11,
                    0.46,
                    high - 0.16,
                )
            panel("soffit", col, u, -0.55, high + 0.045, width + 0.22, 0.46, 0.09)
    else:
        panel("stallriser", col, u, -0.16, (low - 0.08) / 2, width, 0.32, low - 0.08)
        panel("sill", rim, u, -0.085, low - 0.04, width, 0.47, 0.08)
        panel("inlay", rim, u, 0.022, (low - 0.08) / 2, width - 0.14, 0.044, low - 0.20)
        panel("inlay", col, u, 0.061, (low - 0.08) / 2, width - 0.23, 0.034, low - 0.29)
        transom = high - 0.38
        if (
            mode == "retail"
            and row.get("glazing") == "DisplayGlass-1"
            and "screen" not in row
            and "fitout" not in row
        ):
            # Between the merchandise and the street edge of the projecting sill.
            panel(
                "glazing",
                "display_glass",
                u,
                0.115,
                (low + transom - 0.035) / 2,
                width,
                0.014,
                transom - 0.035 - low,
            )
        panel("transom", rim, u, -0.27, transom, width, 0.08, 0.07)
        panes = max(2, round(width / (0.51 if mode == "work" else 0.74)))
        head = high - 0.10 if row["shade"] != "none" and mode != "home" else high
        for i in range(1, panes):
            panel(
                "mullion",
                rim,
                u + width * (i / panes - 0.5),
                -0.27,
                (transom + 0.035 + head) / 2,
                0.04,
                0.08,
                head - transom - 0.035,
            )
        if mode != "retail":
            divisions = 3 if mode == "work" and width >= 1.5 else 2
            for j in range(1, divisions):
                panel(
                    "mullion",
                    rim,
                    u + width * (j / divisions - 0.5),
                    -0.27,
                    (low + transom - 0.035) / 2,
                    0.052,
                    0.08,
                    transom - 0.035 - low,
                )
            if mode == "home":
                shutter = min(0.32, (step - width) / 2 - 0.17)
                for side in (-1, 1):
                    for k in range(5):
                        panel(
                            "shutter",
                            col,
                            u + side * (width / 2 + 0.15 + shutter / 2),
                            0.05,
                            low + (k + 0.5) * (high - low) / 5,
                            shutter,
                            0.1,
                            (high - low) / 5 - 0.022,
                        )
        elif row["goods"] != "none":

            def block(tool, color, x, y, z, w, d, h):
                panel(tool, color, x, -0.085 - y, z + h / 2, w, d, h)

            staging = row.get("staging", "row")
            count = min(4, int(width / 0.61))
            if staging == "focus":
                count = min(count, 1 + index % 2)
            for k in range(count):
                x = u + width * ((k + 0.5) / count - 0.5)
                lift = 0
                if staging != "row":
                    lift = 0.17 if staging == "focus" else 0.085 * ((index + k) % 3)
                    if lift:
                        block("displayStep", rim, x, 0, low, 0.55, 0.33, lift)
                merchandise(
                    block,
                    row["goods"],
                    x,
                    low + lift,
                    index + k,
                )
    if row["shade"] != "none" and (door or mode != "home"):
        n = 1 if row["shade"] == "hood" else max(3, round(width / 0.36))
        fabric = row.get("fabric")
        for k in range(n):
            color = "linen" if k % 2 else col
            if fabric:
                color = fabric["color"] if k % 4 != 2 else "linen"
            x = u + width * ((k + 0.5) / n - 0.5)
            panel("canopy", color, x, -0.03, high - 0.05, width / n, 0.57, 0.1)
            drop = 0.245 if fabric else 0.14
            if door:
                drop = min(drop, high - 2.32)
            panel(
                "valance",
                color,
                x,
                0.227,
                high - 0.10 - drop / 2,
                width / n,
                0.056,
                drop,
            )
    if "screen" in row:
        facade_screen.mount(c, panel, index, u, width, low, high, door)
    for side in (-1, 1):
        x = u + side * width * 0.23
        z = low + 0.39 * (high - low)
        c.rays.append(
            [
                kind,
                point(x, span + 0.3, z),
                point(x, span - (0.80 if door else 0.34), z),
            ]
        )


def intersects(start, end, cell):
    """Segment against one finished component's axis-aligned box."""
    near, far = 0.0, 1.0
    for origin, target, mid, size in zip(start, end, cell[3:6], cell[6:9]):
        lo, hi = mid - size / 2, mid + size / 2
        delta = target - origin
        if abs(delta) < 1e-9:
            if not lo <= origin <= hi:
                return False
            continue
        a, b = (lo - origin) / delta, (hi - origin) / delta
        near, far = max(near, min(a, b)), min(far, max(a, b))
        if near > far:
            return False
    return True


def entry_view(c, door, counters):
    """Sample the four corners of each counter from inside the principal door."""
    eye = [door[3], round(door[4] + 0.9, 6), round(door[5] + door[8] / 2 + 1.55, 6)]
    checks = []
    for path, slab in counters:
        clear = 0
        for sx in (-0.43, 0.43):
            for sy in (-0.43, 0.43):
                end = (
                    slab[3] + sx * slab[6],
                    slab[4] + sy * slab[7],
                    slab[5] + slab[8] / 2,
                )
                if not any(v is not slab and intersects(eye, end, v) for v in c.cells):
                    clear += 1
        checks.append(dict(path=path, clearCorners=clear))
    return dict(eyeM=eye, counters=checks)


def measure(c):
    """Read components after overrides. Count distinct bays, not canopy stripes."""
    shop = "structure/facade/south/level1/"
    awnings, widths, goods, counters = set(), [], 0, []
    glazing = []
    canopy = {}
    door = None
    for path, cell in zip(c.index.paths, c.cells):
        tool = cell[1]
        if path.startswith(shop):
            if tool == "canopy":
                awnings.add(path.rsplit("/", 1)[0])
                canopy[cell[2]] = canopy.get(cell[2], 0) + 1
            elif tool == "threshold":
                door = cell
            elif tool == "sill":
                widths.append(cell[6])
            elif tool == "glazing" and cell[2] == "display_glass":
                glazing.append([cell[6], cell[8]])
            elif tool in (
                "sampleCase",
                "folio",
                "sampleFrame",
                "clockCase",
                "vessel",
                "potBody",
                "sampleBox",
                "sampleBolt",
                "waist",
                "hoop",
                "riseBar",
                "fallBar",
                "dial",
                "stockRound",
                "stockBox",
                "stockBulb",
            ):
                goods += 1
        elif (path.startswith("level1/") and tool == "displayCounter") or (
            path.startswith("level1/open/serviceCounter")
            and tool == "counter"
            and c.frontage.get("fitout", {}).get("counter") == "show"
        ):
            counters.append((path, cell))
    return dict(
        version=VERSION,
        mode=c.frontage["mode"],
        openingsM=widths,
        **(
            dict(
                displayWindows=dict(
                    side="south",
                    level=1,
                    glassSizeM=glazing,
                    material="display_glass",
                    alpha=0.24,
                )
            )
            if glazing
            else {}
        ),
        shadedBays=len(awnings),
        **({"canopyPanels": canopy} if canopy else {}),
        displayParts=goods,
        indoorCounters=len(counters),
        **(dict(screen=facade_screen.report(c)) if "screen" in c.frontage else {}),
        **(dict(entryView=entry_view(c, door, counters)) if door and counters else {}),
    )
