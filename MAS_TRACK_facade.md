# 建筑外观与入口设计

## r006 · 2026-12-26 15:43（北京时间）· 待复核、待合并

- 基线 `312ec77`，独立工作树 `39b5`，分支 `mas/facade`。已核对主环境 Python 导入本树 `wb`。
- 先复查 r004 的 `w4`、`verification/a3` 图像与事件。目标为同壳体多案的可编辑外部构造、实物复测与代理复决，保护原尺寸、边界、入口和用途。
- 仅做专项测试和本地隔离试建。模型实测、原基准与新题交集成，暂未验证。证据目录为本树 `.lab/mas_design/r006/facade/`。

### 15:54 旧证据与在建情况

- 主目录只读 `.lab/mas_design/r004/{w4,verification/a3}/`。对照 `view.png` 和 `arrival/{street,portal,threshold}.png`，w4 高侧窗屋顶、连续横檐、四窗夹门。a3 女儿墙、主入口和室内引导通廊。两者不适合共享预设入口。核对 `events.json` 和 `requests/`，w4 的 E/t3 在请求 `02918cd8…` 选择 work，事件下标 7 交付。a3 的 E/t3 两次引文被拒，修正通过后下标 11 交付 plain 空字典，28 单独交付 Arrival。两条旧链没有外部结构试建复决。
- 本轮只对 E 自选的临街空窗做开间细分，旧入口与屋顶不改。代理可不调用、拒改、选原稿、修改后再决定。试建基于原壳体，包围盒预览省略楼板、室内、场地和倒角，不能判定门内缺地或动线。正街、门前与自选斜看三视角只返回可见像素，不能推断入口辨识成功。
- 模拟回执专项 25 项与旧立面 31 项分开执行通过。开发中发现并修复雨篷沿与深竖翼相交，带篷窗出挑上限为 0.19 m。首轮独立 Blender 重建中 A 案屋顶层摘要与旧 WIR 不同，正在逐件复验，暂不据此声称屋顶网格未变。

### 16:00 开发交付

代码 `a101adc4fdcd229979d8d48acc951308bde16a2e`。规约 [mas-facade](spec/design/mas-facade.md)。建筑局部 ENU，米，水平视场与斜看角用度。WIR-C2 与资产为源。未改共享入口、版本、配置、导出或其他板块。

- 生产入口为 `architecture.design → frontage.design`。原有 E 可在首次回执主动请求 `trial="screen"`。FacadeTrials-1 让同一 E 选择问题、两案、窗号和观察角，回看测量后可返工一次，或保留原稿。FacadeScreen-1 新增带独立路径的有支承实体。FacadeViews-1 只看构造包围盒，虚拟开口面不写入 WIR。最终 `geometry_check.streetFront.screen` 可复核实际叶件。无需额外接线。
- 本树调用主目录 `.venv/Scripts/python.exe -m pytest -q tests/test_frontage.py tests/test_mas_facade_screen.py`，56 项通过。改动的 5 个 Python 文件通过 `ruff check`、`ruff format --check`。专项走真实 Scheduler、propose、frontage.design、构造和投影，模型为模拟回执。
- 本地证据根 `.lab/mas_design/r006/facade/`。从工作树根运行 `python -c "import runpy;runpy.run_path('.lab/mas_design/r006/facade/facade_replay.py')" D:/TongJi_Bache/RIKA/world_builder/.lab/mas_design/r004`，再用相同方式运行 `facade_verify.py`（无需参数）。两份脚本只在本地证据目录，使用前述解释器。旧 WIR 的 w4 原资产重建哈希一致，a3 仅读配方恢复 872 件，沿用 Arrival，未触发试验。
- `simulated.json` 和 `facade-t2-*.png` 记录模拟 E 选择门旁两窗竖翼 A、全四窗上部横板 B、从 A 减少一片并缩短出挑的 R。各稿从同一壳体实建。另见 `retention.json` 的独立模拟，涵盖放弃、看完保留、像素回执不符拒收。不能据模拟判断真实模型会选哪案。
- `evidence.json`、`mesh-check.json`、`mesh-*.json` 与 `mesh-*.png` 为 Blender 4.5.18 LTS 隔离复建及 Mesh-1 实物投影。五稿各 56 条复核射线，遮挡与穿插均为 0。原有 858 条构件路径逐件比较，A、B、R、局改分别有 366、605、346、346 件的三角形排列不同，造成层摘要差异。保留绕序、位置和法线并按面归一后，原件均无差异。未忽略实物变化或改写源证据。
- R 与局改配方分别为 `facade-R-architecture.json`、`facade-edit-architecture.json`。序列化后重读、重构并核对网格绑定。局改仅将 `structure/facade/south/level1/window2/fin1` 向东移 0.10 m。尚未执行应用整项目保存重开。

完整建筑网格的同机位投影为 640×384，表中均为像素。焦点为 window2，斜看 −40°。窗框栏只计原边柱与横竖梃。入口构件、门洞和窗翼分开统计。此表不使用 480×288 试建预览数值。

| 稿 | 新实体数 | 正街焦点窗开口 | 斜看焦点窗开口 | 门前焦点窗开口 | 门前原窗框 | 门前新增窗翼 |
|---|---:|---:|---:|---:|---:|---:|
| 原稿 | 0 | 4992 | 56207 | 14053 | 20389 | 0 |
| A | 6 | 3876 | 44453 | 3736 | 18645 | 23836 |
| B | 8 | 4592 | 48448 | 11793 | 18914 | 5955 |
| R | 4 | 4270 | 48994 | 5289 | 18785 | 20298 |
| R 单件局改 | 4 | 4290 | 49332 | 5289 | 18785 | 20298 |

五稿的门洞可见面积（正街、斜看、门前）均为 6417、11892、80729，入口构件均为 6507、25469、89897。门前楼板可见 21656 像素，门槛和楼板在 y = −6.42 m 相接，顶面均为 z = 0.16 m。未见新增遮门、缺地或门洞变化。R 比 A 减少焦点窗斜看遮挡，仍比原稿遮得多。未证明入口更易辨认，未测场地遮挡、日照或完整动线。

