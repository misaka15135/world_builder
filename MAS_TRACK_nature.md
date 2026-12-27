# 自然环境与生态空间

## r006 · 2026-12-26 15:42 北京时间 · 待接线、待合并

- 独立工作树 `f114/world_builder`，分支 `mas/nature`，基线 `312ec77`。已核对干净起点和本树 `wb.__file__`。
- 目标为 E 自选单区问题、比较分布实物、同点观察与局部返工。复查旧图和事件后确定工具边界。
- 不调用用户模型，不启动全量，不改共享场地入口。原题和未见题由集成验证。
- 本树证据目录为 `.lab/mas_design/r006/nature/`。WIR 为源，世界坐标 ENU，长度为米。

### 15:53 · 旧例与隔离实建

- 只读主目录 `.lab/game8/verify52/`。P1 的 `valley/plan.png`、`land3.png` 可见果园连续行列，事件 t7 明确保留行列和灌溉，重复本身不足以要求改动。t3、t5 提到看向草甸或溪面，`land1-trail.png` 和 `views.json` 实际沿路观察。N1 的 `plan.png`、`land1.png`、`bend.png` 可见北坡林缘、草地和散生树，事件 t3 说要保留谷底视线，未见候选人视比较。两题旧事件使用 Habitat-1。N1 的 t7 曾因中心数量返修，属于参数校验。
- 现状为 StandDesign-1 最多选取 20 个样点，E 定 2 至 6 个中心并插值得到丰度。Stand-3 每格按种子采样，逐树生成树冠；原始 E 交稿时尚未看到该区实物。新增 NatureTrials-1 在原稿生成后向仍持有 world 的 E 提供站表及两种投影读数。
- 首轮专项 41 项和新增 5 项通过。补充反例及带步道、溪岸的实建核验中。下述试移均为模拟 E 回执，调用本地 Scheduler、真实地表构建和 Projection-1，未访问用户模型。

### 15:56 · 同点比较与选择

本树 `.lab/mas_design/r006/nature/` 中的 `capture.py` 从本树根目录运行。输入、模拟 E 请求和回执、观测及两次退回见 `events.json`，区域签名见 `actual.json`。图片为 `{draft,A,B,C}-{plan,person}.png`。不使用原题作调参样本。

四稿共用 seed 55、168 × 144 × 50 米场地、168 株混交树。俯视眼点 (52.50, 95.54, 90)，向下看，视宽 54 米。人视眼点 (52.50, 95.54, 5.46)，看向 (45.50, 78.754163, 0.32)，水平视角 78 度。两视图均为 320 × 192，光照与材质不变，俯视主水面均为 4,465 像素。下表坐标以 ENU 米计，保留三位小数。

| 稿件 | 原稿相对变化 | 人视主水面像素 | 同点可见差异 |
|---|---|---:|---|
| draft | 禁路原稿 | 6,140 | 两侧树冠框住水面，岸边小树在中间 |
| A | 9.6.0 从 (46.776,90.262,2.368) 到 (38.500,90.670,2.570) | 7,201 | 右侧近景树从 8,964 像素移出人视 |
| B | 10.6.0 从 (46.956,83.940,0.650) 到 (45.500,101.370,5.413) | 6,506 | 中间小树移至坡上，人视从 1,655 变为 0 像素，两侧遮挡仍在 |
| C | 按 A 移 9.6.0，另将 9.7.0 从 (53.714,90.367,2.206) 移至 (59.500,95.880,3.508) | 8,972 | 两侧近景树退出视野，岸边 10.6.0 仍在，10.7.0 露出更多树冠 |

模拟 E 选择 19 号焦点和人视站、2 号朝向站。先观察原稿，重复方案被退回，修正后试建 A、B。错误读数被退回。模拟 E 复看 B 并要求改动近景，工具从原稿执行完整 C 表，再次观察后模拟 E 采纳 C。另一回放采纳 B，虽可见水面少于 C 仍被保留。另测主动留原稿、停止试验与连续无效回执回滚。此处没有真实模型审美判断。

C 网格资产为 `837bb948157aa6b58a03522177400c02d2871ab426620e8d985bb02881fd270d`。原稿与 C 主水面签名前缀同为 `618ca325`，未选草地同为 `9fab72f9`，仅 land1 从 `e79e3492` 变为 `823a71a7`。实测零道路、零步道。通过规范化 JSON 重放和闭合网格检查。原稿、A、B、C 各树冠、枝干同源，移植不重新抽样。

### 15:56 · 步道与水岸反例

独立的 Watershed-2 / Reach-3 对照见 `shore-proof.py`、`shore.json`、`shore-{before,after}-{plan,person}.png`。两稿固定 seed 55 及同一对机位，原路 108 段、376.365 米，最大坡度比 0.138，61 根岸边茎秆、166 块岸石。只试移 9.6.0 的 5 个网格块。逐块比对其余 3,961 块的顶点、索引、法线，land1 的 3,505 块、主水面 48 块和 land2 的 408 块全同。试移后该树人视像素从 5,798 增至 13,225，主水面从 5,510 降至 5,127。相近的移植在这个步道视角反而遮挡更多，保留原图与反例供复核。此组是直接测试执行工具，无 E 决策。

### 15:58 · 提交与验证

