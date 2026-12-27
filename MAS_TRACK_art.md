# 场景美术与整体构图

## r006 · 待接线、待合并

2026-12-26 15:42 +08:00。独立工作树 ca2c，mas/art 自 312ec77 建立，初始干净。已核实主目录虚拟环境导入本工作树 wb。

先回看 r004 三组入口、使用面及室内和事件，再验证自主选目标、盲看、比较构图意图、单项提案、执行方答复、原机位复看与退回。只协调体验和主次，不代执行方设计，不改共用入口。真机和合并候选由集成验证。证据放本工作树 .lab/mas_design/r006/art/。

### 15:45 +08:00 · 回看与接口

- 只读主目录 `.lab/mas_design/r004/{w4,new,verification/new}/` 下 `arrival/portal.png`、`station/entry.png`、`arrival/room{1,2}.png`（各取主室）、`use/`、`events.json`、`access.json`。以下是人工回看，非新一轮模型判断。
- w4 的主室中轴止于架，近景两侧相近的台面反复出现。使用面 `level1-room1-workbench1` 才清楚分出器具与板件。content_trial.diagnosis 保留已有内容，layout_trial.decision 采用 B。近看能用与入口能分清工序是两件事，不把后者强加为硬约束。
- new 的 `level1-room1-reception1` 在门外左窗可见，入室画面主要是后窗与两侧桌椅。layout_trial.refer 记录 pair3 被自身座椅阻挡，整体移动两次未修通。handoff_rollback 后 F 未确认桌上内容与通行，留草稿。主次改变无法补齐内容。
- verification/new 橱窗与后柜彩罐重复，`level1-room2-pair1` 前桌仍空。content_trial.diagnosis 指出承载错配，4 次 invalid 后 declined，handoff_rollback 和 F 方位、内容否决均保留。不可将背景物归给前桌。
- 调度器对已确认修改会注入上下文，须跳过盲辨。Sight-1 支持匿名 ID 和目标单独投影，Access-1、movement、floor_review 支持单组平移、邻组与楼层复验。本地已用隔离 Blender 试建三室测试夹具，6 处原通行抽样可达。计划先落地 C → Q → C → E → Q → C，拒绝和保留为正常终点。
### 15:52 +08:00 · 阶段验证

- 新增 ArtReview-1 的设计协调与匿名观察。首次 13 项专项测试通过，未调用用户模型。已追加源稿变化、受保护叶件及原站位消失的反例，重测中。
- 本树 `.lab/mas_design/r006/art/r004.json` 为旧 WIR 只读重投影。逐项核对旧 views.json 的 sourceHash，按世界变换逆矩阵转到建筑局部 ENU，沿用原眼点、朝向与 HFOV，以 Sight-1 不透明投影、420 px 宽复测。仅测量，匿名回复为模拟未知。下列数对为可见像素 / 独立投影像素，不能与基准分辨率混用。
- w4 一号工作台在 portal 为 110/725，station/entry 为 0/0，room1 为 174/368，二号台遮 194，原站位为 40554/40554。Access-1 未开放该室平移。
- new 接待台在 portal 为 877/877，station/entry 和 room1 均为 0/0，原站位为 48920/48920。0/0 表示无画内投影。
- verification/new 首组小桌在 portal 为 241/723，station/entry 为 3908/3908，room2 为 5759/5759，原站位为 16293/16293。整组可见不能证明桌上有内容。

### 15:59 +08:00 · 复看和交接

ArtReview-1 现有一个可执行的首层单组移位交接。入口 `wb.art_review.inspect` 复用 Scheduler、Sight-1、Access-1、movement、component_edit、floor_review 与建筑实建。已写 `spec/design/mas-art.md`。集成请求为 layout 定稿之后、首层审核之前按能力开关调用，保护 checkpoint，保留后续复核。lighting 仅从最终几何重新取样。资产、路径、配方、相机、光材或呈现条件改变则旧证据失效。禁止用本轮观察给其他版本背书。

本树 `.lab/mas_design/r006/art/` 留存以下隔离证据。角色回复全为模拟，网格由 Blender 4.5.18 LTS 实建，PNG 与遮挡、通行、路径差分来自实际工具。未调用用户模型，未启动应用，未跑全量。

- `recheck.json` 记录真实调度器 C → Q×2 → C 补看 → Q → C 比案 → E → Q×3 → C → F 与模拟采用。用户夹具原话要求能看清桌面，偏轴与近看桌边是两种自拟意图。模拟 E 接受向西 0.45 m，19 件变化均在 `level1/room3/meeting1` 内，网格 b497433b → d7ad24e9。原 6 处 0.60 m 方形通行抽样都保留，原站位 x=4.3 m 复看，不跟随新抽样 x=3.9 m。用 overrides 恢复配方后逐件无差异，尚非应用保存重开。
- `probe-before/after-0.png`（分别为 probe-before-0.png 和 probe-after-0.png）为室门。组投影右边界 268 → 240 px，右侧留空增大属于自拟构图。桌面 top1 为 1161 → 1163 px。盲看模拟点由 top1 落到 folio4，不能据此断言真实用户首读改善。
- 1 号为原站位补看。整组 27275 → 29849 px，top1 为 10180 → 14603 px，但 backrest1 从 1513 降到 0，seat1 从 1803 降到 136，左缘裁切。模拟 C 的采用不等于这些损失可忽略。实测逐件 loss、原话 hardReview、局损 lossReview、意图取舍及 F 独立判断分列。
- **2 号 east 是失败机位，不能支持采用。** 墙和门框前后遮住目标全部投影（2499 → 2862 px），实见均为 0，变色 0，图像摘要相同 c4cbfd7c，canSupport=false。原失败视角仍参与复看。模型可请求一个相关补充角度或拒绝，补看失败或仍无两处有效观察则保留原稿。六张 probe 图与 `art-t1-*.png`、回执摘要逐张核同。before-v1、before-v2、supplement-v1 依次为 0、2、1，after-v1、v2、v3 同序。
- `decline.json` 为 C 拒绝补看，`reject.json` 为 E 拒收，两者均保留 b497433b。无图模式只使用匿名测量。专项测试另覆盖反提、源过期、选区越界、已确认修改、原站位丢失、设计退稿和 F 否决。