**下一步** 交审阅和集成。合并候选按原基准与异用途新题核对 E 真实请求、三视观察、保留或返工、最终 WIR 与局改。按未触发、未采用、已采用分列。不改变题词或强制启用。用户模型、全量、外发和打包均未执行。

## r007 · 2026-12-26 16:19（北京时间）· 待接线、待复核

从冻结提交 `fa90f7c` 独立追加，工作树 39b5。已查 r005 `w4`、`new` 的 `arrival/{street,portal,threshold}.png` 及事件，分别在下标 9、7 交付了同款 work 临街构造。可见的台面和储物内容不同。r006 斜看门洞稳定仍可能遮住目标。本轮以完成室内后的同一份 Mesh-1 做目标对照，分列可见、隐私意图和门前静态通行，未完工标待测。仅交后置复核接口，`wb/architecture.py` 接线留给集成，证据在本树 `.lab/mas_design/r007/facade/`。

### 16:32 交付

代码 `be719c930f8764a20e71c23662f779d3292b8ae6`。r006 仍按 `fa90f7c` 取用。FacadeReview-1 和 FacadeVisibility-1 使用 WIR-C2 对应的已绑定 Mesh-1，局部 ENU 米、视角度数。入口由活跃建筑 E 调用 `facade_review.review(run, propose, task, text, (c, asset, slots), complete=True)`，应在最终 `components.attach` 后且父 E 交付前。完整申请和失败语义见 [板块规约](spec/design/mas-facade.md)。**共享调用尚未接入。**

- E 可选择展示或遮挡、具体首层实物组、洞口、斜看方向和通行抽样宽度，也可放弃。三视对照按同目标计量可见叶件、主要遮挡和别处可见像素，E 再给保留、重审或不确定建议。工具不选案、不写入、不验收。壳体试建的 `interiorStatus=pending` 与后置实测分开。未完成室内、无实际绑定、无可测物或过期证据均不回填成功。
- 本地解释器执行 `python -m pytest -q tests/test_mas_facade_review.py tests/test_mas_facade_screen.py` 共 37 项通过。修复无翼原稿记录遮挡路径时只定位整窗的问题后，复跑新增专项 12 项通过，含实际 Blender 单栋绑定、模拟 E、只露支撑、低障碍挡路、缺楼板、伪造引文与错误目标读数等反例。4 个改动 Python 文件通过 Ruff 检查与格式检查。
- 离线证据在 `.lab/mas_design/r007/facade/`。从本树根执行 `python -c "import runpy; runpy.run_path('.lab/mas_design/r007/facade/facade_replay.py',run_name='__main__')" D:/TongJi_Bache/RIKA/world_builder/.lab/mas_design/r005`，再以相同参数执行 `facade_control.py`。回复均为模拟，真实几何沿用 r006 复建 R 资产 `08340ad6…`、独立原件 `c9d03a82…` 及 r005 旧网格。7 组记录、66 张图及掩膜摘要已核对，见 `checks.json`。图像 480×288，以下读数均为目标像素，列序为正街、斜看、门前。

| 证据 | 目标与洞口 | 原稿 | 提案 | 解释 |
|---|---|---|---|---|
| show.json | workbench2 经 window2 | 165 / 2276 / 0 | 150 / 1940 / 0 | 斜看 fin1 新挡 336，台面 top1 由 461 减至 388 |
| shield.json | supply1 经 window2 | 0 / 411 / 0 | 0 / 411 / 0 | 门前另有 447 像素可见，不能据零值证明隐私 |
| door.json | workbench5 经 door1 | 491 / 435 / 2229 | 491 / 435 / 2229 | 指定门洞视线不变 |
| other.json | workbench5 经 window2 | 0 / 1071 / 0 | 0 / 734 / 0 | 同一目标门前仍有 2229 像素在该窗以外可见 |

上述四组门前 0.75 m 宽、1.80 m 高静态抽样均畅通，不代表室内到达或活动可辨。独立原稿 `control.json` 与 show 的无翼对照在机位、入口、目标、三张画面、掩膜、叶件和遮挡记录上完全一致。另在 r005 旧例 `w4.json`、`new.json` 中选各自的 workbench3 透过主门观察，门前分别可见 2528、975 像素，台面分别 375、240 像素。两例均无窗翼，只标 `baselineOnly`，不能跨题据此评分。

下一步由集成接线并核查真实自然语言触发、代理自选目标与建议、最终保留资产一致性。当前仅孤立建筑，不含外部人流、其他建筑遮挡或透光模拟。真实模型及整题待验，未执行全量或发布。

## r008 · 2026-12-26 16:44（北京时间）· 开发中

基线 `1ca36df`，独立树 39b5。只读核对 r006 的 `w4/requests/8d0cb6f0…` 和 `new/requests/69d004e5…`，两次均为 t3，图片列表为空。事件下标 7 在室内设计前交付，分别选 work、retail，同为 teal、goods none、shade none；两者都具备窗翼试建条件，均未提 trial，无法推断主动拒绝。旧 `view.png`、`art-t2-before-*.png` 和借用站门前实景显示室内实物与门窗视线可能错位。目标为区分选择状态和保留理由，用完工实测向相应责任方回交复核问题。禁止强制窗翼、自动选案及跨域写入。证据置本树 `.lab/mas_design/r008/facade/`。

### r008 · 16:55 · 待接线、待合并

代码 `3a036ca` 直接追加于 `1ca36df`。FacadeDecision-1 在既有首层设计委派记录初案 E 的选择。沿用 FacadeReview-1、FacadeVisibility-1 增加完工实物清单上的保留、同目标邻窗定位、按 E 请求只读回交 D。见 `spec/design/mas-facade.md`。不改共享文件，不将试验字段写入 WIR-C2 或导出物。坐标为建筑局部 ENU 米，机位角用度。

