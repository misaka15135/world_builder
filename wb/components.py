"""Components-1. Building-local paths and disjoint Mesh-1 index spans in WIR."""

from collections import Counter, defaultdict
from itertools import product

import numpy as np

from .common import Invalid, canonical, require
from .geometry import Asset
from .venue_fixtures import NAMES as VENUE_NAMES

VERSION = "Components-1"
NAMES = dict(
    **VENUE_NAMES,
    guideLine="引导条",
    mapFrame="导览图边框",
    mapGround="图底",
    mapHeader="导览标题带",
    mapRoom="图上分室",
    mapEntry="图上入口",
    passageRail="走道腰线",
    dado="护墙板",
    displayFrame="展框",
    displayGround="衬板",
    displayInlay="嵌饰",
    routeInlay="地面嵌条",
    guideRod="导向灯吊杆",
    guideTray="导向灯罩",
    guideLamp="导向灯",
    transomBar="高窗竖梃",
    entryMat="门垫",
    floorLine="地面引导线",
    roomPlate="分室标牌",
    roomCode="标牌刻度",
    seatBack="靠背",
    seatSupport="座架",
    seatRail="背枋",
    armPanel="扶手",
    noticePost="导视立柱",
    noticeBoard="导视面板",
    noticeBase="导视底座",
    noticeFace="版面",
    noticeCap="导视压顶",
    indexMark="导视刻度",
    stockUnit="分层存放的实物",
    shelfLip="架沿",
    pamphlet="资料册",
    writingTop="填表台面",
    formStack="表单",
    deskEnd="台面支承",
    deskApron="挡板",
    plantStem="茎",
    leafCluster="叶簇",
    washroom="盥洗与沐浴",
    cistern="水箱",
    showerHead="花洒",
    showerTray="淋浴底盘",
    washTub="浴桶",
    ewer="水壶",
    seatLid="坐便盖",
    waist="收腰体",
    waistSide="侧向收腰体",
    hoop="轮圈",
    hoopSide="侧向轮圈",
    riseBar="上斜杆",
    riseBarSide="侧向上斜杆",
    fallBar="下斜杆",
    fallBarSide="侧向下斜杆",
    station_precision="精密拆装台",
    station_pigment="画材展示台",
    lens="放大镜片",
    lensMount="放大镜座圈",
    fineDriver="精密旋具",
    tweezer="镊臂",
    organizer="分件盘",
    workPad="工作垫",
    microPart="精密小件",
    paintBrush="画笔",
    paintPot="颜料罐",
    ferrule="笔箍",
    bristle="笔毛",
    station_mechanic="机械修理台",
    station_browse="翻阅架",
    station_pour="饮品制作台",
    station_exhibit="实物展台",
    pegboard="工具挂板",
    hopper="料斗",
    cup="杯身",
    brewer="冲调机",
    nozzle="出液嘴",
    wrench="扳手",
    hammerHead="锤头",
    stockPlinth="陈列基座",
    readingBoard="阅读台面",
    station_mirror="镜前试用与护理位",
    station_rinse="清洗台",
    station_bake="烘焙柜",
    station_prep="备制台",
    station_weigh="称量台",
    station_wrap="包装与整理台",
    station_consult="咨询席",
    station_sort="分拣台",
    station_work="整备台",
    serviceCounter="对客柜台",
    shopStorage="备货架",
    salesIsland="选购岛台",
    prepIsland="备制岛台",
    mirrorGlass="镜面",
    armRest="座椅扶手",
    seatPad="坐垫",
    oven="烤箱",
    ovenWindow="烤箱视窗",
    rollingPin="擀杖",
    scale="秤体",
    shear="剪刃",
    stockRound="圆柱样品部件",
    stockBulb="鼓腹样品部件",
    stockBox="方形样品部件",
    craftBench="作业台",
    finishing="整理与展示岛台",
    sampleWall="成品展示架",
    taskRail="工位吊灯与挂梁",
    benchStock="台下备料架",
    machineBed="缝纫机底座",
    machineArm="缝纫机横臂",
    needleBar="针杆",
    thread="线卷",
    pedal="踏板",
    stylus="修坯棒",
    turntable="拉坯转盘",
    wheelPlate="拉坯盘",
    potBody="器腹",
    potShoulder="器肩",
    potLip="器口",
    glazeCup="釉碗",
    curtain="遮挡帘组",
    curtainPost="帘架立柱",
    stretcher="脚撑",
    drape="帘布",
    handover="交接台",
    washer="滚筒设备",
    washerCase="机箱",
    controls="控制面板",
    parcelRack="包裹架",
    parcel="包裹",
    tape="封箱带",
    ticket="面单",
    pickup="交接柜",
    terminal="收银终端",
    keyboard="键盘",
    workTable="操作台",
    repairBench="维修台",
    settee="排座",
    lowTable="茶几",
    tap="水龙头",
    reading="共用长桌与读写席",
    pair="双人对坐小桌",
    divider="落地屏风",
    lounge="沙发茶几",
    dining="餐桌组合",
    meeting="会议桌椅",
    lab="实验台",
    workbench="手工操作台",
    shopPost="门面边柱",
    fascia="门头横板",
    drip="滴水檐",
    threshold="门槛",
    reveal="入口侧壁",
    soffit="入口顶板",
    stallriser="窗下墙",
    inlay="嵌板",
    transom="亮窗横梃",
    glazing="橱窗玻璃",
    shutter="窗板",
    canopy="雨篷",
    valance="篷沿",
    sampleCase="提包",
    sampleBox="木盒样品",
    sampleBolt="布料样品",
    parapet="女儿墙",
    coping="压顶",
    curb="天窗基座",
    grille="通风格栅",
    roofPost="高窗立柱",
    roofCap="天窗顶盖",
    displayCounter="陈列柜台面",
    displayStep="陈列托台",
    clasp="搭扣",
    grip="提手",
    sampleFrame="画框",
    mountBoard="衬板",
    samplePrint="画幅",
    clockCase="座钟外壳",
    clockFace="钟面",
    vessel="器身",
    neck="颈部",
    lip="口沿",
    stockSheet="片材",
    swatch="材料样板",
    linework="图纸线稿",
    pencil="铅笔",
    planeBody="手刨底座",
    planeGrip="手刨握柄",
    planeIron="刨刃",
    offcut="余料",
    supply="备料架",
    taskLight="工位灯",
    stockBar="条料",
    reserveStock="台下备料",
    workpiece="在制件",
    piecePart="作品部件",
    ruler="直尺",
    graduation="刻线",
    knifeBlade="裁刀刀刃",
    toolGrip="工具握柄",
    malletHead="木槌头",
    chisel="凿刃",
    paintWell="颜料碟",
    pigment="颜料",
    brushTip="笔头",
    spindle="纱锭",
    cog="齿轮",
    cogSide="齿轮",
    roller="卷筒",
    rollerSide="卷筒",
    flange="挡盘",
    flangeSide="挡盘",
    dial="表盘",
    dialSide="表盘",
    pointer="指针",
    hanger="悬挂杆",
    reception="接待台",
    checkout="收银台",
    coffeeBar="咖啡吧台",
    espresso="咖啡机",
    floorLamp="落地灯",
    screen="显示终端",
    garden="室内花园",
    fitness="健身器材",
    kitchen="备餐台",
    locker="储物柜",
    cabinet="双门储物柜",
    nightstand="床头柜",
    sideboard="餐具柜",
    single="单人床",
    stage="演讲台",
    archive="藏书架",
    altar="陈列台",
    armrest="扶手",
    panel="饰板",
    display="屏幕",
    instrument="仪器",
    handle="拉手",
    planter="种植池",
    soil="土壤",
    foliage="枝叶",
    belt="跑带",
    hob="灶具",
    microphone="话筒",
    structure="整体结构",
    top="面板",
    pilaster="壁柱",
    fin="遮阳竖翼",
    channel="灯槽",
    strip_light="灯带",
    facade="外立面",
    roof="屋顶",
    stairs="楼梯",
    steps="梯级",
    guards="围栏",
    landings="平台",
    slab="楼板",
    landing="楼梯平台",
    stair="踏步",
    rail="栏杆",
    baluster="栏杆立柱",
    post="扶手立柱",
    handrail="扶手",
    shell="墙体",
    cladding="实体遮光板",
    column="回廊柱",
    columnBase="柱脚",
    gardenSeat="座面",
    gardenBench="长椅底座",
    gardenSoil="种植土",
    wall="墙板",
    jamb="洞口侧墙",
    mullion="窗棂",
    trim="边框",
    lintel="过梁",
    sill="窗台",
    course="腰线",
    moulding="装饰线脚",
    keystone="拱心石",
    corbel="托座",
    cornice="檐口",
    hip="坡顶",
    gable="正向山墙屋面",
    crossGable="横向山墙屋面",
    ridge="屋脊盖瓦",
    merlon="城垛",
    binding="包边",
    banner="挂旗",
    crest="徽章",
    bracket="支架",
    partition="隔墙",
    header="门楣",
    doorcase="门套",
    wainscot="护墙板",
    skirting="踢脚线",
    frieze="顶线",
    fittings="装饰与隔断",
    case="柜体",
    shelf="层板",
    book="图书",
    books="书脊",
    rack="书架",
    desk="书桌",
    leg="桌腿",
    folio="书册",
    cover="封面",
    pages="书页",
    tray="托盘",
    chair="座椅",
    backrest="椅背",
    seat="座椅",
    bed="床",
    quilt="床被",
    pillow="枕头",
    linen="床单",
    blanket="毯子",
    table="长桌",
    tableware="餐具",
    stool="坐凳",
    plinth="底座",
    pier="立柱",
    capital="柱头",
    beam="横梁",
    joist="搁栅",
    chain="吊链",
    pendant="吊灯",
    opal="灯罩",
    finial="吊饰",
    runner="地毯",
    border="镶边",
    carpet="地毯",
    chest="储物箱",
    lid="箱盖",
    strap="金属箍",
    display_dais="展台",
    exhibit="展品",
    cornice_cap="顶饰",
    spine="书脊烫金",
    lamp="台灯",
    shade="灯罩",
    base="底座",
    stem="灯杆",
    frame="框架",
    fireplace="壁炉",
    hearth="炉床",
    mantel="壁炉架",
    masonry="炉墙",
    ember="炉火",
    sign="标牌",
    window="窗户",
    door="入口",
    bay="开间",
    decoration="装饰",
    south="南面",
    north="北面",
    east="东面",
    west="西面",
)
STAIRS = {
    "stair": "steps",
    "rail": "guards",
    "baluster": "guards",
    "post": "guards",
    "handrail": "guards",
    "landing": "landings",
}


