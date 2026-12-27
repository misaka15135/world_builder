# 匿名内容观察与实物证据

VisionContent-2，r006，2026-12-26。源为 WIR-C2 的实建方案及其绑定网格。建筑局部坐标 X 东、Y 北、Z 上，长度米，相机水平视场角为度。像素原点在左上，向右、向下递增，从 0 起。装配局部坐标沿用 Portable-1，X 右、Y 后、Z 上。输出为观察记录，不修改 WIR 或平台派生文件。

## 范围和数据流

1. 一次只处理一个实建方案及指定承托面。核验 assetHash、cellsHash、站位、接触清单与源路径。试建件从该室 portableKit 还原路径顺序，复算实测挂面、轮廓与尺寸。原状保留同组直接接触件的编号，按同一父组内自下向上的实际接触链追加上层件。一个上层件可以落在多个下层件上，不据此推定同一组合。邻组、悬空或仅侧贴的件不纳入。各稿从 1 重新编号。
2. 主图 station 和试建前 Q 选定的近景由调用者跨稿冻结。保留两图的原始 views、图片哈希和后续 guard，不用补看替换。全景深度遮挡后，同一栅格产生无标注 RGB 和独立编号掩码。掩码中 0 为所选承托面，-1 为背景或其他物。
3. Q 先看固定双图。只传图幅、承托面像素、匿名逐件双图像素、件内参考点与匿名上下层接触关系。参考点为距掩码质心最近的实际像素，不可见时为 null。没有题名、要求、部件名、上一稿判断或任务简报。禁止带 approved_changes 进入本入口。
4. Q 在首次回复中决定是否补看。可交 `"relook":{"stop":"理由"}`，或 `"relook":{"view":1,"id":0,"xy":[280,180],"reason":"核实接合位置"}`。图号从 1 起。id 为 0 时用实际命中解析所指件；不可见件用有效编号和 null 点。拒绝错件、越界、非目标点。像素充足时也可申请，弱件不自动触发。空台无目标则不得借用邻物，原始文本保留在调用回执，交给 E 的 observed 只说明无绑定件。
5. 有效申请才产生候选。绕原近景目标水平旋转 +90°、180°、−90°，保持高度、目标和视场角，剔除眼点进入实物包围盒的镜头。以全场景渲染、同件单独投影和图像哈希排除未拍到目标及重复图，不按像素排序选优。Q 看到原双图、匿名目标号、点位、各方向覆盖量，可选不同机位或拒绝。选择后仅发站位图和所选新图独立复核，不传首次结论、申请理由或选角判断。每一实建稿至多一次补看，不递归。
6. 首次盲辨保留在 proof.blind 与 vision，补看结果单列 vision.relook。E 负责用途判断和具体修改，D 比选，F 独立验收。像素与点命中不证明用途、连接强度、通行或活动完成。

## 字段和失败语义

保留 ContentTrial-1 的 measured、observed、proof.views 和 blind.observed / unknown。observed 用 key、assetHash、cellsHash、support、paths 绑定方案与网格。原状 paths 对应 contactPaths，试建对应源件号，新增 upperPaths 按追加顺序列出上层路径。原 partPx、direct、controlCommon、pairCommon 的分母不扩张。

- vision.pair 按站位、近景排序。partPx 每行对应原件号的双图像素。upper 记录追加编号 id、叶件 leaf、下层编号 on 与双图像素 partPx。weakAtStation 标出原件号中站位不足 13 像素的件，direct 为实测直接承托件。阈值沿用 SampleReview-2 的大于 12 像素，不能等同可辨认。
- features 每条含 kind、ids、view（1 或 2）、partPx、claim、reason、state、basis。有效图内点含 xy、hit 与实测 rgb，即使原述为 unclear 也保留。未知点可填 ids=[] 和 unclear。hit 为 -1 时，neighbor 记录同组未编号叶件或外部组路径，纯背景为 null。错件记 conflict=id，不能转归底座。Q 可额外报目测像素 rgb，若与实测任一 8 位通道相差超过 64，保留 claimRGB 并记 conflict=rgb，降为 unclear。阈值仅提示查错，未解析自由文本色名，不能自动认定语义一致。拒绝的无效特征点单列 rejectedPoints。
- 申请前的两图及疑义点记在 vision_request，未申请不产生该事件。visionSelection 含实际测过的候选相机、图像哈希、原件像素、geometry、可选项及选择。geometry 为所指件的全景可见像素、单件画内像素、单件投影是否触边。单件有投影而全景为零支持完全遮挡。单件也为零可由出框、裁剪或像素尺度导致，不能推断缺件。触边本身不能证明裁切。
- vision.relook.focus 保存初次请求和点位命中，status 区分 notRequested、declined、empty、invalid、conflict、unavailable、unreadable、observed。选中新镜头后保存对应 PNG 和 hash。即使补看回复无效，首轮结果与所选镜头仍保留。observed 表示收到补看回复；targetFeatureBound 表示图 2 有针对目标的可定位核验结果；repeatRejected 表示已忽略再次补看请求。这些字段不单独构成验收。通信或授权错误照常上抛。
- 首次最多核实 8 条，补看最多 3 条。编号、点位、实测冲突时不确认阳性。实建绑定冲突或试建在控制图完全丢失支承或样件，沿用硬拒绝。