**真实旧委派核查**。只读查候选 `c548a7d` 与主目录 `.lab/mas_design/r006/`。两题同时满足新建室内、非基础或设备稿、模型支持、非遮蔽及非保留外壳、有门窗、至少三开间、深度和数量许可。各题 `events.json` 从零计 5 委派，6 提议，7 完成立面，8 才进入室内参考。t3 的 `E/delegate` 收到 intent、building、shell、bayWidthM、pitchM、displays、palette 和任务上下文。没有完工实物证据。旧引导允许可选试建，不要求放弃理由。没有 `facade_trial` 或后置复核，后续观察不能倒算成 t3 的依据。

| 题与原请求 ID | 真实初案与实测门窗 |
|---|---|
| w4 · `8d0cb6f0279e429ca71a97fef0798908` | 16×14×4.2 m，平屋顶，5 开间，开间 3.096 m，实窗净宽 2.776 m。work 引文来自用户原话 |
| new · `69d004e517834127a236cb214c015f8a` | 14×12×4.2 m，女儿墙，5 开间，开间 2.696 m，实窗净宽 2.376 m。retail 引文来自本栋规划描述，不能全部当成原话 |

**离线复放**。本树 `.lab/mas_design/r008/facade/facade_replay.py` 经主目录虚拟环境 Python 从当前工作树以 `runpy.run_path` 运行，参数为原 r006 目录。读两个原项目 `project/scene.wir.json`、对应 `assets/<摘要>.json` 和原始请求。核对实际导入本树 wb，原资产摘要与 WIR 引用一致。按旧回执解析均为 unmentioned。另用模拟 E 在相同初稿上选择 verify、选目标和 +35° 斜视，模拟 D 只读应答。结果 `new.json`、`w4.json` 及同名三视角正片与目标掩膜，前后两遍 14 个文件 SHA-256 无差异。均为 480×288，顺序正街、斜看、门前，0.75 m 宽入口静态扫掠均 clear。无窗翼，两例均为 baselineOnly。

- new 资产 `aad2a479…`。接待台 `level1/room1/reception1` 中心 XY 为 (−5.16, −1.45) m，透过 door1 的目标像素为 0 / 0 / 0。正街 window1 有 28，window2 有 602，其中台面 66。斜看与门洞重叠的 366 像素均被门侧壁 reveal1 挡住。门前 window2 有 3607，其中台面 422。模拟 E 引用正街 window2 的 602 回交布局 D，D 建议核对进门后观察位置。旧 `sight-t2-excluded1-passage.png` 左缘露出柜体，门前测量本身不能证明双筒望远镜、连接件或室内使用体验。
- w4 资产 `366d77b3…`。制作区裁切台 `level1/room2/workbench1` 中心 XY 为 (−6.02, −3.17) m。room1 为材料库。透过 window2 的目标像素为 117 / 653 / 823，台面 38 / 149 / 224。正街另有 112 像素归 window1，4 个未归因。原话未要求临街展示。模拟 E 未回交 D，说明邻窗出现实物不强制触发。以上只验证测量与协议，无用途辨识或整栋改善结论。

**验证**。主目录虚拟环境 `python -m pytest -q tests/test_mas_facade_decision.py tests/test_mas_facade_review.py tests/test_mas_facade_screen.py tests/test_frontage.py` 首轮 90 通过。随后抽出邻窗归属函数、加重叠与未归因反例、复核回交前资产 ID，重跑前两文件 35 通过，含 Blender 本地小规模实建。测试覆盖未提、主动保留、协议不符、越域、待测、旧资产、原稿与终稿串值、无请求不回交、拒绝写操作。4 个 Python 文件 Ruff 检查和格式检查、Git 差异检查通过。

**下一步**。由集成在原首层委派传 `on_decision` 收集本次选择，在 `components.attach` 后、建筑 E 交付前按授权传入 `decision / owner / complete / authorized / allow_layout`。未接入时首轮选择有记录，verify 仍待测。请在合并候选核对真实 E 的理由、主动复核与回交取舍、最后保留资产及独立 F 结论。本分支未调真实模型、未起全量，未修改正式证据或发布。

## r009 · 2026-12-26 17:08（北京时间）· 开发中

本树从 `126cc98` 追加。目标是将相同门洞的目标错位与原件遮挡隔离，对照无翼原稿和相同目标叶件，厘清现有外观能力与布局责任。只在本树 `.lab/mas_design/r009/facade/` 保存隔离副本和模拟回执。r006 两份正式来源只读，不修改正式 WIR、共享接线或已交提交。

### r009 · 17:16 · 待复核

指定试合点仍为 `126cc98`。后续独立增量 `1f45f6a` 只补 FacadeReview-1 的 E 复核回执与反例。原来只校验整组读数，无法核实是否把台腿写成台面。现在可用 `citations` 引用某稿某视角所见的目标叶或洞口阻挡件路径及像素，校验通过才随原有回执进入后续判断。无引证时保持旧协议，不能验证自由文本推断。未新增几何工具、自动判断、服务请求或共享接线。详见 `spec/design/mas-facade.md`。

**同门洞对照**。在本树 `.lab/mas_design/r009/facade/` 运行 `facade_pair.py`，读主目录 r006/new 原 WIR-C2 借用站和 r008/new.json 机位。通过现有 `component_edit.apply → components.restore → preflight → architecture.realize → components.attach` 在隔离副本只给 `level1/room1/reception1` 设置 `moveM=[5.16,0,0]`，另从原稿只改 `shade=hood` 做外观对照。局部 ENU 米，固定正街、斜看 +35°、门前，480×288，以下均为像素。全部保留原门轴和楼板，单独测量且无窗翼，均为 `baselineOnly`。双副本经 Blender 4.5.18 LTS 实建，各 34 条探针，阻挡和穿插均为 0。三份门前 0.75 m 宽抽样一致。未验证室内整条动线，诊断位移不能作为布局方案。

