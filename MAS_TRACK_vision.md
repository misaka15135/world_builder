# vision 板块记录

## r005 · 2026-12-26 15:27 +08:00 · 开发中

- 基线 9ca7ec1，独立工作树 b3d4，分支 mas/vision。主目录虚拟环境已核验加载本树 wb。
- 目标为匿名双视角逐实例、逐部件观察，给 E 提供可核查的返工依据。先回看 r004/w4 和 verification/diagnostic/new 的图片与事件，再以遮挡、错物、正例做专项实建。
- 只改 vision 边界。模型、全量回归、合并实测交集成。证据留在本树 .lab/mas_design/r005/vision/。

### 15:29 +08:00 · 旧例定位

- r004/w4/content.png 和 content_trial measured/observed/diagnosis 显示同桌五个直接接触叶件，旧事件两图 partPx 为空，诊断依据缺少件号。当前 9ca7ec1 已在 record_geometry 补录 contactPaths，仍按逐图总和判可见。
- r004/verification/diagnostic/new 的 A 站位/近景是 [1286,294,0,290] / [3132,635,0,609]，B 是 [140,768,341,0,148] / [342,1698,867,0,317]。第 3、4 件分别双图不可见，实物存在，不能判缺件。
- 拟保留 station、原近景及 guard 对照，用当前实例重新取证，Q 仅接收匿名编号、几何和图像。接入点限定 content_trials.record_geometry、describe 和保留前复核。

### 15:34 +08:00 · 回放和初测

- 旧网格复拍六张控制图哈希与支承像素一致。按现有同组直接接触顺序补得 w4 站位 [111,663,427,37,13533]、近景 [351,7014,1732,343,21158]。模拟选择 ccw，原 A 第 3 件、B 第 4 件从双图 0 恢复为站位 0、补看 339 和 254。仅证实曝光和件号。
- 首次专项 5 通过、1 失败，见 initial.log。背面贴片在反向近景中表面可见，却没有形成外轮廓。增加独立 surface 类型，同点 outline 保持不确定，继续验证。

### 15:39 +08:00 · 待接线、待合并

- 代码、专项与规约提交 `6ecd1a6`，VisionContent-1。全场景一次栅格同时提供原图和部件编号。固定双图用于复拍，实建后按弱件生成最多三个机位，Q 可自行选一个近景。匿名特征核对件号、点位、双图像素、实测轮廓、贴面和承托。只输出改稿依据与附加否决，不替 D、E、F 判断用途。read_blind 和 frames 原调用及返回结构保留。
- 使用主目录虚拟环境，命令均在 b3d4 执行。证据目录 `.lab/mas_design/r005/vision/`。首次贴片反例修正后 19 项通过，见 targeted.log。补充无效镜头、旧格式、站位偏移验证后，`python -m pytest -q tests/test_mas_vision_content.py tests/test_content_trials.py tests/test_responsibility.py::test_blind_negation_does_not_get_a_second_opinion --tb=short` 22 项通过，58.65 秒，见 final.log。含 Blender 隔离实建与模拟 Q。四个改动 Python 文件 Ruff check、format --check 及 git diff --cached --check 通过。
- 设置 PYTHONPATH 为本工作树，`python .lab/mas_design/r005/vision/replay.py D:/TongJi_Bache/RIKA/world_builder/.lab/mas_design/r004` 逐案复核资产、控制图哈希、承托与逐件像素，见 replay.log、base.json、A.json、B.json 和同名前缀 PNG。六张原图复拍一致，补图 A-ccw.png、B-ccw.png 中受遮挡件暴露，站位仍不可见。脚本按覆盖量模拟选择与件内点命中，不计语义或自然生成通过。
- `python .lab/mas_design/r005/vision/hook.py` 在进程内临时接入 record_geometry 和 describe，以旧双字段模拟回复完成一次基底、两稿和单件修订实建及 guard，见 hook.log。未修改 content_trials。后续站位校验和补看无效回退由最终专项与回放覆盖。
- 集成申请见 [规约](spec/design/mas-vision.md) 的接线段。替换 record_geometry 函数体、转用 ANGLE 与 BLIND、在 describe 展开增量、原状和新稿送 F 前调用 eligible。无视角增益不追加 Q 调用。旧双字段仅能证明直接接触件的共同曝光，须 F 独立复验。间隙仅核对两件间可见承托面和指定贴合处，不能判断内腔、承重或用途。
- 待验为真实 Q 的补看选择和结构化判断、E 主动改稿、D/F 否决或保留、合并后的自然语言新题和原基准、保存重开与局改。本树未调用用户模型、启动全量、推送、打包或变更调度。交审阅及集成。

### 15:55 +08:00 · r005 集成候选 1f11118 只读复核

已接线并真实触发原状观察，未触发内容实建返工。只读主目录 `.lab/mas_design/r005/{w4,new}/` 下的 requests、roles.json、events.json、PNG 和旧网格。以本树 009edfa 的相同投影实现，在内存核验实建资产和 cellsHash，按记录相机复算全景掩码、单件掩码及未裁剪顶点范围，五个 W4 镜头的 RGB 哈希均与事件一致。建筑 ENU 米，水平视场角度，图幅 420×252 像素。未调用模型、改动冻结代码或写入集成目录。

**真实调用链**　W4 t2/base，`level1/room1/workbench1/top1`，assetHash 前缀 ba74fdf9，cellsHash 前缀 944af20c。以下为 requests 文件名前缀。Q `0ca8d656` 看站位后在 front、left、right、high 中选 high。Q `8b485691` 仍只看站位图，另收到 station、high、opposite、cw 逐件像素，想核实隔板和底板的连接，再选 high。ccw 未增加弱件曝光，未供选。Q `aaa887ee` 实收 station 和 high，图像哈希前缀 5ea9170f89bf、bc7540517295 与两张 content-t2-base 图片及 measured 一致。第二次选角沿用固定近景，因此没有第三张图或 extra 文件，没有漏发已选图片。Q 在站位看见敞口结构和竖板，近景只见右侧局部，连接与用途仍未知。

