# World Builder C2.121 软件工程档案

C2.121 将浏览器工作台保留为界面层。工作室主机运行四个子系统，成员共享项目、资产、资料和技能。一个项目同时只有一名编辑者。模型设置和凭据按成员隔离。当前版本的课程规约以本目录及其 Word、PDF 成品为准。早期的 C2.119 和 C2.120 档案用于追查历史决策。

## 四册规约

| 工作产品 | 正文与可维护的设计源 | 查阅重点 |
|---|---|---|
| 需求规约 | [正文](req.md) | 调研、八个用例的事件流、边界和验收条件 |
| 需求分析规约 | [正文](analysis.md) | 场景、潜在类、活动图、泳道图、对象状态、顺序和追踪 |
| 概要设计规约 | [正文](arch.md) · [2.3 接口](interfaces.md) · [2.6 数据库](data.md) | 部署与软件结构、界面、接口、存储与恢复 |
| 详细设计规约 | [正文](detail.md) | 实现类、数据、方法、调用关系及异常 |

[迭代计划与跟踪表](plan.md) 贯穿需求获取、分析、设计、编码、测试、交付和维护。[工作室运维手册](../studio/operations.md) 给出本机试用和局域网部署步骤。WIR-C2 是源工程，采用米、弧度和东、北、上的右手坐标。GLB 2.0 是 Y 向上、负 Z 向北的静态派生文件。OBJ-1 为世界空间三角网格，不能还原工程编辑历史。

## 用例、接口和代码

| 所属子系统 | 用例 | 应用服务 | API v2 资源 |
|---|---|---|---|
| 用户管理 | UC01 登录与个人设置 | [UserManagement](../../wb/application/user_management.py) | session、settings |
| 项目管理 | UC02 管理项目，UC03 交付成果 | [ProjectManagement](../../wb/application/project_management.py) | projects、delivery |
| 场景创作 | UC04 生成场景，UC05 修改场景 | [SceneCreation](../../wb/application/scene_creation.py) | scene、jobs |
| 资源管理 | UC06 管理资料，UC07 验证技能，UC08 管理资产 | [ResourceManagement](../../wb/application/resource_management.py) | resources、sources、skills、assets |

[工作室契约](../studio/openapi.json) 有 10 条路径和 16 项方法与路径组合。[桌面契约](../openapi.json) 复用其中 12 项。操作内的 action 字段受请求模型约束。旧版程序通过兼容路由调用同一工作区，遗留接口不计入 v2。旧口径详见 [C2.120 快照](../studio/legacy/)。

[工作区](../../wb/application/workbench.py) 在服务装配时检查重复操作，调用时统一判断任务忙态和编辑权，按需刷新正式稿。场景接受通过项目管理写入，技能验证复用任务控制器。新增操作时同时调整所属服务、HTTP 类型、界面请求和相关测试。可从 [工作区边界测试](../../tests/unit/test_workspace_boundaries.py) 与 [接口系统测试](../../tests/system/test_http_v2.py) 开始核对。

## 建模和排版

[models](models/) 含 PlantUML 模型及公共样式。software.puml 用 Graphviz DOT 描述结构。其余图使用 UML 用例、活动、泳道、类、状态、顺序、部署和实体关系表示法。图形由工具计算布局。Word 中插入渲染结果，修改模型后可重新输出。[screens](screens/) 保存 Chrome 实际界面，任务流程截图使用固定模型回复，地标来自既有工程，详见概要设计第 2.4 节。

四个模板仍由提供者保管。三个旧版 DOC 使用独立 Word 实例转为工作副本，DOCX 原样复制后填入正文。各册保留原页面、题名样式和修订栏项目，需求分析和概要设计使用 Word 目录域。学生姓名、评审时间、批准和签字栏留给实际责任人。

在项目根目录运行下列检查。Word 出版另需要已安装的 Microsoft Word、Chrome、Java、PlantUML 1.2025.4、Python 的 python-docx、Pillow、pywin32 与 Playwright。使用已安装 Microsoft YaHei 和华文楷体的 Windows 环境。运行环境变量 WB_TEMPLATES 指向四个原始模板所在目录，PLANTUML_JAR 指向本地 jar 文件。若文档用的 Python 与项目虚拟环境不同，可用 WB_DOC_PYTHON 指定。

```powershell
.venv/Scripts/python.exe -X utf8 -m tools.api_contract --check
.venv/Scripts/python.exe -X utf8 -m tools.edition.check --check
.venv/Scripts/python.exe -X utf8 -m tools.edition.publish
```

成品写入 dist 下版本号带 specs 的目录。正文中的双中括号记录图源及题名，由出版脚本替换。交付检查包括 Word 域、图片链接、图数、文件完整性和 PDF 页数，另需翻看导出页面判定排版质量。
