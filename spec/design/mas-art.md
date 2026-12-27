# ArtReview-8 · 场景美术与整体构图

r014 从 5a431ea 扩展单项物件疑问，沿用 r013 的站位、权限和交接入口。保留 r012 主收益和损失复核以及 r011 选区纠正。保留 Activity-1 和 ArtLayout-1。源为 WIR-C2 建筑配方与网格。建筑局部右手 ENU，长度 m，视场为水平角度 °，屏幕左上为原点，向右、向下为正，像素单位 px。这里只生成局改候选与观察记录，平台派生文件不参与决策。

## 调用边界

入口为 `wb.art_review.inspect(flow, task, text, study, initial, *, protected=(), selection=None, checkpoint=None, audit=None)`。输入是仍在执行的建筑 E 任务、用户原文、首层研究数据与当前 `(Construction, Asset, slots, evidence)`。返回相同结构。未采用时直接返回传入的原稿。保留原有配方字段，工具只提取执行所需参数。调用方串行处理，只有建筑所有者可以发布。

**集成接线**。r008 候选 2dbad0c 的 `wb/architecture.py::design.build` 已传独立 audit，调用后核实写域并调用 `review_signals.art` 一次。保留 `design_review.allowed`、原调用条件和写域复验。layout 实建及 `layout_followup.follow` 后、`floor_review.inspect` 前调用。本轮无需再接线。旧调用者可按以下形式获取交接副本。

```python
art_audit = {}
review_input = art_review.inspect(
    flow, task, text, program["study"], review_input,
    protected=sorted(protected),
    selection=selection if selected else None,
    checkpoint=checkpoint if selected else None,
    audit=art_audit,
)
art_question = art_audit.get("handoff")
```

art_question 与当轮 referral 指同一问题。已有 review_signals.art 的调用方不得再按副本发单。未接线者须核对任务、授权、源稿、原话、路径与责任范围。不得覆盖既有 supportQuestion 或 layoutQuestion。不要把原输出作为下一次调用的输入。未传 audit 时可从同一轮 art_review 的 referral 事件追溯。

1. layout 先定稿。传入 `layout_followup.follow` 最后返回的同一组 `checked`、`selection`、`checkpoint`。额外保护组或完整叶件路径可传 `protected`。保留 `checked` 原稿和下游 `layout_followup.retain_review`、`content_trials.protect`、journey 与最终 F。首层审核失败时不得先把 `review_input` 写回原稿。后续审核如另选方案，以最后保留的构件为准。
2. art 只向首层布局 E 交一次单组选区，不接管布局多案、光材或外观。返回局部采用后仍须检查实际保留情况。与 `components.attach` 前的最终网格、路径与配方核对，绑定后资产摘要可能改变。若后续返工覆盖了移位，记为未保留，不能按 art 的 adopt 统计整题。
3. lighting 在几何稳定后从最终保留稿独立取样，冻结灯光实验的非待验因素。若先前已有光材草稿，几何变化后须重新绑定并复测。art 的 Sight-1 使用不透明三角形与固定着色，不能证明实际照度、透明度、光材或平台输出效果。任一线改了网格、材质、灯光、曝光、后处理、分辨率或相机，旧证据只供追溯。重新取对应原稿和同条件候选，不向 art 重放 E 回执。补看不改变原基准镜头与评分。

## r007 已选布局约束