**逐件核查**　下表为全景可见像素 / 同镜头只投该件的画内像素，分母已经裁框，不能代表完整轮廓。列名对应原图与实际补看候选。

| 实物 | station | high | opposite | cw |
|---|---:|---:|---:|---:|
| 编号 5，piecePart2，盒前灰片 | 541/541 | 0/0 | 333/429 | 89/428 |
| 编号 6，piecePart1，浅色底板 | 6790/9302 | 7859/13349 | 5103/16506 | 3216/14520 |
| 未编号，piecePart6，竖隔板 | 1292/1292 | 0/0 | 2198/2209 | 3213/3213 |

- 5 在 high 的未裁剪最小坐标约为 [513.5,417.6]，完全出框。controlCommon 和 pairCommon 均为 [1,2,3,4,6]，排除 5 正确，direct 仍有 5。6 在 high 延至 [810.7,418.5]，同时存在裁框和局部遮挡。其 7859 像素不能证实整个盒体看清。隔板在 high 最左 x 约 517，完全出框。它落在底板上，未列入只收直接接触台面的六件清单，Q 选角时拿不到该件覆盖量。cw 在原实物上有诊断价值，未被 Q 选中。
- 盲辨 8 条均入表，discarded=0。第 4 件 high 有 1090 像素，Q 仍报 unclear，原点 [117,204] 在 verify 提前返回时未进摘要。2、3 的文字外观也与实际命中不符，例如 high 的 [38,211] 命中棕色 workpiece1，却被称为蓝灰长条。[101,244] 命中深色 toolGrip1，却被称为棕色板。seen 只核实位置和对应几何，不证明语义。
- E `a1854890` 收到的 baseline.blind 和 vision 与 observed 对应字段逐项一致，eligible=true 仅允许送审。候选表和选角理由留在 selection，未随摘要传 E。E 提出 A、B，但特征引用未通过原文校验，referred、declined，未形成内容返工闭环。content/audit.json 所存最终站位和近景图像哈希已变，同组路径未变、六件像素相同，不将旧 Q 判断当成最终图复验。
- new 对照，Q `fb67052c` 选择 left，`7c28aab3` 实收两图。两图承托面 33268、57309 像素，contactPaths 与 parts 均为空，保留 unknown，无补看选择。E `c74e70d0` 收到 eligible=false。空清单与已有件出框分别记录。

**下一轮最小接线建议，未实施**　在 vision_content.record_geometry 首次 BLIND 让 Q 可选返回一次 relook，填写本稿图号、件号或像素点、疑义及希望的观察方向，也可明确停止。仅在主动请求时复用 supplement 候选，把点位反查至同组实际叶件，对非直接接触的上层件另给匿名编号，不改变 direct。向 Q 提供该件逐镜头画内、可见、裁框信息和实际可选方向，由 Q 选不同镜头或放弃。固定两图与首次未知结论保留，另记所选图哈希、独立盲辨及前后差异。describe 向 E 传递未决点和补看差异。验收查真实 Q 主动请求、所选新图实际送达、同件疑义是否解除或保留，以及 E 据此修订或拒绝。无请求、无增益和空台均不自动挑图。

## r006 · 2026-12-26 15:59 +08:00 · 开发中

- 从本板块冻结提交 009edfa 追加，主分支尚未包含 r005。集成候选 1f11118 已有 record_geometry、describe 和 eligible 接线。工作树仅有上一节现场复核的本板块日志，已核对本地 wb 来源。
- 先确认同组直接接触和逐层承托编号，再让 Q 基于首次匿名盲辨选择是否补看。保留原始点、实测命中、冲突、初始失败与主动拒绝。空台不得借用邻物，固定图和原硬约束不变。只做专项实建与隔离回放。

### 16:09 +08:00 · VisionContent-2 专项完成，待合入候选

- 原状同组直接接触编号不变，按实际承托链追加上层件。试建只核验当前实例。Q 在首次盲辨中按原点或件号提出一次疑义或停止，核验命中后自行选角或拒绝。程序量测全景可见像素、单独画内像素和触边，拒绝错物、重复图和越界请求，不指定优胜角度。初始失败、可用方向、选角与额外核验独立保留。证据按所选实物归属，原件的直接接触和固定视图不扩张。
- 在 result.vision 返回 unclear 原始点、掩码实际命中、未编号邻件来源、点位 RGB 和冲突。有效点未命中所述件、目测 RGB 与实际任一通道相差超过 64 均降为不确定。未声称核验自由文本语义。补看无效时保留实际选中图哈希和首轮未知。空台返回无绑定目标，拒绝从周围图像取得实物肯定结论。
- 核验使用主目录虚拟环境与本工作树 wb。证据在本树 `.lab/mas_design/r006/vision/`。命令 `python -m pytest -q tests/test_mas_vision_content.py tests/test_mas_vision_relook.py tests/test_content_trials.py tests/test_responsibility.py::test_blind_negation_does_not_get_a_second_opinion --tb=short` 35 项通过，38.20 秒，见 targeted.log。含 Blender 隔离三件装配、错指、全覆盖仍主动请求、空台、选择无效、拒绝、重复图及补看解析失败。随后对同一间隙用例补充贴合断言，单独重验 1 项通过，见 gap.log，不重复计数。改动的五个 Python 文件 Ruff 检查与格式核对通过。
- 设置 PYTHONPATH 为本工作树，`python .lab/mas_design/r006/vision/replay.py D:/TongJi_Bache/RIKA/world_builder/.lab/mas_design/r005` 读取 W4 和 new 旧网格与首轮真实回复，r006 请求和后续操作为模拟，见 replay.log、w4.json、new.json、w4-cw.png 及两案固定双图。固定四图哈希与完整原视图记录一致。W4 追加 14 个上层件，原六件不变。旧第 4 件不确定点 [117,204] 命中 4，RGB [115,137,142]。旧第 2 件 [38,211] 实测 [143,78,48]，原述蓝灰，未提供目测 RGB，因此只并列保留。第 5 件仍不在 controlCommon。
- W4 模拟按 [280,180] 定位隔板为第 10 件，下接第 6 件。station 为 1292/1292，high 为 0/0。Q 可选 opposite 2198/2209 且触边、cw 3213/3213 未触边。模拟选择 cw，补图哈希匹配 r005 已有候选，点位命中 10，重复请求被拒。new 空台模拟越界申请未触发补看，无可保留物件。上述结果只证明编号、执行与证据传递，不证明真实 Q 自主选择或活动成立。
- 沿用候选 1f11118 的生产入口与接线，集成审计应另查 vision.relook.view、selection.candidates 和 upperPaths。该候选的 content_revision.resolve 只接受首轮盲辨原文，已在规约提出同稿补看引文接入建议。未运行应用、真实模型或全量。待集成核对真实首次盲辨、按疑义自主选角、E 修改或拒绝、D/F 与最终保留稿。
- r006 代码、测试、规约和取证提交 0ab17ab。本树独立追加，r005 的 009edfa 未改动。

