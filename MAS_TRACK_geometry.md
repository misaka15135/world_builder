# 几何与可编辑装配

## r005 · 待合并，真实生成待验

2026-12-26 15:26 +08:00，基线 9ca7ec1，独立工作树 c2d3，分支 mas/geometry。已核对主目录虚拟环境导入本工作树的 wb。

目标为复盘 r004/verification/diagnostic/new 两件样件，扩展通用装配能力，验证实际接触、穿插、编辑与 WIR 重开。保留 expand 与旧行语义。题材设计、模型调用、全量与合并验证不在本线。专项证据写入本树 .lab/mas_design/r005/geometry/。

15:35 +08:00。已读旧例两机位、events.json 和 summary.json。A、B 原稿各有三对顶面穿插，换面后通过几何检查，但两个视角均完全看不到 A 第三件和 B 第四件。盲辨只确认了块状特征。已实现 Bridge-1，用两根等尺寸方杆和一根独立横梁留孔，仍占三件。回放两案的冲突、装配、单元、网格与图像均一致。异形例实测净跨 0.0928 m、孔深 0.116 m。首轮 42 项专项测试通过，旧调用回归进行中。

### 验证与交接

2026-12-26 15:39 +08:00。代码、测试和规约提交 `520e7ec`。接口见 [mas-geometry.md](spec/design/mas-geometry.md)。E 可在原 mounts 中选用 6 项 bridge 行，分隔方向、靠位、杆截面、梁厚和材料均由 E 决定。保持 3 至 5 行、每行一件及 SampleTools-1 的 expand 返回值。无强制接线，无平台格式变动。

所有命令在本独立树执行。下列 python 为主目录虚拟环境的 Scripts/python.exe，Blender 为本地 4.5.18 LTS。证据根为 `.lab/mas_design/r005/geometry/`。

| 验证 | 结果与证据 |
|---|---|
| `python -m pytest tests/test_mas_geometry_bridge.py -q --tb=short` | 43 通过，含双端脱开、错位、堵孔和穿插反例，见 bridge.txt。 |
| `python -m pytest tests/test_responsibility.py tests/test_content_trials.py tests/test_portable.py tests/test_cross_review.py -q --tb=short` | 57 通过，见 compat.txt。补充复跑原直径、换根、尺寸共 5 项通过，不重复计数。 |
| `python -m ruff check` 与 `python -m ruff format --check` 指定本轮三个 Python 文件；`git diff --check 9ca7ec1..HEAD` | 均通过。 |
| 原诊断重放 | 只读 r004/verification/diagnostic/new。用 summary 中的 original、applied 复核冲突与装配，从 realized 配方恢复并实建。两案 cellsHash、assetHash、两机位视图哈希和逐件像素与原记录一致。见 replay.json、A/B 的 station 和 high 图。 |
| 同场地异形例 | 去除样件后先核对原场景摘要，再试建自拟五件通用结构。穿插为零，原 station 逐件可见像素为 [1147,238,281,110,186]，high 为 [2585,553,660,240,577]。见 replay.json、open-station.png、open-high.png。 |
| 单件重开与副本 | 在双房间夹具重跑实建。朝南主件与两个朝东副本保留相同孔隙，逐三角面检查梁两端倒角后平面接触。修改第一副本 module4 为 wine 后再次实建、保存并重开，仅该路径变化。见 verification.json、copy/WIR 与 edited/WIR。 |

本轮仅支持同一方体面上的等尺寸方杆。WIR-C2 保存展开后的各件及单父关系，后续直接改形需要复测第二端与孔隙。几何通过和像素可见不代表盲辨成立。未调用用户模型、未跑全量、未合并或推送。下一步由集成在合并候选的自然语言新题与原基准中核查 E 是否选用、观察后是否返工、F 是否保留。未触发则仍待验。

### 集成候选只读核对

2026-12-26 15:54 +08:00。冻结几何提交 `1dd953b`，核对 `mas/integration-r005` 的 `1f11118`。状态为已接线，真实 E 选择待验。集成反馈两题在原文引用阶段退出。用 `git show` 读取候选与本树有差异的 wb 模块，在本树证据目录内临时加载，用虚拟环境 `python -B` 调用以下函数。仅测合成包围盒与编辑，不调用模型、Blender 或原题。证据为 `.lab/mas_design/r005/geometry/integration-1f11118-probe.json`，输入、坐标、单位、拒绝原因和前后量测均在文件中。