class Index:
    def __init__(self):
        self.nodes = {}
        self.paths = []
        self.counts = Counter()
        self.room = None
        self.unit = None
        self.front = ""
        self.open_group = None
        self.floor = ""
        self.links = {}

    def group(self, key, name=None, parent=None, kind=None):
        if key and key not in self.nodes:
            base = key.rsplit("/", 1)[-1]
            if parent is None:
                parent = key.rpartition("/")[0]
            if parent and parent not in self.nodes:
                self.group(parent)
            self.nodes[key] = dict(
                id=key,
                parentId=parent or None,
                name=name or NAMES.get(base, base),
                kind=kind or base,
            )
        return key

    def numbered(self, base, kind, label=None):
        self.counts[base, kind] += 1
        i = self.counts[base, kind]
        return self.group(
            f"{base}/{kind}{i}", (label or NAMES.get(kind, kind)) + f" {i}", base, kind
        )

    def start_room(self, room):
        self.room = self.group(room["id"], room["name"], self.floor, "room")
        self.unit = None

    def item(self, kind):
        self.unit = self.numbered(self.room, kind)

    def cell(self, layer, tool):
        if layer == "shell":
            parent = self.front or "structure/facade"
        elif layer == "roof":
            parent = "structure/roof"
        elif tool in STAIRS:
            parent = "structure/stairs/" + STAIRS[tool] + "/" + layer
            self.group(
                parent, layer[5:] + "F", "structure/stairs/" + STAIRS[tool], "flight"
            )
        elif tool == "slab":
            parent = layer
        else:
            parent = self.unit or self.room + "/fittings"
        self.group(parent)
        label = "浮雕" if tool.startswith("emblem_") else None
        if tool in ("moduleVertical", "moduleRound", "moduleRoundSide"):
            tool = "module"
        key = self.numbered(parent, tool, label)
        self.paths.append(key)

    def seal(self, c):
        # Windows have one owner in the facade and a navigable room association.
        for floor, rooms in c.subdivision.items():
            mass = getattr(c, "landmark_massing", None)
            south, north = mass["insetsM"][int(floor[5:]) - 1] if mass else (0, 0)
            for r in rooms:
                if r.get("wingSide"):
                    self.nodes[r["id"]]["windows"] = list(
                        c.wing_windows[floor, r["wingSide"]]
                    )
                    continue
                x0, y0, x1, y1 = r["boundsM"]
                for path, level, side, u in self.links.values():
                    if level != floor:
                        continue
                    adjacent = (
                        (side == 2 and y1 > c.y - north - 0.5 and x0 <= -u < x1)
                        or (
                            mass
                            and side == 0
                            and y0 < -c.y + south + 2
                            and x0 <= u < x1
                        )
                        or (side == 1 and x1 > c.x - 0.5 and y0 <= u < y1)
                        or (side == 3 and x0 < -c.x + 0.5 and y0 <= -u < y1)
                    )
                    if adjacent:
                        self.nodes[r["id"]].setdefault("windows", []).append(path)
        parents = {n["parentId"] for n in self.nodes.values()}
        active = parents | set(self.paths)
        self.nodes = {k: v for k, v in self.nodes.items() if k in active}
        require(len(self.paths) == len(set(self.paths)) == len(c.cells), "构件路径重复")

    def members(self, path):
        require(path in self.nodes, "所选构件已变化，请重新选择")
        return [i for i, k in enumerate(self.paths) if within(k, path)]