## r007 · 2026-12-26 16:19 +08:00 · 开发中

- 冻结提交 2b3a783，当前独立工作树 b3d4，已确认主目录虚拟环境加载本树 wb。首层入口与 r005 实测提交 1f11118、当前主线 5637f13 的 floor_review.py 一致。仅追加 vision 代码、测试和 Markdown。
- W4 原回执 r005/w4/requests/f754c0d217554edc86cc1ca75f709856.json 实际发出 level1/room1、level1/room2 两组匿名构件。Q 按同一 ID 分别交 4、2 条不同观察。events.json 的 floor_review 决策从 parts 到 incomplete，旧 recognize 按总行数先拒绝，未保留逐室证据。
- 目标为按实际发送范围归档、区分异室与重复、限定未决澄清。匿名阶段不评活动是否达成，缺证或有效否决不得由程序改判。仅用旧回执和隔离测试。

### 16:26 +08:00 · VisionRooms-1 完成专项，待接线

- 新增 wb/vision_rooms.py、tests/test_mas_vision_rooms.py。只对实际发出的房间 ID 集合核对，分列同室多项、重复、混室、额外编号、漏室、非法行。保留各室有效原文，按原清单顺序归档。只允许 Q 对尚无有效回执的非空房间澄清一次；已答室不再发送。显式 uncertain、conflict 不用正面观察覆盖。缺证返回保留原稿的 uncertain 摘要。未改共享入口。
- 本树证据 `.lab/mas_design/r007/vision/`。设置 PYTHONPATH 为本工作树，使用主目录虚拟环境执行该目录 `replay.py D:/TongJi_Bache/RIKA/world_builder/.lab/mas_design/r005`。旧入口复现“盲辨范围不完整”。新工具读取同一 f754c0d2 原回执，清单哈希 4b4b92fa253f，原 4+2 行完整归入两个实际编号，无重复、漏答或澄清，未给出活动通过结论。见 replay.log、w4-replay.json。
- 同参数执行 hook.py。按规约仅在内存中对 floor_review.inspect 插入建议接线，W4 已存 WIR cellsHash 1b83e2576f94，原清单复核相符。完整组将两室 6 行交后续模拟活动复核；故障组第一轮只答第一室，第二轮只发第二室，跨室回执不能覆盖第一室，保留有效 4 行与第二室缺证。两组均保留源场景，后续未使用真实模型。见 hook.log、hook-complete.json、hook-unresolved.json。
- `python -m pytest -q tests/test_mas_vision_rooms.py tests/test_floor_review.py::test_activity_verdict_must_cover_distinct_actual_rooms tests/test_floor_review.py::test_inspection_does_not_require_visual_permission_or_send_any_image_for_parts --tb=short` 共 19 项通过，3.00 秒，见 final.log。两个改动 Python 文件 Ruff check 与 format --check 通过。17 项单模块初测与此重叠。
- 接线申请见 [规约](spec/design/mas-vision.md) r007 节。此工具只确认归属与覆盖，无法据无编号的文本识别语义串室，也不自动裁决自由文本中的用途。当前全局 F 流程仍可能在首层待复核时给出肯定结论，首层警告须保留，整题不得据此计通过。待集成验证真实 Q 的匿名读取、未决澄清、活动核查与后续复核。未跑应用、模型或全量。
- r007 代码、专项与规约提交 a54ab3c，从 2b3a783 独立追加，等待集成候选复核。

## r008 · 2026-12-26 16:46 +08:00 · 匿名实物在场证据，开发中

- 从冻结 a094c37 独立追加，b3d4 工作树已核对本地 wb。只读核查 r006 实测 c548a7d 与本树的观察入口一致。new 第 18、19 条为测量、格式错误，原 8 条点位来自第一轮，第二次仅修格式，未发图。W4 第 33 条测量后未申请补看。两例都没有真实第三张图。
- 拟给出支承面、限定范围无直接接触、已绑定件画内被遮、无投影未决及逐点拒绝回执。只回放旧证据与专项样例，不改取景、构图、选案或共享调用链。

### 16:55 +08:00 · r006 正式回执复核

证据只读自主目录 .lab/mas_design/r006/{new,w4} 下 events.json、requests 与近景 PNG。下述序号从 1 起。图像哈希、请求 ID 及资产哈希记前缀。

