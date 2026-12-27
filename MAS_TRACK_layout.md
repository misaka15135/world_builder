# 空间布局与方案比较

## r005 · 待合并，应用实测待验

2026-12-26 15:26 +08:00，933b 独立工作树，mas/layout 从 9ca7ec1 建立。已核对 wb 导入路径。目标为 D 自选体验指标、同对构件的原稿与多案实测、矛盾复核和原稿保护。先只读复核 r004/w4，再做专项测试与本地隔离试建。证据目录为本树 .lab/mas_design/r005/layout/。模型、全量回归、合并及真机验证由集成负责。

### 15:34 +08:00 · 开发记录

只读核对 r004/w4/trials.png、events.json 和 layout-geometry-*.json。三份配方各自重建的 858 个构件与旧哈希一致。原决定误把前两排变窄说成变宽。试排引入 LayoutPair-1，试建前绑定目标与测量对象，按候选独立比对原稿，补交保留组合动作。首次隔离验证通过旧专项 54 项和新增专项 10 项。模拟角色选择与 Blender 4.5.18 两桌实建已完成，继续核查无证据、回退和兼容边界。

### 15:39 +08:00 · 证据与限制

接口为 [LayoutTrials-4 / LayoutPair-1](spec/design/mas-layout.md)。沿用 architecture 入口、UseRoutes-1 和既有回退流程，无跨线接线请求。源数据仍为 WIR-C2 与对应资产，以下均为派生诊断，建筑局部右手 ENU，米，水平视角度。

证据位于本工作树 `.lab/mas_design/r005/layout/`，不随代码提交。

- `replay.json` 使用主树 r004/w4 三份存档配方，逐一核对构件哈希，按相同组和 top1 路径重测。1→3、2→4、5→7、6→8 四对南北净距均从 1.60 米变成 A 的 0.90 米和 B 的 0.40 米。1→3 的室内站位间步行距离则从 9.00 米降至 8.30 和 7.80 米，另一叶件的包络可见率从 57.84% 降至 55.39% 和 51.86%。旧自由文本选稿缺实测字段，模拟以增加前两排净距为目标时，B 即使按实测填写也无收益。另以 3→9 为模拟目标时净距从 2.40 米增至 3.10 和 3.60 米，B 可接受增加 1.20 米步行距离的代价。旧 D 当时未预选这些指标，本回放只检验判定逻辑。
- `context.json` 记录用旧请求和试建报告重组的决策上下文长度 12,212 字符。预选目标与原稿 Q 占位为模拟输入，未调用模型。
- `fixture.json` 与 `layout-test-*.png` 来自 tests.test_mas_layout_metrics.session()，使用脚本 D/E/Q、真实构件试排和投影。首次平行排补交为第二案相向操作，三稿分别观察，模拟 D 首次报错数值后改选 A，正式复测和后续保留复核通过。
- `blender.json` 和 `isolated-{base,A,B}.json` 记录三份独立网格、构件路径及哈希。按夹具事件 apply 从同一原稿重建，调用 architecture.realize 与 BlenderBuilder 4.5.18，逐稿以 access.geometry、use_routes.examine、layout_metrics.measure 复测。每稿 11,652 三角形。desk2/top1 → desk1/top1 的站位步行距离依次为 7.10、4.50、6.30 米，局部净距为 6.81、3.14、7.21 米。选 A 缩短步行要接受缩窄的代价，选 B 可改善净距。侧重增加连通时三稿均已连通，测试保留原稿。
- `compat-failure.log` 保留首次扩充专项的失败。旧调用在提前转交时无 model 属性，初版协议检查直接读属性导致 1 项失败。改为可选读取，旧转交和应用模型漏填字段两项定向重测均通过。

本轮仅覆盖同室同种构件、静态网格及包络遮挡。实物辨识、多人操作、整题评分和保存重开均不由本地夹具证明。下一步交集成在合并候选中用原基准和异题检查真实 D 立题、E 返工、Q 原稿与候选观察、选稿矛盾处置、正式复测和 WIR 保留结果，未触发项待验。

### 15:41 +08:00 · 待合并

代码与规约提交 `9514238`，基线 `9ca7ec1`。仅改 layout 授权的 7 个文件。项目解释器使用主目录 .venv，wb 来自 933b 工作树，TEMP 和 TMP 指向本树证据目录。

```powershell
$py = 'D:/TongJi_Bache/RIKA/world_builder/.venv/Scripts/python.exe'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:TEMP = (Resolve-Path .lab/mas_design/r005/layout).Path
$env:TMP = $env:TEMP
& $py -m pytest -q -p no:cacheprovider tests/test_mas_layout_metrics.py tests/test_layout_trials.py tests/test_use_routes.py tests/test_layout_followup.py tests/test_content_trials.py
```

修复后 68 项通过，119.88 秒，见 `suite.log`。包括新增 14 项和既有 54 项，不与早先批次重复累计。对本次五个 Python 文件执行 ruff check、ruff format --check 均通过。git diff --cached --check 通过。未调用用户模型，未跑全量回归，未推送或打包。待审阅与集成复核。

### 15:53 +08:00 · 集成候选 W4 只读复核

主树 `.lab/mas_design/r005/release-input.json` 记录 C2.74 候选 `1f11118`，布局冻结点 `d53cc1f`。本节只查该目录下 `w4/` 的真实 deepseek-flash 存档，未重跑。结论为布局已触发、采用 A、正式复测保留，工序可见性仍未验收。本节不改变冻结点和采纳规则。

**先收敛目标。** 原话要求“每组都有工作台，台上能看见裁切和装配的过程”。相邻两组互看、互走更短是 D 的设计假设。原话也未指定从入口观看。建议下一轮保留现有硬约束和采纳门槛，让 D 区分原话与假设，先说明选定指标如何验证原话。涉及可见过程时，优先核实实际操作位能否辨认工具、在制件和装配关系。若新稿仅改善自拟指标，需交代为何值得放弃原稿及尚缺何证据。缺少依据时可保留原稿，转交内容与观察复核。不要按个别净距或可见率单项自动选稿。