- 生产链路为 `content_trials.attempt` → `content_revision.plan` → E 提案 → `assemble` → `sample_tools.expand` → `materialize` → `measure_bridges` → `describe`。无效原文引文在 E 构造提案前被拒。生成与 REFINE 提示均含六项 bridge、尺寸和归一化靠位。修订经 `review → resolve → single → build("R")`，保留原始 mounts，重做展开、碰撞检查和双端复测。Q 只见匿名图与编号，E、D、F 可读实测 bridges。
- 朝东样件、北侧观察，observerFace 为 right。母体高度 0.16 → 0.20 m，梁净跨 0.092 → 0.124 m，孔深 0.06 m，两端包围面接触面积各 0.0008 m²，原稿未变。净跨不足、单杆换面、孔深归零、第五件堵孔都被拒。另注入第二端离开 0.001 m、第一端穿入 0.001 m、梁外端错位 0.005 m、测量孔内有物，均触发 Invalid。
- 只有两杆时保留三件，未补梁。普通方梁伸出 0.04 m 时第二端尚余 0.052 m，允许单端悬挑，无 bridges。仅把梁加长到 0.092 m 可贴到第二端，仍无显式双端证明。将九项普通行换成六项 bridge 被 single 的单因素规则拒绝。此限制不会自动把单端认作双端。
- 最小接线建议交 content 与集成。保留单因素限制，若 E 需将悬挑改为双端连接，单独开放显式连接修订，绑定原件、两杆及依据，沿用完整重建和复测。也可先在 A/B 任选一稿显式桥接。禁止依题词或接触近似值自动补梁。修订提示的 visibility.face 目前为 bridge，实测 parts.face 为 top，宜取实测贴面、另列操作名。注明 faceChanges.boundsM 以空区为基准，parts.localM 与 voidBoundsM 以样件为基准。本例根件局部 X 分别为 0.1475 和 −0.04 m，建议一并提供两者原点偏移。冻结生产代码未改。

## r007 · 待接线、待合并

2026-12-26 16:20 +08:00。r005 复核记录已单独提交 c8c5f6d，随后在 mas/geometry 同步已接收基线 5637f13，合并点 d28c841。保留 r006 指定提交不动。本轮补足支承面、选区、样件的原点换算及反查，区分操作、实测贴面与双端证据。复用既有选区、朝向、实物绑定和装配验证，不选案、不代放置。跨板块入口留集成接线。专项证据写入 .lab/mas_design/r007/geometry/。

16:30 +08:00。代码、专项测试、规约提交 `1f5bc8e`。原 E 提示及 Portable-1 逐件实测路径已增加坐标说明、实例完整性和已存网格区间检查。新增 SupportFrame-1 的 select 与 feedback 供集成调用。支承面、空区、样件三个建筑原点和两个局部位移分开传递，逐件回查原稿贴面、尺寸、靠位形成的边界与接触。无同稿操作记录时只保留 WIR 的原有父件关系。未调用模型或运行全量。

| 验证命令或操作 | 本地结果 |
|---|---|
| `python -m pytest -q tests/test_mas_geometry_support.py tests/test_mas_geometry_bridge.py tests/test_assembly_faces.py tests/test_portable.py --tb=short` | 78 通过，见 support.txt。初次东、西向期望误用了背墙方向，见 initial.txt。修正测试并独立核查四向正面法向。 |
| `python -m pytest -q tests/test_mas_integration.py tests/test_mas_content_revision.py tests/test_mas_geometry_support.py -k "not reopen_reverse and not one_end and not mixed_origin and not partial_or_reordered" --tb=short` | 21 通过，4 项未选，含重复的 4 项方向检查。两组共 95 个不同用例，见 integration.txt。 |
| 最终补充 siteInSupportM、mountsHash 后，独立调用本轮测试夹具 build、save_reopen 与选区反例 | Blender 4.5.18 LTS。朝北桥接、朝南悬挑均零穿插，位移分别为 [0.775,0,0]、[−0.775,0,0] m。第 4 件实际均贴 top，操作依次为 bridge 与 block，挂接分别为 [2,3] 和 [2]。重开后复测与保存前一致，仅附加组件索引导致资产摘要不同。见 reverse.json、reverse/WIR、cantilever.json、reopen.txt。 |
| `python -m ruff check`、`python -m ruff format --check` 指定本轮五个 Python 文件，`git diff --cached --check` | 通过。 |

反例覆盖过期支承、同名邻桌、同路径同外框但组内单元改变、冒用另一空区、错序缺件、错位、替换已存网格区间以及悬挑冒充桥接。若场景其他单元变化也须重选。完全相同的路径、元数据和几何没有额外身份可区分。仅验证静态接触与几何，不证明强度、可达或可辨。

