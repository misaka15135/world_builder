# 建筑外观与入口设计 · r006

FacadeTrials-1、FacadeScreen-1、FacadeViews-1。兼容 Frontage-1、Architecture-1、Components-1。源为 WIR-C2 及其资产，平台导出由适配器派生。建筑局部右手 ENU，米，南立面朝 −Y。视角和水平视场角用度。试验图片和日志只作证据。

## 适用边界与生产调用

`wb.architecture.design.build` 在新建室内建筑的首层委派 `wb.frontage.design`。沿用现有资格检查，包括模型支持 `frontage_design`、有门窗且至少三开间、未保留外壳、非遮蔽建筑、任务额度足够。旧的沿街模式、材质和陈列仍按 Frontage-1 处理。E 在 `delegate` 回执可另填 `"trial":"screen"`。未请求时不增加模型调用；plain 仍返回空字典，由原流程决定是否委派 Arrival。陈列窗及独立 fitout 不开放此工具。

**本轮仅能细分南面首层现有空窗开间。** 横板接两侧边柱，竖翼从窗台接至窗头或原雨篷。保留门洞、门槛、窗洞外缘、屋顶、用途、体量、外包边界和原有室内。不能移动入口、生成门廊、重排房间或模拟日照。选择窗号、结构问题、方案、视点和取舍的责任在 E。

调用链为 `frontage.design → facade_trials.study → composition.flow.propose → Scheduler.ask(E, propose) → model.request`。首次委派的 E 子任务保持活动，试建后才 `deliver`。试建及恢复均经 `components.restore → Construction.make → frontage.bay → facade_screen.mount`。最终 `architecture.realize → frontage.measure` 复核实物，`components.attach` 绑定 Mesh-1 路径。无需改共享文件。直接请求成本为试建提案一次、复决一次、返工后再决至多一次，另计既有纠错重试。

## 数据与复决

1. E 读取用途原文、确认的建筑、壳体、层高和实际窗台、窗头、宽度、中心。可用 `keep` 说明放弃。否则交连续原话 `quote`、额外假设 `assumption`、问题 `problem`、焦点窗整数 `focus`、斜看角 `angleDeg` 及 A、B 各自的 `reason` 和 `groups`。从南偏东为正、偏西为负，绝对值 20–60°。
2. 每案独立从同一原稿构造。只许增加选中窗下的翼片。两案实建路径必须在选窗、轴向或分格数上有别。拒绝只换色、微调尺寸、重复窗号、越界、穿插、遮原射线或支承脱离。原稿从不就地修改。
3. `facade_views.observe` 用固定的街面、斜看、门前三机位投影各稿。E 收到像素计量，不直接收图。它自选引用视点，按稿序返回焦点窗 `clearPx` 和取舍原因。可选 `base`、A、B，或以 `revise`、`from` 和完整 `groups` 请求一次返工。返工须产生新几何。复测 R 后可选任一已观察稿，包括原稿。程序不排序或择优。无效回执按共用机制纠正，耗尽后沿用原稿，取消、鉴权及授权错误向上传递。最终 Blender 与独立验收仍可否决。
4. 仅采纳的新构件写入 `geometry.architecture.streetFront.screen`。以下为字段示例，无默认造型。

```json
{
  "version": "FacadeScreen-1",
  "groups": [
    {"windows": [1], "axis": "vertical", "at": [0.16, 0.84], "thickM": 0.08, "outM": 0.14}
  ]
}
```

窗号从西向东跳过门，从 1 开始。每窗至多一组。竖翼 `vertical` 的中心按净宽从西到东取比例，横板 `horizontal` 按净高自下而上取比例。每组 1–6 个递增中心，范围 0.04–0.96，净距至少 0.025 m。厚度 0.035–0.14 m，向内延伸 0.16 m，向外出挑 0.06–0.25 m，有窗篷时最多 0.19 m。材质沿用现有 accent。叶件路径如 `structure/facade/south/level1/window1/fin1` 或 `louver1`。支持原有单件覆盖，复测从覆盖后的真实中心与尺寸读取。配方增量不修改其他字段。

## 观察与验收