验证使用主目录虚拟环境的 python.exe，工作目录为独立树，测试无用户配置。执行命令与结果如下。

- `python -B -m pytest -q tests/test_mas_art_review.py --tb=short` 19 passed，118.64 s，见 `tests-views.txt`。
- `python -B -m pytest -q tests/test_access.py::test_measured_shift_cannot_escape_group_or_room tests/test_access.py::test_recheck_has_same_goal_width_and_never_loses_other_reachable_stations tests/test_floor_review.py::test_depth_mask_attributes_nearest_blocker_and_excludes_out_of_frame tests/test_floor_review.py::test_query_must_bind_an_actual_group_and_original_text tests/test_floor_review.py::test_revision_scope_preserves_bounds_ids_and_original` 5 passed，6.93 s，见 `compatibility.txt`。
- `ruff check` 与 `ruff format --check` 针对本线三个 Python 文件通过。

状态为待接线、待合并。能力仅覆盖局部不透明网格、单组平移和相同机位复核。可见像素数不能替代用户硬约束验收。下一步由集成在合并候选接线，按原基准与未见新题核实真实模型触发、拒绝、返工、最终保留、重开及局改。未实测项均待验。

### 16:00 +08:00 · 本地提交

代码、专项测试及规约提交 `c3fbbae`。分支 `mas/art` 仅增加本线文件。记录单独提交，未推送，待审阅复核。

## r007 · 待接线、待合并

2026-12-26 16:19 +08:00。独立工作树 ca2c，mas/art 自冻结的 95fd7b3 向前追加。确认 Git 初始干净和主目录虚拟环境导入本树 wb。复查 r006 的 art-t1 原图、补看和两幅试稿。偏轴后近站位只见局部，首读与整体可见性有别。原接口只过滤传入的 protected，且只对 C 选中的站位做精确复验，无法证明 D 已选使用面和原站位仍然成立。

计划绑定 layout_followup.follow 本次返回的 selection 和 checkpoint、受保护叶件、D 原站位与整体视角。E 可带理由放弃、反提或请求责任方。以原稿和真实局改实物对照，保留失败回执，不重选布局、不自动居中。证据置本树 .lab/mas_design/r007/art/。应用接线与真机仍由集成处理。

### 16:30 +08:00 · 离线对照

- 新增 ArtLayout-1。以 D 最后保留的实建稿为起点，对照 selection、checkpoint、实物资产及原活动站位。复用 layout_followup.protect、use_routes 和 Sight-1。组、受保护叶件和原活动机位不许替换。入口与室门从有到无、原工作面不可见、保护叶件变化时，候选不能进入采用。部分可见性变化交 C 与 F 判读。
- ArtReview-2 的 E 可带理由反提、拒绝或向 layout、lighting 请求复议。受保护组可进入复议，不能执行直接移动。请求只记录在 referral 事件，交接与授权由集成串行处理。原证明失效时不写入试稿，返回调用方传入的原元组，记录 rollback。调用方需要取最后有效的 checked 复验，不得把退回动作当成原稿已重新通过。
- 本树 `.lab/mas_design/r007/art/negative.json` 记录两项离线对照。合成三角形遮挡从近端移至入口后，原活动相机目标像素 8001 → 16129，但入口 1795 → 0，被退回。三室夹具使用面前放置一个合成障碍，原站位 [-5.4, -0.42] m 被占，仍有 [-5.8, -0.42] m 可达，精确原站位检查拒绝替换。两例分别是光栅和几何反例，不是用户模型结果。
- 首次 `python -B -m pytest -q tests/test_mas_art_constraints.py --tb=short -x` 14 passed，126.43 s，见 tests-guard.txt。再补充缺保护组和错对象对反例。旧接口 `python -B -m pytest -q tests/test_mas_art_review.py --tb=short` 19 passed，199.18 s，见 tests-compat.txt。

### 16:32 +08:00 · 本地提交和集成交接

代码、测试及规约提交 `88d1528`，直接父提交为冻结的 r006 `95fd7b3`。未改共享入口。新增关键字参数 selection、checkpoint，接线位置与回退顺序见 `spec/design/mas-art.md`。已有布局选择时应同时传入最后一次 layout_followup.follow 的两项输出，仅传 protected 不能验证整份布局证明。

- `python -B -m pytest -q tests/test_mas_art_constraints.py --tb=short` 16 passed，152.87 s，见本树 `.lab/mas_design/r007/art/tests-final.txt`。另有前述 19 项兼容测试。Ruff check、format --check 和 git diff --check 通过。
- `validated.json` 存真实布局接口的三室测试夹具、选择数据、检查点与模拟角色回执。Blender 4.5.18 LTS 隔离实建。D 的保护组为 level1/room1/desk1，原工作面 top1，原站位 [-5.4, -0.42] m。模拟 E 将另一室的 meeting1 西移 0.45 m。网格 b497433b → d7ad24e9，9 个保护叶件摘要 6fe60fe4 不变。入口对着其他房间，工作面原先不可见且前后均为 0 px，不能给改案背书。室门 1402 px、原活动站位 27232 px 均保持，三组对照图摘要一致。独立核对了 10 张 PNG 与事件摘要。
- `referral.json` 额外保护 meeting1/top1。模拟 E 向 layout 提问，记录理由与选区，未执行，保留 b497433b。未发送外部消息。通过条件是保护与回执流程按实物生效，不能据此判定偏轴构图更优。
- 尚未验证合并候选的真实模型触发、对象对收益重测、新题、整题基准、保存重开与光材衔接。当前基线无新版布局对象对工具，依赖集成端既有 layout_followup.protect 复测，没有复测结果时拒收。下一步由集成在 r007 候选内接线并验证。无全量、无用户模型调用、未推送。

