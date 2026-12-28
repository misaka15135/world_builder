"""Use case analysis, boundary/control/entity cards and interaction views."""

from .graphics import (
    bodypage,
    cards,
    chapters,
    e,
    figure,
    lane,
    line,
    md,
    note,
    rect,
    sequence,
    svg,
    table,
    text,
)
from .models import cases, interfaces, quality, trace

# Alternate links are semantic, not aliases of operation ids.
LINKS = [
    (
        "13 17",
        "05 08 12",
        "个人能力是创作的前提，部署者决定可用服务。域名约束与个人许可须同时成立。",
    ),
    (
        "14 16",
        "01 08 14",
        "空项目从目录开始。迁入既有源包时还需检查引用闭合，项目号不能用标题替代。",
    ),
    (
        "08 19",
        "07 09",
        "投影允许定位部件，审查者还需按房间或楼层核对实体。选择操作本身不改变层级。",
    ),
    (
        "08 15",
        "01 02 13 15",
        "局部编辑形成候选，正式写回受项目占用关系制约。交接要等待本次决定结束。",
    ),
    (
        "06 20",
        "03 05",
        "同一资料可支持多项技能。删除或更换来源后须分别判断试样证据与引用授权。",
    ),
    (
        "05 09",
        "03 06",
        "可复用能力依赖明确参数和证据。技能试验和正式登记分别决定可试用与能否入库。",
    ),
    (
        "12 18",
        "06 15 16",
        "生成在需要时展开分室与专项复核。运行中的待答问题先由任务发起者处理。",
    ),
    (
        "03 04",
        "02 09 15",
        "选中目标只是定位，修改范围还要受起点版本与组件边界约束，最终决定另行提交。",
    ),
    (
        "06 20",
        "03 05",
        "试样用于验证候选实物，登记后才能在外部工程中稳定引用。来源许可不能从可见性推断。",
    ),
    (
        "04 16",
        "01 04 08",
        "接收者需要可继续创作时应取得正式源包。平台几何仅供既定格式的使用与复查。",
    ),
    (
        "09 20",
        "01 08",
        "接入原库与内部共享目录有不同的写入约束。实际使用的依赖应固化在工程中。",
    ),
    (
        "07 19",
        "02 06 16",
        "空间的可行性由外壳、开口、交通与室内实物共同决定。应保留可否决的试建。",
    ),
    (
        "01 17",
        "05 10 12",
        "管理端签发身份，用户端建立会话。服务凭据继续按身份与域分开，不由账号密码代替。",
    ),
    ("02 15", "01 13", "先读目录再决定查看还是编辑，列表快照不能直接充当写入许可。"),
    (
        "04 18",
        "02 13 15",
        "任务和候选均可能阻止主动交接。运行结束、决定完成、编辑权释放是三个可区分的事件。",
    ),
    (
        "02 10",
        "01 04 14",
        "迁移保留源数据引用。发布到其他平台有独立的转换能力限制，不能反推可恢复的源对象。",
    ),
    (
        "11 13",
        "10 11 12",
        "部署者设置运行边界并维护身份。重新启动后重新验证会话，旧账号数据和编辑状态分开处理。",
    ),
    (
        "04 07",
        "05 06 15",
        "进度恢复以任务身份为准。运行完成可能只产生候选，是否写回由另一个明确的决定负责。",
    ),
    (
        "03 12",
        "07 09 16",
        "逐层审查依赖可定位的空间事实，先检查开口和通行，再统计有证据的实际座位。",
    ),
    (
        "05 11",
        "03 05 13",
        "资料、技能与实物共用检索入口，使用时分别核对有效依据、个人许可和项目副本。",
    ),
]


def swim(c):
    shapes = ""
    for i, role in enumerate([c.actor, c.view, c.control, c.entity]):
        x = 165 * i
        shapes += rect(x + 2, 1, 161, 272, ("#f4f8fa", "#eaf4f3")[i % 2], 1, "none")
        shapes += rect(x + 2, 1, 161, 32, "#1e4557", 1, "none")
        shapes += text(x + 82, 22, role, 13, "white", True, 150)
    for j, (i, action) in enumerate(zip([0, 1, 2, 3, 1], c.messages)):
        x, y = i * 165 + 82, 60 + j * 48
        if j:
            px = ((j - 1) if j != 4 else 3) * 165 + 82
            direction = 1 if x > px else -1
            shapes += f'<path d="M{px} {y - 31}v14l{x - px - direction * 6} 0" stroke="#568583" stroke-width="1.5" fill="none"/>'
            shapes += line(x - direction * 7, y - 17, x, y - 17)
        shapes += rect(x - 78, y - 15, 156, 31, "white", 9, "#609993")
        shapes += text(x, y + 5, action, 13, limit=147)
    return figure(
        f"图 {c.number}.1　按参与对象划分的活动流。实体栏记录数据发生的变化或核对点。",
        svg(276, shapes),
    )