- new 第 17 条 Q 63a4aff0 选 front 以核查柜体前方。第 18 条所选 level1/room1/altar1/displayCounter1，资产 d1548c665c、cells 64c425731b，touch 和 contactPaths 为空。首看 Q 06b32a86 实发 station、front 两图 c1a881b9a9、cf35d5fa2c，420×252 px，parts 与 upper 均为空，supportPx 为 32592、52500。首答 8 行均为无编号的 seen 轮廓或表面，附停止理由并照抄 upper=[]。第 19 条报字段错误，Q 7daeb92f 仅收到 previous 中的 observed、unknown、upper，无图、无 features。第 20 条沿用首答点位，旧版 rejectedPoints 留有实测，丢失逐点原文和拒绝原因。没有补看。
- new 左上原点站位 (250,170)、(300,150) 命中承托实体，RGB 均为 [244,224,183]。另三点 (120,205)、(90,190)、(145,230) 分别命中 panel2、handle1、handle2。(330,45) 为背景。近景 (250,120)、(250,95) 均命中 wainscot1。E 0b815ed7bb 等收到 baseline.vision，eligible=false。后续提案未得到可观察的内容草稿，第 31 条拒绝。观察修复不等同提案修复。
- W4 第 32 条 Q d5ec81ef 选 high 查看物件间隙。第 33 条 level1/room1/workbench1/top1 资产 eea1b43f8d、cells f9a8829448。Q bf1c8c46 实发 station、high 两图 14af7a63cc、fb51ce18a3，承托实体 36429、22775 px。直属件 1 至 4 对应 stockSheet1、workpiece1、toolGrip1、knifeBlade1，双图像素依次为 633/1176、9152/22845、1583/782、225/749。另有 10 个上层件，含 6 号 ruler1 的 1035/3064 和其上 9 至 14 号刻度。14 件均非零。
- W4 第 34 条首答 8 点均命中所报 1 至 4 号。3 号 (368,164)、(410,166) 均为 [31,46,56]，与文字所述黄色不符。1 号文字浅米色与取点 [66,34,30] 也不符。未附结构化颜色，文字冲突仅为人工复核，不能自动判色换件。Q 未交 relook，状态 notRequested，不代表拒绝或取图失败。E c29b53f94c 收到 eligible=true 仅表示可送审，因位置和使用要求不符转交，第 37 条拒绝。两例都未找到 C 收到 baseline.vision 的请求。

### r008 专项完成，待合并及应用验证

- 新增 VisionContent-3。Q 可自主提交 carrier/seen、target/missing 和 target/occluded。按已绑定实例、顶面三角形、直接接触及同机位单件与全景覆盖核验。裸零像素、侧面点、邻件、异组接触均不能据此确认无件。保留逐行拒绝、停止原由与未核实件号。样件整组不可见时记录 visibilityVeto 并沿用原拒绝路径。无自动补看，不改 art 或选案。
- 本树 .lab/mas_design/r008/vision/ 下设置 PYTHONPATH 为工作树根，从该根用主目录虚拟环境执行 `python .lab/mas_design/r008/vision/replay.py D:/TongJi_Bache/RIKA/world_builder/.lab/mas_design/r006`。before.log 中旧版重现两案原 vision。新版 replay.log、new.json、w4.json 逐一核对旧网格、原机位、图片哈希、实际发送的件号、参考点和双图像素。按旧答离线回填，未产生新模型结论。
- new 实测 topPx 为 29249、52500，两个承托点都在上表面。8 条原声明仍按目标特征拒绝，保留 2 个承托、5 个邻件、1 个背景及原因，无编号件且 scope=noDirectContact。仅过滤与实发一致的 upper 回显，离线回填由 2 次减为 1 次。W4 topPx 为 28869、22775，未核实件 5 至 14，保留未申请。两案未追加图。
- `python -m pytest -q tests/test_mas_vision_content.py tests/test_mas_vision_relook.py tests/test_mas_vision_presence.py tests/test_responsibility.py::test_blind_negation_does_not_get_a_second_opinion --tb=short` 共 30 项通过，48.21 秒，见 targeted.log。含 Blender 隔离三件样例前图第 3 件全遮、反向可见，脚本 Q 自选补看。另测投影缺失、未完全覆盖、整组拒绝和空台反例。四个改动 Python 文件 Ruff check 和 format --check 均通过。早期 29 项与本次重叠。
- E 复用原 describe，无须另接。C 需要同一局部回执时由集成在转交点取 vision_content.receipt(proof)，不得传回 Q。见 [规约](spec/design/mas-vision.md) r008。最高水平面和包围盒接触不能证明语义用途或全场不存在。真实 Q 能否提交新类别、主动解决未覆盖件和色义冲突，E 是否据此返工及 C 能否收到回执，均待集成核验。未调模型、未跑应用或全量。
- r008 代码、专项与规约提交 b65e3d9，从 a094c37 独立追加，待集成复核。

## r009 · 2026-12-26 17:08 +08:00 · 首层复核证据归属，开发中

- 保留已交 83303ae，核对 mas/vision 独立工作树 b3d4 与本地 wb。只读 c548a7d 的 floor_review、fixture_review、sight 和 r006 两题实测。目标为验证逐室实发、同稿局部回执和补证归属，区分陈旧证据与有效否决。仅追加本线工具、专项和规约，不替代首层活动判断或共享接线。
- new 第 39、107 条承托责任在 room1，局部第 57 至 60 条取证与第 110 条门口图在 room2。两组短名相同，完整路径不同。W4 第 54 条实发 room1 门口图，7 组中 5 组为零像素。先核查既有约束再补缺口。

### 17:17 +08:00 · 正式证据归属

- 只读主目录 .lab/mas_design/r006/{new,w4} 的 events.json、requests、realized 和 mesh。编号从 1 起。c548a7d 已有 fixture_review.review 按组父路径筛承托任务，floor_review.bind_support 重测原承托，probe_activity 限定本室组，after_targeted 复查 D 权限和资产。留存缺口是补证未核实实发盲辨与组自身可见像素，localPending 只携引句和原因。无需另造观察器或相机。
- new 的承托任务是 level1/room1/altar1/displayCounter1，资产 d1548c66。第 48 条 room1 门口测到 altar1 5198 px。第 57 至 60 条的局部取证实际选择 level1/room2/altar1。匿名 Q d024402f 收到 9 个编号件的几何与材质、侧向及两图，图哈希前缀 5dd27c91、ffc45aed，该组正面与斜侧可见 25853、16093 px。盲辨只说三抽屉边柜及未知处。后续 Q ecf4437f 结合任务和该室组给出 missing。此否决只归 room2 该组，没有给出某一叶的可见性证明。第 79、80 条 room2 门口图分别来自 d1548c66 与试稿 1765b293，试稿新增 assembly1 390 px，第 105 条回滚。并未证明缺物结论实际迁移到 room1。
- new 的 after_targeted 在第 107 条重绑原 room1 承托，第 108 至 112 条改从全层取证。Q fa0a5905 实发 level1/room1 和 level1/room2 两组匿名构件计数，分别辨作桌椅灯具、书架与展示柜。Q 1ce48d85 自选 room2 补证，Q 1f4ff381 仅收 room2 盲辨、活动、原需求和该室门口实测与一图 ea8683255a。原稿 altar1、archive1、pendant1 可见 2866、1275、920 px。该室由 conflict 到 uncertain，path 为空。第 127 条交接已认领，源稿与结果均为 d1548c66，局部仍未决。
- W4 第 51 至 56 条走 inspect → room_checks，并未触发 after_targeted。Q a7638978 同样实发两室 ID，分别辨为藏书兼木工、木工兼上色。Q 8be943e6 选 room1，Q 20698db9 仅收该室盲辨与补证，门口图 4b5c405100。资产 eea1b43f 中本室 workbench1、supply1 分别为 15383、3671 px，其余 5 组均为零。Q 给出空 path 的 uncertain，前判 conflict，另一室保持 supported，首层仍未决。