- 代码、专项测试、规约及首次日志提交 `0525e90ca270b32dbd1d357cc9db1d20e0936666`，基线 `312ec77`。下列命令均在本工作树执行，Python 和 Ruff 来自主目录虚拟环境。
- `python -m pytest -q tests/test_mas_nature_trials.py tests/test_stands.py tests/test_land_regions.py tests/test_watershed.py -x` 通过 48 项（41 个原测试和当时的 7 个新测试），见 `verification.txt`。追加步道水岸反例后 `python -m pytest -q tests/test_mas_nature_trials.py -x` 通过 8 项，见 `trials-final.txt`。去重共 49 项。改动 Python 文件的 Ruff check 与 Git 差异检查通过。未起全量。
- 接线请求见 `spec/design/mas-nature.md`。集成在 `open_land.generate` 将一次 build 替换为 `areas, m, state = nature_trials.build(run, root, text, p, shape, areas, seed)`，原自然基准与未见异题使用同一入口。可选 capture 回调保留实物图。共享入口尚未改动，真实模型、应用保存重开、局改、F 复验和评分均待集成。
- 本轮仅移植普通 Stand-3 乔木。不支持农田行列、棕榈或步道格内树木调整。E 读取同点投影统计，树冠遮挡程度、跨界及真实生态效果仍需独立评估。

## r007 · 2026-12-26 16:19 北京时间 · 待合并、待实测

- 已复核工作树 f114、分支 mas/nature、干净起点和本树 wb 导入。沿冻结提交 `8d48181` 向前追加，r006 接收范围不变。
- 复看 r006 的 shore-after-person 和 shore-after-plan。右上近冠侵入画面，俯视路面似乎连续。目标为 E 自选另一处实建步道站与目标边界，分别复核真实净空采样和画面遮挡、岸线可见性。不代选机位或树，不自动移树。不接共享入口，不使用真实模型。
- 本地证据目录 `.lab/mas_design/r007/nature/`。计划复用 shore 并补无水、无目标和无法证实的反例。

### 16:29 · TrailReview-1 离线证据

- `capture.py` 用测试中的模拟 E 经过 Scheduler、propose、实建和投影。5 次请求依次为初选、提出 A/B、申请另站复核、分开评价净空及景观并返工、复看后保留原稿。先从 19 站看 2 站，再指定 16 号步道站看 25 号岸段。每稿沿用同一组相机。参见 `events.json`、`receipts.txt`、`{draft,A,B,C}-{plan,person,trail}.png`。模拟选择不能证明真实模型会主动复核。
- `probe.py` 复用 r006 shore_pair 实物。seed 55，右手 ENU 米，眼点 (38.720105,96.130781,3.56277)，水平视角 78 度，320 × 192。近树根位半径 12 米，垂直探测 2.3 米。目标树 9.6.0 向西移植，其他几何固定。第二站的两组对照分别瞄准真实岸段中点，见 `shore-{21,25}.json` 和 `shore-{21,25}-{before,after}.png`。新目标与 r006 指向水中站的机位分开统计。

| 岸段 | 近冠像素前后 | 其中右上像素前后 | 可见岸长估测前后 | 九点上方首次命中 |
|---|---|---|---|---|
| 25 | 4213 → 11949 | 0 → 11741 | 3.079 → 3.079 米 | 均未命中 |
| 21 | 116 → 11421 | 116 → 4525 | 1.538 → 1.099 米 | 均未命中 |

- 25 号视图右上侵入明显，目标岸段可见区间未变。21 号岸段最后一段可见区间从 [2.636,3.296] 缩至 [2.636,2.856] 米。16 等分中点采样，约 0.22 米一个样格。仅为站点实测，不给整条步道或景观评分。
- 无水丘陵的 1 号步道站望向 4 号陆地边缘站，返回 `no_main_water`。实物中第 4 个路面样点上方 1.5362 米命中 `land1/verge/9.22.1`，此树属于既有步道伴树，工具不能移植。另在路心放测试块，实测新增 1.7000 米命中。无目标时只测净空，移除路面后旧站复测返回 `unverified`。详见 `dry.json`、`dry-trail.png`。该组直接调用工具。

### 16:30 · 提交与验证

- r007 代码、规约、专项反例提交 `3f56c7dace8bf95b0fa03ff6f39df8cc6155b44b`，直接父提交为 r006 冻结点 `8d48181`。
- `python -m pytest -q tests/test_mas_nature_trail.py tests/test_mas_nature_trials.py tests/test_stands.py -x` 通过 23 项。增加命中物标识后单独重跑 `python -m pytest -q tests/test_mas_nature_trail.py -x` 通过 3 项，见 `checks.txt` 和 `final.txt`。已刷新离线证据，Ruff check、format --check 和 Git 差异检查通过。
- 仅在 r007 候选接收。沿用 r006 的 `nature_trials.build`，可选取证回调需接受 `trail`。交集成检查真实 E 是否主动请求、取舍与复看，原题、异题、F 和整题均未实测。未追加共享入口改动。

## r007 追加 · 2026-12-26 16:43 北京时间 · 待合并、待实测

- 干净起点 `1cd6a16`，分支 mas/nature，工作树 f114。只读主目录 r006 的 P1 和未见自然题正式图像、事件与 WIR。核验原机位、目标投影和取舍，沿用 TrailReview-1 进行同目标补看，不改变既有两轮冻结历史。
- 证据目录 `.lab/mas_design/r007/nature/visibility/`。不调用用户模型、不起全量、不改共享入口。

