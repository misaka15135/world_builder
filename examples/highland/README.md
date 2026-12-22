# C2.9 山城与小镇实测

2026-12-21 · DeepSeek deepseek-flash · WIR-C2，右手 X 东、Y 北、Z 上，距离单位米。项目菜单可离线打开这两个示例。直接打开文件时选择 WIR/scene.wir.json，保留相邻资源。GLB 是静态派生物。

两次交付运行共 74 次请求，全部 HTTP 200，最终 F 通过，未报告降级警告。每场四轮，含三次成对比较。小镇的 Q 有一次重试。这里仅统计两次交付运行。模型重跑可能产生不同布局和偏好。

| 指标 | 立交山城 | 沿山小镇 |
| --- | ---: | ---: |
| 场地长 × 宽 × 限高（米） | 640 × 480 × 130 | 460 × 360 × 78 |
| 地表高差（米） | 62.105 | 49.221 |
| 基座最低至最高（米） | 0.218 至 59.096 | 0.339 至 42.177 |
| 坡地宅地 / 建筑总数 | 154 / 157 | 121 / 122 |
| 依坡转向的宅地 | 149 | 121 |
| 街坊 / 同层路口 | 64 / 32 | 40 / 24 |
| 最大道路 / 匝道坡度 | 18.71% / 19% | 18.81% / 无匝道 |
| 三角形数 | 1,039,368 | 609,152 |
| 请求次数 | 35 | 39 |

坡地宅地按四角高差超过 0.5 米统计。坡度是演示模型分段测值，不能据此判断行车安全。两场的俯视建筑覆盖率均低于 34% 的规划目标。视觉得分是本次 Q 的判断，不能据两例推断稳定提升。

## 逐轮看图

单图和对比图链接依次是俯视、东南斜视、西南透视。对比图上半为 A，下半为 B，表内列出实际轮次。偏好列显示 Q 选择的轮次。粗体为最终采用轮次。基础损失不含成对偏好的临时修正。[完整选优规则](../../spec/design/14-highland.md)。

### 立交山城

东部蓝塔与沿岸背景楼争夺视线。第 2 轮收窄滨水建筑，降低地标近邻楼高。第 3 轮单轮美感升至 64，但对比仍偏好第 2 轮。第 4 轮获得比较偏好且基础损失最低。地面、横向高架和纵向快速路的分层偏移分别为 0、8、15.5 米，设四条匝道。立交周边仍显拥挤，滨水绿带不够连续。

[工作台全景](立交山城/scene.png) · [近景](立交山城/detail.png) · [街道](立交山城/street.png) · [WIR](立交山城/WIR/scene.wir.json) · [GLB](立交山城/scene.glb) · [调用记录](立交山城/report.json)

| 轮次 | 合理性 | 美感 | 覆盖率 | 基础损失 | 单图 | 对比图 | A / B | 偏好 |
| --- | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| 1 | 68 | 62 | 16.31% | 0.43696 | [俯](立交山城/round-1-plan.png) [斜](立交山城/round-1-perspective.png) [透](立交山城/round-1-reverse.png) | — | — | — |
| 2 | 68 | 62 | 15.33% | 0.4451 | [俯](立交山城/round-2-plan.png) [斜](立交山城/round-2-perspective.png) [透](立交山城/round-2-reverse.png) | [俯](立交山城/compare-2-plan.png) [斜](立交山城/compare-2-perspective.png) [透](立交山城/compare-2-reverse.png) | 1 / 2 | 2 |
| 3 | 68 | 64 | 14.57% | 0.43425 | [俯](立交山城/round-3-plan.png) [斜](立交山城/round-3-perspective.png) [透](立交山城/round-3-reverse.png) | [俯](立交山城/compare-3-plan.png) [斜](立交山城/compare-3-perspective.png) [透](立交山城/compare-3-reverse.png) | 3 / 2 | 2 |
| **4** | 68 | 64 | 15.75% | 0.4273 | [俯](立交山城/round-4-plan.png) [斜](立交山城/round-4-perspective.png) [透](立交山城/round-4-reverse.png) | [俯](立交山城/compare-4-plan.png) [斜](立交山城/compare-4-perspective.png) [透](立交山城/compare-4-reverse.png) | 2 / 4 | 4 |

### 沿山小镇

按需求保留四座平桥，不设高架。第 2 轮将北部片区的楼高和宽深倍率分别调至 0.72 和 0.86，减轻了住宅对山脊的遮挡。此后两轮均未胜过第 2 轮。改线中曾遇到谷线提案多次无效，沿用已有方案。钟楼仍有局部遮挡，部分桥头路口夹角较小。

[工作台全景](沿山小镇/scene.png) · [近景](沿山小镇/detail.png) · [街道](沿山小镇/street.png) · [WIR](沿山小镇/WIR/scene.wir.json) · [GLB](沿山小镇/scene.glb) · [调用记录](沿山小镇/report.json)

| 轮次 | 合理性 | 美感 | 覆盖率 | 基础损失 | 单图 | 对比图 | A / B | 偏好 |
| --- | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| 1 | 66 | 62 | 17.47% | 0.43863 | [俯](沿山小镇/round-1-plan.png) [斜](沿山小镇/round-1-perspective.png) [透](沿山小镇/round-1-reverse.png) | — | — | — |
| **2** | 68 | 64 | 15.20% | 0.43112 | [俯](沿山小镇/round-2-plan.png) [斜](沿山小镇/round-2-perspective.png) [透](沿山小镇/round-2-reverse.png) | [俯](沿山小镇/compare-2-plan.png) [斜](沿山小镇/compare-2-perspective.png) [透](沿山小镇/compare-2-reverse.png) | 2 / 1 | 2 |
| 3 | 66 | 62 | 15.24% | 0.44666 | [俯](沿山小镇/round-3-plan.png) [斜](沿山小镇/round-3-perspective.png) [透](沿山小镇/round-3-reverse.png) | [俯](沿山小镇/compare-3-plan.png) [斜](沿山小镇/compare-3-perspective.png) [透](沿山小镇/compare-3-reverse.png) | 3 / 2 | 2 |
| 4 | 66 | 62 | 15.64% | 0.44738 | [俯](沿山小镇/round-4-plan.png) [斜](沿山小镇/round-4-perspective.png) [透](沿山小镇/round-4-reverse.png) | [俯](沿山小镇/compare-4-plan.png) [斜](沿山小镇/compare-4-perspective.png) [透](沿山小镇/compare-4-reverse.png) | 4 / 2 | 2 |