def within(path, root):
    return path == root or path.startswith(root + "/")


def _compact(c, keep):
    """Preserve construction to room ownership when a stored substitution drops cells."""
    lookup = {old: new for new, old in enumerate(keep)}
    require(
        len(lookup) == len(keep) and all(0 <= i < len(c.cells) for i in keep),
        "构件保留索引无效",
    )
    c.room_parts = {
        key: [lookup[i] for i in indices if i in lookup]
        for key, indices in c.room_parts.items()
    }
    c.cells = [c.cells[i] for i in keep]
    c.index.paths = [c.index.paths[i] for i in keep]


def restore(recipe):
    from .architecture import Construction

    inset = recipe.get("deckInsetM", 0.03)
    if recipe.get("sheltered") and "deckInsetM" not in recipe:
        # Early retained decks used the enclosed floor setback. The room edge
        # identifies its slab without regenerating or changing any old mesh.
        rooms = recipe.get("subdivision", {}).get("level1", [])
        if (
            rooms
            and min(r["boundsM"][0] for r in rooms) + recipe["sizeM"][0] / 2 > 0.55
        ):
            inset = 0.58
    result = Construction(
        recipe["plan"],
        recipe["sizeM"],
        recipe.get("clearanceM", 0),
        recipe.get("fittings"),
        recipe.get("subdivision"),
        recipe.get("strategy", {}).get("facade", "plain"),
        recipe.get("overrides"),
        recipe.get("strategy", {}).get("elevation", "plain"),
        recipe.get("repeatLimits"),
        sheltered=recipe.get("sheltered", False),
        infill=recipe.get("infill", False),
        deck_inset=inset,
        street_front=recipe.get("streetFront"),
        sky_ports=recipe.get("skyPorts"),
        entry_design=recipe.get("arrival"),
        public_profile=recipe.get("publicFacade"),
        wings=recipe.get("publicWings"),
        landmark_facade=recipe.get("landmarkFacade"),
        landmark_daylight=recipe.get("landmarkDaylight"),
        landmark_massing=recipe.get("landmarkMassing"),
        fixture_stock=recipe.get("fixtureStock"),
    ).make()
    return apply_omissions(result, recipe.get("libraryOmissions", []))


