# World Builder 课程版图目录

[需求规约](../../requirement_spec.md)　·　[分析规约](../../requirement_analysis_spec.md)

共 15 张图。每个编号对应一份 PlantUML 源码及其直接导出的 SVG。重复出现的类按同一个类型解释。

| 图号 | 主题 | 模型 |
|---|---|---|
| [MAS](./MAS.svg) | 多智能体协作与本地执行边界 | [PlantUML](./plantuml/MAS.puml) |
| [UC](./UC.svg) | 系统边界与全部课程用例 | [PlantUML](./plantuml/UC.puml) |
| [PK](./PK.svg) | 四个子系统的依赖方向 | [PlantUML](./plantuml/PK.puml) |
| [AD01](./AD01.svg) | 生成、确认及交付活动 | [PlantUML](./plantuml/AD01.puml) |
| [SW01](./SW01.svg) | 从风格缺口到新对象复用 | [PlantUML](./plantuml/SW01.puml) |
| [CD01](./CD01.svg) | 工作台、候选和唯一提交入口 | [PlantUML](./plantuml/CD01.puml) |
| [CD02](./CD02.svg) | 资料与技能的独立生命周期 | [PlantUML](./plantuml/CD02.puml) |
| [CD03](./CD03.svg) | 固定角色与任务分工 | [PlantUML](./plantuml/CD03.puml) |
| [CD04](./CD04.svg) | 资产构建与只读交付 | [PlantUML](./plantuml/CD04.puml) |
| [CD05](./CD05.svg) | WIR 中的身份、实例与资源 | [PlantUML](./plantuml/CD05.puml) |
| [OD01](./OD01.svg) | 同一技能生成不同资产，同一资产供多个实例引用 | [PlantUML](./plantuml/OD01.puml) |
| [ST01](./ST01.svg) | 工作台中的候选与正式场景 | [PlantUML](./plantuml/ST01.puml) |
| [SD01](./SD01.svg) | 研究、试做和技能登记的调用顺序 | [PlantUML](./plantuml/SD01.puml) |
| [SD02](./SD02.svg) | 单对象修改、复核和保存 | [PlantUML](./plantuml/SD02.puml) |
| [SD03](./SD03.svg) | 离线重开和 Unity 文件交付 | [PlantUML](./plantuml/SD03.puml) |

## 本地重绘

本版使用 OpenJDK 21、PlantUML 1.2025.4、UTF-8 和 PingFang SC。静态结构和状态图使用内置 Smetana 引擎。可用本机安装的中文字体替换 defaultFontName，并复查标签宽度。

在本目录执行以下命令，将 plantuml.jar 换为本机路径。命令覆盖与模型同名的 SVG，输出目录相对于模型位置。

```sh
java -Djava.awt.headless=true -jar plantuml.jar -charset UTF-8 -failfast2 -nometadata -tsvg -o .. plantuml
```