### r009 · VisionRoomScope-1 专项完成，待接线

- 仅新增 wb/vision_room_scope.py、tests/test_mas_vision_room_scope.py 和本线 Markdown 增量。probe 核对实际盲辨发送集合、有效答复、同室活动、完整组、工具和可见像素。pending 在保留稿复核局部证据归属，区分换稿 stale、异室或错叶 foreign、同稿 scoped。后者仍保留 missing 否决及原因。明确使用面才可关联原承托，不代选方案。
- 本树 .lab/mas_design/r009/vision/ 下，设置 PYTHONPATH 为工作树根。由根目录用主目录虚拟环境执行 `python .lab/mas_design/r009/vision/replay.py D:/TongJi_Bache/RIKA/world_builder/.lab/mas_design/r006`。两题原图哈希、门口观测、实发清单、盲辨及补证回执相符。首次直接比较相机 tuple 和历史 JSON list 不等，改为比较规范 JSON 后一致。见 replay.log、new.json、w4.json。
- 隔离反例把 room2 的局部组换成 room1 同名柜台，或将 room1 同名使用面混入 room2，均返回 foreign。替换成第 80 条资产哈希返回 stale，不携旧否决。正例在原稿 room2 真实叶清单上模拟 panel1、handle1 为核心，displayCounter1 为使用面，通过归属校验。W4 用其他组非零像素给零像素组申报 supported 被隔离。以上均为模拟判断，不能作为物件达标证据。
- 同参数执行 hook.py。仅在内存加载 c548a7d 的 floor_review 并按规约接线，复用真实旧 Q 回执与原网格。独立分支无 design_review，权限守卫与交接用模拟对象，未测试真实授权或交接。new 走 after_targeted，W4 走 room_checks；两题各 3 次原请求回填，传给 Q 的业务参数和图哈希相符，均保留 uncertain。new 的局部 missing 归 room2/altar1，与 room1 的支承面没有绑定。见 hook.log、hook-new.json、hook-w4.json。
- `python -m pytest -q tests/test_mas_vision_room_scope.py tests/test_mas_vision_rooms.py tests/test_floor_review.py::test_activity_verdict_must_cover_distinct_actual_rooms tests/test_floor_review.py::test_inspection_does_not_require_visual_permission_or_send_any_image_for_parts --tb=short` 共 30 项通过，2.59 秒，见 targeted.log。两份 Python 增量 Ruff check 与 format --check 通过。接线最小实参见 [规约](spec/design/mas-vision.md) r009。旧 FOLLOW 无请求号，需同步绑定，无法据裸文字事后推断归属。待集成检验真实代理与回执在换稿交接中的行为。未调服务或全量。
- r009 工具、专项和规约提交 2ad478a，从 83303ae 独立追加，等待集成接线。

## r010 · 2026-12-26 17:33 +08:00 · 光材变化后的证据复用，核查中

- 以 b341a8c 为基线，已核对 mas/vision 独立工作树与本地 wb。对照 r006/new 原始网格、试案、发送回执与 r007 试合代码，按构件计数、实测几何、图片观察及活动判断分开核查。只验同路径下内容变化，不重复跨室实验。无可复现生产缺陷不改实现。

### 17:39 +08:00 · 真实调用和保存结果

- r006/new 主目录归档只读。第 18 条原台面为 level1/room1/altar1/displayCounter1，Q 06b32a86 看到 station、front。第 48 条门口图由 Q 2fdc18ff 收到。第 108 至 112 条的 Q fa0a5905 首轮实发两室匿名构件计数，1f4ff381 的补证答复仍为 uncertain。第 121 条交接盲辨 Q 8a866d43 收到 level1/room1/reception1 的 11 行带材质零件与双图，描述为胡桃木桌，保留灯罩是否发光等疑点。该桌 top1 是随后换材的叶件，和早先取证的 displayCounter1 不同。
- 第 67 条预览 229d3e4a 与第 80 条试建 1765b293 同为 level1/room2/assembly1 五个模块。Q c231ccbb 在试建第 85 条把 1 至 3 号绑定为核心，首要 1，使用面 3，给出 match。第 90 条综合复核 verified=false，Q 8cf8bffb 拒绝，第 105 条回滚。局部肯定没有成为整稿通过。
- 第 133、135、137 条光材图原始文件哈希依次为 5cab3472、30abd3a9、efdb5c2f，三次 settings 相同。第 140 条选中 trial1，141 条因首层验收已绑定原资产而保留原稿。这些是光材试验图，未作为换色后实际发给匿名 Q 的图片。试合 8ce1f41 的 lighting_recheck 声明旧观察与验收失效；本轮没有验证其真实接入。

### 离线专项与边界

