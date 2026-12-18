# World Builder 需求分析规约

**评审稿 0.2　｜　2026 年 12 月 18 日　｜　World Builder**

项目成员　张昊（2452770）　吴承宪（2450452）　冉晋臣（2452775）　宋博文（2453953）

本文从 [需求规约](./requirement_spec.md) 的 UC01–UC35 出发，分别说明用户能够完成的工作、参与者之间交接的成果、允许改变状态的条件，以及如何检验结果。文中的校园、金额、模型编号及测量值为分析示例。性能指标与验收场景均为待验证要求。

[1 引言](#intro)　·　[2 功能需求](#functional)　·　[功能建模](#usecases)　·　[数据建模](#models)　·　[行为建模](#behavior)　·　[需求追踪矩阵](#trace)　·　[3 非功能需求](#quality)　·　[4 运行环境规定](#environment)　·　[图目录与 PlantUML 源码](./image/analysis/index.md)

<a id="intro"></a>

## 1 引言

### 1.1 背景

地图创作者可以用一句话描述想要的场景，却往往需要在多种软件中分别完成空间规划、几何建模、材质处理和文件转换。以一座大学校园为例，图书馆入口需要接上道路，楼层之间需要可行的路线，吊灯与书架还要为通行留出空间。任何一个局部模型单独看起来合理，都不能代替对装配结果的检查。

另一个困难出现在修改阶段。用户要求“把二楼阅览室的吊灯改成黄铜环灯，保留周围的书架”时，系统需要定位特定楼层和物件，区分允许修改与只能参考的范围，识别灯具与顶面、通道的关系，并能证明书架没有被间接移动。若用户不接受候选，原场景和已有手动编辑应保持可用。

World Builder 面向普通地图创作者和有精细调整需求的专业用户。用户配置一个可用的模型连接即可开展智能创作。内置多智能体系统借助已有知识、技能与资产组织设计，本地工作台负责几何计算、任务调度和实际写入。遇到陌生风格时，系统可检索参考资料、提取规则并试做。遇到构建能力缺口时，可在隔离环境中验证候选程序。成功试做的适用范围、场景验收和平台交付各有独立的判定条件。

世界中间表示 WIR 为跨阶段的源数据。用户确认的世界既能在脱离模型服务后重新打开，也能通过不同适配器分别交付 Unity 静态模型和 Minecraft Java 版方块文件。两次导出可引用同一正式修订。平台转换造成的损失应可追查至源对象。

本文为后续概要设计、详细设计及测试提供需求依据。原规约第 3 章的问卷统计按示例使用。分析阶段确定职责、信息、关系和可观察行为，具体存储模式、进程组织算法及函数实现由后续设计确定。

### 1.2 参考资料

| 类别 | 资料及使用范围 |
|---|---|
| 需求依据 | [World Builder 需求规约](./requirement_spec.md) 第 4–7 章，提供外部接口、用例、质量和部署要求。下表列出分析阶段已确认的细化。 |
| 编排参考 | 《旅途印济需求规约》及《旅途印济需求分析规约》，后者第 3–13 页从用例展开流程，第 14–20 页给出类及关系，第 21–34 页展开行为，第 35–45 页说明质量与环境。 |
| 工程与建模规范 | [ISO/IEC/IEEE 29148:2018](https://www.iso.org/standard/72089.html) 用于需求表述与追踪，[OMG UML 2.5.1](https://www.omg.org/spec/UML/2.5.1/) 用于活动、类、实例、状态和交互的表达。 |
| 项目设计参考 | [多智能体系统](./design/01-mas.md)、[WIR](./design/02-wir.md)、[导出](./design/03-export.md)、[Agent 配置](./design/04-agent-config.md) 为设计草案。[工具清单](./tool_list.md) 提供复现实验的版本组合。 |
| 外部接口参考 | [DeepSeek 调用接口](https://api-docs.deepseek.com/zh-cn/api/create-chat-completion/)、[计价依据](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/)、[Blender Python](https://docs.blender.org/api/4.5/)、[glTF 2.0](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html)、[Sponge Schematic v3](https://github.com/SpongePowered/Schematic-Specification/blob/master/versions/schematic-3.md)。 |

**与原规约及设计草案的衔接**　下列条目为本版采用的业务口径，原文件保持原样。后续同步需求基线时可按用例号逐项核查。

| 涉及条目 | 本版判定 |
|---|---|
| UC02、03、28 | 以官方说明登记模型能力，实测连接和必要动作。自动取得并核对官方价格，缺乏可靠上界时阻止依赖严格金额封顶的调用。 |
| UC05、08 | 主动导入的知识默认可在项目内使用，取消逐条用途设置。保留项目级外发控制及已知来源限制。首次检索不足允许以模型知识补充，保留推断标识。 |
| UC08、设计草案 04 §5–6 | 一个正常样件通过必要检查即可在验证范围内复用，边界样件按风险增加。自动产生的程序独立验证后由技能引用。允许并列独立查询，修改动作仍按依赖有序执行。 |
| UC17–21 | 删除父对象递归删除子树，保护冲突阻止整体操作。生成候选时冻结受影响写入对象。接受成功后删除同批其他候选，保护有效引用。草稿撤销与正式修订恢复分离。 |
| UC24、25 | 支持局部恢复与跨分支成果迁移。运行任务结束前禁止切换分支。确认删除分支后删除仅该分支拥有的历史，共享内容继续保留。 |
| UC30–35、接口 4.7 | 消耗按项目、任务、角色、模型、阶段汇总。每次导出一个平台，预检限必要文件与配置。Minecraft 固定每米一格，采用目标版本原版方块。系统记录文件生成结果，游戏内验证属于独立测试。 |

### 1.3 假定和约束

| 类别 | 假定或约束 | 条件不成立时的行为 |
|---|---|---|
| 外部环境 | 模型、检索及价格服务可能不可用。用户提供有效 API 凭据。 | 保留输入及已验证成果。仅停止相应智能操作，允许离线打开、编辑、恢复和本地导出。 |
| 产品 | 首期为 Windows 11 本地单写入者工作台。一个项目对应一个主世界。 | 重复打开时只读或另建副本。没有正式修订时只能预览草稿，不能交付。 |
| 开发与验证 | 自研场景组织及基础几何，Blender 处理高细节建模。外部协议可扩展。 | 缺少工具时说明禁用操作。无法建立所需隔离则不执行候选程序。MCP 首期预留接口。 |
| 数据 | 世界对象、资源、技能及配方能够按标识和版本追踪。 | 找不到必需引用时指出缺口，不能用空项目、近似图像或重新请求模型代替原成果。 |

### 1.4 用户的特点

普通创作者可从一句描述开始，以关键条件确认、方案对比和可定位的错误提示完成创作。高级创作者可调整角色模型、空间参数、选区、局部质量和导出方式。维护人员可根据任务号、工具版本和诊断回执复现问题。以上为使用情境，不设置独立的本地或在线账户体系。

### 1.5 术语与缩略语

| 术语 | 英文 | 本文含义 |
|---|---|---|
| MAS | Multi-Agent System | 由不同职责的智能体和本地协调程序共同完成任务的系统 |
| WIR | World Intermediate Representation | 保存世界身份、对象状态、关系、配方与资源引用的源数据 |
| RAG | Retrieval-Augmented Generation | 在生成前检索相关资料，向设计任务提供可定位的依据 |
| Skill | Skill | 可复用的知识、设计步骤、规则或已验证程序的引用 |
| BCE | Boundary, Control, Entity | 分别按交互、流程协调、业务状态识别分析类 |
| GLB | Binary glTF | 本期面向 Unity 的静态三维文件 |
| LOD | Level of Detail | 同一对象用于不同观察距离的几何精度 |
| MCP | Model Context Protocol | 外部工具接入的预留协议 |
| 工作草稿／候选 | Working Draft / Candidate | 分支上可编辑的工作状态／供比较和接受的确定结果 |
| 修订／检查点 | Revision / Checkpoint | 已确认的世界版本／任务可从中继续的执行记录 |

<a id="functional"></a>

## 2 功能需求

### 2.1 系统范围

工作台的责任从接收创作意图开始，到交付用户已确认的世界或其单平台派生文件为止。任务决策、临时场景、检查与提交均可在项目中追踪。外部服务只能通过约定边界提供数据或候选。

[![CTX World Builder　系统范围与信息交换](./image/analysis/CTX.svg)](./image/analysis/CTX.svg)

图 CTX　World Builder　系统范围与信息交换　·　[PlantUML 源码](./image/analysis/plantuml/CTX.puml)

| 外部参与者或系统 | 送入工作台 | 工作台交付或请求 | 业务边界 |
|---|---|---|---|
| 地图创作者 | 描述、资料、选区、预算及决定 | 预览、差异、问题及交付文件 | 只有用户能接受成果、放宽必需项或解除用户锁 |
| 模型提供方 | 结构化动作、回复、可得用量 | 获准的必要上下文、工具回执 | 模型不能自行写入正式项目 |
| 检索与价格来源 | 片段、出处、价目及生效范围 | 脱敏查询及模型标识 | 项目联网和模型使用分别设置 |
| 凭据库及文件系统 | 凭据引用、项目、资源和备份 | 受控凭据操作、版本化写入 | 明文密钥不进入普通配置和项目 |
| Blender、第三方工具 | 构建结果、实测尺寸和诊断 | 局部任务、输入引用及资源上限 | 外部进程只交付到隔离区域 |
| Unity、Minecraft Java | 目标版本及表达限制 | 用户手工导入的 GLB 或 .schem | 首期不代建游戏工程、不操作玩家存档、不反向同步 |

### 2.2 系统总体流程

#### 2.2.1 总体业务

创建或打开项目后，用户可以直接进行本地编辑，也可以启动智能生成。一个分支最多有一个活动草稿。生成和修改均先交付候选，接受或提交后产生正式修订。导出与继续编辑可以分别基于固定的正式内容开展。

[![AF01 系统总体业务](./image/analysis/AF01.svg)](./image/analysis/AF01.svg)

图 AF01　系统总体业务　·　[PlantUML 源码](./image/analysis/plantuml/AF01.puml)

#### 2.2.2 智能生成

以校园生成为例，A 把“包含人工湖、三栋教学楼，重点制作图书馆”拆为可检查要求。B 给出高程和水线，C 给出建筑数量、风格与空间需求。D 在两者就绪后确定地块、道路、入口与高度，E 在限定空间内逐层细化。F 复核装配效果。若用户只想修改吊灯，可直接复用已有规划。

[![AF02 智能生成与逐级装配](./image/analysis/AF02.svg)](./image/analysis/AF02.svg)

图 AF02　智能生成与逐级装配　·　[PlantUML 源码](./image/analysis/plantuml/AF02.puml)

#### 2.2.3 局部编辑

手动操作通过检查后写入草稿。自然语言修改从当前工作状态派生局部候选，允许用户继续编辑未冻结对象。若候选必须依赖未提交的手动变化，应先提交这些变化，再复核候选。未采用的候选不会覆盖原始内容。

[![AF03 局部自然语言修改](./image/analysis/AF03.svg)](./image/analysis/AF03.svg)

图 AF03　局部自然语言修改　·　[PlantUML 源码](./image/analysis/plantuml/AF03.puml)

#### 2.2.4 地图导出

同一份校园修订可先后创建 U01 和 M01 两个任务。两者分别固定目标配置和对象范围。导出转换只读源数据，遇到必须修改原设计的问题，用户返回编辑流程，在新修订上重新发起导出。

[![AF04 单目标导出](./image/analysis/AF04.svg)](./image/analysis/AF04.svg)

图 AF04　单目标导出　·　[PlantUML 源码](./image/analysis/plantuml/AF04.puml)

#### 2.2.5 多智能体协作分析

![架构图 MAS01　多智能体职责、调用与成果交接](./image/scene-generation-workflow.svg)

图 MAS01　沿用需求规约的河谷小镇示例。[打开矢量图](./image/scene-generation-workflow.svg) · [压缩矢量源](./image/scene-generation-workflow.svgz)

| 角色 | 主要输入 | 决策与交付 | 不得自行处理 |
|---|---|---|---|
| A 主控 | 请求、基础状态、预算 | 编制要求、任务和优先级，收集待决项 | 放宽必需条件、替用户接受 |
| B 地形 | 场地边界、水体与高程要求 | 提供地形、坡度、可建区及岸线 | 擅自移动已确认的公共边界 |
| C 内容与风格 | 用户参考、知识、技能及资产 | 形成对象清单、风格规则、候选技能和研究依据 | 将推断写成已证实的历史特征 |
| D 总体规划 | B、C 两类成果 | 定义地块、道路、入口及共享连接接口 | 直接指挥工具修改正式修订 |
| E 设计与构建 | 局部任务书、邻域及可用能力 | 复用、构建或申请更小 E 任务，交回变更及测量 | 写入其他责任区、自行解除锁 |
| F 审查 | 需求覆盖关系、实测值及分层预览 | 按专业给出证据、问题和返工建议 | 覆盖本地检测结论、代替提交 |

主请求通常只有一个总体 A，同一职责可按区域实例化。父任务负责装配，局部成果由一个任务写入。E 缺少构建能力时报告缺口，由协调程序合并同类需求并安排 C 研究、E 隔离试做及 F 独立审查。用户预算由所有这些工作共同消耗。共同上级解决接口争议，只有超出授权或必须改变用户要求时才中断相关工作等待决定。

### 2.3 需求分析建模

本节模型采用 PlantUML 表达。图号与源文件同名，图下或表头的源码链接可直接定位模型。[图目录](./image/analysis/index.md)列出全部视图及本地重绘方法。

<a id="usecases"></a>

#### 2.3.1 功能建模

用例编号与[系统总体用例图](./image/usecase/00-system.svg)一致。AD 表示控制流，SW 以泳道显示对应责任，SD 详见行为建模。黑点为开始，双圈为当前路径结束，圆角矩形表示活动，菱形表示判定或合并，粗横线表示并行分派或汇合。图内突出主路径及关键分歧，文字补充替代路径。转交其他用例或进入等待仅结束当前片段。

分析时将反复出现或需要单独验证的处理编号为 SA。每项用例可从本节回查原规约的参与者、前置条件和完整事件流，也可直接进入[子活动表](#subactivities)或[验收场景](#trace)。

##### 2.3.1.1 模型与服务配置子系统

<a id="uc01"></a>

###### UC01　配置大语言模型服务

首次启动允许跳过连接配置，直接进入本地项目。单个 DeepSeek 连接可供六种角色共用。保存配置和验证连接是两个独立动作，写入凭据失败不得留下可用配置，也不得将密钥写入普通文件。

[原用例](./requirement_spec.md#uc01)　·　[顺序图 SD01](#sd01)　·　[验收场景](#case01)

| AD01　UC01　配置大语言模型服务 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD01.puml) | SW01　UC01　配置大语言模型服务 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW01.puml) |
| --- | --- |
| [![AD01 UC01　配置大语言模型服务 · 活动](./image/analysis/AD01.svg)](./image/analysis/AD01.svg) | [![SW01 UC01　配置大语言模型服务 · 职责](./image/analysis/SW01.svg)](./image/analysis/SW01.svg) |

<a id="uc02"></a>

###### UC02　测试模型服务连接

官方说明用于识别模型声明能力。检测只验证当前连接能否完成实际交互，优先选用通过的原生工具模式，其次为结构化 JSON。图像输入需单独获准。更换端点、凭据、模型或协议后，仅使受影响结论失效。

[原用例](./requirement_spec.md#uc02)　·　[顺序图 SD02](#sd02)　·　[验收场景](#case02)

| AD02　UC02　测试模型服务连接 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD02.puml) | SW02　UC02　测试模型服务连接 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW02.puml) |
| --- | --- |
| [![AD02 UC02　测试模型服务连接 · 活动](./image/analysis/AD02.svg)](./image/analysis/AD02.svg) | [![SW02 UC02　测试模型服务连接 · 职责](./image/analysis/SW02.svg)](./image/analysis/SW02.svg) |

<a id="uc03"></a>

###### UC03　管理模型配置

动态选择先排除不满足能力、费用和外发条件的模型，再考虑任务难度、质量与余量。主动修改正在使用的模型配置须先停止相关任务，配置生效后重新启动。预先授权的故障替代独立处理。

[原用例](./requirement_spec.md#uc03)　·　[顺序图 SD03](#sd03)　·　[验收场景](#case03)

| AD03　UC03　管理模型配置 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD03.puml) | SW03　UC03　管理模型配置 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW03.puml) |
| --- | --- |
| [![AD03 UC03　管理模型配置 · 活动](./image/analysis/AD03.svg)](./image/analysis/AD03.svg) | [![SW03 UC03　管理模型配置 · 职责](./image/analysis/SW03.svg)](./image/analysis/SW03.svg) |

<a id="uc04"></a>

###### UC04　配置运行环境

内置 Python 可独立承担基础几何。Blender 按实际样件声明能力，缺失时仍可打开已有模型。资源预设包括低资源、均衡、高性能和自定义。可选基准试验估计设备负载，切换运行环境在验证通过后的新任务生效。

[原用例](./requirement_spec.md#uc04)　·　[顺序图 SD04](#sd04)　·　[验收场景](#case04)

| AD04　UC04　配置运行环境 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD04.puml) | SW04　UC04　配置运行环境 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW04.puml) |
| --- | --- |
| [![AD04 UC04　配置运行环境 · 活动](./image/analysis/AD04.svg)](./image/analysis/AD04.svg) | [![SW04 UC04　配置运行环境 · 职责](./image/analysis/SW04.svg)](./image/analysis/SW04.svg) |

##### 2.3.1.2 知识、技能与资产管理子系统

<a id="uc05"></a>

###### UC05　管理知识库

主动导入的资料默认供项目使用，无须逐项配置用途。只保存链接时不访问网页。图像无法分析时允许按用户说明检索。更新或删除资料后更新索引并标记相关技能，原有正式世界保持不变。

[原用例](./requirement_spec.md#uc05)　·　[顺序图 SD05](#sd05)　·　[验收场景](#case05)　·　[SA02](#sa02)

| AD05　UC05　管理知识库 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD05.puml) | SW05　UC05　管理知识库 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW05.puml) |
| --- | --- |
| [![AD05 UC05　管理知识库 · 活动](./image/analysis/AD05.svg)](./image/analysis/AD05.svg) | [![SW05 UC05　管理知识库 · 职责](./image/analysis/SW05.svg)](./image/analysis/SW05.svg) |

<a id="uc06"></a>

###### UC06　管理场景资产

同一份模型可由多个独立实例引用。导入时记录来源、许可、原始轴向和单位，以不对称模型核对镜像或重复缩放。删除前列出仍在使用该资源的对象，未经确认的有损转换不得替换原资产。

[原用例](./requirement_spec.md#uc06)　·　[顺序图 SD06](#sd06)　·　[验收场景](#case06)　·　[SA02](#sa02)

| AD06　UC06　管理场景资产 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD06.puml) | SW06　UC06　管理场景资产 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW06.puml) |
| --- | --- |
| [![AD06 UC06　管理场景资产 · 活动](./image/analysis/AD06.svg)](./image/analysis/AD06.svg) | [![SW06 UC06　管理场景资产 · 职责](./image/analysis/SW06.svg)](./image/analysis/SW06.svg) |

<a id="uc07"></a>

###### UC07　管理技能库

区分内置、项目和全局库。导入项先验证，停用后不再参与新任务，已运行任务固定版本。更新允许回退，授权撤销立即限制相应操作。加入全局库及对外导出需独立检查适用范围。

[原用例](./requirement_spec.md#uc07)　·　[顺序图 SD07](#sd07)　·　[验收场景](#case07)　·　[SA01](#sa01)、[SA03](#sa03)、[SA06](#sa06)

| AD07　UC07　管理技能库 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD07.puml) | SW07　UC07　管理技能库 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW07.puml) |
| --- | --- |
| [![AD07 UC07　管理技能库 · 活动](./image/analysis/AD07.svg)](./image/analysis/AD07.svg) | [![SW07 UC07　管理技能库 · 职责](./image/analysis/SW07.svg)](./image/analysis/SW07.svg) |

<a id="uc08"></a>

###### UC08　获取与积累设计技能

先排除已有技能、参数覆盖或资产可解决的情形。检索不足时可用模型知识补充，标为推断或原创。一个正常样件通过必要检查即可在所测范围内登记。试做不修改世界，超出适用范围须重新验证。

[原用例](./requirement_spec.md#uc08)　·　[顺序图 SD08](#sd08)　·　[验收场景](#case08)　·　[SA01](#sa01)、[SA02](#sa02)、[SA03](#sa03)、[SA04](#sa04)、[SA05](#sa05)、[SA06](#sa06)

| AD08　UC08　获取与积累设计技能 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD08.puml) | SW08　UC08　获取与积累设计技能 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW08.puml) |
| --- | --- |
| [![AD08 UC08　获取与积累设计技能 · 活动](./image/analysis/AD08.svg)](./image/analysis/AD08.svg) | [![SW08 UC08　获取与积累设计技能 · 职责](./image/analysis/SW08.svg)](./image/analysis/SW08.svg) |