- 两项新参数均省略时保留旧调用行为。只传 `protected` 只能过滤选区，不能宣称核验过 D 的证明。已有选稿时必须成对传入，缺一项、混用不同构件或网格、未能复测原使用面与活动站位时，在提案前停止。未选择布局的场景不推测选稿。
- ArtLayout-1 绑定 D 选定的组、原使用叶件（有指定时）、原站位与原稿证明。用 `layout_followup.protect` 复验原稿与实建试稿，沿用布局线的邻区、室内连通及已有对象对复测。对每个保护路径展开叶件，核对路径、构件参数和网格包围盒摘要。D 原活动站位使用原宽度再次从入口检查。即使另有可达站位也不能替换。无指定叶件的旧布局只提供组级依据。
- 诊断镜头仍由 C 自选。另以布局原入口、原活动相机及同室门口作为固定对照，实际三角形投影独立于布局预览。目标组或指定使用面在原站位不可见即退回。原先在入口或室门可见、试稿完全消失也退回。原本不在入口画内的对象不强制移入画内。部分可见量变化交 C 在 `layoutReview` 说明整体与局部代价，F 独立复验。工具不按面积排序，不决定位置或赢家。
- E 可选择 `reject` 放弃、`counter` 反提、`request` 请求 layout 或 lighting 复议，均须提供 `reason`。请求还须给 `owner` 与 `question`。受保护对象只进入 `requestOnlyGroups`，即使回传 accept 也不执行。事件 `referral` 只记录问题，集成如需转交，须在当前源稿重新绑定并由责任方独立授权。没有跨板块隐式调用。
- `layout_before`、`layout_after` 保存原稿与实建复验结果。ticket 绑定运行、源稿、布局证明摘要、观察和提案。提案期间证明变化、执行后丢失原站位或整体证据时，丢弃试稿，返回调用方原元组并记录 rollback。原稿本身的证明已过期时，该返回值仅表示未应用美术改动，不能当作已通过 D 的验收。由集成退到最后有效的 checked，重新核验后再提案。后续 layout、lighting 或首层审核发生变更时同样不得复用旧证明。

## r008 实物与诊断机位

调用方参数不变。C 先选体验和具体目标，再读工具结果选机位。旧版将目标和机位合在一次回复中，缺少新字段的历史回复只能回看，不能重放为本轮授权。

1. `goal` 给出原话、假设、目标、承载组 `focus`、所需实物 `subject` 和范围 `scope`。整组位置或轮廓选 group，台上物、器件或细部选 parts。`inventory` 使用实际网格绑定的叶件路径，另存承载组在 threshold 和 passage 的实测。组存在不代表其内容存在。
2. parts 模式由 C 在 `binding` 中指明同一组的 1 至 8 个必要叶件及依据。工具拒绝重复、跨组和不存在的地址，不推断语义。C 若找不到所需承载组或结构，提交 missing、owner、question。将问题记入 `referral`，责任方由 C 选 content 或 handoff，保留原稿，不用移位补缺。集成方须从当前稿重新核实请求。原入口及角色意见不能代替内容实物验证。
3. `probe` 先对每个候选机位做同一批叶件的独立投影，再对画内投影核对完整实物深度。外门和入门的原视图始终记录。除原机位外，`toward:<组路径>` 从同室其他实测可达站位向目标包围盒中心观察，保持原眼高。该组路径只标示眼点来源，投影仍绑定原目标。不给机位排序，不按像素挑选。
4. `cameras` 由 C 比较各机位的独立投影、命中像素、遮挡者和未见叶件后选择两处。C 看到的摘要每处最多列四个遮挡者，日志保留全部。`before` 和 `supplement` 分别保存，不能回写原始观察。若进入试建，`entry_after` 再测同一目标和原入口，先前有效的入口失效即回退。入口原本无证据时，补看不能证明入口硬要求成立。

| 工具结果 | 能证明什么 | 能否计入两处观察 |
|---|---|---|
| missing | C 未能将要求绑定到实物，等待责任方核实 | 否 |
| noProjection | 当前机位下目标没有画内投影，可能出画或被近面裁掉 | 否 |
| occluded | 目标有独立投影，完整场景中全部被遮 | 否 |
| partial | 有投影但缺少至少一件必要叶件 | 否 |
| unlocated | Q 没有命中有效实物 | 否 |
| limitation 为空 | 目标组或所有指定叶件实见，Q 有首读定位 | 每个不同眼点最多一次 |

首读定位和目标可见性分开。图像模式下 `firstOnSubject` 表示 Q 的点是否命中指定实物，首读指向其他物件时只说明主次落差。无图模式只给匿名投影推断。两种模式均用同一目标网格的 `subjectPx` 取证，不能把首读提到的邻物或组总像素算入指定叶件。像素非零不能证明细部可辨、用途或取用可达。

## r009 活动主次与入口冲突

保留 inspect 签名与 group、parts 两条路径。活动问题由 C 在原有 goal 步骤选择 `scope="activity"`。工具不按房间大小、房号、可见面积、同名组或题词选对象。C 依据原话、各室实建组及工序信息说明主次。在两个房间都有相同设备时，仍要辨别使用者在哪里做什么。若用户只指定入口朝向，从入口看见该活动只能列作设计假设。

