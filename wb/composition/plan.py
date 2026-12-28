"""Scene planning contract and local collision-free arrangement for Compose-1."""

import re
from math import ceil, cos, pi, sin

from wb.architecture import EXAMPLE as FORTRESS
from wb.architecture import capacity
from wb.common import Invalid, fields, require, vector

from . import fixtures, grounds, landscape, passage, public_space, sports
from .geometry import PARTS, PRIMITIVES, TOOLS

VERSION = "Compose-1"
# SceneCheck and WIR numeric fields use the same finite coordinate range.
MAX_EXTENT_M = 1_000_000
CORNERS = {
    "northwest": "西北",
    "northeast": "东北",
    "southwest": "西南",
    "southeast": "东南",
}
EXAMPLES = {
    "urban": "规划一座 640×480 米、最高 130 米的高密度未来山城街区，夜景。建筑覆盖率约38%，街坊大小不一，突出地标轮廓。西北和东北有连续起伏山地，南北向河道蜿蜒穿过谷底。建筑沿坡错落布置，双岸留出连续绿带和步道，街道依山弯曲。设置地面道路、东西向跨河高架和上层纵向快速路组成的三层复杂立交，匝道连接两岸及上下层。东部一座宽22深20高88米的蓝色地标塔。住宅区暖光，商业区克制的青紫灯光。",
    "landscape": landscape.EXAMPLE,
    "fortress": FORTRESS,
    "inside": "设计一座20×24×9米的高精度蒸汽朋克机械展馆，深色木饰面、黄铜与墨绿。北端正中一座巨型齿轮机械钟，两侧共6台带底座的精密蒸汽机展品，4张休息长凳，8根装饰立柱和6盏悬吊灯。南侧入口中央保留宽3米深15米净高3米的通道。",
    "outside": "设计一座100×80米的科幻沙漠科研基地，沙色地表、白色舱体、钴蓝色与橙色细节。北部3座带舷窗的圆顶实验舱，西侧2座卫星天线，东侧2座桁架通讯塔，南部12组倾斜太阳能板，中央2辆六轮探测车，另设4个储罐。追求精致的工业结构与机械细节。",
}
GUIDE = (
    """优先使用通用组合建模 compose，根据用户描述自主创作任意类型的室内外静态场景。只有明确要求双层图书馆阅览厅、传统运河城或常规基础研究室/黄铜环形灯/指定命名资产时才使用后面相应专用协议。不要套用专用室内限制。
通用方案 arguments 格式 {"kind":"compose","name":"场景名称","environment":"indoor","size":[宽,深,高],"fixedSite":false,"style":"美术方向","aisle":[宽,深,净高],"items":[{"id":"英文短名","name":"中文原型名称","count":整数,"size":[宽,深,高],"mount":"floor","region":"free","features":{"工具名":最少使用次数},"detail":"组合建模要点"}],"problem":""}。
environment 可为 indoor 或 outdoor。户外城镇、山坡、河流、跨区道路或高架桥场景必须增加 landscape=true，场地宽深至少30米，高至少4米。山坡、河岸、河道、道路、桥梁由B/D/跨区E统筹，严禁把它们放入items。地形、跨区和委派均是可用能力，不能将分工说明写入problem，能交付时problem必须是空字符串。其他场景用平坦地面。、室内东西北三墙及天花自动生成，室内南面开敞。尺寸为米，场地宽深至少3米，高至少2米。全场 size 为布局起始尺寸。仅在用户明确要求固定三轴场地尺寸或要求保持明确的场地边界时，填 fixedSite=true。使用约数、未指定场地或允许扩展时填 false，系统可扩大场地以容纳构件。原型和通道尺寸仍须忠实保留。aisle 只为场地南面正中向北的室外预留通道或独立室内场景的过道。建筑内部的门前留空、讲解与楼内流线交楼层设计，不能在场地再预留一次。无场地通道要求取[0,0,0]，启用时三轴都取正数。按功能分解为1至12类独立原型，一般5–9类，id必须唯一且不超过24字符，以小写英文字母开头，仅用小写英文、数字或下划线，物件默认朝南，size为单件包围尺寸。每类1–200个，总数不超过600。室内悬吊物 mount=ceiling，其他floor。相互附着的零部件归入同一原型的detail，不把舷窗、桌上物、车轮等作为独立落地物。为布局留足间距。只将无法满足的硬要求填入problem。下文专用方案的限制不适用于compose。
每个原型region必须按用户指定方位填north、south、east、west、center、flanks(左右两侧)，其余free；方位以y北为正。每个原型features选最能表达用途的1到4种关键工具，值为单件必备的最少份数，通常为1，有明确部件数时填准确值。features 的数量绝不能重复计算 count，例如两盏八棱铜灯为 count=2 且 features={"lantern":1}。桌面灯具并入写字台，写字台 features 同时列 desk 和 reading_lamp。优先专用形状而非box。有对应成品组件时，应将其列为必备特征，例如钟面用clock。墙饰由场地完成，不能作为落地物。不要无故增加大型装饰物或用户未要求的围栏、墙板和通道。工具字典："""
    + str(PRIMITIVES)
    + " 成品组件（按语义主动选用 lantern 八棱铜灯、reading_lamp 绿罩台灯、armchair 软包扶手椅、clock_tower 四面钟楼、colonnade 古典柱廊）："
    + str(list(PARTS))
    + fixtures.GUIDE
    + sports.GUIDE
    + "。\n"
)