- 事件 `facade_trial` 记录任务、源配方摘要和阶段。查 `request / proposal / observed / revision / decision`，另区分 `keep / unavailable / rejected`。观察含机位、图像摘要、壳体摘要、实物路径、中心与尺寸。接入 `run.capture` 时留图 `facade-<任务>-<稿>-<视点>.png`。旧流程未请求试建时只有原有 `frontage_design`。用最终 `geometry_check.streetFront.screen.cellsHash` 对比选择稿 `retained.cellsHash`，并核实最终 WIR 及资产。过期观察须重新试建。
- 预览按壳体、屋顶构件的轴对齐包围盒光栅化，480×288。**省略楼板、家具、室内、场地、倒角及精确屋面轮廓。** 蓝色透空区可能是背景。独立 ID 平面置于墙内缘后 0.001 m，`clearPx` 统计洞口平面可见像素，`screenPx` 只计新增翼片。零值可能在画外。门框像素、原窗框像素和门洞可见面积各有不同含义，均不能证明人能辨认入口、动线可达或采光达标。
- 真机须核查最终组合网格的地面连续、通行、入口可辨性和遮挡，原基准机位不变。代理未触发、未采纳、采纳后被否决、最终保留分列。模拟 E 和旧 WIR 隔离复建仅验证工具链，相关数值见 `MAS_TRACK_facade.md`。

## r007 后置接口申请 · 待集成

请求仅由集成在 `wb/architecture.py` 的 `design.build` 内、最终 `components.attach` 之后且父 E 任务仍活动时调用。限定初建、未保留外观、非编辑、具备 Frontage-1 的首层室内建筑，沿用模型能力开关。传入实建完成信号，不能以壳体预览替代。建议的最小调用如下。

```python
from . import facade_review

facade_review.review(run, propose, task, text, (c, asset, slots), complete=True)
```

默认 `complete=False`。返回只读回执并写事件，不修改 WIR、不选择赢家，后续操作由责任 E 与集成处理。

### FacadeReview-1

后置检查由尚未交付的建筑 E 承担，不复用已经关闭的立面子任务。预期链路为 `architecture.design.build → facade_review.review → composition.flow.propose → Scheduler.ask(E, propose) → model.request`。由 E 自主选择一次探查，再看实测给建议，最多两次正常模型请求，另计共用纠错。此链的共享调用行未在板块内写入。

1. 室内完工前，FacadeViews-1 标记 `interiorStatus=pending`。后置检查需显式传 `complete=True`，并核对资产摘要、网格构件绑定、材质槽、首层分室和可选实物。缺失或过期返回 `pending`。无 Frontage-1 的保留壳体及其他立面线路返回 `unavailable`。两者都不能承诺可见性。
2. E 从首层实建组 `groups` 选 `target` 完整路径，从 `openings` 选 `opening`（如 `door1` 或 `window2`），自行指定观察目的 `intent=show|shield`、`angleDeg`、`widthM` 和 `reason`。明确展示或隐私需求填用户原话 `quote`，代理假设留空引文并在理由说明。无适用目标可交 `omit`，事件为 `omitted`。
3. 调用 FacadeVisibility-1 获得原稿与提案证据。E 自选一个视角，按 `order` 引用 `throughPx` 与 `elsewherePx` 两组原始数值，说明观察与局限。返回 `advice=retain|revisit|uncertain`。引文、目标、机位或读数不符按原协议纠错，耗尽时记录 `rejected`，未选定目标返回 `pending`，已有观测但未取得有效建议返回 `unreviewed`。鉴权和取消等不可恢复错误向上交付。
4. `facade_review` 事件保留任务、`assetHash`、`cellsHash`、`selected`、`observed` 和 `advisory`。检查结果仅作建议。重新生成、重排、局改、换源或其他板块修改后需复测，不能套用旧回执。独立验收权留给 F。

### FacadeVisibility-1

使用当前建筑 Mesh-1 的不透明三角形、实际构件路径和 ID 深度缓冲，局部 ENU 米，水平视场角用度。三个视角继承正街、斜看、门前，斜看朝向由 E 指定，分辨率 480×288。每组对照保持目标、机位、光照、其他三角形不变。原稿 `base` 从同一完工网格仅隐藏 `screenPaths`，提案 `proposal` 保留全部构件。这样隔离窗翼本身的影响，不推断室内在早期设计时会如何变化。无新增窗翼仅返回 `baselineOnly`，不生成重复的对照图。当前不支持任意两栋不同建筑或两份不同室内之间的比较。

