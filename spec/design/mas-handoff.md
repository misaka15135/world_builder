# 房间协作与活动交接

## r013 · PickupReview-1 分开复核跨室步行和指定实物的取放

首层建筑局部 ENU 米，X 东、Y 北、Z 上。只读保留稿 WIR 父子关系、网格、材质和 LayoutTransfer-1 回执。`wb.handoff_pickup.inspect(run, task, text, built, walk, *, previous=None)` 只接受原建筑 E 的活动任务。`built` 为 `(c, asset, slots)`。无已证步行或处于已确认修改时跳过。同稿标识、用户原文、房间顺序、正面、承载叶包围盒和路线两端站位必须绑定。连续通行依据来自已有 `walk`，不再调用寻路，也不尝试验证外部任意构造的路线。

1. D 的 `request` 保留 `quoted/proposed` 区别。原 E 看原文、两面、接触件、源组构件与父组、可选实例和既有疑点，自行决定选哪一个实例并摘录原文，也可请求改物件或拒绝。无取送要求不追加用户硬条件。
2. 工具只认源面登记的完整 `portableKit`。核对实例根、全部叶、源件、各根件与承载叶的接触，副本还须通过原件与副本配对。整张家具、固定附件、邻组同类物和未登记散件均不作整件证明。`previous` 只纳入同资产同组的 `existing` 结论，未确认时保留缺口。不得替换其资产标识以沿用旧结论。
3. 只从障碍物中排除本次选中的实例。用整件固定朝向包围盒试提 0.005 米并沿正面移出，在交接面按原落位算法试算一处空位，独立检查从正面进入和放下。外缘余量 0.012 米。回执记录两段中心轨迹、障碍或缺位。未尝试旋转和其他落点，未证明抓握、人体操作、途中携带、实际交还或用途。
4. 无上述缺口才由 Q 匿名辨认并将各引文对应到该实例可见叶。不可辨、只认出单个附件、缺引文对应或编号错误都留给原 E。E 见 `selection/item/clearance/blind/features/gaps` 后可选 `reject` 或 `requestChange`，无缺口才可 `submit` 送 F。工具不代选、不动原物、不派第二任务。事件 `handoff_pickup` 始终保留 `carryVerified=false` 和 `activityVerified=false`。F 应独立复核用户要求、选件完整性、证据缺口和活动，保留否决权。

**集成最小接线（待接）。** 沿用 `984ded8` 的首层授权、能力和预算检查，包括 `review_allowed`、`portable_design`、`design_review.allowed(run, task, owner or item["id"], "residual_handoff")`。在 `architecture` 完成 `components.attach` 后、写 `floor_evidence` 前，对最终稿一次性取用布局线的 `layout_transfer.inspect` 回执，沿用已有同稿结果。仅在取得回执时合入原 `review`。

```python
review = dict(review or {}, transfer=walk)
pickup = handoff_pickup.inspect(run, task, text, (c, asset, slots), walk,
                                previous=review.get("existing"))
if pickup is not None:
    review["pickup"] = pickup
```

保留原 `assessment`、未决项和连续步行证据，取放接口失败时记未验并保留原结论。`creation` 按最终资产筛选，`access.decision_input` 保留两份回执供 F 的前两条 `floorObservations`。共享入口由集成线接入，本线未更改。

## r012 · SupportTask-1 的 D 判定参数

沿用 WIR-C2 建筑 ENU 米和 `handoff_fixture_guard` 事件。`fixture_review.review → handoff_support.fixture_guard → Scheduler.ask → ModelClient.request` 仍只请求 D 的 `propose`。协议外层保留 `action` 和 `arguments`。SEPARATE 的业务参数严格采用以下三个字段。

| 字段 | 约束 |
| --- | --- |
| `disposition` | D 判断 `hold` 或 `independent`。只有原文另有独立落地要求，且不替代任何指定支承物，才可选后者。 |
| `quote` | 完整照抄本次检查的 `choice.quote`。 |
| `reason` | 非空字符串，说明与原承载任务的关系。 |