1. C 在原有字段之外提交 `room`、`action` 和可选的次要组完整路径 `secondary`。主组 `focus` 必须属于该房间。次要组可以跨室，但须是当前稿的另一实物组。工具只记录其可见量，不允许用它替换主组、提供使用面或代替同室站位。
2. 调用既有 `activity.physical` 读取所选室网格。C 根据主组叶件和包围盒，在 binding 的必要叶件 `parts` 中指定 `primary`，另给同组接触面叶件 `surface`。例如在讨论活动中，若原话仅要求桌面可见，可将同一块面板同时指作看的对象与使用面。若点名桌上物则另指实物。工具用 `activity.exact` 检查路径，不能核准行为语义。无合适证据沿用缺件转交。
3. `activity` 事件提供 room、path、corePaths、primaryPaths、surfacePaths 与 surfaceBoxesM，路径和边界在事件的 activity 字段内。probe 复用原诊断器检查所有必要叶件及使用面。同一份观察回执分列 primaryPx、surfacePx 和可选的 secondaryGroupPx，不相加。firstOnSubject 只指核心叶件。主体像素与接触面所属叶件像素不能证明实际可操作。
4. 仍须两处不同有效眼点，并至少一处来自 `useViews`。它只列现有 stationsM 中同室测得的组站位与由这些站位回望目标的机位。外室、入口或大房间对照可补充观察，不能替代这项证据。站位不替代布局 D 的活动路线、原站位和保护范围核验。
5. 在 proposal 步骤，C 可保持原稿、按原协议提交两案，或以 `decision="refer"` 交接入口与活动可见性冲突。需指定 entry 为 threshold 或 passage、useView 为有效同室已观察站位、owner 为 layout、facade 或 handoff，给出 reason、question、preserve 和 test。入口对必要叶件的观察须确实失效。原入口仍有效、跨室错引、未观察所引站位或缺少复测条件时，不生成该转交。记录 `referral.kind=entryConflict` 和 keep，保留原稿，不进入 E、试建或采用。
6. 交接记录带源稿摘要、原话与假设、主次路径、动作和接触面、原入口与原站位参数和图像摘要。entryCarrier 记录承载组，entrySubject 记录必要件与使用面的合并投影及遮挡者。应分开解释，无投影不能归因于门体。集成若转交，责任方先核实源稿，再自主接受、反提或拒绝。回验须复用原入口和两处原观察，不能以改镜头声称获益。
7. 正常活动改案限本室，ticket 包含 Activity-1 绑定。试建后 `activity.refresh` 重新绑定原组和叶件，记录 activity_after。C 和 F 可核对实际边界变化，失去原使用面或有效视角退回。诊断结果不改基准出图逻辑。集成若补充活动对照图，须核对最终保留资产、房间、组和接触面，标注补图来源。没有绑定时不得把通用房间图列为活动视图。

## 代理和工具

真实调用链从上述入口经 `Scheduler.ask` 到已配置的 `ModelClient.request`。候选 2dbad0c 已有选稿、检查点及待办回签接口。本地测试使用模拟模型回执，未联系服务。