| kind | seen 的依据 | missing 的范围 |
|---|---|---|
| surface | 采样点命中该件 | 不从遮挡推断缺件 |
| outline | 命中且该件存在与非目标相邻的外缘 | 不以无像素推断轮廓缺失 |
| round | 命中、有外缘且实测为椭圆柱 | 命中且实测为 block，仅指无圆柱轮廓 |
| gap | 同一试建实例两件包围盒分离，在所指行或列之间连续露出承托面，separationM 为最大轴向分离量 | 两实测父子件贴装处无缝，仅限接合处，点须命中首件 |
| support | 命中、底面与支承面实测接触且投影相邻 | 命中且不直接接触指定支承面，可能经其他件承托 |

四邻域轮廓和露底扫描只支持投影判断。接触采用既有包围盒容差，不能判断实际接触面积或内部孔洞。不同基底接触件之间不推断组装间隙。参考点命中不能验证自然语言描述的语义。

## 集成接线与兼容

r005 候选 1f11118 已接通以下入口。r006 沿用签名，集成保留接线即可。若从未接线的基线合入，wb/content_trials.py 由集成修改。

1. 导入 vision_content，若无其他使用可移除 sample_review 导入。将 ANGLE 和 BLIND 常量分别指向 vision_content.ANGLE、vision_content.BLIND，沿用 rehearse 首次选择近景的调用。record_geometry 函数保留签名，替换函数体。

```python
return vision_content.record_geometry(
    run, task, key, built, proof, shots, paths, log=log
)
```

2. 在 describe(proof) 返回的 dict 内增加 `**vision_content.describe(proof)`，让原状诊断、改稿、选稿与 F 读取简表。原状和试建的调用位置、材料和挂面顺序、原 guard 均不变。
3. 在 attempt 的 existing 分支送 F 前增加 `require(vision_content.eligible(proof), "原状缺少同件可见轮廓依据")`，在选定 chosen 后、送 F 前增加 `require(vision_content.eligible(chosen["proof"]), "保留稿缺少同件可见轮廓依据")`。若内容分支改了选稿流程，在对应保留点执行。不要在 E 看到返工证据前丢弃弱稿。

eligible 仅为附加否决。固定双图必须有共同可测原件且支承面可测。补看不能将首轮不可送审改为可送审。结构化回复还须有该件经核验的 outline 或 round 为 seen。仅有 observed、unknown 的旧格式标记 legacy，要求共同可测的直接承托件，未核实逐项特征，仍须 F 复核。格式错误的 features 不能降级走旧格式。无 vision 字段的历史 proof 不启用新否决。read_blind 与 frames 的签名和返回形式不变。

候选 1f11118 的 content_revision.resolve 只接受 result.blind 原文。E 能从 result.vision.relook 读到补看，但如需单独引用补看交付修订，建议内容线增加同稿、同件、可定位的补看引文来源。审计端按 vision.relook.view 查 selection.candidates 中相机并重算哈希，沿用 paths + upperPaths 还原实际编号，不能仅凭 vision.pair 检查补图。

## 验证

专项使用 tests/test_mas_vision_relook.py、tests/test_mas_vision_content.py、tests/test_content_trials.py 以及 tests/test_responsibility.py 中的盲辨否定保留测试。旧网格、实建、模拟 Q 与真实模型结果必须分列。实际运行、证据位置和接线状态见 MAS_TRACK_vision.md。

## r007 首层逐室匿名复核

VisionRooms-1 独立于 VisionContent-2。输入为同一 WIR-C2 实建版本的首层构件计数，计量单位为件，沿用建筑 ENU 米，工具不读取坐标、图像或场景题词。调用方在日志绑定 task、assetHash 和匿名清单 physicalHash，不能跨资产复用。构件计数不证明整件数量、活动成立或视线可用。