**实际调用。** 路径均相对 `w4/`，请求名以下用唯一前缀表示。D 立题 `requests/aafe5a3e…` 收到原话、确认要求、场地、站位筛查、可选叶件和内容复核交接，后者已提示台面下方零件与工序可见性存疑。D 选 `level1/room1/workbench1/top1` 到 `workbench2/top1`，指标 walkM。E 两次遇到重复序号、边界和组合冲突，第三次试建成功。E 文案将 A 说成北移扩大间距，实际 m5 使 2、4 号南移 0.70 米。B 实际使 1、2 朝东，3、4 朝西。D 的选稿输入包含实测位移，不含 E 的假设文案。

逐一核对 `layout-t2-944af20c-{base,3-A,3-B}-{entry,plan,use}.png`。9 张原图的 SHA-256 均与 `events.json` 的 frames 和三次匿名 Q 请求 `c6ca5812…`、`4da31a45…`、`001a773a…` 的 imageHashes 相符。入口和 1 号使用位相机三稿一致。原稿与 A 的入口都能看到中间空地及后方架体，A 后排前移，台面近景的白色开口件、板状物和条状物基本相同。B 两侧桌体纵向排列，中部更开阔，近景可见尺状物和深色工具状物。Q 在 B 提及刀具与板件，三稿均未确认完整裁切和装配过程。以上为构件包络投影。

| 试稿 | 1→2 站位步行 m | 1→2、3→4 各自南北净距 m | 1→3、2→4 各自东西净距 m | 从 1 号转看 2 号 top1 的可见像素 / 单独投影像素 | 可见率 |
|---|---:|---:|---:|---:|---:|
| 原稿 | 5.20 | 1.40 | 2.54 | 1366 / 2265 | 60.31% |
| A | 4.50 | 0.70 | 2.54 | 2297 / 4026 | 57.05% |
| B | 2.40 | 0.30 | 3.64 | 768 / 2271 | 33.82% |

由存档 pathM 和 boxesM 独立核对。三稿两端均可达且连通，无新增可达站位。A 仍绕过桌体，B 可沿同一侧直行。转看 2 号叶件的投影与 Q 面向 1 号桌的 use 图视线不同。A 的对方台面可见像素虽增加，单独投影分母也增大，比例下降 3.26 个百分点，不能据此判断工序识别率。

**为何选 A。** D 的 `requests/eaaf4b66c5c9498880f42505bc0545bf.json` 中 images 为空。三稿 independent 均与 Q 返回的入口、室内、使用、邻组和风险五项逐字一致。D 同时收到原话、确认要求、立题、实际位姿与变更、净距、站位、连通、像素、同对比较和未验收标记，三稿 stationConfirmed 均为真。选稿上下文未重复传入 contentReview。指令允许在代价不值得时仅交 `{"choice":"base"}`。实际返回 `{"after":4.5,"before":5.2,"choice":"A","cost":"visiblePct","delta":-0.7}`。可证 D 选择了缩短 0.70 米且接受可见率代价的 A，没有自动挑步行最短的 B。A 比 B 少损失 23.23 个百分点，与偏好较小遮挡代价相符。这是推断，返回中没有自由理由，无法确认 D 为何判定 A 优于原稿。decision 中的说明由工具生成。

正式 mesh 复测 A 数值一致，lost 为空，realized.retained 为真。保存的 `project/scene.wir.json` 中模型教室程序的四台 poses 与 `layout-geometry-1b83e257…json` 一致。D 在 `requests/baa5a912…` 主动将工序可见性待验交回首层，后续 floor_review 因盲辨范围不完整而未完成。独立复核限于上述存档，不据此认定整题通过。

## r007 · 待接线、待合并

2026-12-26 16:18 +08:00。沿用 mas/layout，保留 0080ea6 和已交冻结历史，同步已接收的 C2.74 基线 5637f13。只读复核 r005/w4/fixed51 的入口和 1 号工位图，使用面退到画面边缘，试排的短路程不足以证明用户所需活动可见。目标为立题与实物绑定、同一原话范围的三稿证据和可追踪的取舍。只做本地专项与离线反例，证据在本树 .lab/mas_design/r007/layout/，未调用模型。

### 16:33 +08:00 · 布局实证与反例

已在同步点 `2ed3d95` 上追加 [LayoutTrials-5 / LayoutScope-1](spec/design/mas-layout.md)。保留原稿的布局、承载内容、邻组和可达保护。应用模型的整室重排先经 D 绑定原话范围、实际叶件和自拟改善，再向 E 提案。D 选择原稿、指名补看、未证实上交或说明收益与损失后采用。工具核对的是同一范围和实物的可测证据，不根据分数或题词定胜负。

**离线反例。** 证据均在本工作树 `.lab/mas_design/r007/layout/`。建筑局部右手 ENU，长度米，相机水平视角度。WIR-C2 和对应资产为源，投影、量测、脚本角色回复和诊断日志均为派生数据。

- `scope-checked.log` 覆盖 10 项新增测试。互换 A/B 后同一实物保持相同引用，沿用旧键的选票被拒绝。原稿缺少指定件在 E 动作前上交，候选或正式网格缺件不能拿相似叶件替代。仅通行时关闭视觉，D 可依据实测站位路径与连通取舍。要求辨认实物时，只有步行收益或补看未辨明均不允许采纳。另测代价方向、逐组站位与反序件号、缺件和零像素误认。
- `replay.json` 读取主树 r005/w4 已存的 events、选稿请求和三份 layout-geometry 配方，按哈希重建。模拟选取四组共八个工具和工件，输出 `stations-base.png`、`stations-A.png` 和 `stations-B.png`。逐组操作位的 8 个可见像素计数在原稿与 A 逐个相同，其中 1 号工具件为 78 像素，工件为 682 像素。与 1 号转看 2 号台面的 60.31% → 57.05% 是两类量测。旧 D 选 A 的真实前后值与代价仍在，模拟将该票补成活动已保留时，缺乏匿名实物确认而被拒绝。未调用真实 D/Q，不能推断新模型会选哪稿。
- `mesh-check.json` 记录脚本角色经生产试排入口和逐组补看选 A，使用本树 r005/layout/isolated-A.json 的 Blender 4.5.18 网格。重编构件哈希与原网格配方一致。正式 verify 和后续 protect 从两个相应站位复测资料夹叶件，分别有 2,861 和 1,461 像素。未重新启动 Blender 或模型。该结果只核实实物存在和投影范围，不是活动验收。

**验证命令。** 解释器为主树 .venv/Scripts/python.exe，已确认 wb 来自 933b 独立工作树，TEMP、TMP 在本轮证据目录。以下以 $py 表示该解释器。