| 观测 | 可复查含义 |
|---|---|
| `projectedPx / alignedPx` | 目标单独投影，以及其中落入选定开口投影的像素。开口平面取实体边柱内侧、窗台或门槛、洞口上缘的实测界限。 |
| `throughPx / elsewherePx` | 实际无遮挡且穿过所选开口的目标像素，以及同机位其余可见目标像素。掩膜青色和橙色分别对应两项，黑色为非目标。 |
| `throughParts / elsewhereParts` | 上述两区可见最多的五个目标叶件及像素数。与各区总数分列，见到桌脚不能证明台面活动可辨。 |
| `blockers / lostThroughPx` | 目标与开口投影重合区内前三个遮挡者及像素数、同目标从原稿到提案减少的开口内可见像素。原本就被挡住的部分不算新增损失。 |
| `entry` | 独立检查门槛与楼板接合及 Access-1 门前至首层首个网格点的静态扫掠。宽 0.60、0.75 或 0.90 m，高 1.80 m，步长 0.10 m。结果 `clear|blocked|unverified`，未验证街道、台阶、完整路线或无障碍合规。 |

有 `run.capture` 时保存 `facade-review-<任务>-<资产前八位>-<稿>-<视角>.png` 及带 `-target` 后缀的掩膜，事件保留两种图像的摘要。E 接收实测数据，不直接看图。仅覆盖建筑自身，未计场地、行人、反射或透明材质。零像素可能源于视野、原有遮挡或不穿过该洞口。不可据此自动认定隐私、可达性或用途辨识达标。

## r008 · FacadeDecision-1 与既有开间复核

沿用 WIR-C2、Mesh-1 和建筑局部 ENU 米，视角用度。新增字段只进入调用上下文和事件。初始 `frontage.design` 仍返回 Frontage-1 字典。真实请求由 `architecture.design.build → frontage.design → composition.flow.propose → Scheduler.ask(E, delegate)` 发出。仅在新建、有室内需求且非基础稿或设备稿、符合上文首层委派条件时发生。未收到委派与已委派但未提出试验应分开统计。

### 初案与保留依据

初案 E 收到用户文本、本栋规划、壳体、开间宽、层高、色表和可陈列类别。此时没有室内网格、照片或透视测量。可在原回执同层加入 `trial` 和 `trialReason`。理由说明约束、假设和未证实项，限 240 字。每次 `frontage_design.decision` 记录 `owner / parent / task / frontageHash`、依据层级、试建资格、请求、理由与状态。资格仅指初案模式和陈列兼容性，不能代表实际授权或实测通过。

| E 回执 | 状态 | 处理 |
|---|---|---|
| 旧五字段，未提试验 | `unmentioned` | 不补理由，不推测主动拒绝 |
| `keep` 和理由 | `kept` | 明确不试建、不另申请复核，保留本次初案 |
| `verify` 和理由 | `pending` | 保留现有结构，申请在实物绑定后自主核对。允许已有陈列 |
| `screen` | `requested` | 仅允许非 plain 且无陈列，原先无理由的请求仍兼容。后续看 `facade_trial` 记录是否放弃、试建、拒稿或采用 |
| plain 或有陈列要求试建 | `outOfScope` | 保留有效基础稿，不改变用途或取消陈列。r011 起 plain 可另行申请只读验证 |
| 未知请求，或 keep、verify 无有效理由 | `invalid` | 保留有效基础稿，不当作主动拒绝，不多调模型 |

### 最小接线申请

集成在 `architecture.design.build` 每次尝试使用独立局部变量。可在既有 `frontage.design(..., on_decision=receipts.append)` 接收普通数据副本。不要在不同重试或不同楼栋间复用。保留旧签名时首轮决策仍进事件，后置申请不会自行执行。建议仅对申请后置验证或试建的稿件，在 `components.attach` 后、责任建筑 E 交付前接入。示意如下，授权、完工判断及额度由集成提供。

```python
if receipts and receipts[-1]["status"] in ("pending", "requested"):
    note = facade_review.review(
        run, propose, task, text, (c, asset, slots),
        complete=interior_complete, owner=owner or item["id"],
        authorized=review_allowed, decision=receipts[-1],
        allow_layout=layout_allowed,
    )
```