### 观察与澄清

`wb.vision_rooms.recognize(run, task, physical, *, asset_hash=None)` 接收原首层 physical 列表。每室为生成的 level数字/room数字 地址和 parts 内部工具计数。只投影 id、parts，丢弃其他元数据。不得用房名、用户文本、设计名称作工具键。不传任务、选中目标、房名、设计目的、先前判断或其他房间的答复。调度器仍附带运行与基底标识。若 approved_changes 会注入上下文则不发匿名请求。房间地址重复或计数协议错误拒绝调用；空构件表记为缺证。

以每一次**实际发送**的 ID 集合确定可接收范围，按原清单顺序输出 uses。仅 Q 提交观察，程序不挑选一种描述。同室不同观察逐行原文保留，完全相同的编号、文本、状态只记一份。每个有效行含 id、observed，允许显式 status 为 observed、uncertain 或 conflict。每行至多 300 字。无法辨认与相互矛盾是有效反馈，不能用正面描述抵消或通过重问改判。旧回复未标状态时不对文本做关键词判定，原文交后续独立活动复核。

每轮记录 vision_rooms 事件，包括 sent、received、returnedIds、accepted、unresolved 和 issues。行号从 1 起，地址格式错误在 returnedIds 中记 null。

| issues 字段 | 处理 |
|---|---|
| multiple | 同一室的不同有效观察，记录室号与条数，均保留 |
| duplicate | 同室完全重复的回执行号，保留首条 |
| mixed | 一行多室、文字中明确串入其他房间地址，或在澄清时重答本层未发送室，隔离 |
| extra | 不在本层清单内的其他编号，隔离 |
| malformed、invalidEnvelope | 行字段或外层无效，保留其余有效行 |
| missing | 实际发送却未返回该编号的房间。出现过编号但只有无效行的房间仍进入 unresolved |

仅对尚无有效项且有构件的房间合并澄清一次。两次均关闭调度器自动重试，不转发第一轮文本。解析失败消耗本轮机会。通信超时或服务端故障停止追加请求并保留已收项；鉴权、取消等错误继续上抛。ready 只表示可转入后续活动复核。unresolved 非空、构件为空或有显式 objections 时保留原场景，以 uncertain 返回已收原文与未决原因，不进入选案、修订或验收通过分支。

### 集成最小接线

在 wb/floor_review.py 导入 vision_rooms。在 inspect 的 tool 为 parts 分支，保留 physical 构造，将原 `blind = recognize(run, task, physical)` 一行替换为下段。仅该处接入，不再同时调用旧盲辨。后续 ACTIVITIES、probe_activity 和独立复核沿用原入口。

```python
reading = vision_rooms.recognize(
    run, task, physical, asset_hash=getattr(asset, "id", None)
)
blind = reading["uses"]
report(
    run, task, "recognition", uses=blind, ready=reading["ready"],
    unresolved=reading["unresolved"], objections=reading["objections"],
)
if not reading["ready"]:
    summary = vision_rooms.pending(request, evidence, reading)
    report(run, task, "assessment", result=summary["assessment"], imageCount=0)
    return initial, summary
```

本工具只核验匿名清单及回执归属。无法识别没有明示房间编号的语义串室，也不把自由文本转为机器否决。后续 Q 与 F 须独立核对实物。首层 uncertain 会保留在 floor_evidence，当前创建流程将其列为待复核警告；是否要求全局 F 硬阻断仍由集成维护。专项见 tests/test_mas_vision_rooms.py。

## r008 · VisionContent-3 · 支承与遮挡分项回执

沿用 WIR-C2、同一实例资产及实际相机。建筑局部 ENU，米，水平视角为度。图片 xy 为左上原点、向右向下的整数像素，图号和件号从 1 起。仅扩展匿名内容观察，不改首层工具、构图、主镜头、选案、read_blind 或 frames。实际应用待集成验证。

### Q 收到什么、能决定什么

生产入口沿用 content_trials.record_geometry → vision_content.record_geometry → Observation.read。首轮带固定站位及 Q 自选近景。保留 parts、upper、sizePx、supportPx，新增下列匿名数据。不给 Q 发送源路径、题名、用途、原稿结论或下游回执。