## r008 · 待合并、待接线与真机验证

2026-12-26 16:43 +08:00。独立工作树 ca2c 的 mas/art 从冻结的 ba20122 向前追加。初始工作区干净，已核实主目录虚拟环境导入当前树 wb。主目录 r006 正式证据只读。计划按实物绑定、机位预查、互补观察与缺件转交开展，保持两处有效目标证据的下限。

- w4 原 art_review 选 level1/room2/workbench1。threshold 独立投影 334 px，全部被门体遮住。passage 为 0/0。补看实见 43437 px，原匿名回执命中 toolGrip1。
- new 原选 level1/room1/reception1。passage 与 level1/room2/archive1 的目标独立投影均为 0。补看柜台组实见 48920 px，命中 shade1，组内只见灯和纸状物等，原 F 未确认用户要求的双筒望远镜。柜台可见不代表其上的特定物件存在。
- 原始事件中 before.views 还包含了事后补看的机位，源于对同一字典原地追加。应保留不同阶段的独立快照。旧稿与新回放分开记录。
- 16:57 +08:00。已实现 ArtReview-3。首读前可以核对目标、从投影和遮挡记录自主挑选互补机位，缺件可向 content 或 handoff 提问，工具不自动代选或调用责任方。原入口重新取证独立于补看。
- 本树 `.lab/mas_design/r008/art/` 保存 w4 和 new 的原回执摘录（*-original-events.json）、承载组投影（*-carrier.json）及离线角色模拟（*-replay.json）。用原 recipe 和 attach 前网格复原，核对 cellsHash、designHash、assetHash 与各三张原观察图摘要一致。只在图像摘要相同时复用原近景 Q 回答作对照，其余选择和新增读图均为手工模拟。
- w4-targets.json 的三个叶件是隔离试验手选的 knifeBlade1、toolGrip1、workpiece1。west 虽然整组可见 1943 px，刀身完全不可见，不能支持提案。近景与从 workbench3 站位回望对应实见 5196 和 438 px，三件都可见。模拟 C 仍选择保留原稿，补看不能替代入口证据。new 只查到承载组的 11 个叶件，无指定器具的结构依据。模拟 C 提交 content 转交请求，未调用 Q 或 E，没有改动实物。

### r008 交付记录

2026-12-26 16:59 +08:00。代码与规约提交 a825c78，基线 ba20122。首层 `art_review.inspect` 调用签名和 ArtLayout-1 不变。选镜头前由 C 先定目标范围并检查当前实物，整组与必要叶件的证据分开。须有两个不同眼点的有效目标观察才允许提案。原来有效的入口在试稿失去证据即退回，未选作近景的入口也检查。未改布局、光材和内容执行器。

- `python -B -m pytest -q tests/test_mas_art_review.py tests/test_mas_art_constraints.py -x --tb=short` 35 passed，442.58 s，见 tests-compat.txt。含隔离 Blender 实建、原站位、受保护对象、局改和重开验证。角色模拟。
- `python -B -m pytest -q tests/test_mas_art_survey.py --tb=short` 10 passed，2.09 s，见 tests-survey-10.txt。首次对照的侧向眼点中心落在背景，按预期判 unlocated，初始失败保留在 tests-survey.txt。后将正例镜头对准合成叶件。覆盖缺组、缺件、跨组冒用、视野外、全遮、局部丢失、同站位不同朝向、两处补看与原记录隔离、近景仍见但原入口丢失。新增试稿用合成面片执行平移，走真实 raster 和模拟 C/Q/E，不计作 Blender 实建。Ruff check、format --check 和 git diff --check 通过。
- `.lab/mas_design/r008/art/comparison.json` 汇总 r006 两份真实回执与 r008 隔离对照。两例各三张原图、原稿与回放资产一致，两例保留原稿。角色自行选择必要叶件的语义可靠性、是否能主动补看和转交仍需真机验证。noProjection 可能出画或被裁切，像素存在不证明辨识成功。未按题材自动选物、移动或判胜。
- 申请集成按规约在 layout 保留稿之后、首层复核之前沿用调用点，已有选稿须传同稿 selection 和 checkpoint。原稿证据过期重新取证。若需实际分发 `referral.kind=unbound`，须按源稿摘要核对当次 content 或 handoff 责任方并重新授权。当前只记录请求。由集成观察合并候选原基准与新题的角色触发、拒绝、耗时和真实保留结果。本轮未接入共享文件、未调真实模型、未跑全量、未推送。

## r009 · 待合并、待集成实测

2026-12-26 17:08 +08:00，mas/art 独立工作树 ca2c，初始干净，主目录虚拟环境已核实导入本树 wb。r007 集成候选已交精确提交 392e31d。本轮在其后独立追加，只核对 C 的活动使用面、跨室证据和冲突交接，不重做站位测量、布局或基准出图。