- **C / propose** 从实物清单中自行选目标，原话连续引用 `quote`、设计假设 `assumption`、目标 `goal` 分列。可直接保留。菜单含门外、入门、侧望、室门与实测可达的正面站位。诊断图为 420 × 252，原站位眼高 1.76 m，朝组中心高 1.05 m，水平视场 90°。
- **Q / assess** 逐张独立回答第一眼所见、依据和不确定处。无题名、原话、任务简报、语义路径、目标标记或前一稿意见。图像模式用 0 至 1000 整数坐标回查最近可见三角形 ID，记录实际命中和 RGB。无图模式仅给匿名编号、可见像素、矩形、平均 RGB，回执标为 projection，只能作分布推测。调度器仍提供项目版本标识与运行 ID。已确认修改会注入用户上下文，因此跳过。
- **C 补看**。按仍缺的有效眼点数允许 C 一次另选一处或两处，说明补证目的，也可拒绝。补看仍缺两处有效观察则停止。失效机位继续保留且不能支持提案。同一眼点转向不能算两处。取景不同不能算作改进。
- **C 比案**。结合首读与目标落差提出两种构图意图。至少机位或主角实物不同，逐案说明另一视角的代价。由 C 选择一个意图，指出关联的可移动组、希望改变的关系、原机位检验条件和另一视角的否决条件。两案为意图，仅被送审的一案可以试建。
- **E / propose**。交接凭据绑定本次运行、项目基线、任务、资产、带路径构件、设计摘要、目标、原稿观察与提案。E 对照实际组、房间边界和 `movement.ranges` 自定接受、拒绝或反提。后两者保留原稿。接受时需回传同一 ticket、path、reason 和 `deltaM=[east,north]`，各轴至多 3 m，禁止零移。只执行 `access.shift` 授权的组，经过 preflight、构件差分、Blender、`floor_review.check_trial`。禁止越界、损失原可达组和房间、占用原诊断站位。0.60 m 方形抽样不证明人体操作或合规性。
- **Q 复看，C 取舍，F / check 复核**。复用所有原眼点、朝向、视场和着色，含失败视角。记录选区前后矩形、首读路径、选区掩膜内实际变色像素和目标逐件可见量下降的前后值。变化为零、失效视角不能支持采用。原有效视角失去目标或定位、预期主角不可见、缺少原提案机位证据均退回。C 分开回答用户要求、局部损失、构图取舍，明确选原稿或试稿。F 独立接收用户要求、实物与损失，不接收 C 的偏好和 Q 的推断。须有同机位主收益、两份完整的损失复核和明确通过且无问题的裁定才能返回试稿。像素变化不决定赢家，无遮挡不证明用途或内容齐备。

## 回执与验收

事件 `art_review` 带版本、源摘要、任务、单位和阶段。可按分支追踪 goal、inventory、binding、probe、cameras、before、recheck、supplement、proposal、request、receipt、built、entry_after、after、delta、compare、verify。未绑定时可在 goal 或 binding 后记录 referral。终点为 skip、keep、rollback 或 adopt。图像摘要始终记录，接入 `run.capture` 可保存 PNG。源变化、回执过期、不可执行、无改动、观察无效、硬检查失败均不发布试稿。取消、鉴权与授权拒绝向上传递。未知字段不授予新权限。

专项测试为 `tests/test_mas_art_attention.py`、`tests/test_mas_art_options.py`、`tests/test_mas_art_gain.py`、`tests/test_mas_art_activity.py`、`tests/test_mas_art_survey.py`、`tests/test_mas_art_review.py` 和 `tests/test_mas_art_constraints.py`。需要 Blender 的用例走本地隔离实例。约束测试包含近景改善但入口全遮挡、组可见而叶件丢失、原站位被占但有替代点、检查点过期和保护组拒绝等反例。模型偏好与工具否决分别记录。合并候选须用原基准和不同用途新题验证角色是否主动选择、误读后补看、试建或拒绝、是否保留、重开与最终硬约束。无图推测、模拟判断、局改采用、整题通过分别报告。

## r010 发出方接口复核

以 ArtReview-4（dcf1caf）、FacadeReview-1（dd276ea）和 LayoutSpace-1（5e28447）为核对对象。沿用现有接口与写权。以下是集成方解释证据的约定，未增加自动派发、回签或合并判定。

### 对照同一实物

先核项目、建筑对象、当前任务与责任范围，再核原文、房间、完整组路径和使用面叶件。路径在各栋建筑中可能重复。独立运行的同名任务也不能互认。对同一份 WIR 按各方口径重算，保存各自来源。

| 记录 | 核对内容 | 证据边界 |
|---|---|---|
| 美术 referral | base、task、assetHash、cellsHash、designHash、已有的 layoutHash、activity 的路径与边界 | cellsHash 取规范化的 [c.index.paths, c.cells]。designHash 覆盖建筑参数、分区、入口、局改及材质槽。layoutHash 为空表示没有已选布局证明 |
| 外观 advisory | owner、task、assetHash、cellsHash、selection.target、evidence.target.path、洞口、视角、稿件和引证叶件 | cellsHash 仅取 c.cells。按 order 区分 base 与 proposal，挡件总像素不能作为某一叶件的损失。邻窗回交引用所选视角最终稿另一洞口的整组实见数 |
| 布局 inspection | cellsHash、probe.room、kit、surface、fronts.stands 的完整组和使用面、站位、宽度、步长与 ref | cellsHash 仅取 c.cells。ref 为去掉 ref 后的规范化报告摘要前 16 位。离线 classroom.json 的 sourceHash 取 subdivision，非 WIR contentHash。该量测不含资产摘要，不能单独证明同一网格或已采纳某稿 |