- topPx 和 supportPoints 分别为承托实体上表面两图可见像素与参考点。原 supportPx 含侧边。眼点需高于该实体，以最高 Z 处水平三角形单独投影与全景命中该实体的交集核验上表面，顶点高度容差 0.00002 米。斜面、低层台阶或无投影时不推定上表面可见。
- zero 按两张图列出全景可见像素为零的绑定件。每行依次为件号、同机位单件画内像素、其中全景被其他实体覆盖的像素、单件投影是否触边。只复投零像素件，保持全景图片和原始件号。触边不能证明完整入镜，单件也为零时画外与过小等原因仍未决。
- Q 自主描述、保留疑义、停止或按旧接口申请一次核实。是否露出、接触和投影覆盖是几何问题。像什么、哪里有语义冲突、要不要另看、看哪个角度由 Q 决定。程序不按像素选角，不依据文字或实物名补写判断。

### 新增的可选 features 行

仍须给 view 和 reason。旧的轮廓、表面、支承、间隙、圆柱判断不变。下表中 p 为该图上表面的 xy，n 为本次实发件号。

| kind | ids | state | xy | 保留判断的最低依据 |
|---|---|---|---|---|
| carrier | [] | seen | p | 真实命中该承托实体且 onTop 为真 |
| target | [] | missing | p | 上表面命中、无绑定件、核过该支承面全部接触记录且为空 |
| target | [n] | occluded | null | 已绑定、全景该件为零、同图单件投影非零且画内像素全部被其他实体覆盖 |

证据不足降为 unclear 并说明 basis。语法无效保留在 rejectedPoints。missing 仅指这个承托面没有按原包围盒接触规则测得的直接接触件，不能断言其他位置、悬空物、语义目标或全场缺失。异组接触导致未绑定时只能报告 unbound。局部遮挡仍有像素，不能报告整件被遮。新三类均不计入 eligible 所需的同件可见轮廓，也不改变任何否决。

### C/E 读取与拒绝

原 E 入口 content_trials.attempt 的 baseline=describe(proof) 已展开 vision_content.describe(proof)。检查 baseline.vision.presence 的 scope、topPx、supportPoints、zero、rejectedHits 和 unresolvedIds。后者为该对图尚无已核实 seen 或 missing 特征的件号，含上层件与仅被遮的件。首看和补看独立归档。命中只表示点的来源。以 hitClass 区分 part、carrier、neighbor、background 和 unlocated。拒绝行按原序记录 index、有效图号、点位、实测颜色、邻件、原声明和原因，每轮仅处理原限额 8 或 3 行，超限记 overLimit。原声明不自动转成目标证据。

完全照抄实发 upper 时记 upperEcho=matched，省去仅因此触发的格式修复。异值记 conflict，不能重绑件号，仍经原格式检查。relook.status 为 empty 时查看 focus.status 和 reason 区分明确停止与未申请。已绑定样件原有双图硬门槛不变，任何一图看不见支承实体或整组样件时，保留 measured.proof.visibilityVeto 后抛出 Invalid。原 safe_error 将简要原因交 E，完整逐图实测以事件为准。此路径不调用 Q。

集成若需给 C 转交本次局部证据，可在同一 proof 的转交位置取 `vision_content.receipt(proof)`。返回带 assetHash、cellsHash、support、touch、paths、imageHashes 的普通数据及 blind 和 vision，或带 visibilityVeto 和 eligible=false 的拒绝回执。无观察且无拒绝时为空字典。该回执含实物路径，只供下游使用，不回传匿名 Q。E 无需额外请求。真实 C 消费尚待接线。专项见 tests/test_mas_vision_presence.py 与 tests/test_mas_vision_content.py。

## r009 · VisionRoomScope-1 · 复核归属与待办

本节按 c548a7d 的 floor_review 更新 r007 接线位置。沿用 WIR-C2，建筑局部 ENU 米，水平视角为度，门口图以像素计。仅向匿名 Q 发送 vision_rooms 已有的实际 ID 和构件计数。活动 Q 自选补证室与工具，局部 Q 根据实际组和叶件下判断。程序核验回执归属，不生成用途结论，不增加请求或改动相机。

**分清三种地址**。原承托任务属于 supportQuestion.group 和 support，局部抽查属于 local.query.target 与 local.existing.choice.path，首层补证属于 probe.id。三者可以不同。短名、房名、相同引句或相同资产哈希均不能替代完整路径。局部回执只跟随本组，门口计数只描述实发组，均不能证明另一室的物件存在或缺失。

### 共享接线申请

由集成在 wb/floor_review.py 引入 vision_rooms、vision_room_scope 和 common.digest。调用以下工具均使用当次内存中的数据，不读取日志。已有等价接线只传现成 reading，不重做盲辨。