- r006/w4/paired.png 最后一行取 station/views.json 的 level1/room1 材料库。原 D 选择 refer 且 room 为空，证据脚本 views.py 在无有效 layout 房间时用了最大面积。原 C 的 goal 实际选的是 level1/room2/workbench1，制作区还有另外三台，两个房间都有同序号同工序的台。大房间图不能充当 C 的活动证据。保留正式图，另做原资产的隔离对照。
- 17:16 +08:00。ArtReview-4 沿用 inspect、Activity-1、Sight-1 和当前站位。C 自定用户动作、主组、可选次要组、首要叶件与使用面。近处可见而入口失效时可以保留原稿，向责任方提出带实物路径、原机位、遮挡者、保留条件和复测要求的问题。只记事件，未实际分发。原调用方和 group、parts 路径保留。
- 本树 `.lab/mas_design/r009/art/` 下 original.json 取自只读 r006/w4 的原事件、D 的选择、station 记录和 C 草稿实物清单。重建 C 当时的 eea1b43f 资产并核对原稿配方、构件和三张原观察图摘要。foreign.json 模拟将制作台的动作绑定到材料库同名台的 top1，选镜头前退回。conflict.json 在同一草稿上手选制作区裁切台为主、材料库台为次，原近景 Q 回执只在摘要相同时沿用，其余回复均模拟。
- 制作台近景与同室另一台站位回望，首要刀身分别 113、22 px，台面所属叶件分别 22003、2430 px。两个首读点命中工具握柄。材料库同名台机位看不到制作区目标，west 能见部分内容但看不到刀身。入口外整组 334 px 投影和含台面的必要件 46 px 投影均被门体全遮，入门无画内投影。此前 r008 不含台面的三个叶件单独投影为零。不能据此说刀身在门体后，亦不能把朝南要求改写成必须从门外看见操作。模拟 C 交 layout 问题并保留，未请求 E。
- 随后用 ProjectFile.read 只读打开 r006/w4/project。saved.json 与 saved-*.png 是从最终资产 366d77b3 独立重新绑定并复测所得。WIR 内容 a85b3056 与 station/views.json 和 room-check.json 一致。保存稿仍是制作区四台、库房一台。原门外、入门、西望、制作区正面、另一工位回望和库房同名台共六处，机位参数及 Sight-1 图像分别与草稿诊断一致。仅说明固定不透明投影一致，不能推断最终灯光或平台效果。保留原基准图。

### r009 交付记录

2026-12-26 17:18 +08:00。代码与规约 c224627，起点 392e31d。新增活动接口与反例，既有测量、布局、入口与出图脚本未改。

- `python -B -m pytest -q tests/test_mas_art_activity.py tests/test_mas_art_survey.py tests/test_mas_art_review.py::test_real_shift_anonymous_views_and_wir_override_round_trip tests/test_mas_art_constraints.py::test_preserves_d_focus_and_original_stand_through_actual_build -x --tb=short` 24 passed，165.05 s，见 tests-activity.txt。含 12 项活动用例、10 项观察用例以及局改重开和 D 站位保护。单独跑过其中一项隔离 Blender 讨论桌平移，验证前后同路径接触面和新边界传入 F，见 activity-shift.txt，不重复计数。Ruff check、format --check 和 git diff --check 通过。
- 集成若增补活动对照图，建议读取 `art_review` 的 activity 中 room、path、surfacePaths 和原站位。先在最终资产复核绑定，有变更则重测。无有效绑定时注明通用视图，不能回退为最大房间代证。入口冲突由集成核对当次源稿后按 `referral.kind=entryConflict` 询问相应责任方。保持这是问题记录，不授权改案。
- 工具验证路径归属及可见性，无法判断 C 对活动语义的理解一定正确。可达站位也不证明手能接触实物。尚待合并候选检验真实模型是否选择 activity、能否自主选对主次与使用面，以及实际转交和返工结果。未调用真实服务，未跑全量，未推送。

## r010 · 接口已核对，待集成复核

2026-12-26 17:33 +08:00。独立工作树 ca2c 的 mas/art，起点 dcf1caf，初始干净。核对本树 wb 导入以及 dd276ea、5e28447 对应的只读记录。限定美术发出方接口验证，区分真实原始证据、同题离线回执和模拟并存问题，不改共享入口或追加调度。
- 17:37 +08:00。从三份冻结提交只读核对源代码、规约与对应 r009 隔离回执。w4 三线指向 level1/room2/workbench1/top1。C 的 entryConflict 为挂接前 eea1b43f，使用位置 [-5.1,-4.02] m。外观 w4-receipt.json 针对挂接后 366d77b3，正街窗 2 台面 38 px，原 advice 为 uncertain，无 D 问题。布局 classroom.json 指向保存稿的分区与构件表，按同一站位核对，未提供网格摘要或 D 选稿授权。三者单凭路径不能互相回签。
- 本树 `.lab/mas_design/r010/art/real-r006.json` 为原真实生成的只读摘录，核实两题各三张原观察图摘要。w4 是入口朝南，门外可见为设计假设。原门外及入门组实见均为 0，近景 43437 px 命中握柄。new 明确要求进门看见双筒望远镜，入门 0，库房 0，补看柜台组 48920 px 命中灯罩。两题原 art 都已回退。原首层复核对 w4 制作区判 supported、对材料库判 uncertain，new 柜台活动未获确认。
- new-control.json 另从最终 WIR 资产 aad2a479 复核柜台组，三处机位像素与原稿相符，补看台面 29329 px。外观的另一洞口 602 px、其中台面 66 px 和模拟 D 的 recheck 属于室外另一个问题。不能将柜台或灯罩作为望远镜，r008 模拟未绑定转交保持独立。

### r010 双问题隔离对照与交付

2026-12-26 17:39 +08:00。从 dcf1caf 追加规约与日志。未发现须修改生产逻辑的可复现缺陷。检查范围限发出方，没有新流程、共享入口变更或生产代码提交。