r006/w4 的共同使用面是 `level1/room2/workbench1/top1`，原站位 XY 为 [-5.1, -4.02] m。美术草稿 eea1b43f 与外观保存资产 366d77b3 不同。构件表摘要 f9a88294、带路径摘要 9ce8bd74 和分区摘要 3c447730 各按自己的口径复核一致。原转交只供追溯，保存稿的活动证据须另行绑定。此处短摘要只便于阅读，核对使用完整值。

### 两个问题共用一次观察时

- C 的入口与使用面问题、建筑 E 的洞口与布局问题分开保存原问题、来源、责任方和处置。串行使用同一保留稿，可共同引用已复验的房间、组、使用面、站位和同室连通量测。D 可一并查阅，不以一个问题的回签关闭另一个。布局既有边界疑问仍按原任务追溯。
- 只有同一稿、相同的目标叶件集合与归因口径、眼点、朝向、视场、分辨率及渲染条件均一致，才可引用已有图像与对应测量。以原事件关联同一轮的 probe、before 和 supplement，保留原图摘要和无效观察。缺图、无可核来源或不同工具口径只作旁证。不得把先前首读文字塞给新一轮匿名 Q。
- 单列用户指定视点、C 的入口假设和补看。w4 仅要求入口朝南，门外可见属假设。美术 threshold 眼点 Y 为 −8.32 m，外观 entrance 为 −9.64 m，后者仍在室外。外观正街、斜视和门前均不代替入门。new 明确要求进门可见，柜台近景、邻窗台面或路线可达均不能补齐入门的物件辨识。
- 美术的 `entryConflict` 只记录问题并保留原稿。若 owner 为 layout，需由当前获授权的建筑 E 通过集成核对源和责任域后请 D 回复该问题。当前美术接口没有自动回签，未收到回复应标待复核。若指定 facade 或 handoff，分别由当次授权的建筑外观或活动交接责任人复核。无权跨线替答。
- 外观由建筑 E 自行决定是否发出 revisit 和 refer。只有授权 allow_layout、责任任务有效且未委出、源与引证有效，才可由 D 经现有接口回签 recheck、retain 或 uncertain。answered 只代表该问题收到意见。布局跨室边界问题按 coverage 的 returnTo 交建筑任务追溯 owner，已交付的楼层任务不得重启。实际变更需另经执行方授权、原条件复测和 F 独立验收。
- 一方改变源场景、建筑、稿件、网格、分区、选区、使用面或布局证明，立即停止沿用两方依赖旧稿的结论。入口、站位、相机、照明、材质、曝光、目标掩膜或分辨率改变，相应观察不可横比。原话、确认条件、任务归属或授权变化，原处置也失效。先核最新保留稿，再决定是否重问。无同稿接触面则记录 unbound 或退回，不能借用同名台面。旧记录仅供定位原因。

## r011 房间误选与实物缺失

首轮 C 仍可提出跨组、跨视角的全局意图。focus 要求完整实物组路径。若只给出了准确房间 id，且引文、范围、活动所属室等其余条件有效，调用 `Scheduler.ask("C", "propose", REFOCUS, inputs, retry=False)` 一次。房间从当前清单逐项核对，包括实际入口地址。未知路径、虚构原话、跨室目标或已成功绑定后缺少必要实物，不启动地址纠正。

