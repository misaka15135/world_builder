# World Builder 需求分析图目录

[返回需求分析规约](../../requirement_analysis_spec.md)　·　[原规约总体用例图](../usecase/00-system.svg)　·　[多智能体协作架构 MAS01](../scene-generation-workflow.svg)　·　[架构 SVGZ](../scene-generation-workflow.svgz)

189 张分析图由 PlantUML 从同名 .puml 模型直接导出为 SVG。AD、SW、SD 的数字对应原用例号，其他视图独立编号。

## 编辑与重绘

本版采用 PlantUML 1.2025.4、OpenJDK 21 和 PingFang SC 字体。类、对象、状态及系统边界图使用内置的 Smetana 排版引擎。活动图、泳道图和顺序图使用 PlantUML 的相应语法。模型中的中文使用 UTF-8，参考网格仅用于 HTML 屏幕阅读。

在本目录下打开 `plantuml` 中的模型，使用本地 PlantUML 编辑器预览。也可将下列命令中的 plantuml.jar 替换为实际文件路径，在本目录运行。第一条命令重绘一张图，第二条重绘全部分析图。

```sh
java -Djava.awt.headless=true -jar plantuml.jar -charset UTF-8 -failfast2 -nometadata -tsvg -o .. plantuml/SD15.puml
java -Djava.awt.headless=true -jar plantuml.jar -charset UTF-8 -failfast2 -nometadata -tsvg -o .. plantuml
```

输出目录相对于输入文件所在的目录解析，原有 SVG 会被同名结果替换。若本机缺少 PingFang SC，可将模型中的 defaultFontName 改为本机安装的中文字体后重绘，并复核标签间距。0.1 版的 draw.io 文件保留在 source 目录，仅用于历史对照。沿用原规约的 MAS01 架构图及系统用例总图单独维护。

## 系统边界

| 图号 | 名称 | 编辑文件 |
| --- | --- | --- |
| [CTX](./CTX.svg) | World Builder　系统范围与信息交换 | [PlantUML](./plantuml/CTX.puml) |

## 总体活动

| 图号 | 名称 | 编辑文件 |
| --- | --- | --- |
| [AF01](./AF01.svg) | 系统总体业务 | [PlantUML](./plantuml/AF01.puml) |
| [AF02](./AF02.svg) | 智能生成与逐级装配 | [PlantUML](./plantuml/AF02.puml) |
| [AF03](./AF03.svg) | 局部自然语言修改 | [PlantUML](./plantuml/AF03.puml) |
| [AF04](./AF04.svg) | 单目标导出 | [PlantUML](./plantuml/AF04.puml) |

## 用例活动