def bce(c):
    shapes = ""
    for i, (role, name, feature) in enumerate(
        [
            ("boundary", c.view, c.messages[0]),
            ("control", c.control, c.actions),
            ("entity", c.entity, c.fields),
        ]
    ):
        x = i * 235 + 95
        if i:
            shapes += line(x - 142, 52, x - 95, 52)
        shapes += rect(x - 93, 3, 186, 117, "#f2f7f7", 2)
        shapes += text(x, 26, "«" + role + "»", 14, "#146762", True)
        shapes += text(x, 50, name, 15, bold=True, limit=171)
        shapes += line(x - 93, 63, x + 93, 63, False, False)
        fields = feature.split("、")
        mid = (len(fields) + 1) // 2
        for j, row in enumerate([fields[:mid], fields[mid:]]):
            shapes += text(x, 86 + j * 21, "、".join(row), 12, limit=175)
    return figure(
        f"图 {c.number}.2　边界、控制与实体。箭头表示业务协作方向，分析类不限定实现语言。",
        svg(124, shapes),
    )


def analysis():
    from .uml import analysis_models

    yield from chapters("analysis.md", "A　/　跨用例模型", extra=analysis_models)
    refs, qs, specs = trace(), quality(), interfaces()
    allcases = cases()
    for c, (related, limits, why) in zip(allcases, LINKS):
        i = c.number
        name = f"{c.code}　{c.name}"
        key = "R" + i
        title = f"{key}　 /　 {c.group}"
        _, trigger, flow, exceptions, post = c.subsections
        h = cards([("发起角色", c.actor), ("交互入口", c.view), ("目标结果", c.goal)])
        h += "<h3>1　事件来源与系统响应</h3>" + md(trigger) + swim(c)
        h += "<h3>主成功情形的检查点</h3>" + md(flow)
        yield bodypage(name, h, tag=title + "　/　活动", fixed=True)

        h = bce(c) + "<h3>2　职责与协作者卡片</h3>"
        h += table(
            ("对象", "承担的职责", "协作对象或证据"),
            [
                (
                    c.view,
                    c.messages[0] + "，反馈" + c.states[-1],
                    c.actor + "、" + c.control,
                ),
                (c.control, c.actions, c.peer),
                (c.entity, c.fields, c.control),
            ],
            "short",
        )
        h += note("存在依赖与所有权", c.ownership)
        h += "<h3>数据边界与相邻用例</h3>" + cards(
            [("关联 " + u, allcases[int(u) - 1].name) for u in related.split()]
        )
        h += f"<p>{e(why)}</p><p>{e(c.guard)}</p>"
        h += table(
            ("质量项", "在此协作中需要复核的条件"),
            [(f"N{x}　{qs['N' + x][0]}", qs["N" + x][1]) for x in limits.split()],
            "short",
        )
        yield bodypage(name + "的分析类", h, "", title + "　/　静态结构", True)

        h = sequence(c) + "<h3>3　消息与控制条件</h3>"
        h += note("协作目标", c.goal + "。" + why)
        direct = [
            (k, r[1], r[6].split("。")[0]) for k, r in specs.items() if r[0] == c.code
        ]
        if not direct and c.code != "UC17":
            names = {
                "UC08": ["state", "start", "accept"],
                "UC12": ["start", "status", "confirm"],
                "UC19": ["state", "status"],
            }[c.code]
            direct = [(k, specs[k][1], specs[k][6].split("。")[0]) for k in names]
        if direct:
            h += table(("协议操作", "职责", "可观察的响应"), direct)
        else:
            h += table(
                ("主机命令", "运行条件和输出"),
                [
                    ("add-user", "输入两次不可回显的密码，成功后核对新账号。"),
                    ("disable-user", "停用记录保留，随后登录应失败。"),
                    ("reset-password", "保留原账号标识，替换口令并重新启用。"),
                    ("serve", "独占服务根并使用指定地址启动。"),
                ],
            )
        h += "<h3>完成后的可观察结果</h3>" + md(post)
        h += note("反例检验", c.negative, True)
        yield bodypage(name + "的消息顺序", h, "", title + "　/　动态协作", True)

        h = lane(f"图 {i}.4　典型状态轨迹。允许从中间节点因异常而退出。", c.states)
        h += "<h3>4　替代路径与失败分支</h3>" + md(exceptions)
        h += note("判断依据", c.guard)
        h += "<h3>验证模型的可执行入口</h3>"
        h += table(
            ("核对点", "观察或操作"),
            [
                ("AT" + i, c.acceptance),
                ("实现锚点", c.path),
                ("代表检查", refs[key][2]),
            ],
            "short",
        )
        h += f"<p class='caption'>用例与检查为多对多关系。此处的代表检查仅指向部分可执行条件，完整验收仍需观察{e(c.entity)}并对照 R{i} 的后置条件。</p>"
        yield bodypage(name + "的状态与分支", h, "", title + "　/　行为验证", True)