请求集成按 [规约](spec/design/mas-geometry.md) 在 `content_trials.rehearse` 取得实际选区后调用 select；在 `materialize` 以同一选区和本稿 mounts 调用 feedback，向 E、D、F 传 supportFrame。请在 `content_revision.review` 区分 operation 和 face，保留匿名 Q 的原始绑定。r006 候选 31defa9 的上述入口仍在，未改其代码。真实提案、复核与取舍待 r007 集成验证。

### r007 独立增量 · 零号支承 · 待接线、待合并

2026-12-26 16:43 +08:00。从 9b59aa1 追加。只读 r006/new/events.json 下标 15、17、21 至 28 及原场景配方。原场景 343 个单元摘要一致。A、B 首次均被显式父件限制拒绝，两次重交分别被去重。四次参数构成同一几何，均为两个 parent=0、top 的方体和一根显式 bridge。以选区局部宽深计算零号支承，验证双接触和孔隙。禁用隐式底座、自动加梁或替 E 分案。证据放入本树 .lab/mas_design/r007/geometry/zero-support/。

零号支承沿用所选矩形 limitM。旧提案第 21、23、25、27 项均为两根 0.16 米等边方杆和连接件 [1,bridge,2,0.04]。归一化 u 为 ±0.5、v 为 0。支承路径 level1/room1/altar1/displayCounter1，正面朝南，选区 1 的 ENU 原点 [−5.18,0.735,1.08]，局部限界 [0.75,0.45,0.37] 米。第 22、26 项在 connect 首次拒绝，第 24、28 项为原样重交。before.txt 记录旧 assemble 失败与正式回执。修复后按原选区和原始行逐稿 expand、inspect、居中、package，四份几何完全一致，独立实建一份。没有凭改名或重交增加方案数。

Blender 4.5.18 LTS 在本树以原场景网格及配方复建 346 个单元，新增三件，无相交。两杆局部 X 中心 ±0.1475 米，梁贴第一杆 right，净跨 0.135 米，净高 0.12 米。保留原回执 front 和 station 机位。三件可见像素依次为 [5868,5868,1770] 和 [875,1414,314]。两张图显示矩形方杆与梁，不能据此认定原文所称圆柱端部已经实现。见 after.txt、replay.json、front.png、station.png。external/WIR 重开后从三角面取共面矩形交集，倒角后两足各 0.024336 平方米、梁两端各 0.005616 平方米。见 contacts.json。运行时 Bridge-1 的 contactBoundsM2 仍报告未扣倒角的 0.0064 平方米。

新增 Portable-2 保存 supportBridge 明确引用，重开再核实两杆、梁两端和通孔。Portable-1 仍为单根，原正编号六面桥接保留。SupportFrame-1 重新展开同稿时传选区限界，缺稿只接受 WIR 中明确保留的操作。空区由 E 选取。通用工具只展开、校验与报告几何事实，不根据题词放置。覆盖四向、两轴、倒序、非同面、错误父号、孔隙异物、重叠、三根件、伪造引用和缩短梁后第二端脱离。普通同形横杆不能冒充双根桥接。

2026-12-26 16:56 +08:00。代码、专项与设计提交 `ce3e0ab`。本工作树导入 wb，使用主树虚拟环境解释器，未调用模型、全量或改写正式证据。

| 验证命令 | 实测 |
|---|---|
| `python -m pytest -q tests/test_mas_geometry_external.py tests/test_mas_geometry_bridge.py tests/test_mas_geometry_support.py tests/test_portable.py tests/test_mas_integration.py tests/test_mas_content_revision.py --tb=short` | 100 通过，见 compat.txt。 |
| 增补重开复用后 `python -m pytest -q tests/test_mas_geometry_external.py tests/test_portable.py --tb=short` | 32 通过，见 reuse.txt。属于前一组复测。已存外部桥接主件整组取回，拒绝反向冒用，复制到新朝向保留双端编号。外部桥接副本测试覆盖生成配方，未另建整柜。 |
| `python -m ruff check` 和 `python -m ruff format --check` 指定变更的五个 Python 文件，`git diff --cached --check` | 全部通过。 |

跨线请求交集成，参照 c548a7d 的 `wb/content_trials.py` 与 `wb/content_mounts.py`。按 [规约末节](spec/design/mas-geometry.md) 在新稿、单行修订前后及候选检查传同一个 limitM。新稿从已验证原行取 geometry_bridge.external，复用从来源取 supportBridge，传给 portable.package 的 support_bridge。接通后才向 E 加 sample_tools.EXTERNAL。沿用上一提交对 SupportFrame-1 的接线请求。共享入口均未改动。真实生产调用及匿名复观仍待集成验证。下轮请追踪 E 是否选到合规外部桥接、提出实质不同的另一案、根据盲评修订或拒绝，以及保留稿两端与空隙是否重新测量。局部几何通过不能替代整题结果。

