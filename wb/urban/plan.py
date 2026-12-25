"""Urban-1. Agents supply dimensional briefs and a connected street graph."""

import re

from wb.common import canonical, fields, number, require, vector
from wb.parametric.kit import COLORS

VERSION = "Urban-1"
DISTRICT_SCOPE = (
    " 数量与分区的界限：单栋或有明确数量的建筑才使用 landmarks.count。"
    "用户只说成片、密集或某类街区时，将该片区的用途和区位写进 style，"
    "交给分区代理分配地块、决定数量和造型。不能把片区描述当成几十个同款地标。"
)


def eligible(text):
    return bool(
        re.search(
            r"港口|海港|街区|城镇|城邦|古城|王城|城池|城墙|古镇|村庄|聚落|山城|山镇|山村|山地聚落|山谷村落|都市|城市|市中心|小镇|夜城|商业街|未来城|滨河城|滨江城|city\b|town\b|downtown|neighbou?rhood|urban district",
            text,
            re.I,
        )
        and not re.search(
            r"室内|内部|分室|(?:艘|条)船|船只|摊位|穹顶礼堂|只能有|仅有|不[要许]增|不添加|interior",
            text,
            re.I,
        )
    )


BRIEF = """作为城市总规划师，为可填充背景的平地大型城镇设计室外场景。输出 {"name":"场景名","style":"设计意图","size":[宽,深,最高点],"night":true,"coverage":0.46,"lotM":24,"landmarks":[{"name":"指定名称","type":"building","size":[宽,深,高],"count":1,"zone":"north","finish":"blue"}]}。内容由用户需求决定，禁止复用固定城市。size 采用米，若未指定给合理规模，宽深 100–1200，高 10–400。lotM 是常规地块目标面宽 14–65 米，全场约 40–160 栋。coverage 是全场建筑投影覆盖目标 0.18–0.62，大城市中心宜0.42以上，保留街巷与公共空间。night 依据题材选择日景或夜景。landmarks 最多12行，每行 count 为1至32的整数，总数不超过64。仅给题材时精选1至4种有代表性的独立建筑，其余作为分区背景。landmarks 专门列用户明确要求的建筑、廊架、独立招牌和灯，未指定可空。分别用 building/arcade/sign/lamp，不得遗漏数量及尺寸。同款建筑同一行用 count 表示，明确要求造型不同请拆成不同名称的行。明确要求数量的各组建筑均须列出，未给宽深则自行补全。仅在原话要求两侧时按两侧数量总和列出，zone 为 flanks。普通背景楼和街灯不列入，由分区派生。zone 取 north,south,east,west,center,flanks,free。finish 为主体色，选 blue,navy,steel,stone,ivory,slate,glass,bronze,iron,brass,copper,brick,cream,teal,white,clay,oak,walnut,maple。木结构外墙选木材，勿用近色金属。静态建筑宽深各至少6米，高度至少2米，招牌的厚度至少0.2米。"""
LAND = """B 根据规模、题材和指定地标设计差异化片区。返回 {"districts":[{"name":"用途和意象","center":[中心x百分数,中心y百分数],"heightM":[下限,上限],"plot":1.0}]}。自主选择 2–5 个分区，中心分散且有主次，西南为0,0，东北为100,100。片区是背景建筑的功能分区，不要将某处路面、街灯或廊架作为建筑分区。按题材设计渐变高度，除非明确要求低层，高密市中心须有中层街墙，高层次中心及主峰。高度米，4米以上，不超过全场高度，普通天际线须低于指定的最高建筑并衬托地标，避免前排遮挡。plot 是片区面宽相对 lotM 的系数0.65至1.6。"""
ROADS = """D 自主设计路网骨架，贯通干道与不同宽度的支路在全部交点形成路口，考虑地块尺度和地标占地。返回 {"x":[[位置百分数,车道总宽米]],"y":[[位置百分数,车道总宽米]]}。x 为各南北路沿 X 轴的位置，y 为各东西路沿 Y 轴的位置。每轴严格递增，按规模选择 1–10 条，宽 5–20 米，街坊净宽深至少 24 米，典型街坊 50–95 米，街心主路宽于次路。地标所在街坊宽深要超过地标至少9米。百分数从西南角0到东北角100。"""
FACADE = """你是本区建筑外观 E。依据建筑尺度和具体风格决定窗户、屋顶、体量。传统小镇宜采用 gable 坡屋顶与 shutters 百叶窗。用可组合工具设计与街区用途相符的立面语言，轮廓、分段、冠部、窗格、招牌、屋顶都要有变化，不要复制其他区。给出 {"masses":["step","split"],"skins":["ribbon","fins"],"crowns":["mast","lantern"],"walls":["navy","steel"],"glow":["neon_cyan","neon_rose"],"pitchM":3.6,"signRate":0.5}。各表选2到4种不同元素，masses 选 slab,step,split,terrace,shaft,offset，skins 选 ribbon,fins,grid,braces,balconies,shutters，crowns 选 mast,lantern,gable,plant,spire,parapet，walls 选 stone,ivory,clay,white,navy,steel,blue,ink,glass,slate,teal,bronze,cream,brick,patina,indigo,black。glow 选 neon_cyan,neon_rose,neon_violet,neon_gold,neon_mint,neon_red,neon_white,warm_window。pitchM 每层2.7到5.5米。signRate 大广告占比0到1。"""
STREET = """你是街景 E。根据人群与题材安排沿街设施、交通、路缘。返回 {"kit":["lamp","car","tree"],"spacingM":14,"pavement":"slate","mark":"ivory","accent":"neon_gold"}。kit 从 lamp,car,tree,booth,bus,flag,bench,bike 中选3–7种不同设施，沿街每6–25米一处。pavement 选 slate,paving,gray,stone,iron，mark 选 ivory,white,honey,gray，accent 必须从 neon_cyan,neon_rose,neon_violet,neon_gold,neon_mint,neon_red,neon_white,warm_window 中选一项。"""
REVIEW = """你是总 E。已将实际三角网格渲染为正射俯视图和斜视图。依据像素、可见率、分区统计及用户要求判断画面问题。输出 {"diagnosis":"针对实测数据的判断","fill":1.12,"front":0.82,"lights":1.15,"mix":1}。fill 是相对初始建筑宽深倍率0.75–1.5，覆盖不足增大，过密减小。front 是南侧背景楼高度倍率0.5–1.25，地标遮挡时降低。lights 为灯窗与广告密度倍率0.4–2。mix 为0到9的整数，改变相邻楼型与冠部排列。不要改变明确指定物件的数量尺寸及道路。luminanceStd 是画面建筑亮度对比，低于0.14时应加强明暗变化，brightShare 是过亮像素占比，大于0.16时应降低灯窗密度。facadeLight 为发光材质占斜视建筑像素比例，夜景0.12到0.25已足，太亮应减少；白天按自然材质处理。每轮均相对初始方案提出改进，优先处理最明显问题。"""

