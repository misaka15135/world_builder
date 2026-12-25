# World Builder 课程版设计文档

**C2.53　｜　WIR-C2　｜　Preview-1　｜　2026 年 12 月 25 日**

## 1　四份规约

本轮以 Markdown 为准。HTML 与 PDF 为历史发布副本，最终发布时再生成。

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
| [室内设计](26-interior-precedents.md) | 案例依据、逐层分配、通行与家具复核 |
| [陈设和街道验收](27-furniture-and-mobility.md) | 入口、方向、数量、局部修改及时代判断 |
| [室内关系与非建筑用地](28-room-relations-and-open-land.md) | 实物关系复核、成片空地、纯自然地形与限制 |
| [人数、陈设位置和露天作业区](29-occupancy-and-finishes.md) | 服务量、实物计数、追加靠墙、材质深浅与作业场地 |
| [滨水设施、村落与狭浅室内](30-waterfront-and-settlements.md) | 岸线、泊位、村落组团、步行干支路、可用净区及恢复候选 |
| [重点建筑剖面、共同选址与室内作业区](31-sections-and-activity.md) | 主跨与屋面、观演朝向、工作台附具和空间冲突恢复 |
| [地表分区、跨河设施与室内分室](32-land-regions.md) | 山地田面、局部景观修改、两岸选址、建筑形体与室内具名空间 |
| [分室、步道与聚落地形](33-rooms-trails-and-villages.md) | 分隔调整、区域步道、湿地浅池、坡地村落及建造技术依据 |
| [有顶作业空间、露天场地与聚落](34-covered-work-and-land.md) | 敞棚净区与工位、围护和入口、独立场地修改、乡村宅地间距 |
| [种植形态与室内成排布置](35-planting-and-indoor-rows.md) | 聚落尺度、藤架与灌木、单行校验、成批增设陈设与减量 |
| [建筑外露机构、室内工位和露天作业场](36-functional-assemblies.md) | 动力装置与外廓、可编辑机械、料堆、路网备选与组内改色核验 |
| [围合聚落、生产设施与多房间修改](37-process-sites.md) | 公共中心、炉窑、水轮退水、叶片材质与逐室增设 |
| [临水用地、室内前后分区与按范围修改](38-banks-and-depth.md) | 岸边选址、种植地穿行、按活动试排、住宅去重与逐件增设 |
| [梯级农地、架空仓室与入口布置](39-contours-and-entries.md) | 梯田、通风仓室、外梯净空、入口预留及组件复核 |
| [工作台工序、实物核查与固定视图](40-work-surfaces.md) | 台面工具与在制件、工序核对、固定视角与评分 |
| [沿街首层、顶部采光与分室容量](41-frontage.md) | 商铺、住宅和生产空间的首层与屋面，展柜视线和同名房间计数 |
| [沿街地块、逐户建造与街道取景](42-street-block.md) | 道路纵坡、两侧独立设计、逐户配方与近景证据 |
| [街区内的分室建筑与楼间步廊](43-district-program.md) | 功能归属、分区体量选择、地标构件、候厅与近景核验 |
| [分栋建筑的楼间步廊与入口前场](44-skywalk.md) | 跨栋顺序、门洞、分楼入口与净区复核 |
| [工位试排、台面工序与分室修改](45-stations.md) | 可行阵列、逐台用途、材料收纳、局部数量和操作视点 |
| [乡建地标、坡地宅基与两岸渡运](46-farmsteads.md) | 旅舍与农舍用途、两岸栈台、宅基标高和局改 |
| [内河渡运、溪谷分区和林下步道](47-passage-and-watershed.md) | 指定岸向、静态船位、河滩地表和步道取景 |
| [沿街营业厅、后巷作业与共岸容量](48-street-life.md) | 临街用途、专用设备、后院、住宅恢复与两岸联合容量 |
| [沿街工序、斜向街面与同机位光照](49-trade-and-street-path.md) | 营业工序复核、斜街、街角休憩与固定日照对照 |
| [开放店铺复案、分室恢复与独栋前场](50-shop-program.md) | 通用工位、样品轮廓、组合卫浴与入口附体 |
| [坡街、门前设施与店内实物](51-graded-streets.md) | 纵坡、分户引文、坡侧台地、入口铺装和营业工位 |
| [街道方位、商品造型与多排步廊](52-bearings-and-exhibits.md) | 世界坐标复核、分层商品轮廓、架空连接分排与室内任务归属 |
| [自主工位布局与在制件装配](53-studio.md) | 房间坐标、装配进度、实建核验和作品局改 |
| [地形采样、群落设计与连廊落位](54-stands.md) | 采样与选点、并田、局改和同机位对照 |
| [公共建筑的主入口、等候与导向](55-arrival.md) | 入口委派、室内实测、导览、构件编辑与相机对照 |
| [重点建筑设计](25-landmark-design.md) | 建筑参考、独立委派、外形协议和近似轮廓复查 |
| [规划校验与水域复核](24-planning-review.md) | 方案恢复、精细开关、地形证据和实测边界 |
| [静态建筑原位重建](17-static-building.md) | 单实例识别、世界坐标测量、内部设计和复核 |
| [空间规划与中断恢复](18-spatial-planning.md) | 需求分流、两例实测、验收分工与限制 |
| [跨区设施与单栋重规划](19-facilities.md) | 架空水渠、露天广场、环形看台、失败重试与复测记录 |
| [分组建造与清单复核](23-validation.md) | 确认修改、分组校验、地标布局、恢复与测试记录 |
| [标准生成与复测](22-standard.md) | 方案选项、同款建筑、复查范围和跨题材验证 |
| [舱间连接与聚落细节](21-connections.md) | 密封接口检查、城防与产业设施、历史场景复测 |
| [聚落形态与浮台](20-townscape.md) | 产业建筑、院落与曲巷、浮台连接、遮挡修正和六例复测 |
| [高密度山城与画面复核](16-density.md) | 宅地容量、地标视廊、双岸绿带、立交分支和跨区重划 |
| [整栋室内自主规划](15-interiors.md) | 逐层用途、分区、陈设组合、预算和防重复验证 |
| [连续地形与多轮反馈](14-highland.md) | 高程、建筑切填、分层路网、同视角对比和分区重设计 |
| [地形城镇与质量代理](13-terrain-quality.md) | 地形共享、分层交通、三视图授权、改线与回退 |
| [城市规划与渲染复查](12-urban.md) | 分区、道路图、立面组合、离屏渲染测量与选优 |
| [自主修复与构建预览](11-recovery.md) | 重试与撤回、替代方案、Preview-1 分批投影和实测 |
| [构件层级与责任审核](10-components.md) | Components-1、局部修改、旧网格索引与预览 |
| [01　多智能体协作](01-mas.md) | A–F 分工、递归 E 的委派、任务书、父子回执、共享边界、部分返工与限额 |
| [02　WIR 世界源文件](02-wir.md) | 层级、关系、占用、形状来源、细节、摘要、提交和重开 |
| [03　Unity 静态交付](03-export.md) | 正式输入、局部坐标变换、材质和资源、文件读回与平台验收 |
| [04　模型配置与技能验证](04-agent-config.md) | 单连接、角色上下文、检索权限、内置工具、样件证据和参数复验 |
| [05　独立预览与图形学接口](05-preview.md) | 只读网格、材质、相机、拾取和失效事件，离线替身与独立测量 |
| [06　参数化整场生成](06-parametric.md) | 自然语言方案、原型、分区写集、净空、实测及交付范围 |
| [07　自主规划与组合建模](07-composition.md) | 新题材、布局约束、Shape-1 工具、原型委派及实测 |
| [08　Blender 建筑与分层编辑](08-architecture.md) | 建筑工具、网格反馈、分区锁定、单实例编辑与三阶段验收 |
| [09　递归设计与跨区协作](09-recursion.md) | 设计范围、地形、通路、连续编辑与自由视角 |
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

共有 20 个类及一个预览接口。A 至 F 和 Q 共用 Agent 类型。父子任务树记录设计责任，对象树记录变换继承，引用图记录资源与跨对象关系。三者的节点数及层级可以不同。

## 4　从专业模块独立开始

1. 图形学开发可直接加载[正式快照](fixtures/preview-formal.json)和[候选快照](fixtures/preview-candidate.json)，运行[数值检查](fixtures/check_preview.py)。不需要模型、项目目录、Blender、Unity 或真实工作台。
2. 创作开发可先按 [E 任务书](01-mas.md#brief)模拟四个实例，验证父子写集、撤销、迟到回执与局部合并。审查不使用帧缓冲。
3. 场景开发以真实 WIR 及其资源做重开和导出。预览样例只验证投影协议，缺少完整编辑语义，不可替代正式项目。
4. 集成验收按需求分析第 3.5 节的 T01–T10 及第 5 章的扩展用例执行。静态资源、合成回执和真实服务结果分别记录。