- 本工作树 .lab/mas_design/r010/vision/。用主目录虚拟环境，设置 PYTHONPATH 为本树根。执行 `python .lab/mas_design/r010/vision/replay.py D:/TongJi_Bache/RIKA/world_builder/.lab/mas_design/r006`，重建原稿、两份光材试稿和两份试装稿的固定视角与两室门口视角，验证原请求字节哈希与逐室复核。见 replay.log、comparison.json 和分稿 JSON。以下为离线重测，不是新增 Q 结论。
- 原稿及浅、深胡桃木试稿，原始资产分别为 d1548c66、6efcde24、7dd8e4c7，按配方重绑后为 aad2a479、46571da7、3df6666f，逐一对应光材记录。三份均有 343 条叶路径，路径、逐叶三角形位置、逐室计数哈希分别同为 68afa5a4、bd7537e2、283198d7。cellsHash 为 64c42573、f82a7f34、996fb486。门口实测记录含相机、组范围、可见像素，三份本室均为 83258063，实际门口 PNG 却是 a376b4a4、3447404c、8281c4ef。接待桌正斜双图分别为 7b09ee32/de706183、dc5cc2d4/06aaf4ec、9e3229be/5163669d，三份 parts 材质输入也不同。原台面两图五稿均为 c1a881b9、cf35d5fa，不能反推全稿相同。
- 试装前后各 348 条叶路径，路径哈希 b78ae9c6、计数哈希 e3b04209 相同，几何哈希从 a6121359 变为 9612967f。用第 85 条真实 verdict 包装为归属检测输入，旧 match 只在其来源稿 scoped，换至预览或其他稿均为 stale。原补证 uncertain 保留原稿归属。其他四稿均拒绝原台面绑定，旧逐室答复不能套用。
- 同参数运行 source.py，以本室同视角门口图和模拟肯定做发送方反例。真实新资产返回 stale，刻意固定旧资产号但保留旧图片哈希时返回 imageMismatch。若再删掉发送哈希，脱离原调用的旧答复可被误记为 scoped。该项是失去两个来源字段的模拟误用，真实 Scheduler.ask 会在发送副本写入 imageHashes，原 context 不含该字段。r009 scope 尚未接入，未发现真实同步调用迁移判断。见 source.log、source.json。已在 [规约](spec/design/mas-vision.md) r010 明确发出前留存哈希的最小实参与禁止裸答复复用的边界。
- 新增 5 项独立接口用例。运行 `python -m pytest -q tests/test_mas_vision_freshness.py tests/test_mas_vision_room_scope.py tests/test_mas_vision_rooms.py --tb=short` 共 33 项通过，1.44 秒，见 targeted.log。新增测试 Ruff check 和 format --check 通过。仅专项与 Markdown，未改生产、共享入口，未调模型或全量。光材采纳后按当前稿真实重拍与新 Q 复核仍待集成。
- r010 专项和规约提交 b6f4dbe，从 b341a8c 独立追加，等待复核。

## r011 · 2026-12-26 17:58 +08:00 · 预留入口的匿名复核，开发中

- 从已交 4da9f4b 追加。独立工作树 b3d4 和本地 wb 已确认。只读主目录 r007/check-1751.md 和 new 已公布证据，试合基线 597d3ba。events.json 零基第 75 条 floorParts 实际列出 level1/room1 与 level1/entry，第 76 条 residual_incomplete 在发出匿名 Q 前报地址无效。当前 WIR 的 entrySlots 有两行，构件索引 25 条。目标为只认生成规则及实发范围，复核当稿归属，不碰共享入口或封存题。

### 18:03 +08:00 · VisionRooms-2 专项完成，待集成

- 真实失败定位为 floor_review.after_targeted → room_checks → vision_rooms.physical_rows。r007/new 资产 3b5b6027d486，cellsHash 8a38a0366f92，首层 21、25 个构件，匿名清单哈希 b8fe85f2f8。旧版只接受数字房间，真实入口在匿名请求前被拒。这一步没有真实 Q 答复可供重放。更早的交接保护、E 的 defer 和末次否决不受改动影响。
- 仅扩展 wb/vision_rooms.py。按实际生成规则核验普通房间与入口，其他楼层或伪造格式不得发送。兼容旧调用，新增可选 built，按当稿房间、预留位、构件下标、叶路径、种类计数和前后哈希核对来源。匿名请求保留原字段，记录实发范围与单轮哈希，补答只发未决地址。未改共享入口。请集成在 597d3ba 的 room_checks 原 recognize 调用增加 `built=initial`，详见 [规约](spec/design/mas-vision.md) r011。
- 本树 .lab/mas_design/r011/vision/，设置 PYTHONPATH 为工作树根，用主目录虚拟环境执行 `python .lab/mas_design/r011/vision/replay.py D:/TongJi_Bache/RIKA/world_builder/.lab/mas_design/r007`。内存读取 597d3ba 的 floor_review 和 handoff.review，旧版复现“匿名房间地址无效或重复”。以真实 WIR 和原匿名计数运行模拟 Q、D 与权限，未生成新题。compat 与 current 均一次盲辨后交 D 两个地址，repair 混入伪造编号后只补发入口，denied 保留入口否决且未调用 D，protected 模拟占用入口时仍由原交接逻辑拒绝。五组均未替换原稿或报告活动通过。见 replay.log 及同名 JSON。
- `python -m pytest -q tests/test_mas_vision_entry.py tests/test_mas_vision_rooms.py tests/test_mas_vision_room_scope.py tests/test_mas_vision_freshness.py tests/test_floor_review.py::test_activity_verdict_must_cover_distinct_actual_rooms tests/test_floor_review.py::test_inspection_does_not_require_visual_permission_or_send_any_image_for_parts --tb=short` 60 项通过，5.30 秒，见 targeted.log。新增 handoff.review 最小交接用例只模拟 D 的决定。两份 Python 文件 Ruff check 和 format --check 通过。未启模型或全套回归，真实代理在入口补答、活动复核和交接上的选择仍待验。
- r011 修复、专项和规约提交 fb23606，从 4da9f4b 独立追加，等待集成。

## r012 · 2026-12-26 18:23 +08:00 · 逐叶实见与匿名清单，核查中