通用适配器既能接收规范的双层回执，也能接收没有保留字段的平铺参数。独立校验字段集合、枚举、引文及依据，拒绝旧业务字段、混合结构及越权动作。验证后只在原事件中保留 `decision.action`，调度回执保留原样。承载任务过期先复测，同引文跨室误选不会请求 D 解锁。`hold` 保留原叶，`independent` 只将独立事项交还原有单室流程，未授予额外权限。工具不代判内容、改写引文或新增重试。

本线无需共享接线。`2dbad0c` 的下一步 E 处置仍在参数中使用 `action`。如集成修复该处，可将 `fixture_review.CHOOSE` 的业务键独立命名为 `mode`，在 `review` 收到 E 回复时严格检查 `mode source reason` 后转为原内部结构，沿用 `action()`、承载保护和现有事件。不得改变调度器对外层动作的验证。

## r011 · EntryInquiry-1 入口既有家具的只读协商

WIR-C2 建筑局部 ENU 米。入口流线、地面、现有家具和接触件全部保留。入口处看到一块可用台面，只说明具备测量依据。当前交接工具无权在该处新增、挪动或替换物件。

**谁可以决定。** 在 `floor_review.after_targeted` 或原有早期分派进入 `handoff.review` 后，D 继续选择主辅区、分别给出原物及关联位置引文，或 `skip`。遇到 `entrySlots` 时可在同一提案中附只读 `entryRequest`。不再派另一个 D 或 E，不为此创建虚拟写域。匿名取证和房间地址仍由 vision 处理。

| 数据 | 语义 |
| --- | --- |
| `entrySurvey.leaves` | 只列出原稿清单中入口家具组的完整承载叶。包含所属室、组、朝向、实测边界、原接触件和 `portable.rects` 的可选空区。站位沿用 `access.shared_state` 原稿 0.60 m 抽查，缺测为 null。 |
| `sourceRef` | 由资产、构件、候选、测量及入口预留信息绑定。收到申请时重测，不凭末名或同号空区替换。可选清单超过原上下文预算时收回申请选项，入口保护不变。 |
| `entryRequest` | D 指定 `sourceRef`、`role`（main 或 aux）、`support` 完整路径、`site` 字符串编号、`clearanceM` 所需宽深高、`keepAll=true` 和 `reason`。中心为 ENU 米，宽深高按家具局部朝向，空区高度上限 0.37 m。不接受地面、异室、换原叶、超限、失效引用或自报执行权。 |
| `handoff.entryInquiry` | `reserved` 表示旧案触及入口禁写区，`invalid` 表示申请不成立，`no_executor` 表示实测匹配但没有获准执行者。均保留原稿，`adopted=false`、`writeGranted=false`、`executor=null`。只有涉及预留入口的检查项改为待核。 |

**权属及接线。** 在候选 `15bcd82`，建筑父任务持有对象，`band1` 负责楼层陈设，`arrival` 负责入口导向与等候。`content_evidence.inventory` 排除入口，`assembly.sites` 无入口落地位，`component_edit.apply` 禁止入口整室增补。已有家具的单件改动入口不授予本流程新增权。`returnTo` 只标记仍持有对象的活动父任务及需复核的内容和通道，写域失效时任务号为空，交调度核对。现有父级返回值和 `handoff_entry_return` 事件可直接读取。若后续集成展示未决申请，沿用这两个位置，无需再次派工。本增量没有执行端，也不证明新物件可辨、取送通行或放置后的净空。

## r010 · HandoffReference-1 关联位置与实物原话

WIR-C2 建筑 ENU 米。沿用 ContentDelivery-1、SupportTask-1 和 Portable-2，位置与接触均以当前资产完整路径为准。交接消息增加可选 `placement`，不改 WIR、平台导出、代理授权或调用次数。