### r008 · Portable-2 整组异向复用与单副本局改 · 待合并

2026-12-26 17:08 +08:00。保留 r007 已交 SHA 90c327a，追加隔离验证。沿用实际构造、复用、编辑及 WIR 入口，实建后从三角网格核对反向坐标换算、四处接触、空隙、非目标件不变与缺失引用拒绝。仅测几何，不改候选去重，不调用模型。证据在本树 .lab/mas_design/r008/geometry/copies/。

发现与修复。初次夹具误用了另一场景的 desk2 引用，已按现有规则拒绝，见 before.txt。改为实有 reading1 顶面后，旧 verify 只凭层架订单第一来源与副本自身配方判断。删除主件、第二引用悬空或指向桌面、互换第二第三件、在副本配方中篡改材质均错误放行。缺 supportBridge 与断端已会拒绝，见 source-before.txt。此次只为 Portable-2 层架追查同场景唯一完整主件。复制前检查来源与双端，副本深拷贝，保留原有实例覆盖、单根和跨向变换。没有新接口或配方字段。

隔离实建。用两室夹具、朝南 reading1/top1 的 1 号空区和两份朝东 archive1/shelf2 副本。局部 X 从建筑东向转为北向，引用 [3,2,1]。调用 portable.copies、handoff.construct、component_edit.apply、components.restore、architecture.realize、portable.verify_pair。原稿与修改稿各自保存并重开 WIR-C2。倒角从 0.002 改为 0.004 米，仅改 level1/room2/archive1/portable1/module3。Blender 4.5.18 LTS 两次实建 332 个构件，各零穿插。三组均为净跨 0.1336、孔高 0.096 米。四处贴面按重开资产的平面三角形求交，每足 0.003496 平方米。目标两梁端从各 0.000920 减至 0.000672 平方米，余件接触不变。

首轮网格比较失败，见 first.txt。未选第二副本的梁有六个三角形原始序列变化，逐面检查无顶点、绕向或法线变化，见 investigate.txt。保留 rawPositionsHash，另比较完整有向三角形 surfaceHash，只忽略面序与顶点循环起点，保留重复面。全场只有指定梁几何变化。见 check/copies0/{original,edited}/mesh.json 与对应 WIR。此结论不保证资产序列逐字节一致。

2026-12-26 17:17 +08:00。代码、专项与设计提交 `257a6bd`。以下命令以本树 wb 和主目录虚拟环境运行，$lab 指本节证据目录。

| 验证 | 结果 |
|---|---|
| `python -m pytest -q tests/test_mas_geometry_copies.py tests/test_mas_geometry_external.py tests/test_mas_geometry_bridge.py tests/test_portable.py --basetemp="$lab/check" --tb=short` | 83 通过，见 check.txt。 |
| 最后补充复制前来源列表检查，重读上组两份 WIR 复查反例，再跑 `python -m pytest -q tests/test_mas_geometry_copies.py --basetemp="$lab/final" --tb=short` | 8 通过，见 reopened.txt、final.txt、mesh-summary.txt。最终两资产摘要和上轮完全一致。 |
| `python -m ruff check` 与 `python -m ruff format --check` 指定本轮两个 Python 文件，`git diff --cached --check` | 通过。 |

本增量沿用现有交接及编辑入口，无新接线。r007 仍按 90c327a 试合。后续集成按批次决定是否接收此修复，并复核实际 E 所选整组、层位及局改后的实物。局改仅验证单梁倒角，交接仍要求同材质和同外框。未做题材判断、真实代理试跑或全量回归。

### r008 补查 · r007 集成前后来源兼容性 · 已合入候选，隔离复核通过

2026-12-26 17:33 +08:00。从 8eb3bbb 追加只读复核。对照 3bf679e 与 8ce1f41 的合入差异，沿用已保存的单副本局改 WIR。仅检查未覆盖的来源边界，不调用 Blender、模型或全量，不改共享入口。隔离证据存本树 .lab/mas_design/r008/geometry/compat/。

17:35 +08:00。仅补充 Markdown，不改生产逻辑。`git diff --name-only 3bf679e 8ce1f41` 确认为上一节四个文件。`git rev-parse <提交>:wb/portable.py` 对应 3bf679e 与 90c327a 均为 d503583，8ce1f41 与 8eb3bbb 均为 3affd80。C2.75 候选已原样合入来源修复，本次无需向后兼容调整。