- 从已交 ccddfbd 独立追加。核对 b3d4、mas/vision 与本树 wb。只读 r007/new 正式证据、r008 试合 282afb7 和 facade 规约。第 55 条 activity_blind 仅发构件资料。第 57、63 条 Sight-1 有实际图片，Q 重选时收到 excludedViews 数字与 dimensions，没有这些图片。只在既有镜头和同稿实物基础上核验，不改取景、不重复申请、不代判用途。

### 18:31 +08:00 · r007 真实调用与缺口

- events.json 从零计。level1/entry/reception1/top1 属于原网格 3b5b6027，重绑资产 3af70427。Q 492f3d7b 从清单把 folio 误选为活动对象并声称进门可见。Q cca6eebc 收到 components 数据，无图，辨为桌、椅、册页与灯。fa156b6f 明确 eligible=false。后续 41985d82 在 excludedViews 和尺寸证据下仍重复原选择，7fc2cd65 再次否决。入口条目不支持分室门口，room_probe 走 dimensions。
- 实际留存 sight-t2-excluded1 的 threshold、passage、west 三图哈希前缀 7930bd1d05、b400fd9f42、a3eb8f97e0，均未出现在本题正式 Q 的 images。目视仅门外露小段、正视无桌、向西可见桌面与上方物件。记录图像和投影量不能证明 Q 见过或认出该物。第 67、68 条另一次 Q 43ec797f 收到两张入口 lab1 的近景，与接待台入口三图不同。

### r012 · VisionLeaf-1 专项完成，待可选接线

- 新增 wb/vision_leaf.py，复用 content_evidence.project 及 vision_presence 投影，抽出同机位单件覆盖计数。仅核对调用者已选的当前叶和已有图片。默认关闭，授权且有原图才向 Q 发送一次匿名核对，不重试。seen 要求实际同图命中；outside 需要独立画框证据；occluded 需要画内投影完全被挡；directContact=missing 还需要顶面点和空接触记录。无图、无权限、错误点位、无法定位等保留未证实。没有判断用途、改变镜头或替代活动否决。
- 本树 .lab/mas_design/r012/vision/。设置 PYTHONPATH 为工作树根，主目录虚拟环境执行 `python .lab/mas_design/r012/vision/replay.py D:/TongJi_Bache/RIKA/world_builder/.lab/mas_design/r007`。使用公布的原网格及原图，在内存复用 282afb7 的 facade_surface.observe 和 facade_visibility.framing。以下逐叶分类来自离线几何与模拟 Q，非真实模型成绩。
- selected.json 中接待台门外可见 120 px，其中最高水平面 34，单件投影 1540，覆盖 1420。进门正视投影 0 且整件出画。西侧实见 5406，其中顶面 3857，投影 6327，覆盖 921。上方存在 base1、folio1 两个接触件，模拟“顶面无直接接触件”未获支持。blocked.json 的室内 lab1/top1 正视投影 162 全被挡。outside.json 的入口 lab1/top1 在门外 1588 全被挡、正视整件出画。两个反例均保留未决视角。
- fixture.json 复用 handoff.observe 同型 fixture_review.measure，核对实际 43ec797f 的 parts 和双图哈希。整组正面、斜侧可见 90999、38761 px，所选顶板分别为 23399、7287，最高水平面分别为 14999、3805。现成组读数不能替代逐叶证据。见 replay.log。
- `python -m pytest -q tests/test_mas_vision_leaf.py tests/test_mas_vision_presence.py tests/test_mas_vision_relook.py tests/test_mas_vision_content.py --tb=short` 共 49 项通过，51.18 秒，见 targeted.log。三份 Python 增量 Ruff check 与 format --check 通过。未调用模型或全套，未改共享入口。外观和交接调用示例见 [规约](spec/design/mas-vision.md) r012。真实视觉 Q 能否独立指出形态、保留疑点或反驳清单结论，仍待集成按授权验证。
- r012 代码、专项和规约提交 71713a2，从 ccddfbd 独立追加，待复核。

## r013 · 2026-12-26 18:48 +08:00 · 首层清单与共用构件名，待合并

- 从 d8a838a 追加。只读 2dbad0c、r008 首跑 w1 与 new、r007/new 入口。两栋首个冲突均为货架立柱与楼梯共用 post，先复现断点，再按当稿构件生成归属核验。保持原 WIR 路径、清单计数、匿名输入和活动否决边界。

### 正式首跑存档，未重跑

- 主目录 .lab/mas_design/r008/ 各案 events.json、realized-*.json 和对应 mesh。事件、室内偏移和全稿下标均从 0 起。w1 的 41 → 42 为 parts → incomplete，new 的 81 → 82 为 parts → residual_incomplete。两案均在发出逐室匿名请求前失败。r007/new 的 75 → 76 是早先入口地址拒绝，另作兼容对照。
- w1 资产 6a6faff37518，构件摘要 9506427bb33b，共 941 件。level1/room1 清单 123 件，首个冲突是偏移 104、下标 737、structure/stairs/guards/level1/post17。737 至 740 对应 post17 至 post20。真实梯柱 post1 至 post16 位于 583 至 628，每隔三个下标一件，均未列入房间。room2 共 41 件，无冲突。
- new 资产 6cf2d509f5b8，构件摘要 1157f6b78378，共 469 件。level1/room1 清单 74 件，首个冲突是偏移 45、下标 397、structure/stairs/guards/level1/post1。397 至 400 对应 post1 至 post4，本层没有另发的共用梯柱。room2 共 38 件，无冲突。
- 四室清单均为 list[int]，无越界或重复。两案各四件均由 workroom.build 在 level1/room1/supply1 下发出。components.Index.cell 优先按 STAIRS 分派工具名，早于活动组件。subdesign.furnish 以实际下标计入房间。room1 的吊灯罩下标分别为 754、424，room2 的台灯罩和吊灯罩为 774、800 与 444、467。灯具、其余陈设及 fittings 均有本室路径。

### 离线复现与专项