- 在本树 `.lab/mas_design/r010/art/` 执行离线核对。art_interface.py 和 art_control.py 经主目录虚拟环境的 `python -B -` 从本树读入，参数依次为 facade、layout、art 的 r009 证据目录，主目录 r006 与本树 r010/art 输出目录。只读调用 git show 从 dd276ea 和 5e28447 提取既有回执校验函数，以隔离输入执行，未导入其他树的 wb。初版对照脚本误将 evidence.target 对象与路径串直接比较，另一次将元组机位与 JSON 数组直接比较。改用 target.path 和规范化机位后逐项通过，未改任何源证据。
- art-saved-replay.json 在保存稿 366d77b3 上重新执行本树 inspect。模拟 C，Q 仅在图像摘要相同时回放。门外必要叶件含台面的 46 px 独立投影全遮，入门 0/0。两处补看实见 27199 与 2876 px，刀身 113 与 22 px，台面 22003 与 2430 px。保留原稿，未调用 E。与真实 r006 原组观察分列。
- simultaneous.json 并列同稿 C 向 layout 提出的入口关系问题，以及模拟外观 E 另引正街 window1 的整组 112 px 询问 D。台面只有 31 px。冻结的外观校验器接受整组引用，拒绝用 31 代替 112。模拟外观回签 uncertain，C 问题仍无回签。实际 w4 原外观脚本没有提问。两者都不能关闭布局原有的边界问题，ref 为 cbab5eabc64d3004，按既有 owner 由 t2 追溯 t4。这里没有跨板块真实调度、回签或授权。
- 缺少接触面时只记录 unbound 并 keep，跨室冒用 top1 在选镜头前 rollback，模拟 C 提问过程中资产变化则在发出前 rollback。引用过期 ref、混用带路径和不带路径的构件摘要均被拒绝。共享范围、回签主体与即时失效条件见规约 r010。
- `python -B -m pytest -q -p no:cacheprovider tests/test_mas_art_activity.py tests/test_mas_art_survey.py -k 'not real_build' --tb=short` 21 passed，1 deselected，2.77 s，见 tests.txt。按本轮接口范围未重跑 Blender 实建。git diff --check 通过。
- 后续由集成核对实际候选的事件关联及回签权限，尚未验证真实模型同时发问或实际交接。未调真实模型、未跑全量、未推送。继续保留 dcf1caf 为生产代码交付点。

## r011 · 待合并、待接线及实测

2026-12-26 17:58 +08:00。独立工作树 ca2c 的 mas/art，干净基线 ec40d67。核对主环境导入本树 wb。只读 r007/check-1751.md 及公布的 w5、new。两题实跑为 ArtReview-3，当前树已有 ArtReview-4。W5 @8cff6f3 有原话与整体阅读意图，误把房间当作实物组，观察前撤回。new @3dd44ba 正确定位入口的接样柜台，实际回执已将无法绑定的目标交 content 并保留原稿。拟只对可定位房间的无效地址给 C 一次纠正，保留整体意图及未证范围，缺件和镜头失败分开。
- 18:07 +08:00。ArtReview-5。C 在真实房间误作组且原话范围有效时可一次改选，以同室一个实物组、必要叶件和原话子句为依据，明确全局目标仍未证明的部分。上一阶段已有效时不追加调用。纠正阶段禁重试，重复、越室、改目标、换叶件和过期回执停止。源稿相同的串行重复调用按事件去重。缺失问题单独给出待接收的 handoff，未改共享调用方。
- 本树 `.lab/mas_design/r011/art/` 下 w5-original.json、new-original.json 摘录真实输入与原事件。按两题原 recipe、mesh 和 slots 独立重建 5940ec53、3b5b6027，分别核对任务、实物组清单、用户全文、资产、构件和设计摘要。看过原入门与近景图，W5 的原美术流程在取图前停止。没有使用旧图补成原美术的通过结果。
- w5-recover.json 保留原 C 整体意图。隔离模拟从原房间 16 个实物组中手选西侧第一台，绑定 planeBody1、workpiece1 与 top1。两次 Q 均为人工模拟。西望这三件共实见 247 px，首读定位 handle1，未命中必要件。近处共实见 28943 px，定位 planeBody1。原入口零投影仍保留，不能判为缺件。单台不能证明六台分工、通道和照明，模拟 C 选择 keep，未委派 E。w5-repeat.json 和 w5-stale.json 分别重复房间和模拟源稿变化，均一次纠正后退回，无再次请求。所有回放再用相同输入调用均记 skip。
- new-missing.json 直接沿用原 C 两次回复，核对 11 个实际叶件和原入口承载组投影相同。门外实见 718 px，入门无画内投影，均不能证明台上的双管和提手。已绑定组，不触发选区纠正。向 audit 输出一个 owner=content、status=pending 的问题，未实际派发、未移位，未用相邻册页代证。

### r011 交付记录

2026-12-26 18:09 +08:00。代码与规约 d6020ba，基线 ec40d67。复用原调用链，活动使用面、首读匿名、受保护布局与原视角验收规则保留。

- `python -B -m pytest -q -p no:cacheprovider tests/test_mas_art_survey.py tests/test_mas_art_activity.py tests/test_mas_art_review.py::test_real_shift_anonymous_views_and_wir_override_round_trip tests/test_mas_art_constraints.py::test_preserves_d_focus_and_original_stand_through_actual_build -x --tb=short` 37 passed，242.81 s，见 tests.txt。此前快速子集 33 项不累加。覆盖同室纠正、跨室借件、无效重复、截断、目标偷换、证据快照隔离、缺件与观察失败、原调用兼容和隔离 Blender 实建。Ruff check、format --check、git diff --check 通过。
- 另在隔离讨论室夹具重跑 RoomActivityReplay，留 shift.json 和四张同机位前后图。模拟 C 将房间纠正为 meeting1、top1，模拟 E 自选 [-0.45,0] m，Blender 真实实建 b497433b 到 d7ad24e9。请求、回执与采用凭据 195cfed10dcc91d1 一致，模拟 F 同意。室门与近景变化 8737、28626 px。室门的模拟首读定位从台面变为册页，右侧留空，近看一张椅背消失。该项只验证可执行性和损失记录，不代表美术效果提升。与两道原题隔离。
- 最小接线为现有 architecture 调用处传本轮独立 `audit={}` 对象，授权复核后读取该对象的 handoff。按 attempt、源、责任域和 owner 核实后一次交付，另记接收、拒绝或改作，不覆盖既有布局或内容问题。未提供该参数时沿用原入口和事件。此分支没有改共享入口，没有实际发给负责人。工具只能核验引用、路径与必要叶件，无法替代角色判断活动语义或全场质量。
- 后续请集成在授权候选中验证真实 C 是否主动纠正或转交、实际接收及原稿保留。本轮未调用真实模型，未跑整套回归，未查封存题，未推送。