### 16:51 · 真实原案与补看分列

正式源只读，来自主目录 `.lab/mas_design/r006/{p1,wild}`，C2.75 / `c548a7d`，nature 为 `8d48181`。两次真实模型均保留 draft。只用保存的 `project/scene.wir.json`、`events.json` 与正式 PNG 重放，校验两题的源参数摘要、三稿根位、原俯视和人视可见像素表、RGB 摘要及 12 个 PNG 的全部字节。重放与补看脚本及产物只放本树证据目录。长度米，ENU，水平视角 78 度，320 × 192。

**P1**（seed 278734603603937）。真实 E 选择 land2，步道 11 站望向 17 站。17 站是区界格，临溪、步道两项均为 0。E 在理由中把它当成临溪步道附近，实际本区 `streamCells=0`。根据步道铺面顶三角形平面投影，焦点至最近铺面约 49.09 米，原三株根位至最近铺面约 43.64 至 53.03 米。三株位于视锥内，独立投影有像素，逐像素检查前景均为同区其他树冠与木质部分。三稿人视 PNG SHA-256 前缀均为 `67280747f2a8`。E 用 land2 面积和中央分区判断通廊清晰，证据不足。E 同时指出看不到实质改善，最终保留原稿，这一取舍有实物依据。

| P1 树号 | 原俯视可见像素 | 11 站单株投影 | 11 站场景可见 | 28 站场景可见 |
|---|---|---|---|---|
| 4.7.1 | 76 / 76 / 81 | 36 / 36 / 39 | 0 / 0 / 0 | 85 / 85 / 78 |
| 4.7.2 | 177 / 179 / 174 | 56 / 55 / 51 | 0 / 0 / 0 | 2 / 30 / 35 |
| 4.7.3 | 448 / 450 / 446 | 131 / 129 / 133 | 0 / 0 / 0 | 86 / 21 / 14 |

顺序均为 draft / A / B。A 微移 4.7.2 和 4.7.3，B 还移动 4.7.1。补看眼点为 (189.496,211.313,17.914)，目标固定 (192.86,161.65,5.74)。该站可见变化不能说明 11 站步道改善。补看三稿主水面分别为 999、993、992 像素。

**未见湿地**（seed 8195433707343）。真实 E 选 land1 焦点 13，站 31 从 (166.25,169.42) 看南侧水面站 0。试移对象 2.9.0、3.9.0、3.9.1 的北坐标均大于 216 米，实物顶点全部位于眼点后方。三株单树与实际投影均为 0。三稿俯视三株分别为 267 / 267 / 266、642 / 694 / 662、772 / 751 / 718 像素。原人视水面都是 1741 像素，PNG 前缀同为 `32fa76cf5be3`。E 指出无可观测改善并保留原稿。原观察支持该决定，不能据此推断全区观鸟视线。补看 42 站眼点 (183.75,171.548,1.995) 面向原目标 (166.25,121.113715,0.32)，三株仍全部在相机后方，水面均为 2594 像素，补看 PNG 前缀同为 `c300cba1935b`。保留无变化反例。

**离线补看**。回放前指定 P1 的 28 站和湿地的 42 站。各一次，未试镜排序。目标世界坐标、水平视角和观察树号并集在各题三稿间锁定。两站各九点的 2.3 米内均未命中，不代表全路净空。补看站号由本次离线诊断指定，未经正式 E 选择。证据为 `replay.py` 与 `{p1,wild}-audit.json`（原稿、两案、遮挡和原始选择），`second.py`、`{p1,wild}-second.json`、`{p1,wild}-{draft,A,B}-trail.png`（逐树同目标对照）。所有运行从 f114 工作树根启动，使用主目录虚拟环境和本树 wb。

### 16:53 · 独立增量提交

- `a94d609adcedad416428144bca1be34087c2915e`，直接父提交为 `1cd6a16`。复用既有 TrailReview-1，新增焦点实测、不可见原因、可选原目标与整树可见性。没有新增模型回合、共享接线或 WIR 字段。
- `python -m pytest -q tests/test_mas_nature_visibility.py tests/test_mas_nature_trail.py tests/test_mas_nature_trials.py -x` 通过 15 项，见 `visibility/checks.txt`。改动文件的 Ruff check、format --check 和 Git 差异检查通过。正式 E 已作出的原选择未改动。集成仍需验证新模型上下文是否真实引发合理补看，未触发应单列。

## r007 追加二 · 2026-12-26 17:07 北京时间 · 开发中

- 基线 `f53c23c`。只读 r006/wild 和 edits/wild，目标 floor_0001/land1。旧 E 将共享 centers 前三个权重增加 0.1，乔木 294 变成 302。LandEditAudit-1 仅保护其他分区，未核验本区乔木。此次由 E 在编辑前选层，独立控制低层，实测保留乔木、地形、水路及其他区域。湿地断路另案。
- 只在 f114 工作树做专项、离线回放和旧 WIR 对照。真实模型、全量及正式原题复跑留给集成。证据目录 `.lab/mas_design/r007/nature/low/`。

### 17:22 · 同一分区与反例