未授权、已交付或责任域不匹配返回 `outOfScope`。缺少完工声明、初案摘要与实物立面不一致或网格不完整时返回 `pending`。已完工的既有立面也可沿用 r007 独立入口，不传 `decision`，多对象任务须显式给出 owner。此时 E 看首层实体组、用途、尺寸和洞口，能以 `{"keep":"理由"}` 主动保留，标注 `basis=boundInventory`。缺少合适目标选 `omit`。两者均无透视结论。也可以直接选具体目标与洞口，按 r007 自主观察。无窗翼时仅测现状。

### 其他洞口与回交

沿用三视角同一目标，不增加镜头。实际可见且未穿过指定门窗的像素中，能唯一归到另一个洞口实测平面的部分列在 `otherOpenings`，每项含 `visiblePx` 与最多五个可见叶件。多重归属、视线未穿过其他实测开口或边缘误差计入 `unassignedPx`。两项总和等于 `elsewherePx`。对照 `alignedPx` 与 `blockers` 检查偏离视线或受阻的区别。门前仍在室外，不能代替进门后视角。

E 可在 `advice=revisit` 时附加 `refer`，填写另一洞口的 `opening`、该视角最终稿实际正整数 `visiblePx` 和 `question`。错抄、引用原稿或仅有未归因像素不能交接。不自动提出或派发问题。只有 E 明确提出、来源仍一致且集成传入 `allow_layout=True`，才经 `propose → Scheduler.ask(D, propose)` 增加一次只读复核，另计纠错。D 收到原话、同目标实测、源摘要和 E 的疑问，返回 `action=recheck|retain|uncertain` 和理由。事件 `layout.stage` 区分 `answered / outOfScope / pending / unreviewed`。未触发无此字段。角色不获得写权，不能据建议移动开口、重排房间或验收。物件细节辨认仍需独立内容或视觉证据，当前仅支持向布局 D 回交使用区视线问题。

## r009 · 目标叶件与洞口遮挡引证

沿用 FacadeReview-1 的 E 复核回执与 D 只读回交。E 可附 `citations`，在不同视角或稿件引用各自证据。每条填 `view / case / source / path / px`。例如正街原稿引用另一洞口的某个叶件可交 `{"view":"street","case":"base","source":"window2","path":"level1/room1/reception1/top1","px":66}`。路径由本次报告给出，数值为该叶件的像素数。不得用整组总数或其他稿件的读数替换。

| source | 核对位置和范围 |
|---|---|
| `throughParts` | 所选洞口可见的目标叶件，报告最多五项 |
| 另一洞口的键 | 对应该帧 `otherOpenings[键].parts`，报告最多五项 |
| `blockers` | 同帧与指定洞口重合的目标投影内，实际挡在前方的构件或组，报告最多三项。计数覆盖该目标组，不能直接推断某个叶件被遮挡的数量 |

如提供引证，数组须非空。逐项核对稿件、视角、来源、完整路径和正整数像素。错引按既有机制纠错，耗尽时保留观测，未验证的回执不送 D。可以省略整个字段，原有调用、选择和授权不变。校验仅覆盖结构化引证，不验证文本推论。

**责任与对照**。无翼稿只呈现现状。原框、门侧壁和室内装饰可共同遮挡。初案遮阳项会改变门窗上沿的实物层次，可能联动上窗格和开口可见范围，不单独控制门侧壁。窗翼只在已有窗洞细分，不能移除原框或将偏离门洞的目标移入视线。正街与门前已对齐的目标仍可能在斜看中从另一扇窗出现。使用区位置需布局 D 结合室内视角和路线复核，内容细节仍需实物观察，均由责任方自行判断。隔离复测只在诊断副本中改变一个输入条件。对照需核实同一目标路径、机位、其余实体、材质与门前抽样，明确记录联动变化。任何诊断位移均不作为正式稿的修改授权。

## r010 · 同一目标的出画、遮挡及交接边界

沿用 FacadeVisibility-1、FacadeReview-1、Projection-1，单位为建筑局部 ENU 米，水平视场用度。E 和获准询问的 D 共享 `evidence.views[视角]`。原三视、稿序和原图不变。旧记录中画内投影、整组外包框及图像摘要无法确定具体叶件有没有被裁掉。新增可选 `framing`，按遮挡前同一目标的不透明三角形顶点核对透视取景范围，正街、斜看、门前各测一次，原稿与仅增加窗翼的提案共用。近裁面 0.17 m，水平和垂直视界依原 480×288 机位。缺字段按出画未核处理。