## r012 · 待合并、待实测

2026-12-26 18:23 +08:00。独立工作树 ca2c，mas/art 初始干净，核实本树 wb，r008 试合冻结 9122b09。核对 r011/art/shift.json 及两处同机位图。旧模拟 C 按右边留空采用，未逐项说明椅背损失。模拟 F 只有 pass 和空 issues。室门处桌面可见 1161 → 1163 px，首读定位从 top1 变为 folio4，近处 backrest1 从 1513 变 0。原判据只能证明移位发生，不能证实设计目标改善。本轮只复用 C/F 既有阶段和同机位观察，核实主收益、使用面与原可见次要叶件的损失。

### r012 对照与复核

2026-12-26 18:38 +08:00。本树 `.lab/mas_design/r012/art/`，均为隔离证据。入口仍是建筑 E 经 art_review.inspect 调 Scheduler.ask。所有角色用模拟回复，未调用真实模型。沿用既有 ticket、E 一次试移、Q 同机位复看、C 比较与 F 复核，未向布局或外观追加派单。工具只核对 C 自选目标及代价，不选构图。

- **原讨论室**。读 r011 的 shift.json 与四张同机位图。按原配方在隔离 Blender 实建，再依 E 原实参 `[-0.45,0]` m 试移，核实 base.json 和 trial.json 的资产摘要分别与原稿 b497433b 和试稿 d7ad24e9 完整一致。回放以这两份实物替代重复建造，原 Q 只按图片哈希复用，重发本次 ticket 给模拟 E。原图门口与使用面变色 8737、28626 px。室门原假设是椅背挡桌面，实际指定 backrest1 遮挡 0 → 0 px，台面单件投影 1423 → 1425 px，实见 1161 → 1163 px，总遮挡仍为 262 px。原 Q 首读从 top1 转向 folio4。近景台面实见 10180 → 14603 px，不能替室门证明主收益。
- **次要活动**。近景 backrest1 实见 1513 → 0 px，实物仍绑定，全部落在取景下边界之外，无法继续从原位置看清这一处椅背。室门 chair4、leg1、seat4 都降为零，单独投影仍为 475、843、188 px，属遮挡。不能据此认定删椅、失去实体座位或改善讨论体验。另选次要组原本两处都不可见，不声称保障了那里的使用。
- **原 Q 回执下的三项反例**。voluntary.json 模拟 C 在看到同机位测量后主动保留原稿。old.json 原先无主收益声明、unsupported.json 指定原本没有挡住桌面的椅背，C 坚持采用均被退回，不再请 F 或 E 补答。原 r011 的 F 仅给通过与空问题，未逐项核实损失。
- **同一实物的回执对照**。positive.json 刻意将模拟 Q 首读换成从纸张到台面，用于验证两份完整复核可以采用。bareF.json 只有通过与空问题、lossF.json 把出画写成缺件，两者都退回。这一组没有沿用原 Q 的首读，不计为讨论室实际改善。
- **另一用途**。display-*.json 是独立展板夹具，以合成面片和真实 Sight-1 投影复核遮挡。模拟 E 东移 0.62 m 后正面指定遮挡 1221 → 0 px，标记实见 6348 → 7569 px，模拟 C 与 F 通过可采用。相同几何条件下 F 对侧向操作仍有疑点可否决，只有裸通过也回滚。东移 0.04 m 遮挡反增至 1406 px，模拟 C 可直接放弃，谎报改善仍被退回。此例未使用 Blender，不能证明操作面可达或真实可读性。

### r012 交付记录

2026-12-26 18:38 +08:00。代码与规约 244bc8b，基线 9122b09，ArtReview-6，WIR-C2，建筑局部 ENU m，水平视场 °，左上原点 px。原流程仅增加声明与复核数据。无公共接线变化，保留原 audit。集成按同一 ticket 查看 proposal、delta.gain、delta.gone、compare、verify 与终点。原版 pass 与空 issues 不足以采纳，旧 canSupport 不能复用。

- `python -B -m pytest -q -p no:cacheprovider tests/test_mas_art_gain.py tests/test_mas_art_survey.py --tb=short -x` 35 passed，2.51 s，tests-gain.txt。覆盖同机位主收益、失去焦点、遮挡与出画、错报删除、无图与误指邻件、补看和旧观察约束。
- `python -B -m pytest -q -p no:cacheprovider tests/test_mas_art_review.py::test_real_shift_anonymous_views_and_wir_override_round_trip tests/test_mas_art_activity.py::test_activity_keeps_exact_surface_identity_across_real_build tests/test_mas_art_constraints.py::test_preserves_d_focus_and_original_stand_through_actual_build tests/test_mas_art_review.py::test_original_is_returned_after_comparison_or_independent_veto --tb=short` 6 passed，64.29 s，tests-build-final.txt。补足焦点缺件保护及原讨论室出画、遮挡和两份回执断言后又单跑第一项，1 passed，11.58 s，tests-room.txt。累计 41 项，不重复计数。五份改动 Python 的 Ruff check、format --check 及 git diff --check 通过。
- 局限为仅测已声明目标和已选机位，不透明投影、单次匿名定位与文字完整性不能证明实际审美和功能。次要组只检查整体可见性，焦点组逐叶件核对。待集成在授权候选验证真实角色能否自行定义收益、主动放弃无证据试稿、逐项权衡损失及最终留存。未跑全套回归，未访问封存题，未改共享入口，未推送。