1. `refocus_request` 记录原始意图、原回执、同一房间实有组及其网格绑定叶件。候选来自 `sight.inventory` 与 `components.binding`，不排序、不推荐、不自动取第一项。纠正上下文超过 20000 字节时退回，不截掉某些组再选择。
2. `refocus` 记录 C 决定。C 可保留、提出缺失问题，或给出 focus、原 quote 中的连续子句 excerpt、相对叶件路径 witness、动作依据 basis 和尚未证明的 remaining。工具固定原话、目标、范围、使用者动作与假设。只更换实物组并记录局部检查项。重复房间、跨组叶件、改写目标或换用既定次要组均退回，不重问。
3. `refocused` 保留整体目标与 check。parts 的后续绑定必须包含 witness，activity 还须以它为 primary。group 只核整组关系，不能认定具体内容成立。C 和执行 E 可见整体意图和未证项，F 只额外读取所引子句与对应叶件，不接收 C 的偏好。仍须原有两处有效观察和同稿核验。进入试建依次保留原选区请求、E 回执、实建及复看、F 复核和终点。未采纳保留 keep 或 rollback 原因。
4. `attempt` 取当前运行、任务与源稿、用户原文、保护选区和布局证明的规范化摘要。在既有串行调用内，已发纠正请求或登记 unbound 后，重复调用同一轮同稿记 skip。传输失败、截断、无效答复不重发该纠正。换稿立即停止，不把旧回执用于新稿。本地事件去重不提供跨运行、跨进程或并发调度保证。
5. `referral.kind=unbound` 及可选 `audit["handoff"]` 保存 owner、question、reason、intent、goal、room、path、evidence、attempt 与源摘要。尚未选定实物组时 path 为空，保留已有清单。已选组时本次组路径、实际叶件和承载组入口投影可供复核。content 或 handoff 由 C 指定。状态 pending 只表示待核实，实际接收、返工或拒绝由集成和对应责任方另记，不能以事件代替执行。
6. 投影为空、全遮、缺少同时可见的必要件、首读未定位都是观察局限。只允许原流程对同一实物补看或停止，不能因此改选实物或报告缺件。已建另件、邻台、同类异室实物、命名或用途相似都不能代替原目标。工具能检查同稿路径、子句和指定叶件一致，活动语义仍须角色根据实物核实。

## r012 同机位主收益与次要活动

`art_review.inspect` 签名、返回值、可选 audit、角色和调用次数上限不变。沿用原入口、原站位、两处有效观察、布局保护和使用面绑定。C 在已有 proposal 中自定两种意图，选一案，再指定拟核实的主收益。该字段随原提案进入 ticket。E 仍可自行拒绝、反提或试移一次。复核失败直接返回传入稿，不再向布局或外观发出问题。

### 试建前的声明与试建后的测量

例如 C 在原提案中增加 `"gain":{"kind":"unblock","path":"level1/room1/unit1/label1","blocker":"level1/room1/unit2"}`。机位和主角沿用 `options[pick-1]`。活动只认已绑定的首要叶件，细部只认指定必要叶件，整组可选择 focusLeaves 中的实物。工具核实声明的关系，不为 C 选择目标、站位、位移或赢家。

| kind | 同一机位前后必须有的证据 | 局限 |
|---|---|---|
| firstRead | 两张匿名图均能回查 Q 的真实像素定位，首读从未命中转为命中指定路径，首读文字有变化。整组意图也可指定 lead 组 | 无图推测不计。命中和文字变化不能证明理解了动作或题意 |
| unblock | 指定焦点叶件和遮挡实物两稿均存在。单件投影与全场最近实物 ID 相交，指定遮挡量从正数到零，总遮挡减少且可见量增加 | 仅针对 Sight-1 不透明表面和当前分辨率，不证明取放或通行 |
| inFrame | 指定叶件前后可见，原先部分裁切，改后全部顶点落在视锥内 | 完整入画仍可能被其他物体遮挡 |

`delta.comparison[机位].observedChange` 记录该处前后观察均有效且操作组确有画面变化。`canSupport` 还要求是原提案所选机位、`delta.gain.supported` 成立。其他机位即使变动很大也只用于核对代价。原有效观察丢失或保留条件失效仍退回。旧回执可保留原稿，但未声明可测收益或只有变动像素不能采用试稿。

### 两份独立复核