- 旧证据只读，`r006/wild/project` 内容 462fa07c81dd，地形 a783fedab60d，种子 8195433707343。原选区 153 格。对照 `r006/edits/wild/project` 内容 7f2742f10f8d。灌木 624→643、伴生草 1220→1252、乔木 294→302。新验收以 trees 不符拒绝旧结果。见 `low/wild-old.json`、`edits-wild-old.json`、`rejection.json`。
- 既有 WIR 用 ProjectFile.read 重开，模拟 E 选择 both 与 increase 后分别交 1.13、1.11。实建灌木 705 丛、伴生草 1360 丛。场景内容 663c6ce3718b，地形 0561afd8ad88。先独立写入和重开，再模拟 E 选择 decrease 并将两项恢复 1。重开恢复稿，场景内容及地形资产与原稿完全相同。旧目录未写入。没有以数量评判景观。证据见 `low/replay.py`、`replay.log`、`{increase,reset}-edit.json`、`{increase,reset}-reopened.json` 和两份本地项目。
- 逐号核对 294 株，树号摘要 7577491ff491，位姿 009f5ec2c845，含树冠整株网格 1983091d4690，本区非低层 3501dad887e5。60 株幼树、1307 冠组、18 岩块未变。water 与 land2 至 land6 签名未变。路线统计保持 36 格、68 段、478.497 米，不证明全程连通。未处理另案断路。
- 初次 WIR 回放后强化了实物块数核对、事件来源字段和选层入口。用最终实现另跑 `low/cross-check.py`，旧版与增密稿重建的逐层摘要和记录完全相同。未选区实测、其他对象和变换保持，恢复稿 scene 与旧稿逐字段相等。见 `low/cross-check.json`。额外测试覆盖无水花丛、仅改单层、减至原始量以下、重复旧采样、同数量换树号或改位姿和冠层、失效源、能力不足及原分区和水色协议。模拟回执先越层、再提交取整无效倍率，最后在同一锁定层重提通过。
- 生产触点为 OpenLand-1 的 `creation.edit → land_regions.edit`。选层与量测直接随模块合入，未改共享入口。E 陆地局改新增一次 propose，低层核验额外重建原资产。正式模型如何选层、是否主动纠错及 F 采用结果由集成待验。源低层不具完整索引、选区含步道或场地为河流时明确拒绝低层疏密操作。

### 17:23 · 提交与复查，待合并、待实测

- 实现提交 `ea8ee4573c4751642a1e6cdddb5f0e2eab452225`，直接父提交 `f53c23c`。可按本条日志提交的精确 SHA 试合。未重写此前历史。
- 在 f114 工作树使用主目录虚拟环境，`python -m pytest -q tests/test_mas_nature_low.py tests/test_stands.py::test_edit_replays_only_owned_stand tests/test_stands.py::test_optional_layers_survive_an_unrelated_growth_edit tests/test_stands.py::test_rock_placement_independent_of_species_and_tree_height tests/test_mas_nature_trials.py tests/test_mas_nature_trail.py tests/test_mas_nature_visibility.py -x --tb=short` 通过 25 项，见 `low/final-checks.txt`。改动的四份 Python 文件通过 Ruff check 和 format --check，Git 差异检查通过。
- 离线重放由工作树根执行 `low/replay.py raw edit` 和 `low/cross-check.py`，low 为本节记录的隔离证据目录，使用本工作树 wb。未调用真实模型、应用服务或全量。正式候选须重开旧 WIR，保留选区和原话，核对选层日志、逐株摘要、未选区、水路、保存及反向。真实 E 误选 region 时须登记失败，不以一般分区验收替代。

## r007 追加三 · 2026-12-26 17:32 北京时间 · 开发中

- 冻结基线 `c2b0d0e`，独立增量。主目录 r006/p1 与 edits/p1 仅只读。原稿 floor_0001/land1 为 37 格无树草甸，37 格共 234 丛地被、320 丛伴生草、311 茎岸草和 203 块岸石。原实现返回空可选层并拒绝复建，见本工作树 `.lab/mas_design/r007/nature/stream/probe.txt`。
- 核实 `open_land.landscape` 在伴生草和常规地被之间生成岸物。`watershed.fringe` 用独立随机流却读取 cover，关闭旧 cover 会改芦苇与石块。无乔木时不会调用 stand。目标为不增代理回合地隔离这些实物，复验原 WIR 和另一河轴。共用入口、模型、全量和正式证据均不改。

### 17:42 · 溪流离线核验