## r013 · 待合并、待实测

2026-12-26 18:49 +08:00。基线 b0e47f7，工作树 ca2c / mas/art 干净，已核对本树 wb。只读 r008 的 new 与 w1 已公布实跑、候选 2dbad0c。new 的 available 为空，useViews 仍列出缺 cog2 的回望机位。W1 在近景提议调整同组构件关系，workbench1 并不在可移动清单。已看两题进门、近景和另一机位，原回执均回退。本轮目标是按权限和机位证据收窄 C 的可选项，保留原观察和选择理由。只通过现有接口转交有实际依据的遮挡问题，不替物件责任方改稿。

### r013 交付记录

2026-12-26 18:57 +08:00。代码与规约 0c04d31，基线 b0e47f7。ArtReview-7 使用 WIR-C2 原网格，建筑局部 ENU m，水平视场 °，左上原点 px。保留两处有效眼点和适用的同室使用面条件。补看只列能完成该组合的候选。按机位分别列出可试移、仅复议和只读范围。无合法选项时原 C 调用改为 limits，可保留或凭据转交。组内解除遮挡不能用整组平移代办。

#### r008 真实首跑，只读

- 主目录 `.lab/mas_design/r008/new/`，2dbad0c，ArtReview-5，资产 6cf2d509。事件序号从 1 计，60 before，61 recheck，62 rollback。请求 needed=1、available 为空，useViews 却含缺 cog2 的 toward:level1/room1/locker1。原 C 以 833 px 作为理由申请该机位。近景只有部分必要叶件可见，室门虽有完整投影，不能代替有效的同室操作站位。
- 同目录 w1，资产 6a6faff3，36 before，37 proposal，38 rollback。C 希望调整 piecePart1 和皮料、工具间的前后关系，填入整个 workbench1。清单中只有另一室两组可移动，两者均未出现在有效视角。本室 access.movable 为空，工作台在此编辑接口只读，不能推断其他编辑器也禁止调整。两次实跑均未采用改动。原入门与两处诊断图保留在对应场景目录。

#### r013 隔离复测与反例

本树 `.lab/mas_design/r013/art/{new,w1}/`。original.json 为旧事件与末次请求摘录。按原 realized 的 recipe、slots 重建构件索引，加载 mesh，核对项目基线、任务、资产、构件及设计摘要。按图片摘要用原 Q 回复，复算全部探测、两张观察及每件可见量，与原记录规范化比较一致。measured.json 为逐件独立测量，包含视锥、投影、实见和遮挡者。只在隔离回放缓存完全相同的几何、颜色、分辨率与相机栅格。

- new 的近景 handle3 投影 189 px，全被 top1 挡住。表盘在桌面上方，原选提手高 0.560 至 0.602 m，case3 高 0.425 至 0.685 m，桌面高 1.020 至 1.110 m。存在活动错绑疑点，不能据此说台钟可拿起或确定其缺失。保留原失败观察，C 可请求物件负责人核实身份。活动上下文和交接已有实测 partBoxesM。
- w1 的 piecePart1 在近处挡住 top1 的 8100 px，未直接挡住所选刀片、握柄和两件 workpiece。刀片实见 80 px，被 toolGrip1 遮挡 8 px。另一处回望中 piecePart1 对台面遮挡 287 px。仅依据可复算的一对实物提问，未把常规支承关系直接判为缺陷。
- 两题 old.json 复用原末次 C 回复，均被限制在原稿。keep.json 模拟主动保留。fake.json 故意错引目标均回退。refer.json 模拟 C 提问，隔离进程只读加载 2dbad0c 的 review_signals.art 与 design_review 权限检查，原建筑任务号、模拟授权、模拟物件 E。new 回签 counter，w1 回签 accept，均 applied=false。off.json 关闭接收方权限后只记 review_referral_pending。同一次运行再次送入已登记的请求均 skip。没有重派给布局或外观，没有修改场景。旧角色已发出的数据和新模拟决定分开保存。

#### 专项与接线

- `python -B -m pytest -q -p no:cacheprovider tests/test_mas_art_options.py tests/test_mas_art_gain.py tests/test_mas_art_survey.py -x --tb=short` 43 passed，2.77 s，tests-options.txt。覆盖可补看与空集合、同眼点、站位约束、同室过滤、只读与复议、错件、混合移位和转交、同组伪解除遮挡、重复派单。首次夹具仍假设只有三件，已显式绑定额外挡片并重跑。
- `python -B -m pytest -q -p no:cacheprovider tests/test_mas_art_review.py::test_real_shift_anonymous_views_and_wir_override_round_trip tests/test_mas_art_activity.py::test_activity_keeps_exact_surface_identity_across_real_build tests/test_mas_art_constraints.py::test_preserves_d_focus_and_original_stand_through_actual_build tests/test_mas_art_review.py::test_protected_leaf_cannot_be_moved_by_selecting_its_group tests/test_mas_art_constraints.py::test_protected_leaf_allows_referral_but_never_executes --tb=short` 9 passed，71.73 s，tests-build.txt。隔离 Blender 实建和模拟角色，重复执行不累加。合计 52 项。五份 Python 改动通过 Ruff check 和 format --check，git diff --check 通过。
- 无共享接线请求。候选原入口 art_review.inspect 后沿用 review_signals.art，按当前源和授权一次读取 referral.kind=internalOcclusion，owner=content。不要再按 audit.handoff 派单。仅支持观察过的必要叶件与同组叶件的几何遮挡，不能推断对象语义。真实角色能否辨认错绑、主动保留或转交、责任方回应与最终实物是否改善，均待集成验证。未调用真实模型，未跑全套回归，未改共享入口或冻结候选，未推送。