1. `handoff.review(early=True)` 收到有引文外原话的 pending 交付包时，在既有 D 分派前重核源稿、测量、原叶和接触。把 `original`、所属 `room`、引文外的连续原文 `outside` 和入口保留区 `reserved` 与当前 `inventory`、`supports` 一起提供。旧检查仅作反证。`rejectedGroup` 须来自同父任务、同稿、同叶、同引文的未获准另组，`rejectedCore` 须来自当前任务同稿同一步的活动实物与否决。二者不授予新写域。
2. D 自选主辅或 `skip`。有关联时两侧分别引述实物定义与另一处要求。引用原叶任务的一侧必须属于原室。旧误选存在时不得漏报原任务，后一句不能拆成两处使用。错房、重叠或引用错误沿用原有一次更正额度，返还上案、原因和完整清单。未改正则保留源稿。无误选且与原任务无关的独立分派仍走既有入口。
3. Q 独立拆出 `mainQuote` 内的 `objectQuote`、明示特征和主区支承。指代、自拟材料或只有另一处支承不够。主辅引文、完整原话和原叶随 `plan`、`sampleScope` 传到 E 选件、构造输入和回签。履行哪一项仍由代理据原文和实物判断。工具只校验引用与来源，不能识别所有省略语义。错组后不得直接拿本稿已否决的活动核心当作单件。
4. 原任务在主区时沿用主件根检查。在辅区时 `receiverSupport` 单独标明原叶，副本根按实际取用层实例路径与父号取得，两个根都必须贴在所选叶上。保留旧叶、原接触和同类改选的独立 F 验收。新造且旧稿未测的层板、错类叶、缺证或拒收均不能直接接管原任务。原件保持不变。

**入口边界。** `597d3ba` 的 `floor_review.after_targeted → room_checks → handoff.review` 已传入 `study.supportQuestion`。沿用此处，不重复派工。匿名房间取证归 vision。入口预留区允许观察，现有分派仍禁止在那里交接试建。要支持既有入口柜台上的新增物件，须由集成另行确认具体承载叶的写域、保留通道与可用观察方式。本增量没有开放入口，也没有接入新造双根。

## r009 · SampleReview-2 与 Portable-2 双根交接

沿用 WIR-C2、Bridge-1 和 HandoffDraft-1。建筑 ENU 米，样件局部 X 向右、Y 远离使用者、Z 向上，靠位为比例。下列字段只扩充交接消息和首稿返回值，不改配方或导出。

| 责任环节 | 约束与证据 |
| --- | --- |
| 主区选件 | `sample_review.choose` 由主区 E 在实际候选中选 `reuse` 或拒绝。对已有样件保留原件，`sourcePaths` 按部件顺序列出整组路径，层位单的 `source` 仅索引首件。`supportBridge` 保存梁、第一支脚、第二支脚的原始一基编号，禁止排序或按名称拼组。 |
| 支承与复制 | `samples["1"]` 对有双端引用的组合件附 `version`、`sourcePaths`、`support` 和 `supportBridge`。`support` 指主件承载叶，副本的取用层看层位单和实例路径。已绑定叶的 `handoff_support.comparison` 检查两个根件均落在指定叶内、原叶和原接触保留。`portable.copies`、`verify`、`verify_pair` 负责核对整组来源、各实例和实际几何。 |
| 送审与退回 | 匿名观察保持独立。两室各按原话逐项取证，联合 Q、主区回签和 F 读取 `facts.portableSource`，已送审的交接记录保留同一摘要。缺任一必要特征路径、主区拒签或 F 否决均不得采用该稿。已有的辅区返工同时收到来源、`features` 和原判决，只能在原授权内修改或拒绝。复用主件不进入重塑分支。 |
| 终止 | 辅区拒收时止于协商。送审后若未通过且无获准新稿，`handoff.review` 返回原场景，两名负责人交回同一原资产哈希。成功仅在辅区接受副本，原件留在主区。 |

**首稿校正接口。** 首次输入不合法后，若原 E 的一次重交已登记，`seed` 返回的 `state.submittedMounts` 是其提交行的独立副本。九字段展开行只保留单个父件，不能反推双端引用。原稿成功时沿用 `response["mounts"]`，专用尺寸修正成功时用 `amended`。原话与 `sampleScope` 不属于可改字段。结构校验不判断实物含义，遗漏特征仍须由后续独立证据拦截，拒签和否决不得触发输入重试。

**接线边界。** `8ce1f41` 的 `sample_review.design` 仍限制单根，尚未接 `seed`。如后续开放新造双根，由集成与几何线统一校验实际空区 `limitM`，仅对通过检查的本稿提交行调用 `geometry_bridge.external`，按稿号保存引用并在编辑后重核，再传给 `portable.package`。不得把初稿绑定沿用到未经验证的编辑稿。现有整组复用无需新入口。

