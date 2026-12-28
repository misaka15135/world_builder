# World Builder 软件工程工作产物

当前交付见 [C2.121 工程档案](../edition/README.md)。本目录和 [C2.120 工作室档案](../studio/README.md) 保留历史基线及其验证范围。

C2.110　2026-12-27　WIR-C2　HTTP v1　Preview-1 / PreviewDelta-1　GLB 2.0　OBJ-1

[C2.110 里程碑说明](milestone-c2-110.md)介绍本版操作和验收范围。C2.109 的[自然语言建模与连续修改实测](experience-c2-109.md)记录场景对照、修改范围、等待时间、回归与限制。配置和交接见[操作手册](delivery.md)。下表四册和[基线验证报告](verification.md)保留 C2.108 记录。过程文档另有[离线阅读版](index.html)。

| 工作产品 | 阅读 | 可编辑源 |
|---|---|---|
| WB-SRS 需求规约 | [PDF](../requirement_spec.pdf) · [HTML](../requirement_spec.html) | [Markdown](../requirement_spec.md) |
| WB-RAM 需求分析规约 | [PDF](../requirement_analysis_spec.pdf) · [HTML](../requirement_analysis_spec.html) | [Markdown](../requirement_analysis_spec.md) |
| WB-HLD 概要设计规约 | [PDF](../design/outline_design_spec.pdf) · [HTML](../design/outline_design_spec.html) | [Markdown](../design/outline_design_spec.md) |
| WB-SDS 详细设计规约 | [PDF](../design/detailed_design_spec.pdf) · [HTML](../design/detailed_design_spec.html) | [Markdown](../design/detailed_design_spec.md) |

## 从需求到维护

| 阶段 | 工作产物与使用方式 |
|---|---|
| 课程方法、计划和质量控制 | [课程材料对照](course.md) · [增量计划、风险与评审](management.md) |
| 需求获取和协商 | [来源、场景、质量功能展开、冲突和访谈提纲](elicitation.md) · 需求规约第 3 至 7 章 |
| 需求分析与建模 | 分析规约第 2 至 6 章 · 用例、活动、类、状态、顺序和导航模型 |
| 概要设计与详细设计 | [设计索引](../design/README.md) · [可编辑图源](../image/v108/plantuml) · [接口契约](../openapi.json) · 详设第 3.5 节界面内容与生命周期 |
| 编码 | [工作台前端](../../ui/main.js) · [HTTP 接入](../../wb/http/api.py) · [应用服务](../../wb/application/workbench.py) · [正式项目](../../wb/project.py) · [创作调度](../../wb/tasks.py) |
| 单元、集成与系统测试 | [测试设计和复现](testing.md) · [执行结果和缺陷复测](verification.md) · [原始对照摘要](evidence) |
| 验收 | [23 项需求追踪](trace.md) · [12 个验收场景和签署表](acceptance.md) |
| 交付与维护 | [安装、配置、使用和构建](delivery.md) · [备份、升级、回退与变更](maintenance.md) |

## 建议演示顺序

打开研究室，点选第二盏灯，说明对象和网格的区别。以 R08 为例，从分析泳道图追踪到 Scene.diff 和局改测试。检查在正式稿、候选、接受后重开时的差异，最后对比两种导出格式的 Blender 读回结果。若现场不调用模型，可用测试回放验证局改，把实时生成和观感评分留给授权后的验收。

代码和测试链接以完整仓库为准。便携版中的运行资源由程序加载，独立的文档目录可离线阅读。旧版本的四册已按 .c2-107.md 后缀就地存档，按其原始适用版本解读。