- `delta.loss` 记录原焦点组各叶件及活动另选 secondary 组的可见量下降。`gone` 只列从正数降到零的路径，按原观察机位分别给 beforePx、可测时的 projectedAfterPx 和 cause。原入口探测另保留 entryBefore、entryAfter。使用面按原活动记录及同室站位复核。未经观察的次要活动不能视为已保障。
- 无实物路径记 missing，路径集合变化或缺失直接退回。原必要叶件失绑可能在更早的绑定阶段停止。有投影但全被挡记 occluded。单个视锥平面可排除整件或全在眼后记 outside。其余零投影记 noProjection，可能为近裁切或像素不足。采用 Projection-1 的 0.17 m 近裁面和 420 × 252 px。不能从画面消失推断实物被删。
- C 在 compare 中可自行选 base。若选 trial，仍要逐机位 checks 和原机位 evidenceView，保留 hardReview、lossReview 和适用的 layoutReview。主收益未证实时即使坚持采用也退回，不再请 F 放行。F 在原 check 独立读取实物、入口、活动、前后视角和测量，不接收 C 的取舍和 Q 的意见文本。F 可直接否决，放行须 pass 为真、issues 为空且 gainVerified 为真。
- C 采用与 F 放行时各自交 gainReview、entryReview、useReview，分别说明收益代价、原入口与室门、使用面与次要活动。另交 `lostReview={机位键:{完整路径:{"cause":"outside","effect":"说明该机位对活动的影响及取舍"}}}`，必须与 gone 的机位、路径及原因逐项一致，无消失可省略。工具核对归属和完整性，不能证明文字判断真实。弱证据、次要损失不可接受或用户硬要求存疑，角色均可否决。
- 无新增共享接线。集成按原 ticket 读取 delta、compare、verify 及 rollback 或 adopt，切勿用旧版 canSupport、局部采纳或补拍代替整体验收。实物、视点、使用面、布局证明或光材条件变化后原对照失效，须以最后保留稿复核。隔离回放与真实角色调用分列，详见 MAS_TRACK_art.md 的 r012。

## r013 按机位提供可执行选项

### 观察与试移权限

- 原 `probe` 保存全部成功、部分可见、全遮及画外的实测。C 首选机位时可诊断失败，也可保留原稿。活动的 `useViews` 只列同时通过必要叶件和接触面投影检查的本室可达眼点。此时尚未核验首读。保留活动实物绑定所给的 `partBoxesM`，顺序为 ENU 最小坐标三元组再接最大坐标三元组，单位 m。角色应结合实际高度和接触关系审查可能的错绑，路径名称不能证明用途。
- 缺少两处有效观察才计算补看候选。排除已观察键、有效眼点重复和投影失效者。活动尚缺有效使用面时，剩一个名额须从同室站位选。剩两个名额时须存在一处站位及另一独立眼点。剔除不能与站位组成合法对的选项。仅在有完整组合时用原 C/propose 的 recheck，`probe` 与 `useViews` 仅含 `available` 内的选项，`needsUseView` 说明此次是否必须选择同室站位。有效眼点仍须首读定位，原失败机位不可覆盖。
- `options` 记录按当前稿、可见组、活动房间和保护条件取交集的结果。每个有效机位的 `writableByView` 仅授权向 E 请求整组试移，`requestOnlyByView` 仅可复议。`movable` 和 `requestOnlyGroups` 分别保留上述可选项的并集。其余 `readOnlyGroups`、所有 `focusLeaves` 仅用于核实主次、实物与遮挡。看到其他组不赋予写权。所有改动仍由 E 自定实参并通过原检查。
- 无合法补看组合、无有效同室使用面或有效视角下无试移与复议权限时，C 的 `limits` 替代相应的补看或提案，给出 `limit`。此时只能保留原稿，或依据可核实的证据转交。不能选空集合或拼接旧机位，不能在转交中夹带移位请求。若无可核实关系，仅可保留。合法补看后仍无两处有效观察则按原判据退回，不追加调用。

### 组内遮挡只转交疑问

复用 Sight-1 全场最近实物 ID 和单叶件独立投影。`internalPx[view][target][blocker]` 只含原观察中必要叶件与同组另一叶件的非零交叠像素数。分别测量每个必要叶件，可识别两件均在原目标集合内的遮挡。组级 blockersPx、邻件投影、首读、画面变色和未观测机位不作替代。记录像素仅用于核实几何关系，正常接触也可能存在交叠。工具不判断遮挡是否该改。

C 在原 proposal 或 limits 中可放弃，也可给出 `decision=refer`、`owner=content`、`view`、`target`、`blocker`、`reason`、`question`、`preserve`、`test`。工具验证三项引证后记录一个 `referral.kind=internalOcclusion`。保留原目标、假设、源摘要、相机、图像摘要、局限、可见量和指定遮挡量。局部观察失效可说明待核问题，不能支持采纳。另有真实入口冲突时仍只能选一项转交。指定同组叶件为 unblock 遮挡方的整组平移提案在 E 之前退回。不能拿视差代替组内相对位置调整。