def validate(plan):
    expected = "kind name environment size style aisle items problem"
    if "fixedSite" in plan:
        expected += " fixedSite"
    if "landscape" in plan:
        expected += " landscape"
        require(
            type(plan["landscape"]) is bool
            and (not plan["landscape"] or plan["environment"] == "outdoor"),
            "地形仅适用于室外",
        )
    if "riverService" in plan:
        expected += " riverService"
    if "publicSpace" in plan:
        expected += " publicSpace"
    if "grounds" in plan:
        expected += " grounds"
    fields(plan, expected)
    fixed = plan.get("fixedSite", False)
    require(type(fixed) is bool, "场地尺寸策略无效")
    require(
        plan["kind"] == "compose" and plan["environment"] in ("indoor", "outdoor"),
        "场地类型无效",
    )
    require(plan["problem"] == "", "需求冲突 " + str(plan["problem"])[:300])
    for k in ("name", "style"):
        require(
            isinstance(plan[k], str) and 1 <= len(plan[k].strip()) <= 160,
            "场景名称或风格无效",
        )
    size = plan["size"]
    require(
        vector(size, 3, 2, MAX_EXTENT_M) and min(size[:2]) >= 3,
        "场地宽深至少 3 米、高至少 2 米，各轴不得超过 WIR 坐标范围",
    )
    if plan.get("landscape"):
        require(min(size[:2]) >= 30 and size[2] >= 4, "地形场地至少30×30×4米")
    aisle = plan["aisle"]
    require(
        vector(aisle, 3, 0, MAX_EXTENT_M)
        and (min(aisle) > 0 or max(aisle) == 0)
        and (not fixed or all(x <= y for x, y in zip(aisle, size))),
        "南侧通道尺寸无效",
    )
    require(
        isinstance(plan["items"], list) and 1 <= len(plan["items"]) <= 12,
        "请安排 1–12 类原型",
    )
    specs = {}
    for item in plan["items"]:
        fields(
            item,
            "id name count size mount detail features region"
            + (" use" if "use" in item else ""),
        )
        require(
            item["region"]
            in ("north", "south", "east", "west", "center", "flanks", "free", *CORNERS),
            f"{item.get('id')} 方位 {str(item['region'])[:28]} 无效，region 请使用 north、south、east、west、center、flanks 或 free",
        )
        require(
            isinstance(item["features"], dict)
            and 1 <= len(item["features"]) <= 4
            and all(
                (key in TOOLS or key == "building") and type(v) is int and 1 <= v <= 32
                for key, v in item["features"].items()
            ),
            "关键特征需选用工具字典中1至4种工具，每种1至32份",
        )
        if "building" in item["features"]:
            require(
                item["features"] == {"building": 1} and item["mount"] == "floor",
                "建筑必须单独使用 building 工具并落地",
            )
        k = item["id"]
        require(
            isinstance(k, str)
            and re.fullmatch("[a-z][a-z0-9_]{0,23}", k)
            and k not in specs,
            f"原型编号无效或重复 {str(k)[:48]}，每项用唯一短编号，首位小写字母，仅小写英文、数字或下划线，最多24字符",
        )
        require(
            all(
                isinstance(item[a], str)
                and 1 <= len(item[a].strip()) <= (2400 if a == "detail" else 180)
                for a in ("name", "detail")
            ),
            "构件说明无效",
        )
        require(
            type(item["count"]) is int and 1 <= item["count"] <= 200,
            "每类数量应为 1–200",
        )
        require(
            item["region"] != "flanks" or item["count"] >= 2,
            f"{k} 只有一件，无法同时位于两侧。保留数量，region 改用单一方位或 free",
        )
        require(
            item["mount"] == "floor"
            or (plan["environment"] == "indoor" and item["mount"] == "ceiling"),
            "挂接面无效",
        )
        require(vector(item["size"], 3, 0.001, MAX_EXTENT_M), "原型尺寸无效 " + k)
        if courts := sports.TOOLS.keys() & item["features"].keys():
            tool = next(iter(courts))
            require(
                item["features"] == {tool: 1} and item["mount"] == "floor",
                "运动设施必须独立落地，专用工具只写一次",
            )
            measured = sports.plan_size(tool, item["size"])
            require(
                not fixed or measured[:2] == item["size"][:2],
                f"固定场地请按训练尺寸至少 {measured[:2]} 米预留该运动设施",
            )
            item["size"] = measured
        if fixed:
            require(
                item["size"][2] <= size[2]
                and all(
                    a <= b for a, b in zip(sorted(item["size"][:2]), sorted(size[:2]))
                ),
                "原型尺寸超出固定场地 " + k,
            )
        if "use" in item:
            from wb.urban import farmstead

            require(
                passage.compatible(plan, item)
                and isinstance(item["use"], str)
                and item["use"] in farmstead.USES,
                "use 仅用于内河聚落的传统旅舍、畜舍和粮草仓 building",
            )
            farmstead.constraints(item)
        if "building" in item["features"]:
            limits = capacity(item["size"])
            require(
                any(limits["maxLevels"].values())
                and limits["bays"]
                and limits["sides"],
                f"{k} 的外廓 {item['size']} 米无法用 building 建造。"
                "请仅为该原型重选符合用途的几何工具，保留尺寸、数量及其他原型。"
                "若必须分层且没有可行方案，报告冲突。",
            )
        specs[k] = item
    require(sum(i["count"] for i in specs.values()) <= 600, "独立实例上限 600")
    if "riverService" in plan:
        passage.validate(plan, specs)
    if "publicSpace" in plan:
        public_space.validate(plan)
    if "grounds" in plan:
        grounds.validate(plan, specs)
    return specs