MASS = "slab step split terrace shaft offset".split()
SKIN = "ribbon fins grid braces balconies shutters".split()
CROWN = "mast lantern gable plant spire parapet".split()
GLOW = "neon_cyan neon_rose neon_violet neon_gold neon_mint neon_red neon_white warm_window".split()


AUDIT = """你是 A 的独立需求核对。重新逐句核对原文和初稿，找出未列入 landmarks 的明确数量、尺寸、方向、物品，按完整清单返回 {"landmarks":[{"name":"名称","type":"building","size":[宽,深,高],"count":1,"zone":"north","finish":"blue"}]}。每个有数量或有高度的建筑都要独立列入，绝对不能由背景建筑代替。两侧各 N 座是总计 2N 座，zone 填 flanks。保留全部正确条目，不重复，不杜撰额外地标。缺宽深自行确定，遵循原物件字段、类型和颜色字典。"""
FOCUS = """你是专门负责地标的 E。按 buildings 清单顺序设计每种建筑。返回 {"forms":[["step","fins","mast","neon_cyan"]]}，每种一行，按清单行数返回，不展开 count。相近用途可以采用一致造型。依次为 mass、skin、crown、glow，工具选项在上下文中。仅钟楼或钟塔需要 clock，普通办公建筑不使用钟面。赛博地标强调明亮竖向灯带和变化的尖顶。"""


def prototypes(focus):
    """Map each confirmed instance to a unique design without mutating the brief."""
    slots = {}
    types = []
    owners = []
    for target in focus:
        row = {k: v for k, v in target.items() if k != "index"}
        key = canonical(row)
        if key not in slots:
            slots[key] = len(types)
            types.append(row)
        owners.append(slots[key])
    return types, owners


def focus(reply, n, *, distinct=True):
    fields(reply, "forms")
    rows = reply["forms"]
    require(isinstance(rows, list) and len(rows) == n, "必须为每栋指定建筑分别设计")
    for row in rows:
        require(
            isinstance(row, list)
            and len(row) == 4
            and all(
                key in allowed
                for key, allowed in zip(row, (MASS, SKIN, CROWN + ["clock"], GLOW))
            ),
            "请核对地标造型字典",
        )
    if distinct:
        require(len({tuple(row[:3]) for row in rows}) == n, "地标造型不能重复")
    return rows