| 图号 | 名称 | 编辑文件 |
| --- | --- | --- |
| [AD01](./AD01.svg) | UC01　配置大语言模型服务 · 活动 | [PlantUML](./plantuml/AD01.puml) |
| [AD02](./AD02.svg) | UC02　测试模型服务连接 · 活动 | [PlantUML](./plantuml/AD02.puml) |
| [AD03](./AD03.svg) | UC03　管理模型配置 · 活动 | [PlantUML](./plantuml/AD03.puml) |
| [AD04](./AD04.svg) | UC04　配置运行环境 · 活动 | [PlantUML](./plantuml/AD04.puml) |
| [AD05](./AD05.svg) | UC05　管理知识库 · 活动 | [PlantUML](./plantuml/AD05.puml) |
| [AD06](./AD06.svg) | UC06　管理场景资产 · 活动 | [PlantUML](./plantuml/AD06.puml) |
| [AD07](./AD07.svg) | UC07　管理技能库 · 活动 | [PlantUML](./plantuml/AD07.puml) |
| [AD08](./AD08.svg) | UC08　获取与积累设计技能 · 活动 | [PlantUML](./plantuml/AD08.puml) |
| [AD09](./AD09.svg) | UC09　创建地图生成任务 · 活动 | [PlantUML](./plantuml/AD09.puml) |
| [AD10](./AD10.svg) | UC10　分析与确认地图需求 · 活动 | [PlantUML](./plantuml/AD10.puml) |
| [AD11](./AD11.svg) | UC11　生成与选择规划方案 · 活动 | [PlantUML](./plantuml/AD11.puml) |
| [AD12](./AD12.svg) | UC12　生成地图场景 · 活动 | [PlantUML](./plantuml/AD12.puml) |
| [AD13](./AD13.svg) | UC13　管理地图生成过程 · 活动 | [PlantUML](./plantuml/AD13.puml) |
| [AD14](./AD14.svg) | UC14　检查与接受生成结果 · 活动 | [PlantUML](./plantuml/AD14.puml) |
| [AD15](./AD15.svg) | UC15　预览地图场景 · 活动 | [PlantUML](./plantuml/AD15.puml) |
| [AD16](./AD16.svg) | UC16　选择场景对象与区域 · 活动 | [PlantUML](./plantuml/AD16.puml) |
| [AD17](./AD17.svg) | UC17　查看与手动编辑对象 · 活动 | [PlantUML](./plantuml/AD17.puml) |
| [AD18](./AD18.svg) | UC18　自然语言修改地图 · 活动 | [PlantUML](./plantuml/AD18.puml) |
| [AD19](./AD19.svg) | UC19　锁定与解锁场景内容 · 活动 | [PlantUML](./plantuml/AD19.puml) |
| [AD20](./AD20.svg) | UC20　对比与接受修改结果 · 活动 | [PlantUML](./plantuml/AD20.puml) |
| [AD21](./AD21.svg) | UC21　撤销与重做操作 · 活动 | [PlantUML](./plantuml/AD21.puml) |
| [AD22](./AD22.svg) | UC22　创建与管理地图项目 · 活动 | [PlantUML](./plantuml/AD22.puml) |
| [AD23](./AD23.svg) | UC23　保存地图项目 · 活动 | [PlantUML](./plantuml/AD23.puml) |
| [AD24](./AD24.svg) | UC24　查看与恢复历史版本 · 活动 | [PlantUML](./plantuml/AD24.puml) |
| [AD25](./AD25.svg) | UC25　管理设计分支 · 活动 | [PlantUML](./plantuml/AD25.puml) |
| [AD26](./AD26.svg) | UC26　导入与导出项目 · 活动 | [PlantUML](./plantuml/AD26.puml) |
| [AD27](./AD27.svg) | UC27　恢复异常中断项目 · 活动 | [PlantUML](./plantuml/AD27.puml) |
| [AD28](./AD28.svg) | UC28　配置预算与估算成本 · 活动 | [PlantUML](./plantuml/AD28.puml) |
| [AD29](./AD29.svg) | UC29　管理运行资源与预算 · 活动 | [PlantUML](./plantuml/AD29.puml) |
| [AD30](./AD30.svg) | UC30　查看资源消耗报告 · 活动 | [PlantUML](./plantuml/AD30.puml) |
| [AD31](./AD31.svg) | UC31　配置地图导出任务 · 活动 | [PlantUML](./plantuml/AD31.puml) |
| [AD32](./AD32.svg) | UC32　导出 Unity 地图 · 活动 | [PlantUML](./plantuml/AD32.puml) |
| [AD33](./AD33.svg) | UC33　导出 Minecraft 地图 · 活动 | [PlantUML](./plantuml/AD33.puml) |
| [AD34](./AD34.svg) | UC34　处理导出冲突 · 活动 | [PlantUML](./plantuml/AD34.puml) |
| [AD35](./AD35.svg) | UC35　查看与管理导出记录 · 活动 | [PlantUML](./plantuml/AD35.puml) |

## 用例泳道