| 诊断条件 | 门洞内接待台总数 | 门洞内台面 top1 | 观察 |
|---|---|---|---|
| 原稿，中心 X=−5.16 m | 0 / 0 / 0 | 0 / 0 / 0 | 正街、门前与门洞投影无重合，window2 分别露出台面 66、422。斜看门侧壁 reveal1 挡住重合的 366 |
| 同目标仅平移到 X=0 | 851 / 648 / 2894 | 102 / 73 / 379 | 斜看 shopPost2 遮挡 400，window3 仍见整组的 645，其中台面 80。仅有邻窗可见不能推出错位 |
| 原位，仅选原有硬篷 | 0 / 0 / 0 | 0 / 0 / 0 | 三幅正片均变，三张目标掩膜哈希与原稿全部相同。篷下开口测量上沿 2.76 降至 2.66 m，不能宣称原开口完全未变 |

**独立核对**。`facade_audit.py → audit.json` 从网格绑定按路径核实材质和有向三角面。对齐副本只有目标组 11 叶沿 X 平移，其余 332 件未变。雨篷输入在五个开间共新增 10 个篷和垂边构件，同时 8 根上窗格联动缩短 0.10 m，另外 335 件不变。初检只预期新增篷件，差异检查发现窗格联动后核对了原实现及受影响尺寸。Blender 重排三角面时按有向面循环起点及面序归一再比较。机位和门前扫掠比对使用规范 JSON，避免元组与数组的表示差异。

**遮挡归因**。`facade_overlap.py → overlap.json` 离线将实际首个阻挡件和单独目标最近叶投影逐像素交叉，逐图摘要与原观测一致。借用站原稿斜看 366 中台面占 37，腿占 301。对齐副本斜看 400 中台面占 41。r006/w4 原稿 `level1/room2/workbench1` 经 window2 的 top1 为 38 / 149 / 224。斜看原框 mullion5、mullion6 遮挡整组 53、48，台面分别占 9、12。门前原框 mullion6 遮挡 231，其中台面 38、workpiece1 和 workpiece2 合计 23。另有室内护墙板 wainscot1 遮挡 279。这些是射线重叠，未假设拆掉一个阻挡物即可恢复所有像素。交叉明细仅供离线诊断，现有生产回执仍分别引用可见叶和阻挡件总数。

**复核与限制**。`facade_receipts.py` 实际重跑四份网格的后置检查，`*-receipt.json` 的测量与先前各稿一致。模拟 E 仅在借用站原稿引用邻窗台面 66、斜视门侧壁 366 向模拟 D 提问。其余三次无交接。初案可选原有遮阳和窗格策略，窗翼仅能细分开间；不能靠其修正室内使用区错位。应由 D 结合室内视角核查相对位置、取用路线，物件是否可辨另需内容证据。未验证真实模型会作出同样选择，未证明建筑改善或用户硬约束通过。

**专项验证**。本树导入 wb，主目录虚拟环境 `python -m pytest -q tests/test_mas_facade_citations.py tests/test_mas_facade_review.py tests/test_mas_facade_decision.py` 共 38 通过。覆盖平移与原门柱阻挡、跨稿跨视角、组数冒充单叶、错误路径及无翼稿虚报提案。两文件 Ruff 检查、格式检查及 Git 差异检查通过。下一步由集成按指定提交试合，后续增量单独审阅。未调用真实模型或启动全量。

## r010 · 2026-12-26 17:33（北京时间）· 开发中

从 `dd276ea` 独立追加。核对现有三视收据进入布局 D 时的实际参数、混合遮挡和出画的证据边界。只读核对美术 `dcf1caf` 的提问契约并给出去重建议，不新增调度或自动改案。本树隔离证据置 `.lab/mas_design/r010/facade/`。

### r010 · 17:40 · 待复核

代码 `4327a4e` 直接接在 `dd276ea` 后。保留原有 FacadeReview-1 和 FacadeVisibility-1。未改变 WIR-C2、原三视机位、模型调用数或共享入口。详见 `spec/design/mas-facade.md`。

**缺陷复现**。在 `dd276ea` 的 `facade_review.review → propose → Scheduler.ask(D, propose)` 下截取传给模拟 D 的实际结构化参数。旧回执有组中心、外包框、洞口、机位、画内投影、重叠、阻挡、同组叶件与另一个洞口的可见量，没有逐叶出画信息。接待台 top1 在门前经邻窗仍有 422 像素，但真实顶点已跨过左边界。单看投影大小无法排除裁剪。固定 90° 水平视场的合成反例中，把面板右缘从 X=3.999 改到 4.1 m，深度 4 m，两者均为 2940 像素且掩膜一致，一块完整入画，另一块出画。修补仅给同一视角加入 `framing` 顶点检查及 E/D 字段解释，旧收据缺此项仍可用，出画记待核。

**隔离证据**。本树 `.lab/mas_design/r010/facade/` 下 `facade_dispatch.py` 读取 r009 三份收据、r006 两份正式原资产或 r009 对齐副本，沿用原正街、斜看和门前。单位为建筑局部 ENU 米，水平视场用度，480×288。运行 `facade_frustum.py` 独立换算目标叶件顶点在原视野的归一化坐标，`frustum.json` 记录实测范围。`facade_compare.py` 校验 `before-*.json` 和 `after-*.json` 的 D 上下文与 Scheduler 输入摘要。除运行 ID 和新增 framing 外，三组上下文均逐项一致，包括相机、原图和掩膜摘要、读数、E 的选择与问题。见 `comparison.json`。

| 既有目标与机位 | 实物证据和边界 |
|---|---|
| new 接待台，门前 | 11 叶中 top1 部分出画，最左横坐标约 −1.007，左界 −1。中心 X=−5.16，门洞在 ±1.15。门前投影 3607，与门洞重合 0。斜看另有 366 与门洞重合并被 reveal1 挡住。三种因素同时存在于原三视，单稿不证明曾移动或必须移柜 |
| aligned 同路径，诊断副本 | 11 叶三视均完整入画。斜看经门可见 648，原 shopPost2 遮挡 400，经 window3 另见 645。与门轴对齐仍可出现邻窗和柱遮挡 |
| w4 制作台，门前 | 39 叶中 15 部分出画，9 完全出画，另 15 保持在范围内。画内 1765，所选 window2 重叠 1333，实见 823。门前原框与护墙板分别阻挡 231、279，不能再把画外叶件算到阻挡件上 |