```powershell
& $py -m pytest -p no:cacheprovider -q tests/test_mas_layout_scope.py
& $py -m pytest -q -p no:cacheprovider tests/test_mas_layout_metrics.py tests/test_layout_trials.py tests/test_use_routes.py tests/test_layout_followup.py tests/test_content_trials.py
```

新增 10 项通过，37.25 秒。旧调用专项 68 项通过，352.09 秒，见 `compat.log`。早先 7、9 项均为开发中子集，不累加。对四个 Python 文件执行 ruff check 与 ruff format --check 均通过。未跑全量、未调用用户模型、未推送或打包。

**待接线与待验。** 在 C2.74 的 wb/architecture.py 首层复核入口，layout_audit.handoff 仅在 selected 为真时传给 floor_review。未采用时本线已经保留原稿、写出未证实问题并告警。请集成在 floor_review.inspect 前也处理未采纳的 handoff，保留已有内容疑问，复核事件 layout_question 获得正确组和原话范围。上交结构见设计文档。下一步在集成候选核实不同用途的真实 D 选题、约束分类、逐件补看、原稿取舍、网格与 WIR 保留。D 的语义分类、目标件充分性和文字理由仍需审阅。未证实整题通过。

### 16:34 +08:00 · 交付

代码提交 `6711716`。相对已接收基线 `5637f13` 只有布局授权的六个文件发生变化。git diff --cached --check 通过。冻结历史未改写。未采纳时的共享上交接线与应用实测待集成。

## r008 · r007 后独立增量

### 16:45 +08:00 · 开工

从干净的 mas/layout 交付点 d2efce1 追加，不改 r007。核对 r006 正式候选 c548a7d 的 W4 单点意见与首层活动覆盖、new 无局部重复组跳过。目标为 D 在决定前辨认同类组所在位置、已有角色、可交回的责任方，保留原话和推断的区别。仅改布局自有文件和离线专项，证据目录 .lab/mas_design/r008/layout/。共享入口和真实模型待集成。

### 16:54 +08:00 · 旧证据与离线核对

主目录 .lab/mas_design/r006/ 只读。W4 的用户原话要求独立材料库、每组工作台和台上的可见工序，未写材料库禁设辅助工位。索引均从零开始。w4/events.json 的 25 是楼层 E 选择下料台的说明，37 已列出两个房间的工作台正面。D 的请求 c0da441e4ee34f508d16b772d21d8423 中，contentReview 针对 level1/room1/workbench1/top1，另有移出该台的设计意见。38、39 直接上交，未进入原稿对照。入口 sight-t2-probe-doorway.png 和 content-t2-base-station.png 展示一处台面及工具，无法据此核对所有组。summary.json 中 F 已提到制作区四组，仍以材料库的工作台为错配依据。材料库实际用途和各组活动可见性应独立查验，不能把设计推断升为原话禁令。

本线在 LayoutTrials-6 的 compare 入口加入 LayoutCoverage-1。D 读取原稿实物、现有分工及实际委派，只把单点上游核查作为已看位置。可提案、换焦点、按原稿路径和数目有据拒改或指明责任任务。未核实的设计意见留在 focus。核对失败允许 D 改判，不替 D 指定主区、家具或优胜稿。首层无局部重复组直接 skip。详见 [规约](spec/design/mas-layout.md)。

在本工作树用主目录 .venv/Scripts/python.exe 核对 wb.__file__，TEMP、TMP 和结果均指向 .lab/mas_design/r008/layout/。以 r006 的原 WIR 和原布局事件离线核对，未写正式目录，未运行模型。源为 WIR-C2 与对应资产，派生量测使用建筑局部右手 ENU 米。

- w4.json 记录原 WIR 复建的首层筛查与事件 37 一致。制作区 level1/room2 有四组，测得 cut、join、draft、paint。材料库 level1/room1 另有一组 cut。按事件 37 之前已有委派，建筑 t2、首层 t4 负责两室，制作区另有工位 t5 和在制件 t6。复用旧 D 答复触发 invalid_focus，后接模拟 D 核对 1 和 4 选择 keep。活动未证实，未产生移出台面的要求。
- new.json 对应原 31 skip 和 127 final。两室分别有 reception、altar 和 archive、altar 各一件。同类单件分属两室，实建重放仅记 skip，无布局请求、上交或告警。旧 final.unverified 为空仅限静态站位。原题 F 的双筒器材缺失和取用未证实仍归实物与交接线。

```powershell
Get-Content "$ev/replay.py" -Raw -Encoding utf8 | & $py - $r6 $ev
& $py -m pytest -q -p no:cacheprovider tests/test_mas_layout_coverage.py
& $py -m pytest -q -p no:cacheprovider tests/test_mas_layout_scope.py tests/test_mas_layout_metrics.py tests/test_layout_trials.py tests/test_layout_followup.py tests/test_use_routes.py
```

新增 6 项通过，14.19 秒，见 coverage.log。含额外组、目标室零组、责任越界、旧上交改选主区并实测原稿、跨室单件、设计分工存在却未测得工序。先前 5 项为开发子集。replay.log 两例核对通过。五个改动 Python 文件的 ruff check 与 format --check 均通过。

### 16:55 +08:00 · 兼容与接线

原有 66 项专项通过，337.28 秒，见 compat.log。合计 72 项。未调用真实模型、运行全量、打包或推送。本轮未动共享入口或放宽采纳条件。

**待集成。** 来源 LayoutTrials-6 / LayoutCoverage-1。请集成在 wb/architecture.py 的 floor_review.inspect 前转发未采纳时的 layout_audit.handoff，保留已有 content 单点问题。缺组可能只有 room 和 kit，无单个 group。由建筑任务接收并按 owner 查原委派，不重新打开已完成任务。请验收线与集成复测 F 依据用户原话独立区分额外设备、主区缺件与活动未证实，不能用上游推断作排他要求。原稿 coverage 仅限 cellsHash 相同的构件，后续变更须按最终稿另测。D 对原话范围、用途和拒改理由的判断仍需真实候选核对，尚未验证真实模型表现及整题结果。

### 16:56 +08:00 · 交付

代码、测试和规约提交 6ba3e39e9d208a43348c69a5e92bfad2f0ba8c81，直接父提交 d2efce1。git diff --cached --check 通过。仅布局写域七个文件，待合并、待共享接线及真实候选实测。