| 字段 | 可核实含义 |
|---|---|
| `total` | 目标实物组的叶件总数。下列清单使用完整路径，未列出的叶件各顶点都在取景范围内 |
| `partial` | 同一叶件既有范围内的顶点，也有范围外的顶点 |
| `outside` | 叶件全部顶点都越过同一个裁剪面，可确认整件不在取景范围 |
| `uncertain` | 无顶点在范围内，亦无单个裁剪面排除整个叶件。横跨画面的三角形仍可成像 |

列表仅说明取景范围。归因时对照 `target.path / centerM / boundsM`、`openings`、`camerasMdeg` 与所选目标意图。单稿可以量出相对位置，不能证明曾经侧移或必须改位。先看取景，再看画内 `projectedPx` 和选定洞口重叠 `alignedPx`，最后核查首个可见遮挡者 `blockers`、实见目标叶及其他门窗。出画、偏离洞口和遮挡可以并存。三者均不构成自动移物依据。已有 `refer` 仍须由 E 提出，D 可回 `uncertain`。字段校验不能保证模型的文字推断正确。

### 与 ArtReview-4 的提问去重建议

核对 `dcf1caf`。美术 `art_review.referral` 的 `kind=entryConflict` 表示 C 记录了问题，随后保留原稿。外观 `facade_review.advisory` 的 `layout.stage=answered` 才表示已取得 D 回答。两者均不授权写入。建议集成在实际转交前检查以下条件，本板块未添加分发或去重流程。

1. 先核对同一次运行、同一建筑实例和同一份可追溯源资产。外观 `source.owner` 是建筑标识，美术 `owner` 是接收角色。只有面向 layout 且绑定到同一实例的提问可放在一起核对。共享资产的多个实例不能只按 `assetHash` 合并。外观 `cellsHash` 取构件数据，美术取路径和构件数据，两值不能跨线比较。各线按本线规则核验版本、布局与授权，过期须重测。
2. 同一 `assetHash`、完整 `selection.target` 与美术 `path` 相同，且用户动作、问题、目标洞口、保护条件与复测要求一致，才考虑复用已答问题。不能只按房间名称、物件序号或问题文字去重。若 D 已答且未增加证据，引用原答并保留两条记录。无授权、待测、未获回执不算已有答案。
3. 保留 E 的原三视、主体及邻窗叶件和阻挡件，也保留 C 的原入口、同室站位、使用面、首要件及保留条件。外观门前 `entrance` 与美术 `threshold / passage` 机位不同。入口内外、整组与活动叶件或动作目标不同，须保留各自问题及证据。若需一并询问同一责任方，应明确列出新增证据，不能据外观结论关闭活动问题。

## r011 · 保留构造时自选入口补看

FacadeSurface-1 为 FacadeReview-1 的可选补充。来源为当前 WIR-C2 配方及绑定 Mesh-1。建筑局部 ENU 米，水平视场用度。只读测量，不更换评分镜头，不改变原三视的分母与结果。

### 入口和失败回执

1. 初案 E 以 `trial=verify` 和 `trialReason` 请求完工后核实视线。允许普通街面保留空 Frontage-1 配方，由已有流程决定是否另建 Arrival-1。没有强制生成入口、试建窗翼或修改立面的要求。明确选择 `keep` 时沿用原逻辑，只记录案头取舍，不据此主张已观察。旧回执未提申请时不追加模型调用。
2. 复用既有 `frontage.design(on_decision=…) → components.attach → facade_review.review`。收到申请后核对任务、授权、完工状态、配方、当前资产与绑定。没有可绑定的独立 Frontage-1 或 Arrival-1 入口标 `unavailable`。缺少完工证明或有效目标标 `pending`。权限不符标 `outOfScope`。普通街面仍不允许 `screen`。Arrival-1 原生竖片始终保留，不能将原生构造充当试验稿。
3. 责任 E 按原选择接口指定首层组、洞口、视角、意图与依据。可交 `keep` 主动保留或 `omit` 说明缺失。新增 `groups[完整组路径].leaves` 是该实物组已绑定叶件的相对路径。用完整组路径区分 `level1/entry` 与编号房间，不能用同名或同序号替换。需要补看时在原选择上附 `"supplement":{"leaf":"top1","turn":"west"}`，并在原有 `reason` 中说明依据。叶件由 E 自选，方向为 `none / west / east`。不同对象需分别验证，不能凭一张台面的结果声称整组活动成立。

