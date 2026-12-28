"""Ownership, associations, decision guards and workflow transitions for Studio-1."""

from .graphics import figure, line, rect, svg, text


def relations(caption, rows):
    shapes = ""
    for i, (left, a, relation, b, right, kind) in enumerate(rows):
        y = 32 + i * 66
        shapes += rect(3, y - 25, 176, 50) + rect(481, y - 25, 176, 50, "#eef3f7")
        shapes += text(91, y + 4, left, 14, bold=True, limit=165) + text(
            569, y + 4, right, 14, bold=True, limit=165
        )
        shapes += line(179, y, 481, y, False, False)
        if kind:
            fill = "#216e69" if kind == "owns" else "white"
            shapes += (
                f'<path d="M179 {y}l11 -6 11 6 -11 6z" fill="{fill}" stroke="#216e69"/>'
            )
        shapes += text(220, y + 16, a, 12) + text(444, y + 16, b, 12)
        shapes += text(330, y - 8, relation, 13, "#126861", limit=230)
    return figure(caption, svg(len(rows) * 66, shapes))


def transitions(caption, items):
    shapes = ""
    for i, (start, label, end) in enumerate(items):
        y = 27 + 55 * i
        shapes += rect(5, y - 20, 139, 40, "#f3f6f8", 18) + rect(
            516, y - 20, 139, 40, "#e3f3ef", 18
        )
        shapes += text(74, y + 5, start, 13, bold=True, limit=126) + text(
            586, y + 5, end, 13, bold=True, limit=126
        )
        shapes += line(145, y, 515, y) + text(
            330, y - 7, label, 13, "#125c61", limit=355
        )
    return figure(caption, svg(55 * len(items), shapes))


def analysis_models(i, title, body):
    if i == 1:
        model = relations(
            "图 A02.1　领域关联。两端数字为对端一个实例可关联的数量。实心菱形表示组成，空心菱形表示聚合。",
            [
                ("工作室", "1", "聚合正式项目", "0..*", "项目", "aggregate"),
                ("项目", "1", "具有正式来源", "1", "当前清单", "owns"),
                ("正式场景", "1", "包含", "1..*", "对象节点", "owns"),
                ("账号", "1", "当前有效登录", "0..1", "成员会话", ""),
                ("成员会话", "0..1", "持有编辑权", "0..1", "项目", ""),
                ("成员工作区", "1", "当前活动流程", "0..1", "运行任务", "owns"),
                ("运行任务", "1", "当前等待的问题", "0..1", "待定问题", "owns"),
            ],
        )
    elif i == 4:
        model = transitions(
            "图 A05.1　工作区状态转换。中括号列出事件发生时需满足的条件，斜线后为动作。",
            [
                ("已登录", "打开 [仅查看] / 读取正式修订", "只读"),
                ("只读", "申请 [空闲] / 登记持有者并重读", "可编辑"),
                ("可编辑", "发起 [范围有效] / 创建运行号", "任务在途"),
                ("任务在途", "询问 / 保持运行号并分配问题号", "等待决定"),
                ("等待决定", "确认 [问题号匹配] / 消费决定", "任务在途"),
                ("任务在途", "完成 [形成提案] / 展示差异", "候选待决"),
                ("候选待决", "接受 [基准匹配] / 保存并登记修订", "可编辑"),
                ("候选待决", "放弃 / 清空候选与前驱", "可编辑"),
                ("可编辑", "交接 [无任务及候选] / 释放占用", "只读"),
            ],
        )
    elif i == 8:
        model = relations(
            "图 A09.1　复用依赖。项目内副本按工程独立存在。",
            [
                ("工作室", "1", "保存与维护", "1", "资源目录", "owns"),
                ("资源目录", "1", "登记", "0..*", "资料来源", "aggregate"),
                ("成员工作区", "1", "本次访问授权", "0..1", "资源视图", "owns"),
                ("资料来源", "0..*", "提供验证依据", "0..*", "技能记录", ""),
                ("项目", "1", "独立持有", "0..*", "源资产副本", "owns"),
                ("场景对象", "0..*", "通过摘要引用", "0..*", "源资产副本", ""),
            ],
        )
    else:
        return body
    return model + body


def implementation_models(i, title, body):
    if i == 0:
        model = relations(
            "图 S01.1　服务运行时对象。实心菱形表示负责整个生命周期，空心菱形表示聚合，无菱形表示可解除的关联。",
            [
                ("Studio", "1", "sessions", "1", "Sessions", "owns"),
                ("Studio", "1", "resources", "1", "StudioResources", "owns"),
                ("Studio", "1", "projects", "1", "StudioProjects", "owns"),
                ("StudioProjects", "1", "entries", "0..*", "ProjectEntry", "aggregate"),
                ("ProjectEntry", "0..1", "writer", "0..1", "Member", ""),
                ("Member", "1", "workspace", "1", "Workspace", "owns"),
                ("Workspace", "1", "jobs", "1", "JobController", "owns"),
                ("Workspace", "1", "projects", "1", "ProjectSession", "owns"),
            ],
        )
    elif i == 3:
        model = transitions(
            "图 S04.1　切换协议与局部回滚。原工作区只有在加载成功后才切换。",
            [
                ("原工作区", "select [存在未决候选] / 拒绝", "原工作区"),
                ("原工作区", "claim [本人或空闲] / 占用目标", "正在装载"),
                ("原工作区", "claim [已有他人] / 保持旧关系", "原工作区"),
                ("正在装载", "open [场景失败] / 撤销新增占用", "原工作区"),
                ("正在装载", "open [场景有效、库失败] / 提示", "受限工作区"),
                ("正在装载", "open [成功] / 轮换选择并释放旧占用", "新工作区"),
            ],
        )
    else:
        return body
    return model + body