## r014 · 待合并、待实测

2026-12-26 19:14 +08:00。基线 5a431ea，工作树 ca2c / mas/art 原先干净，核对本树 wb。r009 试合 984ded8 保持冻结。复看已公布 r008 的 W1 与 new 回执。W1 近景匿名定位命中 piecePart7，远处命中 piecePart3，不能把 piecePart1 对台面的遮挡归给刀具。new 两处均定位 cog2，所选 handle3 与 case3 在台下，另有前厅接件柜台的物件退回。沿用 r013 单次交接，根据当稿接触和首读区分视觉主次、几何遮挡与实物错认疑问，核实拒绝项不重问。仅做本线增量和隔离验证。

### r014 里程碑交付

2026-12-26 19:22 +08:00。**代码与规约 SHA 为 fa98ed6，可退回点为 5a431ea**。独立增量 ArtReview-8，沿用 WIR-C2，建筑局部 ENU m，水平视场 °，图像左上原点 px。冻结的 r009 候选 984ded8 未改动。若不接收本增量，保留 r013 原交接及已锁版本。

**生产入口与最小接线**。沿用建筑首层任务 `art_review.inspect` 的 C/propose 与匿名 Q/assess。options 增加原组三角形包围盒和上件到支承件的接触关系。C 选保留或提一项疑问，`art_attention.evidence` 按原视角核对几何遮挡、视觉主次或错认依据。只登记一个 content 转交，沿用原 `review_signals.art` 通过物件 E 复核，不增加接线或调用。复用原稿、原相机、原活动和两处有效观察要求。新增 firstReadQuestion、bindingQuestion 与 originalViews、recheck 等字段。保持 r013 的 internalOcclusion。只保留接收方待复核事项，不代改、不并行派单、不按副本重复投递。

#### r008 已公布真实证据，只读

- W1 的 workbench1 近景 Q 实际指向 piecePart7，远处文字也提到红色小物件，但定位在 piecePart3。近景 piecePart1 遮挡台面 8100 px，没有直接挡住刀片。刀片实见 80 px。原稿试移被拒。未据此认定红盒不该存在或必需移动。
- new 两处匿名定位均在 cog2，原活动首要叶件 handle3 高 0.560 至 0.602 m，使用面 top1 高 1.020 至 1.110 m。近景 handle3 的 189 px 投影被台面全挡。该处存在错绑疑问。原物件线的无效稿和交接属于前厅 reception1，后室 workbench1 为另一承载组，不复问前厅问题。

#### r014 离线原稿回放

本树 `.lab/mas_design/r014/art/{w1,new}/`。original.json 为原事件与末次请求摘录。恢复两题配方、网格、材质槽，校验任务、资产、设计、构件摘要。原 C 选区、绑定与机位沿用实跑回执。Q 按原图摘要复用。完整 probe、两处观察和逐件可见量均与原记录一致。末次 C 决定与拒绝均为模拟，未调用真实接收人。两题 refer.json 保留实际调用参数、视角、交接和模拟退回，均保留原稿。

- W1 模拟 C 选择视觉主次。piecePart7 经 piecePart6、piecePart5、piecePart2 和 piecePart3 两根立柱落到 piecePart1。该底座和 knifeBlade1 各自直接落在 top1。只请物件 E 核实底座及上部件能否作为一个整体在同台面内后退。不能保留接触、原工作位及工具操作条件时拒绝。对照近景 98eee524d0，原首读是盒壁，期望复测转向刀片并核实其可见性，另一眼点保留工具和皮料。无试改后数据。
- new 模拟 C 只请求复核取用主体的归属。对照近景 18e5be9f7d，记录齿轮对提手遮挡 0 px，台面对提手遮挡 189 px。重新确认原活动、接触与两处匿名观察后才能判断。没有拿齿轮替代台钟或要求移动桌组。
- keep.json 主动保留。fake.json 错引匿名定位、denied.json 注入同稿同组已有退回，均不转交。W1 另有 occlusion.json 谎称底座挡刀片、locked.json 保护组位置，均退回。有效交接后注入模拟拒绝，或无效美术请求被拒，再送同一运行同稿均 skip，调用数不增加。去重仅适用于同运行及可核实的历史事件。

#### 专项和未验

- `python -B -m pytest -q -p no:cacheprovider tests/test_mas_art_attention.py tests/test_mas_art_options.py tests/test_mas_art_gain.py tests/test_mas_art_survey.py -x --tb=short` 57 passed，4.39 s，tests-options.txt。修正测试盒体面朝向及断开接触时的夹具预期后通过。覆盖支承链、换机位、指错叶件、重复转交、锁定、无图推测、误认和遮挡反例。
- `python -B -m pytest -q -p no:cacheprovider tests/test_mas_art_review.py::test_real_shift_anonymous_views_and_wir_override_round_trip tests/test_mas_art_activity.py::test_activity_keeps_exact_surface_identity_across_real_build tests/test_mas_art_constraints.py::test_preserves_d_focus_and_original_stand_through_actual_build tests/test_mas_art_review.py::test_protected_leaf_cannot_be_moved_by_selecting_its_group tests/test_mas_art_constraints.py::test_protected_leaf_allows_referral_but_never_executes --tb=short` 9 passed，73.32 s，tests-build.txt。隔离 Blender 与模拟角色，合计 66 项不重计。三个 Python 文件的 Ruff check 和 format --check 及 git diff --check 通过。
- **未验**。包围盒顶底接触不证明精确支承、可拆性及实际改动权限。身份询问限于原活动主体位于使用面下方这一可核实反例。真实 C 是否选择恰当动作、物件 E 的授权回签、实际改作和改后首读均待集成验证。未访问新封存题及集成树，未调真实模型，未跑全量，未推送。交付后分支保持稳定，等待审阅。