### 量测与复决

- `evidence.supplement` 记录完整叶件路径、完工稿 `case`、顺序、相机、图像摘要和读数。只使用 Sight-1 原入口机位，420×252。固定门外 `threshold` 和进门正视 `passage`，如指定转头再追加这一侧。三张原外部视图仍为 480×288。若含窗翼只在最终实物上补看，不能据此比较翼片效果。
- `projectedPx` 指叶件单独画内投影，`leafPx` 是整件实见像素，`upperPx` 仅计该叶件最高水平三角面从上方可见的像素。顶点 Z 与该叶件最大 Z 相差小于 0.000001 m，未找到该面返回 null。叶件侧面、桌腿或上方物品不计入水平面。在复杂、弯曲或多层构件中最高水平面可能并非实际操作面，必须结合所选路径核实。仅作不透明几何证据，无法证明用途或物件可辨。沿用 `framing` 裁剪检查，`blockers` 最多列三个首层可见遮挡件或组。
- 如申请补看，原 E 复核回执须另填 `supplementPx`，按顺序逐张引用 `[leafPx, upperPx]`。保留原三视的数值核对。错引、漏引、跨组或拿侧看替代进门正视按既有机制拒收。纠错耗尽后记录 `rejected`，已有观测则为 `unreviewed`，不派发无效问题。合法的保持、待核或回交意见仍由 E 决定并说明理由。
- 向布局 D 提问沿用 r008 的同目标邻窗实证、来源校验和 `allow_layout` 授权。补看只增加证据，不自动派工或提供移动许可。冻结 `597d3ba` 的共享调用传 `allow_layout=False`，有问题时只能记录未授权，不能宣称 D 已核实。如需转交，集成按当前责任域和额度提供布尔授权，不新增入口或调用层级。

## r012 · 原入口观察的责任交回

沿用 FacadeReview-1 和 FacadeSurface-1。原有邻窗 `refer` 不能表达没有邻窗证据的入口问题。现在 E 在原复核回执 `advice=revisit` 时可选择下列入口提问格式，也可以沿用原邻窗格式或不提问。两种格式互斥。复用原模型调用、当前建筑 E 的责任域和 D 的授权，不增加新的委派层。

```json
{
  "owner": "layout",
  "entry": "passage",
  "blocker": "",
  "blockedPx": 0,
  "question": "原进门站位和朝向能否证明所选使用面可见？",
  "preserve": "保留门洞、用途和通路",
  "test": "同一目标在原门外、进门正视和补看位置分别复核"
}
```

以上为 `refer` 对象示例。只接受完工稿 `supplement` 中的 `threshold` 或 `passage`。完整实物路径、相机、分辨率、图像摘要、观察值和补看都继续保留。原话连续引文与 E 的推断分开记录。引文仅证明文字出处，不能把门外、侧看或任意进门坐标自动设为用户硬约束。

| E 指定 owner | 同视角必要证据 | 接收与限制 |
|---|---|---|
| `facade` | `blocker` 属于当前南侧首层外壳，`blockedPx` 为所选叶件投影内该挡件或组的实测正整数 | 当前建筑 E 核对原门窗或入口构造。门体组级遮挡不能直接归因到某根门柱 |
| `interior` | 同样核对实测路径与像素，路径须属于已绑定首层室内实物或公共入口陈设与导向 | 当前建筑 E 追溯内陈或入口导向的设计来源。物件缺失不能作为遮挡转交 |
| `layout` | 同一使用面叶件在 `framing.outside` 中，且 `projectedPx=0`。挡件留空，遮挡量为 0 | 已授权时通过原只读接口请 D 复核站位和视向。局部裁剪、零可见量或取景未定不构成此证据 |

### 交接和去重