def title(s):
    require(isinstance(s, str) and 0 < len(s.strip()) <= 100, "请提供简洁名称")


def brief(p):
    fields(
        p,
        "name style size night coverage lotM landmarks"
        + (" civic" if "civic" in p else ""),
    )
    title(p["name"])
    require(isinstance(p["style"], str) and 0 < len(p["style"]) <= 900, "风格无效")
    require(
        vector(p["size"], 3, 10, 1200)
        and min(p["size"][:2]) >= 100
        and p["size"][2] <= 400
        and type(p["night"]) is bool,
        "场地宽深100到1200米，高10到400米",
    )
    require(
        number(p["coverage"], 0.18, 0.62) and number(p["lotM"], 14, 65),
        "目标密度或面宽不适用",
    )
    require(isinstance(p["landmarks"], list), "landmarks 应为数组")
    require(
        len(p["landmarks"]) <= 12,
        f"地标表共有{len(p['landmarks'])}行，最多12行。合并同款并累加 count，保留用户指定物，移除自选背景楼、街灯和街景。传统聚落只保留单栋建筑和独立广场",
    )
    for a in p["landmarks"]:
        fields(
            a,
            "name type size count zone finish"
            + (" use" if "use" in a else "")
            + (" nearby" if "nearby" in a else ""),
        )
        if "nearby" in a:
            from .vernacular import NEARBY

            c = p.get("civic", {})
            require(
                isinstance(c, dict)
                and (c.get("roundWall") or c.get("preindustrial"))
                and a["type"] == "building"
                and a["nearby"] in NEARBY,
                "nearby 仅用于传统聚落的单体地标，请核对可选配套类型",
            )
        if "use" in a:
            from .vernacular import LANDMARKS

            c = p.get("civic", {})
            require(
                isinstance(c, dict)
                and (c.get("roundWall") or c.get("preindustrial"))
                and a["type"] == "building"
                and isinstance(a["use"], str)
                and a["use"] in LANDMARKS,
                "仅传统聚落的独立建筑使用 use，请按字典选择，其他地标省略",
            )
        title(a["name"])
        if a["zone"] == "flanks":
            for prefix, direction in [
                ("西侧", "west"),
                ("东侧", "east"),
                ("西部", "west"),
                ("东部", "east"),
            ]:
                if a["name"].startswith(prefix):
                    a["zone"] = direction
        plaza = (
            a["type"] == "plaza"
            and isinstance(p.get("civic"), dict)
            and (p["civic"].get("preindustrial") or p["civic"].get("roundWall"))
        )
        require(
            (plaza or a["type"] in ("building", "arcade", "lamp", "sign"))
            and vector(a["size"], 3, 0.1)
            and (
                not plaza
                or (
                    a["size"][2] == 0.1
                    and a["finish"] == "paving"
                    and min(a["size"][:2]) >= 6
                )
            )
            and all(x <= y for x, y in zip(a["size"], p["size"]))
            and (
                a["type"] != "building"
                or (min(a["size"][:2]) >= 6 and a["size"][2] >= 2)
            ),
            f"{a['name']} 尺寸或类型不适用。静态建筑宽深至少6米，高至少2米。露天广场仅限传统街区，宽深至少6米，高0.1米，饰面 paving。所有指定物不得超出场地。",
        )
        if a.get("use"):
            from . import farmstead

            if a["use"] in farmstead.USES:
                farmstead.constraints(a)
        require(
            type(a["count"]) is int and 1 <= a["count"] <= 32,
            f"{a['name']} 的 count 为 {str(a['count'])[:40]}，每行须为1到32的整数。"
            + DISTRICT_SCOPE,
        )
        require(
            a["zone"] in ("north", "south", "east", "west", "center", "free", "flanks"),
            f"{a['name']} 的 zone 只能是 north、south、east、west、center、free 或 flanks",
        )
        require(
            isinstance(a["finish"], str) and a["finish"] in COLORS,
            f"{a['name']} 饰面 {str(a['finish'])[:40]} 不可用，请按 finish 清单选择",
        )
    require(sum(a["count"] for a in p["landmarks"]) <= 64, "重点对象超过64个")
    if "civic" in p:
        from . import civic

        civic.check_brief(p)
    return p