## r009 · 原稿空间分布与活动用地

### 17:08 +08:00 · 开工

按板块日志续号。从干净的 mas/layout 7bd3b36 追加，不改试合提交。只读核对 r006/w4 的 saved-rooms 和 room-check，复用现有工具，让 D 按原话自选场地、操作面和连续通行证据，保留、试排或要求上级再分区。禁止自动均布、填满或以占用率判优。本地证据写 .lab/mas_design/r009/layout/，仅运行离线专项。

### 17:19 +08:00 · 空间量测与反例

主目录 .lab/mas_design/r006/w4/ 只读。saved-rooms.png 中 rooms/level1-top 和 arrival/east 显示东侧空地，room-check.json 的九组均有可达正面。核对原 WIR 的分区后，制作区 boundsM 为 [-7.3,-4.77,-0.9,0.34]，东界与东侧空地之间仍有入口通路。桌背间的局部净距与操作侧是否可用需要分开测。未改原基准、WIR 或评判口径。

LayoutTrials-7 在 compare 立题前复用入口网格给 D 建筑局部右手 ENU 米制图。LayoutSpace-1 允许 D 自选检查区域、目标组、使用面和工具。检查 area、fronts、bypass 分别使用分区相交与可达中心矩形、同组叶件和有向外框净距、禁入选区前后的房间前缘与组正面。取舍仍由 D 提交。保留或交回时绑定 ref 和设计判断。越界与错误引用可纠正一次。原稿未写回。接口、失败行为和图例见 [规约](spec/design/mas-layout.md)。

以下为本工作树 .lab/mas_design/r009/layout/ 的模拟 D 回放。量测基于实建构件，图片仅供核对。蓝点为入口，紫线为分区，橙点为操作站位，橙框为选区，绿为原稿连续可达中心矩形。

- classroom.json 与 classroom.png 使用 r006/w4/project/scene.wir.json。入口网格重建与 events.json 第 37 条（从零计）一致，九组外框逐项与 room-check.json 对齐。两对桌背均隔 0.24 米，两对侧边均隔 1.52 米。四个 top1 正面站位在同一室内连通分量。检查 [1,-4.77,7.3,0.34]，32.193 平方米全部位于已有分区外。可达中心矩形 [1,-4.72,7.1,0.28]，3162 个采样点。临时禁入未损失原站位。该证据支持询问是否需要调整东界，不能确认空地闲置。模拟 D 交回 t2 追溯首层 t4，不在本地越界移动。
- shop.json 与 shop.png 使用离线小店。原话明确留出等候前场，所查 3.75 平方米在室内，临时禁入时两个柜台仍可达。模拟 D 保留。shop-crossing.json 与同名 PNG 在相同小店改查横向 5.16 平方米，禁入后两柜台均失去站位，未覆盖入口起点或任一站位带。另有直接覆盖站位的反例，不把端点损失归因于通道。
- 同一个教室专项、同样的量测分别模拟保留与要求重分区。检查了原案不变、越界选区与过期引用纠正、断开区域不能拼成连续矩形、审阅图哈希匹配。图示、上交和理由均不代替实际用户需求与 F 的独立复核。

主目录 .venv/Scripts/python.exe 已核对导入当前工作树 wb。以下命令中 $ev 为本轮本地证据目录，$r6 为只读 r006 目录。

```powershell
Get-Content "$ev/replay.py" -Raw -Encoding utf8 | & $py - $r6 $ev
& $py -m pytest -q -p no:cacheprovider tests/test_mas_layout_coverage.py tests/test_mas_layout_scope.py tests/test_mas_layout_metrics.py tests/test_layout_trials.py tests/test_layout_followup.py tests/test_use_routes.py
& $py -m pytest -q -p no:cacheprovider tests/test_mas_layout_space.py tests/test_mas_layout_coverage.py tests/test_mas_layout_scope.py
```

### 17:20 +08:00 · 验证与待验

compat.log 记录原有 72 项通过，225.41 秒。补齐审阅图与入口图例后，final.log 记录新空间专项、活动分布与原话约束 22 项通过，34.39 秒，其中 16 项与原有专项重叠，合计 78 项。开发中 space.log、space-final.log 不累加。grid-check.log 另记 256 个 5×7 随机掩码与子区的可达矩形点数均与穷举一致。replay.log 的同题实物和两种小店选区离线核对完成。五个 Python 文件 ruff check、format --check 通过。

**待合并实测。** 入口在布局写域内，无新共享调用。沿用 r008 的未采纳 handoff 转发请求。由集成在共享候选核对真实 D 是否主动按用途选区、辨认操作侧及房间边界、请求对应责任方处理或解释保留。查事件 coverage.plan、focus、space_inspection、后续 keep / refer / base 与上级复核。站位与禁入结果仅对指定静态包络有效，不能据此推断留白意图、实际客流或正式使用验收。本轮未调用真实模型、启动全量、推送或打包。

### 17:20 +08:00 · 交付

代码、反例与规约提交 98c0707c509a96d2473fa7993d0da11ce6e9d504，父提交 7bd3b36。布局写域七个文件，git diff --cached --check 通过。试合历史不变。

## r010 · 入口证据兼容核查

### 17:33 +08:00 · 开工

基线 mas/layout 5e28447。按指定 SHA 只读核对 art dcf1caf 和 facade dd276ea，使用 r006/new 原稿与对齐副本做隔离反例。核对同稿实物、上交和实际执行边界，不叠加流程。隔离证据目录 .lab/mas_design/r010/layout/。

### 17:39 +08:00 · 生产记录与共享接口

主目录 r006/new/source.json 为 C2.75 / c548a7d。旧真实生成 events.json 按零起算。31 为无重复组 skip，33 的美术焦点为 level1/room1/reception1，37 因观察不足回退。39 的 layout_question 实际指向上游内容问题 level1/room1/altar1/displayCounter1，与外观线复核的 reception1/top1 不是同一叶件。111 仍缺双筒实物依据。127 的静态站位检查不能代证内容。旧运行没有本次两个新接口的处理证明。