- 第二处复现失败见 `stream/replay.log` 和 `diagnose.log`。P1 地形资产、材质槽及五个分区签名均一致，仅 land2.trailViewM 存盘数组与内存元组直接比较不等。规范序列化相同。改用 WIR 规范字节核对实测，保留源资产和槽位检查，专项偏移 0.001 米仍拒收。
- 东西向主溪，原 WIR 内容 6df778a01306、地形 3ae1ef83eb64、随机源 278734603603937。只读原项目，沿用 land1。新候选均写入本工作树。模拟 E 在既有选层与 build 两回合锁定 cover，依次交绝对倍率 1.18、0.78、1，分别保存重开。地被 234→277→182→234 丛。增密与减密稿内容分别为 5ebd7385a9d6、988e01d44c40，恢复重开的内容哈希及资产 ID 与原稿相同。见 `stream/validated.py`、`validated.log`、`{growth,thin,restore}-audit.json`、`{growth,thin,restore}-reopened.json` 和三个同名离线项目。
- 原选区无乔木，伴生草 320 丛、岸草 311 茎、岸石 203 块、散石 7 块。岸物摘要 f3f219467140、固定实物摘要 9e13dde91772、伴生层摘要 736048a63b96 均不变。全场树木 916 株，水体与其余三区的签名一致，含 256.512 米相邻步道。另用 `stream/triangles.py` 直接读取三份存盘网格，逐三角面核材质、XYZ 和法线。选区原稿 26768 面，增密 28144 面且完全包含原稿，减密 25104 面且为原稿子集。水体与其余分区的实际面序列摘要逐项相同，见 `packed-triangles.json`。未据此判定通行或景观质量。
- 南北向独立小场，24 格网格，西岸 21 格有树。原生灌木 63 丛，分别执行 1.30 和 0.71 倍并写入、重开、重建 WIR，实测 84 和 42 丛。18 株树木、168 丛伴生、54 茎岸草、54 块岸石、207.148 米相邻步道均不变。整树实物摘要 707b54b5be8c，岸物 250a5e31456e。见 `stream/axis.py`、`axis.log`、`y-audit.json`、`y-up`、`y-down`。此项为直接接口调用。两例均未调用真实模型或服务。
- 限制见板块设计规约。此次没有新代理回合、题词分支或共享接线。真实 E 选层、失败后重提与 F 判定留给集成。不能复核的路径混植、未知河岸版本与非普通地块维持拒绝。

### 17:43 · 提交与验证，待合并、待实测

- 实现 `4b577ee9e0aed41188fa67d20d05f41314c3b955`，直接父提交 `c2b0d0e`。仅上述六个板块文件。未修改共享入口。
- f114 使用主目录虚拟环境与本树 wb。执行 `python -m pytest -q tests/test_mas_nature_stream.py tests/test_mas_nature_low.py tests/test_stands.py::test_edit_replays_only_owned_stand tests/test_stands.py::test_optional_layers_survive_an_unrelated_growth_edit tests/test_stands.py::test_rock_placement_independent_of_species_and_tree_height tests/test_mas_nature_trials.py tests/test_mas_nature_trail.py tests/test_mas_nature_visibility.py -x --tb=short` 通过 30 项，见 `stream/final-checks.txt`。新专项含有树、无树、既有移植引用、错位索引、同量岸物变化、保存坐标真伪及不支持情形。Ruff check、format --check 和 Git 差异检查通过。

## r008 · 2026-12-26 17:58 北京时间 · 开发中

- 基线 `0190aa4`，只读 r007/check-1751.md 与已公布的 wild、p1 正式运行及其局改，未读取封存题。主目录虚拟环境确认导入 f114 工作树 wb。证据写本树 `.lab/mas_design/r008/nature/path/`。
- wild 选 A，焦点距最近步道节点 21.36 米，人视主水面增加 12 px，未补看。实测道间距与岸距仅出现在外部复核。目标为 E 在原试案链内看到同稿实际路径间隔、到岸差距和净空，按需自行指定段补测或提改。道路只读。核对五次局改同答原因与当前接口。真实服务、全量和封存题均不运行。

### 18:10 · 正式证据归因与离线复核

- 正式候选 597d3ba。确认 `ea8ee45`、`0190aa4` 均非其祖先。r007/edits/wild 五次 E 均为 build，无 lowLayers、倍率和选层回合。16f9544、484591c、f11dbc8、6bd765b、d37bb99 五份输出摘要同为 ac792c471ff6。use、detail、growth.understory、六组 growth.zones 均与原稿相同，五次均在重建前被拒，随后 keep。不能把此例记作独立低层工具失败或真机通过。
- 在原 WIR ab46a0e1f585 的 floor_0001/land1 复核 `0190aa4` 能力。Watershed-2、Stand-3、无步道，允许 cover 与 understory。模拟 E 锁定 cover，照交两次旧回执均明确越层拒收。再模拟交 1.25 倍，实建 302→380 丛，伴生 776 丛及该区 35 株乔木保持，水体与其余五区签名相同。未发布候选。见 `edit.py`、`edit.json`、`edit.log`。现有 region 协议同稿直报未变字段和重复情况，锁层后报告允许键、当前倍率或丛数差值。未以题词改选层。邻区含步道的 land2、land3、land4 仍不开放独立低层局改。
- 读取 r007/wild、p1 的原 WIR、三次正式 E 回执及事件。仅在内存还原移植前参数，回放焦点与原双案，在补看回合模拟同段复测及请求，沿用已记录的选树结果。原稿、A、B 两种原机位共十二份图像哈希和保存分区参数一致。正式模型未补看、未申请改路，不计自主触发。两题七个距离与主目录各自 nature-delta.json 对齐。见 `survey.py`、`survey.log`、`{wild,p1}-topology.json`、`final.py`、`final.log`、`{wild,p1}-final.json`。
- wild 的 58 段路心分三组。组间 19.8918、107.2934、141.5258 米，到主岸 11.306、32.2872、59.0188 米。每稿 174 次路心抽样共 119 个位置，2.3 米内未命中。离线指定 20 段与 80 岸段，三稿各九点探测至 2.4 米未命中，8.139 米岸段同为 2.543 米可见。原人视水面 4354、4366、4444 px。A 仅增 12 px，没有该段可见长度或路心连通改善的证据。
- P1 的 22 段路心一组，岸距 57.4185 米。每稿 66 次、45 个位置。离线指定 7 段与 21 岸段，九点未命中，三稿均见 10.07 米。两题路心只是线段，点测不覆盖全路，无法证明安全或取水可达。两个提改均为 requested、applied=false。若由公共流程交接场地负责人及 F，按规约传递同 source、task 和 variant 的三项观测与请求事件。没有修改道路或共享入口。
- 反例中沙地旁接赭色步道，初版跨材质误认两条边，已限定同种铺装连续两边并重跑。另测撤掉铺装、无主水、1.5 米处遮挡、无效命中行号、直接保留提改、补测后提改及旧回执重复。只做本线专项，未调用真实模型、整套回归或封存题。