## r008 · HandoffDraft-1（待接线）

处理 `handoff.exchange → sample_review.choose → sample_review.design` 中的首份主区 E 构造回执。WIR-C2 建筑 ENU 米。空区中心为建筑局部坐标，样件 X 向右、Y 远离使用者、Z 向上。各边为米，u、v 为无量纲靠位。校正事件不更改 WIR 及平台导出。

| 阶段 | 处置 |
| --- | --- |
| 已选 assemble 和真实空区，首稿尚未入档 | `wb.handoff_draft.seed` 复用 `sample_tools.expand`、`limits` 和 `Drafts.record`。原 3–5 件、贴面、父件、材料、轮廓编号及靠位校验不放宽。构造行不合法时给同一 E 一次完整重交或主动停止的机会。 |
| 首次展开只有尺寸越限 | 返回 `state=None`、原轮廓编号和 `violations`，沿用原来的 `setM/stop` 与 `sample_tools.resize`。若已用过完整重交，不能再获得尺寸校正。 |
| 已入档的穿插或越界，或预检后的轮廓问题 | 仍走原稿号、冲突菜单和编辑预算。`valid=False` 代表可检查的冲突稿，不触发首次重交。 |
| E 拒绝、停工、非构造判断、盲辨、实建、送审、主辅回签和 F 验收 | 全部在输入校正范围之外。模型调用、授权或取消错误直接上抛。不得以纠正件数为由重新索取内容意见。 |

工具不代删、补件、拆并或替换参数。E 决定如何保持全部必要特征，并说明更改依据。原请求保留原话、物件范围、主辅分工、材料清单、承载叶和尺寸限制。按发生顺序记录 `sample_design`、`handoff_seed_invalid`、`handoff_seed_revision`、`handoff_seed_result`。日志绑定原资产、任务、交接绑定值、空区、原输入和工具错误。重交仍非法、主动停止或超出上下文预算时保留原稿。输入通过只建立首稿，仍由 E 决定后续编辑、停止或送审，最终独立否决不变。

### 共享入口最小改动

以 `c548a7d:wb/sample_review.py` 为准。保留 `design` 第 201–202 行 E 首次请求和日志，用以下代码替换 203–222 行的输入解析。保留第 223 行起的 `if violations` 分支，将原第 238 行 `state = book.record(rows)` 缩进到该分支的末尾。第 239 行起的预检日志和观察循环不变。返回的 `state` 已登记在同一 `book`，不可再记第二次。

```python
from . import handoff_draft

state, radial, violations = handoff_draft.seed(
    run, task, book, data, response, DESIGN,
    asset_hash=initial[1].id, binding=context.get("binding"),
)
```

若候选版几何工具为外部支承启用了 `expand(rows, limit=...)`，传入 `expand=lambda rows: sample_tools.expand(rows, limit=site["limitM"])`，并给原尺寸更正分支的展开调用传同一限制。两次构造回执须使用同一解析器、同一可用操作说明和空区。该可选参数只供接入纯几何工具。不得传入模型、观察、拒收或授权回调。无须修改 `after_targeted`、新增第二次分派或复用内容线两案预算。

## r007 复核增量 · SupportTask-1（以 c548a7d 为接线基线）

WIR-C2 建筑局部右手 ENU 米。任务以原话与交付记录为依据，物理身份以当前资产、构件和承载叶全路径核实。用户要求与设计者先选的支承分别保留。需要重选时核验原始要求，不能将代理的初始选址强加为用户要求。

### 共享入口最小改动

1. `architecture.design` 已并存 `study.supportQuestion` 和 `layoutQuestion`，沿用现状。`floor_review.bind_support` 第 394 行的 `bound` 在现有字段之外透传原始 `intent`、`delivery`（存在时）。每次重测保留原包，不得刷新包内哈希。`ContentDelivery-1` 的 `axes/units` 为 ENU/m，`measurement` 的正面状态、观察方向、所选侧状态、站位、路径长度均与当前网格核对。旧包只含顶层 `group/support/quote` 时仍保留任务保护。未知或过期包不授权换位。
2. `fixture_review.review` 第 341–345 行保留 `ctx.get("supportQuestion")`，有值就加入 `goal`，不按房间清空。在每次 `inspect` 之后用下例替换第 370–374 行的组名或引文判断。保留已有的 `sites/reusable` 过滤。将第 399 行附近 `return_support` 分支的动作判断扩展到受保护但 `not guard["mayUse"]` 的 `use`。`inspect` 仍可补证。退回时保留原文、原叶和待核理由。