##### 2.3.1.3 地图生成子系统

<a id="uc09"></a>

###### UC09　创建地图生成任务

一句描述即可创建请求，图片、文档、结构化参数和场景文件均为可选输入。未指定目标时面向 WIR 设计。首个任务可以没有基础修订，提交后仍应保留输入版本、范围、预算及联网设置。

[原用例](./requirement_spec.md#uc09)　·　[顺序图 SD09](#sd09)　·　[验收场景](#case09)　·　[SA41](#sa41)、[SA43](#sa43)

| AD09　UC09　创建地图生成任务 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD09.puml) | SW09　UC09　创建地图生成任务 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW09.puml) |
| --- | --- |
| [![AD09 UC09　创建地图生成任务 · 活动](./image/analysis/AD09.svg)](./image/analysis/AD09.svg) | [![SW09 UC09　创建地图生成任务 · 职责](./image/analysis/SW09.svg)](./image/analysis/SW09.svg) |

<a id="uc10"></a>

###### UC10　分析与确认地图需求

A 按需征询 B 至 F。每项要求记录来源、优先级、可信程度与验收方式。一般细节按交互模式补齐，影响预算、范围或可行性的冲突交由用户决定。要求变化时按编号只重查有关任务。

[原用例](./requirement_spec.md#uc10)　·　[顺序图 SD10](#sd10)　·　[验收场景](#case10)　·　[SA02](#sa02)、[SA17](#sa17)

| AD10　UC10　分析与确认地图需求 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD10.puml) | SW10　UC10　分析与确认地图需求 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW10.puml) |
| --- | --- |
| [![AD10 UC10　分析与确认地图需求 · 活动](./image/analysis/AD10.svg)](./image/analysis/AD10.svg) | [![SW10 UC10　分析与确认地图需求 · 职责](./image/analysis/SW10.svg)](./image/analysis/SW10.svg) |

<a id="uc11"></a>

###### UC11　生成与选择规划方案

B 与 C 可并行，D 取得两者成果后形成默认三个低成本方案，提供文字、平面与白模。可按区域或对象融合并复检。全自动模式记录选择依据，分阶段模式由用户选择。规划确认不产生正式修订。

[原用例](./requirement_spec.md#uc11)　·　[顺序图 SD11](#sd11)　·　[验收场景](#case11)　·　[SA07](#sa07)、[SA11](#sa11)、[SA13](#sa13)、[SA17](#sa17)

| AD11　UC11　生成与选择规划方案 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD11.puml) | SW11　UC11　生成与选择规划方案 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW11.puml) |
| --- | --- |
| [![AD11 UC11　生成与选择规划方案 · 活动](./image/analysis/AD11.svg)](./image/analysis/AD11.svg) | [![SW11 UC11　生成与选择规划方案 · 职责](./image/analysis/SW11.svg)](./image/analysis/SW11.svg) |

<a id="uc12"></a>

###### UC12　生成地图场景

一个任务可调用工具、拆分子任务或直接复用资产。E 只申请更小的 E 任务。装配时除对象版本外还要复查此前为空的空间、共享门洞及跨区连接。独立成果继续保留，必需缺口未消除时不得完成。

[原用例](./requirement_spec.md#uc12)　·　[顺序图 SD12](#sd12)　·　[验收场景](#case12)　·　[SA07](#sa07)、[SA08](#sa08)、[SA09](#sa09)、[SA10](#sa10)、[SA11](#sa11)、[SA12](#sa12)、[SA13](#sa13)、[SA14](#sa14)

| AD12　UC12　生成地图场景 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD12.puml) | SW12　UC12　生成地图场景 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW12.puml) |
| --- | --- |
| [![AD12 UC12　生成地图场景 · 活动](./image/analysis/AD12.svg)](./image/analysis/AD12.svg) | [![SW12 UC12　生成地图场景 · 职责](./image/analysis/SW12.svg)](./image/analysis/SW12.svg) |

<a id="uc13"></a>

###### UC13　管理地图生成过程

按任务树估计进度，显示估算范围。允许调整优先级、暂停局部、锁定临时结果或重做指定区域。取消先记录决定，再回收资源。可将已检查部分另存为未完成草稿。迟到费用仍需核对。

[原用例](./requirement_spec.md#uc13)　·　[顺序图 SD13](#sd13)　·　[验收场景](#case13)　·　[SA11](#sa11)、[SA15](#sa15)、[SA16](#sa16)、[SA17](#sa17)、[SA18](#sa18)、[SA47](#sa47)

| AD13　UC13　管理地图生成过程 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD13.puml) | SW13　UC13　管理地图生成过程 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW13.puml) |
| --- | --- |
| [![AD13 UC13　管理地图生成过程 · 活动](./image/analysis/AD13.svg)](./image/analysis/AD13.svg) | [![SW13 UC13　管理地图生成过程 · 职责](./image/analysis/SW13.svg)](./image/analysis/SW13.svg) |

<a id="uc14"></a>

###### UC14　检查与接受生成结果

本地测量和 F 的专业评价分别留证。按风险安排局部及整场审查，返工受预算和次数限制，保留较优候选。用户可调整要求后重新验证。提交复核发现内容变化时必须重新展示，重复请求读取原回执。

[原用例](./requirement_spec.md#uc14)　·　[顺序图 SD14](#sd14)　·　[验收场景](#case14)　·　[SA14](#sa14)、[SA19](#sa19)、[SA20](#sa20)、[SA33](#sa33)

| AD14　UC14　检查与接受生成结果 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD14.puml) | SW14　UC14　检查与接受生成结果 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW14.puml) |
| --- | --- |
| [![AD14 UC14　检查与接受生成结果 · 活动](./image/analysis/AD14.svg)](./image/analysis/AD14.svg) | [![SW14 UC14　检查与接受生成结果 · 职责](./image/analysis/SW14.svg)](./image/analysis/SW14.svg) |

##### 2.3.1.4 地图预览与编辑子系统

<a id="uc15"></a>

###### UC15　预览地图场景

默认提供 WIR 原始预览。只有选择 Unity 静态模型预览或 Minecraft 方块化预览时，才生成该平台的预览副本。自由、环绕、正交、第一人称共用选区。大场景按视距和负载加载。平台视图仅在同一窗口按需切换，来源或参数变更即失效。漫游障碍可定位到对象并发起修改，模拟条件随问题保留。

[原用例](./requirement_spec.md#uc15)　·　[顺序图 SD15](#sd15)　·　[验收场景](#case15)　·　[SA21](#sa21)、[SA22](#sa22)

| AD15　UC15　预览地图场景 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD15.puml) | SW15　UC15　预览地图场景 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW15.puml) |
| --- | --- |
| [![AD15 UC15　预览地图场景 · 活动](./image/analysis/AD15.svg)](./image/analysis/AD15.svg) | [![SW15 UC15　预览地图场景 · 职责](./image/analysis/SW15.svg)](./image/analysis/SW15.svg) |

<a id="uc16"></a>

###### UC16　选择场景对象与区域

支持对象树、矩形、圆、多边形、三维范围与逻辑区域。边界规则可选相交、完全包含或中心点包含。语义选择仅由模型提出条件，本地查询真实编号并高亮，用户确认前不修改对象。

[原用例](./requirement_spec.md#uc16)　·　[顺序图 SD16](#sd16)　·　[验收场景](#case16)　·　[SA23](#sa23)

| AD16　UC16　选择场景对象与区域 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD16.puml) | SW16　UC16　选择场景对象与区域 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW16.puml) |
| --- | --- |
| [![AD16 UC16　选择场景对象与区域 · 活动](./image/analysis/AD16.svg)](./image/analysis/AD16.svg) | [![SW16 UC16　选择场景对象与区域 · 职责](./image/analysis/SW16.svg)](./image/analysis/SW16.svg) |

<a id="uc17"></a>

###### UC17　查看与手动编辑对象

移动、复制、对齐、吸附、分组和参数调整均检查间接影响。删除默认递归处理子树，涉及保护对象时阻止删除。批量修改可选依赖完整的有效子集，连续拖动只记一次。工具缺失时保留旧几何。

[原用例](./requirement_spec.md#uc17)　·　[顺序图 SD17](#sd17)　·　[验收场景](#case17)　·　[SA21](#sa21)、[SA24](#sa24)、[SA25](#sa25)、[SA26](#sa26)、[SA29](#sa29)

| AD17　UC17　查看与手动编辑对象 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD17.puml) | SW17　UC17　查看与手动编辑对象 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW17.puml) |
| --- | --- |
| [![AD17 UC17　查看与手动编辑对象 · 活动](./image/analysis/AD17.svg)](./image/analysis/AD17.svg) | [![SW17 UC17　查看与手动编辑对象 · 职责](./image/analysis/SW17.svg)](./image/analysis/SW17.svg) |

<a id="uc18"></a>

###### UC18　自然语言修改地图

默认生成一个候选，多个方案共用基础状态。冻结仅覆盖任务涉及的写入对象，其他区域允许手动编辑。移动道路等越界动作须先取得授权。候选完成时释放临时冻结，接受前重新核对依赖。

[原用例](./requirement_spec.md#uc18)　·　[顺序图 SD18](#sd18)　·　[验收场景](#case18)　·　[SA23](#sa23)、[SA24](#sa24)、[SA25](#sa25)、[SA27](#sa27)

| AD18　UC18　自然语言修改地图 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD18.puml) | SW18　UC18　自然语言修改地图 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW18.puml) |
| --- | --- |
| [![AD18 UC18　自然语言修改地图 · 活动](./image/analysis/AD18.svg)](./image/analysis/AD18.svg) | [![SW18 UC18　自然语言修改地图 · 职责](./image/analysis/SW18.svg)](./image/analysis/SW18.svg) |

<a id="uc19"></a>

###### UC19　锁定与解锁场景内容

对象、区域、位置、几何、外观、层级及功能七类锁共同生效。位置默认以世界坐标为准，可指定参考系。解锁只移除选定锁项。功能锁保护结果，替代构造仍须提供验证依据。

[原用例](./requirement_spec.md#uc19)　·　[顺序图 SD19](#sd19)　·　[验收场景](#case19)　·　[SA24](#sa24)、[SA25](#sa25)

| AD19　UC19　锁定与解锁场景内容 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD19.puml) | SW19　UC19　锁定与解锁场景内容 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW19.puml) |
| --- | --- |
| [![AD19 UC19　锁定与解锁场景内容 · 活动](./image/analysis/AD19.svg)](./image/analysis/AD19.svg) | [![SW19 UC19　锁定与解锁场景内容 · 职责](./image/analysis/SW19.svg)](./image/analysis/SW19.svg) |

<a id="uc20"></a>

###### UC20　对比与接受修改结果

支持前后切换、并排、高亮和文字摘要。无关手动修改保留在草稿，必要依赖先由用户单独提交。接受成功才删除同批其余候选，保留共享资源。拒绝不影响草稿，继续修改时记录来源及反馈。

[原用例](./requirement_spec.md#uc20)　·　[顺序图 SD20](#sd20)　·　[验收场景](#case20)　·　[SA25](#sa25)、[SA28](#sa28)、[SA33](#sa33)

| AD20　UC20　对比与接受修改结果 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD20.puml) | SW20　UC20　对比与接受修改结果 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW20.puml) |
| --- | --- |
| [![AD20 UC20　对比与接受修改结果 · 活动](./image/analysis/AD20.svg)](./image/analysis/AD20.svg) | [![SW20 UC20　对比与接受修改结果 · 职责](./image/analysis/SW20.svg)](./image/analysis/SW20.svg) |

<a id="uc21"></a>

###### UC21　撤销与重做操作

草稿操作历史按分支跨会话保存，允许设定数量或存储上限。恢复对象、属性、关系或锁的有效状态，无须再次调用模型。撤销后产生新编辑会截断原重做路径，恢复正式修订另走 UC24。

[原用例](./requirement_spec.md#uc21)　·　[顺序图 SD21](#sd21)　·　[验收场景](#case21)　·　[SA21](#sa21)、[SA25](#sa25)、[SA29](#sa29)

| AD21　UC21　撤销与重做操作 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD21.puml) | SW21　UC21　撤销与重做操作 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW21.puml) |
| --- | --- |
| [![AD21 UC21　撤销与重做操作 · 活动](./image/analysis/AD21.svg)](./image/analysis/AD21.svg) | [![SW21 UC21　撤销与重做操作 · 职责](./image/analysis/SW21.svg)](./image/analysis/SW21.svg) |

##### 2.3.1.5 项目与历史版本管理子系统

<a id="uc22"></a>

###### UC22　创建与管理地图项目

一个项目有一个主世界，可有嵌套子场景。只允许一个写入者，复制选定成果或完整项目时生成独立身份，不恢复在途调用。移动验证前保留原件。路径失效不得用空项目覆盖。删除需明确范围并确认。

[原用例](./requirement_spec.md#uc22)　·　[顺序图 SD22](#sd22)　·　[验收场景](#case22)　·　[SA30](#sa30)

| AD22　UC22　创建与管理地图项目 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD22.puml) | SW22　UC22　创建与管理地图项目 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW22.puml) |
| --- | --- |
| [![AD22 UC22　创建与管理地图项目 · 活动](./image/analysis/AD22.svg)](./image/analysis/AD22.svg) | [![SW22 UC22　创建与管理地图项目 · 职责](./image/analysis/SW22.svg)](./image/analysis/SW22.svg) |

<a id="uc23"></a>

###### UC23　保存地图项目

普通保存及每分钟自动保存只持久化工作状态，间隔可调。一次手动提交将一批编辑保存为一份修订，每次接受 Agent 成果独立提交。重要操作后立即保存，任务另存检查点。空间不足可另存，失败不推进分支。

[原用例](./requirement_spec.md#uc23)　·　[顺序图 SD23](#sd23)　·　[验收场景](#case23)　·　[SA31](#sa31)、[SA32](#sa32)、[SA33](#sa33)

| AD23　UC23　保存地图项目 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD23.puml) | SW23　UC23　保存地图项目 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW23.puml) |
| --- | --- |
| [![AD23 UC23　保存地图项目 · 活动](./image/analysis/AD23.svg)](./image/analysis/AD23.svg) | [![SW23 UC23　保存地图项目 · 职责](./image/analysis/SW23.svg)](./image/analysis/SW23.svg) |

<a id="uc24"></a>

###### UC24　查看与恢复历史版本

历史视图只读。从 r10 恢复 r5 得到 r11，原历史保留。局部恢复先组合候选并复查依赖，当前锁默认有效。涉及保护内容时用户另行调整锁。恢复只读已有成果，不向模型重发任务。

[原用例](./requirement_spec.md#uc24)　·　[顺序图 SD24](#sd24)　·　[验收场景](#case24)　·　[SA31](#sa31)、[SA33](#sa33)、[SA34](#sa34)、[SA35](#sa35)

| AD24　UC24　查看与恢复历史版本 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD24.puml) | SW24　UC24　查看与恢复历史版本 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW24.puml) |
| --- | --- |
| [![AD24 UC24　查看与恢复历史版本 · 活动](./image/analysis/AD24.svg)](./image/analysis/AD24.svg) | [![SW24 UC24　查看与恢复历史版本 · 职责](./image/analysis/SW24.svg)](./image/analysis/SW24.svg) |

<a id="uc25"></a>

###### UC25　管理设计分支

从正式修订分叉，分支共用历史，各自保留草稿、锁和操作记录。可选择其他分支成果形成候选，迁移来源不增加父修订。删除前列明影响，确认后删除独有历史，共享记录及必要资源保留。

[原用例](./requirement_spec.md#uc25)　·　[顺序图 SD25](#sd25)　·　[验收场景](#case25)　·　[SA32](#sa32)、[SA34](#sa34)、[SA35](#sa35)、[SA36](#sa36)、[SA40](#sa40)

| AD25　UC25　管理设计分支 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD25.puml) | SW25　UC25　管理设计分支 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW25.puml) |
| --- | --- |
| [![AD25 UC25　管理设计分支 · 活动](./image/analysis/AD25.svg)](./image/analysis/AD25.svg) | [![SW25 UC25　管理设计分支 · 职责](./image/analysis/SW25.svg)](./image/analysis/SW25.svg) |

<a id="uc26"></a>

###### UC26　导入与导出项目

轻量 .worldpkg 保留指定修订及重开所需资源。完整备份另含分支、历史、项目库、草稿和可保留任务。两者均排除凭据。导入先隔离检查，旧版只在副本迁移，缺少构建工具时保留有效固定模型。

[原用例](./requirement_spec.md#uc26)　·　[顺序图 SD26](#sd26)　·　[验收场景](#case26)　·　[SA30](#sa30)、[SA31](#sa31)、[SA37](#sa37)、[SA38](#sa38)

| AD26　UC26　导入与导出项目 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD26.puml) | SW26　UC26　导入与导出项目 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW26.puml) |
| --- | --- |
| [![AD26 UC26　导入与导出项目 · 活动](./image/analysis/AD26.svg)](./image/analysis/AD26.svg) | [![SW26 UC26　导入与导出项目 · 职责](./image/analysis/SW26.svg)](./image/analysis/SW26.svg) |

<a id="uc27"></a>

###### UC27　恢复异常中断项目

仅恢复文件可离线完成。恢复任务时重查工具、费用和授权，继续执行才恢复临时冻结。已完成动作不重复执行，未知请求保留预留且不自动重发。若取消先被记录，迟到结果只能核对消耗。

[原用例](./requirement_spec.md#uc27)　·　[顺序图 SD27](#sd27)　·　[验收场景](#case27)　·　[SA18](#sa18)、[SA30](#sa30)、[SA31](#sa31)、[SA39](#sa39)、[SA46](#sa46)

| AD27　UC27　恢复异常中断项目 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD27.puml) | SW27　UC27　恢复异常中断项目 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW27.puml) |
| --- | --- |
| [![AD27 UC27　恢复异常中断项目 · 活动](./image/analysis/AD27.svg)](./image/analysis/AD27.svg) | [![SW27 UC27　恢复异常中断项目 · 职责](./image/analysis/SW27.svg)](./image/analysis/SW27.svg) |

##### 2.3.1.6 预算与资源管理子系统

<a id="uc28"></a>

###### UC28　配置预算与估算成本

全局限额按日、月或累计，项目按累计，单次按完整请求。估算时自动获取并核验官方价格，调用前复查适用模型、计价单位和生效时段。价格变更保留新旧版本，已结算记录沿用原依据。金额不限仍受时间、次数、深度和资源限制。价格不可核实时不得承诺严格金额上限。

[原用例](./requirement_spec.md#uc28)　·　[顺序图 SD28](#sd28)　·　[验收场景](#case28)　·　[SA41](#sa41)、[SA42](#sa42)、[SA43](#sa43)

| AD28　UC28　配置预算与估算成本 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD28.puml) | SW28　UC28　配置预算与估算成本 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW28.puml) |
| --- | --- |
| [![AD28 UC28　配置预算与估算成本 · 活动](./image/analysis/AD28.svg)](./image/analysis/AD28.svg) | [![SW28 UC28　配置预算与估算成本 · 职责](./image/analysis/SW28.svg)](./image/analysis/SW28.svg) |

<a id="uc29"></a>

###### UC29　管理运行资源与预算

所有子任务、重试、研究、返工及付费导出共用上级额度。已用与预留达到 80%、95%、100% 时提醒。耗尽或无法覆盖下次调用则暂停相关派发，用户可追加、缩减、保留或终止。未知用量继续占用预留。

[原用例](./requirement_spec.md#uc29)　·　[顺序图 SD29](#sd29)　·　[验收场景](#case29)　·　[SA44](#sa44)、[SA45](#sa45)、[SA46](#sa46)、[SA47](#sa47)、[SA48](#sa48)、[SA49](#sa49)

| AD29　UC29　管理运行资源与预算 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD29.puml) | SW29　UC29　管理运行资源与预算 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW29.puml) |
| --- | --- |
| [![AD29 UC29　管理运行资源与预算 · 活动](./image/analysis/AD29.svg)](./image/analysis/AD29.svg) | [![SW29 UC29　管理运行资源与预算 · 职责](./image/analysis/SW29.svg)](./image/analysis/SW29.svg) |

<a id="uc30"></a>

###### UC30　查看资源消耗报告

按项目、任务、Agent、模型、阶段查看汇总和重试开销。共享调用只合计一次，估算分摊与真实来源分列。报告标明统计范围，未知不计为零。可输出 CSV、JSON 及可阅读报告，优化建议不直接改配置。

[原用例](./requirement_spec.md#uc30)　·　[顺序图 SD30](#sd30)　·　[验收场景](#case30)　·　[SA46](#sa46)、[SA50](#sa50)

| AD30　UC30　查看资源消耗报告 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD30.puml) | SW30　UC30　查看资源消耗报告 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW30.puml) |
| --- | --- |
| [![AD30 UC30　查看资源消耗报告 · 活动](./image/analysis/AD30.svg)](./image/analysis/AD30.svg) | [![SW30 UC30　查看资源消耗报告 · 职责](./image/analysis/SW30.svg)](./image/analysis/SW30.svg) |

