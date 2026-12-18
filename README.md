# World Builder · 课程版

分支 `simplification4class` 沿用完整项目的 MAS 协作与 WIR 源数据原则。本分支交付需求、分析、建模和验收设计。完整版保留在 `main`，共同基线为 `b771718`。

**演示目标**　描述一间研究室。通过自动检索与 Blender 试做获得一种新灯具技能，将它用于不同对象。仅用文字修改其中一盏灯，接受后保存。离线重开，并导出一份可在 Unity 中导入的静态 GLB。

| 入口 | 阅读与编辑 |
|---|---|
| 课程需求 | [阅读版](spec/requirement_spec.html) · [PDF](spec/requirement_spec.pdf) · [Markdown](spec/requirement_spec.md) |
| 需求分析 | [阅读版](spec/requirement_analysis_spec.html) · [PDF](spec/requirement_analysis_spec.pdf) · [Markdown](spec/requirement_analysis_spec.md) |
| 建模 | [子系统和类的职责](spec/design/README.md) · [PlantUML 与 SVG](spec/image/analysis/index.md) |
| 复现实验 | [工具清单](spec/tool_list.md) · [旧原型资料](previous/README.md) |

## 范围对照

下表左列均为完整版基线编号，课程版编号独立。不同版本的同号用例不能直接互换。

| 原用例 | 课程版去向 | 延后内容 |
|---|---|---|
| UC01–04 | UC01 单一连接与 Blender 检测 | 多协议与动态角色绑定 |
| UC05–08 | UC05–06 检索与技能，UC09 创建和复用资产 | 任意程序生成、广泛格式导入、全局库 |
| UC09–14 | UC07 单一方案与有限纠错，UC04 接受或放弃 | 多方案融合、递归并发、检查点 |
| UC15–21 | UC03 预览选取，UC08 单对象文字修改，UC04 确认 | 手动建模、锁、撤销栈和平台预览 |
| UC22–27 | UC02 新建与重开，UC04 接受即保存 | 历史版本、分支、迁移和任务恢复 |
| UC28–30 | IF01 调用次数及可得用量 | 实时金额、预算分配及成本报表 |
| UC31–35 | UC10 Unity 全场静态 GLB | Minecraft、增量导出、导出历史 |

当前课程版没有独立可执行应用。旧版归档的程序和测试结果仅供参考。阅读 HTML 时请保留对应的 `spec/image` 目录。