**模拟与正式生成分列**。以上沿用真实网格或上轮本地副本。三组 E/D 应答均模拟。new 用 r009 原模拟问题，w4 和 aligned 原先没有提问，只在此次隔离反例中补模拟问题核对 D 收到的参数。三例均保留 `uncertain`，不能推断真实模型会这样作答。未调服务、未做真实生成或全量。测试还覆盖同一帧的相对偏移、门柱遮挡、出画与邻窗可见并存，极小目标落在像素之间、近裁面和横跨全视野的三角面。

**交接建议**。核对美术 `dcf1caf` 的 `art_review.source`、`art_activity.conflict` 和规约。美术仅记录 `entryConflict`，外观可能已有 D 回执。两线同资产不同 cellsHash，因美术还纳入构件路径。以 w4 同资产 `366d77b3` 按各自公式复算分别为外观 `f9a88294`、美术 `9ce8bd74`。原美术草稿 `eea1b43f` 不可跨稿复用。外观门前眼点 Y=−9.64，另两个美术眼点 Y=−8.32 和 −5.68。不能按同一个组名或入口标签消掉新视角问题。建议集成复核运行和实例、各线来源、目标完整路径、接收角色、动作、保护条件和复测要求，已答且无新增事实才复用。未增加跨线依赖或去重流程。

**验证**。主目录虚拟环境导入本树 wb。`python -m pytest -q tests/test_mas_facade_framing.py tests/test_mas_facade_citations.py tests/test_mas_facade_decision.py tests/test_mas_facade_review.py --tb=short -x` 最终 41 通过，含 Blender 本地专项。修正测试导入分组后 Ruff 检查及格式检查通过，Git 差异检查通过。下一步由集成观察真实 E 与 D 是否结合多视角保留不确定性，审核提问是否重复。未改共享文件。

## r011 · 2026-12-26 17:59（北京时间）· 开发中

本树从 `4d7a496` 独立追加。只读核对已公布 r007/check-1751.md、W5 和建筑新题的委派、收据、入口和街面。初案两次 keep，plain 的 verify 被明确排除。目标是允许保留构造时单独申请实物补看，核对真实使用面和未能观察时的回执。隔离证据置本树 `.lab/mas_design/r011/facade/`。不动封存题、共享入口或既有评分。

### r011 · 18:09 · 待复核

代码 `bca29ce` 追加于 `4d7a496`。FacadeSurface-1 沿用已有后置建筑 E、Sight-1 入口机位和固定三视。初案保留构造也能申请完工只读检查。允许选择完整组内一件实际叶件，并明确区分正视、侧看、整叶实见量和最高水平面实见量。Arrival-1 原生竖片不参与隐藏试验。详见 `spec/design/mas-facade.md`。

**真实旧委派**。核对正式冻结 `597d3ba`、公布的 `r007/check-1751.md`、原图、请求及事件。W5 的 `c060db9…` 和 new 的 `5e0ece6…` 均在室内完成前交给 t3，图片列表为空。前者选 work，说明高窗采光、无外摆并承认未证实临街视线。后者选 plain，理由为接样服务无零售陈列要求，未主张用途可见。两个回执均明确 keep，分别见 events.json 从零计 9、7。W5 可申请 verify，但旧引导未明确说明门外和进门正视补看。new 的 plain 在当时被提示和校验排除，之后实际生成 Arrival-1（事件 26、28）。这不能证明给出可用选项后 E 仍会拒绝。

冻结版 `architecture.design.build` 在 `components.attach` 之后只对 pending 或 requested 触发复核，且传 `allow_layout=False`。没有发生完工复核提问、失败回执或向 D 询问。此前的 Q、C 和 F 观察不能记作 E 的主动复看。原入口已有 verify 的接线。r011 允许 plain 主动申请，完工仍无可绑定独立入口时返回 unavailable，未完工或无绑定目标返回 pending，权限不足为 outOfScope。E 仍可主动保留、说明目标缺失、选择观察或提交带邻窗实证的复核问题。错引补看值按原纠错和拒收处理。实际转交仅需集成按授权提供 `allow_layout`，不增加调用层级。

**真实旧网格与模拟回执**。本树 `.lab/mas_design/r011/facade/facade_published.py` 从只读 r007 的两个原项目绑定 WIR-C2 与 Mesh-1（W5 资产 `5ce73619…`，new 资产 `3af70427…`）。只在隔离运行中将原请求改为模拟 verify，保留原配方，分别模拟 E 的目标、斜看 +35° 和补看取舍。局部 ENU 米。原街面、斜看、门前仍为 480×288。下表是独立补看的叶件可见像素 / 最高水平面可见像素，420×252。每行是独立诊断，不能累算为同一正式轮次。12 张补看图 SHA-256 分别与该题已公布的对应原机位图相同。构件与网格摘要保持不变。

| 文件与对象 | 门外 threshold | 进门正视 passage | 额外侧看 |
|---|---:|---:|---:|
| counter.json · new · level1/entry/reception1/top1 | 120 / 34 | 0 / 0 | 西 5406 / 3857 |
| entry-lab.json · new · level1/entry/lab1/top1 | 0 / 0 | 0 / 0 | 东 2755 / 1326 |
| rear-lab.json · new · level1/room1/lab1/top1 | 0 / 0 | 0 / 0 | 东 0 / 0 |
| work.json · W5 · level1/room1/workbench1/top1 | 0 / 0 | 0 / 0 | 西 172 / 43 |

