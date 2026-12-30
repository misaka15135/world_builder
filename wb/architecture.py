"""Architecture-1. Metric facade, void and storey construction with immutable envelopes."""

import re
from collections import Counter
from math import ceil

import numpy as np

from . import (
    arrival,
    components,
    frontage,
    furniture_brief,
    interiors,
    landmark_section,
    public_facade,
    public_roofs,
    public_wings,
    roofline,
    subdesign,
    venue,
)
from .common import Invalid, canonical, digest, fields, require, vector
from .geometry import validate_mesh
from .parametric.kit import COLORS, Mesh
from .scene import candidate_pairs, solids

VERSION = "Architecture-1"
SHELL_BUDGET = 4800
INTERIOR_BUDGET = 4800


class CellBudgetExceeded(Invalid):
    """The current recipe cannot fit in the bounded Blender job."""

    def __init__(self, limit, layer, tool):
        self.layer = layer
        super().__init__(f"单栋实体超过 {limit}，在 {layer} 生成 {tool} 时达到上限")


EXAMPLE = "用 Blender 精细建模一座中世纪城堡建筑群，固定场地 76×66×24 米，石板广场。只做外观，所有建筑都要有真实门窗洞口、石质线脚。北部正中一座 20×16×16 米的四层主堡，石灰岩和城垛，南向主入口。东西两侧共四座 8×8×14 米的三层方形哨塔，城垛顶。南侧两座 14×10×10 米的两层红色坡屋顶兵营。保留南侧中央宽 6 米深 36 米净高 4 米的通道。"
INTERIOR = "只为选中的主堡生成四层内部，保持外立面、门窗和屋顶不变。加上木楼板、东侧贯通各层的楼梯、栏杆。一层宴会厅，二层图书室，三层议事厅，四层卧室。其他建筑不变。"
ADJUST = "只把选中主堡的第三层改为图书室，其他楼层、楼梯、外观和其他建筑不变。"
PLAN_GUIDE = """若提供 landmark，按其中的整栋 sizeM、levels 和各层活动分配一个完整建筑原型。优先用户明确的外廓和用途。大型公共建筑的活动净面积、交通和前场应单独核算，venueScale 的单间小店数据仅适用于普通临街店。先根据每栋的真实用途和人数规划后续可展开的内部，含本轮只生成外观的建筑。venueScale 中 minM、targetM 是紧凑和通常情况下的宽、深、单层层高估算（米），楼层数乘层高后另加屋面。优先用户指定尺寸。按入口、主活动、附属房、楼梯反推占地，再留街道、院落和邻栋间距，不把家具等比例缩小塞进小屋。全场地面、石板广场、道路铺装由 B 提供，严禁为整场铺地创建独立原型。若用户要求建筑、城堡、楼房、塔楼、门窗开洞或多层内部，使用 compose。每类需要精细建筑建模的原型只能填 features={"building":1}，门窗、屋顶、层数和内外细节写入detail。按单栋外包尺寸规划建筑和逐层收分，外廓按可分配空间确定，不限制单栋最大边长，精细室内建议宽深至少8米，每层净宽留出楼梯及侧廊约4.45米，每间至少3.4米，1至16层，每层至少2.8米，坡顶另需预留屋顶空间。整体按用户指定尺度。
确认前先按使用人数、分室数、家具实际占地与通道反推外廓，用户指定尺寸优先，不要为不同用途机械沿用相同尺寸。interiorKitM 是每组家具宽深（米），应加操作余地。多层楼净宽扣除4.45米，进深扣约3米。前后分区时按两排可用深度之和另加1.8米中廊，每排应能放下本排完整家具与通道。首层前区被入口分成左右两侧，较宽侧净宽仅为总宽的一半减1.6米，前区并列陈设要按此留足宽度。连续工作席、多人阅读等按各组占地加实际通行空间，不能只按房间最小边长决定尺度。室内外留白也应与用途相称。
完整建筑或跨楼层室内必须用 outdoor 场地承载 building。每栋内部功能与陈设全写入该栋 detail，交由楼层设计师建造，不得作为并列落地原型，未要求的场外通道填 [0,0,0]。若只需单个开敞室内环境，可选 indoor，直接列家具，不再嵌套一栋房屋。参考 interiorExamples 的空间组织方法，禁止额外套用参考案例里的设施。
建筑 detail 是用户要确认的建造范围。完整保留用户要求。用户未指定的细节交给下级设计，不在确认稿额外承诺特定房间方位、开口、设备或精确构造。工具范围只有单体正中主入口、窗洞、室内朝通道的开口和 interiorKitM 等可用家具，未支持的特殊实物保留需求并注明待核对。"""
GUIDE = (
    """你是建筑师 E，选择 Blender 工具和参数。只给出 {"levels":3,"bays":5,"sides":3,"door":true,"windows":true,"trim":"classic","roof":"flat","wall":"limestone","accent":"stone","roofColor":"tile","floor":"oak","stairs":"east","rooms":[]}。levels 为1至16的整层数，按高度安排层数。高塔优先采用多层立面，非重点建筑不必生成内部，仅外观预算4800个实体，有内部时共享9600个实体，优先保留层数和功能。bays 为正背面每层开间数(1,3,5,7,9)，正中底层门占一个开间。sides 为每侧1至8开间。每开间至少1.45米，沿街展示、作业和住宅需要真实入口与窗户，适合时用至少3个开间，零售优先保留每开间2.3米以上。door、windows 分别选择真实入口及窗洞。trim 线脚 none/simple/classic，roof 选 flat 简洁平顶、parapet 女儿墙与分段压顶（沿街商住的平顶优先）、monitor 带连续高侧窗的抬高屋脊（需要顶部采光、通风的作业或展览空间）、hip 四坡顶、lowHip 浅四坡、gable 正面山墙、crossGable 侧面山墙、battlement 城垛。只有防御、堡垒语义或用户指定才用城垛。坡顶层高不足时先考虑 parapet，仍不足用 flat。立面标志无依据选 plain。wall、accent、roofColor、floor 是材质。stairs 是楼梯位置 east/west。只做外观时 rooms=[]，有内部时 rooms 按楼层从低到高列出用途，每层一个英文值，hall 大厅、banquet 宴会、library 图书室、council 议事、bedroom 卧室、empty 空房。内部自动组合楼板、楼梯、栏杆与对应陈设。所有字段都要提供。材质仅可选 """
    + ", ".join(COLORS)
)
KEYS = (
    "levels bays sides door windows trim roof wall accent roofColor floor stairs rooms"
)
INSIDE = {"stairs", "rooms", "floor"}
ROOMS = ("hall", "banquet", "library", "council", "bedroom", "empty")


def roof_caps(size):
    w, d, h = size
    return {
        "flat": 0.28,
        "battlement": 1.12,
        "hip": min(h * 0.24, min(w, d) * 0.31),
        **roofline.CAPS,
    }


def stair_geometry(clear_depth, pitch):
    """Straight flight in metres, with a landing reserved at each end."""
    n = ceil(pitch / 0.185)
    run = min(clear_depth - 1.76, n * 0.295)
    return n, run, run / n


def capacity(size, *, min_pitch=2.8):
    """Discrete limits for one envelope, using the same metric tests as validate."""
    w, d, h = size
    return dict(
        maxLevels={
            roof: max(
                (n for n in range(1, 17) if (h - cap) / n >= min_pitch), default=0
            )
            for roof, cap in roof_caps(size).items()
        },
        bays=[n for n in range(1, 10, 2) if (w - 0.52) / n >= 1.45],
        sides=[n for n in range(1, 9) if (d - 1.16) / n >= 1.45],
    )


def hall_pitch(item, text):
    """Protect tall activity spaces before dividing an autonomous shell."""
    if (
        not item.get("siteOverview")
        or item.get("districtLevels")
        or re.search(
            r"(?:[0-9一二两三四五六七八九十多双单]+\s*(?:层|楼)|层数|楼层|复式|夹层|多层|\d+\s*F\b|storeys?|stories|floors?)",
            text,
            re.I,
        )
    ):
        return 2.8
    ref = venue.for_item(item, text)
    if ref and ref["minM"][2] >= 5:
        pitch = ref["minM"][2]
        if any(capacity(item["size"], min_pitch=pitch)["maxLevels"].values()):
            return pitch
    return 2.8


def validate(p, size, *, infill=False):
    fields(p, KEYS)
    require(
        vector(size, 3, 0.001, 1_000_000),
        "建筑外廓超出 WIR 坐标范围",
    )
    for name, limit in (("levels", 16), ("bays", 9), ("sides", 8)):
        require(
            type(p[name]) is int and 1 <= p[name] <= limit, "建筑整数参数无效 " + name
        )
    require(p["bays"] % 2 == 1, "正面开间须为奇数")
    require(
        all(type(p[k]) is bool for k in ("door", "windows")), "门窗开关必须为布尔值"
    )
    require(
        p["trim"] in ("none", "simple", "classic")
        and p["roof"] in ("flat", "hip", "battlement", *roofline.CAPS)
        and p["stairs"] in ("east", "west"),
        "线脚、屋顶或梯位无效",
    )
    for k in ("wall", "accent", "roofColor", "floor"):
        require(
            isinstance(p[k], str) and p[k] in COLORS,
            f"建筑材质未登记，{k}={str(p[k])[:48]}，请按材质表更换该字段",
        )
    rooms = p["rooms"]
    require(
        isinstance(rooms, list)
        and (
            not rooms
            or (
                len(rooms) == p["levels"]
                and all(r in ROOMS for r in rooms)
                and p["door"]
            )
        ),
        "内部须有入口及逐层用途",
    )
    w, d, h = size
    if rooms and not infill:
        require(w >= 4 and d >= 4, "带楼梯的内部需要足够的楼板与梯井空间")
    bounds = capacity(size)
    roof = p["roof"]
    if infill:
        require(
            rooms
            and roof == "flat"
            and interiors.can_partition(size, p["levels"], infill=True),
            "在原墙内分层需要可用净区和原顶盖",
        )
    pitch = (h if infill else h - roof_caps(size)[roof]) / p["levels"]
    require(
        pitch >= 2.8,
        f"层高不足2.8米，当前每层{pitch:.3f}米。各屋顶最多层数 {bounds['maxLevels']}，0 表示不可用。保留明确层数并优先调整屋顶。",
    )
    require(
        p["bays"] in bounds["bays"] and p["sides"] in bounds["sides"],
        f"开间过密，可选 bays={bounds['bays']}，sides={bounds['sides']}",
    )
    return pitch


