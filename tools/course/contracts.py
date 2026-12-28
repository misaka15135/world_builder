"""Architecture views and a cross-checkable catalogue of HTTP interactions."""

from .graphics import (
    bodypage,
    chapters,
    e,
    figure,
    lane,
    line,
    note,
    rect,
    svg,
    table,
    text,
)
from .models import api, cases, interfaces, trace

PORTS = [
    (
        "前端工作台",
        "浏览器入口",
        "工作台状态",
        "预览与检查",
        "ui/client.js",
        "ui/main.js",
        "ui/preview.js",
        "会话与命令",
        "投影与选择",
        "三维事件不可直接修改 WIR。项目变化后旧标识和选区必须作废。",
    ),
    (
        "身份与会话",
        "管理员与成员",
        "会话目录",
        "个人服务配置",
        "Accounts",
        "Sessions",
        "Settings",
        "身份核验",
        "工作区注入",
        "浏览器不读取凭据。服务域选择、发送授权和账号身份是三个独立条件。",
    ),
    (
        "项目与版本",
        "共享项目目录",
        "项目会话",
        "源文件与候选",
        "StudioProjects",
        "ProjectSession",
        "Project",
        "独占或只读",
        "提交核对",
        "目录键比对工作室目标，源修订和内容摘要比对候选依据。迁入副本各自保有编辑权。",
    ),
    (
        "资产、知识与技能资源",
        "主机实物库",
        "资源目录",
        "工作区视图",
        "_StudioPin",
        "StudioResources",
        "_WorkspaceLibrary",
        "只读索引",
        "检索与登记",
        "库内资料可见、可外发和当次授权分别判断。登记副本通过内容摘要进入源项目。",
    ),
    (
        "MAS 与任务",
        "应用工作区",
        "任务控制器",
        "执行代理",
        "Workspace",
        "JobController",
        "Task",
        "构建请求",
        "运行与决定",
        "运行号关联本次创作，待答编号只允许采用一次。停止后拒绝迟到的正式写入。",
    ),
    (
        "场景建模与校验",
        "空间规划",
        "实体与几何",
        "场景检查",
        "interior_plan",
        "geometry",
        "scene",
        "约束提案",
        "构建与检查",
        "先固定世界单位、局部框架和可写集合，独立校验后再向项目对象提供候选。",
    ),
    (
        "导出与交付",
        "正式工程",
        "格式适配",
        "交付与回读",
        "Project",
        "ExportService",
        "GLB / OBJ",
        "冻结源修订",
        "编码与验证",
        "工作室经成员下载标识交付，桌面由选择器决定目的地。平台文件不反写参数化能力。",
    ),
]


def topology(n, values):
    label, *fields = values
    a, b, c, sa, sb, sc, u, v, constraint = fields
    shapes = ""
    for i, (name, ident) in enumerate(zip((a, b, c), (sa, sb, sc))):
        x = 81 + i * 249
        shapes += rect(x - 79, 12, 158, 77, "#eef7f6", 4)
        shapes += text(x, 41, name, 14, bold=True, limit=148) + text(
            x, 66, ident, 12, limit=148
        )
        if i:
            shapes += line(x - 170, 55, x - 80, 55) + text(
                x - 125, 44, u if i == 1 else v, 12, limit=86
            )
    return figure(
        f"图 {n}.1　{label}的协作关系。标注为逻辑数据方向，不代表进程数。",
        svg(100, shapes),
    ) + note("接口不变量", constraint)


def kind(schema):
    t = schema.get("type", schema.get("$ref", "").split("/")[-1])
    if "anyOf" in schema:
        return " 或 ".join(kind(x) for x in schema["anyOf"])
    if "enum" in schema:
        return " / ".join(str(x) for x in schema["enum"])
    return t or "JSON"


def limits(schema):
    r = []
    for k, word in [
        ("minimum", "下界"),
        ("maximum", "上界"),
        ("minLength", "最短"),
        ("maxLength", "最长"),
        ("pattern", "匹配"),
        ("default", "默认"),
    ]:
        if k in schema:
            r.append(word + " " + str(schema[k]))
    if schema.get("writeOnly"):
        r.append("仅写入")
    if schema.get("additionalProperties") is True:
        r.append("键由业务层校验")
    return "，".join(r) or "按业务条件核对"