| 图号 | 名称 | 编辑文件 |
| --- | --- | --- |
| [SW01](./SW01.svg) | UC01　配置大语言模型服务 · 职责 | [PlantUML](./plantuml/SW01.puml) |
| [SW02](./SW02.svg) | UC02　测试模型服务连接 · 职责 | [PlantUML](./plantuml/SW02.puml) |
| [SW03](./SW03.svg) | UC03　管理模型配置 · 职责 | [PlantUML](./plantuml/SW03.puml) |
| [SW04](./SW04.svg) | UC04　配置运行环境 · 职责 | [PlantUML](./plantuml/SW04.puml) |
| [SW05](./SW05.svg) | UC05　管理知识库 · 职责 | [PlantUML](./plantuml/SW05.puml) |
| [SW06](./SW06.svg) | UC06　管理场景资产 · 职责 | [PlantUML](./plantuml/SW06.puml) |
| [SW07](./SW07.svg) | UC07　管理技能库 · 职责 | [PlantUML](./plantuml/SW07.puml) |
| [SW08](./SW08.svg) | UC08　获取与积累设计技能 · 职责 | [PlantUML](./plantuml/SW08.puml) |
| [SW09](./SW09.svg) | UC09　创建地图生成任务 · 职责 | [PlantUML](./plantuml/SW09.puml) |
| [SW10](./SW10.svg) | UC10　分析与确认地图需求 · 职责 | [PlantUML](./plantuml/SW10.puml) |
| [SW11](./SW11.svg) | UC11　生成与选择规划方案 · 职责 | [PlantUML](./plantuml/SW11.puml) |
| [SW12](./SW12.svg) | UC12　生成地图场景 · 职责 | [PlantUML](./plantuml/SW12.puml) |
| [SW13](./SW13.svg) | UC13　管理地图生成过程 · 职责 | [PlantUML](./plantuml/SW13.puml) |
| [SW14](./SW14.svg) | UC14　检查与接受生成结果 · 职责 | [PlantUML](./plantuml/SW14.puml) |
| [SW15](./SW15.svg) | UC15　预览地图场景 · 职责 | [PlantUML](./plantuml/SW15.puml) |
| [SW16](./SW16.svg) | UC16　选择场景对象与区域 · 职责 | [PlantUML](./plantuml/SW16.puml) |
| [SW17](./SW17.svg) | UC17　查看与手动编辑对象 · 职责 | [PlantUML](./plantuml/SW17.puml) |
| [SW18](./SW18.svg) | UC18　自然语言修改地图 · 职责 | [PlantUML](./plantuml/SW18.puml) |
| [SW19](./SW19.svg) | UC19　锁定与解锁场景内容 · 职责 | [PlantUML](./plantuml/SW19.puml) |
| [SW20](./SW20.svg) | UC20　对比与接受修改结果 · 职责 | [PlantUML](./plantuml/SW20.puml) |
| [SW21](./SW21.svg) | UC21　撤销与重做操作 · 职责 | [PlantUML](./plantuml/SW21.puml) |
| [SW22](./SW22.svg) | UC22　创建与管理地图项目 · 职责 | [PlantUML](./plantuml/SW22.puml) |
| [SW23](./SW23.svg) | UC23　保存地图项目 · 职责 | [PlantUML](./plantuml/SW23.puml) |
| [SW24](./SW24.svg) | UC24　查看与恢复历史版本 · 职责 | [PlantUML](./plantuml/SW24.puml) |
| [SW25](./SW25.svg) | UC25　管理设计分支 · 职责 | [PlantUML](./plantuml/SW25.puml) |
| [SW26](./SW26.svg) | UC26　导入与导出项目 · 职责 | [PlantUML](./plantuml/SW26.puml) |
| [SW27](./SW27.svg) | UC27　恢复异常中断项目 · 职责 | [PlantUML](./plantuml/SW27.puml) |
| [SW28](./SW28.svg) | UC28　配置预算与估算成本 · 职责 | [PlantUML](./plantuml/SW28.puml) |
| [SW29](./SW29.svg) | UC29　管理运行资源与预算 · 职责 | [PlantUML](./plantuml/SW29.puml) |
| [SW30](./SW30.svg) | UC30　查看资源消耗报告 · 职责 | [PlantUML](./plantuml/SW30.puml) |
| [SW31](./SW31.svg) | UC31　配置地图导出任务 · 职责 | [PlantUML](./plantuml/SW31.puml) |
| [SW32](./SW32.svg) | UC32　导出 Unity 地图 · 职责 | [PlantUML](./plantuml/SW32.puml) |
| [SW33](./SW33.svg) | UC33　导出 Minecraft 地图 · 职责 | [PlantUML](./plantuml/SW33.puml) |
| [SW34](./SW34.svg) | UC34　处理导出冲突 · 职责 | [PlantUML](./plantuml/SW34.puml) |
| [SW35](./SW35.svg) | UC35　查看与管理导出记录 · 职责 | [PlantUML](./plantuml/SW35.puml) |