def size_site(plan, specs):
    if plan.get("fixedSite"):
        return plan
    size = [max(a, b) for a, b in zip(plan["size"], plan["aisle"])]
    for obj in specs.values():
        w, d, h = obj["size"]
        if not (d <= size[0] and w <= size[1]):
            size[0] = max(size[0], w)
            size[1] = max(size[1], d)
        size[2] = max(size[2], h)
    if plan.get("grounds"):
        size = grounds.reserve(size, specs)
    return dict(plan, size=size)


def summary(p):
    labels = {
        "风格": p["style"],
        "场地": "室内，南面开敞"
        if p["environment"] == "indoor"
        else "室外地形与跨区路线"
        if p.get("landscape")
        else "室外平地",
        "场地尺寸": "固定" if p.get("fixedSite") else "起始尺寸，可按实际布局自动扩大",
        "通道 (m)": " × ".join(map(str, p["aisle"])),
    }
    if campus := p.get("grounds"):
        labels["场地"] = "共享园地 · " + "、".join(
            label
            for k, label in (
                ("network", "步道与前场"),
                ("green", "绿化"),
                ("boundary", "入口与院界"),
                ("furniture", "室外街具"),
                ("fitout", "楼内分室"),
            )
            if campus[k]
        )
    if space := p.get("publicSpace"):
        labels["场地"] = "公共步行空间 · " + public_space.LIGHT[space["lighting"]]
        labels.pop("通道 (m)")
        labels["临水边"] = public_space.SIDES[space["water"]]
        labels["步道"] = public_space.SIDES[space["path"]]
        if space["path"] != "none":
            labels["步道净宽 (m)"] = round(public_space.Section(p).width, 2)
    if service := p.get("riverService"):
        labels["内河"] = (
            "东西流" if service["axis"] == "x" else "南北流"
        ) + f" · {service['ferries']} 条静态渡线，每线两岸栈台及一艘船"
    for j, o in enumerate(p["items"], 1):
        labels[f"{j} · {o['name']}"] = (
            str(o["count"])
            + " 件 · "
            + " × ".join(map(str, o["size"]))
            + " m · "
            + ("悬吊" if o["mount"] == "ceiling" else "落地")
            + " · "
            + {
                "free": "自由布置",
                "north": "北部",
                "south": "南部",
                "west": "西部",
                "east": "东部",
                "center": "中央",
                "flanks": "两侧",
                **CORNERS,
            }[o["region"]]
        )
        if "use" in o:
            from wb.urban import farmstead

            labels[f"{j} · {o['name']}"] += " · " + farmstead.USES[o["use"]]
        if wing := (campus or {}).get("wings", {}).get(o["id"]):
            form = {"court": "双翼前院", "west": "西翼", "east": "东翼"}[wing["form"]]
            labels[f"{j} · {o['name']}"] += f" · 含{form} {wing['projectionM']} m"
    return dict(**p, description=labels)