### 18:12 · 代码提交与专项，待合并、待实测

- 实现 `281b1f26ab878cb3f177913bd3c0ab28e275a76c`，直接父提交 `0190aa4`。本轮局改诊断与路段观测为同一独立增量，提交只含九个板块文件。
- f114 工作树使用主目录虚拟环境执行 `python -m pytest -q tests/test_mas_nature_path.py tests/test_mas_nature_trail.py tests/test_mas_nature_trials.py tests/test_mas_nature_visibility.py tests/test_mas_nature_low.py tests/test_mas_nature_stream.py -x --tb=short`，32 项通过，见 `path/checks.log`。七个 Python 文件的 Ruff check、format --check 和 Git 差异检查通过。正式 E 是否请求补测及提改、F 是否接收均待集成实测。

## r009 · 2026-12-26 18:22 北京时间 · 追加步道净空密测

- 基线 `e1e8882` 已冻结，只在 f114 追加。已核实本工作树 wb。主目录 r007/wild、p1 的 WIR、clearance.json、canopy.py 仅只读。新证据目录 `.lab/mas_design/r009/nature/clearance/`。
- 旧逐段首中末探针 119 个独立位置未命中。外部复核沿路中心及横向两侧 0.30 米，纵向不超过 0.30 米，逐点求实际铺装高度。wild 的 2762 个位置中 27 个命中，其中路心 6 个。最低路心 0.96179 米，最低侧点 0.56669 米。P1 的 2964 个位置没有命中。目标为复核坐标、归属、密度、性能与分段复测，禁止自动干预。

### 18:37 · r007 已公布 WIR 的隔离重建，WIR-C2 本地 ENU 米

- 对照源为 wild `ab46a0e1f585`、P1 `d9982404e13d`。两份 `*-perf.json` 含完整源哈希、旧测、2 米逐点值和 2.3 米生产摘要。沿用实测顶边、方向和格点，逐位置比对独立 clearance.json。两场缺失、多出、错位、无铺装、首次命中距离与归属不符均为零，铺装 Z 最大绝对差 0。wild 最大步长 0.299875，P1 为 0.299692。
- wild 原 119 处在 2.3 米时均未命中。2 米密测 2762 处命中 27，其中路心 6。land2 的 cypress 21、needle 2，land3 的 needle 4。最低路心在段 19 点 4，坐标 [151.73886,123.89566,7.51693]，向上 0.96179 命中 land2/cypress 的 verge/15.16.1。最低侧点在段 1 点 1 横偏 −0.30，坐标 [155.65728,55.34110,5.94536]，向上 0.56669 命中 land2/cypress 的 verge/15.7.0。均为路缘伴树，选 A 的 land4 移植不改变实测遮挡。2.3 米时段 21 负偏测线多一处，共 28，路心仍为 6。P1 从 45 处增至 2964 处，两种高度均 0 命中，对照无误报。仅能说明这些点的情况。
- `perf.py`、`perf.log` 对同一构建实物先旧后新，同为 2.3 米，每稿五次墙钟中位数。wild 0.156 → 0.408 秒，P1 0.098 → 0.295 秒。不含场地构建、渲染和模型。密测增加成本。早期不同系统负载下的探索计时见 check.log、batch.log，不外推为线上保证。
- `final.py`、`final.log`、`*-final.json` 为历史选点、A/B 和选案回执加模拟补测及提改。wild 指定段 19，三稿全线和单段在 2.3 米逐稿核对命中行和段凭据，模拟引用 A 的第 3 行（从 0 起）登记，applied=false。P1 模拟段 7 复测未命中，单独登记到岸间隔。两场三稿的原俯视、人视哈希及最终分区均与历史一致，零重试。未调用真模型，未创建新生成结论。
- 首轮出现四稿上下文 32469 字符超限。仅在 E 上下文对完全相同的净空表引用先前稿，事件保留全文，引用可回查，重跑通过。实测能力仍受离散采样、单区单种铺装和可追踪树块限制。E 是否主动选段和提改、场地负责人或 F 是否采纳均待集成实测。接线沿用原事件，见 `spec/design/mas-nature.md` 的 TrailProbe-1。

### 18:38 · 本地提交与验证