```python
guard = handoff_support.fixture_guard(run, task, initial, ctx["intent"], support, proof)
bound_surface = guard["protected"]
```

3. **保留 `floor_review.after_targeted` 及其唯一调用。** 现有 `room_checks → handoff.review → handoff.exchange(early=True)` 直接读取 `study.supportQuestion`。本次已在自有 `handoff.exchange` 内接入复核。保留预算、写域、旧件和单室未决项保护。不要串接下节历史方案的 `after_local` 或再做一次全室检查。`after_local` 仅保留给没有该入口的旧调用方。台上内容新增仍由内容执行方按完整新增根件集合调用 `verify_attachment`。

### 判定和失败语义

- `fixture_guard` 记录 `handoff_fixture_guard`。原文相同、包含或部分交叠即保留任务级保护，目标室和路径末名均不能解除。`protected` 禁用地面增补。`mayUse` 只在原组有 Q 的 match 且所引关键件与原叶直接接触时开放原流程的 F 核验。证据不符时 `remeasure`。引文分离时 D 根据原话、既有职责和实物证据判定 `independent` 或 `hold`，防止将另一处台上内容当作落地设施。独立任务仅恢复旧工具资格，未自动选择落地方案。
- 共享物件原文与承载任务交叠时，主区 E 看到 `supportTask`，可沿用、提议同类支承或拒绝。新旧位置以完整叶路径比对。仅来源匹配且 `pending` 的任务允许提议新叶。叶件 WIR 类别相同只是必要条件。原有已验单点只能沿用已接触的根件。重选须对照原文和实测说明理由，复测原叶、候选叶、既有接触和全部根件的水平边界与顶面接触。两室取用和观察继续走原校验链。
- 变更后将 `supportComparison` 送给 Q、主区回签及独立 F。除通常的 `pass/issues`，F 还须交 `supportReview`，明确原叶 `original`、新叶 `selected`、`accept` 与 `reason`。路径错误、笼统通过、无依据或否决均不能采纳。几何不能自行证明用途一致或用户允许换位，须由代理核实，证据不全保留原稿。当前原文交叠校验无法自动识别全部异词同义表述。

## r007 · PendingHandoff-1（下述接线限没有 after_targeted 的旧基线）

单室取证可能只核实了一项局部要求。针对该分支，新增 `wb.handoff_pending`。数据源为 WIR-C2 建筑构件及其绑定资产，建筑局部右手 ENU，米。`boxM` 依次为 XYZ 最小、最大边界。未改 WIR 或平台导出。

### 最小接线申请

1. `architecture.design` 选布局问题时同时保留 `content_audit.handoff.delivery`，可单独传入 `study`，不要覆盖布局问题的原组。`floor_review.inspect` 在 `fixture_review.targeted` 返回 `verified is None` 的提前返回处改为下例。传递当前保留的 `chosen` 和单室 `checked`，不要再调用单室检查或全室 `dispatch`。以 `c5e5a4b` 为准，分别见 `wb/architecture.py:1708` 与 `wb/floor_review.py:363`。

```python
from . import handoff_pending

return handoff_pending.after_local(
    flow, task, owner, text, study, chosen, checked,
    delivery=study.get("contentDelivery"),
)
```

2. **在单室行动之前保护支承。** `wb/fixture_review.py` 的 `review` 在 `action` 前读 `delivery_state(initial, ctx["intent"], delivery)`。D/E 根据原话、所选引文、支承位置和当前实物判断本次缺口是否属同一台上任务。属于该任务时，只交回内容负责人核实或在原叶上提案，不向 `assembly.attempt` 派落地新增。若位置无法确认或工具不具备能力，保留待验。明确独立的落地设施仍可走原路径。单室结束后才调用 `after_local`，无法预防此前的错误执行。
3. 内容负责人回签台上新增前调用 `verify_attachment(before, after, text, delivery, roots)`。`roots` 为本次新增的全部直接支承根叶路径列表，由执行器从实际修改集提供。只允许 `pending` 包，要求根件均为新路径，在原叶范围内直接接触其顶面，原叶边界与原接触件保留。违规抛 `Invalid`，保留旧稿。通过后仍须独立认物、观察与验收。此检查只测静态轴对齐边界，不证明受力、用途或全部根件申报完整。