- `returnTo` 指仍持有该建筑作用域的活动 E 任务，`owner` 表示复核方向。校验来源、当前实物与任务权限后，原 `facade_review.advisory` 及函数返回中附带 `handoff`。记录 `run_id / instance / building`、项目基线、资产、构件摘要、房间、组、叶件、保护和复验条件。源稿或权限改变时停止沿用。已交付子任务不复活。`entryReserved` 指目标房间含 entrySlots，值为 false 也不证明可移动。`reviewOnly=true` 不授予任何写权限。`pending` 表示建筑责任方仍须核实。D 的 `layout.stage=answered` 只记录已提供意见。
- 同一串行运行内，已登记的相同 `issueId` 标 `linked`，不再次请求 D。跨美术关联用可选 `related`，由集成传入本次已核实的 `art_review.referral` 中一个 `entryConflict` 候选，附原运行的 `run_id`、建筑任务 `instance` 和 `building`。不要为过期事件补写当前标识。核对相同运行、实例、基线、任务、资产、按美术口径重算的带路径构件和设计摘要、完整组、唯一使用面、原入口、机位与图像、责任方、引文、问题、保护条件和复验要求。完全一致则标 `linkedTo=art_review`，只引用原问题并保留本次新增观察。
- 缺件 `unbound`、异稿、异室、不同使用面或不同问题不可互相结案。未提供候选时不推断美术已问过。关联是精确匹配，不对改写后的同义问题、并行调用或跨运行提供去重保证。若有歧义请集成在串行交付前核对原问题，保留各自的未证项。
- 最小接线为在现有 `facade_review.review(..., related=候选或None)` 处接住返回值，在建筑 E 交付前按 `handoff.returnTo`、`building`、`instance` 和最新实物核对。只把 pending 的问题交活跃建筑责任方一次，保留原案及 D 已答意见。linked 不再次派问，也不表示原问题已解决。是否接收、反提、拒绝或修改由实际责任方按授权决定，任何修改重新走原约束、原观察点及独立 F 核验。未经共享入口接收，事件仅为待处理问题。

## r013 · FacadeReview-1 的一次说明修订

**适用范围**。已取得完工实物，且有权负责该建筑的 E 自主选择目标和开口后，沿用 `facade_review.review`、`observed` 事件和原版返回结构。WIR-C2 与绑定 Mesh-1 为源。建筑局部 ENU 米，水平视场角为度，投影以像素计。只改读数后的答复校验，不改变选案、量测和施工。入口只读权限、独立 F 核验和用户条件全部沿用。

1. 现有选目标调用仍用 `propose`。读数阶段由同一 E 任务的 `run.ask("E", "propose", …, retry=False)` 取得一次意见，首问明示 finding 去首尾空白后限 1 至 240 字。有效意见直接保留，包括重审和不确定。其他角色的否决不会触发追问。测量错误、非法字段、无效交接和空说明均不要求模型重判。
2. **只有 finding 超长**且其他字段全部通过原校验，才在现有修复额度内向同一 E 追加一次说明请求。上下文含原观测、完整 `original` 和两个摘要。服务端以 `reviewHash` 绑定运行基线、确认修改、任务实例和作用域、原稿及初案、目标、原话、开口、镜头、各稿投影、图像与交接权限。以 `originalHash` 记录包含原说明的完整回执。修订前后复核同稿、网格、构件及权限，运行内按同一 reviewHash 至多请求一次。模型无须抄写摘要。
3. E 仅交 `{"finding":"保留原结论、观察依据及局限的精简说明"}` 或 `{"decline":"无法保留原意的原因"}`。服务端只用新说明替换旧说明，保留原 advice、view、throughPx、elsewherePx、supplementPx、citations 与 refer，整体再校验。完整重交、原说明重交、变更其他字段、空白、仍超限、失效或拒绝均终止为 `unreviewed`，无 D 派问。禁止自动截断、换镜头或重选方案。鉴权与取消仍按原调度规则上抛。
4. `facade_review` 的 `rejected` 留原始无效回执及理由。一次修订依次记 `finding_requested` 和 `finding_revised`、`finding_declined` 或 `rejected` 之一。只有合规答复进入原 `advisory` 分支。初答直接有效时沿用提案断点和复验，超长原答与追加说明均不单独复用。修订次数限制仅在同次运行内生效。结构化字段锁定不保证自然语言语义完全等价，审阅时可按两个摘要对照全文。说明不赋予实物验收或修改权限。