1. 在 room_checks 的 physical 构造后替换旧 recognize，给 probe_activity 增加 reading 参数。在 inspect 与 after_targeted 两处调用 room_checks 返回后若有 blindGaps，先保留当前稿和未决摘要，不调用 dispatch 或 handoff.review。后者还可用下述 pending 保留局部待办。

```python
reading = vision_rooms.recognize(run, task, physical, asset_hash=initial[1].id)
if not reading["ready"]:
    return vision_rooms.pending(request, evidence, reading), reading["uses"]
blind = reading["uses"]
```

2. 在 probe_activity 的 FOLLOW 同步返回并检查字段后、替换 previous 前调用。保留原路径和 activities 校验。若新答无法归属，保留已有否决或疑义。不得用旧肯定替代无效补证。

```python
receipt = vision_room_scope.probe(
    reading, request, previous, context, after,
    asset_hash=initial[1].id,
    image_hashes=[digest(im) for im in (images or [])],
)
report(run, task, "probe_scope", receipt=receipt)
if not receipt["applicable"]:
    require(previous["status"] != "supported", "补证未绑定，待复核")
    return result, None
```

归属核对按 attempts 中的实发集合与有效答复、实发 blind、活动、房间、工具、完整组路径及观测来源进行。scoped 只说明可以沿用原校验，回执同时保留 before 和 after。否决或疑义允许空 path。门口图的肯定答复至少要命中该组自身的像素。组像素不能证明叶件可辨。dimensions 仅给尺寸，没有图像权限时门口图也可能只发实测计数。实际发图以 imageHashes 为准。stale、foreign、unsent、blindMismatch、imageMismatch、incomplete、invalid、pending 或 unseen 均不交付新判断。

3. 在 after_targeted 原有 localPending 分支中使用当前交接结果和局部原回执。保持原 decision 为 uncertain，保留原作者权限、资产与增量检查。

```python
obligation = vision_room_scope.pending(
    local, result, support=current.get("supportQuestion")
)
reason = obligation["reason"]
# 将原 shared 中的 localPending 值替换为 obligation。
```

pending 核对当前资产、局部唯一复核室、组和实建叶路径。若有完整 paths，还限定到本次给出的清单。核心可以多叶，首要叶必须属于核心，使用面允许独立。sameSupport 仅在同稿同组且明确引用同一实测使用面时为真。scoped 的 missing 仍是原组有效否决，原文保留在 finding。换稿 stale、错室错叶 foreign、缺记录 unbound、引用不足 incomplete 只保留待核义务和来源，不携带原实物判断。未改变 handoff 的选案权限。

**限制**。旧 FOLLOW 回复本身没有请求号，须在同步返回处绑定当次请求。不能把脱离上下文的文字事后按组名配对，也无法检测同一请求内的纯语义误认。旧 compact 仅保留 choice、blind、verdict、assetHash，缺件判断没有明示使用面时不能据此定位某一叶。组总像素和门口画面不替代现有逐叶检测。专项见 tests/test_mas_vision_room_scope.py。

## r010 · 光材变化后的证据复用边界

本节补充 r009 发送方约束。沿用 VisionRooms-1 和 VisionRoomScope-1，WIR-C2 建筑局部 ENU 米，水平视角为度。图片以实际发送顺序记录 PNG 字节哈希。没有新增流程、缓存或重拍策略。

| 证据 | 允许保留的内容 | 换稿后如何处理 |
|---|---|---|
| 逐室匿名构件计数 | physicalHash 相同能说明同顺序房间 ID 与种类计数未变，可作差异对照 | 不说明尺寸、位置、叶件材质或图像相同。旧 uses、objections 和未决理由保留原稿归属。实际重审按当前稿重发清单，不把旧答案改签给新资产 |
| 几何测量与相机 | 可沿用相机参数、待测路径和原始对照数值 | 以当前 WIR 和网格重绑并重测。只有实际几何、姿态、遮挡及采样条件均相符才可比较。逐组可见像素或包围盒相同不能证明图像相同 |
| 图片、颜色与带材质的近检 | 同一未变稿、同一请求原始记录可核对重放 | 换稿后按原机位重拍。变图、次序变化、近检 parts 材质变化或图像来源变化都要重新盲辨。即使局部重拍与原图字节相同，也只能记录两次输入相同，不迁移旧稿 Q 肯定或验收 |
| 局部活动与否决 | 保留原始义务、路径来源、旧稿结果和未决历史 | 不用旧 match 放行新稿，不把旧 missing 当作新稿事实。保留 pending 的原引句及待核语义，当前稿的 uncertain 与 conflict 不被旧肯定取消 |