## 子活动

| 图号 | 名称 | 编辑文件 |
| --- | --- | --- |
| [SA04](./SA04.svg) | 技能隔离试做与验证 | [PlantUML](./plantuml/SA04.puml) |
| [SA09](./SA09.svg) | 递归委派 | [PlantUML](./plantuml/SA09.puml) |
| [SA10](./SA10.svg) | 工具执行与回执 | [PlantUML](./plantuml/SA10.puml) |
| [SA13](./SA13.svg) | 并行成果装配 | [PlantUML](./plantuml/SA13.puml) |
| [SA14](./SA14.svg) | 局部返工与复验 | [PlantUML](./plantuml/SA14.puml) |
| [SA18](./SA18.svg) | 恢复指定检查点 | [PlantUML](./plantuml/SA18.puml) |
| [SA20](./SA20.svg) | 成果验收与提交 | [PlantUML](./plantuml/SA20.puml) |
| [SA45](./SA45.svg) | 并发费用预留 | [PlantUML](./plantuml/SA45.puml) |
| [SA57](./SA57.svg) | 方块映射与争格处理 | [PlantUML](./plantuml/SA57.puml) |
| [SA63](./SA63.svg) | 增量导出影响分析 | [PlantUML](./plantuml/SA63.puml) |

## 分析类

| 图号 | 名称 | 编辑文件 |
| --- | --- | --- |
| [CD01](./CD01.svg) | 系统总体 | [PlantUML](./plantuml/CD01.puml) |
| [CD02](./CD02.svg) | 模型与服务配置 | [PlantUML](./plantuml/CD02.puml) |
| [CD03](./CD03.svg) | 知识、技能与资产 | [PlantUML](./plantuml/CD03.puml) |
| [CD04](./CD04.svg) | 地图生成 | [PlantUML](./plantuml/CD04.puml) |
| [CD05](./CD05.svg) | 预览与编辑 | [PlantUML](./plantuml/CD05.puml) |
| [CD06](./CD06.svg) | 项目与版本 | [PlantUML](./plantuml/CD06.puml) |
| [CD07](./CD07.svg) | 预算及资源 | [PlantUML](./plantuml/CD07.puml) |
| [CD08](./CD08.svg) | 单平台导出 | [PlantUML](./plantuml/CD08.puml) |
| [CD09](./CD09.svg) | MAS 角色与实例 | [PlantUML](./plantuml/CD09.puml) |
| [CD10](./CD10.svg) | 任务分解与调度 | [PlantUML](./plantuml/CD10.puml) |
| [CD11](./CD11.svg) | 上下文、消息与成果 | [PlantUML](./plantuml/CD11.puml) |
| [CD12](./CD12.svg) | WIR 身份与层级 | [PlantUML](./plantuml/CD12.puml) |
| [CD13](./CD13.svg) | 几何、材质与实例 | [PlantUML](./plantuml/CD13.puml) |
| [CD14](./CD14.svg) | 空间关系与保护 | [PlantUML](./plantuml/CD14.puml) |
| [CD15](./CD15.svg) | 知识检索与技能生成 | [PlantUML](./plantuml/CD15.puml) |
| [CD16](./CD16.svg) | 工具与外部建模 | [PlantUML](./plantuml/CD16.puml) |
| [CD17](./CD17.svg) | 质量检查与返工 | [PlantUML](./plantuml/CD17.puml) |