- 工作树 .lab/mas_design/r013/vision/ 中执行 replay.py，两个参数依次为主目录 .lab/mas_design/r008 和 r007。使用主目录虚拟环境，PYTHONPATH 指向本工作树。读回三案的原配方、逐件内容、路径与网格摘要，逐项一致。直接执行 2dbad0c 的 draft_source 复现两次同一拒绝。将该版本 room_checks、report、activities 和 probe_activity 配合本树 VisionRooms-3 与模拟 Q 调用。见 replay.log 及逐案 continue、deny、clarify 三组 JSON。
- 两案分别保留四条 linkedParts，r007/new 的 3b5b6027d486 保留 room1 的 21 件、entry 的 25 件及两个预留位，无额外关联。三案匿名计数与原事件逐项一致。正常回执继续到活动核验，否决停止，漏答仅追问遗漏编号一次。全部模拟保留 uncertain。w1 将 737 换成同工具的真实楼梯 583 被拒。两案另拒伪路径 post999、错室、旧资产、重复、越界、同数换材。离线检查不代表真实 Q 已答复或整题通过。
- `python -m pytest -q tests/test_mas_vision_ownership.py tests/test_mas_vision_entry.py tests/test_mas_vision_rooms.py tests/test_mas_vision_room_scope.py tests/test_mas_vision_freshness.py tests/test_floor_review.py::test_activity_verdict_must_cover_distinct_actual_rooms tests/test_floor_review.py::test_inspection_does_not_require_visual_permission_or_send_any_image_for_parts --tb=short` 共 71 项通过，见 targeted.log。隔离实建含两层楼梯、货架、健身器与两种灯具，覆盖同数换室、伪本房地址、同稿节点变化和回执后复核。两份 Python 增量 Ruff check 与 format --check 通过。
- [规约](spec/design/mas-vision.md) r013 记录原调用和上游可选关联。当前无共享接线需求。代价是有歧义件时每次校验需在内存重建构件。未改共享入口或冻结候选，未运行模型及全套。待集成检查真实 Q 是否收到原清单并独立作答、保留疑义或否决。
- r013 生产修复、专项和规约提交 f890ffd，基于 d8a838a 独立追加，待集成复核。

## r014 · 2026-12-26 19:14 +08:00 · 匿名叶件支承与边界，待接线

- 从 18cdd90 独立追加，只读 984ded8 与 r008/new 已公布证据。事件 55、59、60、61、75 的实物编号、原图和机位用于核对所指物。保留既有匿名流程，不按名称推定所属、可取性或固定状态。

### 正式存档与实际断点

- 主目录 .lab/mas_design/r008/new 中，事件 55 的 C 选 workbench1/handle3 为 primary、top1 为 surface，认为它能证明上方物件可拿取。事件 59 的全组可见量中，handle3 在室内图有 44 px，近景为 0。case3 分别有 661 和 0 px。事件 60 说两张图均未显示二者，与实测不一致。事件 61 因补看机位无效、重复或数量不足回滚。事件 75 是另一组近检，不能混用两次拍摄。原模型未使用本轮工具。

### 离线复现、隔离实建与模拟选择

- 本树 .lab/mas_design/r014/vision/ 中用工作树 PYTHONPATH 和主目录虚拟环境执行 `python replay.py <r008目录>`、`python rooms.py <r008目录> <r007目录>`。分别见 replay.log、59.json、75.json、rooms.log。资产 6cf2d509f5b8、构件摘要 1157f6b78378。两组四张原图按原机位哈希一致，事件 59 双图全部 26 件的实见数逐一一致。换图后旧 ticket 被拒。
- 事件 55 的原路径对应 17 与 1 号。17 号底顶比 1 号顶面低 0.550 和 0.508 米，与 1 号无直接贴合。17 号沿 Y 侧贴 16 号约 0.003631 平方米，16 号由下层 10 号承托。18 号直接贴在 1 号上，19 号直接贴在 18 号上。没有证据把 17 号算作上层件的提手，也无据确认上层件固定或可取。
- 17 号室内图实见矩形 [249,167,259,170]，模拟点 [254,168] 命中。近景画内单件投影 189 px 全遮挡。近检正、斜两图另有 64、46 px。此处比较和点位为离线查询。单次本机两图准备约 0.72、0.82 秒，单对解析约 0.10 至 0.15 秒，未计模型。测量按需隔离，不给 18cdd90 的清单复核增加重建或投影。
- 984ded8 的 room_checks 和本树原 VisionRooms-3 对两份 r008 存稿各保留四条合法归属，r007/new 入口保留原 25 件。真实梯柱、错室、过期资产和伪路径仍拒绝。模拟正常回执、否决和漏答澄清三路均保留 uncertain。
- `python -m pytest -q tests/test_mas_vision_relations.py tests/test_mas_vision_ownership.py tests/test_mas_vision_entry.py tests/test_mas_vision_rooms.py tests/test_mas_vision_room_scope.py tests/test_mas_vision_freshness.py tests/test_mas_vision_leaf.py tests/test_floor_review.py::test_activity_verdict_must_cover_distinct_actual_rooms tests/test_floor_review.py::test_inspection_does_not_require_visual_permission_or_send_any_image_for_parts --tb=short` 共 105 项通过，见 targeted.log。含隔离 Blender 双台实建、独立上层装配与下方同名件、跨台点位、同组异号、包围盒重合但仅共边、旧网格和图序来源检查。两份 Python 文件 Ruff check 与 format --check 通过。
- 生产工具入口为 wb.vision_relations.Survey，未改公共调用。最小接线见[规约 r014](spec/design/mas-vision.md)。fixture_review.inspect 的既有匿名 BLIND 追加 packet，Q 可自选 pair，resolve 解析后送原 AUDIT。art_review.inspect 可按 C 已选两叶核对原判断。未调用真实模型、未跑全套，真实 Q 能否主动核对并纠正同组错认待集成。可退回 18cdd90，r009 已锁定的 984ded8 不变。
- 19:22 本地提交 0b6d4a3，含 VisionRelations-1、专项、规约及本线记录。基线与可退回点 18cdd90。待接线与真实授权验证，分支冻结等审阅。
