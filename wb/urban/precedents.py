"""Architecture-Reference-1. Local design guidance, not geometry or dimensions.

Each entry is an original design exercise based on a published precedent.
The URL is attribution only. Retrieval never visits external pages.
"""

from wb.common import canonical, digest

VERSION = "Architecture-Reference-1"

# Different projects may interpret one spatial principle in very different ways.
REFERENCES = (
    (
        "英格兰 King's Mill · 工业采光和动力设施",
        "https://historicengland.org.uk/listing/the-list/list-entry/1433792",
        "大面积连续作业面可采用重复的单向高窗跨取得顶光，长低车间与动力间分开布置。排气竖井宜为无窗收分筒体，不能用有居住楼层的塔楼代替。",
    ),
    (
        "故宫畅音阁 · 多层表演空间",
        "https://www.dpm.org.cn/explore/building/236437.html",
        "面向观众的表演区应留大开口，柱子退到侧面，后部容纳辅助空间。用重檐区分上下台层，避免在前沿设置挡住视线的实墙。",
    ),
    (
        "故宫阅是楼 · 观演对景",
        "https://www.dpm.org.cn/explore/building/236461.html",
        "观看区和展示区分开时，正面隔空相对。侧廊和后场承担通行，注意观众实际朝向与遮蔽。",
    ),
    (
        "比利时和法国的市政钟楼 · 城市公共标志",
        "https://whc.unesco.org/en/list/943/",
        "若市政或商业机构面向广场，低而长的议事厅可与方形或多边形钟楼形成对照。让塔冠高出主脊，入口在广场一面清晰可见。避免让所有建筑都长出塔楼。",
    ),
    (
        "苏州古典园林 · 游线和框景",
        "https://whc.unesco.org/en/list/813",
        "园居、休憩建筑可错落布置厅、亭和低廊，在转折处留出视线穿过的空隙。沿水舒展与向内围合的空间可交替出现。",
    ),
    (
        "皮蒂宫庭院 · 围合与进深",
        "https://www.uffizi.it/en/video/the-courtyard-of-palazzo-pitti",
        "需要礼仪前庭或私密院落时，安排主厅与侧翼围合留白。用通透柱廊或较低门楼标出入口。从上方应能看见庭院。",
    ),
    (
        "亚眠主教座堂 · 主次跨节奏",
        "https://smarthistory.org/amiens/",
        "纵向集会空间可用高而窄的主跨和两条低侧廊表达。从正面能读出主次净高，横向支翼与入口塔群服从空间轴线。",
    ),
    (
        "塞利米耶清真寺 · 集中的穹顶与竖向对比",
        "https://whc.unesco.org/en/list/1366/",
        "大厅可由低到高逐级收拢到中央穹顶，边缘细长塔与大跨度厅体形成尺度对比。仅在宗教与地域吻合时采用宗教构件。",
    ),
    (
        "伊斯法罕聚礼清真寺 · 庭院轴线",
        "https://whc.unesco.org/en/list/1397/",
        "以露天院落组织交通，沿主要轴线用挑高拱廊框定视线，低矮回廊连接各厅。保持院心开放，区分主次对景。",
    ),
    (
        "福建土楼 · 内向型聚居",
        "https://whc.unesco.org/en/list/1113/",
        "防御性或共同居住空间可向内围合，连续外缘与受控入口形成对比。中央留空，注意单个实心圆塔不能表达环院。",
    ),
    (
        "伦敦维多利亚车站列车棚 · 大跨拱肋",
        "https://historicengland.org.uk/listing/the-list/list-entry/1266689",
        "交通、生产或展览等连续大空间按活动流线组织并列拱跨，长向重复的屋面与较低入口厅相接。避免把大跨厅等分成住宅窗格。",
    ),
    (
        "悉尼歌剧院 · 基座与曲面群",
        "https://www.sydneyoperahouse.com/our-story/the-spherical-solution",
        "集会场馆可在统一低基座上，随大小厅构成有方向的壳顶序列。用跨度、朝向和起伏反映内部空间，勿照搬原建筑外形。",
    ),
    (
        "纽约古根海姆博物馆 · 回旋参观",
        "https://www.guggenheim.org/wp-content/uploads/2026/05/260508_VE_VisitorGuide.pdf",
        "需要连续参观时，对比圆厅与线性展翼，入口设在两者交接处。用环带与顶光中心表达聚集空间，外观设计不能证明内部坡道可通行。",
    ),
)


def catalog():
    return {
        key: dict(
            id=key,
            origin="builtin",
            version=VERSION,
            title=title,
            url=url,
            text=f"{title}。设计启发：{idea}",
        )
        for title, url, idea in REFERENCES
        for key in [digest(canonical([VERSION, title, url, idea]))[:18]]
    }