## 对象实例

| 图号 | 名称 | 编辑文件 |
| --- | --- | --- |
| [OD01](./OD01.svg) | 六种角色与并行实例 | [PlantUML](./plantuml/OD01.puml) |
| [OD02](./OD02.svg) | 任务分解与分配 | [PlantUML](./plantuml/OD02.puml) |
| [OD03](./OD03.svg) | 共享工作空间 | [PlantUML](./plantuml/OD03.puml) |
| [OD04](./OD04.svg) | 成果逐级装配 | [PlantUML](./plantuml/OD04.puml) |
| [OD05](./OD05.svg) | 校园对象层级 | [PlantUML](./plantuml/OD05.puml) |
| [OD06](./OD06.svg) | 同一吊灯的版本 | [PlantUML](./plantuml/OD06.puml) |
| [OD07](./OD07.svg) | 跨区桥梁 | [PlantUML](./plantuml/OD07.puml) |
| [OD08](./OD08.svg) | 参数化黄铜吊灯 | [PlantUML](./plantuml/OD08.puml) |
| [OD09](./OD09.svg) | 共享书桌与实例覆盖 | [PlantUML](./plantuml/OD09.puml) |
| [OD10](./OD10.svg) | 雕塑的多精度表示 | [PlantUML](./plantuml/OD10.puml) |
| [OD11](./OD11.svg) | 共用门洞与隔墙 | [PlantUML](./plantuml/OD11.puml) |
| [OD12](./OD12.svg) | 挂点与净高 | [PlantUML](./plantuml/OD12.puml) |
| [OD13](./OD13.svg) | 入口与楼梯通行 | [PlantUML](./plantuml/OD13.puml) |
| [OD14](./OD14.svg) | 间接移动与用户锁 | [PlantUML](./plantuml/OD14.puml) |
| [OD15](./OD15.svg) | 风格证据与出处 | [PlantUML](./plantuml/OD15.puml) |
| [OD16](./OD16.svg) | 技能与构建依赖 | [PlantUML](./plantuml/OD16.puml) |
| [OD17](./OD17.svg) | 隔离试做与登记 | [PlantUML](./plantuml/OD17.puml) |
| [OD18](./OD18.svg) | 技能落实为世界对象 | [PlantUML](./plantuml/OD18.puml) |
| [OD19](./OD19.svg) | 工具请求与测量回执 | [PlantUML](./plantuml/OD19.puml) |
| [OD20](./OD20.svg) | 程序生成与登记 | [PlantUML](./plantuml/OD20.puml) |
| [OD21](./OD21.svg) | 模型转入候选 | [PlantUML](./plantuml/OD21.puml) |
| [OD22](./OD22.svg) | 任务份额与调用预留 | [PlantUML](./plantuml/OD22.puml) |
| [OD23](./OD23.svg) | 吊灯净高与返工 | [PlantUML](./plantuml/OD23.puml) |
| [OD24](./OD24.svg) | 图书馆静态模型导出 | [PlantUML](./plantuml/OD24.puml) |
| [OD25](./OD25.svg) | 图书馆方块文件导出 | [PlantUML](./plantuml/OD25.puml) |

## 状态转换