##### 2.3.1.7 地图导出子系统

<a id="uc31"></a>

###### UC31　配置地图导出任务

一次任务只绑定一个目标，另一目标另行发起。仅正式修订可交付。范围可小至单件，局部原点保留到世界的变换。预检只核对必要文件和配置，不强制构建预览，实际表达冲突进入 UC34。

[原用例](./requirement_spec.md#uc31)　·　[顺序图 SD31](#sd31)　·　[验收场景](#case31)　·　[SA51](#sa51)、[SA52](#sa52)、[SA53](#sa53)

| AD31　UC31　配置地图导出任务 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD31.puml) | SW31　UC31　配置地图导出任务 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW31.puml) |
| --- | --- |
| [![AD31 UC31　配置地图导出任务 · 活动](./image/analysis/AD31.svg)](./image/analysis/AD31.svg) | [![SW31 UC31　配置地图导出任务 · 职责](./image/analysis/SW31.svg)](./image/analysis/SW31.svg) |

<a id="uc32"></a>

###### UC32　导出 Unity 地图

支持单文件、分区、按对象与资产组织。合并、简化、LOD、贴图压缩和材质烘焙均保留源映射。交付静态 GLB，碰撞体描述、灯光参数及语义标签单列。用户自行导入，文件生成不证明场景可运行。

[原用例](./requirement_spec.md#uc32)　·　[顺序图 SD32](#sd32)　·　[验收场景](#case32)　·　[SA52](#sa52)、[SA53](#sa53)、[SA54](#sa54)、[SA55](#sa55)、[SA60](#sa60)、[SA61](#sa61)

| AD32　UC32　导出 Unity 地图 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD32.puml) | SW32　UC32　导出 Unity 地图 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW32.puml) |
| --- | --- |
| [![AD32 UC32　导出 Unity 地图 · 活动](./image/analysis/AD32.svg)](./image/analysis/AD32.svg) | [![SW32 UC32　导出 Unity 地图 · 职责](./image/analysis/SW32.svg)](./image/analysis/SW32.svg) |

<a id="uc33"></a>

###### UC33　导出 Minecraft 地图

固定 1 m 对应 1 格，使用目标版本原版方块，预留模组方块接口。优先原生门、楼梯等语义构件，辅以资产替换、重建和体素化。复杂对象可经授权付费重设计。放置说明区分清空、放块、保持原状。

[原用例](./requirement_spec.md#uc33)　·　[顺序图 SD33](#sd33)　·　[验收场景](#case33)　·　[SA52](#sa52)、[SA53](#sa53)、[SA54](#sa54)、[SA56](#sa56)、[SA57](#sa57)、[SA58](#sa58)、[SA59](#sa59)、[SA60](#sa60)、[SA61](#sa61)

| AD33　UC33　导出 Minecraft 地图 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD33.puml) | SW33　UC33　导出 Minecraft 地图 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW33.puml) |
| --- | --- |
| [![AD33 UC33　导出 Minecraft 地图 · 活动](./image/analysis/AD33.svg)](./image/analysis/AD33.svg) | [![SW33 UC33　导出 Minecraft 地图 · 职责](./image/analysis/SW33.svg)](./image/analysis/SW33.svg) |

<a id="uc34"></a>

###### UC34　处理导出冲突

非关键轻微近似可自动处理，可省略不能表达的非必要细节并说明。硬性要求受阻时必须等待用户决定。若涉及修改源世界，返回编辑、接受新修订后重新导出。无法成立的替代不应发布。

[原用例](./requirement_spec.md#uc34)　·　[顺序图 SD34](#sd34)　·　[验收场景](#case34)　·　[SA54](#sa54)、[SA59](#sa59)、[SA60](#sa60)

| AD34　UC34　处理导出冲突 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD34.puml) | SW34　UC34　处理导出冲突 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW34.puml) |
| --- | --- |
| [![AD34 UC34　处理导出冲突 · 活动](./image/analysis/AD34.svg)](./image/analysis/AD34.svg) | [![SW34 UC34　处理导出冲突 · 职责](./image/analysis/SW34.svg)](./image/analysis/SW34.svg) |

<a id="uc35"></a>

###### UC35　查看与管理导出记录

记录生成状态、参数副本、损失、诊断、文件及来源清单。全局参数变化或旧文件缺失则回退至完整导出。每次重新导出独立留存记录。平台手工修改不回写 WIR，报告不推断游戏内加载或通行结果。