def apply_omissions(result, omissions):
    """Replay replacements before measuring or packing a rebuilt floor."""
    for omission in omissions:
        path = omission["path"]
        index = result.index
        require(
            path in index.nodes
            and index.nodes[index.nodes[path]["parentId"]]["kind"] == "room"
            and index.nodes[path]["kind"] != "fittings",
            "替换范围不在房间陈设中",
        )
        retained = omission.get("retained", {})
        require(
            set(retained) <= {p for p in index.paths if within(p, path)},
            "保留件已不在原范围",
        )
        keep = [
            i for i, p in enumerate(index.paths) if not within(p, path) or p in retained
        ]
        for i in keep:
            if index.paths[i] in retained:
                cell = list(result.cells[i])
                for j, delta in enumerate(retained[index.paths[i]]):
                    cell[3 + j] += delta
                result.cells[i] = cell
        _compact(result, keep)
        index.nodes = {
            k: v
            for k, v in index.nodes.items()
            if not within(k, path) or any(within(p, k) for p in retained)
        }
    return result


def apply_overrides(c):
    from .tabletop import place, verify

    contacts = []

    for path, change in sorted(c.overrides.items()):
        if change.get("surface"):
            contacts.extend(place(c, path, change["surface"]))
    # Resolve against stable semantic paths, parent first. Recompute the pivot after each parent edit.
    for path, change in sorted(c.overrides.items(), key=lambda kv: kv[0].count("/")):
        ids = c.index.members(path)
        require(ids, "构件不再存在")
        cells = [c.cells[i] for i in ids]
        pos = np.array([v[3:6] for v in cells], float)
        radius = np.array([v[6:9] for v in cells], float) / 2
        low = (pos - radius).min(0)
        pivot = (low + (pos + radius).max(0)) / 2
        pivot[2] = low[2]
        scale = np.array(change.get("scale", [1, 1, 1]))
        move = np.array(change.get("moveM", [0, 0, 0]))
        for cell, xyz, dims in zip(cells, pos, radius):
            if "color" in change and (
                not change.get("surface")
                or c.index.nodes[path]["kind"] != "desk"
                or cell[1] in ("desk", "leg", "top", "panel")
            ):
                cell[2] = change["color"]
            if "scale" in change or "moveM" in change:
                cell[3:6] = np.round((xyz - pivot) * scale + pivot + move, 6).tolist()
                cell[6:9] = np.round(dims * 2 * scale, 6).tolist()
                cell[9] = min(cell[9], min(cell[6:9]) / 6)
            if "bevelM" in change:
                cell[9] = min(change["bevelM"], min(cell[6:9]) / 6)
            require(min(cell[6:9]) > 0.001, "构件过薄")

    verify(c, contacts)
    if any(r.get("assemblies") for rows in c.subdivision.values() for r in rows):
        from . import assembly

        assembly.verify(c)
    if any("portableKit" in r for r in c.subdivision.get("level1", [])):
        from . import portable

        portable.verify(c)