**发送方**。Scheduler.ask 将 context 复制为发送上下文，再从真正交给 Q 的图片计算 imageHashes 和 inputHash，调用方旧字典不会自动多出这些字段。r009 的 probe 示例只适用于本次同步 FOLLOW。若需核对发出与收到的图像，在同一调用位置、发图前保留 `sent = dict(context, imageHashes=[digest(im) for im in (images or [])])`，同步返回后给 probe 的 context 位置传 sent，image_hashes 位置传当前实际图哈希，asset_hash 使用当前取证输入的原始网格 ID。核对历史请求时只使用当时已留存的发送副本，不从当前图片倒填旧哈希。光材对照的绑定资产 ID 需通过同一配方的 components.attach 核实，不能与原始网格 ID 直接等同。

**失效边界**。传入实际新稿 ID 可拒绝旧 reading。相同 ID 下，发送副本有图片哈希时换图可检出 imageMismatch。若调用者把旧 ID、无发送哈希的原字典和脱离调用的回复重新拼在一起，probe 无从判定原图片。此类记录仅作历史待核，不得据其 applicable 沿用结果。旧 fixture_review.compact 也没有图哈希，不能独立重建发图关系。未发现真实同步入口跨稿复用，未修改生产逻辑。专项见 tests/test_mas_vision_freshness.py。

## r011 · VisionRooms-2 · 首层实际地址

适用于 WIR-C2 的匿名构件计数，不发图和位姿。普通房间由 interiors 生成，合法格式为 `level1/room` 后接不含前导零的正整数 ASCII 数字。furniture_brief 还会在首层为入口预留区生成唯一的 `level1/entry`。两者均可参与匿名观察。其他楼层、任意名称、子路径及重复地址不能进入请求。对答复按当轮实际发送集合收取，明确引用异室、超范围或未发送地址的文字隔离。未决项限一次澄清，同室有效否决仍保留。

### 集成最小参数

597d3ba 的 wb/floor_review.py 已在 room_checks 调用 vision_rooms.recognize。原调用可直接识别入口。为同时核对当稿来源，只需在这一处传入已有的 initial，复用原有两条调用链。

```python
reading = vision_rooms.recognize(
    run, task, physical, asset_hash=getattr(initial[1], "id", None), built=initial
)
```

传入 built 时，工具以 c.subdivision["level1"] 的实际地址和顺序核对全清单。入口必须有非空 entrySlots，其他房间不得占用该字段。逐室检查 room_parts 下标与叶路径的归属、重复和范围，按对应 cells 重算构件种类数量。发送前与回执后比对资产、cellsHash、roomPathsHash 和当轮 sentHash，差异抛出 Invalid，不把旧答复送去活动复核。委托方仍负责提供同一实建稿的构造和资产。省略 built 时只能检查所给清单和当轮发送范围，无法独立判断一个格式正确的地址是否确属当前 WIR。

匿名 Q 仍只收到 id 和 parts。physicalHash 对应完整匿名清单，sentHash 只覆盖当轮实际发送行。按 task、assetHash、cellsHash、roomPathsHash、sent、returnedIds 和 accepted 可回指原稿与澄清轮次。路径清单哈希基于按地址分组的有序叶路径，不向 Q 透露叶名或房名。

### 与交接的边界

结果 ready 仅允许继续活动复核。归入入口的观察仍用原始 ID，同一 ID 贯穿 inventory、blind 和 checks。未决或冲突走已有 blindGaps，不能触发交接。入口可被观察不授予写入或占用权限，门口取景与交接限制仍由原工具执行。专项 `tests/test_mas_vision_entry.py::test_handoff_receives_both_actual_ids_without_auto_approving_entry` 可单独回放到 D 的接收处，无外部模型或题目依赖。

## r012 · VisionLeaf-1 · 已有视角的匿名逐叶核验

适用于 WIR-C2 与 Sight-1 不透明原图。建筑局部 ENU 米，水平视角为度，420×252 px，整数 xy 从左上向右向下。VisionRooms 的计数、activity 的构件分布和 dimensions 仅提供实物清单与几何依据。即使存在 sight_observation 或图片已保存，也须核对这一次 Q 实际收到的图片哈希，才可称为图像观察。