class Construction:
    def __init__(
        self,
        p,
        size,
        clearance=0,
        fittings=None,
        subdivision=None,
        facade="plain",
        overrides=None,
        elevation="plain",
        repeat_limits=None,
        sheltered=False,
        deck_inset=0.03,
        infill=False,
        street_front=None,
        sky_ports=None,
        entry_design=None,
        landmark_facade=None,
        landmark_daylight=None,
        landmark_massing=None,
        fixture_stock=None,
        public_profile=None,
        wings=None,
    ):
        self.pitch = landmark_section.clear_pitch(
            validate(p, size, infill=infill), p["levels"], landmark_massing
        )
        self.infill = infill
        self.sheltered = sheltered or infill
        self.repeat_limits = {} if repeat_limits is None else repeat_limits
        require(
            isinstance(self.repeat_limits, dict)
            and all(
                k in {f"level{i}" for i in range(1, len(p["rooms"]) + 1)}
                and type(v) is int
                and 1 <= v <= 16
                for k, v in self.repeat_limits.items()
            ),
            "楼层陈设上限无效",
        )
        self.cell_limit = SHELL_BUDGET + (INTERIOR_BUDGET if p["rooms"] else 0)
        self.landmark_facade = landmark_facade
        self.landmark_massing = landmark_massing
        self.fixture_stock = fixture_stock or {}
        self.stock_used = Counter()
        if landmark_massing:
            require(
                landmark_facade and not sheltered and not sky_ports,
                "退台外形与保留建筑或步廊接口不兼容",
            )
            landmark_section.validate(landmark_massing, size, p["levels"], self.pitch)
        self.landmark_daylight = landmark_daylight
        if landmark_daylight is not None:
            require(
                isinstance(landmark_daylight, list)
                and len(landmark_daylight) == p["levels"]
                and all(
                    v in ("controlled", "private", "open", "normal")
                    for v in landmark_daylight
                ),
                "地标分层采光与层数不符",
            )
        if landmark_facade:
            self.cell_limit = (
                (30600 if landmark_massing else 27000) if p["rooms"] else 7200
            )
        self.elevation = elevation
        self.public_profile = public_profile
        self.wings = wings
        self.projection = wings["projectionM"] if wings else 0
        if wings:
            public_wings.validate(wings, p, size)
        if p["rooms"] and (public_profile or wings):
            self.cell_limit = max(self.cell_limit, 24000)
        if public_profile is not None:
            public_facade.validate(public_profile)
            self.pitch = public_roofs.pitch(public_profile, p, size, self.pitch)
        self.frontage = street_front or {}
        self.arrival = entry_design or {}
        if self.arrival:
            require(
                p["windows"]
                and p["door"]
                and p["bays"] >= 3
                and (size[0] - 0.52) / p["bays"] >= 2
                and self.pitch >= 3
                and not self.frontage
                and not sheltered,
                "改动与入口通廊不兼容",
            )
        self.sky_ports = sky_ports or {}
        self.subdivision = subdivision or {}
        self.simplify_fittings = bool(
            self.landmark_facade
            or wings
            or (public_profile and "roof" in public_profile)
            or any(
                kit in ("studyRow", "studyBank", "readingRow", "diningRow", "singleBed")
                for rooms in self.subdivision.values()
                for r in rooms
                for kit in [r.get("fixture"), *r.get("suite", ())]
            )
        )
        self.overrides = overrides or {}
        self.index = components.Index()
        self.motif = facade
        self.fittings = fittings or [[] for _ in p["rooms"]]
        self.clearance = clearance
        self.p = p
        self.size = size
        self.cells = []
        self.room_parts = {}
        self.rays = []
        self.layer = "shell"
        self.w, self.d = (size[0] - 0.52) / 2, (size[1] - 0.52) / 2
        self.x, self.y = self.w - 0.32, self.d - 0.32
        if self.sheltered:
            self.x, self.y = size[0] / 2 - deck_inset, size[1] / 2 - deck_inset
        self.counts = Counter()
        self.tools = set()

    def box(self, tool, color, x, y, z, a, b, c, bevel=0.012, taper=1):
        if len(self.cells) >= self.cell_limit:
            raise CellBudgetExceeded(self.cell_limit, self.layer, tool)
        # Keep silhouettes and full component identity. Small repeated fittings
        # otherwise spend most of the district mesh budget on sub-centimetre edges.
        if (
            self.simplify_fittings
            and self.layer.startswith("level")
            and taper == 1
            and min(a, b, c) < 0.18
            and self.index.unit
        ):
            bevel = 0
        require(min(a, b, c) > 0.001, "构件过薄 " + tool)
        self.cells.append(
            [
                self.layer,
                tool,
                color,
                *[
                    round(v, 6)
                    for v in (x, y, z, a, b, c, min(bevel, min(a, b, c) / 6), taper)
                ],
            ]
        )
        self.index.cell(self.layer, tool)
        self.tools.add(tool)

    def facade(self, side):
        p = self.p
        mat, rim = p["wall"], p["accent"]
        length, span, n = (
            (self.y, self.w, p["sides"]) if side % 2 else (self.w, self.d, p["bays"])
        )
        pitch = self.pitch
        step = 2 * length / n

        def point(u, v, z):
            return [(u, -v, z), (v, u, z), (-u, v, z), (-v, -u, z)][side]

        def panel(tool, col, u, v, z, width, depth, height, edge=0.012):
            self.box(
                tool,
                col,
                *point(u, span + v, z),
                *((depth, width) if side % 2 else (width, depth)),
                height,
                edge,
            )

        entry = side == 0 or (side == 2 and self.frontage.get("rearDoor", False))
        face = "structure/facade/" + ("south", "east", "north", "west")[side]
        self.index.front = face
        for j in range(p["levels"]):
            z = j * pitch
            connected = (
                side in (1, 3)
                and self.sky_ports.get("east" if side == 1 else "west") == j + 1
            )
            for i in range(n):
                u = -length + (i + 0.5) * step
                if (
                    side == 0
                    and self.wings
                    and public_wings.replaced(self.wings, j, i, n)
                ):
                    continue
                door = p["door"] and i == n // 2 and j == 0 and entry
                portal = connected and i == (0 if side == 1 else n - 1)
                kind = "door" if door or portal else "window" if p["windows"] else "bay"
                front = face + f"/level{j + 1}"
                self.index.group(front, f"{j + 1}F", face, "facadeLevel")
                self.index.front = self.index.numbered(front, kind)
                if portal:
                    from .composition.skywalk import doorway

                    doorway(self, side, panel, point, step, z)
                    continue
                if kind == "window":
                    self.index.links[self.index.front] = (
                        self.index.front,
                        f"level{j + 1}",
                        side,
                        u,
                    )
                if not side and not j and self.frontage:
                    frontage.bay(self, panel, point, span, step, u, door, i)
                    continue
                if not side and not j and self.arrival:
                    arrival.bay(self, panel, point, span, step, u, door, i)
                    continue
                # The clear band between bays stays outside apertures and cornices.
                aperture = self.index.front
                if (
                    self.elevation != "plain"
                    and i > 0
                    and not (
                        self.wings
                        and side == 0
                        and public_wings.replaced(self.wings, j, i - 1, n)
                    )
                    and step >= 2.95
                    and not (
                        side == 0
                        and j == p["levels"] - 1
                        and self.motif != "plain"
                        and i in (n // 2, n // 2 + 1)
                    )
                    and not (
                        door or (side == 0 and j == 0 and p["door"] and i == n // 2 + 1)
                    )
                ):
                    self.index.front = self.index.group(
                        front + "/articulation", "立面装饰"
                    )
                    left = u - step / 2
                    if self.elevation == "pilasters":
                        panel(
                            "pilaster",
                            rim,
                            left,
                            0.063,
                            z + pitch / 2,
                            0.255,
                            0.126,
                            pitch - 0.94,
                        )
                        for t in (-1, 1):
                            panel(
                                "capital",
                                rim,
                                left,
                                0.095,
                                z + pitch / 2 + t * (pitch / 2 - 0.39),
                                0.38,
                                0.19,
                                0.16,
                            )
                    elif self.elevation == "fins":
                        for t in (-1, 1):
                            panel(
                                "fin",
                                "steel",
                                left + t * 0.10,
                                0.119,
                                z + pitch / 2,
                                0.055,
                                0.238,
                                pitch - 0.48,
                            )
                    elif self.elevation == "illuminated":
                        panel(
                            "channel",
                            rim,
                            left,
                            0.064,
                            z + pitch / 2,
                            0.21,
                            0.128,
                            pitch - 0.46,
                        )
                        panel(
                            "strip_light",
                            "opal",
                            left,
                            0.146,
                            z + pitch / 2,
                            0.066,
                            0.036,
                            pitch - 0.54,
                        )
                    self.index.front = aperture
                if not door and not p["windows"]:
                    panel("wall", mat, u, -0.16, z + pitch / 2, step, 0.32, pitch)
                    continue
                width = min(step * 0.62, 2.8 if door else 1.4)
                low = 0 if door else min(1.12, 0.32 * pitch)
                high = min(pitch - 0.38, 3.5 if door else low + 2.65)
                profile = (
                    self.public_profile
                    if step >= 2.0
                    and p["trim"] != "none"
                    and not (
                        side == 0 and j == p["levels"] - 1 and self.motif != "plain"
                    )
                    else None
                )
                if profile and not door:
                    width, low, high = public_facade.opening(
                        profile["role"], step, pitch
                    )
                mid = z + (low + high) / 2
                tool = "door" if door else "window"
                self.counts[tool] += 1
                self.tools.add(tool)
                # Entire wall thickness is omitted at the aperture.
                for s in (-1, 1):
                    panel(
                        "jamb",
                        mat,
                        u + s * (step + width) / 4,
                        -0.16,
                        z + pitch / 2,
                        (step - width) / 2,
                        0.32,
                        pitch,
                    )
                if low:
                    panel("wall", mat, u, -0.16, z + low / 2, width, 0.32, low)
                panel(
                    "wall",
                    mat,
                    u,
                    -0.16,
                    z + (high + pitch) / 2,
                    width,
                    0.32,
                    pitch - high,
                )
                for fraction in (-0.23, 0.23):
                    self.rays.append(
                        [
                            tool,
                            point(
                                u + fraction * width,
                                span + 0.3,
                                z + low + 0.32 * (high - low),
                            ),
                            point(
                                u + fraction * width,
                                span - 0.34,
                                z + low + 0.32 * (high - low),
                            ),
                        ]
                    )
                if not door:
                    panel(
                        "mullion",
                        "bronze",
                        u,
                        -0.11,
                        mid,
                        0.055,
                        0.08,
                        high - low,
                        0.007,
                    )
                    for s in (-1, 1):
                        panel(
                            "mullion",
                            "bronze",
                            u + s * (width + 0.055) / 4,
                            -0.11,
                            mid + 0.12 * (high - low),
                            (width - 0.055) / 2,
                            0.08,
                            0.055,
                            0.007,
                        )
                if p["trim"] == "none":
                    continue
                if profile:
                    public_facade.decorate(
                        self,
                        panel,
                        profile["role"],
                        side,
                        i,
                        u,
                        step,
                        z,
                        width,
                        low,
                        high,
                    )
                    continue
                for s in (-1, 1):
                    panel(
                        "trim",
                        rim,
                        u + s * (width / 2 + 0.069),
                        0.067,
                        mid,
                        0.138,
                        0.134,
                        high - low,
                        0.018,
                    )
                panel(
                    "lintel",
                    rim,
                    u,
                    0.084,
                    z + high + 0.075,
                    width + 0.34,
                    0.168,
                    0.15,
                    0.021,
                )
                if low:
                    panel(
                        "sill",
                        rim,
                        u,
                        0.1,
                        z + low - 0.07,
                        width + 0.34,
                        0.2,
                        0.14,
                        0.018,
                    )
                if p["trim"] == "classic":
                    panel(
                        "keystone", rim, u, 0.194, z + high + 0.075, 0.21, 0.052, 0.15
                    )
                    panel(
                        "moulding",
                        rim,
                        u,
                        0.098,
                        z + high + 0.185,
                        width + 0.42,
                        0.196,
                        0.07,
                    )
                    if not door:
                        for s in (-1, 1):
                            panel(
                                "corbel",
                                rim,
                                u + s * width * 0.36,
                                0.064,
                                z + low - 0.245,
                                0.13,
                                0.128,
                                0.21,
                            )
            self.index.front = face
            if not side and (self.wings or not j and (self.frontage or self.arrival)):
                continue
            if p["trim"] != "none" and not connected:
                for dz, thick, depth in [(0.062, 0.124, 0.16), (0.148, 0.048, 0.21)]:
                    if not j and entry and p["door"]:
                        width = min(step * 0.62, 2.8) + 0.32
                        for s in (-1, 1):
                            panel(
                                "course",
                                rim if dz < 0.1 else mat,
                                s * (length + width / 2) / 2,
                                depth / 2,
                                z + dz,
                                length - width / 2,
                                depth,
                                thick,
                            )
                    else:
                        panel(
                            "course",
                            rim if dz < 0.1 else mat,
                            0,
                            depth / 2,
                            z + dz,
                            2 * length,
                            depth,
                            thick,
                        )
        if side == 0 and not (self.frontage and p["levels"] == 1):
            subdesign.heraldry(self, panel, step, self.motif)
        if p["roof"] == "battlement":
            count = max(4, round(length * 1.5))
            for i in range(count):
                panel(
                    "merlon",
                    mat,
                    -length + (i + 0.5) * 2 * length / count,
                    -0.16,
                    self.pitch * p["levels"] + 0.7,
                    length / count,
                    0.32,
                    0.84,
                    0.025,
                )

    def furniture(self, j, z):
        p = self.p
        if self.frontage.get("fitout"):
            from . import street_life

            if street_life.furnish(self, j, z):
                return
        room = p["rooms"][j]
        if room == "empty":
            return
        sign = 1 if p["stairs"] == "east" else -1
        x = -sign * self.x * 0.46
        depth = min(4, self.y * 1.15)
        box = self.box
        if room == "library":
            racks = max(1, int(self.y * 1.55))
            racks = min(racks, self.repeat_limits.get(self.layer, racks))
            for q in range(racks):
                y = (q - (racks - 1) / 2) * 1.16
                self.index.item("rack")
                xx = -sign * (self.x - 0.19 - self.clearance)
                box("case", "walnut", xx - sign * 0.15, y, z + 1.04, 0.06, 1.15, 2.08)
                for s in (-1, 1):
                    box(
                        "case",
                        "walnut",
                        xx + sign * 0.03,
                        y + s * 0.55,
                        z + 1.04,
                        0.30,
                        0.05,
                        2.08,
                    )
                for k in range(6):
                    box(
                        "shelf",
                        "oak",
                        xx + sign * 0.03,
                        y,
                        z + 0.04 + k * 0.4,
                        0.30,
                        1.05,
                        0.08,
                    )
                    if k < 5:
                        for m in range(7):
                            h = 0.225 + 0.022 * ((q + k + m) % 4)
                            box(
                                "books",
                                ("wine", "pine", "honey", "navy", "clay")[
                                    (m + k + q) % 5
                                ],
                                xx + sign * 0.033,
                                y + (m - 3) * 0.142,
                                z + 0.08 + k * 0.4 + h / 2,
                                0.226,
                                0.137,
                                h,
                                0.006,
                            )
            return
        if room == "bedroom":
            self.index.item("bed")
            box("bed", "walnut", x, 0, z + 0.22, 1.46, 2.08, 0.44)
            box("linen", "linen", x, 0, z + 0.54, 1.4, 2, 0.2, 0.033)
            box("blanket", "wine", x, -0.26, z + 0.675, 1.4, 1.48, 0.07)
            box("pillow", "ivory", x, 0.74, z + 0.71, 1.02, 0.37, 0.14, 0.022)
            return
        if room == "hall":
            box("carpet", "wine", x, 0, z + 0.009, 1.4, depth, 0.018, 0.002)
            return
        self.index.item("table")
        length = depth if room == "banquet" else min(depth, 2.2)
        main_table = self.index.unit
        box("table", "oak", x, 0, z + 0.77, 0.96, length, 0.1)
        for s in (-1, 1):
            self.index.unit = main_table
            for v in (-1, 1):
                box(
                    "table",
                    "walnut",
                    x + s * 0.38,
                    v * (length / 2 - 0.12),
                    z + 0.36,
                    0.105,
                    0.105,
                    0.72,
                )
            for q in range(int(length / 0.65)):
                y = (q - (int(length / 0.65) - 1) / 2) * 0.65
                self.index.item("stool")
                cx = x + s * 0.79
                box("stool", "walnut", cx, y, z + 0.21, 0.23, 0.23, 0.42)
                box("stool", "wine", cx, y, z + 0.465, 0.4, 0.4, 0.09)
        self.index.unit = main_table
        for k in (-1, 0, 1):
            box("tableware", "brass", x, k * length * 0.32, z + 0.86, 0.21, 0.21, 0.08)

    def finish(self, j, z):
        sign = 1 if self.p["stairs"] == "east" else -1
        x, y = self.x, self.y
        top = z + self.pitch - 0.16
        box = self.box
        tools = self.fittings[j]
        a, b = x * 0.69, x * 0.54
        if "beams" in tools:
            for xx in (-a, b):
                for yy in (-0.68 * y, 0, 0.68 * y):
                    box("plinth", "stone", sign * xx, yy, z + 0.12, 0.55, 0.55, 0.24)
                    box(
                        "pier",
                        "walnut",
                        sign * xx,
                        yy,
                        (top + z - 0.16) / 2,
                        0.29,
                        0.29,
                        top - z - 0.64,
                        0.021,
                    )
                    box("capital", "brass", sign * xx, yy, top - 0.32, 0.48, 0.48, 0.16)
                box("beam", "walnut", sign * xx, 0, top - 0.12, 0.36, 2 * y, 0.24)
            for i in range(7):
                box(
                    "joist",
                    "walnut",
                    sign * (b - a) / 2,
                    (i - 3) * y * 0.30,
                    top - 0.11,
                    a + b - 0.36,
                    0.22,
                    0.22,
                )
        if "lamps" in tools:
            for yy in (-0.6 * y, 0.6 * y):
                self.index.item("pendant")
                t = top - (0.22 if "beams" in tools else 0)
                box("chain", "bronze", 0, yy, t - 0.17, 0.045, 0.045, 0.34)
                box("pendant", "brass", 0, yy, t - 0.39, 0.68, 0.68, 0.10, 0.016)
                box("opal", "opal", 0, yy, t - 0.55, 0.44, 0.44, 0.22, 0.032)
                box("finial", "bronze", 0, yy, t - 0.70, 0.53, 0.53, 0.08)
        self.index.unit = None
        if "runner" in tools:
            box("runner", "wine", 0, 0, z + 0.012, 2.20, 1.88 * y, 0.024, 0.003)
            for s in (-1, 1):
                box(
                    "border",
                    "honey",
                    s * 1.16,
                    0,
                    z + 0.012,
                    0.12,
                    1.88 * y,
                    0.024,
                    0.003,
                )
                box(
                    "border",
                    "navy",
                    s * 1.28,
                    0,
                    z + 0.012,
                    0.12,
                    1.88 * y,
                    0.024,
                    0.003,
                )
        if "desks" in tools:
            for yy in (-0.57 * y, 0, 0.57 * y):
                self.index.item("desk")
                xx = sign * x * 0.325
                box("desk", "oak", xx, yy, z + 0.8, 1.22, 1.82, 0.12)
                for s in (-1, 1):
                    for t in (-1, 1):
                        box(
                            "leg",
                            "walnut",
                            xx + s * 0.51,
                            yy + t * 0.78,
                            z + 0.37,
                            0.11,
                            0.11,
                            0.74,
                        )
                box("folio", "paper", xx, yy, z + 0.90, 0.48, 0.68, 0.08)
                box("cover", "pine", xx, yy, z + 0.955, 0.52, 0.70, 0.03)
                self.index.item("chair")
                box("seat", "walnut", xx - sign * 0.97, yy, z + 0.26, 0.48, 0.52, 0.52)
        self.index.unit = None
        if "banners" in tools:
            for yy in (-0.68 * y, 0, 0.68 * y):
                xx = sign * (b - 0.37)
                box("banner", "wine", xx, yy, top - 1.12, 0.16, 0.78, 1.28)
                box("crest", "gold", xx - sign * 0.10, yy, top - 1.04, 0.04, 0.30, 0.45)
                box("bracket", "brass", xx, yy, top - 0.36, 0.12, 0.96, 0.24)
        if "chests" in tools:
            for yy in (-0.50 * y, 0.50 * y):
                self.index.item("chest")
                xx = -sign * x * 0.435
                box("chest", "walnut", xx, yy, z + 0.34, 1.5, 0.76, 0.68)
                box("lid", "oak", xx, yy, z + 0.75, 1.53, 0.79, 0.14)
                for s in (-1, 1):
                    box(
                        "strap",
                        "bronze",
                        xx + s * 0.55,
                        yy,
                        z + 0.84,
                        0.068,
                        0.79,
                        0.04,
                        0.005,
                    )

    def interior(self):
        p = self.p
        t = self.pitch
        sign = 1 if p["stairs"] == "east" else -1
        n, run, step = stair_geometry(self.y * 2 - self.projection, t)
        stair_axis = self.projection / 2
        dx, dy = self.x, self.y
        paired = bool(
            self.landmark_facade and min(self.size[:2]) >= 30 and p["levels"] > 1
        )
        for j in range(p["levels"]):
            self.layer = "level" + str(j + 1)
            self.index.floor = self.index.group(
                self.layer, f"{j + 1}F · 第{j + 1}层", kind="level"
            )
            z = j * t
            front, back = -dy + self.projection, dy
            mass = self.landmark_massing
            if mass:
                inset, rear = mass["insetsM"][j]
                front += inset
                back -= rear
            centre = (front + back) / 2
            depth = back - front
            hole = mass and mass.get("courtM")
            strip = 1.52 + self.clearance
            if not j:
                self.box("slab", p["floor"], 0, centre, z + 0.08, dx * 2, depth, 0.16)
            elif hole:
                hx, hy = hole[0] / 2, hole[1] / 2
                span = dx - strip
                for lo, hi in ((front, -hy), (hy, back)):
                    self.box(
                        "slab",
                        p["floor"],
                        0,
                        (lo + hi) / 2,
                        z + 0.08,
                        2 * span,
                        hi - lo,
                        0.16,
                    )
                for direction in (-1, 1):
                    self.box(
                        "slab",
                        p["floor"],
                        direction * (span + hx) / 2,
                        0,
                        z + 0.08,
                        span - hx,
                        2 * hy,
                        0.16,
                    )
            else:
                self.box(
                    "slab",
                    p["floor"],
                    0 if paired else -sign * strip / 2,
                    centre,
                    z + 0.08,
                    2 * dx - strip * (2 if paired else 1),
                    depth,
                    0.16,
                )
            if hole:
                from .landmark_atrium import build

                build(self, j, *hole, escalators=mass["circulation"] == "escalators")
                if mass.get("gallery") == "Gallery-1":
                    from . import gallery

                    gallery.build(self, j)
            for side in (sign, -sign) if paired else (sign,):
                sx = side * (dx - 0.76 - self.clearance)
                if j:
                    if self.clearance:
                        self.box(
                            "slab",
                            p["floor"],
                            side * (dx - self.clearance / 2),
                            centre,
                            z + 0.08,
                            self.clearance,
                            depth,
                            0.16,
                        )
                    for s, end in ((-1, stair_axis - front), (1, back - stair_axis)):
                        self.box(
                            "landing",
                            p["floor"],
                            sx,
                            stair_axis + s * (end + run / 2) / 2,
                            z + 0.08,
                            1.52,
                            end - run / 2,
                            0.16,
                        )
                    for i in range(n + 1):
                        self.box(
                            "baluster",
                            "walnut",
                            side * (dx - 1.60 - self.clearance),
                            stair_axis + run * (i / n - 0.5),
                            z + 0.60,
                            0.055,
                            0.055,
                            0.88,
                            0.006,
                        )
                    self.box(
                        "rail",
                        "brass",
                        side * (dx - 1.60 - self.clearance),
                        stair_axis,
                        z + 1.08,
                        0.09,
                        run + 0.09,
                        0.08,
                    )
                if j + 1 < p["levels"]:
                    rise = t / n
                    for i in range(n):
                        y = stair_axis - run / 2 + (i + 0.5) * step
                        top = z + 0.16 + rise * (i + 1)
                        thickness = rise if i == 0 else rise * 1.75
                        self.box(
                            "stair",
                            p["floor"],
                            sx,
                            y,
                            top - thickness / 2,
                            1.52,
                            step,
                            thickness,
                            0.008,
                        )
                        post = sx - side * 0.68
                        self.box(
                            "post",
                            "walnut",
                            post,
                            y,
                            top + 0.42,
                            0.065,
                            0.065,
                            0.84,
                            0.008,
                        )
                        self.box(
                            "handrail",
                            "brass",
                            post,
                            y,
                            top + 0.885,
                            0.085,
                            step,
                            0.09,
                            0.01,
                        )
                        self.rays.append(
                            ["headroom", (sx, y, top + 0.004), (sx, y, top + 2.05)]
                        )
                    self.counts["flights"] += 1
            if rooms := self.subdivision.get(self.layer):
                if mass:
                    for room in rooms:
                        if "boundsM" in room:
                            landmark_section.check_room(room, self, j)
                if rooms[0].get("purpose"):
                    self.index.nodes[self.layer]["name"] = (
                        f"{j + 1}F · {rooms[0]['purpose']}"
                    )
                subdesign.furnish(self, rooms, z + 0.16)
                for room in rooms:
                    if room.get("assemblies"):
                        from . import assembly

                        for kit in room["assemblies"]:
                            assembly.build(self, room, z + 0.16, kit)
                    if "shelfStock" in room:
                        from . import shelf_stock

                        require(
                            all(
                                s["version"] != shelf_stock.GROUP
                                or "portableKit" in room
                                for s in room["shelfStock"].values()
                            ),
                            "组合货架缺少复用样件",
                        )
                    if "portableKit" in room:
                        from . import portable

                        portable.build(self, room)
                if not j and self.arrival:
                    arrival.furnish(self, rooms)
                continue
            self.index.start_room(
                dict(
                    id=self.layer + "/open",
                    name={
                        "library": "图书室",
                        "hall": "大厅",
                        "bedroom": "卧室",
                        "banquet": "宴会厅",
                        "council": "议事厅",
                        "empty": "空房",
                    }[p["rooms"][j]],
                )
            )
            self.furniture(j, z + 0.16)
            self.index.unit = None
            self.finish(j, z + 0.16)
        self.counts["levels"] = len(p["rooms"])
        self.going = step

    def make(self):
        p = self.p
        if self.sheltered:
            require(
                (self.infill or p["levels"] == 1) and p["rooms"],
                "保留柱架下仅支持单层室内",
            )
            self.interior()
            self.index.seal(self)
            components.apply_overrides(self)
            return self
        if self.wings:
            public_wings.start_bar(self)
        if self.landmark_facade and self.landmark_facade != "retained":
            from . import landmark_skin

            landmark_skin.decorate(self, self.landmark_facade)
        else:
            for s in range(4):
                self.facade(s)
        z = self.pitch * p["levels"]
        self.layer = "roof"
        active_mass = self.landmark_massing
        if active_mass and "roofSource" in active_mass:
            self.landmark_massing = active_mass["roofSource"]
        crowned = (
            self.landmark_facade
            and self.landmark_facade != "retained"
            and landmark_skin.crown(self, z)
        )
        self.landmark_massing = active_mass
        if public_roofs.active(self.public_profile, p):
            public_roofs.build(self, z)
        else:
            self.standard_roof(z, crowned)
        if self.wings:
            public_wings.build(self)
        if p["rooms"]:
            self.interior()
        self.index.seal(self)
        components.apply_overrides(self)
        return self

    def standard_roof(self, z, crowned):
        p = self.p
        w, d, h = self.size
        if p["roof"] == "monitor":
            roofline.monitor(self, z)
        elif not crowned:
            self.box("cornice", p["accent"], 0, 0, z + 0.06, w - 0.18, d - 0.18, 0.12)
            cap_color = (
                p["roofColor"] if p["roof"] in ("flat", "parapet") else p["accent"]
            )
            self.box("cornice", cap_color, 0, 0, z + 0.20, w, d, 0.16, 0.02)
        if p["roof"] == "parapet" and not crowned:
            roofline.parapet(self, z)
            if self.public_profile:
                public_facade.roof(self, self.public_profile["role"], z)
        elif p["roof"] in ("gable", "crossGable"):
            self.box(
                p["roof"],
                p["roofColor"],
                0,
                0,
                z + 0.77,
                w - 0.04,
                d - 0.04,
                0.98,
                0.012,
                0.035,
            )
            rw, rd = (
                (0.045 * (w - 0.04), d - 0.04)
                if p["roof"] == "gable"
                else (w - 0.04, 0.045 * (d - 0.04))
            )
            self.box("ridge", p["accent"], 0, 0, z + 1.31, rw, rd, 0.1)
        elif p["roof"] in ("hip", "lowHip"):
            self.box(
                "hip",
                p["roofColor"],
                0,
                0,
                (z + 0.28 + h) / 2,
                w - 0.1,
                d - 0.1,
                h - z - 0.28,
                0.025,
                0.16,
            )


def realize(c, builder, active):
    """Validate the result, including internal overlap before combining material slots."""
    require(builder is not None, "建筑工具需要在配置中检测 Blender")
    result = builder.architecture(c, active)
    require(
        len(result["instances"]) == len(c.cells) and result["probes"] == len(c.rays),
        "Blender 构件或复核射线不完整",
    )
    proto = {}
    for i, v, f in result["prototypes"]:
        m = Mesh()
        # BMesh can enumerate identical oriented triangles in different orders.
        # Stabilize the prototype before packing, hashing and binding components.
        m.add("template", np.array(v), sorted(f, key=tuple))
        proto[i] = m.blocks["template"][0]
    full = Mesh()
    boxes = {}
    layer_records = {}
    for i, (idx, cell) in enumerate(zip(result["instances"], c.cells)):
        layer, tool, col, x, y, z, *_ = cell
        v, f, n = proto[idx]
        xyz = np.round(v + [x, y, z], 6)
        # Rounding a centre and a height separately can put a jamb half a
        # micrometre below its floor. Restore the declared contact planes.
        for axis, extent in enumerate(c.size):
            low = 0 if axis == 2 else -extent / 2
            high = low + extent
            for plane in (low, high):
                values = xyz[:, axis]
                values[np.abs(values - plane) <= 3e-6] = plane
        boxes[i] = (xyz.min(0), xyz.max(0))
        full.blocks[layer + "/" + col].append((xyz, f, n))
        layer_records.setdefault(layer, []).append(
            [tool, col, digest(xyz.tobytes() + f.tobytes())]
        )
    conflicts = []
    for i, j in candidate_pairs(boxes):
        a, b = boxes[i], boxes[j]
        if min(np.minimum(a[1], b[1]) - np.maximum(a[0], b[0])) > 3e-6:
            conflicts.append([c.cells[i][1], c.cells[j][1], c.cells[i][3:6]])
    require(not conflicts, "建筑实体穿插 " + str(conflicts[:2]))
    require(not result["hits"], "开洞或楼梯净空遮挡 " + str(result["hits"][:2]))
    # Assign material slots before serialising the geometry. The intermediate
    # buffers are not publishable assets and can be large on a public floor.
    mesh, labels = full.buffers()
    slots = list(dict.fromkeys(k.split("/")[1] for k in labels))
    for part in mesh["parts"]:
        part["slot"] = slots.index(part["name"].split("/")[1])
    xyz = validate_mesh(mesh, len(slots))
    solids(mesh, xyz)
    size = np.ptp(xyz, axis=0)
    require(
        (
            np.all(xyz.min(axis=0) >= [-c.size[0] / 2, -c.size[1] / 2, 0])
            and np.all(xyz.max(axis=0) <= [c.size[0] / 2, c.size[1] / 2, c.size[2]])
            if c.sheltered
            else np.allclose(size, c.size, rtol=0, atol=0.00001)
        )
        and abs(xyz[:, 2].min()) < 0.00001,
        "建筑外廓或支撑高程错误",
    )
    if c.counts["flights"]:
        require(c.going >= 0.20, "楼梯踏面不足 0.20 m，请增加进深或调整层数")
    report = dict(
        version=VERSION,
        blender=result["version"],
        counts=dict(c.counts),
        cells=len(boxes),
        triangles=len(mesh["indices"]) // 3,
        probes=result["probes"],
        rooms={
            k: dict(
                minM=np.min([boxes[i][0] for i in indices], axis=0).tolist(),
                maxM=np.max([boxes[i][1] for i in indices], axis=0).tolist(),
                tools=sorted({c.cells[i][1] for i in indices}),
            )
            for k, indices in c.room_parts.items()
            if indices
        },
        blocked=0,
        overlaps=0,
        pitchM=round(c.pitch, 6),
        tools=sorted(c.tools),
        layers={k: digest(canonical(v)) for k, v in layer_records.items()},
    )
    if c.landmark_massing:
        report["section"] = dict(
            c.landmark_massing,
            plateM2=landmark_section.areas(c.size, c.landmark_massing),
        )
    if c.stock_used:
        report["stockUnits"] = dict(c.stock_used)
    if c.wings:
        report["wings"] = public_wings.measure(c)
    if c.arrival:
        report["arrival"] = arrival.evidence(c)
    if c.frontage:
        report["streetFront"] = frontage.measure(c)
    if levels := interiors.audit(c):
        report["interiorLevels"] = levels
    from .geometry import Asset

    return (
        Asset(mesh, "compose.architecture", dict(size=c.size, version=VERSION)),
        slots,
        report,
    )


def split_layers(mesh):
    # Packed groups own disjoint contiguous vertex ranges. Rebase only offsets.
    from collections import defaultdict

    result = defaultdict(list)
    for group in mesh["parts"]:
        i = group["first"]
        indices = mesh["indices"][i : i + group["count"]]
        start, end = min(indices), max(indices) + 1
        name = group["name"]
        result[name.split("/")[0]].append(
            (
                name,
                mesh["positions"][3 * start : 3 * end],
                mesh["normals"][3 * start : 3 * end],
                [j - start for j in indices],
            )
        )
    return result


def preserve(old, new, slots, locked):
    from .geometry import Asset

    saved = split_layers(old.mesh)
    current = split_layers(new.mesh)
    require(set(locked) <= saved.keys() & current.keys(), "缺少锁定楼层")
    mesh = dict(positions=[], normals=[], indices=[], parts=[])
    for layer, parts in current.items():
        for tag, verts, norms, indices in saved[layer] if layer in locked else parts:
            color = tag.split("/")[1]
            require(color in slots, "锁定材质未保留")
            mesh["parts"].append(
                dict(
                    first=len(mesh["indices"]),
                    count=len(indices),
                    slot=slots.index(color),
                    name=tag,
                )
            )
            base = len(mesh["positions"]) // 3
            mesh["positions"].extend(verts)
            mesh["normals"].extend(norms)
            mesh["indices"].extend(base + j for j in indices)
    merged = split_layers(mesh)
    require(all(merged[k] == saved[k] for k in locked), "锁定分区网格发生变化")
    return Asset(mesh, new.tool, new.parameters)


def check_envelope_echo(reply, size):
    """Accept a read-only measurement echoed by E, never a resize."""
    for key in ("size", "sizeM"):
        if key in reply:
            echoed = reply.pop(key)
            require(
                vector(echoed, 3, 0.001, 1_000_000) and echoed == size,
                "不可改变已测外廓，返回建筑配方时省略 size 和 sizeM",
            )


def design(
    flow,
    text,
    item,
    task,
    propose,
    prior=None,
    requested=None,
    original=None,
    owner=None,
    room_edit=None,
    facade_edit=None,
    replan=None,
    elevation_edit=None,
    programme=None,
    guidance=None,
    floor_options=None,
    review_allowed=False,
):
    run = flow.run
    size = item["size"]
    infill = item.get("infill", False) or bool((prior or {}).get("infill"))
    sheltered = item.get("sheltered", False) or bool((prior or {}).get("sheltered"))
    ports = item.get("skyPorts", (prior or {}).get("skyPorts", {}))
    whole_interior = item.get("requireInterior") and interiors.can_partition(
        size, 1, infill=infill
    )
    landmark = item.get("landmark") or (prior or {}).get("landmark")
    min_pitch = (
        hall_pitch(item, text)
        if whole_interior
        and not (
            prior
            or requested
            or landmark
            or ports
            or infill
            or getattr(run, "approved_changes", None)
        )
        else 2.8
    )
    skin = (prior or {}).get("landmarkFacade")
    if landmark and not prior:
        skin = "retained" if item.get("retainedExterior") else landmark["facade"]

    def build(reply, *, basic=False):
        receipts = []
        require(isinstance(reply, dict), "建筑提案须为对象")
        p = dict(reply)
        wing_uses = p.pop("wingUses", None) if item.get("wingBrief") else None
        if landmark and not prior and not basic:
            plan_form = p.pop("massing", None)
        if guidance:
            p.update(guidance["sharedMaterials"])
        if item.get("requireInterior"):
            check_envelope_echo(p, size)
        if landmark and not prior and not basic and not ports:
            levels = landmark["levels"]
            if p.get("levels") != levels:
                p.update(
                    levels=levels, rooms=["hall"] * levels if whole_interior else []
                )
                p.pop("fittings", None)
                p.pop("strategy", None)
            if (
                isinstance(p.get("roof"), str)
                and capacity(size)["maxLevels"].get(p["roof"], 0) < levels
            ):
                p["roof"] = "flat"
            if not re.search(
                r"开间|窗数|扇窗|窗格|(?:\d+|[一二三四五六七八九十]+)\s*(?:扇|个)窗|bays?",
                text,
                re.I,
            ):
                if type(p.get("bays")) is int:
                    p["bays"] = max(p["bays"], min(9, 2 * int(size[0] / 19) + 1))
                if type(p.get("sides")) is int:
                    p["sides"] = max(p["sides"], min(8, ceil(size[1] / 10)))
        if ports and not prior:
            p.update(roof=item["skyRoof"], levels=item["districtLevels"])
            if type(p.get("sides")) is int:
                p["sides"] = min(p["sides"], int((size[1] - 1.16) / 2.25))
        if ports and prior:
            require(
                all(p.get(k) == prior["plan"][k] for k in ("roof", "levels"))
                and p.get("rooms")
                and (size[1] - 1.16) / max(1, p["sides"]) >= 2.25,
                "修改会破坏步廊端口，请保留层高、楼板与侧墙开间",
            )
        if item.get("districtLevels"):
            require(
                p.get("levels") == item["districtLevels"],
                "须按已确认的独立楼层数 districtLevels 建造",
            )
        fittings = p.pop("fittings", [])
        raw = p.pop("strategy", None)
        equipment = (
            item.get("streetEquipment")
            and not prior
            and not basic
            and p.get("levels") == 1
        )
        if (item.get("landmarkExterior") or item.get("siteExterior")) and not prior:
            p.update(rooms=[])
            fittings = []
            if isinstance(raw, dict):
                raw = dict(raw, delegate=[])
        if equipment:
            require(
                p.get("windows") and p.get("door") and p.get("bays", 0) >= 3,
                "沿街设备间须有门窗并至少使用三个正面开间",
            )
            p["rooms"] = ["hall"]
            fittings = [[]]
            raw = dict(
                raw or {"importance": "standard", "facade": "plain"}, delegate=[]
            )
        fallback = dict(importance="standard", facade="plain", delegate=[])
        if requested is not None:
            require(p == requested, "修改超出 A 确认的字段，严格使用 approved")
        if (
            whole_interior
            and not basic
            and type(p.get("levels")) is int
            and 1 <= p["levels"] <= 16
        ):
            p.update(rooms=["hall"] * p["levels"], door=True)
        if (
            landmark
            and not (prior or basic or ports or sheltered or skin == "retained")
            and min(size[:2]) >= 20
        ):
            if not re.search(
                r"坡顶|斜屋|山墙|尖顶|歇山|抬高屋脊|城垛|gable|hip roof", text, re.I
            ):
                if p.get("roof") not in ("flat", "parapet"):
                    p["roof"] = (
                        "parapet"
                        if capacity(size)["maxLevels"]["parapet"] >= p["levels"]
                        else "flat"
                    )
            if not re.search(r"无窗|不开窗|不设窗|封闭外墙|无门", text):
                p.update(windows=True, door=True)
        if infill and not prior:
            # The retained walls, entrance and ceiling already exist. Only the
            # floor finish, stair side and interior programme affect construction.
            p.update(
                levels=item["infillLevels"],
                roof="flat",
                door=True,
                windows=False,
                trim="none",
                bays=1,
                sides=1,
                rooms=["hall"] * item["infillLevels"],
            )
            raw = fallback
        wings = (prior or {}).get("publicWings")
        if item.get("wingBrief") and not prior and type(p.get("bays")) is int:
            p.update(bays=max(5, p["bays"]), door=True, windows=True)
        pitch = validate(p, size, infill=infill)
        public_profile = (prior or {}).get("publicFacade")
        if not (
            prior
            or landmark
            or ports
            or sheltered
            or infill
            or item.get("retainedExterior")
            or item.get("streetBrief")
        ):
            shared = (guidance or {}).get("sharedMaterials", {})
            public_profile = public_facade.select(item, text, p, shared)
            if public_profile and not requested:
                p["roofColor"] = public_facade.roof_color(
                    public_profile, item, text, p, shared
                )
                public_roofs.reserve(public_profile, item, text, p, size, min_pitch)
        pitch = public_roofs.pitch(public_profile, p, size, pitch)
        if (
            item.get("wingBrief")
            and not prior
            and whole_interior
            and not (landmark or ports or sheltered or infill)
        ):
            wings = public_wings.design(
                item["wingBrief"], wing_uses, p, size, public_profile
            )
            run.log("public_wings", object=item["id"], **wings)
        require(
            pitch >= min_pitch,
            f"主活动厅层高仅 {pitch:.2f} 米，至少需 {min_pitch} 米。按 capacity.maxLevels 减少层数或改用低屋面，辅助用房与主厅同层分区。",
        )
        if floor_options is not None and not prior and not basic and p["rooms"]:
            # Keep the last dimensionally valid envelope, before room planning.
            # Compile the alternative only if normal repair has failed.
            candidate = dict(
                p,
                rooms=["hall"] + ["bedroom"] * (p["levels"] - 1),
                fittings=[[] for _ in range(p["levels"])],
                strategy=fallback,
            )
            floor_options["open"] = lambda: build(candidate, basic=True)
        street = (prior or {}).get("streetFront", {})
        if not (p["windows"] and p["door"] and p["bays"] >= 3):
            street = {}
        mass = (prior or {}).get("landmarkMassing")
        if mass:
            require(
                len(mass["insetsM"]) == p["levels"], "保留已建退台时不能单独改动层数"
            )
        if landmark and not (
            prior or basic or ports or sheltered or skin == "retained"
        ):
            from .landmark_skin import daylight_plan

            section = dict(landmark.get("section", {}))
            if plan_form in landmark_section.STRATEGIES:
                section.setdefault("massing", plan_form)
            mass = landmark_section.design(
                dict(landmark, section=section),
                size,
                p,
                pitch,
                daylight_plan(landmark, p["levels"]),
                interior=bool(p["rooms"]),
            )
            if mass:
                run.log(
                    "landmark_section",
                    task=task.id,
                    **mass,
                    areaM2=landmark_section.areas(size, mass),
                )
            if p["rooms"] and section.get("circulation", "gallery") != (mass or {}).get(
                "circulation", "gallery"
            ):
                run.warnings.append(
                    item["name"]
                    + " · 中庭或扶梯净空不足，保留两侧楼梯，实际剖面见建造记录。"
                )
        pitch = landmark_section.clear_pitch(pitch, p["levels"], mass)
        program = programme
        if program and prior and landmark:
            mass = landmark_section.revised(landmark, prior, p, pitch, text)
        if (
            not prior
            and not basic
            and not equipment
            and p["rooms"]
            and (
                whole_interior
                or interiors.requested(
                    text + " " + str(item.get("detail", "")), p, size
                )
            )
        ):
            if (
                getattr(run.model, "frontage_design", False)
                and not item.get("siteOverview")
                and not landmark
                and not (sheltered or item.get("retainedExterior"))
                and p["windows"]
                and p["door"]
                and p["bays"] >= 3
                and task.depth < 6
                and len(run.tasks) < 95
            ):
                street = frontage.design(
                    run,
                    propose,
                    task,
                    owner or item["id"],
                    text,
                    item,
                    p,
                    pitch,
                    on_decision=receipts.append,
                )
            program = interiors.programme(
                run,
                propose,
                task,
                text,
                dict(item, publicWings=wings) if wings else item,
                p,
                pitch,
                street_front=street,
            )
            p["rooms"] = [v["theme"] for v in program["floors"]]
        if item.get("requireInterior"):
            require(p["rooms"], "改造方案必须提供逐层内部")
        if prior:
            old = prior.get("strategy", fallback)
            if prior["plan"]["rooms"] or not p["rooms"]:
                raw = dict(
                    old, delegate=[i for i in old["delegate"] if i <= len(p["rooms"])]
                )
            else:
                raw = dict(old, delegate=(raw or fallback).get("delegate", []))
            if facade_edit:
                raw["facade"] = facade_edit
            if elevation_edit:
                raw["elevation"] = elevation_edit
            if replan:
                raw["delegate"] = sorted(set(raw["delegate"] + [replan]))
        if program:
            raw = dict(raw or fallback, delegate=list(range(1, p["levels"] + 1)))
        if mass and not prior and isinstance(raw, dict):
            # A planar emblem cannot replace a stepped south wall.
            raw = dict(raw, facade="plain", elevation="fins")
        if wings and not prior and isinstance(raw, dict):
            raw = dict(raw, facade="plain", elevation="plain", importance="standard")
        if (
            ports
            and not prior
            and isinstance(raw, dict)
            and raw.get("importance") == "landmark"
            and raw.get("facade") == "plain"
            and raw.get("elevation", "plain") == "plain"
        ):
            raw = dict(raw, elevation="fins")
            run.log(
                "port_facade",
                building=item["id"],
                change="保留地标重要性，以竖向遮阳肋补足素面立面",
            )
        decision = subdesign.strategy(
            fallback if raw is None else raw,
            p,
            size,
            measured=bool(program) or infill,
            infill=infill,
        )
        if program:
            fittings = [[] for _ in p["rooms"]]
        elif p["rooms"] and size[0] >= 16 and size[1] >= 12 and pitch >= 3.2:
            require(
                isinstance(fittings, list) and len(fittings) == len(p["rooms"]),
                "fittings 必须每层一组",
            )
            for i, group in enumerate(fittings):
                require(
                    isinstance(group, list)
                    and all(
                        t in ("beams", "lamps", "runner", "desks", "banners", "chests")
                        for t in group
                    ),
                    "陈设工具未登记",
                )
                if (
                    prior
                    and i < len(prior["plan"]["rooms"])
                    and p["rooms"][i] == prior["plan"]["rooms"][i]
                ):
                    fittings[i] = prior.get("fittings", [[] for _ in p["rooms"]])[i]
                else:
                    require(
                        not (
                            "chests" in group
                            and p["rooms"][i] in ("banquet", "council")
                        ),
                        "长桌旁不能布置储物箱",
                    )
                    require("banners" not in group or "beams" in group, "挂旗需要梁柱")
        else:
            fittings = [[] for _ in p["rooms"]]
        first_floor = (
            not prior
            and program
            and "study" in program
            and p["door"]
            and item["count"] == 1
            and not (
                ports
                or (street and street.get("fitout"))
                or sheltered
                or item.get("retainedExterior")
            )
            and not getattr(run, "edit_target", None)
        )
        journey_error = None
        journey_enabled = first_floor and getattr(run.model, "journey_review", False)
        if journey_enabled:
            from . import journey

            try:
                journey.reserve(run, task, text, program["study"], program["regionM"])
            except Invalid as exc:
                run.check()
                if str(exc).startswith(("拒绝", "动作未获授权", "鉴权", "访问被拒")):
                    raise
                journey_error = str(exc)[:150]
                run.warnings.append(
                    item["name"] + " · 首层空间关系提取未完成 · " + str(exc)[:150]
                )
        if program and mass:
            program["study"]["section"] = mass
        floors = (
            interiors.layout(
                run, propose, task, owner or item["id"], text, item, p, program
            )
            if program
            else subdesign.layout(
                run,
                propose,
                task,
                owner or item["id"],
                text,
                item,
                p,
                decision["delegate"],
                prior,
                pitch,
                replan,
            )
        )
        if wings:
            public_wings.allocate(
                floors, wings, size, p, (program or {}).get("study", {}), text
            )
        if infill and replan and program:
            from .retrofit import merge_study

            key = f"level{replan}"
            require(set(floors) == {key}, "单层改造超出选定楼层")
            windows = [
                [w["side"], *w["centerM"][:2], w["sizeM"][0]]
                for w in prior["retained"]["infill"].get("windowsM", ())
                if w["level"] == replan
            ]
            if windows:
                from .daylight import clear_shelves

                for room in floors[key]:
                    if not room.get("spatialPlan"):
                        continue
                    if ledger := room.get("stations"):
                        ledger["poses"] = clear_shelves(room, ledger["poses"], windows)
                    else:
                        room["spatialPlan"]["windowsM"] = windows
            floors = {**prior["subdivision"], **floors}
            program["study"] = merge_study(
                prior.get("interiorStudy", {}), program.get("study", {}), replan
            )
        if item.get("districtRooms"):
            interiors.distinct_rooms(
                [room for group in floors.values() for room in group],
                item["districtRooms"],
            )
        changed_level = "level" + str(replan) if replan else None
        if room_edit:
            changed_level = room_edit["id"].split("/")[0]

            def revise(r):
                if r["id"] != room_edit["id"]:
                    return r
                result = {**r, **room_edit}
                if r["fixture"] != result["fixture"]:
                    require(
                        "entrySlots" not in r, "入口保留通道，改动请选中入口的具体家具"
                    )
                    result.pop("suite", None)
                    result.pop("arrangement", None)
                    for k in (
                        "placement",
                        "assemblies",
                        "shelfStock",
                        "exchangeSite",
                        "portableKit",
                        "technology",
                        "quantities",
                        "anchors",
                        "lineSlots",
                        "stations",
                        "workroom",
                        "singleRow",
                        "shortTop",
                        "compactBench",
                        "serviceSlots",
                        "relations",
                        "capacity",
                    ):
                        result.pop(k, None)
                return result

            floors = {
                **floors,
                changed_level: [revise(r) for r in floors[changed_level]],
            }
        # Repartitioning retires the old paths on that floor. Keep edits on
        # unchanged floors and the envelope instead of rebinding by ordinal.
        retained = dict(prior.get("overrides", {})) if prior else {}
        if prior:
            old_floors = prior.get("subdivision", {})
            reset = {k for k, v in old_floors.items() if v != floors.get(k)}
            if room_edit:
                reset.discard(changed_level)
                reset.add(room_edit["id"])
            if replan:
                reset.add(changed_level)
            if program and not replan:
                reset.update(floors)
            retained = {
                k: v
                for k, v in retained.items()
                if not any(components.within(k, root) for root in reset)
            }
        entry_design = (prior or {}).get("arrival", {})
        if (
            not prior
            and not wings
            and program
            and not street
            and not ports
            and not sheltered
            and not item.get("retainedExterior")
            and task.depth < 6
            and len(run.tasks) < 95
            and getattr(run.model, "arrival_design", False)
            and not landmark
            and (p["levels"] > 1 or decision["facade"] == "plain")
        ):
            entry_design = arrival.design(
                run,
                propose,
                task,
                owner or item["id"],
                text,
                item,
                p,
                program.get("study", {}),
                floors,
                pitch,
            )
        if entry_design and prior and (replan == 1 or program):
            current = arrival.survey(size, p, floors.get("level1", []))
            entry_design = dict(entry_design)
            entry_design.pop("route", None)
            if current != entry_design.get("pockets"):
                entry_design = dict(entry_design, stations=[], pockets=current)
                run.warnings.append(
                    item["name"] + " · 入口余量已改变，撤下原等候区独立家具"
                )
        initial = (
            prior.get("clearanceM", 0)
            if prior
            else (
                0.3
                if wings and p["levels"] > 1
                else 0.05
                if skin and p["levels"] > 1 and p["rooms"]
                else 0
            )
        )
        old_rooms = prior["plan"]["rooms"] if prior else []
        limits = {}
        adjustable = set()
        for j, theme in enumerate(p["rooms"], 1):
            key = f"level{j}"
            if (
                (not program or replan)
                and j <= len(old_rooms)
                and old_rooms[j - 1] == theme
                and j != replan
            ):
                if key in prior.get("repeatLimits", {}):
                    limits[key] = prior["repeatLimits"][key]
                continue
            if any(components.within(path, key) for path in retained):
                continue
            if (
                program
                or (theme == "library" and key not in floors)
                or any(
                    room["fixture"] in ("archive", "desk")
                    for room in floors.get(key, [])
                )
            ):
                adjustable.add(key)

        daylight = (prior or {}).get("landmarkDaylight")
        if landmark and skin and skin != "retained" and not prior:
            from .landmark_skin import daylight_plan

            daylight = daylight_plan(landmark, p["levels"])
        elif daylight and len(daylight) != p["levels"]:
            daylight = (daylight + ["normal"] * p["levels"])[: p["levels"]]

        stock = (prior or {}).get("fixtureStock", {})
        if (
            landmark
            and program
            and floors
            and (not prior or not prior["plan"]["rooms"])
        ):
            from .assetlib_landmark import select_stock

            stock = select_stock(flow, task, floors, text, pitch, program["study"])

        def compile_floor(layout, gap=0, caps=None):
            if infill and item.get("daylight", {}).get("facades"):
                for rooms in layout.values():
                    for room in rooms:
                        room["perimeter"] = "Daylight-1"
                        if (
                            not prior
                            or replan
                            and room["id"].startswith(f"level{replan}/")
                        ):
                            if not re.search(
                                r"(?:不要|无需|不加|不做|取消).{0,5}(?:装饰|软装|装修)|毛坯|留空|no decor",
                                text,
                                re.I,
                            ):
                                room["finishVersion"] = "RoomFinish-2"
                                if re.search(r"地毯|rug|carpet", text, re.I):
                                    room["omitAutoRug"] = True
            result = Construction(
                p,
                size,
                gap,
                fittings,
                layout,
                decision["facade"],
                retained,
                decision.get("elevation", "plain"),
                dict(caps or {}),
                sheltered=sheltered,
                infill=infill,
                street_front=street,
                sky_ports=ports,
                entry_design=entry_design,
                landmark_facade=skin,
                landmark_daylight=daylight,
                landmark_massing=mass,
                fixture_stock=stock,
                public_profile=public_profile,
                wings=wings,
            ).make()
            return components.apply_omissions(
                result, (prior or {}).get("libraryOmissions", [])
            )

        selected = None
        layout_audit = None
        content = None
        content_audit = {}
        if (
            first_floor
            and p["levels"] == 1
            and not item.get("siteOverview")
            and not getattr(run, "approved_changes", None)
            and getattr(run.model, "layout_trials", False)
        ):
            from . import layout_followup, layout_trials

            layout_audit = {}
            if getattr(run.model, "content_trials", False) and getattr(
                run.model, "vision", False
            ):
                from . import content_trials

                content = content_trials.rehearse(
                    flow,
                    task,
                    text,
                    item.get("detail", ""),
                    floors,
                    compile_floor,
                    content_audit,
                )
                if content:
                    floors = content["built"][0].subdivision
                if "handoff" in content_audit:
                    layout_audit["content"] = content_audit["handoff"]
            selected = layout_trials.rehearse(
                run,
                task,
                text,
                item.get("detail", ""),
                floors,
                compile_floor,
                layout_audit,
            )

        def construct(gap):
            def compile_rooms(caps):
                return compile_floor(floors, gap, caps)

            while True:
                run.check()
                run.stage = f"E · {item['name']} · 核算整栋构件"
                try:
                    result = compile_rooms(limits)
                    if program and not replan:
                        result = interiors.redistribute(
                            compile_rooms,
                            result,
                            floors,
                            limits,
                            run,
                            CellBudgetExceeded,
                        )
                    counts = Counter(v[0] for v in result.cells)
                    run.log(
                        "building_budget",
                        task=task.id,
                        object=item["id"],
                        cells=len(result.cells),
                        capacity=result.cell_limit,
                        layers=dict(counts),
                        repeatLimits=dict(limits),
                    )
                    return result
                except CellBudgetExceeded as exc:
                    # Keep every room and its first functional furnishing. Only
                    # reduce automatic repetitions on newly designed floors.
                    current = min((limits.get(k, 17) for k in adjustable), default=1)
                    if current > 1 and exc.layer.startswith("level"):
                        cap = next(
                            n for n in (16, 9, 7, 6, 5, 4, 3, 2, 1) if n < current
                        )
                        limits.update(dict.fromkeys(sorted(adjustable), cap))
                        run.log(
                            "geometry_repair",
                            task=task.id,
                            object=item["id"],
                            diagnostic=str(exc),
                            levels=sorted(adjustable),
                            change=f"保留楼层、房间和立面，每间自动重复陈设最多 {cap} 组",
                        )
                        continue
                    if prior:
                        raise
                    # Retain storeys, envelope and signature treatment. Reduce the
                    # repeated fenestration first, never alter an existing instance.
                    if p["sides"] > 2 and p["sides"] >= p["bays"] - 1:
                        p["sides"] -= 1
                    elif p["bays"] > 3:
                        p["bays"] -= 2
                    elif p["trim"] == "classic":
                        p["trim"] = "simple"
                    elif p["sides"] > 1:
                        p["sides"] -= 1
                    else:
                        raise
                    run.log(
                        "geometry_repair",
                        task=task.id,
                        object=item["id"],
                        diagnostic=str(exc),
                        change=f"保留层数和外廓，调整重复开间 {p['bays']} × {p['sides']}，线脚 {p['trim']}",
                    )

        if selected:
            original_floors = floors
            floors, selection = selected
        for gap in ([initial] if selected else []) + list(
            dict.fromkeys([initial, 0.30])
        ):
            run.check()
            try:
                c = construct(gap)
                if selected:
                    require(
                        digest(canonical(c.cells)) == selection["cellsHash"],
                        "试案与正式构件不一致",
                    )
                run.stage = (
                    f"E · {item['name']} · Blender 建模与校验（{len(c.cells)} 个实体）"
                )
                if content and not selected:
                    require(c.cells == content["built"][0].cells, "保留稿构件发生改变")
                    asset, slots, evidence = content["built"][1:]
                else:
                    asset, slots, evidence = realize(c, flow.builder, run.active)
                if content and selected:
                    content_trials.protect(
                        run, task, content, (c, asset, slots, evidence)
                    )
                if selected:
                    measured_layout = layout_trials.verify(
                        run, task, selection, c, asset
                    )
                if program:
                    measurements = evidence.get("interiorLevels", {})
                    require(
                        len(measurements) == p["levels"]
                        and all(
                            v["unique"] and v["groups"] for v in measurements.values()
                        ),
                        "楼层实测布局重复或家具缺失，请重新分配房间比例和主家具",
                    )
                if program and review_allowed and getattr(run, "frame", None):
                    run.frame.prototype(owner, asset, slots, item["name"])
                break
            except Invalid as exc:
                if selected:
                    run.check()
                    floors, selected = original_floors, None
                    run.log(
                        "layout_trial",
                        version=layout_trials.VERSION,
                        task=task.id,
                        stage="rollback",
                        reason=str(exc)[:240],
                    )
                    continue
                if gap or "开洞或楼梯净空遮挡" not in str(exc) or not p["rooms"]:
                    raise
                run.log(
                    "geometry_repair",
                    task=task.id,
                    object=item["id"],
                    diagnostic=str(exc)[:300],
                    change="梯井、书柜向内退 0.30 m，重新生成并复测",
                )
        if selected:
            checked = (c, asset, slots, evidence)

            def realize_followup(draft):
                result = realize(draft, flow.builder, run.active)
                if content:
                    content_trials.protect(run, task, content, (draft, *result))
                return result

            checkpoint = layout_followup.checkpoint(
                run, task, checked, selection, measured_layout
            )
            checked, selection, checkpoint = layout_followup.follow(
                run,
                task,
                text,
                item.get("detail", ""),
                checked,
                selection,
                checkpoint,
                layout_audit,
                lambda branch: compile_floor(branch, gap, limits),
                realize_followup,
            )
            c, asset, slots, evidence = checked
            floors, entry_design = c.subdivision, c.arrival
        if (
            not prior
            and not basic
            and not retained
            and not ports
            and not sheltered
            and p["levels"] > 1
            and program
            and floors
            and item["count"] == 1
            and not getattr(run, "edit_target", None)
            and not run.approved_changes
            and not item.get("siteOverview")
            and getattr(run.model, "layout_trials", False)
            and getattr(run.model, "vision", False)
        ):
            from . import storey_studio
            from .assetlib_primary import checked

            try:
                draft = storey_studio.improve(
                    run,
                    task,
                    owner or item["id"],
                    text,
                    c,
                    lambda branch: compile_floor(branch, gap, limits),
                )
                if draft is not c:
                    realized = realize(draft, flow.builder, run.active)
                    require(realized[2]["triangles"] <= 2400000, "整栋实建超预算")
                    c, asset, slots, evidence = draft, *realized
                    floors, entry_design = c.subdivision, c.arrival
                run.log(
                    "storey_realized",
                    assetHash=asset.id,
                    cellsHash=digest(canonical(c.cells)),
                    version=storey_studio.VERSION,
                )
            except (Invalid, OSError, CellBudgetExceeded) as exc:
                run.log("storey_rollback", reason=checked(run)(exc))
        review = light = walk = None
        if (
            not prior
            and program
            and floors.get("level1")
            and p["door"]
            and not (
                ports
                or (street and street.get("fitout"))
                or sheltered
                or retained
                or item.get("retainedExterior")
            )
            and item["count"] == 1
            and not getattr(run, "edit_target", None)
            and not item.get("siteOverview")
            and getattr(run.model, "floor_review", False)
        ):
            from . import art_review, design_review, floor_review

            try:
                question = content_audit.get("handoff")
                study = dict(program.get("study", {}))
                if question:
                    study["supportQuestion"] = question
                if layout_audit and "handoff" in layout_audit:
                    study["layoutQuestion"] = layout_audit["handoff"]
                review_input = (c, asset, slots, evidence)
                protected = set(checkpoint["groups"] if selected else ())
                if "supportQuestion" in study:
                    protected.add(study["supportQuestion"]["group"])
                if content:
                    protected.add(content["proof"]["support"].rpartition("/")[0])
                    protected.update(content["kit"]["sourcePaths"])
                if (
                    review_allowed
                    and first_floor
                    and not selected
                    and not content
                    and not question
                    and not basic
                    and p["levels"] == 1
                    and not study.get("layoutQuestion")
                    and layout_audit is not None
                    and "room" not in layout_audit
                ):

                    def build_walk(branch):
                        revised = compile_floor(branch, gap, limits)
                        return revised, *realize(revised, flow.builder, run.active)

                    review_input, walk = design_review.circulation(
                        run,
                        task,
                        owner or item["id"],
                        text,
                        review_input,
                        program["study"],
                        build_walk,
                    )
                    if walk and walk["proof"].get("walkingVerified"):
                        protected.update(walk["protected"])
                        walk_checkpoint = review_input
                        c, asset, slots, evidence = walk_checkpoint
                        floors, entry_design = c.subdivision, c.arrival
                if (
                    first_floor
                    and not content
                    and design_review.allowed(
                        run, task, owner or item["id"], "art_review", images=True
                    )
                ):
                    from . import review_signals, support_review

                    audit = {}
                    start = len(run.events)
                    art_draft = art_review.inspect(
                        flow,
                        task,
                        text,
                        program["study"],
                        review_input,
                        protected=sorted(protected),
                        audit=audit,
                        selection=selection if selected else None,
                        checkpoint=checkpoint if selected else None,
                    )
                    require(
                        design_review.owns(run, task, owner or item["id"]),
                        "构图试验后写域已变",
                    )

                    review_input = support_review.keep_origin(
                        run, task, question, review_input, art_draft
                    )
                    review_signals.art(
                        run, task, owner or item["id"], text, review_input, start, audit
                    )

                def inspect_floor(draft):
                    from . import support_review

                    current = study
                    if draft is not review_input:
                        current = support_review.provisional(
                            run, task, text, study, review_input, draft
                        )
                    result, note = floor_review.inspect(
                        flow,
                        task,
                        owner or item["id"],
                        text,
                        item,
                        current,
                        draft,
                    )
                    require(
                        design_review.owns(run, task, owner or item["id"]),
                        "首层复核后原任务不再持有写权",
                    )
                    if walk and walk["proof"].get("walkingVerified"):
                        proof = walk["proof"]
                        from . import layout_transfer

                        updated = layout_transfer.measure(
                            text,
                            result,
                            dict(
                                proof["request"],
                                sourceRef=layout_transfer.source(text, result),
                            ),
                        )
                        if not updated["walkingVerified"]:
                            run.log(
                                "transfer_rollback",
                                task=task.id,
                                reason="后续改案失去已核实通行",
                                source=proof["assetHash"],
                            )
                            return walk_checkpoint, dict(
                                assessment=dict(
                                    decision="uncertain",
                                    reason="保留通行改案，其他活动未证",
                                )
                            )
                    if selected:
                        result, note = layout_followup.retain_review(
                            run, task, checkpoint, checked, result, note
                        )
                    if content and result[1].id != asset.id:
                        content_trials.protect(run, task, content, result)
                    return result, note

                proposed, review, light = design_review.floor(
                    flow,
                    task,
                    owner or item["id"],
                    text,
                    study,
                    review_input,
                    inspect_floor,
                    enabled=review_allowed and first_floor,
                    locked=protected,
                )
                c, asset, slots, evidence = proposed
                floors, entry_design = c.subdivision, c.arrival
            except Invalid as exc:
                run.check()
                if str(exc).startswith(("拒绝", "动作未获授权", "鉴权", "访问被拒")):
                    raise
                floor_review.report(run, task, "incomplete", reason=str(exc)[:200])
                review = None
                run.warnings.append(
                    item["name"] + " · 首层抽查未完成 · " + str(exc)[:180]
                )
        if content:
            content_trials.log(
                run,
                task,
                "final",
                assetHash=asset.id,
                cellsHash=digest(canonical(c.cells)),
                support=content["proof"]["support"],
                paths=content["kit"]["sourcePaths"],
            )
        if journey_enabled:
            review = journey.finish(run, task, program["study"], c, asset, review)
            if journey_error:
                # Record a failed check even when it produced no usable plan.
                review = dict(review or {}, journeyIncomplete=journey_error)
        if layout_audit is not None:
            layout_trials.final_check(run, task, c, asset, layout_audit)
        if selected:
            paths = selection["paths"]
            actual = layout_trials.geometry(c, paths)
            run.log(
                "layout_trial",
                version=layout_trials.VERSION,
                task=task.id,
                stage="realized",
                cellsHash=selection["cellsHash"],
                retained=digest(canonical(sorted(actual.values())))
                == selection["solidHash"]
                and (
                    "changedGroup" not in selection
                    or digest(
                        canonical(
                            layout_trials.geometry(c, [selection["changedGroup"]])
                        )
                    )
                    == selection["changedSolidHash"]
                ),
                assetHash=asset.id,
            )
        require(
            evidence["triangles"] * item["count"] <= 2400000, "建筑原型超出实例预算"
        )
        recipe = dict(
            version=VERSION,
            plan=p,
            sizeM=size,
            fittings=fittings,
            clearanceM=gap,
            strategy=decision,
            subdivision=floors,
            subdivisionVersion="Subdivision-1",
            componentVersion=components.VERSION,
            overrides=c.overrides,
            evidence=evidence,
        )
        if entry_design:
            recipe["arrival"] = entry_design
        if public_profile:
            recipe["publicFacade"] = public_profile
        if wings:
            recipe["publicWings"] = wings
        if landmark:
            recipe["landmark"] = landmark
            if mass:
                recipe["landmarkMassing"] = mass
            if stock:
                recipe["fixtureStock"] = stock
            recipe["landmarkFacade"] = skin
            if daylight:
                recipe["landmarkDaylight"] = daylight
        if prior and prior.get("libraryOmissions"):
            recipe["libraryOmissions"] = prior["libraryOmissions"]
        if ports:
            recipe["skyPorts"] = ports
        if street:
            recipe["streetFront"] = street
        if infill:
            recipe["infill"] = True
        if sheltered:
            recipe["sheltered"] = True
            recipe["deckInsetM"] = 0.03
        if guidance:
            recipe["guidanceRef"] = digest(canonical(guidance["building"]))
        if limits:
            recipe["repeatLimits"] = limits
        if program:
            recipe["interiorVersion"] = interiors.VERSION
            recipe["purpose"] = program["purpose"]
            if "study" in program:
                recipe["interiorStudy"] = program["study"]
                for level, row in evidence["interiorLevels"].items():
                    missing = interiors.unfulfilled(
                        program["study"], level, row["groups"]
                    )
                    if missing:
                        row["missingRequested"] = missing
                        run.warnings.append(
                            f"{item['name']} · {level} 用户点名物件未建齐 "
                            + str(missing)
                        )
                    for space in row.get("spaces", []):
                        if space["missing"]:
                            run.warnings.append(
                                f"{item['name']} · {level} · {space['room']} 有家具未放入，详见室内分配记录 "
                                + str(space["missing"])
                            )
                run.log(
                    "interior_allocation",
                    task=task.id,
                    levels=evidence["interiorLevels"],
                )
        elif prior and prior.get("interiorVersion") and floors:
            recipe.update(
                interiorVersion=prior["interiorVersion"], purpose=prior["purpose"]
            )
            if "interiorStudy" in prior:
                recipe["interiorStudy"] = prior["interiorStudy"]
        if prior:
            before = prior["plan"]
            delta = {k for k in p if p[k] != before[k]}
            locked = []
            if delta <= INSIDE and not c.sheltered:
                locked = ["shell", "roof"]
            if facade_edit or elevation_edit:
                locked = ["roof"]
                if facade_edit:
                    delta.add("facade")
                if elevation_edit:
                    delta.add("elevation")
                require(
                    evidence["layers"]["shell"] != prior["evidence"]["layers"]["shell"],
                    "开间不足以应用所选立面构造，请更换立面标志",
                )
            if (
                (not program or replan)
                and (delta <= {"rooms", "facade", "elevation"} or room_edit or replan)
                and before["rooms"]
            ):
                locked.extend(
                    "level" + str(j + 1)
                    for j, (a, b) in enumerate(zip(before["rooms"], p["rooms"]))
                    if a == b and "level" + str(j + 1) != changed_level
                )
            if locked:
                asset = preserve(original, asset, slots, locked)
                evidence["triangles"] = len(asset.mesh["indices"]) // 3
                for layer in locked:
                    evidence["layers"][layer] = prior["evidence"]["layers"][layer]
            run.log(
                "layer_check", target=item["id"], unchanged=locked, fields=sorted(delta)
            )
        run.stage = f"E · {item['name']} · 绑定构件与楼层"
        asset = components.attach(c, asset)
        furniture_brief.report(c, recipe, run, asset=asset)
        if light:
            require(light["trialAsset"] == asset.id, "光材复核后正式稿已变")
            run.log(
                "lighting_retention",
                task=task.id,
                owner=owner or item["id"],
                version=design_review.VERSION,
                trial=light["trialAsset"],
                retained=asset.id,
            )
        if receipts and receipts[-1]["status"] in ("pending", "requested"):
            from . import design_review, facade_review

            facade_review.review(
                run,
                propose,
                task,
                text,
                (c, asset, slots),
                complete=bool(first_floor and floors.get("level1") and not basic),
                owner=owner or item["id"],
                authorized=review_allowed
                and design_review.allowed(
                    run, task, owner or item["id"], "frontage_design"
                ),
                decision=receipts[-1],
                allow_layout=False,
            )
        if review_allowed and first_floor and floors.get("level1") and not basic:
            from . import design_review

            review = design_review.transfer(
                run,
                task,
                owner or item["id"],
                text,
                (c, asset, slots),
                review,
                previous=walk,
            )
        if review:
            run.log(
                "floor_evidence",
                task=task.id,
                assetHash=asset.id,
                building=item["name"],
                review=review,
            )
        run.log("geometry_check", task=task.id, object=item["id"], **evidence)
        return recipe, (asset, slots)

    if programme:
        return build(requested)
    if infill and not prior:
        # Ask for the two remaining design decisions only. A generic facade
        # brief can induce a second shell or consume the retained roof twice.
        def fit(answer):
            fields(answer, "floor stairs")
            require(
                isinstance(answer["floor"], str)
                and answer["floor"] in COLORS
                and answer["stairs"] in ("east", "west"),
                "请核对地板材质和梯井位置",
            )
            return dict(
                answer,
                levels=item["infillLevels"],
                rooms=[],
                wall="stone",
                accent="oak",
                roofColor="slate",
            )

        approved = propose(
            run,
            "E",
            "build",
            '原外墙、入口和屋顶已经实测锁定。只返回 {"floor":"oak","stairs":"east"}。结合用途和风格从 materials 选楼板材质。梯井可选 east 或 west，尽量和偏置入口相反。单层也填 east 作为占位。房间与家具另行逐层设计。',
            dict(
                intent=text,
                building=item,
                materials=sorted(COLORS),
                venue=venue.for_item(item, text),
            ),
            fit,
            task,
            recovery_title="室内设计未通过，保留原建筑和设计要求",
        )
        # A failure in a delegated room already has its own correction loop.
        # Re-picking floor paint cannot fix it and repeats all the paid calls.
        result = build(approved)
        require(result[0].get("subdivision"), "没有交付可编辑房间，保留原建筑。")
        return result
    ctx = dict(intent=text, building=item)
    guide = GUIDE + subdesign.STRATEGY
    if item.get("publicSite"):
        guide += public_facade.GUIDE
    if item.get("wingBrief"):
        guide += public_wings.GUIDE
    if landmark:
        ctx["landmark"] = landmark
        if not prior:
            guide += (
                " 另给顶层字段 massing，优先遵守已确认的 landmark.section。通过入口、层级、采光与平台安排公共流线，现代退台只用 flat 或 parapet。"
                " 按场地选择 cascade 向南逐级退台、podium 基座上部后退、pavilion 双侧收分主馆或 courtyard 北侧退台与深门廊。退台已有独立立面，strategy 用 facade=plain，elevation=fins。"
            )
            if item.get("landmarkExterior"):
                guide += " 此次仅建地标外观。保留 future 层数，rooms 和 strategy.delegate 均为空数组。"
        guide += " landmark 包含分层活动、净使用面积和尺度。按 levels 建造，立面、开间节奏和屋顶要响应楼层用途和所在街区。现代公共建筑宜用有采光顶和遮阳的 parapet，受高度限制时可用 flat。入口与开窗应服务主要公共空间。主厅避免压低层高。"
    if reference := venue.for_item(item, text):
        ctx["venue"] = reference
        guide += " venue 是本栋用途参考。外廓不变，结合实际净区、层高及采光组织主活动，优先为通高主厅留空间。minM、targetM 第三项是建议单层高度，不是总高度。"
    if getattr(run.model, "studio_design", False) and whole_interior:
        guide += " 结合工作面进深和采光方向决定剖面。大开间制作、教学和展示活动若仅靠周边窗难以照到中心，优先比较 monitor 高侧窗屋面，核对层高与净空。入口宜有明显的构造层次，按功能组织开间和色彩，避免所有墙面、门框、屋檐同色。"
    if item.get("streetBrief"):
        ctx["streetBrief"] = item["streetBrief"]
        guide += " streetBrief 是本户临街设计，结合相邻户差异确定屋顶和正面开间。若确认稿允许层数范围，优先在范围内选满足指定屋面者，切勿先耗尽净高再改成平顶。keep 和 0 表示自行决定。"
    if item.get("streetEquipment"):
        ctx["streetEquipment"] = item["streetEquipment"]
        guide += ' 本栋已分配单层开放营业厅的设备。按已确认楼层数，单层时 door 和 windows 取 true，正面至少三开间，rooms 取 ["hall"]，delegate 为空。室内设备由街面设计师单独交付。'
    if requested is None:
        ctx["capacity"] = capacity(size, min_pitch=min_pitch)
        if min_pitch > 2.8:
            guide += f" 主活动厅至少留 {min_pitch} 米层高，优先单层。器材、接待和服务空间可分在主厅两侧。"
        guide += " 先按 capacity 选择可行参数。maxLevels 按 roof 给出层数上限，0 表示不可选。bays 与 sides 各从对应列表选一个整数。用户指定层数不可减少。不要输出 capacity。"
    if guidance:
        ctx["guidance"] = guidance
        guide += " 依据场景及建筑类型技能，结合本区和落点独立选择屋面、开间、材质和立面策略。禁止输出技能字段，以确认的尺寸和用户明确要求为准。"
    if requested is not None:
        ctx.update(approved=requested)
        guide += "。本次仅实现 approved 中的完整建筑，严格逐项返回 approved，不能调整其余属性。"
    if ports:
        guide += " 本栋有跨楼接口。按 skyRoof 与 districtLevels 锁定层高。系统按 skyPorts 在侧墙靠南的走道预留门洞与连接板，不需另建步廊或接口房间。"
    if item.get("districtLevels"):
        guide += " 本次只做街区中的这一栋。levels 严格取 building.districtLevels，districtRooms 每项为独立分室，不属于背景建筑。按照临街用途设置入口、开间与采光，工商业建筑可选 monitor 和 parapet。"
    if whole_interior:
        if item.get("retainedExterior"):
            if item.get("raisedBaseM"):
                guide += " 本净区整体位于架空层之上，原屋顶、底层柱架和外梯已经保留。上层房间按净区第一层分配。除非明确要求在上层内部再分层，使用 levels=1。"
            ctx["usableBoundsM"] = {
                "single": interiors.space(size, "east", 1, sheltered=sheltered),
                "multiple": interiors.space(size, "east", 2, landmark=bool(landmark)),
            }
            guide += " usableBoundsM 给出单层和多层扣除楼梯通道后的净区 [西,南,东,北]。在保留外观的首次室内改造中，若原话和确认稿未指定多个楼层、净区局促且有明确的并行工位或家具数量，优先通高单层，避免额外楼梯挤占操作空间。"
        guide += " 本次必须建造带内部的建筑，外廓由系统锁定，禁止返回 size 或 sizeM。door=true，rooms=[] 为占位，下一步由你根据净区逐层分室并布置家具，本轮无需 fittings。以用户和确认稿指定的层数为准，不必用完层数上限。原材质名仅为风格参考。"
    elif size[0] >= 16 and size[1] >= 12:
        guide += ' 若 rooms 非空，除完整配方外必须增加 fittings 字段，按每层用途自主选择组合工具，例 [["beams","lamps","runner","banners"],["beams","desks","lamps","runner"]]。长度等于rooms长度。可选 beams梁柱、lamps吊灯、runner地毯、desks书桌椅、banners挂旗(需beams)、chests储物箱(宴会、议事禁用)。选择丰富且协调的细节，不要添加其他关键字。'
    if (
        prior is not None
        or requested is not None
        or not getattr(run.model, "plan_relations", False)
    ):
        return propose(run, "E", "build", guide, ctx, build, task)

    def replan_building(failures, previous):
        replacement = run.ask(
            "A",
            "propose",
            "只重规划失败原型的结构和材质。保留已确认的用途、外廓、指定层数、色彩与内部要求，禁止改动其他建筑。"
            '返回 {"levels":1,"roof":"flat","bays":3,"sides":2,"wall":"white","accent":"stone","roofColor":"tile","floor":"oak"}。'
            "按 capacity 选择可行层数、屋面与开间，材质仅从 materials 中选，优先修正失败字段。",
            dict(
                intent=text,
                building=item,
                failures=failures,
                capacity=ctx["capacity"],
                materials=sorted(COLORS),
                previous=previous if len(str(previous)) < 4000 else None,
            ),
        )
        fields(replacement, "levels roof bays sides wall accent roofColor floor")
        if guidance:
            replacement.update(guidance["sharedMaterials"])
        validate(
            dict(
                replacement,
                door=True,
                windows=True,
                trim="simple",
                stairs="east",
                rooms=[],
            ),
            size,
        )
        return replacement

    if item.get("retainedExterior") and getattr(run, "choose", None):
        # The confirmed exterior is independent. A shallow core can still accept
        # an editable empty floor when a furnished proposal is infeasible.
        fallback_plan = dict(
            levels=1,
            bays=1,
            sides=1,
            wall="stone",
            accent="oak",
            floor="oak",
            roof="flat",
            roofColor="slate",
            trim="none",
            windows=False,
            door=True,
            stairs="east",
            rooms=["empty"],
        )
        fallback_plan["fittings"] = [[]]

        class EmptyFloor:
            pass

        def checked(reply):
            if isinstance(reply, EmptyFloor):
                return build(fallback_plan, basic=True)
            return build(reply)

        return propose(
            run,
            "E",
            "build",
            guide,
            ctx,
            checked,
            task,
            replan=replan_building,
            recovery_title="室内分室未通过，可保留原外观并先生成可编辑楼层",
            default=("仅生成一层空楼板，暂未交付分室、楼梯和家具", EmptyFloor()),
        )
    return propose(run, "E", "build", guide, ctx, build, task, replan=replan_building)


def combined_edit(text):
    """Recognize explicit requests for both scopes, respecting preservation clauses."""
    if re.search(
        r"(保留|保持|不改|不动|无需|不要|不必|不需|不重新).{0,12}(立面|外观|内部|室内)|(立面|外观|内部|室内).{0,5}(不变|不动|不改)",
        text,
    ):
        return False
    return bool(
        re.search(
            r"(设计|改造|改建|重做|修改|美化|更新|打造|深化|增加|添加)[^，。；,;]{0,12}(立面|外观)",
            text,
        )
        and re.search(
            r"(设计|改造|补齐|补充|新增|添加|增加|生成|布置|打造|完善|建造|加上).{0,14}(内部|室内)",
            text,
        )
    )


def edit(flow, text, data, obj, *, only_level=None):
    from .common import uid
    from .composition.flow import propose
    from .parametric.kit import surface
    from .scene import Scene, table

    prior = obj["geometry"]["architecture"]
    infill = prior.get("infill", False)
    target = obj["id"]
    current = prior["plan"]
    # A pure rigid transform reuses the original mesh. Every other branch
    # needs a verified builder before asking A to propose a reconstruction.
    if only_level is not None or not re.search(
        r"移到|移动|平移|挪|转向|旋转|朝向|转动|向[东西南北左右前后].{0,4}移|move|rotate|turn|translate",
        text,
        re.I,
    ):
        require(flow.builder is not None, "请先检测 Blender，再提交建筑修改")
    combined = combined_edit(text)
    from math import atan2, radians

    from .common import number
    from .scene import trs

    def change(r):
        if set(r) == {"patch"}:
            r = dict(r, problem="")
        fields(r, "patch problem")
        require(r["problem"] == "", "建筑修改无法满足 " + str(r["problem"])[:240])
        require(isinstance(r["patch"], dict), "修改必须为对象")
        patch = dict(r["patch"])
        room = patch.pop("room", None)
        facade = patch.pop("facade", None)
        elevation = patch.pop("elevation", None)
        skin = facade is not None or elevation is not None
        replan = patch.pop("replanLevel", None)
        pose = patch.pop("pose", None)
        if pose is not None:
            fields(pose, "moveM turnDeg")
            require(
                vector(pose["moveM"], 2)
                and number(pose["turnDeg"], -360, 360)
                and (any(pose["moveM"]) or pose["turnDeg"] % 360)
                and not (patch or room or skin or replan),
                "只允许本次平面移动或旋转",
            )
        if replan is not None:
            require(
                type(replan) is int
                and 1 <= replan <= len(current["rooms"])
                and not (patch or room or skin or pose),
                "仅可重分一个已有内部的楼层",
            )
        if room is not None:
            fields(room, "id name fixture color")
            subdesign.validate_leaf(room)
            require(
                not patch
                and not skin
                and any(
                    v["id"] == room["id"] and any(v[k] != room[k] for k in room)
                    for rows in prior.get("subdivision", {}).values()
                    for v in rows
                ),
                "请从当前房间清单定位唯一目标，并将修改限定在房间内",
            )
        if skin:
            require(
                patch.keys() <= INSIDE
                and (facade is None or facade in subdesign.FACES)
                and (
                    elevation is None
                    or elevation in ("plain", "pilasters", "fins", "illuminated")
                ),
                "立面仅可与 rooms、stairs、floor 联动，核对 facade 和 elevation 的可选值",
            )
            old = prior.get("strategy", {})
            if facade == old.get("facade", "plain"):
                facade = None
            if elevation == old.get("elevation", "plain"):
                elevation = None
        require(
            isinstance(patch, dict) and patch.keys() <= current.keys(),
            "只允许修改所选建筑的配方",
        )
        after = {**current, **patch}
        if combined:
            require(
                (facade or elevation)
                and patch.get("rooms")
                and isinstance(patch["rooms"], list)
                and len(patch["rooms"]) == current["levels"],
                f"patch.rooms 必须恰好 {current['levels']} 项，并从可选项中选择与原有标志或构造不同的新立面",
            )
        validate(after, prior["sizeM"], infill=infill)
        require(
            current != after or room or facade or elevation or pose or replan,
            "无实际变化",
        )
        return after, room, facade, pose, replan, elevation

    run = flow.run
    strategy = prior.get("strategy", {})
    options = dict(
        floors=current["levels"],
        newFacades=[
            v for v in subdesign.FACES if v not in ("plain", strategy.get("facade"))
        ],
        newElevations=[
            v
            for v in ("fins", "illuminated", "pilasters")
            if v != strategy.get("elevation")
        ],
    )
    combined_guide = (
        "你是建筑改造规划师 A。arguments 只包含 patch 和 problem，成功时 problem 为空字符串。"
        "本次同时更新外立面和室内，patch 必须含 rooms，另从 newFacades 选新标志 facade 或从 newElevations 选新构造 elevation，允许两者都选。"
        "不能复制旧标志和旧构造。crown 王冠、book 书卷、gear 齿轮、shield 盾徽、cross 医疗、scales 秤，fins 遮阳竖翼、pilasters 壁柱、illuminated 灯带。"
        f"保留现有 {current['levels']} 层，rooms 数组必须从一层到顶层逐层填写，恰好 {current['levels']} 个字符串，允许重复。"
        "每层按功能从 hall 大厅、banquet 宴会、library 图书室、council 议事、bedroom 卧室、empty 空房中选择一个英文值。"
        "按需求可选 stairs(east/west)、floor(楼板材质)。禁止修改其他字段。"
    )
    program = None
    task = None
    item = dict(id=target, name=obj["name"], count=1, size=prior["sizeM"])
    if prior.get("publicWings"):
        item["publicWings"] = prior["publicWings"]
    if infill:
        item["infill"] = True
        if envelope := prior.get("retained", {}).get("infill", {}).get("daylight"):
            item["daylight"] = envelope
    if prior.get("landmark"):
        from .landmark import revise as revise_landmark

        item["landmark"] = revise_landmark(prior["landmark"], text, obj["name"])
    if prior.get("sheltered"):
        item["sheltered"] = True
    recut = (
        prior.get("landmark")
        and current["levels"] > 1
        and re.search(
            r"(?:增加|加上|建造|加入|设计|添加|建一个|取消|改造|设置|做|去掉|移除|补上|打造|加装|加个|改成).{0,15}(中庭|扶梯|滚梯|挑空大厅)",
            text,
        )
    )
    if only_level is not None:
        require(
            infill and 1 <= only_level <= len(current["rooms"]),
            "指定楼层不在已建范围内，请先核对楼层。",
        )
        after, room, facade, pose, replan, elevation = (
            dict(current),
            None,
            None,
            None,
            only_level,
            None,
        )
    elif recut or interiors.requested(
        text,
        current,
        prior["sizeM"],
        existing=True,
        infill=infill,
        adaptive=getattr(run.model, "plan_relations", False),
    ):
        require(flow.builder is not None, "请先检测 Blender")

        def scope(reply):
            fields(reply, "purpose facade elevation")
            require(
                isinstance(reply["purpose"], str)
                and 0 < len(reply["purpose"].strip()) <= 100,
                "请简述建筑定位",
            )
            f, e = reply["facade"], reply["elevation"]
            require(
                isinstance(f, str)
                and isinstance(e, str)
                and (not f or f in options["newFacades"])
                and (not e or e in options["newElevations"])
                and bool(f or e) == combined,
                "外立面修改超出要求或未提供新立面",
            )
            return reply["purpose"], f or None, e or None

        purpose, facade, elevation = propose(
            run,
            "A",
            "propose",
            '只确定整栋内部的用途和立面权限，楼层规划由 E 完成。只返回 {"purpose":"建筑用途","facade":"","elevation":""}。'
            "外立面只在 changeExterior=true 时从 newFacades 或 newElevations 选择一种或两种，其他情况两项必须为空字符串。",
            dict(
                intent=text,
                name=obj["name"],
                sizeM=item["size"],
                changeExterior=combined,
                existingPurpose=prior.get("purpose"),
                venue=venue.for_item(item, text),
                **options,
            ),
            scope,
        )
        item["detail"] = purpose
        task = run.delegate(
            None,
            "整栋功能规划 · " + obj["name"],
            [target],
            data["settings"]["layoutRef"],
        )
        program = interiors.programme(
            run,
            propose,
            task,
            text,
            item,
            current,
            landmark_section.clear_pitch(
                public_roofs.pitch(
                    prior.get("publicFacade"),
                    current,
                    item["size"],
                    validate(current, item["size"], infill=infill),
                ),
                current["levels"],
                prior.get("landmarkMassing"),
            ),
        )
        require(
            current["door"] or combined, "当前建筑没有入口，请同时授权重设外立面和入口"
        )
        after = dict(current, rooms=[v["theme"] for v in program["floors"]], door=True)
        validate(after, item["size"], infill=infill)
        room = pose = replan = None
    else:
        after, room, facade, pose, replan, elevation = propose(
            run,
            "A",
            "propose",
            combined_guide
            if combined
            else GUIDE
            + """
你现在负责上层修改统合，不生成整栋。只返回 {"patch":{"rooms":["hall","library"]},"problem":""}，patch 只写要修改的字段。仅修改内部时保留外壳字段，rooms 为改后的完整楼层列表，保持其他楼层和所有未要求的属性。若要求指定梯位或楼板材质同时填 stairs 或 floor。其他建筑只读。只移动或旋转时仅给 patch.pose={"moveM":[东向位移米,北向位移米],"turnDeg":逆时针角度}。单独重新划分一个已有内部楼层时仅给 patch.replanLevel=层号。若要求设计外立面，同时在 patch 选择与当前不同的标志 facade 或构造 elevation，可与完整 rooms、stairs、floor 同时提交。elevation 选 plain 素面、pilasters 壁柱、fins 遮阳翼、illuminated 灯带。facade，取 plain 素面、book 书卷、crown 王冠、gear 齿轮、cross 医疗、shield 盾徽或 scales 秤。单独改一个已分室房间时只填写 patch.room，复制现有的 id name fixture color 四字段再改指定项，fixture 只可 desk 书桌、archive 书架、bed 床、altar 中央展台、empty 无家具。不得改变边界。不能满足时写明 problem。""",
            dict(
                intent=text,
                **(options if combined else {}),
                current=current,
                subdivision=prior.get("subdivision", {}),
                strategy=prior.get("strategy"),
                transform=obj["transform"],
                sizeM=prior["sizeM"],
                target=target,
            ),
            change,
        )
    if prior.get("retained"):
        require(
            not (
                facade
                or elevation
                or any(
                    current[k] != after[k]
                    for k in current
                    if k not in ("levels", "rooms", "stairs", "floor")
                )
            ),
            "原建筑外观已锁定，请仅调整内部",
        )
    if pose:
        require(
            flow.confirm(
                dict(
                    target=target,
                    before=obj["transform"],
                    after=pose,
                    scope="只改变所选建筑平面位置和朝向",
                )
            ),
            "修改已取消",
        )
        t = run.delegate(
            None, "移动建筑 " + target, [target], data["settings"]["layoutRef"]
        )
        answer = run.ask(
            "E",
            "propose",
            "复核目标及移动要求，仅返回与 approved 完全一致的 moveM 和 turnDeg。",
            dict(approved=pose, target=target),
            t,
        )
        require(answer == pose, "移动超出确认范围")
        tr = obj["transform"]
        yaw = 2 * atan2(*tr["rotationXyzw"][2:]) + radians(pose["turnDeg"])
        xyz = [x + dx for x, dx in zip(tr["translationM"], [*pose["moveM"], 0])]
        tr.update(translationM=xyz, rotationXyzw=trs(xyz, yaw)["rotationXyzw"])
        run.deliver(t, t.brief(), {target: obj["assetRef"]}, uid())
        return Scene(data, flow.assets), True
    require(flow.builder is not None, "请先检测 Blender")
    dirty = [k for k in after if after[k] != current[k]]
    attached = any(x["parentId"] == target for x in data["objects"])
    if attached:
        require(
            dirty
            and set(dirty) <= {"wall", "accent", "roofColor", "floor"}
            and not (room or facade or elevation or replan or program),
            "建筑已有附着实物。可在整栋调整饰面，或选中房间追加陈设。",
        )
    before = {k: current[k] for k in dirty}
    if room:
        before = next(
            r
            for rows in prior["subdivision"].values()
            for r in rows
            if r["id"] == room["id"]
        )
    proposed = {k: after[k] for k in dirty}
    if program:
        if recut:
            next_section = landmark_section.revised(
                item["landmark"],
                prior,
                after,
                landmark_section.clear_pitch(
                    validate(after, item["size"]),
                    after["levels"],
                    prior.get("landmarkMassing"),
                ),
                text,
            )
            proposed["circulation"] = (next_section or {}).get("circulation", "gallery")
            if next_section and "courtM" in next_section:
                proposed["courtM"] = next_section["courtM"]
            elif not re.search(r"去掉|取消|移除", text):
                raise Invalid("现有层高、进深或屋面不足以在保留外观的同时开设中庭")
        proposed["purpose"] = program["purpose"]
        proposed["rooms"] = [v["name"] for v in program["floors"]]
    for key, value in (("facade", facade), ("elevation", elevation)):
        if value:
            before[key] = prior.get("strategy", {}).get(key, "plain")
            proposed[key] = value
    if replan:
        before = prior.get("subdivision", {}).get(
            "level" + str(replan), current["rooms"][replan - 1]
        )
    require(
        flow.confirm(
            dict(
                target=target,
                before=before,
                after=room
                or (dict(replanLevel=replan, intent=text) if replan else proposed),
                scope=(
                    f"仅重新设计第 {replan} 层的房间与陈设，保留外墙、楼梯和其余楼层"
                    if infill and replan
                    else "重新划分整栋内部并替换原有室内陈设，保留坐标、外廓和屋顶"
                    if program
                    else "只重建选中建筑，保留坐标和外廓"
                ),
            )
        ),
        "修改已取消",
    )
    task = task or run.delegate(
        None, "建筑局部重建 " + target, [target], data["settings"]["layoutRef"]
    )
    if infill and replan:
        from .retrofit import storey_program

        program = storey_program(run, propose, task, item, prior, text, replan)
        after = dict(current, rooms=[v["theme"] for v in program["floors"]])
    recipe, (asset, slots) = design(
        flow,
        text,
        item,
        task,
        propose,
        prior,
        after,
        flow.assets[obj["assetRef"]],
        room_edit=room,
        facade_edit=facade,
        elevation_edit=elevation,
        replan=replan,
        programme=program,
    )
    from .inherited import carry

    asset, slots = carry(obj, flow.assets[obj["assetRef"]], recipe, asset, slots)
    refresh = None
    if attached:
        from .component_edit import refresh_support

        asset, rebound = refresh_support(
            data,
            obj,
            flow.assets[obj["assetRef"]],
            asset,
            components.restore(prior),
            components.restore(recipe),
            {k: {"color": after[k]} for k in dirty},
        )
        if rebound:
            refresh = dict(host=target, before=digest(canonical(obj)))
    require(
        asset.id != obj["assetRef"] or slots != obj["materialSlots"],
        "配方没有产生几何或材质变化",
    )
    obj.update(
        assetRef=asset.id,
        materialSlots=slots,
        geometry=dict(type="instance", architecture=recipe),
    )
    flow.assets[asset.id] = asset
    if refresh:
        refresh["after"] = digest(canonical(obj))
        flow.component_evidence = dict(
            operations=proposed,
            supportRefresh=dict(
                host=target,
                geometry="original vertices",
                childChange="support.assetRef only",
            ),
        )
    existing = table(data["materials"])
    data["materials"].extend(surface(c) for c in slots if c not in existing)
    run.deliver(task, task.brief(), {target: asset.id}, uid())
    return Scene(data, flow.assets, support_refresh=refresh), True