def districts(r, p):
    fields(r, "districts")
    ds = r["districts"]
    minimum = 1 if p.get("rural") else 2
    require(
        isinstance(ds, list) and minimum <= len(ds) <= 5, f"需要{minimum}至5个建筑分区"
    )
    independent = {a["name"] for a in p.get("openAreas", [])}
    for d in ds:
        fields(d, "name center heightM plot")
        title(d["name"])
        require(
            d["name"] not in independent,
            "露天用地已经独立分区，不能再分配住宅或建筑代理",
        )
        require(
            vector(d["center"], 2, 0, 100),
            f"分区 {d['name']} 的中心坐标须在 0 到 100 之间",
        )
        require(
            vector(d["heightM"], 2, 4, p["size"][2])
            and d["heightM"][0] <= d["heightM"][1],
            f"分区 {d['name']} 的 heightM 需从低到高，两项都须在 4 到 {p['size'][2]} 米之间",
        )
        require(
            number(d["plot"], 0.65, 1.6),
            f"分区 {d['name']} 的 plot 应在 0.65 至 1.6 之间",
        )
    require(len({tuple(d["center"]) for d in ds}) == len(ds), "分区中心重合")
    return ds


def streets(r, p):
    fields(r, "x y")
    axes = []
    for key, length in zip("xy", p["size"]):
        rows = r[key]
        require(isinstance(rows, list) and 1 <= len(rows) <= 10, "每方向1至10条道路")
        a = 0
        intervals = []
        for row in rows:
            require(
                vector(row, 2, 0, 100) and 5 <= row[1] <= 20,
                "请使用百分位置与5至20米宽度",
            )
            c, w = row[0] * length / 100, row[1]
            require(
                c - w / 2 - a >= 24 - 1e-6,
                key + " 方向街坊小于24米，减少路数或调整间距",
            )
            intervals.append([a, c - w / 2])
            a = c + w / 2
        require(length - a >= 24 - 1e-6, "边缘地块过小")
        axes.append(intervals + [[a, length]])
    return [(x, y, u, v) for x, u in axes[0] for y, v in axes[1]]


def choices(rows, allowed, lo=2, hi=4):
    require(
        isinstance(rows, list)
        and lo <= len(rows) <= hi
        and all(isinstance(v, str) and v in allowed for v in rows)
        and len(set(rows)) == len(rows),
        f"请选择{lo}至{hi}种不同的工具 {allowed}",
    )


def facade(r):
    fields(r, "masses skins crowns walls glow pitchM signRate")
    for k, opts in zip(
        ("masses", "skins", "crowns", "walls", "glow"),
        (MASS, SKIN, CROWN, list(COLORS), GLOW),
    ):
        choices(r[k], opts)
    require(
        number(r["pitchM"], 2.7, 5.5) and number(r["signRate"], 0, 1),
        "窗距或广告比例无效",
    )
    return r


def street(r):
    fields(r, "kit spacingM pavement mark accent")
    choices(r["kit"], "lamp car tree booth bus flag bench bike".split(), 3, 7)
    require(r["accent"] in GLOW, "accent 须为 " + "、".join(GLOW))
    require(
        number(r["spacingM"], 6, 25)
        and r["pavement"] in ("slate", "paving", "gray", "stone", "iron")
        and r["mark"] in ("ivory", "white", "honey", "gray"),
        "路面或间距无效",
    )
    return r


def review(r):
    fields(r, "diagnosis fill front lights mix")
    require(
        isinstance(r["diagnosis"], str)
        and 0 < len(r["diagnosis"]) <= 600
        and number(r["fill"], 0.75, 1.5)
        and number(r["front"], 0.5, 1.25)
        and number(r["lights"], 0.4, 2)
        and type(r["mix"]) is int
        and 0 <= r["mix"] <= 9,
        "调整量越界",
    )
    return r


def graph(plan, p):
    w, d, _ = p["size"]
    xs = [round(x * w / 100, 4) for x, _ in plan["x"]]
    ys = [round(y * d / 100, 4) for y, _ in plan["y"]]
    nodes = []
    edges = []

    def chain(points, width):
        for pt in points:
            if pt not in nodes:
                nodes.append(pt)
        edges.extend(
            [nodes.index(a), nodes.index(b), width] for a, b in zip(points, points[1:])
        )

    for x, (_, width) in zip(xs, plan["x"]):
        chain([[x, y] for y in [0, *ys, d]], width)
    for y, (_, width) in zip(ys, plan["y"]):
        chain([[x, y] for x in [0, *xs, w]], width)
    return dict(
        nodesM=nodes,
        edges=edges,
        junctions=len(xs) * len(ys),
        blocks=(len(xs) + 1) * (len(ys) + 1),
    )