[原用例](./requirement_spec.md#uc35)　·　[顺序图 SD35](#sd35)　·　[验收场景](#case35)　·　[SA61](#sa61)、[SA62](#sa62)、[SA63](#sa63)

| AD35　UC35　查看与管理导出记录 · 活动 · [PlantUML 源码](./image/analysis/plantuml/AD35.puml) | SW35　UC35　查看与管理导出记录 · 职责 · [PlantUML 源码](./image/analysis/plantuml/SW35.puml) |
| --- | --- |
| [![AD35 UC35　查看与管理导出记录 · 活动](./image/analysis/AD35.svg)](./image/analysis/AD35.svg) | [![SW35 UC35　查看与管理导出记录 · 职责](./image/analysis/SW35.svg)](./image/analysis/SW35.svg) |

<a id="subactivities"></a>

##### 2.3.1.8 子活动与复用关系

SA 编号仅供本分析使用。子活动可以由多个用例调用，也可用于说明某一用例内部的关键步骤。编号顺序不表示执行顺序。下表中有链接的活动在表后单独展开。

| 编号 | 处理内容 | 出现位置 |
| --- | --- | --- |
| <a id="sa01"></a>SA01 | 技能匹配与缺口识别 | [UC07](#uc07)、[UC08](#uc08) |
| <a id="sa02"></a>SA02 | 知识检索与依据整理 | [UC05](#uc05)、[UC06](#uc06)、[UC08](#uc08)、[UC10](#uc10) |
| <a id="sa03"></a>SA03 | 候选技能生成 | [UC07](#uc07)、[UC08](#uc08) |
| <a id="sa04"></a>[SA04](./image/analysis/SA04.svg) | 隔离试做与技能验证 | [UC08](#uc08) |
| <a id="sa05"></a>SA05 | 技能修正与复验 | [UC08](#uc08) |
| <a id="sa06"></a>SA06 | 成果经验提取与入库 | [UC07](#uc07)、[UC08](#uc08) |
| <a id="sa07"></a>SA07 | 生成任务分解与责任分配 | [UC11](#uc11)、[UC12](#uc12) |
| <a id="sa08"></a>SA08 | 资产复用与构建方式选择 | [UC12](#uc12) |
| <a id="sa09"></a>[SA09](./image/analysis/SA09.svg) | 子任务申请与递归委派 | [UC12](#uc12) |
| <a id="sa10"></a>[SA10](./image/analysis/SA10.svg) | Agent工具调用与执行结果回传 | [UC12](#uc12) |
| <a id="sa11"></a>SA11 | 并行任务调度 | [UC11](#uc11)、[UC12](#uc12)、[UC13](#uc13) |
| <a id="sa12"></a>SA12 | 局部候选提交与检查 | [UC12](#uc12) |
| <a id="sa13"></a>[SA13](./image/analysis/SA13.svg) | 并行结果装配与冲突处理 | [UC11](#uc11)、[UC12](#uc12) |
| <a id="sa14"></a>[SA14](./image/analysis/SA14.svg) | 局部返工与重新验证 | [UC12](#uc12)、[UC14](#uc14) |
| <a id="sa15"></a>SA15 | 任务暂停与继续 | [UC13](#uc13) |
| <a id="sa16"></a>SA16 | 任务取消与资源回收 | [UC13](#uc13) |
| <a id="sa17"></a>SA17 | 待决问题处理 | [UC10](#uc10)、[UC11](#uc11)、[UC13](#uc13) |
| <a id="sa18"></a>[SA18](./image/analysis/SA18.svg) | 检查点恢复 | [UC13](#uc13)、[UC27](#uc27) |
| <a id="sa19"></a>SA19 | 场景质量综合检查 | [UC14](#uc14) |
| <a id="sa20"></a>[SA20](./image/analysis/SA20.svg) | 成果验收与正式修订提交 | [UC14](#uc14) |
| <a id="sa21"></a>SA21 | 场景加载与预览更新 | [UC15](#uc15)、[UC17](#uc17)、[UC21](#uc21) |
| <a id="sa22"></a>SA22 | 平台预览转换与差异识别 | [UC15](#uc15) |
| <a id="sa23"></a>SA23 | 场景查询与选区确定 | [UC16](#uc16)、[UC18](#uc18) |
| <a id="sa24"></a>SA24 | 编辑影响范围分析 | [UC17](#uc17)、[UC18](#uc18)、[UC19](#uc19) |
| <a id="sa25"></a>SA25 | 用户锁与空间约束检查 | [UC17](#uc17)、[UC18](#uc18)、[UC19](#uc19)、[UC20](#uc20)、[UC21](#uc21) |
| <a id="sa26"></a>SA26 | 参数化构件重建 | [UC17](#uc17) |
| <a id="sa27"></a>SA27 | 修改候选生成与依赖检查 | [UC18](#uc18) |
| <a id="sa28"></a>SA28 | 候选差异分析与组合 | [UC20](#uc20) |
| <a id="sa29"></a>SA29 | 编辑操作记录与状态恢复 | [UC17](#uc17)、[UC21](#uc21) |
| <a id="sa30"></a>SA30 | 项目身份与工作目录检查 | [UC22](#uc22)、[UC26](#uc26)、[UC27](#uc27) |
| <a id="sa31"></a>SA31 | 世界及资源完整性检查 | [UC23](#uc23)、[UC24](#uc24)、[UC26](#uc26)、[UC27](#uc27) |
| <a id="sa32"></a>SA32 | 工作草稿与编辑状态保存 | [UC23](#uc23)、[UC25](#uc25) |
| <a id="sa33"></a>SA33 | 正式修订生成与保存 | [UC14](#uc14)、[UC20](#uc20)、[UC23](#uc23)、[UC24](#uc24) |
| <a id="sa34"></a>SA34 | 历史版本差异分析 | [UC24](#uc24)、[UC25](#uc25) |
| <a id="sa35"></a>SA35 | 历史内容恢复与依赖检查 | [UC24](#uc24)、[UC25](#uc25) |
| <a id="sa36"></a>SA36 | 分支工作状态切换 | [UC25](#uc25) |
| <a id="sa37"></a>SA37 | 项目依赖收集与打包 | [UC26](#uc26) |
| <a id="sa38"></a>SA38 | 项目导入验证与版本迁移 | [UC26](#uc26) |
| <a id="sa39"></a>SA39 | 异常状态识别与恢复 | [UC27](#uc27) |
| <a id="sa40"></a>SA40 | 资源引用检查与安全清理 | [UC25](#uc25) |
| <a id="sa41"></a>SA41 | 多级预算有效额度计算 | [UC09](#uc09)、[UC28](#uc28) |
| <a id="sa42"></a>SA42 | 模型价格信息获取与核对 | [UC28](#uc28) |
| <a id="sa43"></a>SA43 | 任务成本估算 | [UC09](#uc09)、[UC28](#uc28) |
| <a id="sa44"></a>SA44 | 预算分配与子任务额度申请 | [UC29](#uc29) |
| <a id="sa45"></a>[SA45](./image/analysis/SA45.svg) | 调用费用预留与执行许可检查 | [UC29](#uc29) |
| <a id="sa46"></a>SA46 | 费用结算与未知费用核对 | [UC27](#uc27)、[UC29](#uc29)、[UC30](#uc30) |
| <a id="sa47"></a>SA47 | 预算预警与调整 | [UC13](#uc13)、[UC29](#uc29) |
| <a id="sa48"></a>SA48 | 本机资源监测与动态调度 | [UC29](#uc29) |
| <a id="sa49"></a>SA49 | 资源超限处理 | [UC29](#uc29) |
| <a id="sa50"></a>SA50 | 消耗统计与报告生成 | [UC30](#uc30) |
| <a id="sa51"></a>SA51 | 导出范围及依赖分析 | [UC31](#uc31) |
| <a id="sa52"></a>SA52 | 目标配置与兼容性检查 | [UC31](#uc31)、[UC32](#uc32)、[UC33](#uc33) |
| <a id="sa53"></a>SA53 | 坐标单位及原点转换 | [UC31](#uc31)、[UC32](#uc32)、[UC33](#uc33) |
| <a id="sa54"></a>SA54 | 导出损失预估 | [UC32](#uc32)、[UC33](#uc33)、[UC34](#uc34) |
| <a id="sa55"></a>SA55 | Unity模型转换与优化 | [UC32](#uc32) |
| <a id="sa56"></a>SA56 | Minecraft对象转换策略选择 | [UC33](#uc33) |
| <a id="sa57"></a>[SA57](./image/analysis/SA57.svg) | Minecraft方块映射与空间冲突处理 | [UC33](#uc33) |
| <a id="sa58"></a>SA58 | Minecraft分片及放置关系生成 | [UC33](#uc33) |
| <a id="sa59"></a>SA59 | Agent辅助目标重设计 | [UC33](#uc33)、[UC34](#uc34) |
| <a id="sa60"></a>SA60 | 导出冲突分析与替代方案选择 | [UC32](#uc32)、[UC33](#uc33)、[UC34](#uc34) |
| <a id="sa61"></a>SA61 | 导出文件生成与完整性检查 | [UC32](#uc32)、[UC33](#uc33)、[UC35](#uc35) |
| <a id="sa62"></a>SA62 | 导出报告生成 | [UC35](#uc35) |
| <a id="sa63"></a>[SA63](./image/analysis/SA63.svg) | 增量导出影响分析 | [UC35](#uc35) |

| SA04　技能隔离试做与验证 · [PlantUML 源码](./image/analysis/plantuml/SA04.puml) | SA09　递归委派 · [PlantUML 源码](./image/analysis/plantuml/SA09.puml) |
| --- | --- |
| [![SA04 技能隔离试做与验证](./image/analysis/SA04.svg)](./image/analysis/SA04.svg) | [![SA09 递归委派](./image/analysis/SA09.svg)](./image/analysis/SA09.svg) |

| SA10　工具执行与回执 · [PlantUML 源码](./image/analysis/plantuml/SA10.puml) | SA13　并行成果装配 · [PlantUML 源码](./image/analysis/plantuml/SA13.puml) |
| --- | --- |
| [![SA10 工具执行与回执](./image/analysis/SA10.svg)](./image/analysis/SA10.svg) | [![SA13 并行成果装配](./image/analysis/SA13.svg)](./image/analysis/SA13.svg) |

| SA14　局部返工与复验 · [PlantUML 源码](./image/analysis/plantuml/SA14.puml) | SA18　恢复指定检查点 · [PlantUML 源码](./image/analysis/plantuml/SA18.puml) |
| --- | --- |
| [![SA14 局部返工与复验](./image/analysis/SA14.svg)](./image/analysis/SA14.svg) | [![SA18 恢复指定检查点](./image/analysis/SA18.svg)](./image/analysis/SA18.svg) |

| SA20　成果验收与提交 · [PlantUML 源码](./image/analysis/plantuml/SA20.puml) | SA45　并发费用预留 · [PlantUML 源码](./image/analysis/plantuml/SA45.puml) |
| --- | --- |
| [![SA20 成果验收与提交](./image/analysis/SA20.svg)](./image/analysis/SA20.svg) | [![SA45 并发费用预留](./image/analysis/SA45.svg)](./image/analysis/SA45.svg) |

| SA57　方块映射与争格处理 · [PlantUML 源码](./image/analysis/plantuml/SA57.puml) | SA63　增量导出影响分析 · [PlantUML 源码](./image/analysis/plantuml/SA63.puml) |
| --- | --- |
| [![SA57 方块映射与争格处理](./image/analysis/SA57.svg)](./image/analysis/SA57.svg) | [![SA63 增量导出影响分析](./image/analysis/SA63.svg)](./image/analysis/SA63.svg) |

<a id="models"></a>

#### 2.3.2 数据建模

##### 2.3.2.1 分析对象识别与建模原则

从用例中识别需要长期追踪的业务身份、能够独立变化的状态、一次交互产生的记录及负责协调的对象。例如“接受灯具修改”涉及对比界面、接受控制、候选、灯具状态、修订和回执。用户所见版本与写入版本必须一致，因此把候选和接受记录分别建模。查询结果、预览副本和缓存可以按输入重建，不能成为新的世界事实来源。

| 分析视角 | 识别依据 | 以接受吊灯修改为例 |
|---|---|---|
| 边界类 | 接收输入或向用户、服务及工具交付信息 | 对比视图呈现同一视角下的旧灯和候选，并送交用户选择 |
| 控制类 | 对一次业务请求的顺序、分支和结果负责 | 接受控制核对版本、用户锁、约束及未处理的依赖 |
| 实体类 | 保持可识别的业务状态及其约束 | 候选引用变更集，接受记录把确认内容与正式修订关联 |

CD 为分析类图。三栏分别表示类名、属性和操作，− 与 + 分别标识私有和公开成员。实线表示关联，实心菱形位于组合关系的整体端，空心三角指向一般类，虚线箭头指向被依赖的对象。关联端的 1、0..1、0..* 和 1..* 分别表示恰好一个、可选一个、任意多个和至少一个。OD 为某一时刻的对象图，带下划线的标题给出实例名和类型，连线表示实例之间的具体联系。不同视图中的同名类具有同一含义。为便于阅读，类图只列关键属性及局部关系，类表补足类型、职责与约束。操作签名用于说明责任，接口实现留待设计阶段。

| 补充关系 | 业务约束 |
|---|---|
| Task 到 Task | 每个子任务有一个父任务，父任务可有多个子任务。依赖可以跨越父子树。调度时还需独立检查依赖环。 |
| AgentInstance、AgentSession 与 TaskAssignment | 一个实例可先后承担多次分配。一次分配固定一个执行者。会话保留上下文版本及往返消息，重派时保留前次尝试。 |
| Candidate 的特化 | LayoutCandidate 用于规划选择，GenerationCandidate 面向整场交付，ModificationCandidate 记录相对基础状态的变更。只有后两类可提交正式成果。 |
| SceneObject 到 ObjectState | 每个快照内同一身份至多选取一个状态。父子关系和局部变换随状态改变，跨区域联系单列。 |
| Branch、Revision 与 AcceptanceRecord | 新分支可以指向已有修订。每次成功接受恰好对应一份正式修订，手动提交无需生成候选。修订可记录多个来源。 |
| ExportProfile 的特化 | UnityExportProfile 和 MinecraftExportProfile 共享源范围、原点和版本条件。每次导出只绑定一种目标配置。 |

<a id="model1"></a>

##### 2.3.2.2 系统总体分析类模型

**对应 UC01–35**　Project 持有 World 身份和至少一个 Branch。首次提交前当前修订允许为空。WorldSnapshot 固定一个确定状态，同一 SceneObject 可在多个快照中对应不同 ObjectState。Task 的父子关系描述设计责任，场景树描述对象归属。一个任务可设计多个对象，一个对象也可在不同修订中由多个任务先后处理。

| 类别 | 分析类与职责 |
| --- | --- |
| 边界 | `ProjectWorkspace`　项目工作台 |
| 控制 | `ProjectController`　协调项目与世界身份 |
| 补充对象 | `ProjectSettings`　记录全局配置的项目覆盖项，字段包括默认连接、学习开关、预算和资源预设<br>`WorldSettings`　记录世界根对象、边界、轴向、长度与环境设置 |

[![CD01 系统总体](./image/analysis/CD01.svg)](./image/analysis/CD01.svg)

图 CD01　系统总体　·　[PlantUML 源码](./image/analysis/plantuml/CD01.puml)

| 分析类 | 主要属性及类型 | 主要操作 |
| --- | --- | --- |
| 项目<br>`Project` | `projectId:ProjectID`<br>`name:String`<br>`location:Path`<br>`formatVersion:Version` | `rename(name):Result` |
| 世界<br>`World` | `worldId:WorldID`<br>`name:String` | `resolve(ref):ObjectState` |
| 设计分支<br>`Branch` | `branchId:BranchID`<br>`name:String` | `head():Revision[0..1]` |
| 正式修订<br>`Revision` | `revisionId:RevisionID`<br>`summary:String`<br>`source:RevisionSource` | `compare(other):ChangeSet` |
| 任务<br>`Task` | `taskId:TaskID`<br>`status:TaskStatus`<br>`phase:Phase`<br>`priority:Priority`<br>`depth:Integer` | `ready():Boolean` |
| 世界快照<br>`WorldSnapshot` | `hash:Digest`<br>`units:Units`<br>`axes:Frame` | `find(id):ObjectState` |
| 智能体实例<br>`AgentInstance` | `agentId:AgentID`<br>`status:AgentStatus` | `requestTool(action):Request` |
| 场景对象<br>`SceneObject` | `objectId:ObjectID` | `stateAt(snapshot):ObjectState` |

| 重点对象 | 属性含义 | 操作条件与结果 |
| --- | --- | --- |
| Project | projectId 是复制项目时重新分配的身份，location 是可变目录。 | rename(name) 要求名称合法且范围内可用。成功保留项目及世界身份，冲突时原名不变。 |
| Revision | revisionId 区分正式提交，source 区分生成、局部修改、手动保存、恢复和迁移。 | compare(other) 要求双方可读，输出对象级 ChangeSet，比较操作不推进分支。 |
| Task | status 表示执行状态，phase 表示业务阶段，depth 只计算任务分解层级。 | ready() 核对依赖、操作范围、费用与并发条件，未满足时登记具体等待原因。 |
| WorldSnapshot | hash 标识内容，units、axes 给出变换基准。 | find(id) 以指定快照为范围，未找到时返回缺失诊断，不能退回其他分支同名对象。 |
| AgentInstance | agentId 唯一，角色配置和上下文按分配固定。 | requestTool(action) 产生请求，只有本地程序通过校验才执行。超范围转为调整请求。 |

<a id="model2"></a>

##### 2.3.2.3 模型与服务配置子系统分析类模型

**对应 UC01–04**　角色可跟随默认模型、显式绑定或在许可列表中动态选择。一个连接可以使用多个模型。ModelDefinition 的声明能力由模型名称和官方说明确定，CapabilityTestResult 保存连接特定的实测结果。两者均不能扩大外发范围。

| 类别 | 分析类与职责 |
| --- | --- |
| 边界 | `AgentConfigurationView`　连接与角色设置<br>`ModelServiceGateway`　模型请求及响应<br>`CredentialGateway`　本机凭据访问 |
| 控制 | `ModelSelector`　选择获准模型<br>`CapabilityEvaluator`　综合声明、测试、工具及环境 |
| 补充对象 | `CredentialReference`　保存凭据标识与掩码<br>`ModelCapability`　记录模态、动作模式、上下文和用量反馈<br>`ExecutionEnvironment`　登记解释器、工具版本及实测能力 |

[![CD02 模型与服务配置](./image/analysis/CD02.svg)](./image/analysis/CD02.svg)

图 CD02　模型与服务配置　·　[PlantUML 源码](./image/analysis/plantuml/CD02.puml)

| 分析类 | 主要属性及类型 | 主要操作 |
| --- | --- | --- |
| 模型提供方<br>`ModelProvider` | `name:String`<br>`protocols:Protocol[*]` | `supports(protocol):Boolean` |
| 模型连接<br>`ModelConnection` | `endpoint:URI`<br>`credential:CredentialRef` | `invalidate():Result` |
| 模型定义<br>`ModelDefinition` | `modelId:ModelID`<br>`version:Version` | `declares(action):Boolean` |
| 能力测试<br>`CapabilityTestResult` | `mode:Mode`<br>`outcome:Verdict`<br>`time:Time` | `validFor(binding):Boolean` |
| 计价规则<br>`ModelPricing` | `currency:Currency`<br>`unit:Unit`<br>`period:Interval`<br>`source:URI` | `estimate(usage):Money` |
| 角色配置<br>`AgentProfile` | `mode:SelectionMode`<br>`retryLimit:Integer` | `resolve(task):Binding` |

<a id="model3"></a>

##### 2.3.2.4 知识、技能与资产管理子系统分析类模型

**对应 UC05–08**　知识提供证据，技能提供可复用步骤，资产提供构建结果。三类资源均可属于内置、项目或全局范围。全局资源变动不应破坏项目已固定的版本及必要副本。学习默认纳入项目，跨项目复用由用户决定。

| 类别 | 分析类与职责 |
| --- | --- |
| 边界 | `KnowledgeView`　资料与定位<br>`SkillView`　技能版本和依赖<br>`AssetView`　资源检查与预览 |
| 控制 | `KnowledgeController`　更新条目及索引<br>`SkillController`　启停版本<br>`AssetController`　导入、实例化及依赖检查 |
| 补充对象 | `KnowledgeSource`　记录作者、原始定位、版本及可得限制<br>`SourceReference`　指向页码、图片区域或网页片段<br>`LearningCandidate`　关联已接受修订、提取内容及复用价值 |

[![CD03 知识、技能与资产](./image/analysis/CD03.svg)](./image/analysis/CD03.svg)

图 CD03　知识、技能与资产　·　[PlantUML 源码](./image/analysis/plantuml/CD03.puml)

| 分析类 | 主要属性及类型 | 主要操作 |
| --- | --- | --- |
| 知识库<br>`KnowledgeBase` | `scope:Scope`<br>`name:String` | `search(query):Hit[*]` |
| 知识条目<br>`KnowledgeEntry` | `title:String`<br>`category:Category`<br>`version:Version` | `fragments():Reference[*]` |
| 技能<br>`Skill` | `skillId:SkillID`<br>`kind:SkillKind` | `versions():SkillVersion[*]` |
| 技能版本<br>`SkillVersion` | `version:Version`<br>`hash:Digest` | `matches(brief):Boolean` |
| 资产<br>`Asset` | `assetId:AssetID`<br>`version:Version`<br>`unit:Unit` | `instantiate():AssetInstance` |
| 技能登记<br>`SkillRegistration` | `scope:Scope`<br>`enabled:Boolean` | `activate(version):Result` |

| 重点对象 | 属性含义 | 操作条件与结果 |
| --- | --- | --- |
| SkillVersion | version 与 hash 固定说明、依赖、规则及样件。 | matches(brief) 核对用途、验证范围、工具及当前许可。未覆盖的关键特征形成缺口。 |

<a id="model4"></a>

##### 2.3.2.5 地图生成子系统分析类模型

**对应 UC09–14**　一次 UserRequest 形成一个根任务和可修订要求集合。TaskBrief 记录目标版本与授权工作量，TaskResult 区分局部可装配和整场可验收。LayoutCandidate、GenerationCandidate 和 ModificationCandidate 共享候选身份与比较逻辑。技能候选及导出副本独立处理。

| 类别 | 分析类与职责 |
| --- | --- |
| 边界 | `GenerationView`　输入和方案确认<br>`AgentMonitorView`　分层进度<br>`QualityReviewView`　证据及接受 |
| 控制 | `TaskController`　维护阶段与状态<br>`CandidateController`　比较并复核接受内容<br>`QualityController`　组织检查 |
| 补充对象 | `LayoutCandidate`　关联二维平面、白模、入口及共享边界<br>`GenerationCandidate`　关联快照、未决项和验收摘要<br>`RequirementLink`　把要求与对象、区域、适用版本及证据多对多关联 |

[![CD04 地图生成](./image/analysis/CD04.svg)](./image/analysis/CD04.svg)

图 CD04　地图生成　·　[PlantUML 源码](./image/analysis/plantuml/CD04.puml)

| 分析类 | 主要属性及类型 | 主要操作 |
| --- | --- | --- |
| 用户请求<br>`UserRequest` | `text:Text`<br>`inputs:Reference[*]` | `extract():RequirementSet` |
| 需求集合<br>`RequirementSet` | `version:Version`<br>`confirmed:Boolean` | `diff(other):ChangeSet` |
| 任务书<br>`TaskBrief` | `goal:Text`<br>`version:Version`<br>`frame:Frame` | `checkScope():Verdict` |
| 任务结果<br>`TaskResult` | `status:Status`<br>`openIssues:IssueID[*]` | `deliver():Reference` |
| 候选方案<br>`Candidate` | `candidateId:ID`<br>`hash:Digest`<br>`status:Status` | `compare(base):ChangeSet` |
| 质量报告<br>`QualityReport` | `scope:Scope`<br>`verdict:Verdict` | `blocking():Issue[*]` |
| 接受记录<br>`AcceptanceRecord` | `requestId:ID`<br>`hash:Digest`<br>`acceptedAt:Time` | `receipt():RevisionID` |

| 重点对象 | 属性含义 | 操作条件与结果 |
| --- | --- | --- |
| Candidate | candidateId 和内容校验值共同标识用户见到的方案。 | compare(base) 核对基础状态和依赖。失效时撤回接受入口，重检后展示新差异。 |

<a id="model5"></a>

##### 2.3.2.6 地图预览与编辑子系统分析类模型

**对应 UC15–21**　选区由对象引用和可选空间范围组成。任务冻结随执行状态结束，用户锁持续有效。一次拖动对应一条 OperationRecord，记录所指向的 ChangeSet 聚合有序 ChangeItem。部分接受必须重新组合、复检并再次向用户展示。

| 类别 | 分析类与职责 |
| --- | --- |
| 边界 | `SceneEditor`　预览和直接操作<br>`CandidateComparisonView`　差异与反馈<br>`HistoryView`　撤销路径 |
| 控制 | `EditingHistoryController`　恢复草稿操作<br>`LockController`　复核间接改变<br>`ImpactAnalysisController`　计算依赖影响 |
| 补充对象 | `ObjectReference`　指定世界、对象及必要的快照或草稿版本<br>`OperationRecord`　关联前后状态和变更<br>`ChangeItem`　记录属性、资源及关系变化<br>`TaskReservation`　限定写入对象、任务和释放条件 |

[![CD05 预览与编辑](./image/analysis/CD05.svg)](./image/analysis/CD05.svg)

图 CD05　预览与编辑　·　[PlantUML 源码](./image/analysis/plantuml/CD05.puml)

| 分析类 | 主要属性及类型 | 主要操作 |
| --- | --- | --- |
| 工作草稿<br>`WorkingDraft` | `draftId:ID`<br>`savedAt:Time` | `apply(change):Result` |
| 操作历史<br>`OperationHistory` | `position:Integer`<br>`limit:Integer` | `undo():Result` |
| 修改候选<br>`ModificationCandidate` | `base:Reference`<br>`feedback:Text` | `combine(items):Candidate` |
| 变更集<br>`ChangeSet` | `changeId:ID`<br>`scope:Scope` | `affected():Reference[*]` |
| 用户锁<br>`UserLock` | `kind:LockType`<br>`target:Reference`<br>`baseline:Reference` | `blocks(change):Boolean` |

<a id="model6"></a>

##### 2.3.2.7 项目与历史版本管理子系统分析类模型

**对应 UC22–27**　每个非初始 Revision 有一个直接父修订，允许多个后继。迁移其他分支成果仅增加来源引用。Branch 关联起点及当前修订，不独占共享历史。每个分支最多一个活动草稿。正式内容不可改写，历史恢复以新修订表达。

| 类别 | 分析类与职责 |
| --- | --- |
| 边界 | `ProjectManagerView`　本地目录<br>`HistoryView`　版本树<br>`RecoveryView`　恢复选项<br>`PackageView`　迁移清单 |
| 控制 | `BranchController`　分支管理<br>`RevisionController`　提交和恢复<br>`RecoveryController`　核对中断<br>`PackageController`　打包和迁移 |
| 补充对象 | `TaskCheckpoint`　引用有效步骤、任务书版本、产物、用量与待核对请求<br>`PackageManifest`　记录格式版本、单位、坐标、成员、依赖及校验值 |

[![CD06 项目与版本](./image/analysis/CD06.svg)](./image/analysis/CD06.svg)

图 CD06　项目与版本　·　[PlantUML 源码](./image/analysis/plantuml/CD06.puml)

**归属与恢复**　从 r7 建立第二条路线，两条分支都可指向 r7。主分支随后接受新灯具生成 r8，另一分支仍可从 r7 继续。删除第二分支时，只有它独有的历史才被删除。清理按正式修订、草稿、候选、检查点、资产和工具配方的引用判断。不能因移除一个分支入口而使 r8 缺少材质。

<a id="model7"></a>

##### 2.3.2.8 预算与资源管理子系统分析类模型

**对应 UC28–30**　用户设置的上限、任务获得的预算份额、执行前预留与结算记录各有身份。分配份额不重复计费。用量是原始观测，费用来源分为平台回执、按价计算、估算或未知。界面以已用、预留、剩余为主，待核对金额在预留内标注。

| 类别 | 分析类与职责 |
| --- | --- |
| 边界 | `BudgetSettingsView`　额度及预设<br>`CostEstimationView`　方案比较<br>`ResourceMonitorView`　负载<br>`ConsumptionReportView`　统计 |
| 控制 | `BudgetController`　核定额度<br>`PricingController`　核对适用价格<br>`CostController`　预留结算<br>`ResourceController`　资源派发与回收 |
| 补充对象 | `CostEstimate`　关联阶段、方案、复用率、预计时间及费用区间<br>`ResourceProfile`　配置并发、内存、显存和临时空间限制<br>`ResourceSnapshot`　记录时刻、负载与进程数<br>`ResourceAllocation`　关联任务、已占额度及回收状态<br>`ConsumptionReport`　按项目、任务、角色、模型和阶段列明统计范围、费用及未知用量 |

[![CD07 预算及资源](./image/analysis/CD07.svg)](./image/analysis/CD07.svg)

图 CD07　预算及资源　·　[PlantUML 源码](./image/analysis/plantuml/CD07.puml)

| 分析类 | 主要属性及类型 | 主要操作 |
| --- | --- | --- |
| 预算<br>`Budget` | `limit:Money[0..1]`<br>`period:Period`<br>`scope:Scope` | `remaining():Money` |
| 任务份额<br>`BudgetAllocation` | `amount:Money`<br>`task:TaskID` | `release():Money` |
| 费用预留<br>`CostReservation` | `upperBound:Money`<br>`status:Status` | `settle(usage):Result` |
| 费用记录<br>`CostRecord` | `amount:Money[0..1]`<br>`basis:CostBasis` | `reconcile(receipt):Result` |
| 模型调用<br>`ModelInvocation` | `invocationId:ID`<br>`status:Status` | `complete(response):Result` |
| 用量记录<br>`UsageRecord` | `input:Integer`<br>`output:Integer`<br>`cached:Integer` | `price(rule):Money` |

| 重点对象 | 属性含义 | 操作条件与结果 |
| --- | --- | --- |
| CostReservation | upperBound 是单次调用的保守金额，未核对金额占用原预留。 | settle(usage) 需要可信用量及计价依据或平台回执，同一调用结算一次，退回未用部分。 |

**费用示例**　有效余量为各层“上限减已用减预留”中的最小值，未设置金额上限的层次不参与取最小值。若任务上限 10 元，已用 4.20 元，在途 1.50 元，另有待核对 0.80 元，则可用 3.50 元。子任务领到的份额只限制其支配范围。当只余 0.50 元而两个任务各申请 0.30 元时，至多一个请求能得到派发凭证。

[![OD22 任务份额与调用预留](./image/analysis/OD22.svg)](./image/analysis/OD22.svg)

图 OD22　任务份额与调用预留　·　[PlantUML 源码](./image/analysis/plantuml/OD22.puml)

<a id="model8"></a>

##### 2.3.2.9 地图导出子系统分析类模型

**对应 UC31–35**　ExportTask 特化 Task，恰好指向一个 Revision、一个 TargetPlatform 和一份固定配置。ExportProfile 派生 UnityExportProfile 与 MinecraftExportProfile。每次尝试建立一条记录，可生成零至多个文件。ObjectMapping 支持源对象与目标元素多对多。记录改写及省略原因。

| 类别 | 分析类与职责 |
| --- | --- |
| 边界 | `ExportConfigurationView`　范围和目标<br>`ExportConflictView`　冲突选择<br>`ExportHistoryView`　历史及输出文件 |
| 控制 | `ExportController`　组织转换<br>`ExportValidationController`　文件检查<br>`ExportRecordController`　登记交付及复用来源 |
| 补充对象 | `ExportScope`　选区、纳入依赖、原点和尺度<br>`TargetPlatform`　名称、版本与表达限制<br>`ExportAdapter`　声明兼容范围及可写格式<br>`ConversionLoss`　特征、处理方式及残余差异<br>`ExportConflict`　特化 Issue，记录可选替代和必需项<br>`UnityExportProfile`　静态模型参数<br>`MinecraftExportProfile`　版本及方块转换参数 |

[![CD08 单平台导出](./image/analysis/CD08.svg)](./image/analysis/CD08.svg)

图 CD08　单平台导出　·　[PlantUML 源码](./image/analysis/plantuml/CD08.puml)

| 分析类 | 主要属性及类型 | 主要操作 |
| --- | --- | --- |
| 导出任务<br>`ExportTask` | `exportId:ID`<br>`status:Status` | `affectedFiles():FileRef[*]` |
| 导出配置<br>`ExportProfile` | `version:Version`<br>`origin:Point` | `validate():Verdict` |
| 导出记录<br>`ExportRecord` | `source:RevisionID`<br>`status:Status` | `repeat():ExportTask` |
| 导出报告<br>`ExportReport` | `warnings:Text[*]`<br>`units:Units` | `losses():ConversionLoss[*]` |
| 导出文件<br>`ExportArtifact` | `format:Format`<br>`hash:Digest` | `parse():Verdict` |
| 对象映射<br>`ObjectMapping` | `source:ObjectID`<br>`target:ElementRef[*]` | `trace():Reference[*]` |

| 重点对象 | 属性含义 | 操作条件与结果 |
| --- | --- | --- |
| ExportTask | exportId 标识单目标尝试，源修订、选区与配置在发起时固定。 | affectedFiles() 检查历史清单、边界和共享依赖。无法证明可复用时返回全部文件。 |

**目标配置**　UnityExportProfile 指定网格合并、LOD、材质、纹理和分区。MinecraftExportProfile 指定 Java 版本、数据版本、空气处理和分片。比例恒为每米一格。一个对象可落入多个分片，多个对象也可能合并为同一目标网格或方块。清单记录原对象、目标元素、变换、保留／近似／省略／不支持／失败的特征及原因。仅允许对次要细节实施已允许的近似。

| OD24　图书馆静态模型导出 · [PlantUML 源码](./image/analysis/plantuml/OD24.puml) | OD25　图书馆方块文件导出 · [PlantUML 源码](./image/analysis/plantuml/OD25.puml) |
| --- | --- |
| [![OD24 图书馆静态模型导出](./image/analysis/OD24.svg)](./image/analysis/OD24.svg) | [![OD25 图书馆方块文件导出](./image/analysis/OD25.svg)](./image/analysis/OD25.svg) |

<a id="model9"></a>

##### 2.3.2.10 多智能体协作专题模型

**对应 UC02、03、08–14、18、29**　角色描述长期职责，配置描述可变的运行条件，实例负责运行，会话保存交互。一个实例同一时刻承担至多一个活动任务并保持至多一个活动会话。重新分配前结束原分配，重试另建执行记录。实例结束后任务仍可通过检查点恢复。

| 类别 | 分析类与职责 |
| --- | --- |
| 边界 | `AgentMonitorView`　任务树、主要决定及待决项 |
| 控制 | `AgentCoordinator`　整理协作请求<br>`AgentManager`　管理实例<br>`TaskScheduler`　核对依赖及预算后派发<br>`DelegationController`　审核递归<br>`ContextController`　筛选可见内容<br>`MessageController`　传递及去重<br>`AssemblyController`　复核装配 |
| 补充对象 | `AgentCapability`　角色实际可用的模型、技能和工具组合<br>`DelegationRequest`　申请者、子目标、预算和停止条件<br>`ChangeRequest`　越界调整的原因、影响与决定<br>`DecisionRecord`　重要选择、来源、采用依据与作用范围<br>`ArtifactReference`　产物标识和版本 |

[![CD09 MAS 角色与实例](./image/analysis/CD09.svg)](./image/analysis/CD09.svg)

图 CD09　MAS 角色与实例　·　[PlantUML 源码](./image/analysis/plantuml/CD09.puml)

| 分析类 | 主要属性及类型 | 主要操作 |
| --- | --- | --- |
| 角色<br>`AgentRole` | `roleId:RoleID`<br>`duties:Text`<br>`actions:Action[*]` | `accepts(brief):Boolean` |
| 行为策略<br>`AgentPolicy` | `scope:Scope`<br>`actions:Action[*]` | `allows(action):Boolean` |
| 会话<br>`AgentSession` | `sessionId:ID`<br>`status:Status` | `close():Result` |
| 有效上下文<br>`AgentContext` | `version:Version`<br>`tokenLimit:Integer` | `select(task):ContextItem[*]` |

[![CD10 任务分解与调度](./image/analysis/CD10.svg)](./image/analysis/CD10.svg)

图 CD10　任务分解与调度　·　[PlantUML 源码](./image/analysis/plantuml/CD10.puml)

| 分析类 | 主要属性及类型 | 主要操作 |
| --- | --- | --- |
| 任务依赖<br>`TaskDependency` | `kind:DependencyType`<br>`version:Version` | `satisfied():Boolean` |
| 任务范围<br>`TaskScope` | `readable:Ref[*]`<br>`writable:Ref[*]` | `allows(change):Boolean` |
| 任务分配<br>`TaskAssignment` | `executor:ID`<br>`assignedAt:Time` | `end():Result` |
| 执行尝试<br>`TaskExecution` | `attempt:Integer`<br>`status:Status` | `checkpoint():Reference` |

[![CD11 上下文、消息与成果](./image/analysis/CD11.svg)](./image/analysis/CD11.svg)

图 CD11　上下文、消息与成果　·　[PlantUML 源码](./image/analysis/plantuml/CD11.puml)

| 分析类 | 主要属性及类型 | 主要操作 |
| --- | --- | --- |
| 协作消息<br>`AgentMessage` | `messageId:ID`<br>`kind:MessageType`<br>`replyTo:ID[0..1]` | `validFor(task):Boolean` |
| 共享工作空间<br>`SharedWorkspace` | `scope:Scope`<br>`version:Version` | `publish(ref):Result` |
| 上下文条目<br>`ContextItem` | `source:Reference`<br>`priority:Priority` | `necessary():Boolean` |
| 工作产物<br>`Artifact` | `kind:ArtifactType`<br>`version:Version`<br>`hash:Digest` | `resolve():Reference` |

**任务与角色**　T000 表示校园请求，T300 的规划边界是阅览室任务的前提。T410 图书馆下的 T413 阅览室可以申请 T415 吊灯，由 E-06 承担。同一执行任务最多一个当前执行者，多方案分别创建子任务。每个非根任务只有一个直接父任务。TaskDependency 的前后端各指向一个任务，单轮依赖不得成环。任务树表达责任，依赖边表达何时具备执行条件。子任务依赖稳定的局部接口时，可在上级尚未结束时开始。

**动作与上下文**　请求身份、接收方、消息类型、关联任务、基础状态及回复关系由 AgentMessage 记录。普通本地查询可以同步返回，耗时请求异步交付。父任务等待期间不占用模型调用。用户偏好默认限当前项目，确认后可全局保存或删除。上下文包含公共规则、角色、任务书、硬要求、局部对象、可用技能与工具、必要反馈及预算。优先压缩重复资料和较早的成功回执。硬要求、锁、任务版本、必要动作定义和未解决错误不可静默截断。仍然过长则缩小任务。

**并行与返工**　布局版本相同并不保证两个变更可同时成立。书架和桌子可能各自选择同一块空地。装配程序必须同时复查对象版本和读取过的空间范围，冲突交共同上级按影响范围选择局部返工。反复争议超过协调上限时提交待决问题。成果通过版本引用传递，已验证且无依赖变化的部分继续复用。

| OD01　六种角色与并行实例 · [PlantUML 源码](./image/analysis/plantuml/OD01.puml) | OD02　任务分解与分配 · [PlantUML 源码](./image/analysis/plantuml/OD02.puml) |
| --- | --- |
| [![OD01 六种角色与并行实例](./image/analysis/OD01.svg)](./image/analysis/OD01.svg) | [![OD02 任务分解与分配](./image/analysis/OD02.svg)](./image/analysis/OD02.svg) |

| OD03　共享工作空间 · [PlantUML 源码](./image/analysis/plantuml/OD03.puml) | OD04　成果逐级装配 · [PlantUML 源码](./image/analysis/plantuml/OD04.puml) |
| --- | --- |
| [![OD03 共享工作空间](./image/analysis/OD03.svg)](./image/analysis/OD03.svg) | [![OD04 成果逐级装配](./image/analysis/OD04.svg)](./image/analysis/OD04.svg) |

<a id="model10"></a>

##### 2.3.2.11 WIR 世界源数据专题模型

**对应 UC06、11–27、31–35**　主世界在各分支保持同一身份。场景树只有一个根，非根对象只有一个父对象。树内不允许环。关系、空间相交和业务归属独立于层级。状态变化保留对象身份，未变化的模型、材质和对象状态可以共享。

| 类别 | 分析类与职责 |
| --- | --- |
| 边界 | `SceneEditor`　层级、选区、局部变换及诊断 |
| 控制 | `TransformController`　变换传播<br>`SpatialQueryController`　测量<br>`PlacementController`　候选位置<br>`ConstraintController`　规则<br>`CollisionController`　接触<br>`ConnectivityController`　路线<br>`SpatialValidationController`　复合检查 |
| 补充对象 | `SpatialIndex`　可重建的范围索引<br>`SpatialQueryResult`　实测值、精度、坐标系、版本及未检内容<br>`ConnectionPort`　锚点、方向、尺寸和适配条件<br>`TraversalProfile`　高度、宽度、步高、坡度与跳跃条件 |

[![CD12 WIR 身份与层级](./image/analysis/CD12.svg)](./image/analysis/CD12.svg)

图 CD12　WIR 身份与层级　·　[PlantUML 源码](./image/analysis/plantuml/CD12.puml)

| 分析类 | 主要属性及类型 | 主要操作 |
| --- | --- | --- |
| 对象状态<br>`ObjectState` | `name:String`<br>`type:ObjectType`<br>`version:Version` | `worldTransform():Transform` |
| 逻辑区域<br>`Region` | `purpose:Tag[*]`<br>`bounds:Bounds` | `overlaps(object):Boolean` |
| 子场景<br>`SubScene` | `root:Reference`<br>`frame:Frame` | `load(scope):Result` |
| 空间变换<br>`Transform` | `translation:Vector3`<br>`rotation:Rotation`<br>`scale:Vector3` | `toWorld(point):Point` |

| 重点对象 | 属性含义 | 操作条件与结果 |
| --- | --- | --- |
| ObjectState | type 和 name 表达具体版本的语义。每个状态关联局部变换及至多一种主要几何来源。 | worldTransform() 沿唯一父链计算世界变换，缺父节点或循环则停止并定位异常。 |

[![CD13 几何、材质与实例](./image/analysis/CD13.svg)](./image/analysis/CD13.svg)

图 CD13　几何、材质与实例　·　[PlantUML 源码](./image/analysis/plantuml/CD13.puml)

| 分析类 | 主要属性及类型 | 主要操作 |
| --- | --- | --- |
| 几何来源<br>`Geometry` | `kind:ShapeType`<br>`unit:Unit` | `bounds():Bounds` |
| 材质绑定<br>`MaterialBinding` | `slot:Name`<br>`override:Boolean` | `resolve():Material` |
| 构建配方<br>`ConstructionRecipe` | `version:Version`<br>`seed:Integer[0..1]` | `rebuild(params):Artifact` |
| 材质<br>`Material` | `color:Color`<br>`metallic:Real`<br>`roughness:Real` | `textures():Reference[*]` |
| 资产实例<br>`AssetInstance` | `assetVersion:Version`<br>`overrides:Value[*]` | `derive():Asset` |

| 重点对象 | 属性含义 | 操作条件与结果 |
| --- | --- | --- |
| ConstructionRecipe | version、seed 联合输入资源、参数和工具版本确定重建条件。 | rebuild(params) 检查范围和依赖，生成候选产物。旧结果在接受前继续有效。 |

[![CD14 空间关系与保护](./image/analysis/CD14.svg)](./image/analysis/CD14.svg)

图 CD14　空间关系与保护　·　[PlantUML 源码](./image/analysis/plantuml/CD14.puml)

| 分析类 | 主要属性及类型 | 主要操作 |
| --- | --- | --- |
| 空间关系<br>`SpatialRelation` | `type:RelationType`<br>`behavior:Policy` | `reevaluate():Verdict` |
| 锚点<br>`Anchor` | `frame:Frame`<br>`position:Point`<br>`direction:Vector3` | `positionIn(frame):Point` |
| 空间约束<br>`SpatialConstraint` | `rule:RuleID`<br>`threshold:Measure` | `check(state):Verdict` |
| 保留空间<br>`ReservedSpace` | `bounds:Bounds`<br>`purpose:Tag` | `intersects(state):Boolean` |

**身份、语义和层级**　图书馆、楼层、房间和灯具共用 SceneObject。根对象无父对象，其余对象在每个快照内有且仅有一个直接父对象。Agent 决定拆分粒度，部位能独立编辑时给予稳定编号。对象组可以没有表面。新增、复制及明确替换产生新身份，重命名和对同一物体重新设计保持身份。新对象不得复用已删除编号，历史恢复可还原原编号。一个主类型可附多个语义标签、别名和有类型、单位、来源的扩展属性。风格等声明可继承的字段允许局部覆盖。

**区域与子场景**　桥梁可与东西两岸和保护区同时相交，仍只保存一件对象。Region 可兼具功能、风格、保护或导出用途。子场景有根对象和局部基准，允许嵌套、卸载并保留边界及跨区引用。依赖实际形状的判断在未加载时须读取相应资源或标为未验证。重新挂接父节点默认保持世界变换，也可显式保持局部变换。不能无损换算时先提示影响。

**几何与编辑**　Geometry 按能力区分基础形体、带孔轮廓挤出、路径与截面扫掠、自由网格、高度场、实例及程序化来源。地表可用高度场，洞穴和悬崖由局部网格补充。参数、工具版本、依赖、种子及结果模型共同支持重建与重开。可选保存原始 Blender 工程。外部手工雕刻的网格经差异确认后成为新的主来源，原配方保留在历史中。重建失败不得丢失旧结果。批量分布保留实际实例清单、稳定标识、变换和例外对象。

**外观与表示**　Material 通过 TextureBinding 引用颜色、法线、粗糙度、金属度、发光和透明度等通道，记录映射所用的 UV。程序化材质可同时保留原定义、通用材质和必要烘焙结果。对象可按构件、分区或实例覆盖材质，改变单个实例几何时建立衍生资源。预览 LOD、碰撞形状和功能检查使用的有效形状分别记录来源及适用精度。不可可靠重建的手调碰撞体作为正式资源保存。

**空间判定**　DesignSpace 表示可布置范围，OccupiedSpace 表示实际占用，ReservedSpace 表示门扇扫掠、通行或检修必须保留的范围。候选放置先按边界筛选，再依据实际形状、允许接触、支撑、朝向和偏好复查及排序。挂点说明位置，连接接口另含方向、宽度及允许误差。附着或支撑关系规定跟随、重算、保持世界位置或仅检查。父级变换不得重复施加。通行检查从入口、通道及房间连接起步，再按角色实际碰撞范围检查净宽、净高、支撑及高差。

| OD05　校园对象层级 · [PlantUML 源码](./image/analysis/plantuml/OD05.puml) | OD06　同一吊灯的版本 · [PlantUML 源码](./image/analysis/plantuml/OD06.puml) |
| --- | --- |
| [![OD05 校园对象层级](./image/analysis/OD05.svg)](./image/analysis/OD05.svg) | [![OD06 同一吊灯的版本](./image/analysis/OD06.svg)](./image/analysis/OD06.svg) |

| OD07　跨区桥梁 · [PlantUML 源码](./image/analysis/plantuml/OD07.puml) | OD08　参数化黄铜吊灯 · [PlantUML 源码](./image/analysis/plantuml/OD08.puml) |
| --- | --- |
| [![OD07 跨区桥梁](./image/analysis/OD07.svg)](./image/analysis/OD07.svg) | [![OD08 参数化黄铜吊灯](./image/analysis/OD08.svg)](./image/analysis/OD08.svg) |

| OD09　共享书桌与实例覆盖 · [PlantUML 源码](./image/analysis/plantuml/OD09.puml) | OD10　雕塑的多精度表示 · [PlantUML 源码](./image/analysis/plantuml/OD10.puml) |
| --- | --- |
| [![OD09 共享书桌与实例覆盖](./image/analysis/OD09.svg)](./image/analysis/OD09.svg) | [![OD10 雕塑的多精度表示](./image/analysis/OD10.svg)](./image/analysis/OD10.svg) |

| OD11　共用门洞与隔墙 · [PlantUML 源码](./image/analysis/plantuml/OD11.puml) | OD12　挂点与净高 · [PlantUML 源码](./image/analysis/plantuml/OD12.puml) |
| --- | --- |
| [![OD11 共用门洞与隔墙](./image/analysis/OD11.svg)](./image/analysis/OD11.svg) | [![OD12 挂点与净高](./image/analysis/OD12.svg)](./image/analysis/OD12.svg) |

| OD13　入口与楼梯通行 · [PlantUML 源码](./image/analysis/plantuml/OD13.puml) | OD14　间接移动与用户锁 · [PlantUML 源码](./image/analysis/plantuml/OD14.puml) |
| --- | --- |
| [![OD13 入口与楼梯通行](./image/analysis/OD13.svg)](./image/analysis/OD13.svg) | [![OD14 间接移动与用户锁](./image/analysis/OD14.svg)](./image/analysis/OD14.svg) |

<a id="model11"></a>

##### 2.3.2.12 RAG 与技能生成专题模型

**对应 UC05–08、10、12、18**　任务所需特征与已有能力比较后生成 CapabilityGap。仅参数不同时沿用原能力。知识不足可检索，工具不足则寻找替代配方或试做程序。研究结果逐条区分资料事实、用户要求、模型推断及原创设计。学习不更新模型权重。

| 类别 | 分析类与职责 |
| --- | --- |
| 边界 | `SkillView`　适用范围、试验依据和来源 |
| 控制 | `RetrievalController`　范围过滤与检索<br>`SkillMatcher`　匹配组合<br>`SkillGenerationController`　候选生成<br>`SkillValidationController`　独立验证<br>`LearningController`　经验提取 |
| 补充对象 | `CapabilityGap`　记录欠缺的能力、证据与受阻任务<br>`RetrievalQuery`　目标、词语、已知条件及额度<br>`RetrievalIndex`　关键词、语义和元数据索引<br>`SkillDependency`　技能版本、必要性及替代项<br>`SkillBinding`　任务固定的版本、校验值与范围<br>`DesignRule`　特征、证据和可检验条件 |

[![CD15 知识检索与技能生成](./image/analysis/CD15.svg)](./image/analysis/CD15.svg)

图 CD15　知识检索与技能生成　·　[PlantUML 源码](./image/analysis/plantuml/CD15.puml)

| 分析类 | 主要属性及类型 | 主要操作 |
| --- | --- | --- |
| 知识片段<br>`KnowledgeFragment` | `locator:Locator`<br>`hash:Digest` | `reference():Reference` |
| 技能候选<br>`SkillCandidate` | `candidateId:ID`<br>`status:Status` | `revise(feedback):CandidateID` |
| 证据<br>`Evidence` | `kind:EvidenceType`<br>`source:Reference` | `appliesTo(scope):Boolean` |
| 技能验证<br>`SkillValidationRecord` | `scope:Scope`<br>`version:Version`<br>`outcome:Verdict` | `validFor(task):Boolean` |
| 测试样件<br>`SkillTestCase` | `inputs:Value[*]`<br>`expected:Rule[*]` | `check(result):Verdict` |

**从缺口到复用**　项目缺少“学院黄铜”吊灯规则时，先排除单纯换色和已有技能组合。C 在内置、项目和获准的全局资料中按对象及特征检索，本地关键词与语义检索共同工作，外部嵌入服务仅作扩展。联网查询单独受项目设置、外发范围及费用限制。知识条目可关联多个可定位片段，设计规则可引用多条证据。资料不足可用模型知识补充设计，准确复原要求缺少证据时应保留缺口。

**验证边界**　技能说明用途，结构化清单声明输入、输出、必要与可选依赖、版本及替代项。领域、风格、构建和审查技能按需组合。依赖不得成环。C 提出规则，E 试做，F 或用户根据独立规则审查。样件通过仅证明所测范围有效。生成者不能改写验收规则。项目经验学习仅从已接受成果中提取，失败记录可用于风险提示。关闭学习不删除世界所需的构建结果。

| OD15　风格证据与出处 · [PlantUML 源码](./image/analysis/plantuml/OD15.puml) | OD16　技能与构建依赖 · [PlantUML 源码](./image/analysis/plantuml/OD16.puml) |
| --- | --- |
| [![OD15 风格证据与出处](./image/analysis/OD15.svg)](./image/analysis/OD15.svg) | [![OD16 技能与构建依赖](./image/analysis/OD16.svg)](./image/analysis/OD16.svg) |

| OD17　隔离试做与登记 · [PlantUML 源码](./image/analysis/plantuml/OD17.puml) | OD18　技能落实为世界对象 · [PlantUML 源码](./image/analysis/plantuml/OD18.puml) |
| --- | --- |
| [![OD17 隔离试做与登记](./image/analysis/OD17.svg)](./image/analysis/OD17.svg) | [![OD18 技能落实为世界对象](./image/analysis/OD18.svg)](./image/analysis/OD18.svg) |

<a id="model12"></a>

##### 2.3.2.13 建模工具及外部扩展专题模型

**对应 UC02、04、06、08、12、17、18**　一个工具可发布多个版本。调用绑定一个有效版本、任务、作用域及实际环境。Skill 引用已验证的程序或现有工具。ToolResult 描述执行事实。ValidationResult 另行说明成果是否满足设计要求。

| 类别 | 分析类与职责 |
| --- | --- |
| 边界 | `ModelServiceGateway`　接收结构化动作<br>`ExternalToolAdapter`　对接获准扩展 |
| 控制 | `ToolController`　验证与协调<br>`ProgramValidationController`　候选程序试验<br>`BlenderController`　隔离进程<br>`ToolResultController`　换算和回读 |
| 补充对象 | `ToolRegistry`　启用版本和登记状态<br>`ToolDefinition`　参数、输出、单位、超时、限制及重复规则<br>`ProgramCandidate`　程序来源、输入、依赖、试运行状态<br>`ToolDiagnostic`　失败处、要求值、实测值及可改参数 |

[![CD16 工具与外部建模](./image/analysis/CD16.svg)](./image/analysis/CD16.svg)

图 CD16　工具与外部建模　·　[PlantUML 源码](./image/analysis/plantuml/CD16.puml)

| 分析类 | 主要属性及类型 | 主要操作 |
| --- | --- | --- |
| 工具版本<br>`ToolVersion` | `version:Version`<br>`capabilities:Tag[*]` | `available():Boolean` |
| 工具<br>`Tool` | `toolId:ToolID`<br>`category:ToolKind` | `versions():ToolVersion[*]` |
| 工具调用<br>`ToolInvocation` | `actionId:ID`<br>`args:Value[*]`<br>`status:Status` | `validate():Verdict` |
| 建模程序<br>`ModelingProgram` | `version:Version`<br>`code:Reference`<br>`hash:Digest` | `compatible(env):Boolean` |
| 工具结果<br>`ToolResult` | `status:Status`<br>`diagnostic:Ref[0..1]` | `artifacts():Reference[*]` |
| 执行环境<br>`ExecutionEnvironment` | `runtime:Version`<br>`limits:Limit[*]` | `supports(tool):Boolean` |

| 重点对象 | 属性含义 | 操作条件与结果 |
| --- | --- | --- |
| ToolInvocation | actionId 关联固定参数、版本和回执。 | validate() 检查类型、有限数值、引用和读写边界。重放相同动作返回原回执，编号冲突拒绝。 |

**执行边界**　自研工具负责组织、查询及基础几何，复杂曲面、布尔运算、雕花及烘焙可交给 Blender。独立查询允许并列请求，修改动作依次核对前提。临时程序只服务当前任务。参数稳定、依赖清晰且验证有效的程序可以登记复用。普通可信任务可复用完成清理的进程，未经验证的程序必须独立试做。批量建模保留每个对象的输出对应关系。工具回传局部模型、材质、版本和测量值，工作台换算并复核后仅写入暂存区。

| OD19　工具请求与测量回执 · [PlantUML 源码](./image/analysis/plantuml/OD19.puml) | OD20　程序生成与登记 · [PlantUML 源码](./image/analysis/plantuml/OD20.puml) |
| --- | --- |
| [![OD19 工具请求与测量回执](./image/analysis/OD19.svg)](./image/analysis/OD19.svg) | [![OD20 程序生成与登记](./image/analysis/OD20.svg)](./image/analysis/OD20.svg) |

[![OD21 模型转入候选](./image/analysis/OD21.svg)](./image/analysis/OD21.svg)

图 OD21　模型转入候选　·　[PlantUML 源码](./image/analysis/plantuml/OD21.puml)

<a id="model13"></a>

##### 2.3.2.14 质量评价与返工专题模型

**对应 UC10–14、17–20、32–34**　原始要求可细化为多个约束，ValidationRule 规定具体检查方法。结果按来源及版本独立留存，QualityReport 汇总有效证据。失败项产生 Issue，RepairRequest 指向原任务、对象、可改范围和复验条件。

| 类别 | 分析类与职责 |
| --- | --- |
| 边界 | `QualityReviewView`　需求覆盖与接受<br>`IssueView`　定位冲突并查看返工 |
| 控制 | `ValidationController`　执行规则<br>`ReviewController`　组织审查<br>`IssueController`　问题追踪<br>`RepairController`　限次修正 |
| 补充对象 | `Constraint`　关联适用对象、条件和约束值<br>`QualityProfile`　全局质量、局部覆盖、独立室内等级及返工限制<br>`ReviewRecord`　评审者、对象版本、判断依据及意见<br>`Evidence`　复用统一证据类型，关联实测、工具、图像、资料或人工确认 |

[![CD17 质量检查与返工](./image/analysis/CD17.svg)](./image/analysis/CD17.svg)

图 CD17　质量检查与返工　·　[PlantUML 源码](./image/analysis/plantuml/CD17.puml)

| 分析类 | 主要属性及类型 | 主要操作 |
| --- | --- | --- |
| 设计要求<br>`Requirement` | `requirementId:ID`<br>`level:Priority`<br>`source:Ref` | `verify():Verdict` |
| 检查规则<br>`ValidationRule` | `ruleId:ID`<br>`criterion:Text` | `evaluate(input):Verdict` |
| 单项结论<br>`ValidationResult` | `result:Verdict`<br>`measured:Measure[0..1]` | `evidence():Evidence[*]` |
| 问题<br>`Issue` | `severity:Level`<br>`status:Status`<br>`scope:Scope` | `reopen():Result` |
| 返工请求<br>`RepairRequest` | `target:Reference`<br>`reason:Text` | `assign(task):Result` |

| 重点对象 | 属性含义 | 操作条件与结果 |
| --- | --- | --- |
| ValidationRule | criterion 描述阈值、单位、适用条件与误差。 | evaluate(input) 返回四态判定。必需证据缺失返回未验证，不自动通过。 |

**贯穿案例**　用户在 r7 的基础上新增要求，将阅览室通道净高下限设为 2.5 m。挂点相对于房间地面高 5.0 m。首个候选沿用旧灯下垂量 2.7 m，灯底为 2.3 m，侵入 0.2 m。问题记录关联灯具、通道、检查证据和 T415。E-06 将下垂量改为 1.8 m，灯底变为 3.2 m，余量 0.7 m。F 仍须复核整条通道及相邻书架。局部净高通过不能直接推出整条路线通过。

[![OD23 吊灯净高与返工](./image/analysis/OD23.svg)](./image/analysis/OD23.svg)

图 OD23　吊灯净高与返工　·　[PlantUML 源码](./image/analysis/plantuml/OD23.puml)

<a id="behavior"></a>

#### 2.3.3 行为建模

##### 2.3.3.1 状态及转换条件

状态图按状态的持有者划分。一个生成请求可以同时有正在执行的局部任务、等待用户决定的冲突和一笔待核对的费用。只有请求所依赖的工作全部满足要求，才能推进该请求的状态。图中终点表示所示行为结束，历史记录仍保留。

| 事件 | 状态变化及后续处理 | 不允许出现的结果 |
|---|---|---|
| 开始生成 | 固定请求和预算。在任务树中仅派发依赖已满足的节点。 | 因任务已创建就把尚未调度的工具标记为运行中 |
| 等待用户 | 挂起依赖该决定的节点。记录问题、影响范围、替代项和基础版本。 | 自动撤销用户锁或把超支许可推定为同意 |
| 暂停与恢复 | 先停止新派发。到达安全点再保存检查点，恢复时重查条件。 | 把暂停请求受理当作外部调用已经结束 |
| 失败与重试 | 记录失败尝试。可修正时在原任务下建立新尝试，无法恢复时阻塞依赖方并说明原因。 | 在旧请求是否执行未知时自动重复付费调用 |
| 取消与提交竞争 | 以先持久化的业务决定为准。取消后拒绝迟到提交，已完成的修订通过历史操作恢复。 | 取消时删除已有修订，或重新开放已结算的额度 |
| 接受与重开 | 将候选、确认内容及修订关联。重开先查接受回执，再决定是否补完未完成操作。 | 为同一接受请求重复创建修订 |

**ST00　连接检测**　未授权的图像探测不影响文本模式。失效后重新检测产生新记录。

**ST01　生成任务**　只阻塞受影响任务。待接受后的正式提交见 ST02，执行期间也可进入 ST03。

| ST00　连接检测 · 状态转换 · [PlantUML 源码](./image/analysis/plantuml/ST00.puml) | ST01　生成任务 · 状态转换 · [PlantUML 源码](./image/analysis/plantuml/ST01.puml) |
| --- | --- |
| [![ST00 连接检测 · 状态转换](./image/analysis/ST00.svg)](./image/analysis/ST00.svg) | [![ST01 生成任务 · 状态转换](./image/analysis/ST01.svg)](./image/analysis/ST01.svg) |

**ST02　成果接受**　保存中断先查请求编号。相同内容已完成时返回原回执，编号相同而内容不同则拒绝。

**ST03　暂停与恢复**　仅描绘暂停区间。暂停受理后停止新派发，保存检查点，恢复前重查占用和权限。

| ST02　成果接受 · 状态转换 · [PlantUML 源码](./image/analysis/plantuml/ST02.puml) | ST03　暂停与恢复 · 状态转换 · [PlantUML 源码](./image/analysis/plantuml/ST03.puml) |
| --- | --- |
| [![ST02 成果接受 · 状态转换](./image/analysis/ST02.svg)](./image/analysis/ST02.svg) | [![ST03 暂停与恢复 · 状态转换](./image/analysis/ST03.svg)](./image/analysis/ST03.svg) |

**ST04　取消与回收**　取消先落盘时，后到成果不得合并。费用核对可以晚于任务结束。

**ST05　Agent 实例**　运行中可按模型、工具、子任务、用户等原因等待后返回。实例结束不删除任务，失败重派产生新分配。

| ST04　取消与回收 · 状态转换 · [PlantUML 源码](./image/analysis/plantuml/ST04.puml) | ST05　Agent 实例 · 状态转换 · [PlantUML 源码](./image/analysis/plantuml/ST05.puml) |
| --- | --- |
| [![ST04 取消与回收 · 状态转换](./image/analysis/ST04.svg)](./image/analysis/ST04.svg) | [![ST05 Agent 实例 · 状态转换](./image/analysis/ST05.svg)](./image/analysis/ST05.svg) |

**ST06　模型请求**　未知状态保留预留。能核实未执行时释放额度，未核实时不得自动重发。

**ST07　工具调用**　失败尝试保留诊断。参数修正后用新动作编号，禁止旧动作重复写入。

| ST06　模型请求 · 状态转换 · [PlantUML 源码](./image/analysis/plantuml/ST06.puml) | ST07　工具调用 · 状态转换 · [PlantUML 源码](./image/analysis/plantuml/ST07.puml) |
| --- | --- |
| [![ST06 模型请求 · 状态转换](./image/analysis/ST06.svg)](./image/analysis/ST06.svg) | [![ST07 工具调用 · 状态转换](./image/analysis/ST07.svg)](./image/analysis/ST07.svg) |

**ST08　候选方案**　选定后仍须执行 ST02。拒绝不改草稿，提交成功后清除同批未选项，已引用资源保留。

**ST09　技能版本**　失败重试受预算及次数限制。通过范围外重新试做，权限撤销停止使用，旧版本仍可追踪。

| ST08　候选方案 · 状态转换 · [PlantUML 源码](./image/analysis/plantuml/ST08.puml) | ST09　技能版本 · 状态转换 · [PlantUML 源码](./image/analysis/plantuml/ST09.puml) |
| --- | --- |
| [![ST08 候选方案 · 状态转换](./image/analysis/ST08.svg)](./image/analysis/ST08.svg) | [![ST09 技能版本 · 状态转换](./image/analysis/ST09.svg)](./image/analysis/ST09.svg) |

**ST10　建模程序**　只使用一次的程序可停在任务可用状态。与构建配方有关的有效版本保留供重建。

**ST11　返工问题**　复验失败返回处理中。调整要求时记录原问题的关闭原因和新要求编号，不能将原失败改成通过。

| ST10　建模程序 · 状态转换 · [PlantUML 源码](./image/analysis/plantuml/ST10.puml) | ST11　返工问题 · 状态转换 · [PlantUML 源码](./image/analysis/plantuml/ST11.puml) |
| --- | --- |
| [![ST10 建模程序 · 状态转换](./image/analysis/ST10.svg)](./image/analysis/ST10.svg) | [![ST11 返工问题 · 状态转换](./image/analysis/ST11.svg)](./image/analysis/ST11.svg) |

**ST12　费用预留**　待释放额度在确认未派发后退回。发出后如结果不明，按 ST06 继续占用原额度。

**ST13　导出任务**　无解或用户拒绝调整则失败。任一必需分片不可读都不发布整套文件，重试产生独立记录。

| ST12　费用预留 · 状态转换 · [PlantUML 源码](./image/analysis/plantuml/ST12.puml) | ST13　导出任务 · 状态转换 · [PlantUML 源码](./image/analysis/plantuml/ST13.puml) |
| --- | --- |
| [![ST12 费用预留 · 状态转换](./image/analysis/ST12.svg)](./image/analysis/ST12.svg) | [![ST13 导出任务 · 状态转换](./image/analysis/ST13.svg)](./image/analysis/ST13.svg) |

**ST14　工作草稿**　自动保存不等于提交。失败保留最后成功状态，未保存内容仍可另存。正式修订恢复另建版本。

[![ST14 工作草稿 · 状态转换](./image/analysis/ST14.svg)](./image/analysis/ST14.svg)

图 ST14　工作草稿 · 状态转换　·　[PlantUML 源码](./image/analysis/plantuml/ST14.puml)

##### 2.3.3.2 多智能体及跨用例交互

顺序图按时间自上而下阅读。顶部矩形为参与者，垂直虚线表示生命线，窄矩形表示执行区间。实线箭头表示发出的消息，虚线箭头表示返回。alt 表示互斥路径，opt 表示条件成立时才执行，par 表示分支可并行执行。条件分支只执行满足条件的路径。下图中的调度、检查及存储职责均由工作台控制。

**A 主控的需求确认**　A 把补充意见归入同一份要求。普通细节按可用信息推定，改变数量或范围的冲突保留给用户。

[![XS01 A 主控的需求确认](./image/analysis/XS01.svg)](./image/analysis/XS01.svg)

图 XS01　A 主控的需求确认　·　[PlantUML 源码](./image/analysis/plantuml/XS01.puml)

**B 地势与岸线交付**　B 交付的水线和可建区必须说明坐标基准，D 只有在场地与内容条件齐备后才能固定地块。

[![XS02 B 地势与岸线交付](./image/analysis/XS02.svg)](./image/analysis/XS02.svg)

图 XS02　B 地势与岸线交付　·　[PlantUML 源码](./image/analysis/plantuml/XS02.puml)

**C 研究与技能生成**　C 负责提出可复用的规则，E 交付试做样件，F 保留独立验证结论。复用登记限定对象和已测范围。

[![XS03 C 研究与技能生成](./image/analysis/XS03.svg)](./image/analysis/XS03.svg)

图 XS03　C 研究与技能生成　·　[PlantUML 源码](./image/analysis/plantuml/XS03.puml)

**D 规划与多方案选择**　D 对多个规划应用同一组验收条件。组合选择产生新方案，共享边界需重新检查。

[![XS04 D 规划与多方案选择](./image/analysis/XS04.svg)](./image/analysis/XS04.svg)

图 XS04　D 规划与多方案选择　·　[PlantUML 源码](./image/analysis/plantuml/XS04.puml)

**E 递归委派与装配**　上级 E 提供房间边界和灯具接口，子级 E 在授权范围内操作。装配失败按对象影响范围退回。

[![XS05 E 递归委派与装配](./image/analysis/XS05.svg)](./image/analysis/XS05.svg)

图 XS05　E 递归委派与装配　·　[PlantUML 源码](./image/analysis/plantuml/XS05.puml)

**F 专项审查与返工**　F 引用先前的要求和实测结果发起返工，复验通过后原失败记录仍可查。

[![XS06 F 专项审查与返工](./image/analysis/XS06.svg)](./image/analysis/XS06.svg)

图 XS06　F 专项审查与返工　·　[PlantUML 源码](./image/analysis/plantuml/XS06.puml)

**工具请求与程序修正**　工具的真实诊断与修正参数成对保留。未通过结果检查的文件留在隔离区。

[![XS07 工具请求与程序修正](./image/analysis/XS07.svg)](./image/analysis/XS07.svg)

图 XS07　工具请求与程序修正　·　[PlantUML 源码](./image/analysis/plantuml/XS07.puml)

**并发额度争用**　额度竞争按派发前的共同余量决定。未获预留的任务不能向服务商发送请求。

[![XS08 并发额度争用](./image/analysis/XS08.svg)](./image/analysis/XS08.svg)

图 XS08　并发额度争用　·　[PlantUML 源码](./image/analysis/plantuml/XS08.puml)

**接受与异常重开**　重开时按接受请求查找修订回执。确认完成的请求不得再次提交。

[![XS09 接受与异常重开](./image/analysis/XS09.svg)](./image/analysis/XS09.svg)

图 XS09　接受与异常重开　·　[PlantUML 源码](./image/analysis/plantuml/XS09.puml)

**暂停与检查点恢复**　暂停后先收集未结束动作的状态，再保存可继续的位置。环境变化时重新核对。

[![XS10 暂停与检查点恢复](./image/analysis/XS10.svg)](./image/analysis/XS10.svg)

图 XS10　暂停与检查点恢复　·　[PlantUML 源码](./image/analysis/plantuml/XS10.puml)

**WIR 单目标交付**　只读固定的世界状态。平台特有的转换、损失和报告保存在本次导出记录下。

[![XS11 WIR 单目标交付](./image/analysis/XS11.svg)](./image/analysis/XS11.svg)

图 XS11　WIR 单目标交付　·　[PlantUML 源码](./image/analysis/plantuml/XS11.puml)

**并行写入与空间冲突**　两项独立变更即使没有修改同一个对象，也可能争用同一块原本空闲的空间。

[![XS12 并行写入与空间冲突](./image/analysis/XS12.svg)](./image/analysis/XS12.svg)

图 XS12　并行写入与空间冲突　·　[PlantUML 源码](./image/analysis/plantuml/XS12.puml)

##### 2.3.3.3 用例顺序图

下列各图选取用例中能够决定业务结果的一段交互。UC08、UC11、UC12 和 UC29 重点展示系统内部协作，触发操作及用户决定参见对应的功能模型。

<a id="sd01"></a>

###### UC01　配置大语言模型服务

[返回功能模型](#uc01)　·　关键产出为待测试的连接。模拟凭据库写入失败，再重开设置。连接不得显示为可用，配置文件中无明文密钥。

[![SD01 UC01　配置大语言模型服务](./image/analysis/SD01.svg)](./image/analysis/SD01.svg)

图 SD01　UC01　配置大语言模型服务　·　[PlantUML 源码](./image/analysis/plantuml/SD01.puml)

<a id="sd02"></a>

###### UC02　测试模型服务连接

[返回功能模型](#uc02)　·　关键产出为分项能力报告。让原生动作探测失败、JSON 模式完成测量往返。报告分别列出结果，只调度已通过的模式。

[![SD02 UC02　测试模型服务连接](./image/analysis/SD02.svg)](./image/analysis/SD02.svg)

图 SD02　UC02　测试模型服务连接　·　[PlantUML 源码](./image/analysis/plantuml/SD02.puml)

<a id="sd03"></a>

###### UC03　管理模型配置

[返回功能模型](#uc03)　·　关键产出为角色配置版本。在任务执行中更改显式绑定。列出受影响角色，停止任务并重启前仍使用原记录。

[![SD03 UC03　管理模型配置](./image/analysis/SD03.svg)](./image/analysis/SD03.svg)

图 SD03　UC03　管理模型配置　·　[PlantUML 源码](./image/analysis/plantuml/SD03.puml)

<a id="sd04"></a>

###### UC04　配置运行环境

[返回功能模型](#uc04)　·　关键产出为环境检测记录。移除 Blender 可执行文件。保留基础几何样例的结果，对高细节工具给出恢复方法。

[![SD04 UC04　配置运行环境](./image/analysis/SD04.svg)](./image/analysis/SD04.svg)

图 SD04　UC04　配置运行环境　·　[PlantUML 源码](./image/analysis/plantuml/SD04.puml)

<a id="sd05"></a>

###### UC05　管理知识库

[返回功能模型](#uc05)　·　关键产出为知识片段及定位。导入可本地检索的资料并禁止外发。能回到资料出处，模型外发内容不含禁发片段。

[![SD05 UC05　管理知识库](./image/analysis/SD05.svg)](./image/analysis/SD05.svg)

图 SD05　UC05　管理知识库　·　[PlantUML 源码](./image/analysis/plantuml/SD05.puml)

<a id="sd06"></a>

###### UC06　管理场景资产

[返回功能模型](#uc06)　·　关键产出为可复用资产。导入使用厘米且缺纹理的模型。尺寸换算可查，列出缺少的资源，不发布为完整资产。

[![SD06 UC06　管理场景资产](./image/analysis/SD06.svg)](./image/analysis/SD06.svg)

图 SD06　UC06　管理场景资产　·　[PlantUML 源码](./image/analysis/plantuml/SD06.puml)

<a id="sd07"></a>

###### UC07　管理技能库

[返回功能模型](#uc07)　·　关键产出为技能登记状态。停用仍被配方引用的技能。新任务停止自动选用，旧成果可以定位原版本。

[![SD07 UC07　管理技能库](./image/analysis/SD07.svg)](./image/analysis/SD07.svg)

图 SD07　UC07　管理技能库　·　[PlantUML 源码](./image/analysis/plantuml/SD07.puml)

<a id="sd08"></a>

###### UC08　获取与积累设计技能

[返回功能模型](#uc08)　·　关键产出为已验证的项目技能。请求库中没有的铜灯样式。检查依据、样件和验证范围，失败的样件不得成为可用版本。

[![SD08 UC08　获取与积累设计技能](./image/analysis/SD08.svg)](./image/analysis/SD08.svg)

图 SD08　UC08　获取与积累设计技能　·　[PlantUML 源码](./image/analysis/plantuml/SD08.puml)

<a id="sd09"></a>

###### UC09　创建地图生成任务

[返回功能模型](#uc09)　·　关键产出为根任务与请求。仅提交一句可识别的校园描述。得到任务草稿，缺少可选图片不阻塞分析。

[![SD09 UC09　创建地图生成任务](./image/analysis/SD09.svg)](./image/analysis/SD09.svg)

图 SD09　UC09　创建地图生成任务　·　[PlantUML 源码](./image/analysis/plantuml/SD09.puml)

<a id="sd10"></a>

###### UC10　分析与确认地图需求

[返回功能模型](#uc10)　·　关键产出为需求集合版本。同时要求三栋和四栋教学楼。保留两处来源，数量在用户选择前不得作为确定值下发。

[![SD10 UC10　分析与确认地图需求](./image/analysis/SD10.svg)](./image/analysis/SD10.svg)

图 SD10　UC10　分析与确认地图需求　·　[PlantUML 源码](./image/analysis/plantuml/SD10.puml)

<a id="sd11"></a>

###### UC11　生成与选择规划方案

[返回功能模型](#uc11)　·　关键产出为只读规划版本。延迟地形回执。风格研究能独立完成，共享岸线确定后才形成可选布局。

[![SD11 UC11　生成与选择规划方案](./image/analysis/SD11.svg)](./image/analysis/SD11.svg)

图 SD11　UC11　生成与选择规划方案　·　[PlantUML 源码](./image/analysis/plantuml/SD11.puml)

<a id="sd12"></a>

###### UC12　生成地图场景

[返回功能模型](#uc12)　·　关键产出为整场候选引用。两个子任务向原空地分别放置桌椅并发生碰撞。装配发现冲突，保留无关房间成果。

[![SD12 UC12　生成地图场景](./image/analysis/SD12.svg)](./image/analysis/SD12.svg)

图 SD12　UC12　生成地图场景　·　[PlantUML 源码](./image/analysis/plantuml/SD12.puml)

<a id="sd13"></a>

###### UC13　管理地图生成过程

[返回功能模型](#uc13)　·　关键产出为暂停检查点。暂停后取消，随后收到工具回执。无新派发，迟到成果不改变世界，占用及费用分别处置。

[![SD13 UC13　管理地图生成过程](./image/analysis/SD13.svg)](./image/analysis/SD13.svg)

图 SD13　UC13　管理地图生成过程　·　[PlantUML 源码](./image/analysis/plantuml/SD13.puml)

<a id="sd14"></a>

###### UC14　检查与接受生成结果

[返回功能模型](#uc14)　·　关键产出为正式修订与回执。必需通道净高未达到要求时阻止接受。修正复验后重复确认只生成一份修订。

[![SD14 UC14　检查与接受生成结果](./image/analysis/SD14.svg)](./image/analysis/SD14.svg)

图 SD14　UC14　检查与接受生成结果　·　[PlantUML 源码](./image/analysis/plantuml/SD14.puml)

<a id="sd15"></a>

###### UC15　预览地图场景

[返回功能模型](#uc15)　·　关键产出为预览来源及限制。打开世界并只选择 Unity 预览。默认 WIR 可见，未启动方块转换，切换视图不改变源对象。

[![SD15 UC15　预览地图场景](./image/analysis/SD15.svg)](./image/analysis/SD15.svg)

图 SD15　UC15　预览地图场景　·　[PlantUML 源码](./image/analysis/plantuml/SD15.puml)

<a id="sd16"></a>

###### UC16　选择场景对象与区域

[返回功能模型](#uc16)　·　关键产出为选区引用。查询有同名灯具的两个楼层。列出定位选项，细化选区后高亮的身份与属性面板一致。

[![SD16 UC16　选择场景对象与区域](./image/analysis/SD16.svg)](./image/analysis/SD16.svg)

图 SD16　UC16　选择场景对象与区域　·　[PlantUML 源码](./image/analysis/plantuml/SD16.puml)

<a id="sd17"></a>

###### UC17　查看与手动编辑对象

[返回功能模型](#uc17)　·　关键产出为单次操作记录。移动含锁定书架的楼层。列出间接影响并整体拒绝，复核书架的世界变换未变。

[![SD17 UC17　查看与手动编辑对象](./image/analysis/SD17.svg)](./image/analysis/SD17.svg)

图 SD17　UC17　查看与手动编辑对象　·　[PlantUML 源码](./image/analysis/plantuml/SD17.puml)

<a id="sd18"></a>

###### UC18　自然语言修改地图

[返回功能模型](#uc18)　·　关键产出为局部修改候选。只重做指定吊灯。受影响对象进入保护范围，其他房间可以继续编辑，初始场景仍可读。

[![SD18 UC18　自然语言修改地图](./image/analysis/SD18.svg)](./image/analysis/SD18.svg)

图 SD18　UC18　自然语言修改地图　·　[PlantUML 源码](./image/analysis/plantuml/SD18.puml)

<a id="sd19"></a>

###### UC19　锁定与解锁场景内容

[返回功能模型](#uc19)　·　关键产出为保护基准与范围。父级仍锁定时解除子级自身锁。显示继承限制，尝试移动子级仍被拒绝。

[![SD19 UC19　锁定与解锁场景内容](./image/analysis/SD19.svg)](./image/analysis/SD19.svg)

图 SD19　UC19　锁定与解锁场景内容　·　[PlantUML 源码](./image/analysis/plantuml/SD19.puml)

<a id="sd20"></a>

###### UC20　对比与接受修改结果

[返回功能模型](#uc20)　·　关键产出为接受记录。生成候选后改变共享依赖。旧确认失效，复检再确认后保留无关编辑，删除同批未选结果。

[![SD20 UC20　对比与接受修改结果](./image/analysis/SD20.svg)](./image/analysis/SD20.svg)

图 SD20　UC20　对比与接受修改结果　·　[PlantUML 源码](./image/analysis/plantuml/SD20.puml)

<a id="sd21"></a>

###### UC21　撤销与重做操作

[返回功能模型](#uc21)　·　关键产出为草稿与历史位置。连续两次移动后撤销一次，再执行新编辑。重做入口失效，正式修订未被撤销。

[![SD21 UC21　撤销与重做操作](./image/analysis/SD21.svg)](./image/analysis/SD21.svg)

图 SD21　UC21　撤销与重做操作　·　[PlantUML 源码](./image/analysis/plantuml/SD21.puml)

<a id="sd22"></a>

###### UC22　创建与管理地图项目

[返回功能模型](#uc22)　·　关键产出为项目及主世界。对同一目录发起第二次可写打开。不能同时出现两个写入者，另存副本具有独立项目身份。

[![SD22 UC22　创建与管理地图项目](./image/analysis/SD22.svg)](./image/analysis/SD22.svg)

图 SD22　UC22　创建与管理地图项目　·　[PlantUML 源码](./image/analysis/plantuml/SD22.puml)

<a id="sd23"></a>

###### UC23　保存地图项目

[返回功能模型](#uc23)　·　关键产出为修订及保存状态。在写入资源时模拟磁盘不足。上一份成功状态能重开，失败保存不产生有效修订回执。

[![SD23 UC23　保存地图项目](./image/analysis/SD23.svg)](./image/analysis/SD23.svg)

图 SD23　UC23　保存地图项目　·　[PlantUML 源码](./image/analysis/plantuml/SD23.puml)

<a id="sd24"></a>

###### UC24　查看与恢复历史版本

[返回功能模型](#uc24)　·　关键产出为新修订及来源。只恢复旧版吊灯，保留后来改动的桌子。新修订保留桌子，历史来源和依赖可查。

[![SD24 UC24　查看与恢复历史版本](./image/analysis/SD24.svg)](./image/analysis/SD24.svg)

图 SD24　UC24　查看与恢复历史版本　·　[PlantUML 源码](./image/analysis/plantuml/SD24.puml)

<a id="sd25"></a>

###### UC25　管理设计分支

[返回功能模型](#uc25)　·　关键产出为独立分支状态。活动任务期间尝试切换分支被阻止。结束后切换并删除独有分支，共享材质仍可读取。

[![SD25 UC25　管理设计分支](./image/analysis/SD25.svg)](./image/analysis/SD25.svg)

图 SD25　UC25　管理设计分支　·　[PlantUML 源码](./image/analysis/plantuml/SD25.puml)

<a id="sd26"></a>

###### UC26　导入与导出项目

[返回功能模型](#uc26)　·　关键产出为包清单及校验值。导入缺少必需几何的项目包。给出资源标识，原件和当前项目保持完整。

[![SD26 UC26　导入与导出项目](./image/analysis/SD26.svg)](./image/analysis/SD26.svg)

图 SD26　UC26　导入与导出项目　·　[PlantUML 源码](./image/analysis/plantuml/SD26.puml)

<a id="sd27"></a>

###### UC27　恢复异常中断项目

[返回功能模型](#uc27)　·　关键产出为可恢复任务状态。在保存回执前强制中断。重开后先核对已提交内容及在途请求，避免重复保存和扣费。

[![SD27 UC27　恢复异常中断项目](./image/analysis/SD27.svg)](./image/analysis/SD27.svg)

图 SD27　UC27　恢复异常中断项目　·　[PlantUML 源码](./image/analysis/plantuml/SD27.puml)

<a id="sd28"></a>

###### UC28　配置预算与估算成本

[返回功能模型](#uc28)　·　关键产出为估算记录与价格版本。价格来源不可用且无可靠上界。允许查看已知用量，严格金额封顶任务不发起付费调用。

[![SD28 UC28　配置预算与估算成本](./image/analysis/SD28.svg)](./image/analysis/SD28.svg)

图 SD28　UC28　配置预算与估算成本　·　[PlantUML 源码](./image/analysis/plantuml/SD28.puml)

<a id="sd29"></a>

###### UC29　管理运行资源与预算

[返回功能模型](#uc29)　·　关键产出为用量及费用记录。余量 0.50 元时并发申请两次 0.30 元。至多派发一次，重复回执不重复结算。

[![SD29 UC29　管理运行资源与预算](./image/analysis/SD29.svg)](./image/analysis/SD29.svg)

图 SD29　UC29　管理运行资源与预算　·　[PlantUML 源码](./image/analysis/plantuml/SD29.puml)

<a id="sd30"></a>

###### UC30　查看资源消耗报告

[返回功能模型](#uc30)　·　关键产出为消耗报告。混合已结算和未知用量，按角色及阶段汇总。总额能对照调用记录，未知项不计为零。

[![SD30 UC30　查看资源消耗报告](./image/analysis/SD30.svg)](./image/analysis/SD30.svg)

图 SD30　UC30　查看资源消耗报告　·　[PlantUML 源码](./image/analysis/plantuml/SD30.puml)

<a id="sd31"></a>

###### UC31　配置地图导出任务

[返回功能模型](#uc31)　·　关键产出为单目标导出任务。尝试同时选择两个目标。要求分别创建任务，各自固定一项配置、源修订和原点。

[![SD31 UC31　配置地图导出任务](./image/analysis/SD31.svg)](./image/analysis/SD31.svg)

图 SD31　UC31　配置地图导出任务　·　[PlantUML 源码](./image/analysis/plantuml/SD31.puml)

<a id="sd32"></a>

###### UC32　导出 Unity 地图

[返回功能模型](#uc32)　·　关键产出为 GLB 与辅助清单。导出方向不对称的带材质模型。读回 GLB 并在测试工程核对朝向、尺度、材质及对象清单。

[![SD32 UC32　导出 Unity 地图](./image/analysis/SD32.svg)](./image/analysis/SD32.svg)

图 SD32　UC32　导出 Unity 地图　·　[PlantUML 源码](./image/analysis/plantuml/SD32.puml)

<a id="sd33"></a>

###### UC33　导出 Minecraft 地图

[返回功能模型](#uc33)　·　关键产出为 Sponge v3 文件集。让一扇门横跨分片边界。按偏移放置后门无重复和缺失，每米一格，通道可通过。

[![SD33 UC33　导出 Minecraft 地图](./image/analysis/SD33.svg)](./image/analysis/SD33.svg)

图 SD33　UC33　导出 Minecraft 地图　·　[PlantUML 源码](./image/analysis/plantuml/SD33.puml)

<a id="sd34"></a>

###### UC34　处理导出冲突

[返回功能模型](#uc34)　·　关键产出为转换损失记录。目标方块无法保留必需通道。保留冲突和可选方案，未经确认不降低通行要求。

[![SD34 UC34　处理导出冲突](./image/analysis/SD34.svg)](./image/analysis/SD34.svg)

图 SD34　UC34　处理导出冲突　·　[PlantUML 源码](./image/analysis/plantuml/SD34.puml)

<a id="sd35"></a>

###### UC35　查看与管理导出记录

[返回功能模型](#uc35)　·　关键产出为新导出记录。修改所有分片共用的材质。重新判断所有受影响文件，依赖无法核实时转完整导出。

[![SD35 UC35　查看与管理导出记录](./image/analysis/SD35.svg)](./image/analysis/SD35.svg)

图 SD35　UC35　查看与管理导出记录　·　[PlantUML 源码](./image/analysis/plantuml/SD35.puml)

<a id="trace"></a>

### 2.4 需求追踪关系

#### 2.4.1 用例与验收场景

AD、SW、SD 与 UC 共用数字后缀。下表按用例列出主要对象、分析视图和一项有判别力的验收场景。NF 编号对应第 3 章。验收前记录输入、初始版本、执行环境和预算，验收后保留实际结果、证据与偏差。本表不表示已经完成测试。

**模型与服务配置**

| 用例 | 主要对象与类图 | 状态与质量 | 验收场景及预期结果 |
| --- | --- | --- | --- |
| <a id="case01"></a>[UC01](#uc01)<br>配置大语言模型服务 | ModelConnection<br>[CD02](./image/analysis/CD02.svg) | [ST00](./image/analysis/ST00.svg)<br>NF16、NF19 | 模拟凭据库写入失败，再重开设置。连接不得显示为可用，配置文件中无明文密钥。 |
| <a id="case02"></a>[UC02](#uc02)<br>测试模型服务连接 | CapabilityTestResult<br>[CD02](./image/analysis/CD02.svg) | [ST00](./image/analysis/ST00.svg)、[ST06](./image/analysis/ST06.svg)<br>NF04、NF16、NF20 | 让原生动作探测失败、JSON 模式完成测量往返。报告分别列出结果，只调度已通过的模式。 |
| <a id="case03"></a>[UC03](#uc03)<br>管理模型配置 | AgentProfile<br>[CD02](./image/analysis/CD02.svg)、[CD09](./image/analysis/CD09.svg) | [ST00](./image/analysis/ST00.svg)、[ST05](./image/analysis/ST05.svg)<br>NF16、NF20、NF23 | 在任务执行中更改显式绑定。列出受影响角色，停止任务并重启前仍使用原记录。 |
| <a id="case04"></a>[UC04](#uc04)<br>配置运行环境 | ExecutionEnvironment<br>[CD02](./image/analysis/CD02.svg)、[CD16](./image/analysis/CD16.svg) | [ST07](./image/analysis/ST07.svg)、[ST10](./image/analysis/ST10.svg)<br>NF17、NF20、NF24 | 移除 Blender 可执行文件。保留基础几何样例的结果，对高细节工具给出恢复方法。 |

**知识、技能与资产管理**

| 用例 | 主要对象与类图 | 状态与质量 | 验收场景及预期结果 |
| --- | --- | --- | --- |
| <a id="case05"></a>[UC05](#uc05)<br>管理知识库 | KnowledgeEntry<br>[CD03](./image/analysis/CD03.svg)、[CD15](./image/analysis/CD15.svg) | [ST09](./image/analysis/ST09.svg)<br>NF15、NF16、NF18 | 导入可本地检索的资料并禁止外发。能回到资料出处，模型外发内容不含禁发片段。 |
| <a id="case06"></a>[UC06](#uc06)<br>管理场景资产 | Asset<br>[CD03](./image/analysis/CD03.svg)、[CD13](./image/analysis/CD13.svg) | [ST07](./image/analysis/ST07.svg)<br>NF01、NF11、NF18 | 导入使用厘米且缺纹理的模型。尺寸换算可查，列出缺少的资源，不发布为完整资产。 |
| <a id="case07"></a>[UC07](#uc07)<br>管理技能库 | SkillVersion<br>[CD03](./image/analysis/CD03.svg)、[CD15](./image/analysis/CD15.svg) | [ST09](./image/analysis/ST09.svg)、[ST10](./image/analysis/ST10.svg)<br>NF15、NF17、NF20 | 停用仍被配方引用的技能。新任务停止自动选用，旧成果可以定位原版本。 |
| <a id="case08"></a>[UC08](#uc08)<br>获取与积累设计技能 | SkillCandidate<br>[CD03](./image/analysis/CD03.svg)、[CD15](./image/analysis/CD15.svg) | [ST09](./image/analysis/ST09.svg)、[ST10](./image/analysis/ST10.svg)、[ST11](./image/analysis/ST11.svg)<br>NF15、NF17、NF22 | 请求库中没有的铜灯样式。检查依据、样件和验证范围，失败的样件不得成为可用版本。 |

**地图生成**

| 用例 | 主要对象与类图 | 状态与质量 | 验收场景及预期结果 |
| --- | --- | --- | --- |
| <a id="case09"></a>[UC09](#uc09)<br>创建地图生成任务 | UserRequest<br>[CD04](./image/analysis/CD04.svg)、[CD10](./image/analysis/CD10.svg) | [ST01](./image/analysis/ST01.svg)<br>NF09、NF10、NF21 | 仅提交一句可识别的校园描述。得到任务草稿，缺少可选图片不阻塞分析。 |
| <a id="case10"></a>[UC10](#uc10)<br>分析与确认地图需求 | RequirementSet<br>[CD04](./image/analysis/CD04.svg)、[CD17](./image/analysis/CD17.svg) | [ST01](./image/analysis/ST01.svg)<br>NF10、NF22 | 同时要求三栋和四栋教学楼。保留两处来源，数量在用户选择前不得作为确定值下发。 |
| <a id="case11"></a>[UC11](#uc11)<br>生成与选择规划方案 | LayoutCandidate<br>[CD04](./image/analysis/CD04.svg)、[CD10](./image/analysis/CD10.svg) | [ST01](./image/analysis/ST01.svg)、[ST08](./image/analysis/ST08.svg)<br>NF09、NF22 | 延迟地形回执。风格研究能独立完成，共享岸线确定后才形成可选布局。 |
| <a id="case12"></a>[UC12](#uc12)<br>生成地图场景 | Task<br>[CD04](./image/analysis/CD04.svg)、[CD10](./image/analysis/CD10.svg) | [ST01](./image/analysis/ST01.svg)、[ST05](./image/analysis/ST05.svg)、[ST07](./image/analysis/ST07.svg)、[ST11](./image/analysis/ST11.svg)<br>NF02、NF22、NF23 | 两个子任务向原空地分别放置桌椅并发生碰撞。装配发现冲突，保留无关房间成果。 |
| <a id="case13"></a>[UC13](#uc13)<br>管理地图生成过程 | TaskCheckpoint<br>[CD04](./image/analysis/CD04.svg)、[CD10](./image/analysis/CD10.svg) | [ST03](./image/analysis/ST03.svg)、[ST04](./image/analysis/ST04.svg)<br>NF07、NF13、NF23 | 暂停后取消，随后收到工具回执。无新派发，迟到成果不改变世界，占用及费用分别处置。 |
| <a id="case14"></a>[UC14](#uc14)<br>检查与接受生成结果 | QualityReport<br>[CD04](./image/analysis/CD04.svg)、[CD17](./image/analysis/CD17.svg) | [ST02](./image/analysis/ST02.svg)、[ST08](./image/analysis/ST08.svg)、[ST11](./image/analysis/ST11.svg)<br>NF13、NF22、NF23 | 必需通道净高未达到要求时阻止接受。修正复验后重复确认只生成一份修订。 |

**地图预览与编辑**

| 用例 | 主要对象与类图 | 状态与质量 | 验收场景及预期结果 |
| --- | --- | --- | --- |
| <a id="case15"></a>[UC15](#uc15)<br>预览地图场景 | WorldSnapshot<br>[CD05](./image/analysis/CD05.svg)、[CD12](./image/analysis/CD12.svg) | [ST14](./image/analysis/ST14.svg)<br>NF05、NF08、NF20 | 打开世界并只选择 Unity 预览。默认 WIR 可见，未启动方块转换，切换视图不改变源对象。 |
| <a id="case16"></a>[UC16](#uc16)<br>选择场景对象与区域 | ObjectReference<br>[CD05](./image/analysis/CD05.svg)、[CD12](./image/analysis/CD12.svg) | [ST14](./image/analysis/ST14.svg)<br>NF05、NF06、NF21 | 查询有同名灯具的两个楼层。列出定位选项，细化选区后高亮的身份与属性面板一致。 |
| <a id="case17"></a>[UC17](#uc17)<br>查看与手动编辑对象 | OperationRecord<br>[CD05](./image/analysis/CD05.svg)、[CD14](./image/analysis/CD14.svg) | [ST14](./image/analysis/ST14.svg)、[ST10](./image/analysis/ST10.svg)<br>NF01、NF02、NF03 | 移动含锁定书架的楼层。列出间接影响并整体拒绝，复核书架的世界变换未变。 |
| <a id="case18"></a>[UC18](#uc18)<br>自然语言修改地图 | ModificationCandidate<br>[CD05](./image/analysis/CD05.svg)、[CD14](./image/analysis/CD14.svg) | [ST08](./image/analysis/ST08.svg)、[ST05](./image/analysis/ST05.svg)<br>NF03、NF10、NF23 | 只重做指定吊灯。受影响对象进入保护范围，其他房间可以继续编辑，初始场景仍可读。 |
| <a id="case19"></a>[UC19](#uc19)<br>锁定与解锁场景内容 | UserLock<br>[CD05](./image/analysis/CD05.svg)、[CD14](./image/analysis/CD14.svg) | [ST14](./image/analysis/ST14.svg)<br>NF03、NF21 | 父级仍锁定时解除子级自身锁。显示继承限制，尝试移动子级仍被拒绝。 |
| <a id="case20"></a>[UC20](#uc20)<br>对比与接受修改结果 | AcceptanceRecord<br>[CD05](./image/analysis/CD05.svg)、[CD17](./image/analysis/CD17.svg) | [ST08](./image/analysis/ST08.svg)、[ST02](./image/analysis/ST02.svg)<br>NF03、NF13、NF23 | 生成候选后改变共享依赖。旧确认失效，复检再确认后保留无关编辑，删除同批未选结果。 |
| <a id="case21"></a>[UC21](#uc21)<br>撤销与重做操作 | OperationHistory<br>[CD05](./image/analysis/CD05.svg)、[CD12](./image/analysis/CD12.svg) | [ST14](./image/analysis/ST14.svg)<br>NF03、NF13 | 连续两次移动后撤销一次，再执行新编辑。重做入口失效，正式修订未被撤销。 |

**项目与历史版本管理**

| 用例 | 主要对象与类图 | 状态与质量 | 验收场景及预期结果 |
| --- | --- | --- | --- |
| <a id="case22"></a>[UC22](#uc22)<br>创建与管理地图项目 | Project<br>[CD06](./image/analysis/CD06.svg) | [ST14](./image/analysis/ST14.svg)<br>NF13、NF16、NF23 | 对同一目录发起第二次可写打开。不能同时出现两个写入者，另存副本具有独立项目身份。 |
| <a id="case23"></a>[UC23](#uc23)<br>保存地图项目 | Revision<br>[CD06](./image/analysis/CD06.svg)、[CD12](./image/analysis/CD12.svg) | [ST14](./image/analysis/ST14.svg)、[ST02](./image/analysis/ST02.svg)<br>NF13、NF14、NF23 | 在写入资源时模拟磁盘不足。上一份成功状态能重开，失败保存不产生有效修订回执。 |
| <a id="case24"></a>[UC24](#uc24)<br>查看与恢复历史版本 | WorldSnapshot<br>[CD06](./image/analysis/CD06.svg)、[CD12](./image/analysis/CD12.svg) | [ST14](./image/analysis/ST14.svg)、[ST02](./image/analysis/ST02.svg)<br>NF03、NF13、NF14 | 只恢复旧版吊灯，保留后来改动的桌子。新修订保留桌子，历史来源和依赖可查。 |
| <a id="case25"></a>[UC25](#uc25)<br>管理设计分支 | Branch<br>[CD06](./image/analysis/CD06.svg) | [ST01](./image/analysis/ST01.svg)、[ST14](./image/analysis/ST14.svg)<br>NF13、NF14、NF23 | 活动任务期间尝试切换分支被阻止。结束后切换并删除独有分支，共享材质仍可读取。 |
| <a id="case26"></a>[UC26](#uc26)<br>导入与导出项目 | WorldSnapshot<br>[CD06](./image/analysis/CD06.svg)、[CD13](./image/analysis/CD13.svg) | [ST14](./image/analysis/ST14.svg)<br>NF11、NF15、NF18 | 导入缺少必需几何的项目包。给出资源标识，原件和当前项目保持完整。 |
| <a id="case27"></a>[UC27](#uc27)<br>恢复异常中断项目 | TaskCheckpoint<br>[CD06](./image/analysis/CD06.svg)、[CD10](./image/analysis/CD10.svg) | [ST03](./image/analysis/ST03.svg)、[ST06](./image/analysis/ST06.svg)、[ST14](./image/analysis/ST14.svg)<br>NF13、NF19、NF23 | 在保存回执前强制中断。重开后先核对已提交内容及在途请求，避免重复保存和扣费。 |

**预算与资源管理**

| 用例 | 主要对象与类图 | 状态与质量 | 验收场景及预期结果 |
| --- | --- | --- | --- |
| <a id="case28"></a>[UC28](#uc28)<br>配置预算与估算成本 | Budget<br>[CD07](./image/analysis/CD07.svg)、[CD02](./image/analysis/CD02.svg) | [ST12](./image/analysis/ST12.svg)<br>NF04、NF16、NF20 | 价格来源不可用且无可靠上界。允许查看已知用量，严格金额封顶任务不发起付费调用。 |
| <a id="case29"></a>[UC29](#uc29)<br>管理运行资源与预算 | CostReservation<br>[CD07](./image/analysis/CD07.svg)、[CD10](./image/analysis/CD10.svg) | [ST12](./image/analysis/ST12.svg)、[ST06](./image/analysis/ST06.svg)<br>NF04、NF07、NF23 | 余量 0.50 元时并发申请两次 0.30 元。至多派发一次，重复回执不重复结算。 |
| <a id="case30"></a>[UC30](#uc30)<br>查看资源消耗报告 | ConsumptionReport<br>[CD07](./image/analysis/CD07.svg)、[CD02](./image/analysis/CD02.svg) | [ST06](./image/analysis/ST06.svg)、[ST12](./image/analysis/ST12.svg)<br>NF04、NF19、NF21 | 混合已结算和未知用量，按角色及阶段汇总。总额能对照调用记录，未知项不计为零。 |

**地图导出**

| 用例 | 主要对象与类图 | 状态与质量 | 验收场景及预期结果 |
| --- | --- | --- | --- |
| <a id="case31"></a>[UC31](#uc31)<br>配置地图导出任务 | ExportTask<br>[CD08](./image/analysis/CD08.svg)、[CD12](./image/analysis/CD12.svg) | [ST13](./image/analysis/ST13.svg)<br>NF01、NF12、NF20 | 尝试同时选择两个目标。要求分别创建任务，各自固定一项配置、源修订和原点。 |
| <a id="case32"></a>[UC32](#uc32)<br>导出 Unity 地图 | UnityExportProfile<br>[CD08](./image/analysis/CD08.svg)、[CD13](./image/analysis/CD13.svg) | [ST13](./image/analysis/ST13.svg)<br>NF01、NF11、NF12 | 导出方向不对称的带材质模型。读回 GLB 并在测试工程核对朝向、尺度、材质及对象清单。 |
| <a id="case33"></a>[UC33](#uc33)<br>导出 Minecraft 地图 | MinecraftExportProfile<br>[CD08](./image/analysis/CD08.svg)、[CD14](./image/analysis/CD14.svg) | [ST13](./image/analysis/ST13.svg)<br>NF01、NF12、NF22 | 让一扇门横跨分片边界。按偏移放置后门无重复和缺失，每米一格，通道可通过。 |
| <a id="case34"></a>[UC34](#uc34)<br>处理导出冲突 | ExportConflict<br>[CD08](./image/analysis/CD08.svg)、[CD17](./image/analysis/CD17.svg) | [ST13](./image/analysis/ST13.svg)、[ST11](./image/analysis/ST11.svg)<br>NF12、NF22 | 目标方块无法保留必需通道。保留冲突和可选方案，未经确认不降低通行要求。 |
| <a id="case35"></a>[UC35](#uc35)<br>查看与管理导出记录 | ExportRecord<br>[CD08](./image/analysis/CD08.svg)、[CD13](./image/analysis/CD13.svg) | [ST13](./image/analysis/ST13.svg)<br>NF12、NF14、NF19 | 修改所有分片共用的材质。重新判断所有受影响文件，依赖无法核实时转完整导出。 |

#### 2.4.2 贯穿多个用例的验收路径

单个用例通过后，仍需检查前一步保留的身份、版本、约束和费用能否被下一步正确识别。以下各项采用同一校园项目，按顺序保留检查材料。

| 阶段 | 组合用例 | 输入与操作 | 可复查的结果 |
|---|---|---|---|
| 创建校园 | UC01–04、22、28、09–11 | 配置一个模型连接，说明校园规模、人工湖及图书馆位置。仅用文字启动。 | 需求编号与规划版本明确。同一连接支持不同角色，B、C 的成果能被 D 引用。 |
| 生成并接受 | UC12–14、23 | 让两个房间任务申请同一门洞的位置。在局部返工后接受整场。 | 只有一处有效门洞。检查记录覆盖相邻两侧。关闭模型服务后仍能重开已接受的校园。 |
| 建立修改基准 | UC15–17、19、23 | 对已编辑的校园固定一个基准修订，示例记为 r7。锁定书架，选择楼层与灯具。 | 保存对象身份、书架世界变换、房间挂点和视图。原始 WIR 可用，平台预览均未生成。 |
| 研究与返工 | UC05–08、18、29、30 | 提出学院黄铜环灯和净高下限。模拟缺少技能，记录检索、试做和第一次净高失败。 | 分别取出样件验证和场景复验。保留 2.3 m 与 3.2 m 的测量记录、使用的程序版本和各次费用。 |
| 接受与恢复 | UC20、23、27 | 接受第二个候选，写入后、显示回执前模拟中断。 | 重开时仅有一个新修订 r8。书架位置与 r7 一致。未选候选已清除，原修订仍可读。 |
| 两次独立交付 | UC31–35 | 从 r8 分别发起 U01 和 M01，模拟一个方块分片损坏。 | U01 和 r8 保持不变。M01 无完整成功标记。修复后重核全套文件，再在各自测试环境中导入。 |

#### 2.4.3 跨章节要求

| 原规约 | 分析位置 | 主要验证材料 |
|---|---|---|
| §4.1–4.7 | §4.3 IF01–IF07、UC02、05、06、08、32、33 | 合成调用与实际动作回执、资产检查表、平台文件与导入记录 |
| §6.1、6.3 | NF13–19、23、ST02–07 | 脱敏检查结果、恢复前后版本、迟到消息及重复操作记录 |
| §6.2 | NF01–09、§4.1 | 固定项目、设备及场景规模、耗时分布、帧率和资源占用 |
| §6.4、6.5 | NF20–21、UC01–04 | 首次使用观察、替换模型及扩展停用试验 |
| §6.6 | NF02–03、22、CD17、XS06 | 要求覆盖表、实测与复验记录、用户选择及例外依据 |
| §6.7、6.8 | NF10–12、20、24、§4.2 | 版本与格式样本、不可用能力列表、可重复的失败样例 |
| §7.1、7.2 | NF13–16、UC22–27 | 资源来源、限制清单、备份重开及分支恢复记录 |
| §7.3、7.4 | §4、NF20–21、24 | 安装及卸载记录、入门指南、配置与排错说明、开发和测试文档 |
| §7.5、7.6 | NF19–21、24 | 可删减问题报告、升级迁移记录、简体中文显示与单位换算试验 |

<a id="quality"></a>

## 3 非功能需求

### 3.1 性能要求

#### 3.1.1 精度

| 编号 | 要求 | 可重复检查 |
|---|---|---|
| NF01 | WIR 采用右手系，X 向东、Y 向北、Z 向上，长度以米、角度以弧度保存。局部变换明确父级及枢轴，缩放无量纲。 | 以 1 m、100 cm、1 000 mm 分别输入同一长度，读回世界尺寸相同。用不对称转角、偏心挂点和旋转父级检查镜像、倍乘或重复平移。 |
| NF02 | 每项几何检查说明单位、精度与适用对象。误差容限按工具或目标配置声明，缺少可用依据时不得声称精确。 | 检查有限坐标、有效索引、非退化面和必要实体闭合。门洞不能因外接盒与通道相交即判定堵塞。曲面细分记录允许偏差和实际误差。 |
| NF03 | 未获授权而发生变化的对象数为零。局部编辑覆盖直接变换、父级及共享引用引起的间接变化。 | 锁定书架后修改吊灯，逐项比对身份、层级、世界变换、几何、材料及实际依赖。再尝试移动楼层，确认冲突时整体拒绝。 |
| NF04 | 费用记录包含币种、计价单位、有效版本和来源。时间段及缓存用量根据适用规则分别计算。 | 构造缓存命中、未命中和输出混合回执。重复回执仅入账一次，用量不全显示待核对。 |

#### 3.1.2 时间特性要求

基准设备为 Windows 11、8 核处理器、16 GB 内存、6 GB 独立显存和 SSD。预览分辨率为 1920 × 1080。记录实测处理器、显卡、驱动、画质、缓存、后台负载和可见内容。联网测量另记服务、请求规模及网络状况。

| 负载 | 水平范围 | 建筑 | 对象 | 三角面 | 验收用途 |
|---|---|---:|---:|---:|---|
| 小型 | 100 m × 100 m | 1–3 栋 | 1 000 | 50 万 | 正式验收 |
| 中型 | 500 m × 500 m | 10–30 栋 | 10 000 | 500 万 | 正式验收 |
| 大型 | 2 km × 2 km | 100–300 栋 | 100 000 | 5 000 万 | 扩展性及超限观察 |

上述为固定样本的负载参考。实例数和独立几何数分列，纯自然场景不强制引入建筑。小、中型分别测试，下列数值为验收目标。

| 编号 | 观测项目 | 起止条件 | 目标 |
|---|---|---|---|
| NF05 | 按钮反馈、选择高亮 | 输入或完成选择至可见反馈 | 各项 P95 ≤ 200 ms |
| NF06 | 属性、状态查询 | 选定目标至主要属性可读，查询至状态可见 | 各项 P95 ≤ 500 ms |
| NF07 | 暂停或取消、进度刷新 | 命令至显示已受理，活动任务连续两次可见更新 | 受理 P95 ≤ 500 ms，更新间隔 ≤ 1 s |
| NF08 | 三维漫游 | 加载后沿固定路线移动转向，帧数除以总时长 | ≥ 24 FPS，注明精度和卡顿区段 |
| NF09 | 小型首份低成本草案 | 提交有效要求至首份可查看的规划 | 以 2 min 内为优化目标，用户等待单列 |

P95 将成功样本按耗时升序排列，取序号 ⌈0.95 × 样本数⌉ 的观察值，另报样本量、失败及超时数量。不得将命令受理耗时写成进程退出耗时。详细建模、返工、平台预览分别计时。大场景优先降低显示精度、回收缓存、减少并发、延迟派发并按需要保存检查点，正式 WIR 精度保持不变。

#### 3.1.3 输入输出要求

| 编号 | 输入及检查 | 输出与拒绝条件 |
|---|---|---|
| NF10 | 描述至少提供可识别的目标。结构参数、图片、文档及已有场景均可选。关键数量、方向和单位有歧义时澄清。 | 输出带编号的需求、假定和目标约束。不可解析的可选输入允许移除，必需项缺失则保留草稿。 |
| NF11 | 支持 GLB、glTF、OBJ、FBX、BLEND 及 PNG、JPEG、HDR、EXR 和 WIR 世界包入口。核对格式、依赖、来源轴向、单位和实际导入能力。 | 返回可使用内容、缺失依赖、尺寸及损失。识别格式不代表完整保留所有特征。未知必要字段禁止覆盖原件。 |
| NF12 | 单个目标配置及固定正式修订，范围、原点、必要资源和可写位置有效。 | GLB 或 Sponge v3 文件及配套清单可解析。任一必需分片损坏都不能标记整套成功。失败保留上一有效输出。 |

### 3.2 数据管理能力要求

**NF13　存储与恢复。** 正式修订、活动草稿、候选、操作历史与检查点分别管理。默认每分钟自动保存，允许调整间隔，重要操作后立即保存。成功状态以必要资源、对象、修订和回执均可读为准。正常暂停和崩溃恢复均优先复用已有记录。项目完整备份支持手动或可配置的周期、位置及保留数量。轻量包不携带完整运行历史。

**NF14　容量与清理。** 容量评估分别统计独立几何、纹理、状态变更、检查点、缓存和导出文件。相同资源按唯一内容计算一次。以连续修改一件家具为试验，记录每轮新增空间及仍引用的资源，检查早期修订可重开。清理前展示影响，可取消或先替换依赖。卸载保留用户项目，缓存和凭据分别选择。磁盘不足时保留最后有效状态并允许另存。

**NF15　来源与复用。** 资产、参考资料和技能记录可取得的作者、来源、版本、许可、引用位置及获取时间。未知信息明确标记。项目知识可直接检索，模型外发仍按接收方控制。对外分享前检查受限资源并生成可选署名清单。资源仅供本地使用时不得随包发布。经验学习由全局及项目开关共同控制，关闭新增学习与删除既有经验为独立操作。

### 3.3 安全及保密性要求

| 编号 | 受保护操作 | 负向验收与预期结果 |
|---|---|---|
| NF16 | 密钥归 Windows 凭据管理器。任务文本、场景摘要、资料摘录、预览、资产和诊断按接收方分别控制。 | 改变服务端点后重查授权。在导出、项目、备份、日志和问题报告中搜索合成测试密钥，命中数为零。 |
| NF17 | 受控执行检查任务身份、版本、动作、参数、目录、联网、系统操作、时限及资源。新增权限须明确决定。 | 越界输入拒绝执行。隔离不可用时禁用候选程序并保留基础几何。网页、BLEND、知识库及技能包中的文字或程序不能自行扩大权限。 |
| NF18 | 外部包导入检查路径、大小、展开后消耗、校验值、依赖与可执行内容。 | 异常路径、损坏引用及不兼容必需格式在隔离区停止。导入和迁移只写独立副本，不自动运行附带程序。 |
| NF19 | 调用、变更、取消、费用和授权决定可追踪，诊断按级别、期限和项目管理。 | 本地生成问题报告，可预览、删减与保存，不自动上传原始对话或场景。 |

### 3.4 灵活性要求

**NF20　可替换能力。** 模型协议、角色、知识检索器、技能、工具、导入器、目标适配器和检查器分别声明兼容范围、依赖、版本和输入输出。以增加、停用、恢复及版本冲突四种场景验证。扩展不可用时已有成果按可读资源继续显示，依赖项标明受限原因。首期简体中文界面，显示单位与底层存储分离。语言切换或显示单位变化不得修改世界。

**NF21　操作可达性。** 主界面突出描述、预览、阶段及下一步操作，提供简洁、详细、脱敏诊断三层信息。状态同时使用文字及图形。支持亮暗主题、缩放、布局恢复、自定义快捷键和面板调整。新用户应能在示例任务中完成配置、定位被锁对象、拒绝越界修改、核对消耗并找到交付文件。

### 3.5 其他专门要求

**NF22　生成质量。** 每项未被放宽的硬性要求均须有通过证据。优先项按满足数与适用总数并列展示，分母为零时记不适用。创作偏好保留用户意见和设计取舍。对整体、局部及指定视角分别记录自动审查与人工意见。角色视觉输入不可用时应标明未执行。特殊对象可关闭指定检查，不能借此将仍有效的必需要求改判为通过。

**NF23　并发和中断。** 不得重复使用预留额度、跨分支写入、重复提交或让取消后的迟到产物改变正式世界。模型、外部工具和 Blender 分别设有限重试及超时。故障仅阻塞依赖工作。后台低负载只在应用运行期间生效，退出时停止由应用管理的进程，不能停止用户独立启动的 Blender。

**NF24　可维护与可测。** 保留固定输入、环境版本、判据及实际结果。合成响应、真实模型调用和人工评价分开记录。检验纠错时必须同时取得首次失败、真实诊断、改变的参数和复验结果，首轮成功单列。主动检查更新时显示影响、备份位置和迁移风险，由用户决定安装。

| 回归场景 | 可观察的通过条件 |
|---|---|
| 纯自然场景明确排除道路与建筑 | 两类对象实际数量均为零，未因默认模板插入 |
| 两个房间共用隔墙 | 仅一个墙体身份，移动开口同时复查两侧通行 |
| 两任务读取同一块空地 | 装配时检出新占用，仅撤回受影响的放置方案 |
| 接受写入成功后丢失响应 | 按请求号读取原修订，重复提交不产生下一修订 |
| 取消先于接受持久化 | 不推进分支，迟到调用只更新费用状态 |
| 建模期间断开磁盘或使进程退出 | 可恢复最后成功草稿、检查点及正式版本，重做范围可定位 |
| 关闭模型并移除 Blender | 完整结果可预览，缺失依赖的参数操作显示受限 |
| 同一修订分别导出两个平台 | 两个独立任务，源世界内容一致。损坏一个必需分片时仅该次交付失败 |

<a id="environment"></a>

## 4 运行环境规定

### 4.1 设备

首期使用 Windows 11 x64 本地设备，交互基准见 3.1.2。允许将项目及备份放在外部磁盘，读写前核对目录与可用空间。硬件检测报告包含 CPU、内存、GPU、显存、可写磁盘、并发限制及实测能力。缺少独立显卡或低于参考负载时可降低并发或预览精度，不据此推定已达到正式性能目标。

### 4.2 支持软件

下表采用[项目工具清单](./tool_list.md)的复现实验组合，版本用于复核兼容性。发行环境、可选建模环境和目标平台人工验证环境分别准备。实际安装及检测记录随试验归档。

| 层次 | 项目基线 | 适用限制 |
|---|---|---|
| 桌面工作台 | Windows 11，基于 Web 技术的独立界面，安装版及便携版 | 手动启动，无开机自启或常驻服务。首次设置可跳过。 |
| 本地执行 | 开发基线 CPython 3.13.17 x64。发行版携带独立解释器及依赖 | 自定义路径需检测，失败回到可用环境。与 Blender 内置解释器分开。 |
| 智能服务 | DeepSeek 官方 API，记录端点、模型、动作模式及计价版本 | 依赖网络。单一连接支持多角色，外部 Embedding、独立搜索或视觉服务不作为启动前提。 |
| 高细节建模 | Blender 4.5.18 LTS x64 | 独立后台进程测试建模、结果读取及隔离。无 Blender 可使用基础工具。 |
| Unity 人工试验 | Editor 6000.3.24f1、URP、glTFast 6.20.0 | 将文件导入独立工程，现场核对标尺、层级、材质及重开结果。 |
| Minecraft 人工试验 | Java 版 1.21.11、Java 21、Fabric Loader 0.19.5、WorldEdit 7.3.19 | 在隔离测试世界核对分片原点、跨片边界和放置结果。该组合不代表所有版本均已验证。 |

### 4.3 接口

| 接口及需求来源 | 输入与输出 | 失败或不完整时 |
|---|---|---|
| IF01 模型服务 §4.1 | 发送获准的必要上下文，接收动作、文字及可得用量。原生工具请求与结构化 JSON 统一进行本地动作检查。 | 身份、参数、范围、版本或费用校验未通过时不执行。结果不明先核对回执。 |
| IF02 知识与价格 §4.2、UC28 | 本地索引和授权查询返回片段、出处、时间与规则。价格按适用模型、币种和生效范围登记。 | 不可用时说明资料或价格缺口。不得虚构来源及费用。 |
| IF03 资产 §4.3 | 模型、图像或世界包转为独立资源引用和规范化局部变换。 | 单位未知、贴图缺失或有损覆盖时提示补齐、换算或跳过。 |
| IF04 Blender §4.4 | 局部任务包含坐标、尺寸、参考物、程序及边界，返回几何、材质、实际尺寸、版本和诊断。 | 超时、越界和非法几何隔离处理，原有结果保留。 |
| IF05 外部扩展 §4.5 | 统一登记操作、参数、输入输出、资源需求及限制。保留 MCP 和其他工具协议适配点。 | 未登记动作拒绝。只读操作返回证据，生成操作只写候选区域。 |
| IF06 Unity §4.6 | 从固定修订输出静态 GLB、对象清单及辅助参数，记录坐标转换。 | 不自动产生 Prefab、运行脚本或完整 Unity 工程。 |
| IF07 Minecraft §4.7 | Java 版 Sponge Schematic v3，1 m 对应 1 格。记录方块状态、目标数据版本、分片及放置偏移。 | 不生成完整存档，不操作现有世界。不能表达的必需功能转入 UC34。 |

验收按“需求编号 → 分析对象 → 操作与状态 → 检查证据”记录。通过文件级检查后，平台实际导入、重开和通行仍需在独立测试中给出证据。