**实物边界**。应先核对所选室内组与柜台、窗体自身陈列是否同一路径。组的 throughPx 不代表组内特定叶件，blockers 也只说明对应洞口重叠区。诊断时可用原姿态比较单叶投影、组内最近叶和完整网格首个命中，图像摘要须与原稿一致。叶件单独投影为零时不能推断遮挡。组内已遮住的细节不能仅归因于窗体。该诊断为本线离线核查，未增加自动构图或识别验收。

## r014 · E 对承载面候选的独立补查

### 入口和选择

沿用 `facade_review.review` 与 FacadeReview-1。完工期 E 从原始需求、首层实物和洞口中选择观察组。收到原 `observed` 后可沿用原版意见格式。若发现临街可见组与用户所指承载面可能不同，E 可在给结论前单独提出一次补查。以下为模拟请求。

```json
{
  "inspect": {
    "quote": "台面上有一件样品",
    "group": "level1/room2/table1",
    "leaf": "top1",
    "turn": "none",
    "reason": "先前看的陈列架和这张台面分属两组，需核对台面方向和遮挡"
  }
}
```

- `candidates` 复用首轮已核对的首层实物组。仅接受原话中的非空连续引文、该组内现有相对叶路径、说明及 none / east / west。可选不同组或同组中的另一叶，不能重交已补看的同一叶，也不能用房间、同名邻件或外壳装饰代替。原话与路径之间的关系由 E 提出，记为 `hypothesis`，不自动认定。
- `support_requested` 之后在原完工 Mesh-1 上执行一次 `facade_surface.inspect`。保留 WIR-C2、资产、原三视和原观察组的全部读数。用同一批三角形分别标记候选组、目标叶和最高水平面。外壳逐件、候选组内逐件，其余物件允许组级遮挡归因。三视渲染摘要与原 order 末稿逐张比对。原稿、任务、权限、网格或画面失效时不给新结论。无效请求留回执，实测失败记 pending，重复补查终止。
- `support_observed` 给出 FacadeSurface-1 的 `evidence.support`。原三视为 street、oblique、entrance，沿用 480 px 与原角度。门外 threshold 和进门正视 passage 沿用 Sight-1 的 420 px，可自选一个侧向。逐视角记录建筑局部 ENU 米、水平视场角度、图像摘要、分辨率、裁剪状态及主要遮挡。按 `support.order` 读取，不能用逐键排序代替。不同分辨率和不同机位的像素不直接相减。
- `groupPx` 是候选整组画内可见量。最终回执另交 `supportPx`，逐视角严格引用 `[leafPx, upperPx, throughLeafPx]`，分别为候选叶全画面可见量、其中最高水平面可见量、候选叶与原洞口投影重合的可见量。后两项可能相交，不可求和。无水平面时第二项为 null，入口补看不作原洞口归属，第三项为 null。原 `throughPx / elsewherePx / supplementPx` 仍独立核验。超长说明仍仅可修订一次，不能改引文、结论、证据或提问。

### 保留未知与转交

E 可直接保留未证项。若用户指向的承载关系或内容需要核实，E 也可在 `revisit` 中使用一个 `refer`，含 `owner="content"`、连续原话 `quote`、具体疑问 `question`、保护要求 `preserve` 与复验条件 `test`。有补查时引文必须相同。仍与邻窗或入口提问互斥，不会要求 D 修改布局。

`handoff.kind="supportQuestion"` 交当前活动建筑 E 核实。原观察组 `observedGroup`、原洞口和读数 `observation` 与候选承载面 `path / surface / evidence` 分列。直接转交而未补查时 `binding="unbound"`，目标与保护位状态留空。已补查仍为假设。相同运行及实例的完全相同问题沿用 issueId 关联，避免重复提交。美术 entryConflict 独立保留，不自动视为已接收或已解决。最小接线沿用 review 的返回值，集成仅对同源、同实例、仍有权限且 pending 的 supportQuestion 将原话和可用证据交建筑 E 复核内容归属，禁止重开已交付任务。

可见量不能确认目标身份、放置关系、可辨性或可达性。只有核清实际目标后，才有依据用同机位、同叶件的改前后数据及旁损提出是否接收的建议。外观不代选赢家，不自动修改，不以邻件收益替代目标，也不覆盖独立 F 否决。