### 分派、权限与证据

- 可选 `delivery` 缺省时读取 `study.layoutQuestion.delivery`。`ContentDelivery-1` 为普通字典，保留未知扩展。`delivery_state` 返回 `absent`、`current` 或 `stale`。缺包允许独立跨室判断，不能用作支承证明。校验版本、坐标单位、完整原话、原文摘录、资产和构件双哈希、原组与水平叶、实建边界及接触路径，复测正面状态、观察侧、站位与路程。`current` 只表示该份测量和源稿一致。视图、设计假设与未经核实的说法不能当作通过凭据。过期、缺测、空引文均返回 `remeasure`，保留未决范围，未重测不得以删包重试。
- D 读取完整原话、单室结果、当前实建分室物件清单、可用支承、交付包及责任人。可选 `owners=[{"owner":"t5","quote":"甲台上放样本","path":"level1/room1/reading1/top1"}]` 补充外部登记，优先于从单室 `existing.choice` 和有效交付包推得的同引文负责人。不会把复合 `query.quote` 整句当成已领任务。
- D 可选 `skip`、`reject`、`counter` 或 `assign`。反提只返回原负责人、原引文与依据，调用方负责传达，不产生写权。只有独立分派才创建一对虚拟子设计。工具校验原文唯一、与全部已领片段不相交、两室存在且不同、入口和预算可用。已分派的父任务不重复认领，即便 E 拒绝也不再派发。相同含义的不同表述须 D 与 Q 复核。引文有歧义时保留待验，不自动拆句或选择替代案。
- 分派后仅对未决原文执行 `handoff.exchange(early=True)`。Q 的 `objectQuote` 必须逐字来自 `pendingQuote`。主区 E 设计或选择实物，辅区 E 可接受、反提或拒绝接收条件。两室的连接方式、选物与接收点属于设计提案，除原话明示外不增加硬约束。保留现有观察、返工、拒收与 F 独立否决。单室结果无权补写另一室验收。现有工具只支持一对房间、一个明确物件范围及可用主区支承和辅区层架，不能保证旁置、多个位置或整项活动成立。
- 依次记录 `handoff_pending_decision`、实际派工时的 `handoff_pending_claim`、`handoff_pending_result`。返回 `(当前保留稿, summary)`，仅在 `summary.pendingHandoff` 分列 `skip/reject/counter/remeasure/blocked/declined/adopted`，换稿后重算 `floorParts`。`localScope` 保留原单点义务，`recheckLocal` 提醒换稿后重测。不得通过交接改变原 `assessment` 或沿用过期证据。接入后由 `architecture.design` 保留布局及内容保护，`creation` 汇总时按最终资产交 F。未启用现有三项开关、只有一室、超预算或已有交接时直接返回。原 `handoff.review` 和未传 `pendingQuote` 的旧 Q 调用保持原行为。

## r005 · StockTransfer-1

WIR-C2 和所绑定的实建资产为源。平台文件为导出适配器的派生产物。位置和包围盒使用建筑局部 ENU 米，视角为水平视场角度，像素原点在左上角。本协议只扩展 RoomHandoff-1 首层单件交接证据，不改变 WIR、陈设配方或导出格式。

### 要求和责任

- 用户原话保存在 `intent`。Responsibility-1 的 `sampleScope` 分列物件、支承、环境原文。若 `kind=proposed`，物件由设计者提出，环境原文仍须逐条复核。两室联系、缺口判断、选件、层位和接收点均为设计提案。原文没有指定的专用交接设施不得成为验收硬条件。
- 主区 E 负责参照样件与生产面的选择。辅区 E 负责库存、层位和取用点。Q 独立盲辨并复核两室，主区回签，F 独立核对用户原文、用途、活动关系与通行。任一方拒收、证据不全或复验失败时保留原稿。可辨认且可达也不能替代 F 的用途判断。
- `handoff.exchange` 在 `early`、`cross_review` 均启用且未采用组合件时写入可选的 `facts.transfer` 和 `facts.referenceView`，同时送 Q、主区 E 与 F。F 读取结构化证据，匿名图片仅交 Q。旧入口及组合件的对照复验仍用原流程。