def bounds(p):
    a, b, h = p["aisle"]
    x = p["size"][0] / 2
    return [x - a / 2, 0, 0, x + a / 2, b, h] if a else None


LAYOUT = """根据构件大小与功能自主设计空间结构，入口在南(y=0)，x从西向东。返回 {"zones":{"原型id":[中心X百分数,中心Y百分数,首末中心X跨度百分数,首末中心Y跨度百分数,每行列数,朝向]}}，必须覆盖所有原型。各百分数是场地宽深的0至100数值，单件的跨度均为0，列数1。行数按数量向上取整。列数0表示椭圆排列（至少3件），其余为矩阵。朝向只能用 south/north/east/west/center (朝向场地中央的四个方向之一)。区域间预留实际尺寸和通道。沿左右两侧排列可用2列，多行覆盖南北，跨越中间通道。注意避免遮挡主景。朝向指正面朝哪里，与位置无关，位于北端的主景一般朝south，两侧一般朝center。避免让所有原型使用相同布局。north 必须位于 y=75至95，south 在 y=5至25，east 在 x=75至95，west 在 x=5至25，center 在50,50，flanks 为2列多行。多件同类时禁止重叠放置，必须有非零跨度。两侧共6件的例子 [50,50,62,60,2,"center"]。单排4件例 [50,80,75,0,4,"south"]。"""


class InsufficientSpace(Invalid):
    def __init__(self, message, minimum=None):
        super().__init__(message)
        self.minimum = minimum


def fit_layout(plan, specs, layout, check):
    adjusted = plan
    if plan.get("grounds") and isinstance(layout, dict) and "zones" in layout:
        # Only try a few compact layouts with a protected entrance before
        # reverting to the ordinary constraint solver for difficult sites.
        for iteration in range(3):
            for choice in grounds.options(adjusted, specs, layout):
                check()
                try:
                    return adjusted, sites(adjusted, specs, choice, axis=True)
                except InsufficientSpace:
                    pass
            w, d, h = adjusted["size"]
            # A large court must fit alongside the principal frontage in
            # at least one orientation. Grow only the missing dimension.
            if iteration == 0 and not plan.get("fixedSite"):
                main = specs[plan["grounds"]["main"]]
                fields_m = [
                    sorted(v["size"][:2])
                    for v in specs.values()
                    if sports.TOOLS.keys() & v["features"].keys()
                ]
                if fields_m:
                    across, along = max(fields_m, key=lambda v: v[0] * v[1])
                    required = max(w, across + main["size"][0] + 20), max(d, along + 12)
                    if required != (w, d) and required[0] * required[1] < 1.5 * w * d:
                        adjusted = dict(adjusted, size=[*required, h])
                        continue
            adjusted = dict(
                adjusted,
                size=[
                    min(MAX_EXTENT_M, ceil(w * 1.07)),
                    min(MAX_EXTENT_M, ceil(d * 1.07)),
                    h,
                ],
            )
        adjusted = plan
    while True:
        check()
        try:
            return adjusted, sites(adjusted, specs, layout)
        except InsufficientSpace as exc:
            if plan.get("fixedSite"):
                raise
            w, d, h = adjusted["size"]
            if exc.minimum:
                expanded = [max(w, exc.minimum[0]), max(d, exc.minimum[1]), h]
            else:
                growth = 1.1 if plan.get("grounds") else 1.5
                expanded = [
                    min(MAX_EXTENT_M, growth * w),
                    min(MAX_EXTENT_M, growth * d),
                    h,
                ]
            if expanded == adjusted["size"]:
                raise Invalid("无法在 WIR 坐标范围内安排构件，请调整布局") from None
            adjusted = dict(adjusted, size=expanded)


