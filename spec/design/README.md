# World Builder 课程版设计文档

**C2　｜　WIR-C2　｜　Preview-1　｜　2026 年 12 月 19 日**

## 1　四份规约

| 文档 | 组织方式 | 阅读与编辑 |
|---|---|---|
| 需求规约 | 两轮迭代、调研、外部接口、总体与子系统用例、事件流、质量与其他要求 | [PDF](../requirement_spec.pdf) · [HTML](../requirement_spec.html) · [Markdown](../requirement_spec.md) |
| 需求分析规约 | 系统范围与流程，功能、数据和行为建模，非功能指标与运行环境 | [PDF](../requirement_analysis_spec.pdf) · [HTML](../requirement_analysis_spec.html) · [Markdown](../requirement_analysis_spec.md) |
| 概要设计规约 | 两层体系结构，系统内外接口、界面、数据实体与关系、错误处理 | [PDF](outline_design_spec.pdf) · [HTML](outline_design_spec.html) · [Markdown](outline_design_spec.md) |
| 详细设计规约 | 软件体系结构、服务功能与接口、子系统设计类与共享领域类 | [PDF](detailed_design_spec.pdf) · [HTML](detailed_design_spec.html) · [Markdown](detailed_design_spec.md) |

四份规约按《旅途印济》对应文件分册。保留修订历史和章节顺序，未取得的评审、批准和签字信息以横线表示。详细设计第 3 章沿用服务划分的章节位置。实际部署为单机模块化应用，模型、网页、Blender 和显示均在适配边界处理。数据库设计描述正式文件和项目库的逻辑结构，片段索引可重建。

## 2　工程专题

| 专题 | 实现时的关注点 |
|---|---|
| [01　多智能体协作](01-mas.md) | A–F 分工、递归 E 的委派、任务书、父子回执、共享边界、部分返工与限额 |
| [02　WIR 世界源文件](02-wir.md) | 层级、关系、占用、形状来源、细节、摘要、提交和重开 |
| [03　Unity 静态交付](03-export.md) | 正式输入、局部坐标变换、材质和资源、文件读回与平台验收 |
| [04　模型配置与技能验证](04-agent-config.md) | 单连接、角色上下文、检索权限、内置工具、样件证据和参数复验 |
| [05　独立预览与图形学接口](05-preview.md) | 只读网格、材质、相机、拾取和失效事件，离线替身与独立测量 |
| [图形目录](../image/analysis/index.md) | 按规约、用例和职责定位可编辑图源及其 SVG |
| [工具与重建](../tool_list.md) | 工作台、Blender、Unity、离线预览检查和规约生成环境 |

## 3　职责与依赖

| 范围 | 类型 | 不变量 |
|---|---|---|
| S1 工作台与项目 | Workbench、Project、ProjectFile、Candidate、PreviewAdapter、PreviewPort（接口） | 正式场景只有一个提交入口。显示模块只接收快照。 |
| S2 知识与技能 | KnowledgeBase、WebSearch、SkillLibrary、StyleSkill | 证据、规则和适用条件可以追查。停用技能不破坏旧网格。 |
| S3 智能创作 | CreationFlow、SkillStudy、Agent、ModelClient | 任务树由本地程序维护，角色只提交职责内的建议与回执。 |
| S4 建模与交付 | AssetLibrary、BlenderBuilder、GlbExporter | 资产内容不可变。导出不依赖生成或绘制。 |
| 共享领域模型 | Scene、SceneObject、Asset、SceneCheck | 空间、对象身份与约束按同一正式数据解释。 |

共有 20 个类及一个预览接口。A 至 F 共用 Agent 类型。父子任务树记录设计责任，对象树记录变换继承，引用图记录资源与跨对象关系。三者的节点数及层级可以不同。

## 4　从专业模块独立开始

1. 图形学开发可直接加载[正式快照](fixtures/preview-formal.json)和[候选快照](fixtures/preview-candidate.json)，运行[数值检查](fixtures/check_preview.py)。不需要模型、项目目录、Blender、Unity 或真实工作台。
2. 创作开发可先按 [E 任务书](01-mas.md#brief)模拟四个实例，验证父子写集、撤销、迟到回执与局部合并。审查不使用帧缓冲。
3. 场景开发以真实 WIR 及其资源做重开和导出。预览样例只验证投影协议，缺少完整编辑语义，不可替代正式项目。
4. 集成验收按需求分析第 3.5 节的 T01–T10 执行。静态资源、合成回执和真实服务结果分别记录。