隔离验证。用 `git ls-tree -r <提交> wb` 与 `git cat-file --batch` 只读取指定候选的 Python 模块，在本工作树分别用主目录虚拟环境解释器以 `python -B` 从内存加载。对 r005/geometry/edited/WIR 与 r008/geometry/copies/final/copies0/edited/WIR 依次调用 Project、components.restore、access.geometry、portable.measure、silhouettes、verify_pair。Portable-2 另调用 clusters，且只在配方深拷贝中篡改路径。见 compat/3bf679e.json、compat/8ce1f41.json 和[逐项判读表](spec/design/mas-geometry.md#r007-集成来源兼容性判读)。

旧 Portable-1 改色稿整条记录一致。两版均可重开，未选第二副本五件逐件回指主件，色差仍会阻止整批同材质交接。Portable-2 倒角稿可重开、可整组交接，未选第二副本三件几何、材质及轮廓匹配，主件回收一次。唯一不同是保持第一来源不变，把第二来源换为副本自身同名件 level1/room2/archive1/portable2/module2 时，旧版错误接受，修复后拒绝。两份原始配方均未改动。

真实生成未跑。只读 8ce1f41 时，content_trials.assemble、single 和 content_mounts.inspect 仍未给 expand 传所选 limitM，assemble 也未传 support_bridge。另开 sample_review 或 cross_review 入口仍需保留双端引用。沿用已交规约，由集成接线后在实际候选确认。此处只归因于指定快照，不推断后续提交。

### r008 补查 · 集成 links-first.log · 待集成复测

2026-12-26 17:37 +08:00。只读主目录 .lab/mas_design/r007/links-first.log，17:37:16 收尾为 160 passed、12 failed、8 errors。用 PowerShell Select-String、Group-Object 统计异常和行号。8 个 ERROR 均为 tests/test_mas_geometry_copies.py 第 113 行同一个模块夹具 pair 初始化，tmp_path_factory.mktemp("copies") 进入 pytest 默认临时目录枚举，在 os.scandir 收到 WinError 5。8 次堆栈一致，未进入 cases.example、Blender、portable.copies 或重开验证。对照 8eb3bbb 和 8ce1f41，pair、Construction、realize、handoff.construct 和装配核心函数 AST 一致。没有几何契约变更依据。

建议由集成对原命令指定独立、全新且可写的 `--basetemp` 子目录，避免指向已有证据目录，pytest 会清理指定目录。此前本树专项均显式指定该参数。另列 12 个 FAILED，1 个模拟 expand 的 unavailable 不接收 limit，9 个模拟构造缺 subdivision，2 个脚本断言预期 F、收到 E。只记录各自首个报错，无从该日志判定最后两项的上游原因。日志中已出现传 limit 和外部桥接说明，区别于 8ce1f41 已提交的静态入口。本次没有并发运行测试、Blender 或真实生成，未修改生产代码或集成工作树。

### r008 · existing 后改选空区的支承与净空 · 待接线、待合并

2026-12-26 17:58 +08:00。从 b9a8c2e 追加。只读已公布的 r007/check-1751.md 与 w5、new 实跑证据，按冻结提交 597d3ba 复核原叶、空区、已有上方构件及 preview。未选择的候选只测几何边界，不替 E 选区或生成造型。证据写入本树 .lab/mas_design/r008/geometry/existing/。

18:04 +08:00。代码、专项与规约提交 `c67c9ac`。Assembly-2 的 resolve 保留旧二维落地场地 0.16 米高程，三维 centerM 改用选中支承面的实测高程。拒绝明确标为 available=false 的观察位。无新增选择器、造型规则或 WIR 字段。

**已公布的真实调用。** 两张 station 图、原事件、构造配方和网格均只读。W5 事件 38、40、43、44 至 46 与建筑新题 33、35、37 至 40 显示 E 先选 existing，取证后提出两案，均在 trial 条件处上交。均无 mounts、实建或最终保留的试稿。观察上的不确定性不等于缺少物件，尤其工位上方已有照明。本次未发起代理请求。

**隔离复核。** 在本树用主目录虚拟环境解释器及 git cat-file 读取 597d3ba 模块，按 proof 的 cellsHash、assetHash 还原构造和原网格。路径、单元、网格及候选表逐项一致。修复前将完整空区和 wall 传入 assembly_layout.preview，23 个候选的根件楼内下界均为 0.16 米，观察位也被接受，见 before.txt。仅在内存替换本次 assembly_faces.py 后，逐区调用 select、expand、preview、inspect、冻结版 content_trials.assemble、portable.realize_source 和 measure。统一用两件 0.025 × 0.030 × 0.070 米方杆、u 为 ±0.8、v 为 0，梁厚 0.018 米作量尺。父号 [0,0,2]，双端引用 [3,2,1]。所有预览逐件与构造包围盒一致，最大偏差 0 米。非候选编号、existing 和禁写观察位已拒绝。见 check.txt、w5.json、new.json。

| 完整叶与正面 | 原单元 | 可选空区 | 台面高程 | 直接接触 | 0.37 米内上方非接触叶 |
|---|---:|---:|---:|---:|---:|
| level1/room1/workbench1/top1 朝东 | 724 | 18 | 1.11 米 | 8 | 7 |
| level1/room1/lab1/top1 朝东 | 321 | 5 | 1.20 米 | 6 | 0 |

两表空区对边缘和邻物的最小水平余量均为 0.012 米。W5 七个上方叶的投影未另侵入现有空区，照明最低部位高出台面 1.598 米。不能据此只查 touch。另在两份原网格测得的包围盒表中分别加入覆盖整张台面的模拟水平挡件，不修改原文件。离面 0.06 米时 touch 不变但空区均清零，升至 0.40 米后原 18 和 5 个空区全部恢复。见 clearance.txt 和两份 *-margins.json。

专项 `python -m pytest -q tests/test_mas_geometry_preview.py tests/test_assembly_faces.py tests/test_assembly_draft.py tests/test_mas_geometry_bridge.py tests/test_mas_geometry_external.py -k "not world_mesh_contacts and not complete_trial_uses_feature and not actual_contacts_rotation and not external_reopen" --basetemp="$lab/regression" --tb=short`，110 通过，8 未选，见 regression.txt。两文件 Ruff 检查、格式检查和 git diff --cached --check 通过。未运行 Blender、真实模型、封存题或全量。

请求 content 与集成按[规约末节](spec/design/mas-geometry.md) 复用已公布 sites，明确由 E 重选后在 attempt 更新 site 与 brief.limitM，并核对原叶、资产、单元和选区。只传限界会丢失禁写标记。保留原观察及同稿对照，实际试建后反查支承与通孔。上述回放只证实坐标与构造，不计入正式代理采用。

### r009 · 台面高度、干涉与重开一致性 · 待合并

2026-12-26 18:22 +08:00。从已交 r008 的 1fa2216 追加。先写边界测试，沿已公布的两种台面高度验证三维选区与旧二维场地并存，核对局部坐标、建筑与场景变换、上方异物、选区越界、悬空和重开。仅隔离小样件，不调真实模型或全量。证据放本树 .lab/mas_design/r009/geometry/height/。

18:31 +08:00。代码、专项与设计提交 `48c9285`。先以两种高度和非整十微米的侧向接触平面写测试。直接使用预览边界检查两端均正确，portable.measure 返回的中心和尺寸分别舍入至五位后，再验产生正负 5 微米假间隙。两个反例失败，另两个干涉用例通过，见 first.txt。独立 Blender 夹具重开后实测净跨 0.133980 米，与 0.133978 米偏差 2 微米，见 mesh-early.txt。首次回放把 access.geometry 的舍入边界与六位预览值直接比较而失败，见 realize.txt。原网格已保存，随后按同一资产索引分别读取原顶点与勘测边界，查明真实几何一致，见 reopen-before.txt。

仅修正数据传递。SupportFrame-1 保留原勘测范围和选区编号，接触测量改读实际绑定顶点。portable.measure 输出局部中心与尺寸保留七位，含半微米中点。未改接触容差、形体、位置或 WIR-C2 配方。原勘测接口仍返回五位小数的边界。经原始顶点复核时应使用同一 frame.bridges。

**隔离构造与网格。** 只读 r007 已公布的两份建筑配方和网格，源单元、路径和资产摘要与回执一致。固定各用原 1 号区作为回归夹具，均朝东。两根方杆尺寸 0.025 × 0.030 × 0.070 米，靠位分别取 ±0.801 与 ±0.8007，梁厚 0.018 米，反序引用 [3,2,1]。经 select、preview、inspect、package、realize_source、Blender 实建、Project 保存及重开、feedback（有行与无行）、scene.world 验证。原三角形包围盒、预览和修复后回读的选区内边界一致。

| 台面高度 | 旧反馈净跨 | 现反馈与网格净跨 | 原样件资产前缀 |
|---|---|---|---|
| 1.11 米 | 0.048300 米 | 0.048292 米 | 82efc19b |
| 1.20 米 | 0.555500 米 | 0.555508 米 | e4fd6094 |

两件各足实际接触面积 0.000546 平方米，梁两端各 0.000364 平方米，净空高 0.052 米。两份 WIR 在修复前后资产摘要完全一致。另在只读重开数据的内存副本中对父级旋转 90 度并平移 [2,−4,0.25] 米，逆变换后顶点误差低于 1e−10 米。分别抬高三件中任一件 0.0005 米、把第一件宽度改到超限 0.001 米或换用另一选区反查均拒绝。W5 只在配方深拷贝中将原上方叶移入孔内，另一建筑让原邻件穿梁，构造恢复均拒绝。反例未写回原场景。详见 after.txt、w5 与 new 各自的 WIR、baseline.json、after.json。

`python -m pytest -q tests/test_mas_geometry_height.py tests/test_mas_geometry_preview.py tests/test_mas_geometry_external.py tests/test_mas_geometry_support.py tests/test_assembly_faces.py --basetemp="$lab/check" --tb=short` 57 通过，含原二维落地场地的四向、世界变换与实建复用，见 check.txt。四个 Python 文件的 Ruff 检查与格式检查、git diff --cached --check 通过。

**真实生成待验。** 原题两次均止于 existing。上述隔离夹具不计入代理选区、提案或采纳。没有新增公共参数，集成继续按 [规约](spec/design/mas-geometry.md) 在实建与重开后保留同稿 selected 与 feedback。只用通用勘测边界不能保证微米精度。超出旧选区的反查依赖原选择证据，不能凭 WIR 单独恢复原空区。

### r010 · 形体原字段与实际尺寸限制反馈 · 待合并

2026-12-26 18:49 +08:00。从 3fbcb10 增量开发。只读 r008/new 已公布回执与冻结 2dbad0c。第 37、40 条的实参相同，第 38 条只提示第 4 件需用米制宽深高，第 41 条拒绝原样重交。审核同批全部尺寸、贴面轴映射、合法薄片及显式桥接。仅做通用反馈，不改变尺寸、形体、行数或共用判定。证据写本树 .lab/mas_design/r010/geometry/dimensions/。

18:54 +08:00。代码、专项与规约提交 `11d3d7b`。SampleTools-1 复用 limits 的原始范围，逐越界字段保留 part、field 数字序号及原值，增加形体、对应 content 参数名、局部轴、单位、范围和原因。带选区的 expand 抛出 Invalid 子类 DimensionError，violations 为完整清单。旧无选区解析路径保留交接侧原有尺寸修改流程。旧版空 setM 和空清单可原样成功，见 noop-before.txt。现要求存在当前可改的尺寸冲突，拒绝无效重交及过期映射。

**正式回执仅作原始证据。** 2dbad0c 的 r008/new 第 31 条选 level1/room2/reception1/top1 的 5 号区，上限 [0.296,0.45,0.37] 米。第 37 条 A1 与第 40 条 A2 原始 mounts 完全相同。第 39、42 条 inputs 均已将第 4、5 件记录为 front 圆柱，A2 的 differences.A1 为空。第 4 件 lengthM 沿 Y 为 0.008 米，第 5 件 diameterM 沿 XZ 为 0.010 米、lengthM 沿 Y 为 0.008 米。第 4 件直径和第 3 件长度均为合法下限 0.012 米。冻结执行的第一个阻断在 assembly，未实建，未看到本次新增的反馈。

**隔离回放。** 在本树用主目录虚拟环境的 python -B 和 git cat-file 读取 2dbad0c 源模块，仅在内存替换本次 sample_tools。按第 37 条原稿调用 assemble、safe_error 与 content_proposals.record/failed，在 attempt 的离线回调中断言 error 和 priorAttempts 均收到完整 101 字符简述。新失败阶段为 expand。第 40 条仍按 duplicateOf=A1 拒绝。分别用 content_proposals.apply 对三个字段各做一次独立边界试验，每次只消除所改一项，原稿未变。另在隔离副本把三项均置于下界，仍被 assembly 拒绝，件 4、5 穿插量 [0.0088,0.012,0.01072] 米。该数值仅用于反例，未推荐给 E，未写回正式稿。证据见 before.txt、receipt.json、replay-final.txt。

| 验证 | 结果 |
|---|---|
| `python -m pytest -q tests/test_mas_geometry_dimensions.py tests/test_mas_geometry_bridge.py tests/test_mas_geometry_external.py tests/test_mas_geometry_preview.py tests/test_mas_integration.py tests/test_responsibility.py::test_dimensions_only_e_may_correct_all_and_only_invalid_fields tests/test_responsibility.py::test_diameter_and_length_follow_selected_axis -k "not actual_contacts_rotation and not external_reopen" --basetemp="$lab/final" --tb=short` | 95 通过，2 未选，见 final.txt。含六面映射、内外桥接、薄片、边界两侧、15 项超限、旧回执和无变化反例。 |
| 在内存逐个调用冻结版 test_mas_handoff_draft、test_mas_content_proposals 的 6 个相关函数，独立 MonkeyPatch 上下文 | 通过，另见 frozen-final.txt。 |
| Ruff 检查、格式检查指定本次两个 Python 文件及 git diff --cached --check | 通过。 |

请求 content 和集成按[规约](spec/design/mas-geometry.md) 使用 parameter 作为 change.field。原 error 文本已可到达 E，结构化持久化可在捕获 DimensionError 时同步 receipt.violations。不要把尺寸件号误用为实测穿插件号。后续核对 E 选择调整、重交完整构造或停止的真实依据。未改共享入口、未运行模型、Blender 或全量。

### r011 · 尺寸修订后的冲突与支承回执 · 待接线、待合并

2026-12-26 19:15 +08:00。从 3d0ed44 追加。只读 r008 已公布的输入和 984ded8 已提交源码。复核轴对齐包围盒、平行圆截面及父件贴合的区别。只测提交参数，保留原判定，不搜位置、不选案、不动冻结候选。证据存本树 .lab/mas_design/r011/geometry/contacts/。

**19:24 +08:00 交接**　代码、规约与专项为 f431672e7906918740379938829f716b4639fa47。本批仅此一个实现提交，后续一笔只含本日志。可退回点为 3d0ed44，试合未纳入时保留 r009 已锁几何版本。未改共享代码、WIR 格式、原碰撞阈值和同轴门槛。

**正式证据**　r008/new/events.json 第 37 和 40 条原稿一致，首次失败在尺寸检查。没有修订后实际建造或触点证据。984ded8 的 preview 对三轴均穿入超过 0.000001 米的包围盒报冲突，实建也有网格外包围盒检查。不能由此判断圆柱曲面相交。此轮未启动真实模型、整题或全套回归。

**隔离反例与模拟接线**　按第 37 条原稿及第 39 条 limitM，在副本上显式输入 setM=[[4,7,0.012],[5,6,0.012],[5,7,0.012]]，未自动改数。第 4 至 5 件中心差为 [0.0032,0,0.00128] 米，包围盒间距 [-0.0088,-0.012,-0.01072] 米。理想圆截面间距 -0.008553495 米，轴向 Y 间距 -0.012 米。两件相对父件 3 的 XZ 偏移分别为 [-0.00128,0.00128] 和 [0.00192,0.00256] 米，均不满足端盖同轴要求。另有对角分离的正圆截面仍按包围盒拒绝。见 replay.json。

用 python -B 与 git cat-file 在内存读取 984ded8，仅载入本批几何模块。在模拟 E、场地与回执挂接的独立进程中调用 content_trials.attempt，实际经 content_proposals.repair、assemble、failed 后，B 的 priorAttempts 保留 A1 的三项尺寸冲突和 A2 的两件穿插、双偏心。见 offline-priorAttempts.json。该模拟不证明 E 实际会修改或更多次重试。

**专项与实建**　主目录虚拟环境执行 `python -m pytest -q tests/test_mas_geometry_contacts.py tests/test_mas_geometry_external.py tests/test_mas_geometry_support.py tests/test_mas_geometry_dimensions.py tests/test_mas_geometry_preview.py tests/test_mas_geometry_bridge.py -k "not actual_contacts_rotation" --basetemp="$lab/final" --tb=short`，108 通过，1 项已有副本旋转实建未选，见 final.txt。含同面间距正负 2 微米与零、错层同轴、偏心、混合形体、多冲突、三角形漏空及脱离。隔离 Blender 实建、保存和重开覆盖近邻圆柱、端盖叠放、单端悬挑与双端桥接。另以 python -B 直接重开本树 r009/geometry/height 下两份隔离 WIR，两个朝东的样件在 1.11、1.20 米台面各确认两根落点和两个桥端，见 w5-reopen.json、new-reopen.json。触点仅证实双方网格覆盖该点，未证实承载力。Ruff check 与 format --check 本批六个 Python 文件及 git diff --cached --check 通过。

**生产入口与最小请求**　content_trials.assemble 在 inspect 返回后、failedParts 同处写 `receipt["contacts"] = geometry_contacts.diagnose(state, parts, radial)`。仅端盖偏心时也需保留 capError，条件见[规约](spec/design/mas-geometry.md)。已有实建的主件用原选区 geometry_support.select 和 feedback 返回 parts[].meshContacts，按 proof 的 paths、parts 核对并由 content_proposals.built 的 measured 转发。984ded8 尚无此调用，待 content 与集成接线。下次实跑核对 input_comparison 与下一次 E 所见回执、实建后触点及 E 的选案或停止理由。分支稳定待审阅。