def signatures(c):
    return dict(zip(c.index.paths, map(canonical, c.cells)))


def difference(before, after):
    a, b = signatures(before), signatures(after)
    return sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))


def binding(c, mesh):
    """Recover exact cell spans from a packed asset, including pre-C2.5 files.

    Cube bevels have 44/108 triangles. Shaft profiles have eight triangles
    per angular step (three bands and two fans). Require
    matching layer, colour and measured bounds. Never guess on unknown meshes.
    """

    def key(tag, lo, hi):
        return (tag, *np.rint(np.r_[lo, hi] * 10000).astype(int))

    pending = defaultdict(list)
    buckets = defaultdict(list)
    for i, cell in enumerate(c.cells):
        p = np.array(cell[3:6])
        r = np.array(cell[6:9]) / 2
        tag = cell[0] + "/" + cell[2]
        pending[key(tag, p - r, p + r)].append(i)
        buckets[tag, tuple(np.rint(p * 100))].append(i)
    xyz = np.reshape(mesh["positions"], (-1, 3))
    indices = np.asarray(mesh["indices"])
    spans = {}
    # Flush panel edges and inlays use unbevelled cubes on any floor, not
    # just landmarks. Check the declared cell before accepting a 12-face box.
    plain_tags = {v[0] + "/" + v[2] for v in c.cells if not v[9]}
    for part in mesh["parts"]:
        if part["name"].startswith("outer/"):
            break
        start = part["first"]
        end = start + part["count"]
        while start < end:
            for n in (
                (36, 132, 324, 576, 720, 1152, 60, 276)
                if part["name"] in plain_tags
                else (132, 324, 576, 720, 1152, 60, 276)
            ):
                if start + n > end:
                    continue
                v = xyz[indices[start : start + n]]
                lo, hi = v.min(0), v.max(0)
                found = pending.get(key(part["name"], lo, hi))
                if not found:
                    centre = (lo + hi) / 2
                    # A micrometre of rounding can put the same centre on
                    # opposite sides of a bin boundary. Keep exact tests below.
                    nearby = product(
                        *(
                            set(np.rint((v + np.array([-2e-5, 2e-5])) * 100))
                            for v in centre
                        )
                    )
                    for j in (
                        idx
                        for bucket in nearby
                        for idx in buckets.get((part["name"], bucket), ())
                    ):
                        cell = c.cells[j]
                        p = np.array(cell[3:6])
                        radius = np.array(cell[6:9]) / 2
                        choices = pending[key(part["name"], p - radius, p + radius)]
                        if choices and max(abs(centre - p)) < 0.00002:
                            found = choices
                            break
                if found:
                    cell = c.cells[found[-1]]
                    profile = cell[1].removesuffix("Side")
                    expected = {
                        "stockBulb": 720,
                        "cup": 576,
                        "hopper": 576,
                        "lens": 576,
                        "lensMount": 576,
                        "fineDriver": 576,
                        "microPart": 576,
                        "paintBrush": 576,
                        "paintPot": 576,
                        "ferrule": 576,
                        "bristle": 576,
                        "stockRound": 576,
                        "wheelPlate": 576,
                        "potBody": 576,
                        "potShoulder": 576,
                        "potLip": 576,
                        "glazeCup": 576,
                        "hoop": 576,
                        "waist": 276,
                        "riseBar": 60,
                        "fallBar": 60,
                        "cog": 1152,
                        "roller": 576,
                        "moduleVertical": 576,
                        "moduleRound": 576,
                        "dial": 576,
                        "flange": 576,
                    }.get(
                        profile,
                        36
                        if cell[9] == 0
                        else 324
                        if cell[9] > 0.016 or cell[10] < 1
                        else 132,
                    )
                    if n != expected:
                        continue
                    tolerance = cell[9] * 2.1 if cell[10] < 1 else 0.00004
                    if (
                        max(abs((lo + hi) / 2 - cell[3:6])) > 0.00002
                        or max(abs(hi - lo - cell[6:9])) > tolerance
                    ):
                        continue
                    spans[c.index.paths[found.pop()]] = [start, n]
                    start += n
                    break
            else:
                raise Invalid(f"构件网格与配方不匹配 {part['name']} {start}")
    require(len(spans) == len(c.cells), "缺少构件网格")
    return exterior(
        dict(version=VERSION, nodes=list(c.index.nodes.values()), spans=spans), mesh
    )