| 图号 | 名称 | 编辑文件 |
| --- | --- | --- |
| [ST00](./ST00.svg) | 连接检测 · 状态转换 | [PlantUML](./plantuml/ST00.puml) |
| [ST01](./ST01.svg) | 生成任务 · 状态转换 | [PlantUML](./plantuml/ST01.puml) |
| [ST02](./ST02.svg) | 成果接受 · 状态转换 | [PlantUML](./plantuml/ST02.puml) |
| [ST03](./ST03.svg) | 暂停与恢复 · 状态转换 | [PlantUML](./plantuml/ST03.puml) |
| [ST04](./ST04.svg) | 取消与回收 · 状态转换 | [PlantUML](./plantuml/ST04.puml) |
| [ST05](./ST05.svg) | Agent 实例 · 状态转换 | [PlantUML](./plantuml/ST05.puml) |
| [ST06](./ST06.svg) | 模型请求 · 状态转换 | [PlantUML](./plantuml/ST06.puml) |
| [ST07](./ST07.svg) | 工具调用 · 状态转换 | [PlantUML](./plantuml/ST07.puml) |
| [ST08](./ST08.svg) | 候选方案 · 状态转换 | [PlantUML](./plantuml/ST08.puml) |
| [ST09](./ST09.svg) | 技能版本 · 状态转换 | [PlantUML](./plantuml/ST09.puml) |
| [ST10](./ST10.svg) | 建模程序 · 状态转换 | [PlantUML](./plantuml/ST10.puml) |
| [ST11](./ST11.svg) | 返工问题 · 状态转换 | [PlantUML](./plantuml/ST11.puml) |
| [ST12](./ST12.svg) | 费用预留 · 状态转换 | [PlantUML](./plantuml/ST12.puml) |
| [ST13](./ST13.svg) | 导出任务 · 状态转换 | [PlantUML](./plantuml/ST13.puml) |
| [ST14](./ST14.svg) | 工作草稿 · 状态转换 | [PlantUML](./plantuml/ST14.puml) |

## 跨用例顺序

| 图号 | 名称 | 编辑文件 |
| --- | --- | --- |
| [XS01](./XS01.svg) | A 主控的需求确认 | [PlantUML](./plantuml/XS01.puml) |
| [XS02](./XS02.svg) | B 地势与岸线交付 | [PlantUML](./plantuml/XS02.puml) |
| [XS03](./XS03.svg) | C 研究与技能生成 | [PlantUML](./plantuml/XS03.puml) |
| [XS04](./XS04.svg) | D 规划与多方案选择 | [PlantUML](./plantuml/XS04.puml) |
| [XS05](./XS05.svg) | E 递归委派与装配 | [PlantUML](./plantuml/XS05.puml) |
| [XS06](./XS06.svg) | F 专项审查与返工 | [PlantUML](./plantuml/XS06.puml) |
| [XS07](./XS07.svg) | 工具请求与程序修正 | [PlantUML](./plantuml/XS07.puml) |
| [XS08](./XS08.svg) | 并发额度争用 | [PlantUML](./plantuml/XS08.puml) |
| [XS09](./XS09.svg) | 接受与异常重开 | [PlantUML](./plantuml/XS09.puml) |
| [XS10](./XS10.svg) | 暂停与检查点恢复 | [PlantUML](./plantuml/XS10.puml) |
| [XS11](./XS11.svg) | WIR 单目标交付 | [PlantUML](./plantuml/XS11.puml) |
| [XS12](./XS12.svg) | 并行写入与空间冲突 | [PlantUML](./plantuml/XS12.puml) |

## 用例顺序