只读快照 mas/integration-r007 / 8ce1f41 中，architecture 在 art_review.inspect 前已有布局试排及跟进，随后调用 floor_review.inspect。尚未查到 entryConflict 消费或 facade_review.review 生产调用。此处只记录该 SHA，未改共享入口。若需接线，请集成按 [最小复用条件](spec/design/mas-layout.md) 在现有首层核查前重验源稿，保留原独立内容问题，核实是否进入实际复核与回执。不得把 referral、answered 或 recheck 计作已执行。按归属由建筑 E 和首层检查方核实使用区，内容与交接线另查双筒实物及取送。

### 隔离回放 · 无真实服务

使用当前树 wb，按指定 SHA 从 Git 读取 art 和 facade 对应模块，在隔离 Python 进程中运行接口。只读主目录 r006/new 与 w4 的 WIR-C2、Mesh-1、事件，以及 39b5 和 ca2c 的 r009 对齐副本及回执。工作树 .lab/mas_design/r010/layout/ 内 check.py 和 recheck.py 仅为本次核查脚本，不进入生产。$r6 指主目录既有证据，$fa 与 $art 分别指两线 r009/facade 与 r009/art，$ev 为本轮目录，$py 为主目录虚拟环境的 python.exe。TEMP 与 TMP 定位在本轮目录。

```powershell
Get-Content "$ev/check.py" -Raw -Encoding utf8 | & $py - $ev $r6 $fa $art
Get-Content "$ev/recheck.py" -Raw -Encoding utf8 | & $py - $ev $r6 $fa $art
```

- **美术。** art.json、counterproof.json 及 recheck.log 核实 dcf1caf 的 W4 隔离 conflict.json。以事件自带的任务与基底重建草稿 eea1b43f，复核 source、activity、entryConflict 以及入口整组与必要件测量均一致。跨室同名台面、异室站位均被拒。模拟角色序列 C/C/C/Q/Q/C，末尾 referral → keep，原资产保留，layoutHash 为空，没有 D 接收或 E 执行。保存稿 366d77b3 的两类入口观测独立重测一致，资产摘要已变，仍不能继承旧授权。制作区有 4 个可试排工作台，但这属于较早的布局阶段。此稿楼层工具 row_for 拒绝保留工位，access.movable 为空。
- **外观。** 对 dd276ea 的 facade_review.review 注入模拟角色回复，重算两稿网格观测并逐项比对外观回执。to-D.json 只记录显式授权原稿的 D 输入。正街从 window2 见整组 602 像素、top1 66 像素，斜看门侧壁阻挡 366 像素属整组。门前检查宽 0.75 米，仅至楼板起点。routes.json 与 check.log 记录四种情况。原稿 E/E/D → answered、recheck，未改稿。对齐副本 E/E 未请求 D。未授权 E/E → outOfScope。E 回执后以对齐副本构件替换内存中隔离草稿，E/E → pending，未调用 D。把原稿整份回执或旧叶件引证放入对齐稿均被拒。D 提出 move 也被拒。
- **同路径过期反例。** source.json、aligned.json、original-draft.json 和同名前缀图为本线独立测量，建筑局部 ENU 米，水平视角度。原运行草稿 d1548c66 与原保存稿 aad2a479 的布局构件摘要相同，网格摘要不同。art 的路径加构件摘要与布局的纯构件摘要也不能互比。保存稿与外观对齐副本 08f277a8 使用同一 reception1/top1 路径，11 个变更叶件均在该组内，构件与网格摘要都变化。两稿复用 Sight-1 固定入门 passage，实际台面可见／独立投影分别为 0/0 与 2349/2665 像素，原稿是画内无投影，不能称遮挡。原稿向西看为 375/453。0.6 米 use_routes 同叶件正面均可达，入口至站位 7.84 和 3.44 米，未验证宽 0.75 米的室内全程。图像不能证明双筒实物存在。
- **动作范围。** 两稿均无独立重复组，实际调用 layout_trials.compare 均只产生 skip。原稿单柜台在 access.movable 可列，+5.16 米超过单次 ±3 米，access.shift 拒绝。原排和换序的中心估计为 −5.16 与 −1.38 米，不能产生对齐副本的 X=0。对齐副本已有 overrides，未再开放组平移。副本仅作诊断，不计布局采用或成果改善。

两个脚本断言通过。未发现需修改本线生产逻辑的可复现缺陷。仅提交 Markdown 规约与日志。未启动真实模型、全量或新流程。待集成在指定候选检查角色实际接收、同稿复测、执行与保留记录。

## r011 · 立题时的原话与写域反馈

### 17:58 +08:00 · 开工

从干净的 mas/layout cb9e878 增量推进。只读 r007/check-1751.md 与已公布 W5 两次立题证据，核查合法引用、越界组、重复选择和保护原因。保持既有写域，只提供一次自主更正或保留。隔离证据目录 .lab/mas_design/r011/layout/，不碰封存题。

### 18:07 +08:00 · 已公布旧证据与独立复核

主目录 .lab/mas_design/r007/check-1751.md 及 w5/source.json、requests、events.json、原实建构件只读。候选 597d3ba 引入的布局为 7bd3b36 / LayoutTrials-6。@f9e1c83 与 @e9a8260 的两次 D 回复对应零起算事件 49、51，参数相同。引文逐字命中。事件 50、52 将引文、房间、家具与序号混为一个错误。实际六个工作台受 east、west 方位锚定，只有 archive1 和 archive2 可试排。两次均未进入 E 试建。没有把这些组强行视为通往后墙的活动终点。

本线 LayoutTrials-8 / LayoutTargets-1 在原有 compare 请求增加当稿路径、groupRef 与保护原因。沿用 choices 的房间、种类约束，额外核实当稿实物、公共使用面和内容承载组。引用命中状态与写域错误分别反馈。错误后一次更正，或 stop 指明当稿、引用和不改理由。原样重交、过期或错配引用均不能进入试排。无合适重复组仍提前跳过。未扩大写域，未改共享入口。接口与兼容限制见 [规约](spec/design/mas-layout.md)。

隔离回放用当前树 wb，主目录 .venv/Scripts/python.exe，TEMP 和 TMP 均为 $ev，即本树 .lab/mas_design/r011/layout/。$w5 指已公布 W5 目录。WIR-C2 与对应资产为源，建筑局部右手 ENU 米，检查结果为派生证据。