def parameters(op, schemas):
    rows = []
    for p in op.get("parameters", []):
        if p["name"] == "X-WB-Context":
            continue
        rows.append((p["name"], p["in"], kind(p["schema"]), limits(p["schema"])))
    content = op.get("requestBody", {}).get("content", {})
    if "application/zip" in content:
        rows.append(
            ("ZIP 包", "必传", "二进制", "256 MiB，展开后 512 MiB，最多 4096 个文件")
        )
    if "application/json" in content:
        ident = content["application/json"]["schema"]["$ref"].split("/")[-1]
        spec = schemas[ident]
        for field, s in spec["properties"].items():
            rows.append(
                (
                    field,
                    "必填" if field in spec.get("required", []) else "可选",
                    kind(s),
                    limits(s),
                )
            )
        if not rows:
            rows = [("空对象", "必传", ident, "提交 {}，不接收未声明的字段")]
    return rows


def architecture():
    def enrich(i, title, html):
        if 6 <= i <= 12:
            html = topology(i + 1, PORTS[i - 6]) + html
        return html

    yield from chapters("architecture.md", "A　/　结构与部署", extra=enrich)
    yield from chapters("client.md", "B　/　内容设计与交互导航", prefix="B")
    allcases = {c.code: c for c in cases()}
    refs = trace()
    data = api()
    h = """<h3>工作区选择与登录会话</h3><p>客户端从同源加载工作台。工作室先读取公开能力，再提交登录请求。成功后从会话响应取得 X-WB-Context，随受保护的业务命令传回。账号票据决定谁在操作，工作区标识决定浏览器正针对哪次选择操作。无论两次选择指向同一目录还是内容相同的不同目录，重新选择都会产生新标识。</p>"""
    h += lane(
        "图 C.1　项目切换中的请求关联",
        ["登录取得票据", "读取会话标识", "选择共享项目", "核对新标识", "用新标识提交"],
    )
    h += """<p>服务端先认证，再接收请求体。进入成员工作区互斥区后复查票据和选择标识，执行业务命令并记录结果使用的标识。只有初始会话查询可省略此头。信息探测、登录与退出不依赖项目选择。客户端读取完整响应时若发现请求所针对的标识已经改变，丢弃迟到结果。旧标签页须重新读取正式状态。</p>"""
    h += table(
        ("响应", "责任", "客户端处置"),
        [
            (
                "200",
                "HTTP 操作已完成",
                "任务的接收回执仍需结合运行终态，不能据此认定模型已经生成。",
            ),
            (
                "400 / 422",
                "消息无法解码或契约不接受",
                "校正请求并检查客户端版本，不追加同形重试。",
            ),
            (
                "401 / 403",
                "认证、主机或来源不满足",
                "先确认入口和账号，避免把模型服务错误当作工作室登录失败。",
            ),
            (
                "409",
                "业务前置条件变更",
                "查看当前项目、选择标识、编辑权、运行号及候选基准。",
            ),
            (
                "413 / 415",
                "长度或媒体类型不符合约定",
                "核对普通 JSON、资料正文与源包三种边界。",
            ),
            (
                "503 / 500",
                "文件、主机服务或内部异常",
                "先查正式版本和运行状态，由管理员查验主机，避免重复计费。",
            ),
        ],
    )
    h += note(
        "版本边界",
        "WB HTTP v1 和 Studio-1 的具体请求体由两份 OpenAPI 快照给出。下列逐项给出业务含义。请求头、来源校验和通用错误按本文合并说明。",
    )
    yield bodypage("C　接口目录与公共交互协议", h, tag="C　/　应用协议", fixed=True)
    for i, (key, row) in enumerate(interfaces().items(), 1):
        uc, label, permission, path, method, inp, out, fail = row
        url, verb, op, schemas, modes = data[key]
        c = allcases[uc]
        code = f"C{i:02}"
        h = f"<p class='mono'>{verb.upper()}　{e(url)}　 ·　{e(key)}</p>"
        h += lane(f"图 {code}.1　服务责任的定位路径", [c.view, key, method, c.entity])
        h += note("访问条件", permission)
        h += "<h3>请求语义与约束</h3><p>" + e(inp) + "</p>"
        rows = parameters(op, schemas)
        if rows:
            h += table(("名称", "位置或要求", "取值", "约束"), rows)
        else:
            h += "<p class='dim'>该读取操作没有附加业务参数，由当前请求环境决定读取范围。</p>"
        h += (
            "<h3>返回结果与界面消费</h3><p>"
            + e(out)
            + "</p>"
            + note("异常与恢复", fail, True)
        )
        h += table(
            ("设计追踪", "实现与核查"),
            [
                ("职责", c.group + "　/　" + c.goal),
                ("实现入口", path + "　·　" + method),
                ("关联检查", refs["R" + c.number][2]),
                ("验收焦点", c.acceptance),
            ],
            "short",
        )
        yield bodypage(
            code + "　" + label,
            h,
            tag=f"协议操作　 /　 {uc}　 /　 {'、'.join(modes)}",
            fixed=True,
        )