生产入口为 `architecture.design → floor_review.inspect → dispatch → handoff.review`。D 基于原话和分室实物提出缺口或跳过。Q 自选取用近景的观察工具。固定抽查只提供证据和过滤不可行组合，不能决定使用哪种物件、是否接受或是否保留改案。

### 一次交接的证据

1. `route.collect` 与 `route.receive` 各自从入口测到正面站位，各自避开其他房间。裁去共同入口段后，`route.pathM` 从辅区站位连续到达主区站位，端点必须相符且穿过两室前缘。保留 `crossingsM`、`lengthM` 和各段瓶颈。原 `routeVerified` 只表示给定方形步行包络可达。
2. `verify_stock` 核对试案的实际网格、样件尺寸与材料、各件堆叠和支承。选择指定层第一列顶件。近景、掩膜、站位视图与扫掠使用同一件。`instanceView.support` 为直接承托件，`shelf` 为层板。主区 `referenceView` 单独观察参照件，`receiveView` 测接收面。参照件可位于另一工作台，不能充当落点。
3. `StockTransfer-1` 将 `assetHash`、`item`、`reference`、`pickup`、`point` 与对应包围盒绑定。两端物件均须为现有网格协议支持的长方体。接收面预留 0.012 m 边距和邻物间隙，在同一片空区内选距站位最近的可容纳位置。`landingM` 是放下时的物件中心。
4. `objectPathM` 为物件中心 XYZ 折线。自顶件上提 0.005 m，沿柜体正面方向抽出，平移到取用站位，调整至 1.30 m 与落点中心上方 0.02 m 中较高者。沿步行折线平移，再从接收面正面移入并放下。逐段检查固定朝向轴对齐包围盒与其余实建叶件，允许接触。碰撞时记录首个受阻段的零起始序号和一个障碍物。

| transfer.status | 含义 |
|---|---|
| walkUnverified | 连续步行路径未获证实 |
| noLanding | 当前朝向没有符合抽查条件的落点 |
| blocked | 物件平移时与其他叶件相交 |
| clear | 本次物件扫掠无碰撞，另须核对 blockPair、匿名辨识、活动与独立复核 |

这是一次保守的静态试算。未模拟转动、抓取、人体姿态、承重、门扇运动或法规合规，未在 WIR 内搬动物件。失败只说明本次取法、路径或落点没有通过。单件通过不能外推到其他库存或全室。

### 改选和兼容

首案失败且门与邻区未受损时，`handoff_transfer.alternatives` 对已装载的各层顶件和主区原有可选面做同宽度预查，按清单顺序最多返回 48 个无碰撞组合。排除原取用件与原接收面的重复组合。Q 无法辨认时排除原参照。主区选择同一个候选中的面号和样件号，例如 `{"point":3,"sample":5,"reason":"原件过门受阻，改用较窄的在制件与空台"}`。辅区可以在匹配项 options 中选择，例如 `{"pick":2,"reason":"第三层顶件可从正面取出"}`。辅区还可从 counters 中反提同一接收面的另一种已约定样件，例如 `{"counter":4,"reason":"改取能完成此次工序的在制件"}`。反提不能改主区选面或新增物件，必须重获主区回签。双方均可返回 `{"reject":"原因"}`。

改选最多一次。保留原试建网格，换面时重新签发责任绑定，换件时重新观察，按新约定重测路线、扫掠和接收站位。相同资产同一实例复用已有盲辨，不能用同一证据反复请求认可。`revision` 记录前案、双方选择及原问题。改选是对实物的重新指定，不算网格返工。无可行组合、编号错配、缺少观察、未获回签、F 有任一异议时均不采纳。事件为 `handoff_alternatives`、`handoff_reselect`、`handoff_repick` 和原有试案、结果事件。无需共享入口接线。