接待台叶件门外投影 1540，门体挡住 1420。进门正视时该叶件和入口实验台面均完全出画。入口实验台面门外投影 1588 全被门体挡住。样品室同名实验台面进门正视有 162 个投影像素，全被 `level1/foyer/orientation` 挡住。W5 的工作台面在门外和进门正视均出画。以上不能证明台上器具、提手、取用路线或整体用途成立。侧看可见不能消除原视角问题。保留原稿和未决判断，不做自动改造或换机位评分。

**回归与限制**。隔离复用 r010 的 `facade_dispatch.py`，用原错位、对齐和多重遮挡证据重跑 `replay-new / replay-aligned / replay-w4.json`，未选补看时向模拟 D 传的实参除运行 ID 外与 r010 一致。主目录虚拟环境确认导入本树 wb。`python -m pytest -q tests/test_mas_facade_surface.py tests/test_mas_facade_review.py tests/test_mas_facade_framing.py tests/test_mas_facade_citations.py tests/test_mas_facade_decision.py tests/test_mas_facade_screen.py --tb=short -x` 共 71 通过，含 Blender 原生竖片、同名叶件错引、侧看冒充正视、无水平面、缺入口和既有试建回归。五个 Python 文件 Ruff 检查及格式检查、Git 差异检查通过。未调用真实模型、未运行全量。下一步由集成核查真实初案是否主动保留或申请、补看失败时是否据实回报，以及最终保留的实际资产。

### r012 · 2026-12-26 18:24（北京时间）· 开发中

基线 `27eb80d` 保留给 r008 试合。核对已公布 r007/new 和本树 r011 同组台面补看、现存外观复核与美术 `9122b09` 的交接。目标为区分门体、首层内陈或导向构件、进门站位的实证与权限，仅提问和保留，不自动改造或派第二次问题。证据放本树 `.lab/mas_design/r012/facade/`，不接触封存题或共享文件。

### r012 · 18:34 · 待复核、待集成接收

代码 `cde3b6c` 追加在试合点 `27eb80d` 后。FacadeReview-1 沿用原调用链 与 E 的 revisit 回执，新增可选入口 refer 格式，不增加新的委派步骤。建筑局部 ENU 米，水平视场用度。源为 WIR-C2 及对应 Mesh-1。未修改共享入口、正式资产或已交历史。

**真实断点**。只读已公布的 r007/new。原事件 4 的 t2 持有本栋对象，事件 6、23、27、29、73 已交付 t3 外观、t4 首层、t6 导向、t5 入口及 t7 实物修订子任务，t2 在事件 82 才交付。完工阶段不得重启已交付任务。原邻窗 refer 要求同视角另一洞口有实物像素，只能问 D，无法直接提出原入口遮挡或整件出画问题。实际入口家具区有 entrySlots，`access.movable(c,"level1/entry")` 返回空。原门洞与公共区导向分别可追溯到 Arrival-1 的 bay 和 furnish，后者调用 arrival_route.passage。D 可以核实站位，不获得写权。

**隔离复放**。本树 `.lab/mas_design/r012/facade/facade_replay.py` 从公布的原项目读取资产 `3af70427…`，用原 r011 的 counter 与 rear-lab 收据实测复核。模拟 E 的选择与发问，模拟 t2 持有建筑及各子域已交付的状态，站位例模拟允许 D 回复。三次分别复核，不是同一正式生成的连续请求。原三视、门外、正视、补看及图像摘要与 r011 完全一致，资产、构件摘要未变。各回执均标 returnTo=t2、reviewOnly=true、status=pending。

| 证据 | 保护与归因 | 接收状态 |
|---|---|---|
| shell.json | 原话“进门能看到接样柜台”。门外 threshold 的 reception1/top1 投影 1540，门体组挡 1420，实见 120。门外只作诊断，不升级为硬要求 | facade 交当前建筑 E 核查外壳，入口家具受保护，未问 D |
| inside.json | 进门正视 room1/lab1/top1 投影 162，全被 level1/foyer/orientation 挡住。用户没有要求在此看清样品室实验台，引用留空，标 assumption | interior 交当前建筑 E 追溯公共入口导向，不当作缺件或布局偏移，未问 D |
| stance.json | 原话同接待台。passage 下所选台面完全出画，投影 0，无挡件，西望台面 5406 像素不能替代进门正视 | layout 在模拟授权下只问 D 一次，D 回 uncertain；入口家具受保护，保留原稿待建筑 E 核实 |

**美术去重与最小接线**。原事件 46 是 ArtReview-3 的 unbound，指向 content 的双管取样架缺件，资产 `3b5b6027…`。与本次完工稿的可见性问题不同，不能互相消项。核对美术 `9122b09`，只有同一运行、同实例、同源、同使用面、同机位图像及问题条件相符的 entryConflict 才关联。美术带路径的构件摘要另算，不能直接与外观 cellsHash 比。模拟等价与错配反例已覆盖。未实现同义句、并发和跨运行去重。请集成在既有 review 调用传本次已核实的 `related` 候选，取回 `handoff`，在 t2 交付前核实当前作用域后把 pending 问题交回一次。linked 仅引用既有问题。D 的 answered 是意见，不能代表问题解决或授权改案。未接线时仅有事件和返回值，不宣称已实际接收或返工。接口详见 `spec/design/mas-facade.md`。

**验证**。本树导入 wb，主目录虚拟环境 `python -m pytest -q tests/test_mas_facade_entry.py tests/test_mas_facade_surface.py tests/test_mas_facade_review.py tests/test_mas_facade_framing.py tests/test_mas_facade_citations.py tests/test_mas_facade_decision.py --tb=short -x` 首轮 69 通过。补充 returnTo、entryReserved 和只读标识后，复跑 entry 和 decision 两文件 46 通过，重跑上述三组隔离实测通过。两批有重叠。三个 Python 文件 Ruff 检查、格式和 Git 差异检查通过。未启动真实模型或全量，未查封存题。下一步由集成核对同稿真实提问、责任方接收或拒绝及保护约束。