def exterior(tree, mesh):
    for p in mesh["parts"]:
        if p["name"].startswith("outer/"):
            node = dict(id="retained", parentId=None, name="原建筑外观", kind="shell")
            return dict(
                tree,
                nodes=[*tree["nodes"], node],
                spans=dict(
                    tree["spans"],
                    retained=[p["first"], len(mesh["indices"]) - p["first"]],
                ),
            )
    return tree


def attach(c, asset):
    m = dict(asset.mesh, components=binding(c, asset.mesh))
    validate(m["components"], len(m["indices"]))
    if any(
        p["name"].split("/")[1] in ("brick", "marble", "black_marble")
        for p in m["parts"]
        if "/" in p["name"]
    ):
        from .composition.surfaces import project_uv

        m["uv0"] = project_uv(m)
    return Asset(m, asset.tool, asset.parameters, asset.version)


def validate(tree, total):
    require(tree["version"] == VERSION, "构件版本不兼容")
    seen = set()
    parents = set()
    for n in tree["nodes"]:
        key, parent = n["id"], n["parentId"]
        require(
            isinstance(key, str)
            and key
            and key not in seen
            and (parent is None or parent in seen and within(key, parent)),
            f"构件父子关系无效，路径 {key!r}，父级 {parent!r}。检查重复编号及所属层级。",
        )
        seen.add(key)
        if parent:
            parents.add(parent)
    require(seen - parents == tree["spans"].keys(), "构件叶节点与网格分区不一致")
    cursor = 0
    for start, n in sorted(tree["spans"].values()):
        require(
            type(start) is int
            and type(n) is int
            and start == cursor
            and n > 0
            and n % 3 == 0,
            "构件索引重复或有缺口",
        )
        cursor += n
    require(cursor == total, "构件未覆盖完整网格")


def mesh_tree(mesh):
    """Provide addressable material regions for independent Mesh-1 objects."""
    if "components" in mesh:
        return mesh["components"]
    nodes = []
    spans = {}
    counter = Counter()
    names = {
        **NAMES,
        "side": "侧板",
        "top": "面板",
        "back": "背板",
        "ring": "灯环",
        "cable": "吊索",
        "cap": "顶盖",
        "rib": "灯肋",
        "hub": "轮毂",
    }
    for i, part in enumerate(mesh["parts"]):
        key = f"part{i + 1}"
        kind = part["name"].rstrip("0123456789")
        counter[kind] += 1
        label = names.get(
            kind, kind if any(ord(c) > 127 for c in kind) else kind + " 分区"
        )
        nodes.append(
            dict(
                id=key, name=label + " " + str(counter[kind]), kind=kind, parentId=None
            )
        )
        spans[key] = [part["first"], part["count"]]
    return dict(version=VERSION, nodes=nodes, spans=spans)