```powershell
Get-Content "$ev/replay.py" -Raw -Encoding utf8 | & $py - $w5 $ev
Get-Content "$ev/rights.py" -Raw -Encoding utf8 | & $py - $w5
& $py -m pytest -q -p no:cacheprovider tests/test_mas_layout_targets.py --tb=short
& $py -m pytest -q -p no:cacheprovider tests/test_mas_layout_coverage.py tests/test_mas_layout_scope.py tests/test_mas_layout_metrics.py tests/test_layout_trials.py tests/test_layout_followup.py tests/test_use_routes.py tests/test_mas_layout_space.py
```

- replay.log 与 repeat.json、stale.json、stop.json 核对当稿构件摘要 64089194、site 与 screen。首答复用历史记录，quoteStatus 为 matched，错误仅指明 level1/room1/workbench1 的同类方位约束。重放历史第二答得到重复拒绝。另以模拟 D 提交过期标识和主动保留，分别得到 declined 与 keep。三次均保留原稿，无试建或活动确认。
- rights.log 对照 cb9e878 的 choices 与当前实现。两间专项房间和 W5 各组合九种保护项，minimum 分别取 1、2，3072 次候选集合全等。仅核对这些配置，不推断其他模型行为。
- final.log 新增 11 项通过，11.91 秒。含 D 自主更正后实际量测另一合法组的原稿、错引、合法引用但受保护、过期同路径、组与序号错配、重复答复、保护变更、无可改组和主动保留。targets.log 的先前九项为子集。compat.log 原有 78 项通过，260.56 秒。合计 89 项。五个 Python 文件 ruff check、format --check 通过。

**待合并实测。** 无新增公共契约或接线。请集成核对真实 D 是否读取当稿 targets、在无关候选前拒改或提出有原话依据的更正。引用命中不能证明用途正确，保留原稿也不能证明通道已通。未调用模型、启动全量、推送或打包，未接触封存题。

### 18:08 +08:00 · 交付

代码、专项与规约提交 6decf1371c3866ffe4640381f40bb4ace726434d，直接父提交 cb9e878。仅布局写域七个文件，git diff --cached --check 通过，待集成复核。

## r012 · 受保护工位的协商边界

### 18:22 +08:00 · 开工

从已锁定交付点 9d203cd 独立追加，不改试合历史。只读已公布 r007/w5 原稿与事件，区分原话位置、既有设计和被保护交付，先量化实际自由度与限制。仅允许 D 发起无写权复核请求，不自动调位或解除保护。本地隔离证据目录 .lab/mas_design/r012/layout/。

### 18:33 +08:00 · 保护来源与自由度

**已公布实跑。** 主目录 .lab/mas_design/r007/w5/ 的 requests/f9e1c83*、project/scene.wir.json、realized-*.json 和 events.json 为只读来源。原稿构件摘要 64089194… 与事件 48 一致，以下事件序号从零起算。

- 用户要求西三台刨料、东三台装配、中央通至后墙、后部材料架和上方照明。confirmedDetail 指定两组木料架靠北墙、六台分别照明，未给东西工位离墙尺寸。interiorStudy.requirements 已将两侧分别记为 west 和 east 墙锚。furniture_brief 的词表以墙名表示靠墙，未分开侧区与贴墙。锚定经房间 anchors 进入 studio.brief，再由事件 32 的 locks 逐台保留。layout_targets.restriction 因同类方位锚定排除全部六台，只有 archive1、archive2 可试排。内容抽查指向台 1，没有授权重排。
- 建筑 t2、楼层 t4、房间 t5、构件 t6 的作用域可由 delegate 追溯。房间 E 自定台心、组名、排距、工艺分配的具体站位和约 4.8 米中央净带的说法。后者未经实测，不能替代用户要求。事件 49、51 的 D 选择 workbench1 和 2、top1、walkM，讨论跨组协作却量同侧，未执行。

**隔离量测。** 本树 .lab/mas_design/r012/layout/measure.py 和 measure.json 为最终记录，study、pilot 是前期子集。通过工作树内 wb 恢复原稿，保持 studio.check 原始 locks、工序、分组、朝向、固定家具、架和通道条件。仅当提交点与返回点一致才在隔离副本更新位姿并按 studio.lighting 联动。17 例含基底，11 例按输入复建，5 例遭校正排除，1 例冲突。所有数字为建筑局部 ENU 米，均非自动推荐。

| 工位整排平移样本 | 台 1 与 4 台面净距 | 1 到 2 / 1 到 4 正面步行 | 灯心相对台心 |
|---|---:|---:|---|
| 原稿 | 16.000 | 3.1 / 15.1 | 西偏东 0.10，东 0 |
| 仅西排向南 0.60 | 16.000 | 3.0 / 15.7 | 保持 |
| 两排同向南移 1.92 或北移 0.02 | 16.000 | 3.0 / 15.1 | 保持 |
| 仅东排向内 0.019 | 15.981 | 3.1 / 15.1 | 保持 |
| 西排向内 0.119、东排向内 0.019 | 15.862 | 3.1 / 15.0 | 西侧偏移归零 |

1. 西、东排离墙名义值 0.23、0.33，实物 0.25、0.35。Studio-1 名义范围 0.20 至 0.35，单项理论内移余量分别 0.12、0.02，实物家具验收上限为 0.40。东排恰内移 0.02 时请求 x=17.73，返回 17.81（室内西南角为零），不计作成功。西排向内 0.12 可按点复建，但灯位受距墙 0.85 下限影响。若灯台偏移须刚性不变，西排无法按原联动规则横移。纵向整排平移或错列有可行样本，无法据此证明跨组协作改善。南移 2.00、东排北移 0.10 均发生校正，两排北移 0.90 与后部配置冲突。未求全域极值、未测旋转或放松锚定。
2. 11 例逐叶比对装配与灯具平移，其余构件不变，六灯发光件中心在各自台面上方，家具要求通过。全部九组正面可达，六个 top1 操作面均可从入口到达且室内连通。入口 (0, -7.56) 至后墙前 (0, 6.28) 直行 13.84，距护墙板 0.36，宽 0.60、高 1.80 的行人中心横向 ±0.30 扫查无阻。四邻格步长 0.10，整排平移后同排测值差一格不能证明协作改善。仅查构件外框与站位，未验照度、搬运姿态、网格细节或正式导出。

### 接口、专项与交接