**调用边界**。仅当负责代理已选择实际叶件和原机位、需要视觉复核、且原调用链允许发图时，才用 vision_leaf.read 处理一次匿名 Q 复核。不在逐室盲辨中附图，不对同一输入串行再问一遍，不改变任何原有否决或保留稿。调用者的 allowed 为当次图像授权与任务写域检查结果。默认关闭。未授权、没有视觉能力、修改上下文、缺原图、机位或哈希不符时返回 unverified，不发图、不以清单猜测。没有选择时无需调用。

外观复核可在 facade_review.review 已收到 visibility.measure 的 facts 和 images 后使用所选补看，保持原有顺序和最终稿。以下仅为接口示例，实际调度由集成维护。

```python
s = facts["supplement"]
report = vision_leaf.read(
    run, built, s["path"], {k: s["views"][k] for k in s["order"]},
    {k: images[s["case"]].get("surface-" + k) for k in s["order"]},
    asset_hash=facts["assetHash"], authorized=allowed, framing=visibility.framing,
)
```

handoff.observe 的 fixture_review.measure 已有 info 和 frames。只在需要核对某一已选叶件、且 leaf 属于 info["paths"] 时使用下式。组盲辨不能据此改判。无对应图或没有视觉授权时保留未证实。

```python
report = vision_leaf.read(
    run, built, leaf, info["views"], frames,
    asset_hash=info["assetHash"], authorized=allowed,
)
```

**回执**。复用 content_evidence.project 和 vision_presence 的顶面与单件投影，在原机位复算点位并与给定图像逐字节哈希比对。最多三张，按调用者给出的顺序只发给 Q。匿名数据只有每图参考点、孤立画内像素、被其他实体覆盖的像素和可选画框测量，隐藏路径、房名、目标用途、题名和旧结论。Q 按图号给出形态、原因和命中点，允许坚持疑义。

| observation 的核验结果 | 最低依据 |
|---|---|
| seen | Q 在本图所给 xy 实际命中该叶。只能证明指到了本件 |
| outside | 本图全景与单件均无像素，且调用者提供的 framing 在同一机位证实该叶整体出画 |
| occluded | 全景零像素，单件有画内投影，全部投影像素由其他实体占据 |
| unclear | 缺答、重复、点位错物、证据矛盾、无画框证据的零投影，或 Q 仍看不清 |
| directContact=missing | Q 另报 emptyXY，命中可见最高水平面，同稿包围盒接触清单为空。仅指该面无实测直接接触件 |

未指定或无法定位的器具不记为缺物。台面露出、画面中有接触件、侧看有像素都不能证明特定器具存在、用途成立或进门正视可辨。返回 read 仅表示逐图状态均有对应依据。directContact 独立保留 unknown 或 missing，其他图不能覆盖本图。专项见 tests/test_mas_vision_leaf.py。

## r013 · VisionRooms-3 · 共用工具名的当稿归属

首层清单采用 WIR-C2 建筑局部 ENU 米制构件。下标从 0 开始，计数单位为件。Components-1 将 post 和 handrail 统一编入梯段，但房内陈设也能生成这两类构件。路径前缀不足以判定这两类构件属于谁。更改历史路径会影响既有单件引用，直接接受梯段前缀又可能把共用楼梯纳入匿名观察。

2dbad0c 的 floor_review.room_checks 已传入所需实参，无须改入口。

```python
reading = vision_rooms.recognize(
    run, task, physical, asset_hash=initial[1].id, built=initial
)
```

- 先核对当稿资产、实际首层编号顺序、入口预留、逐室下标列表、跨室唯一性、范围与计数。普通件保留本房路径检查，在有节点表时另核对路径已登记。
- 仅当清单含 post 或 handrail 时，在内存以当稿参数副本调用 Construction.make。私有 Index 在发出对应下标时记录楼层、房间和活动组件。要求该件确由本房组件生成，重建的房内下标、全稿路径、构件内容及对应件与组件节点均与当稿相符。真实楼梯、伪造本房前缀、同数换室或无法复现均拒绝。发出前和每次回执后均校验。原稿、网格、路径、部件序号不变。
- 内部回执及 vision_rooms 事件可含 linkedParts，每行有 index、room、unit、path。原 roomPathsHash 仍按实际叶路径计算。匿名 Q 仍只收 id 和 parts。归属核验不能证明可见、用途或活动成立。Q 独立保留否决或疑点，仅对未决编号进行一次澄清。

**限制与后续**。发生冲突时每次校验额外重建一次构件，不渲染，不调用服务。依赖当稿可确定性重建。若集成后续消除此开销，可在 components.Index.cell 生成叶时另记按下标关联的 layer、room、unit、path，保留原路径和编号。替代重建前仍需验证同稿绑定、跨室交换、真实楼梯和旧稿反例。此关联不授权修改楼梯，也不会改变组件选择、视角或网格成员。专项见 tests/test_mas_vision_ownership.py。