## r013 · 2026-12-26 18:48（北京时间）· 开发中

从 `7407fa8` 追加。只读核对 r008/new 已公布的 86–95 号事件、原请求和冻结 `2dbad0c`。目标为在所有实质字段已合法而 finding 超长时，只允许原 E 一次改写说明，绑定原稿、证据、结论及提问，保留拒收记录。实测与本树 `.lab/mas_design/r013/facade/` 下离线证据分列。

### 冻结版实跑 · 仅核对已公布材料

`2dbad0c` 的 `wb/architecture.py` 在完工后、floor_evidence 前按初案 pending 或 requested 和既有授权调用 `facade_review.review`，禁问 D。r008/new 的 E 初案选择 verify。事件 86 建筑 t2 主动选择接件柜台房间的 `level1/room2/altar1` 陈列台、window2、show、35° 斜看和 0.75 米通行抽查，未提交 supplement。把“正面”解释为临街可见是 E 的假设。事件 87 只有 base，无新增窗翼，门前至楼板起点净空 clear，不能证明走到柜台。

实跑 `requests/` 下 b6e135d6、f2e1f8bf、3e6f89cd、5d30cd46 四份完整输出规范摘要均为 `0e7916e72aa5…`。E 原答 uncertain、street、[372]、[0]，finding 396 字。原通用提案校验优先检查说明长度，触发整答四轮，事件 88、89、91、92 均退回，93–95 终至 unreviewed。F 的 70337107 回执 pass=false，接件台钟证据、修理台钟独立拿起和打开后盖、连续取还通路三项未证。禁止凭外观说明重新提问 F 或改变否决。

| 固定视角 | 组投影 / 开口重叠 / 穿窗 / 其他位置 px | 实跑穿窗目标叶与主要阻挡 |
|---|---|---|
| 正街 | 955 / 919 / 372 / 0 | 柜身 90、台面 82、钟壳合计 200。墙裙挡 289，窗内陈列表盘和钟壳挡 65、49 |
| 斜看 | 2156 / 940 / 142 / 0 | 柜身 79、台面 40、钟壳 23。窗柱挡 415、墙裙 184、窗边框 104 |
| 门前 | 4205 / 3350 / 1170 / 0 | 柜身 470、台面 252、钟壳合计 448。窗柱挡 858、墙裙 780、窗内陈列钟壳 257 |

### 本树隔离复测 · 原资产重投影与脚本答复

本树 `.lab/mas_design/r013/facade/` 只读使用 r008/new 的 WIR-C2 和 Mesh-1 原资产 `739a9cab6fbd…`。局部 ENU 米、HFOV 度、原三机位 480 px。无场景改写。以下结果未发给原 E。

- `facade_replay.py` → `overlap.json`。三张原稿图像摘要逐张一致。陈列台 `altar1/displayCounter1` 中心 y≈−4.52 米，组内有三只钟壳、三片表盘和六根指针。接待台 `reception1/top1` 中心 y≈−2.01 米，该组未见对应钟件路径。外壳 `structure/facade/south/level1/window2` 另有两套钟件。单凭房间名或窗内陈列不能认定柜台上的指定小钟已获证实。
- 正街窗内陈列的 clockFace2、clockCase1 各挡目标柜身 65、49 像素。斜看和门前 shopPost2 分别挡目标台面 40、94 像素。把陈列台三块表盘分别单独光栅化，正街为 36/36/36，斜看 63/72/90，门前 154/144/149 像素。对照完整陈列台组，这些像素全部先命中各自 clockCase。指针单叶有投影的部分也全先命中对应钟壳，个别零投影不能判定遮挡。组内最近叶中表盘与指针均为 0。不能把未辨认表盘归因于窗体，也未验证另一侧视向或移除挡件的结果。
- `facade_replies.py` 复用事件 86 的选择、原稿及第一份超长答复，修订由脚本模拟。四组完整测量摘要均与事件 87 相同，`e08a7114057c…`。每组两次原 E 调用加一次修订，未重新选目标、量测或询问 D。short.json 的 87 字短答保留原 uncertain、street 和 [372]/[0]，只进入 advisory。same.json 原样重交、declined.json 主动拒绝、altered.json 试改 advice 均留原回执并终止于 unreviewed。
- 调用仍沿用 FacadeReview-1，读数改为按当前任务请求一次，只有其余字段全合法且 finding 超长可用一次既有修复额度。运行内绑定原稿、权限、提议、全套投影和原结论，原答及拒收理由留在事件。原样退回、无效或拒绝不再请求。首答合规沿用断点，拒绝及补交不作为独立提案缓存。文字语义等价性仍需审阅，不能据短答验收。

**验证和边界**。在本树以主目录虚拟环境 `python -m pytest -q tests/test_mas_facade_finding.py tests/test_mas_facade_entry.py tests/test_mas_facade_surface.py tests/test_mas_facade_review.py tests/test_mas_facade_framing.py tests/test_mas_facade_citations.py tests/test_mas_facade_decision.py --tb=short -x` 得 110 通过，含新增 41 项。覆盖同稿及过期、拒绝、无效引用、补看缺值、内容错误、额度、断点和鉴权。Ruff check、format 和 Git 差异检查通过。未调用真实模型或全量。冻结版不含本分支 r012，按已有历史顺序合入即可，r013 沿用共享入口无需新增参数。下一次真实说明修订是否触发、是否保留原意及整题结果待集成验证。

**r013 · 2026-12-26 18:57（北京时间）· 待合并，真实修订待验**。代码、专项与规约提交 `2ae9eba`，父提交 `7407fa8`。本次只追加外观读数修订，未改冻结候选、共享接线或原实跑。

## r014 · 2026-12-26 19:14（北京时间）· 开发中

以 `bbbd524` 为基线追加。复核 r008/new 已公布的完工实物和选择，区分用户所指承载面与外观可见组，检验 E 自主补查的可能和同稿可编辑外壳的遮挡及旁损。证据仅入本树 `.lab/mas_design/r014/facade/`。