LayoutAnchor-1 可选附于已有 LayoutTargets-1 / LayoutCoverage-1。D 自主选择同室受保护工位与复核问题，沿 refer 交当班建筑负责人。issue=anchor 要求当前 sourceRef、groups、question，沿用逐室数量、原话和责任人检查。仅记录 requested、authorization=none。无授权入口、无新增模型调用、无新写域。详见 spec/design/mas-layout.md 的输入样例、失败行为与最小接线。

- 以主目录 .venv/Scripts/python.exe 从本树运行，已核对 wb.__file__。Get-Content $ev/measure.py -Raw -Encoding utf8 | & $py - $w5 $ev，同法执行 replay.py。后者保留事件 49 首答，脚本模拟第二答。request.json、decline.json、stop.json 分别记录台 1 与 4 请求、夹带 moves 拒绝、保留。每例只编译一次，原稿不变，没有 E。请求 sourceRef=66ed6086f212e154，目标 t2，待复核。
- python -m pytest -q -p no:cacheprovider tests/test_mas_layout_anchor.py 通过 2 项，anchor.log 4.42 秒。含虚假授权、错引、跨室、过期、错责任人、固定承载、灯或台面缺失。相同参数运行 tests 下 test_mas_layout_targets.py、test_mas_layout_coverage.py、test_mas_layout_space.py、test_mas_layout_scope.py、test_layout_trials.py 通过 51 项，compat.log 162.18 秒。四个改动 Python 文件 ruff check、format --check 均通过。
- **待合并、待接线、待实测。** 当前分支 architecture 仅在 selected 成立时转交布局问题，本次请求保留原稿。集成需在 layout_trials.rehearse 后独立取 layout_audit.handoff.anchorReview 及其外层依据，校对当稿后送建筑负责人，保留其他问题。上游若决定细分侧区和靠墙，需同步约束提取、工位分配及验收，另行授权后复测。未触碰共用入口，未调用真实模型、全套回归、封存题或外部服务。请求记录不代表已送达或已处理。

### 18:34 +08:00 · 交付

实现、专项与规约提交 fe4b773cfed74071ac11ce54ee8bb417f3716b09，父提交 9d203cd 保持不变。仅六个布局写域文件，git diff --cached --check 通过。提交供下一批复核，不改 r008 试合点。

## r013 · 同层两端与顺序通行

### 18:48 +08:00 · 开工

基于本线 3ceeac0 追加，只读已公布 r008/w1 与 new 实跑和 2dbad0c 接口。核对两端、方向、宽度及原话归属，优先复用 use_routes 作独立量测，不代选目标或改变验收。隔离证据目录 .lab/mas_design/r013/layout/。

### 18:56 +08:00 · 实跑断点

只读主目录 .lab/mas_design/r008/{w1,new}/ 的 requests、events.json、summary.json、realized 和 mesh。事件从零计数。以下是已有真实调用，不含新接口。

- W1 事件 2 给出接待展示区走到制作间的推断连线。原文要求前后位置、两台制作、台上皮料与手工具、墙边收纳等，未点名这段行走顺序。17、18 的区域提取涉及非连续名称及无方位的楼上区域，未通过 Journey-1。D 只有场地布局一次请求，未获得当稿两端实物清单。36、37 的美术意见针对台 1 的 piecePart1 遮挡，因选区与机位无关或锁定而回退。39 的 hard 为空，40 至 42 只查制作间零件且未完成。F 的 d53f0c8 请求无楼层观察。行走可达不能推断遮挡已消除。
- new 的原话明确从工作桌取钟走到前面柜台交还。20 中 D 自述要连续通行；Journey-1 只表达从入口到目标之前的指定途经区，未指名中间区时要求清空 via、routeQuote、destination。83 的 notRequired 只对应这一范围。D 的 66163a4 能见工作桌 top1、base1、接件台 top1 与展示柜 displayCounter1，但只可选一个承载位置近检。51 因无重复组跳过试排。68 至 70 已抽出硬活动，仅绑定工作桌。F 的 7033710 收到 existing、floorParts、journey、query，未获两端路径。102 保留草稿，连续步行、钟能否独立拿起及表盘证据均需另核。

### 隔离复测与局限

本线 .lab/mas_design/r013/layout/verify.py 用本树 wb 恢复已公布配方并校对路径、构件和正式网格摘要。以主目录 .venv/Scripts/python.exe 执行 Get-Content $ev/verify.py -Raw -Encoding utf8 | & $py - $w1 $new $ev。输出 w1.json、new.json。W1 构件 9506427b…、资产 6a6faff3…，new 构件 1157f6b7…、资产 6cf2d509…。下列 12 次均为脚本指定面和宽度的离线重放，不是新模型实跑，也未重跑生成。

| 输入与依据 | 路径长度，宽 0.60 米 | 宽 0.75 米 | 宽 0.90 米 |
|---|---:|---:|---:|
| W1 接待台 → 制作台 1，自拟 | 11.4 | 11.2 | 11.1 |
| W1 接待台 → 制作台 2，自拟 | 8.5 | 8.3 | 8.2 |
| new 工作桌 → 接件台，按原文 | 8.6 | 8.4 | 8.3 |
| new 工作桌 → 展示柜，对照假设 | 11.1 | 10.9 | 10.8 |

建筑局部 ENU 米。new 宽 0.75 时，workbench1/top1 正面 (0, 4.255) 经两门框之间的 (0, 2.50714) 出修理间，实测门宽 1.04。经 (-3.1, 0.70714) 入接件区，至 reception1/top1 正面 (-3.1, -1.045)。限制构件为 partition2。接件台接触 base、folio，另一个展示柜上接触 clockCase，两条路径不可互代。不同宽度改变抽样站位，不据长度选宽度或赢家。仅支持首层两室可绑定水平面，沿受限入口路径拼接并复核扫掠，未证明最短路、取放、携带、交还、工序可见或跨层。

### 验证与接线