## r014 · VisionRelations-1 · 匿名两件对照

**范围**。在同一份 WIR-C2 的首层实物组内，Q 可按匿名件号核对实测支承、侧向贴合、所处高度、装配实例和已有图的可见边界。工具只读，保留 C 或 Q 原选件，允许不查、持疑或否决。程序不选替代物、不改稿、不增加拍摄或模型调用。房间归属仍由 VisionRooms-3 独立核验。新工具不调用 draft_source，不重建房间。

**近检接线**。在 984ded8 的 fixture_review.inspect 内，沿用 measure 返回的 evidence 和 frames。完成原授权检查后，仅当 Q 需要逐件核对时构造 Survey。若未授权图像，两个视图参数均传空字典。原图不可用时不得拿几何回执充当图像命中。部分机位失败时由调用方保留失败记录，仅传实际发出的机位与原图，按同一图序排列。

```python
group = evidence["path"]
probe = vision_relations.Survey(
    built, group, views, frames,
    asset_hash=evidence["assetHash"], paths=evidence["paths"],
)
anonymous = probe.packet()
blind = run.ask(
    "Q", "assess", BLIND + vision_relations.GUIDE + vision_relations.QUERY,
    dict(parts=evidence["parts"], side=evidence["side"], relations=anonymous),
    images=list(frames.values()) or None,
)
pair = blind.pop("pair", None)
receipt = probe.resolve(built, group, pair) if pair is not None else None
```

在原 BLIND 的输入附加 relations=anonymous，追加 GUIDE 和 QUERY 并允许一个可选 pair 字段。blind 是本次匿名答复，取出 pair 后按原 observed、unknown 约束校验。receipt 可随原 AUDIT 提交。缺答、非法编号、错图、过期或点位错物均不可为肯定判断补证。Q 可提交 `{"ticket":"本次原值","part":3,"reference":1,"view":1,"xy":[120,90]}`，view 与 xy 可一起省略。不能替旧答复补填当前 ticket。原物编号和路径的映射仅保留于调用侧的 probe.paths，匿名包及回执均无题名、组名、部件名、目标和历史结论。

**艺术复核接线**。art_review.inspect 内可在 before、base 已取得且 C 已独立选定 primary 和 surface 后，用 initial、focus、base 与按原序由 sight.png(shot.rgb) 取得的帧构造同一 Survey，asset_hash 传本次源稿绑定，paths 缺省沿用 index.members 的全组顺序。调用侧按完整路径在 probe.paths 中查回两件原编号，用本次 ticket 核对，不得用 C 的候选子集重新编号。将实测结果交给 C 复核其原论据，初次盲看不预告 C 的选择。换稿或换图重新发号。

**实测口径**

- 编号从 1 起，最多 120 件、3 图。建筑局部 ENU，米、平方米、水平视场角度。boxM 水平原点为组中心，Z 为建筑高度。zFromReferenceTopM 给出待查件底、顶相对参照件顶面的有符号距离。与 fixture 原 parts 的楼面相对高度不要混用。
- 从实际网格取轴向包围盒，复用 content_evidence.contacts 对三个轴筛候选，再求两端实际共面三角形并集的交面积。面距容差 0.00002 米，投影两轴重叠均须超过 0.00001 米，面积须大于 1e-10 平方米。contacts 按负侧、正侧、轴、面积记录，directOn 只给从下方直接贴合的本组件。侧贴不算下承。未命中不排除组外件、斜面、曲面或点线接触。
- sameAssembly 只依当稿明确的装配或组合样件实例，普通共组不能充当同一装配。WIR 当前静态几何没有运动或紧固约束证明，separation 和 fixed 分别保留 unknown。接触、装配和名称都不能证明可拆、已固定、能承重或能抓取。
- 复用 content_evidence.project 的不透明全景和 vision_presence.projection 的单件投影。像素以左上为原点，向右、向下，矩形含两端。包围矩形内可能有空洞，xy 还须命中实件掩码。邻组命中仅返回 otherGroup，不能借给本件。visiblePx、projectedPx、coveredPx 和单件画内投影触边 edge 分开保留。零像素不推断缺件。
- ticket 绑定当稿资产、构件、分室、路径与节点、材质槽、组、机位、图序和图像摘要。签发时复算原图，解析时重核源数据和网格。复杂测量不进普通房间清单路径。专项见 tests/test_mas_vision_relations.py。