`review_signals.art` 在同稿和任务授权下按 content_trials 权限向物件 E 询问一次。accept、counter 或 reject 只表示收到该疑问及处置意见，`applied=false`。无权限、过期或回签无效按未决处理。美术只返回原稿，不能向布局或外观重复委派。原运行同一 attempt 已登记交接则跳过。真实物件修改、使用面复测、两处有效观察和最终保留结果应另记。该能力不涵盖跨组遮挡的物件改写、自动判断对象用途或决定处置。

## r014 从匿名首读追溯到支承和责任人

### 同稿事实

C 沿用原 proposal 或 limits，选择一项可核实的疑问，或者直接保留。Q 仍逐图匿名观察，不接收用途、目标、支承关系或之前的判断。复核时以同一机位的 `opinion.hitPath` 绑定具体叶件。没有图像定位不能提视觉主次或身份疑问。另一机位的定位和对画面内容的口头描述不能替换当前命中。

`art_attention.support` 复用 Survey 的同稿分件三角形和 `content_evidence.contacts`。对必要叶件、首读命中和相关承托件给出 `support.boxesM`，按建筑局部 ENU 最小和最大坐标排列。每项 `support.on[上件]` 列出直接承托候选，允许多个。依据包围盒在竖直方向的顶底接触及水平重叠核实，不代表精确表面接触、侧向装配、承重能力、可拆卸性或已获编辑权。没有接触链时不凭外观猜测。二维遮挡仍单独读 `internalPx`。

### 一项请求

保留 r013 的 `decision=refer`、`owner=content`、view、target、reason、question、preserve、test。question 只写希望负责人核实的一项动作。以 diagnosis 声明证据类型，不能拼接调组和改件。几何遮挡仍兼容未写 diagnosis 的 r013 回执。

| C 的诊断 | 附加实参和校验 | 回执与原机位复测 |
|---|---|---|
| occlusion | blocker 必须在本机位直接遮挡指定必要叶件 | internalOcclusion 给出该对叶件的 blockedPx 与目标实见量，复测指定交叠是否减少并核对可见性 |
| priority | hit 必须是匿名定位，目标在有效观察中可见且不受 hit 遮挡。surface 是同稿已绑定支承叶件。adjust 是直接承托于 surface 的一个独立根件，承载 hit 且不承载目标。目标也须能追溯到 surface | firstReadQuestion 给出支承链、原命中、交叠和目标实见量。由物件 E 核实这一项调整是否可行，复查原机位匿名首读是否转向 desiredHit，目标、支承和其他视角是否保留 |
| identity | hit 是匿名定位的另一件同组实物，target 是活动首要叶件，实测上界低于原使用面 surface 的下界 | bindingQuestion 仅请求核实主体身份。保留原活动、实际高度、首读和接触依据，核对绑定后再从原视点观察。禁止拿命中物替换目标或据此移件 |

每项记录 `originalViews` 中的原机位、图片摘要、目标实见量和局限。非遮挡诊断的 `hitBlockedPx` 与 `surfaceBlockedPx` 分别指首读叶件和支承叶件对目标的遮挡。身份疑问可引用失效观察说明局限，不能用作采纳证明。真正确认需要物件 E 对照当稿复核，局改仍受原两处观察、使用面、入口与 F 验收约束。单次匿名定位不决定美术质量。

### 权限、否决与接线

- `readOnlyGroups` 限制建筑整组试移。选区受保护或组有明确位置锁时 `contentLocked` 阻止视觉调整请求。没有整组平移选项时可以核实独立承托件关系，这不授予任何人改写权限。
- 同一运行内 `content_request` 在校验物件请求前登记 attempt。无效引用、同一请求被否决或已待回复，再送同稿不会重问。已有同任务、同资产、同承载组的 content_trial/referred 或同源美术交接时，禁止再次转交该组，其他房间不受影响。去重不跨进程，不能替代接收方自己的授权检查。
- 仍从 `art_review.inspect` 返回原稿，单个 referral 同步到 audit.handoff。沿用调用方原有 `review_signals.art`，交 content 权限的 E 回签一次。仅新增可选诊断字段、证据和 kind，无新增调用或写域。未接线的调用者保留待核记录。接收、拒绝、反提和实际改动须分开记，复测指标仅约定验法。没有试改结果时不报告改善。接口基线与隔离回放见 MAS_TRACK_art.md 的 r014。