- LayoutTransfer-1 提供 catalog、measure 和可选的 inspect。D 选连续原文依据、两面、先后与宽度，可自拟或跳过。复用 responsibility.horizontal、content_evidence.contacts、handoff.travel、access 与 use_routes，未新增排布动作。UseRoutes-1 仅加 ordered_crossings。实际接收示例和失败语义见 spec/design/mas-layout.md。
- python -m pytest -q -p no:cacheprovider tests/test_mas_layout_transfer.py 通过 6 项，transfer.log 4.67 秒。隔离 Blender 实建三室，含单端可达而终点被椅背挡住、另选终点、逆向自拟、缺门框、净宽不足、扫过障碍、同路径过期和 F 输入保留。相同参数运行 tests 下 test_use_routes.py、test_access.py、test_mas_layout_anchor.py、test_mas_layout_coverage.py 通过 33 项，compat.log 60.59 秒。首次 ruff 检出测试导入顺序，已修正。三份 Python 文件最终 ruff check 与 format --check 通过。
- **待接线、待合并、待实测。** 2dbad0c 的 wb/architecture.py 第 1936 至 1967 行之间，集成在保留稿绑定后按权限调用 layout_transfer.inspect(run, task, text, (c, asset))，非空且同稿则以 review.transfer 供 floor_evidence。不能依赖已有 review、selected 或 journey 成功。creation.py 已按活跃资产过滤并通过 access.decision_input 给 F 前两条楼层观察。须保留原裁决和所有缺口。请集成核查真实 D 是否正确区分接件面与展示面、F 是否独立识别行走和持物证据。未改共享入口和冻结候选，未运行真实模型或全量。

### 18:57 +08:00 · 交付

实现、专项与规约提交 5e09f07ef7c5ae0b8812898949a2acbdf8ebd103，父提交 3ceeac0。仅五个布局写域文件，git diff --cached --check 通过。交集成核对共享入口，等待真实复核。

## r014 · 固定两端与宽度的跨室通行返工

### 19:13 +08:00 · 开工

本线 941f78a 独立追加，保留 r009 试合点。复用已有布局局改与两面量测，查常规宽度可达、所选宽度受阻的可动反例，以及 r008/new 已通行而物件待证的保留反例。只读已公布 r008，未访问集成树或新题。隔离证据目录 .lab/mas_design/r014/layout/。

### 19:21 +08:00 · 功能与反例

**本线改动。** LayoutTransferTrial-1 复用 layout_transfer.inspect 和 measure，未另加路径算法。原 layout_trials.repair 的一次实物动作和站位保护提取为 single_move、preserve_local。D 从有实测阻挡的当稿可写组中选择一处，也能保留或指定责任任务。E 选该组的一个预检动作。两次 Q 只查匿名作业站位。D 比较两稿完全相同的起终叶件、方向、宽度、原文与常规站位后取舍。原有约束、写域或证据不成立则退回基底，不代选。详见 spec/design/mas-layout.md。

**隔离实建，决策为脚本。** 本树 .lab/mas_design/r014/layout/ 下 probe14.py 为探查，veto14.py 生成最终 movable-adopt.json、movable-keep.json、movable-veto.json。使用本地 Blender 建造真实网格，不接远端模型。输入为两室三桌、隔断和带灯工位，首层建筑局部 ENU 米。

- 基底 f23f7c0f…，两端为 level1/room1/desk1/top1 和 level1/room2/desk1/top1。常规 0.60 米时两面均可达，拼接路程 20.2 米。D 选 0.90 米复核，起点被 divider1 阻挡，终点仍可达。两稿验收均为 0.90 米，未把 0.60 米的可达性当作宽通路证据。
- 仅可写的相关组为 divider1。模拟 E 选向南 0.70 米，朝向不变。候选 03fe9529… 仅该组叶件改变。按原 0.90 米抽查，站位从 (-4.2, 0.63) 到 (5.8, -0.07)，路径 20.3 米。原七项常规可达均保留，包括两个房间前缘及五组正面。站位允许重采样，起点常规站位 y 从 0.88 变 0.78，隔断站位随组移动。起点面在作业视图的投影从 27608 到 24869 像素，入口从 180 到 281 像素，不能由此断言人眼可见质量。
- 相同几何分别模拟 D 采纳、D 考虑站位投影代价选择 base、Q 不确认候选而拒绝。后两者保留基底，Q 否决时未进入采纳询问。拒绝改目标、降低宽度、写域撤回、受保护后代、外部 guard 拒绝和无关组移动。

**旧实跑与本轮模拟分列。** 主目录 r008/new 的事件 102 为真实 F 否决，包含工作桌台钟能否独立拿起、连续通行和展示证据缺口。retain14.py 只读已公布配方及正式资产 6cf2d509…，核对构件、路径与网格摘要。以脚本模拟 D 选工作桌至接件台，0.75 米下原稿通行 8.4 米，物件和携带仍未证实。new-base.json、new-refer.json、new-unauthorized.json 分别为 D 保留、请求建筑负责人复核和越权挪组被拒。全部保留同一资产，均未触发 E、Q 或重建。请求不表示已经被接收或解决。

**验证。** 从工作树调用主目录 .venv/Scripts/python.exe 并核对本树 wb。用 Get-Content $ev/veto14.py -Raw -Encoding utf8 | & $py - $new $ev，同法执行 retain14.py。第一次探查的脚本日志形参 key 与观察事件同名，已改测试桩为 event 并完成重放。测试导入顺序经 ruff 修正。

- python -m pytest -q -p no:cacheprovider tests/test_mas_layout_transfer_trial.py 通过 10 项，trial.log 29.30 秒。三份改动 Python 文件 ruff check、format --check 通过。
- 同参数运行 tests 下 test_use_routes.py、test_layout_trials.py、test_mas_layout_transfer.py、test_mas_layout_targets.py、test_mas_layout_anchor.py 通过 48 项，compat.log 15.93 秒。未启动全量、真实生成或封存题。

### 19:22 +08:00 · 里程碑交付，待接线、待合并、待实测

- 实现 SHA 510483ff2d8d23bc59d1a3e89b4ead4fb30deb22，仅五个布局写域文件。可退回点 941f78a，保持 r009 已锁的只读接口与试合历史。
- 生产入口为 wb/layout_transfer_trial.py 的 rehearse。最小接线由集成在首层仍能独立重建且有写权时用一次 rehearse 取代一次 layout_transfer.inspect，传入同稿四元组、study、可写组、已保护路径、职责映射、realize 与 guard。只发布返回的保留稿和同稿 transfer。若接受试稿，须同步重绑配方和所有既有交付验收。无复核条件继续使用原只读接口。
- 专项 10 项和兼容 48 项通过。实建保留 7/7 常规可达项，0.90 米同宽试移闭环以及 D 主动保留、Q 否决均有隔离记录。未验证共享入口接线、真实 D/E/Q/F 决策、正式端到端保存重开或携带动作。未更改共享代码。停止扩项，保持分支稳定等待审阅。