- 实现 `a0d6feeabb29968f0e558eff3854f3f7adc65b16`，父提交 `e1e8882`。仅改板块实现、专项和两份 Markdown。未写共享入口或集成树。
- f114 本地 wb 与主目录虚拟环境执行 `python -m pytest -q tests/test_mas_nature_clearance.py tests/test_mas_nature_path.py tests/test_mas_nature_trail.py tests/test_mas_nature_trials.py tests/test_mas_nature_visibility.py -x --tb=short`，28 项通过，见 `clearance/checks.log`。含坡面、异区和悬空同材质、缺测肩部、共端点、不同探测高度、批量与逐点求交、同段复核和上下文引用反例。七个 Python 文件的 Ruff check、format --check 与 Git 差异检查通过。

## r009 接续 · 2026-12-26 18:49 北京时间 · 开发中

- f114 / mas/nature 从 139d55e 增量开发。只读 2dbad0c 和主目录 r008 已公开的 wild、p1 回执、事件和 WIR。证据在本树 `.lab/mas_design/r009/nature/correction/`。不改集成入口或冻结提交。
- P1 实跑四轮选 A，理由长 349/348/348/348 字，读数均为 0.7.4 的 818、1245。四轮退回后原稿被保留。wild 首轮仅 B 的 10.11.0 格边净距不足，下一轮 A、B 同树均失败，后三轮坐标相同。旧纠正要求完整重交，已合法落点也发生变化。
- F 把 wild 的第 0 行到岸间距 70.5529 米与跨路组间距并列。预期分开标识、只限 E 修正错项、完整复验，不选树、不代填坐标、不裁剪文字，不以移树代替道路修复。

### 18:59 · 真实首跑归因与离线工具验证分列

- 已公布实跑来自 r008 的 2dbad0c。P1 选案四次失败，真实结果仍为 draft。真实 wild 未进入 A/B 观察，F 否决步道连续性与净空证明。wild 真实 gap 记录 [1,3,4] 分别是组间 133.2245、86.7291、65.1813 米，记录 [0,2,5] 是到主岸 70.5529、26.3599、16.6297 米。首项岸距不能用于断路长度。P1 只有到岸记录 0，84.4594 米。
- 本线只读 WIR，离线证据 `.lab/mas_design/r009/nature/correction/`。read.log 和 position.log 逐行反解首轮与后续真实落点。首轮 wild 的 B 第 0 行树 10.11.0 位于格 [9,11]，东 170.245、北 148.74 米，局部 u=0.947300966、v=0.349666667。固定北坐标的本格留边区间为东 [166.351,167.078]，固定东坐标则为北 [149.085,156.604]。后续真实 A、B 的 u 分别为 0.972009994 和 0.044233399，两者都不在 [0.09,0.91] 内。第二株 9.10.0 的两稿格边检查均通过。
- `*-replay.json`、replay.log 的首轮选点和提案沿用真实回执，纠正为模拟。P1 源 344673a1ba3f，模拟 E 仅回复短 reason，保留 A、原读数和完整 routeRequest，登记 toBank 且 applied=false。wild 源 0c1892f3565a，模拟 E 自选 B 的北坐标 150.6 米，A 和 B 其余三处锁定。A/B 均通过试建与同镜观察，模拟终选保留原稿，无自动采纳。两例旧稿已有的各视图哈希均与历史相同。P1 三稿各 2112 个独立净空点，wild 三稿各 5185 个，2.3 米内未命中且无缺测，三稿凭据各自相同，不能证明通行。
- 规约 `spec/design/mas-nature.md` 已写入 NatureCorrection-1。E 原调用链已接入，未改共享代码。请集成在 `wb/review_signals.py` 的 trail 保留 gapIds、区分组间与到岸，并让 F 沿用密测 hitCount 和抽样说明，避免用 hits 的摘要行数重算。原 F 对连续性和净空的要求不变。仅限格内留边和字段长度纠正，区间不承诺株距或整树边界，其他错误仍需全量校验该提案。实际 E 是否按字段修正和 F 是否正确区分证据待合并后实测。

### 19:00 · 本地提交，待集成

- 代码 `80d95243c9d5906389b9bf65aa2c55ee04f9a82d`，父提交 `139d55e`。工作树 f114 的 wb 与主目录虚拟环境执行 `python -m pytest -q tests/test_mas_nature_correction.py tests/test_mas_nature_clearance.py tests/test_mas_nature_path.py tests/test_mas_nature_trail.py tests/test_mas_nature_trials.py tests/test_mas_nature_visibility.py -x --tb=short`，35 项通过，见 correction/checks.log。含两轴弯曲地格、跨稿同树、越权重交、四轮越界回滚、嵌套理由、错误读数仍拒收、断点恢复重新验完整稿。六个 Python 文件 Ruff check 和 format --check、Git 差异检查通过。
- `verify.log` 对 P1 A、wild 原稿、A、B 的分区数据作规范序列化再构建，资产标识前缀依次为 7208fb827ea6、7e8368e7fa90、37a45381d435、1a4aa983bac0。原分区签名与 WIR 一致，试移只变 land2，原测量、路网与间距和逐稿净空凭据重建一致。未写正式 WIR、未调模型或运行整套回归。模拟结果不能作为正式自主修复或步道验收通过的依据。

## r010 · 2026-12-26 19:15 北京时间 · 开发中

