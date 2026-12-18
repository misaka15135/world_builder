# World Builder 旧版参考资料

这里收录了旧项目中可以帮助重新梳理需求、建立模型和设计验收用例的材料。旧文档中的“已确认”“冻结”和“下一步”仅记录当时的决定。新项目的需求、架构与排期由新一轮评审确定。

## 从一个具体问题开始

**玩家要求改河道，同时锁定塔楼地基。如果新河道穿过地基，系统该怎么做？**

1. 先描述玩家想改变什么、必须保留什么，以及冲突时希望看到什么结果。
2. 打开[冲突样例](03-prototype/examples/locked_edit_conflict.world.json)，检查旧模型如何记录锁、空间冲突、失败修订和上一次有效状态。
3. 再讨论验收方法。例如，拒绝这次修改后重新打开场景，怎样证明地基和原河道都保持原状？是否需要向玩家展示可选路线？

先写出自己的答案，再对照旧方案。以下资料按用途排列。

| 阶段 | 建议先读 | 使用边界 |
|---|---|---|
| 需求工程 | [原始问题记录](01-requirements/01_problem_restatement.md) · [后期需求草案](01-requirements/00_scope_and_requirements.md) · [质量与验收](01-requirements/12_quality_and_acceptance.md) | 比较从城邦生成到自然与混合场景的范围变化，区分用户目标、解决方案和待验证假设。 |
| 可行性 | [历史调研](01-requirements/02_feasibility.md) · [生成方法](01-requirements/002_generation_evidence.md) · [数据表示与导出](01-requirements/003_representation_evidence.md) | 保留原访问日期和适用范围。本次未重新核查外部资料。 |
| 建模 | [离线设计阅读页](02-models/index.html) · [领域类图](02-models/diagrams/03_domain_class.mmd) · [世界与事务](02-models/04_world_and_transactions.md) · [任务图及反例](02-models/scenario_graphs.json) | 阅读页含 17 张图，可编辑源在 [diagrams](02-models/diagrams/)。行动协议、修订机制和目标架构属于设计草案。 |
| 数据设计 | [WIR 契约](03-prototype/wir-v0.1.md) · [存储决策](03-prototype/0001-wir-authority-and-packaging.md) · [双层建筑](03-prototype/examples/two_storey_building.world.json) · [跨区桥梁](03-prototype/examples/river_bridge_cross_chunk.world.json) | 0.1.0 示例采用米、弧度和右手坐标系，轴向为东、北、上。平台转换另见[能力矩阵](03-prototype/target-capability-matrix.md)。 |
| 构建 | [原型运行说明](03-prototype/05_api_agent_pipeline.md) · [源码与测试压缩包](03-prototype/source-0.1.0.zip) | 旧实现为固定 A–F 流程。压缩包保留实现、规则、配置示例、测试及 Unity C# 脚本，未包含完整 Unity 工程、工单检查或运行环境。本次未重新构建。 |

## 验收案例

- **操作与预览**。对比 [Figma 交互设想](04-evidence/workbench/figma-candidate-review.png)和[旧工作台截图](04-evidence/workbench/application.png)，区分设计意图与已有功能。
- **导出与通行**。同一街屋保留了 [Unity 通行记录](04-evidence/street-house/unity-walk-validation.json)、[Minecraft 通行记录](04-evidence/street-house/minecraft-target-validation.json)和两端导出文件。可分别讨论文件生成、平台加载、连续行走与室内观感。
- **失败与回归**。对照[楼梯受阻](04-evidence/stairs/target-v2-failure/stair-blocked.png)与[后续通行记录](04-evidence/stairs/target-v3/validation.json)。另有[室内进水](04-evidence/scenes/building-026-flooded-interior.png)案例，可用于设计水体与建筑的冲突测试。
- **批量测试**。[旧报告](04-evidence/scenes/report.json)记录了 20 个离线规则用例，模型调用次数为零。该结果仅覆盖当时的规则流程。

## 资料来源与恢复

2026-12-15 由 Misaka 整理。范围包括旧文档、设计、代码、测试、样件、构建目录、缓存及根目录忽略规则。保留原有 Git 历史和工作区中的 AGENTS.md。旧工单目录在整理前已移除。

- 基准提交为 `ac06cf906440def92b06e395d3f01923d2e36160`。整理时调整了文档链接。未收录的原文链接指向该提交，访问可能需要仓库权限。可在项目根目录执行 `git show ac06cf9:README.md` 查看当时的入口。
- 本机的 `local/minecraft-recovery.zip` 保存了粘贴前和两次失败后的 Minecraft 测试存档，已加入 Git 忽略规则。存档可能含玩家数据。
- 旧文档检查依赖工单注册表。在独立快照中将 023、025、026 三份旧工单按登记时的 CRLF 换行还原后，原检查通过。此检查仅覆盖历史快照。
- 整理后核对了文档本地链接、22 份 JSON 的语法、两个压缩包的完整性、街屋跨平台几何标识和楼梯修复样件的 SHA-256。未调用模型或重新执行平台加载与实走测试。