### 冻结版实跑 · 只读已公布 r008/new

原选择请求 `24145dd63…` 已给出同在接件柜台房间的陈列台 `level1/room2/altar1` 与接待台 `level1/room2/reception1`，包括各组叶路径。事件 86–87 的 E 选择前者与 window2，35° 斜看，未选补看。原正街／斜看／门前穿窗量分别为 372／142／1170 像素。看完读数后原入口没有改查后者的实参。真实 E 未调用本轮新增补查。保留 r013 所列超长答复与 F 否决，不把“正面”强加为临街可辨。

### 只读资产复算 · 本树隔离证据

`.lab/mas_design/r014/facade/facade_probe.py` 复用公开 WIR-C2 和 Mesh-1 `739a9cab6fbd…`，建筑局部 ENU 米，水平视场角度。模拟 E 指定不同组的 `reception1/top1` 为候选，原稿三视图像摘要逐一匹配。观察值见 `published-surface.json` 与同名前缀 PNG。每行像素仅在对应视角内解释。

| 视角 | 宽 px | 接待台整组 | top1 单叶投影 | top1 可见 | 最高水平面可见 | top1 穿原 window2 |
|---|---:|---:|---:|---:|---:|---:|
| 正街 | 480 | 140 | 68 | 34 | 0 | 34 |
| 斜看 | 480 | 605 | 140 | 68 | 8 | 0 |
| 门前 | 480 | 4 | 180 | 4 | 0 | 0 |
| 门外 | 420 | 912 | 242 | 105 | 39 | 未测 |
| 进门正视 | 420 | 4457 | 611 | 525 | 218 | 未测 |
| 进门西望 | 420 | 3443 | 502 | 427 | 158 | 未测 |

正街另有 34 像素被陈列台组遮住。门前前三项遮挡为 door1 的 jamb1、shopPost1、reveal1，各挡 60、45、34 像素。进门正视遮挡为接待台自身 folio1 和 base1，各挡 51、35。正视和西望图中仍有隔挡。可见上表面无法确认台面上物件、正面读数、支承关系或交还通路。未移动柜台或门窗。

`facade_reply.py` 使用原选择，后续 E 请求和结论均为脚本，`review.json` 留有完整回执。原测量摘要 `e08a7114057c…` 不变，补查后原正街 [372]/[0] 与另查叶件 [34,0,34] 独立核验。E 选择 revisit，提交 content 类承载问题，状态 pending。没有直接请求 D、真实派单或验收。实际是否选择补查、引用是否指对实物、内容责任方接收与后续闭环待验。

### 隔离实建反例 · 无接收提议

`facade_control.py` 与新增专项在独立分室测试壳体上使用同一外壳和室内，Blender 实建两稿。模拟修改仅将可编辑 `structure/facade/south/level1/window3/fin1` 沿 X 平移 −0.59 米。对应 `before-*`、`after-*`、`control.json`，原稿资产 `432c5c4ebb36…`，改稿 `db174ec58fd0…`。这不是在真实 r008 建筑上加窗翼。两稿构件差异只有该叶，开口、探测射线、三视姿态与无翼基准一致。门前 0.75 米净空抽样均 clear。

- 正街透过 window3 的 `level1/room3/meeting1` 桌椅组从 125 增至 145，无翼基准均为 158。实际目标 `top1` 投影均为 69。窗翼直接挡该叶从 12 降至 5，但邻座靠背 backrest1 成为首个命中的像素从 6 增至 16。**目标叶可见量反而从 29 降至 26**，最高水平面仅 12→13。不能把整组改善或单像素变化作为受益证明。
- 原斜看、门前、门外、进门正视的台面叶件可见量分别保持 0、45、0、0。保持原稿，不提请接收，未核另一站位、识别效果或其他任务。两稿仅供隔离回归，不写入生产项目。

### 专项验证

主目录虚拟环境从本工作树导入 wb。新增测试初轮发现拼接测试函数时把夹具返回行置于实建用例内，修正缩进位置和导入顺序后复跑。最终 `python -m pytest -q tests/test_mas_facade_support.py tests/test_mas_facade_finding.py tests/test_mas_facade_entry.py tests/test_mas_facade_surface.py tests/test_mas_facade_review.py tests/test_mas_facade_framing.py tests/test_mas_facade_citations.py tests/test_mas_facade_decision.py tests/test_mas_facade_screen.py --tb=short -x` 共 164 通过，含新增 29 项。覆盖实建反例、错组与原叶复用、缺少目标、空引文、错洞口像素、越权、重查与过期、一次说明修订和同问题去重。Ruff 和 Git 差异检查通过。未执行真实模型或全量回归，未查看新封存题。

### r014 交付 · 2026-12-26 19:23（北京时间）· 待合并，真实自主调用待验

- **提交与回退**　`18845483d14f6f5643e2734cb77647aa025c1153` 包含本轮代码、专项、规约和证据说明，可独立接在本线 r009 锁定点 `bbbd524` 后。若不接纳，保留 r009 试合既有版本即可。后续仅有本段登记，分支保持稳定待审。
- **生产入口**　`wb/architecture.py` 既有完工调用 → `facade_review.review` → E 读原三视后可选 inspect → `facade_surface.inspect` 原稿独立叶复测 → 同一 E 结论或内容问题 → `facade_entry.offer`。直接给结论或无候选时提出未绑定疑问仍有效。
- **最小接线**　原调用签名不变。集成在活动 E 交付前接住返回值的 `handoff`，对 `kind=supportQuestion` 核对原稿、权限与实例，仅将 pending 问题连同原话、观察组和候选证据交 returnTo 一次。linked 不重复派问。不得把未绑定、可见量变化或待核问题当作接收或写入授权。
- **验证和限制**　九文件专项 164 通过，实建组增叶减反例保留。公开网格与模拟决策分列。未新跑真实模型，真实选用、内容方复核和整题收益待集成验证。没有本轮造型接收提议。