- 从 f114 / mas/nature 的 8693fd0 追加。r009 冻结，主目录仅只读 r008 已公布 wild、p1 证据与调用虚拟环境，不接触新题或集成树。已核本树 wb。隔离证据目录 `.lab/mas_design/r010/nature/route/`。
- 权限核对。A 确认分区与地貌，B 仅能在 shape.trailAreas 指定非农分区。区域 E 的 detail.path 受该表约束。open_land.landscape 按区调用 land_trails.route，溪流地形可换用内圈，watershed.trail_points 按种子移动内结点。当前 WIR 无授权的任意控制点、跨区或建桥字段，region 局改也不提供。目标为同区同岸局部试案实测及跨界明确拒绝，不写路线或代选。

### 19:26 · 旧实跑证据与隔离试建

- 真实旧证据仅限 r008 已公布的 wild、p1。wild 的 `ends/land3-1-path.png` 能看见一段铺面，不能推断跨区连接。独立 `mesh-bank.json` 给出三组实际铺面间距。本线仅只读旧源，未操纵模型、集成树或新题。
- `gaps.log`、`wild-probe.json`、`compare.log` 对 wild 源 0c1892f3565a 的铺面顶三角和主水面及水洼投影重测。三个铺面间距与独立记录差均小于 1e-8 米。land2 至 land1 最近铺面相距 131.4946 米，最短连线穿水 18.9607 米。land3 至 land1 相距 83.7595 米，最短连线未测到穿水，仍跨区。land3 至 land2 为 63.6706 米，最短连线穿水 16.6455 米。三案均拒绝。最后一组另测由路段 48 起点至 38 起点的直线，穿水 14.7701 米，与最近铺面连线分列。上述穿水长度仅描述所测线，不证明所有可能线路必须跨水。
- 首次试算按单一平面多边形归组，有些相接条带网格仅共享端点，误报铺面不可核实。已改为复核真实顶边和共用 XYZ 结点，按对应路心组取接触铺装，距离仍在原投影上计算。未借此补面或强连。
- `final.log` 和两份 `*-production.json` 记录真实 WIR 上的模拟 E 回执，绝非真机自主选线。两场均沿原生产入口先试两案再保留原路，每场 3 次模拟调用，0 次重试。各案宽 1.4 米，净空测至 2.3 米，纵坡比上限 0.17，仅为本次模拟设定。每案提交独立折点，均在同一原路心组内。原 WIR 分区值、原实测、各区含水面全部网格签名不变。试面和请求均有可复核摘要。
- wild 段 1 至 4 起点间。折点 [111,10.5] 最大纵坡比 0.37433，185 点有 2 处命中，路心 1 处，最低侧点 0.08832 米，因坡度与净空拒绝。折点 [105,13.15] 最大纵坡比 0.06165，161 点未命中，新增投影面积 3.856 平方米。P1 源 344673a1ba3f，段 0 至 1 起点间。折点 [31.5,34.3] 最大纵坡比 0.06909，212 点未命中。折点 [34.3,34.3] 最大纵坡比 0.10047，215 点有 10 处命中，路心 4 处，最低侧点 0.02855 米，拒绝。四稿试面相对要求带状投影的面积差均小于 0.000001 平方米。未命中和 measured 不能证明可通行。
- 另在专项中实建同一区内两组相隔 12 米的铺面，有地表支承时允许 E 的两种不同折线试面，无支承、台阶、跨区、边带涉水、错号、实际铺装失效、坡度或净空不满足时拒绝。没有可移树时也可主动提出试线、依据失败改案并请求交接。断点未被正式修改。

### 19:27 · 里程碑候选，待合并和真实调用复核

- **代码 SHA** `a0989147b6d8ba50f4fe77ed21a8867171cbc16e`，直接父提交及本线可退回点 `8693fd0f06619c67322e136e60c846a5b2f04588`。独立增量只含 6 个板块文件。若集成不采纳，继续保留已锁的 r009 候选。没有改动共享源文件或历史。
- **生产入口** `open_land.generate → nature_trials.build → Scheduler.ask(E, propose)`。选树之前可返回 routeTrial，`nature_route.measure` 在原实物上构造独立贴地试面，`nature_clearance.preview` 密测。原事件 nature_route_trial 和回传 routeStudies 支持 E 重提或保留。仅登记提案，未正式铺路。
- **最小接线** 已有 E 入口无需改动。如需在场地复核显示，集成可通过 `review_signals.trail` 按 source、task、trial、receipt 关联 nature_path_request 和 nature_route_trial，显式保留 applied=false，不覆盖保留稿数据。B 尚无控制点写入、跨区协调及过水结构协议。正式施工须另有版本化 WIR 表达及授权，见规约 TrailStudy-1。
- **专项通过** f114 确认 wb 来源后用主目录虚拟环境执行 `python -m pytest -q tests/test_mas_nature_route.py tests/test_mas_nature_correction.py tests/test_mas_nature_clearance.py tests/test_mas_nature_path.py tests/test_mas_nature_trail.py tests/test_mas_nature_trials.py tests/test_mas_nature_visibility.py -x --tb=short`，42 项通过，见 `route/checks.log`。4 个 Python 文件 Ruff check、format --check 和 Git 差异检查通过。
- **未验及限度** 未调用真实模型、未跑全量。真实 E 自主试线与主动返工、F 读数和候选合并后效果待集成验证。离散净空、局部纵坡与贴地投影不等于全程人体通行。跨区、涉水和写权缺口仍在。分支保持稳定，等候审阅。