| 图号 | 名称 | 编辑文件 |
| --- | --- | --- |
| [SD01](./SD01.svg) | UC01　配置大语言模型服务 | [PlantUML](./plantuml/SD01.puml) |
| [SD02](./SD02.svg) | UC02　测试模型服务连接 | [PlantUML](./plantuml/SD02.puml) |
| [SD03](./SD03.svg) | UC03　管理模型配置 | [PlantUML](./plantuml/SD03.puml) |
| [SD04](./SD04.svg) | UC04　配置运行环境 | [PlantUML](./plantuml/SD04.puml) |
| [SD05](./SD05.svg) | UC05　管理知识库 | [PlantUML](./plantuml/SD05.puml) |
| [SD06](./SD06.svg) | UC06　管理场景资产 | [PlantUML](./plantuml/SD06.puml) |
| [SD07](./SD07.svg) | UC07　管理技能库 | [PlantUML](./plantuml/SD07.puml) |
| [SD08](./SD08.svg) | UC08　获取与积累设计技能 | [PlantUML](./plantuml/SD08.puml) |
| [SD09](./SD09.svg) | UC09　创建地图生成任务 | [PlantUML](./plantuml/SD09.puml) |
| [SD10](./SD10.svg) | UC10　分析与确认地图需求 | [PlantUML](./plantuml/SD10.puml) |
| [SD11](./SD11.svg) | UC11　生成与选择规划方案 | [PlantUML](./plantuml/SD11.puml) |
| [SD12](./SD12.svg) | UC12　生成地图场景 | [PlantUML](./plantuml/SD12.puml) |
| [SD13](./SD13.svg) | UC13　管理地图生成过程 | [PlantUML](./plantuml/SD13.puml) |
| [SD14](./SD14.svg) | UC14　检查与接受生成结果 | [PlantUML](./plantuml/SD14.puml) |
| [SD15](./SD15.svg) | UC15　预览地图场景 | [PlantUML](./plantuml/SD15.puml) |
| [SD16](./SD16.svg) | UC16　选择场景对象与区域 | [PlantUML](./plantuml/SD16.puml) |
| [SD17](./SD17.svg) | UC17　查看与手动编辑对象 | [PlantUML](./plantuml/SD17.puml) |
| [SD18](./SD18.svg) | UC18　自然语言修改地图 | [PlantUML](./plantuml/SD18.puml) |
| [SD19](./SD19.svg) | UC19　锁定与解锁场景内容 | [PlantUML](./plantuml/SD19.puml) |
| [SD20](./SD20.svg) | UC20　对比与接受修改结果 | [PlantUML](./plantuml/SD20.puml) |
| [SD21](./SD21.svg) | UC21　撤销与重做操作 | [PlantUML](./plantuml/SD21.puml) |
| [SD22](./SD22.svg) | UC22　创建与管理地图项目 | [PlantUML](./plantuml/SD22.puml) |
| [SD23](./SD23.svg) | UC23　保存地图项目 | [PlantUML](./plantuml/SD23.puml) |
| [SD24](./SD24.svg) | UC24　查看与恢复历史版本 | [PlantUML](./plantuml/SD24.puml) |
| [SD25](./SD25.svg) | UC25　管理设计分支 | [PlantUML](./plantuml/SD25.puml) |
| [SD26](./SD26.svg) | UC26　导入与导出项目 | [PlantUML](./plantuml/SD26.puml) |
| [SD27](./SD27.svg) | UC27　恢复异常中断项目 | [PlantUML](./plantuml/SD27.puml) |
| [SD28](./SD28.svg) | UC28　配置预算与估算成本 | [PlantUML](./plantuml/SD28.puml) |
| [SD29](./SD29.svg) | UC29　管理运行资源与预算 | [PlantUML](./plantuml/SD29.puml) |
| [SD30](./SD30.svg) | UC30　查看资源消耗报告 | [PlantUML](./plantuml/SD30.puml) |
| [SD31](./SD31.svg) | UC31　配置地图导出任务 | [PlantUML](./plantuml/SD31.puml) |
| [SD32](./SD32.svg) | UC32　导出 Unity 地图 | [PlantUML](./plantuml/SD32.puml) |
| [SD33](./SD33.svg) | UC33　导出 Minecraft 地图 | [PlantUML](./plantuml/SD33.puml) |
| [SD34](./SD34.svg) | UC34　处理导出冲突 | [PlantUML](./plantuml/SD34.puml) |
| [SD35](./SD35.svg) | UC35　查看与管理导出记录 | [PlantUML](./plantuml/SD35.puml) |