def sites(p, specs, layout, *, axis=False):
    from . import lounge

    fields(layout, "zones lounge" if "lounge" in layout else "zones")
    if "lounge" in layout:
        require(
            type(layout["lounge"]) is bool
            and p.get("environment") == "indoor"
            and lounge.suite(specs),
            "lounge 仅供配套客厅家具使用，取布尔值",
        )
    zones = layout["zones"]
    require(
        isinstance(zones, dict) and zones.keys() == specs.keys(),
        "布局编号与原型清单不同",
    )
    w, d, h = p["size"]
    rect = bounds(p)
    occupied = [rect] if rect else []
    if p.get("publicSpace"):
        section = public_space.Section(p)
        occupied.extend(section.reserved())
        zones = section.guide(specs, zones)
    if p.get("terrain"):
        occupied.extend(landscape.reserved(p))
    result = lounge.fit(p, specs, zones, occupied) if layout.get("lounge", True) else {}

    def order(k):
        item = specs[k]
        return (
            axis and k != p["grounds"]["main"],
            item["count"] != 1,
            -item["size"][0] * item["size"][1],
        )

    for k in sorted(specs, key=order):
        if k in result:
            continue
        obj = specs[k]
        n = obj["count"]
        zone = zones[k]
        require(
            isinstance(zone, list) and len(zone) == 6 and vector(zone[:4], 4, 0, 100),
            k + " 布局需要四个百分数、列数和朝向",
        )
        x, y, dx, dy, cols, face = zone
        require(
            type(cols) is int
            and 0 <= cols <= n
            and (cols or n >= 3)
            and face in ("north", "south", "east", "west", "center"),
            k + " 列数或朝向无效",
        )
        x, y, dx, dy = x * w / 100, y * d / 100, dx * w / 100, dy * d / 100
        # An omitted grid span uses physical pitch, never coincident centres.
        if cols > 1 and dx == 0:
            dx = min(0.84 * w, (cols - 1) * obj["size"][0] * 1.45)
        if cols > 0 and cols < n and dy == 0:
            dy = min(0.78 * d, (ceil(n / cols) - 1) * obj["size"][1] * 1.55)
        require(cols or min(dx, dy) > 0, k + " 椭圆需要长短轴")
        region = obj["region"]
        if region in CORNERS:
            x = max(0.75 * w, x) if "east" in region else min(0.25 * w, x)
            y = max(0.75 * d, y) if "north" in region else min(0.25 * d, y)
        # Enforce cardinal directions in world space, even for mirrored model coordinates.
        if region == "north":
            y = max(0.75 * d, d - y, y)
        elif region == "south":
            y = min(0.25 * d, d - y, y)
        elif region == "east":
            x = max(0.75 * w, w - x, x)
        elif region == "west":
            x = min(0.25 * w, w - x, x)
        elif region == "center":
            x, y, dx, dy = w / 2, d / 2, min(dx, 0.48 * w), min(dy, 0.48 * d)
        elif region == "flanks":
            require(n >= 2, "两侧至少需要两个对象")
            x, cols = w / 2, 2
            dx = max(dx, 0.55 * w)
            if n > 2:
                dy = max(dy, 0.45 * d)
        if region == "north":
            dy = min(dy, 2 * (y - 0.61 * d))
        elif region == "south":
            dy = min(dy, 2 * (0.39 * d - y))
        elif region == "east":
            dx = min(dx, 2 * (x - 0.61 * w))
        elif region == "west":
            dx = min(dx, 2 * (0.39 * w - x))
        u, v, t = obj["size"]
        z = h - t if obj["mount"] == "ceiling" else 0
        positions = []
        for i in range(n):
            if cols:
                rows = ceil(n / cols)
                px = x + dx * (i % cols / (cols - 1) - 0.5) if cols > 1 else x
                py = y + dy * (i // cols / (rows - 1) - 0.5) if rows > 1 else y
            else:
                px = x + dx / 2 * cos(2 * pi * i / n)
                py = y + dy / 2 * sin(2 * pi * i / n)
            direction = face
            if face == "center":
                if abs(w / 2 - px) > abs(d / 2 - py):
                    direction = "east" if px < w / 2 else "west"
                else:
                    direction = "north" if py < d / 2 else "south"
            yaw = ["south", "east", "north", "west"].index(direction)
            a, b = (v / 2, u / 2) if yaw % 2 else (u / 2, v / 2)
            if p.get("grounds"):
                # Reserved envelopes include half the distance to the next front.
                # Fixed boundaries retain the approved usable envelope.
                margin = 0 if p.get("fixedSite") else 4
                a += margin
                b += margin
            # Try preferred centres, then nearby free rectangle edges. No shrinking.
            boxes = [r for r in occupied if z < r[5] - 1e-7 and z + t > r[2] + 1e-7]
            gap = min(0.12, min(w, d) * 0.006)

            def clamp(value, half, length):
                return max(half, min(length - half, value))

            tx, ty = clamp(px, a, w), clamp(py, b, d)
            if a * 2 > w or b * 2 > d:
                raise InsufficientSpace(k + " 转向后超出地面", (2 * a, 2 * b))

            def legal(cx, cy, a=a, b=b, boxes=boxes, region=region, i=i, k=k):
                if not {
                    "north": cy >= d * 0.6,
                    "south": cy <= d * 0.4,
                    "west": cx <= w * 0.4,
                    "east": cx >= w * 0.6,
                    "center": abs(cx - w / 2) <= w * 0.25
                    and abs(cy - d / 2) <= d * 0.25,
                    "flanks": cx <= w * 0.4 if i % 2 == 0 else cx >= w * 0.6,
                    "free": True,
                    "northwest": cx <= w * 0.4 and cy >= d * 0.6,
                    "northeast": cx >= w * 0.6 and cy >= d * 0.6,
                    "southwest": cx <= w * 0.4 and cy <= d * 0.4,
                    "southeast": cx >= w * 0.6 and cy <= d * 0.4,
                }[region]:
                    return False
                return passage.signed(
                    p, k, (cx - a, cy - b), (cx + a, cy + b)
                ) and not any(
                    cx + a > l + 1e-8
                    and cy + b > bottom + 1e-8
                    and cx - a < right - 1e-8
                    and cy - b < top - 1e-8
                    for l, bottom, _, right, top, _ in boxes
                )

            if not legal(tx, ty):
                xs = {tx, a, w - a}
                ys = {ty, b, d - b}
                for l, bottom, _, right, top, _ in boxes:
                    xs.update((l - a - gap, right + a + gap))
                    ys.update((bottom - b - gap, top + b + gap))
                xs = sorted(
                    (i for i in xs if a <= i <= w - a), key=lambda i: (abs(i - px), i)
                )[:32]
                ys = sorted(
                    (i for i in ys if b <= i <= d - b), key=lambda i: (abs(i - py), i)
                )[:32]
                for _, tx, ty in sorted(
                    ((cx - px) ** 2 + (cy - py) ** 2, cx, cy) for cx in xs for cy in ys
                ):
                    if legal(tx, ty):
                        break
                else:
                    raise InsufficientSpace(
                        "没有可用位置 " + k + "，请调整排列或扩大场地"
                    )
            occupied.append((tx - a, ty - b, z, tx + a, ty + b, z + t))
            if axis and k == p["grounds"]["main"] and ty > b:
                occupied.append((tx - 5, 0, 0, tx + 5, ty - b, h))
            if n == 1 and obj["mount"] == "floor" and not p.get("grounds"):
                # Keep tall secondary objects off the middle of a focal object's face.
                # This proxy only participates in placement, never in WIR solids.
                reach = min(2.0, u / 2)
                fx, fy = ((0, -1), (1, 0), (0, 1), (-1, 0))[yaw]
                mx, my = tx + fx * (a + reach / 2), ty + fy * (b + reach / 2)
                rx, ry = (reach / 2, b * 0.8) if fx else (a * 0.8, reach / 2)
                occupied.append((mx - rx, my - ry, t * 0.4, mx + rx, my + ry, t * 0.9))
            # Vary the asymmetric crown without changing its reserved footprint.
            if n > 1 and obj.get("features") in ({"tree": 1}, {"plant": 1}):
                yaw += (
                    (0, 2, 1, 3, 2, 0, 3, 1)[i % 8]
                    if abs(u - v) < 1e-9
                    else 2 * (i % 2)
                )
            positions.append([tx, ty, z, yaw * pi / 2])
        result[k] = positions
    return result
