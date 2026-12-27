# 空间布局与方案比较

## r014 · 固定两端和宽度的单组试改

2026-12-26 · LayoutTransferTrial-1，复用 LayoutTransfer-1、LayoutTrials-8 与 UseRoutes-1。源为 WIR-C2 和对应资产，首层建筑局部右手 ENU 米，投影计像素。现有只读调用不变。该扩展需要当班责任方有明确写域，并能独立重建首层。

### 生产入口与最小接线

请集成在首层保留稿仍可独立重建、尚未封存配方和验收记录时，以一次 layout_transfer_trial.rehearse 代替一次 layout_transfer.inspect。无重建或复核能力时维持原只读接口。无需新增量测服务或二次选点。

```python
retained, transfer = layout_transfer_trial.rehearse(
    run, task, text, built,
    study=study, writable=writable, protected=protected,
    owners=owners, realize=realize, guard=guard,
)
```

- built 与返回的 retained 均为构造、资产、插槽、实建证据四元组。study 为该稿原始约束。writable 是明确允许试改的完整组路径集合。protected 含已确认交付和不可改选区，祖先或后代命中均禁止该组。owners 为可请求复核的职责与真实任务 id 映射。
- realize 接收隔离的 subdivision，使用同一建造参数返回完整四元组。guard(old, new) 由集成复核已有布局检查点、内容、外观、照明和其他交付，全部保持才返回 True。不得将未验当作通过。试建不得覆盖原稿。
- 调用方仅在授权仍有效时串行保留返回稿。若改变，须以返回稿重绑配方、插槽和所有旧稿验收证据。只把同稿的 transfer 送入楼层复核与 F。无选点时 transfer 可为空。handoff.status=requested 仅记录 D 的请求，未调度、未验收。

### 试改、选择与否决

1. D 沿用原始 inspect 选两面和宽度。只有出现实测 blocked 的端点，才从该端点及实测阻挡物中列出原有 local_tools 可试动作对应的合法组。方位、原话关系、工作室工序、固定承载组等保护继续生效。仅未证实或步行已通过时不提供移动。D 交 choice、owner、reason。choice 可为 base、refer 或一个完整组路径，仅 refer 填具体责任任务 id。
2. E 仅从选中组的合法动作中选一个。复用 layout_trials.single_move 执行独立试建，preserve_local 核对单组差异、站位、连通与穿插。floor_review.check_trial、layout_trials.verify 和 layout_followup.protect 对照原约束、邻组和真实网格。写域在选组后、实建前与采纳前复核。
3. 仅刷新试稿 sourceRef，将原请求原封保留的起终面、顺序、引文、宽度再次送入 layout_transfer.measure。常规作业站位单列为 0.60 米，不能替代代理选择的交接宽度。前后稿均由 Q 核查指定站位的匿名投影或量测。D 读取同宽结果、常规站位、投影变化和 Q 意见后选择 base、B 或 refer。无通行改善、站位丢失、Q 未确认 B、保护失效或模型夹带替代目标均保留原稿。
4. 日志 layout_transfer_trial 记录 selection、proposal、apply、comparison、observed、decision 或 declined。返回稿的 walkingVerified 只覆盖步行，activityVerified 仍为 false。物件、抓取、负载、视域、姿态和交接另验。只尝试一组一个动作，无法处置的结构瓶颈可请求原责任方复核。局部搜索未找到动作不证明无解。

[专项反例](../../tests/test_mas_layout_transfer_trial.py) 和 [交付日志](../../MAS_TRACK_layout.md) 分列脚本决策、可动实建与已公布旧稿回放。共享接线与真实代理采纳待验。

## r013 · 两个首层实物面之间的有序步行

2026-12-26 · LayoutTransfer-1。WIR-C2 和对应资产为源，量测来自保留稿三角网格，建筑局部右手 ENU，单位米。首层两室的两端可以分属不同种类，各仅有一件也可以查。此工具只读，不依赖试排候选，不接触组写权。既有同室 UseRoutes-1 和入口行程 Journey-1 的输入、输出及验收不变。

### D 决定查哪些面

layout_transfer.catalog(text, built) 按实物组正面和 responsibility.horizontal 列出水平面，提供完整路径、房间、朝向、外框和顶部接触种类。touch 仅反映几何接触，例如台面上的底座不证明物件可拿起。sourceRef 绑定原话、资产标识、路径、构件和首层布局。D 可提交 skip 和依据，或选择两室各一个面、顺序、宽度和理由。例中 sourceRef 换为当稿标识。

```json
{"sourceRef":"当稿标识","start":"level1/room1/desk1/top1","end":"level1/room3/desk1/top1","basis":"quoted","quote":"甲桌取阅后走向丙桌","terms":["甲桌","走向","丙桌"],"widthM":0.75,"reason":"按两端桌面正向抽查一人步行，取阅待验。"}
```

quoted 要求原话中按顺序找到起点、行走动作和终点三段文本。proposed 要求 terms 为空数组，仍须给相关原文。方位先后、任务分工、场景意图中的推断连线都不能单独确立必走行程。引文匹配只能查字面顺序，动作语义及实物对应由代理复核。宽度由 D 自选 0.60、0.75 或 0.90，属于几何抽查参数。

### 量测与失败

layout_transfer.measure(text, built, choice) 重绑原稿两端，拒绝过期、缺件、同室、原词错序和模型自带结论。复用 handoff.travel 的两个受限入口路径，剔除共同行程后从起点正面站位走到终点正面站位。两条入室路径都避让无关房间。use_routes.ordered_crossings 逐段复核楼板内的连续方形扫掠，并查先出起室后入终室。封闭门洞需实测门框，开敞边界按规划前缘和实际障碍检查。输出两端实物与接触、站位、路径、长度、前缘交点、开口区间和沿线限制构件。

步长 0.10，高 1.80。宽度改变会移动站位与取样网格。路径仅是该宽度下的一个可行证据，不保证最短。bottleneck.widthM 是沿该中心线到最近障碍的双倍方形净余，用于定位，不能代替实测门宽。缺入口、单端不可达、扫掠冲突、缺门框或顺序不符均保留未证实状态，不推断整个建筑不可达。walkingVerified 仅表示步行几何已核对。activityVerified 始终为 false，取物、可拆卸性、持物转身、跨层、遮挡及交还仍需独立复核。

### 给集成的最小接线

2dbad0c 的 wb/architecture.py 在 components.attach 后、floor_evidence 记录前，沿当前首层复核权限和额度调用一次 layout_transfer.inspect(run, task, text, (c, asset))。不依赖 selected、重复组、单层建筑或 journey 提取成功。已由 D 选好两面时可直接用 catalog 与 measure，避免再次询问。少于两个有候选面的房间或 D 主动跳过则 inspect 返回空，无通过结论。格式、来源错误仅返回未证实，调用错误沿共享策略处理。

将同一 assetHash 的非空结果独立写入 review.transfer，原 review 为空时创建字典。保留旧 access、journey、内容证据和否决规则，避免重复发布同一楼层事件。现有 creation 的活跃资产过滤、access.decision_input、floorObservations 可传给 F，仍受前两条观察限制。过期需重选复测。集成负责接线并实测 D 与 F。详见 [专项测试](../../tests/test_mas_layout_transfer.py) 和 [板块日志](../../MAS_TRACK_layout.md)。

## r012 · 已交付工位的锚定复核请求

2026-12-26 · LayoutAnchor-1 为 LayoutTargets-1 和 LayoutCoverage-1 的可选扩展。源为 WIR-C2 与对应资产，量测使用同稿首层建筑局部 ENU 米。现有 architecture → layout_trials.rehearse → compare → D.propose 入口不变。没有任何可试排组时仍跳过本轮，不为协商另启代理。

### 约束归属

| 层次 | 判定和责任 |
|---|---|
| 用户与确认细节 | 逐字核对意图和确认内容。明确的方位、数量、工序、照明和通道必须保持。要求在某侧与要求贴该侧墙应分别核实。 |
| 当前硬校验 | furniture_brief 把定向墙锚写入首层 anchors，studio.brief 按序形成 locks。Studio-1 对工位名义外框限墙距 0.20 至 0.35，家具验收按实物组外框检查相应墙距不超过 0.40。布局层没有改写任一约束的权限。 |
| 已交付 | 房间、工位、组内零件由 scheduler 任务链追溯。工序、组内装配、顶灯关联、入口及使用面都需保全。已核验内容的承载组不参与本次请求。已交付任务 id 不授予新写权。 |
| 设计判断 | 原设计的排距、分组理由、估计通道宽度和 D 自拟的往返目标均须对照实物与原话。D 可选择保留、提出待核问题或按原规则试排其他相关合法组。 |

### 输入与返回

仅在 Studio-1、Stations-1 的 custom 工位序列、锚序与当稿台心可对应时，提供 targets.anchorReview.groups。逐路径给出 wall、nominalGapM、lampOffsetM。后者为灯罩发光件 opal1 中心减台面 top1 中心的水平分量。按原生成规则逐灯对应且灯位高于台面才记录，否则为 null。灯心距东西墙至少 0.85 米，平移台面后相对偏移可能改变。名义余量不保证能整体移动。保护原因和 eligible 均不变。

D 使用既有 refer 自选同室同类目标，不增一次问答。以下为示意，sourceRef 须取当稿，owner 须取该室 coverage.owners 的 building，counts 含全部房间。

```json
{"mode":"refer","issue":"anchor","room":"level1/room1","kit":"workbench","quote":"分别在东西两侧加工","counts":{"level1/room1":2,"level1/room2":0},"owner":"b","reason":"两组均在本室，东西分工已有，墙距依据待核。","sourceRef":"当稿标识","groups":["level1/room1/workbench2","level1/room1/workbench1"],"question":"方位是否限定墙距？保留分工、装配和灯具，如何复核入口通路和使用面？"}
```

layout_coverage.check 增加可选关键字 targets。当前来源、原文、逐室计数、责任人或组路径不符，组重复，问题为空，夹带授权或移动字段，均按原有一次更正额度处理，仍无效则保留原稿。有 inspection 时继续绑定 ref 与 reading。旧 refer、keep、stop 和试排不变。

layout_audit.handoff 与 refer 事件的 question 对象包含 cellsHash、owner、returnTo、quote 及 anchorReview。后者含 version、sourceRef、所选组及证据、designQuestion、status=requested、authorization=none。问题仅作设计意见。没有调度、执行、验收或修改 WIR 的路径。

### 最小接线与验证

本分支 architecture 的楼层复核仅在 selected 为真时取布局交接。本次请求返回空选择。请集成在单层建筑收到 layout_audit 后，将同稿的 anchorReview 连同外层依据作为单独的待核记录送当班建筑负责人，不覆盖内容交接，不直接交给移动工具。须先比对 sourceRef、cellsHash、路径与原要求，过期则重测。由建筑负责人结合 interiorStudy.requirements 复核墙锚来源，可保留或拒绝。若需区分侧区与靠墙，须由上游同步表达、布置及验收，并另行明确授权和限定写域。任何新稿须重测组内装配、灯位、入口到目的地的路径和各操作面，再由 F 复核。

已公布 W5 原稿的台 1、2 同侧，台 1、4 跨侧。隔离副本仅将西排向南平移 0.60 米，台 1 至 2 正面站位路程从 3.1 到 3.0 米，台 1 至 4 从 15.1 到 15.7 米。同排实际相对距离保持，前一项变化仅为一个网格。站位采样和跨组协作须分别核查。详见 [板块日志](../../MAS_TRACK_layout.md) 和 [专项测试](../../tests/test_mas_layout_anchor.py)。真实代理是否发起请求、上游是否接收均待集成验证。

## r011 · 当稿试排对象与一次更正

2026-12-26 · LayoutTrials-8 / LayoutTargets-1。WIR-C2 和对应资产为源，建筑局部右手 ENU，长度米。对象标识和保护原因是当前首层的派生记录，不写回 WIR。入口沿用 architecture → layout_trials.rehearse → compare，无新增服务或共享接线。

### 可观察与可试排的范围

对启用 layout_trials 的 D，立题请求和 coverage 事件增加 targets。coverage.inventory 和 screen 仍提供全部已测对象。site.movable 记录通过既有房间与同类约束的种类及数量。targets.eligible 进一步按当稿实物路径、同类公共叶件与已核验内容的承载组筛选。每项给出 path、room、kit、index，键为 groupRef。targets.protected 按路径说明受保护原因，包含方位锚定、单排或同墙、原话关系、保留配置、单件、无共同使用面和已核验承载组等。保护作用于同类时，列出该类实际锚定方向，不能据此把单个序号绑定到其中某侧。

sourceRef 取版本、首层输入、编译后分区、实物路径与构件数据规范摘要的前 16 位十六进制。groupRef 由 sourceRef 和完整路径生成同长度的摘要。两者仅供当次定位，不授予写权。保护条件变化时即使构件未动也要重新立题。索引取组路径末尾序号，不能以清单顺序替代实有编号。

### D 的选择、拒改和纠错

layout 和 repair 沿用原字段，另交当前 groupRef，程序验证其与 room、kit、index 对应。surface 仍取该室该类的公共使用面。旧调用首次只交坐标三元组仍可按当前清单重新绑定，不沿用任何历史授权。显式过期标识不得回退到同名路径。对已提交的试排目标进行更正时须提交当前 groupRef。原有 inspect、keep 和 refer 继续适用。

若没有相关可改组，D 可放弃本次局部试排。例如当前可写对象只有桌子，原话关注固定柜的位置。

```json
{"mode":"stop","sourceRef":"从 targets.sourceRef 复制","quote":"二室柜子靠东。","reason":"调整桌子无法处理柜子方位，保留原稿，柜前使用条件仍待查。"}
```

stop 核对稿件、连续原话和理由，记录 keep 与 activityVerified=false，不产生试案、上交或验收结论。完全没有适用重复组或当稿合法对象时记录 skip，不要求 D 选无关组。

校验分别指出原话、目标组、标识、序号、使用面或指标问题。首次无效后记录 invalid_focus，回传单项 error、correction.quoteStatus 和 requireGroupRef。matched 只表示引文逐字命中，另有 missing 和 notInIntent。D 有一次自主更正或保留机会。原答仅重排 JSON 键也算重复。重复、原稿中途变更或第二次无效时，rehearse 记录 declined，保留原稿，不进入 E 试建。程序不替选实物，不按题材推断保护项，也不放宽通行或采纳条件。

专项见 [test_mas_layout_targets.py](../../tests/test_mas_layout_targets.py)。连续摘录和对象存在不能证明用途或理由充分。真实 D 能否主动更正、放弃无关试排，仍须在集成候选中复核。

## r010 · 入口证据跨线兼容核查

2026-12-26 · 核查 LayoutTrials-7 / 5e28447、ArtReview-4 / dcf1caf、FacadeReview-1 / dd276ea。以下约定用于复用现有记录，未建立新消息格式或生产流程。WIR-C2 和对应 Mesh-1 为源。建筑局部右手 ENU 米，水平视角度，像素原点左上。资料均限当前建筑和指定稿。

### D 实际能收到什么

| 来源 | 现有行为 | D 的权限 |
|---|---|---|
| art_review.inspect → art_activity.conflict | 记录 stage=referral、kind=entryConflict，随后 keep，返回原稿。包含用户摘录、动作、设计假设、目标组、同室使用面、入口整组与必要件两份遮挡证据、有效使用视角、保留条件和复测问题。 | owner=layout 仅标明期望接收方。该分支没有调用 D 或 E。 |
| facade_review.review → layout_reply | 建筑 E 处于有效写域、完成实物绑定、allow_layout 显式启用、E 提出有效的其他洞口引证且源稿复核通过时，向 D 提供 intent、source、selection、order、comparison、evidence、review。 | 只有 recheck、retain、uncertain 和理由。D 收到洞口、视角、投影、引证及门前抽样。无室内全程、活动辨认结论或修改指令。 |
| layout_trials.compare / layout_followup.follow | 试排在建造前读取首层分布和已有内容单点记录。跟进读取已选稿的同组使用面、连通与保护清单。 | 两者均未消费上述后置事件。外观 D 的 recheck 不会自动触发布局试排。 |

只读核对共享快照 8ce1f41 的 wb/architecture.py 与 wb/design_review.py。首层复核先整理现有疑问，再可选调用 art_review.inspect，随后 floor_review.inspect。未见消费 entryConflict 或调用 facade_review.review 的生产入口。该快照没有代表上述两个指定分支已合入。隔离调用验证只说明接口能接收。

### 最小复用条件

1. **源稿和责任域。** 保留来源版本、运行基底、建筑对象、当前任务和 assetHash。用当前构件与网格重新核实绑定。art 的 owner 是期望接收角色，facade 的 source.owner 是建筑对象，不能互换。art 的 cellsHash 取 canonical([c.index.paths,c.cells]) 的摘要，facade 和布局取 canonical(c.cells) 的摘要。各自重算，禁止直接比较异义字段。art 还需核对 designHash。若附 layoutHash，应核对同一 selection、checkpoint 和 protected，空值不能证明已有布局保护。任一来源不符须在当前稿重测，不能沿用旧结论。
2. **实物和原话。** 以活动的 room、path、primaryPaths、corePaths、surfacePaths 或外观 selection.target 与对应 citations.path 重新定位。必须辨别整组、使用面、内容物、遮挡件和另一个洞口。仅有组名时仍需选择并绑定叶件。原文、确认项、假设、复核问题与保留条件分别传递，不将门外展示假设升级为进门后的识别要求。
3. **可复测观察。** 保留稿件顺序、机位、宽度、图像或掩膜摘要及量测口径。按实际问题可复用 sight.entry_cameras 的 passage、west 等视角，指定叶件用 sight.partition 与 sight.measure，操作面用 use_routes.examine。门前抽样和室内路线需各自注明宽度、端点与范围。不同机位、洞口、分辨率、对象的像素不作增减比较。
4. **结果归属。** referral 是待交问题。advisory.layout.stage=answered 仅证明 D 已答复。pending、outOfScope、unreviewed 均不能算完成。只有当前稿复测才可记录复核结果。若声称已改动，还须有对应责任 E 实际操作、源稿和结果摘要、同视角与使用面复核、保护条件检查和最终保留证据。无这些记录时保留原稿，注明未执行。

### 现有动作与边界

- 需要首层复查时，已有 floor_review.inspect 的 study.layoutQuestion 可作为疑问入口，保留 supportQuestion 独立来源。由 Q 根据原话和实物选择检查。若确需返工，由建筑责任方按已有授权和检查结果进入 floor_review.revise。兼容核查未新增分发，也未将任一疑问当作动作回执。
- 对可重排的同室重复组，建造前 D 可选 inspect 或 layout。repair 要求目标使用面已测受阻。跟进只支持已选稿及对应站位，不能靠外观像素触发通行修复。跨区、门窗或分隔调整交建筑或首层责任方。缺少活动实物或跨室取送证据仍归内容或交接责任方。
- 单个柜台不能开启重复组试排。已有 floor_review 的排内顺序与排列方式受 row_for 约束，有通行检查时才能按 access.movable 与 access.shift 申请单组位移，单轴单次最多 3 米且须满足房界、门前和邻物条件。诊断副本的位移没有执行授权。已有覆盖、保留工位或不可动对象可进一步限制选项。原视角不可用、内容缺失或换稿时不得推断已改善。

隔离复核数据与原运行的区分见 [板块日志](../../MAS_TRACK_layout.md)。无新增生产逻辑或自动转派。

## r009 · 从首层图核对功能与空间分布

2026-12-26 · LayoutTrials-7 / LayoutSpace-1。WIR-C2 与对应资产为源，平面抽样、临时禁入测量和示意图均为派生证据。建筑局部右手 ENU，长度米、面积平方米。一次量测只读原稿，不改变房间边界、家具、任务写权或验收条件。

### 调用与读图

生产入口为 architecture → layout_trials.rehearse → compare。仅有适用重复组、启用 layout_trials 时，D 的立题请求增加 plan。use_routes.floor_screen 保留与原 survey 同一张首层入口步行网格，原 survey 返回结构不变。D 可直接立题、保留或交回，也可自选一次 inspect 检查原稿。启用检查增加一次 D 请求，纠错仍限一次。没有新增模型或调度。

plan.rows 北上东右，首个采样点坐标 firstM，列向东、行向南各隔 pitchM。每边最多 48 点。房间字符见 rooms，点表示所有分区以外的入口可达点，井号表示受阻或未达，箭头表示组外框与操作方向。plannedPassage 仅为规划的两排间距。稀疏图可能漏掉窄缝和小件，正式数值从原网格及实建构件量取。

```json
{
  "mode":"inspect","room":"level1/room1","kit":"reception",
  "quote":"前场留空给等候的客人。","reason":"该处兼作柜台入口通路吗？",
  "tools":["area","fronts","bypass"],"boundsM":[1,-2,3.5,-0.5],"surface":"top1"
}
```

D 从实际分组选择 room、kit 和工具。area 或 bypass 用楼板内西、南、东、北四个建筑坐标，单查 fronts 时 boundsM 为空数组。fronts 用现有 surfaces 的同类公共叶件名，未查时 surface 为空串。事件 space_inspection 记录检查请求、原稿 cellsHash、量测结果和 ref。所有工具沿用 0.60 米方形站位、1.80 米高度和 0.10 米步长。

| 工具 | 可复核证据 | 限制 |
|---|---|---|
| area | 选区与各房间相交面积、扣除房间并集的剩余面积。逐行按连续高度求全点可达的最大轴对齐采样矩形，返回中心坐标界与点数。 | 平面分区面积包括障碍。可达矩形在原稿入口连通集内，不表示任何固定净宽、闲置或可摆放。 |
| fronts | 复用 use_routes.examine 检查同一使用面路径、正面站位与室内连通分量。复用 layout_metrics.gap 记录两件从前者指向后者的有向净距及相邻边 front、back 或 side。 | 背面净距无法说明操作面受阻。单人站位不能证明多人同时操作。 |
| bypass | 把选区作为只读虚拟障碍，使用同一入口、房间前缘、组正面和宽度重测。列出新增未达、原已未达、入口及丢失组的站位带是否与禁区相交。 | 直接覆盖端点可造成未达。仍能绕行也不能证明区域无人使用。 |

有 capture 时另存匹配 ref 的 plan PNG，记录图像哈希。西北首点为 diagram.firstM，每个网格点占 4×4 像素。蓝点为入口网格起点 plan.entryM，紫线为分区边界，浅黄为目标室，浅蓝为分区外楼板可达点，灰为未达，深蓝为家具外框，橙框为量测区，绿为原稿连续可达中心矩形，橙点为所查操作站位。此图供审阅，不进入 Q 的盲看或替换原镜头。

### D 的判断和交接

查看后可提 layout 或 repair。若选择 keep 或 refer，沿用原稿核对字段，绑定所查室、种类和 inspection.ref，另交 reading 与理由。reserve、shared、allocation、uncertain 分别表示留白、共享通行、分区失衡或证据不足，按 designHypothesis 记录。检查失败、引用过期或对象错配时允许纠正，未能纠正则保留原稿。工具不按面积、占用率或可达数决定取舍，不自动调配家具。要求重分区时由 D 选 refer、boundary 和原楼层或建筑责任任务，沿用 r008 的 audit.handoff 接线，将选区与测量交回。未采纳时的转发和上级是否接受仍由集成验证。

专项见 [test_mas_layout_space.py](../../tests/test_mas_layout_space.py)。同一教室的相同量测可以支持保留或请求重分区。代理能否主动选中有意义的区域、核实原话和说明取舍需用真实模型另验。

## r008 · 原稿活动分布与责任归属

2026-12-26 · LayoutTrials-6 / LayoutCoverage-1。生产入口为 architecture → layout_trials.rehearse → compare → layout_coverage.survey。仅对启用 layout_trials 的调用增加原稿核对。WIR-C2 与对应资产为源，测量记录为派生数据。建筑局部右手 ENU，长度米。未改变布局试建、候选采纳、Q 观察、F 验收或 WIR 格式。

### D 立题前的证据

先查每个房间独立可动的重复组。无适用组时返回空，记录 skip 和 applicable=false，不编译试排或发起布局请求。跨房间单件不凑次数。后续 final 仍独立核查静态站位，不能按该记录认定布局、实物或取用已通过。

有适用组时，原稿构件哈希 cellsHash 绑定 coverage 事件。inventory 按房间和种类列出实建节点路径，纳入有实体的首层直接家具子树和受测组，保留单件、不可动和未达组。site.movable 单独表示可试排对象。screen 仅筛查组正面。对已有工作室设计的工作台，stationEvidence 复用 studio.measure，列出实际台面中心、受支承工序构件和在制件量测。process 缺测不能用设计分组 designGroup、设计说明 rationale 或可达结果补齐。现有量测无法判断使用者能否辨认完整活动。

owners 以本栋任务和 Scheduler 实际委派关系标明建筑 building、首层 floor、工位 stations 与在制件 piece。仅列已存在的任务。contentReview 在布局请求中只保留原单点位置与观察条件，上游原记录保存在 audit.content。D 自选原话范围、目标房间和实物，可换焦点提出 layout 或 repair，继续原有观察与改案流程。选择不试排时，按下例核对原稿。

```json
{
  "mode":"refer","room":"level1/room1","kit":"desk",
  "quote":"一室每组一张桌子。","counts":{"level1/room1":0,"level1/room2":1},
  "issue":"missing","owner":"t4","reason":"一室未找到桌子，二室单件无法替代，请首层负责人核配置。"
}
```

程序核对连续原话、所有房间的同类实物数和责任归属。目标室有实物可用 keep / distribution 和空 owner 保留原位，活动仍未证实。目标室零组才允许 missing。已有实物可交回 activity 或 boundary。缺组、跨区限建筑或首层责任任务。核对失败允许 D 重新立题一次，仍无有效决定则保留原稿并记 declined。程序不解析理由中的语义或选择赢家。D 提交的具体推断留在 focus 事件，不能据此新增排他约束。原话范围是否充分、目标室和种类选择是否正确仍由代理复核。

### 交回与兼容

立题阶段的 refer 记录 audit.handoff，含原话、房间、种类、cellsHash、逐室实物路径与数目、待核问题、责任任务 owner 和实际交回的建筑任务 returnTo。目标室零组时不虚构 group，也不用其他房间的路径冒充。后续绑定或正式稿跟进的复核由建筑任务接收，保留既有目标路径和观察依据。任务编号仅供追溯，布局不重新激活已交付子任务或扩大写权。旧独立调用保留原格式。专项见 [test_mas_layout_coverage.py](../../tests/test_mas_layout_coverage.py)。

**待集成。** 请集成在 wb/architecture.py 的 floor_review.inspect 前同时保留上游单点记录和未采纳时的布局 handoff，按 cellsHash 核对证据新鲜性。给 F 的原稿分布可从 layout_audit.coverage 取得，若构件已变需按最终稿复测。F 应独立核对原话、活动与排他依据，不应将其他角色的设计推断列为用户要求。本板块未改共享入口或 F。

## r007 · 按原话约束复核试稿

2026-12-26 · LayoutTrials-5 / LayoutScope-1，沿用 LayoutPair-1 与 UseRoutes-1。WIR-C2 和对应资产为源，外框投影、观察与平台文件为派生数据。建筑局部右手 ENU，长度米、相机水平视角度、图像位置像素。本节更新启用 layout_trials 的应用模型在 layout 模式下的立题和选稿。独立旧调用、repair、refer 与原有可达保护不变。

### 先绑定原话和目标实物

生产调用仍经 architecture → layout_trials.rehearse → compare。D 的 focus.quote 逐字引自 intent。记录原稿后、E 提案前，D 读取原话、确认内容、已有内容复核、原稿两组量测和逐组实物清单，提交 scope_request。目标路径、原稿 cellsHash、原话范围、额外假设和目标指标形成 scope，三稿共用。以下例子假定真实清单中两组均有 folio1。

```json
{
  "kind":"activity","extent":"all","parts":[[1,"folio1"],[2,"folio1"]],
  "hypothesis":"减少交接资料时的绕行，同时保留每组观察资料的条件。"
}
```

| 原话类型 | D 绑定的对象 | 可比较的证据 |
|---|---|---|
| activity | 每个受约束组的活动实物，不能只选使用面 | 同一观察规则下的逐件投影和 Q 的匿名辨认 |
| access | 各组的实际使用面，parts 为空 | 到达站位并处于同一室内连通分量。只要求通行时无需活动补看 |
| gap | 原定两组的外框，parts 为空 | 同一方位、可比的局部净距不缩小 |

extent 可选起点 one、预选两组 pair、同室同类全部组 all。gap 仅限 pair。activity 至多列 16 个不重复叶件，每个指定组至少一件。D 判断原话语义和范围，程序不按题词分类。无法绑定可选 refer。指定件缺失不会以同类邻件替代。目标清单只代表本次试验范围，不能据此宣布用户的全部活动已经通过。

### 证据不足时的选择

原稿和可比较候选各有独立 Q 意见、同对量测、constraint、costDeltas。D 可以直接保留、上交，或在有视觉能力时请求一次 activity 补看，例如 `{"choice":"inspect","view":"stations","reason":"分别核对两处资料夹轮廓"}`。补看只提供观察机会。D 不能用步行距离、站位确认或对方台面包络像素代替目标件证据。

stations 分别从每组的可达站位看自己的使用面，同稿合成一张图，每个编号仅在所属格量测。use、peer、entry 分别看起点使用面、从起点转看对方使用面、固定入口。各稿按同一规则重编并核对哈希。Q 只收匿名图、件号、可见像素与件内参考点，图像左上原点，向右向下。scope_observed 记录视点、图像哈希、目标件位置和观察。零像素表示在该图中未显现。沿用 VisionContent-1 的 13 像素碎片下限，低于此值的非零片段或 Q 不确定均不能充当可辨认依据。全部指定件获逐件确认才可记为局部观察保留。原稿明确零像素而新稿确认时可记为局部观察新增。原稿证据不确定时保持未证实。

### 采纳、保留和上交

scope_comparison 在每次选稿前记录各稿证据。ref 从绑定、原稿和候选证据派生，随实物和补看结果变化。互换候选键不改变实物对应的 ref。scope_choice 记录 D 的实际回复。下例的 ref 需从当次记录获取。

```json
{
  "choice":"A","ref":"实测引用","effect":"preserved",
  "before":7.1,"after":4.5,"delta":-2.6,"cost":"gapM","lossDelta":-3.67,
  "why":"两组仍可达，交接时比原稿少走 2.60 米。",
  "loss":"局部外框净距从 6.81 米缩至 3.14 米。"
}
```

D 须说明相对原稿的收益和损失。程序验证 ref、局部效果、原有收益条件、前后值和所选代价的带符号差值。代价无法量化时填 null。why 和 loss 保存在 rationale，属于代理判断。保留或上交使用 choice=base 或 refer 和 reason。选稿矛盾最多校正一次，仍矛盾则保留并记录未证实。程序不比较候选名次。正式建造和后续首层修改按原路径复测通行或净距，活动观察在同机位用三角网格核对目标件是否仍显现。丢失依据沿用既有回退。

**集成请求。** 未采纳时 refer 在 layout_audit.handoff、事件和告警中记录问题，已绑定时附 binding。C2.74 的 wb/architecture.py 在 floor_review.inspect 前仅对 selected 转交布局问题。请集成在未采纳时也传递已登记的未证实问题，并保留已有内容复核。若已有内容交接，可将布局疑问作为附加问题传递。不得覆盖原话、声称已通过或以未采纳稿替换原稿。由集成验证未采纳分支的 floor_review/layout_question 回执。

新增专项见 [原话约束反例](../../tests/test_mas_layout_scope.py)。模型可能错误理解原话或选择不充分的关键件，局部投影和静态三角网格无法证明实际操作、识别准确性或整室体验。

## r005 · 同对实测与旧调用

2026-12-26 · r005 · LayoutTrials-4 / LayoutPair-1。沿用 [试排观察与保留稿复核](74-layout-followup.md) 的首层适用范围、准入和保护。WIR-C2 与对应资产为源，试排构件、量测、投影和平台导出均为派生数据。建筑局部右手 ENU，X 东、Y 北、Z 上，长度米，水平视角度，图像像素。E 的 originalM 与 place 仍以房间西南角为原点。

## 先立题，再试建

调用者仍为 architecture 的 layout_trials.rehearse。D 依据原话和现有构件选择活动、观察起点、同类另一组与共同使用面，在 question 中说明主要使用问题。仅整室 layout 模式需要 goal。例如两组协作需少走动时，可提交下列字段。

```json
{
  "mode": "layout", "room": "level1/room1", "kit": "desk", "surface": "top1",
  "index": 2, "goal": {"peer": 1, "metric": "walkM"},
  "quote": "传递材料", "activity": "两桌间传递材料",
  "question": "能否缩短第二桌到第一桌的室内步行距离，同时保留操作空间？"
}
```

index 和 peer 是同一房间同种可动组的两个不同序号，从 1 起。构件路径由工具绑定。基底和每个候选均按同一顺序、同一组路径和同一使用面路径测量。立题缺项或序号错误可补交一次。原 repair、refer 和无模式的旧独立调用保持原接口，启用 layout_trials 的应用模型不能靠省略 mode 绕过复核。旧事件可离线重放，不能由工具事后替 D 指定目标。

E 从同一原稿独立试排，至多三轮。沿用原实物差异、穿插、门口、操作面、邻组、站位和连通保护。非空新稿自身须与原稿有至少两处实质差异。两份新稿若所有组朝向与两两外框在东西、南北轴上的先后或重叠关系均相同，要求改换组织。补交可组合多个逐件预检的位移和转向，组合仍须实建核查。仅一份有效新稿时沿用 D 请求原稿对照的机制。允许显式原稿作对照，同一原稿只观察一次。

## 实测和决策

每个 pair 记录版本、坐标单位、两组及叶件路径、外框、方位、两端站位状态和以下四项。comparison.primary 记录预选项 before、after 与 delta，始终为后减前。desired 给出目标方向。各项差值见 deltas。缺测或不可比为 null，不能算收益。

| 指标 | 目标 | 量测范围 |
|---|---|---|
| gapM | 增大 | 从起点看另一组，正交投影重叠且同方位的两组水平外框边距。换边、错开或间隔内有第三组遮入时无法同向比较。局部外框净距不证明通路存在。 |
| walkM | 缩短 | 两使用面实测正面站位间的室内四邻格路径长度。UseRoutes-1 的 examine 增加可选关键字 origin，指定连通分量搜索起点，避免经第三站绕算。宽 0.6 米，高 1.8 米，步长 0.1 米。 |
| linked | 从 0 到 1 | 两站位同属室内连通分量为 1，未核实的路径状态单列。无法用入口可达替代室内连通。 |
| visiblePct | 增大 | 从起点站位 1.76 米眼高朝向对方使用面中心，水平视角 90 度，宽 420 像素。用全场该叶件可见像素除以同机位单独投影像素，结果为百分数，差值为百分点。无站位或投影分母为零时缺测。 |

Q 分别观察原稿和各候选的入口、平面、起点使用视图或匿名量测。转看另一叶件的遮挡计算独立于这三幅图。D 收到原话、确认要求、各稿实测和 Q 的意见，按预选指标、已知代价和未验项取舍。若改稿缩短了步行距离但也缩小了净距，可选择如下结果。

```json
{"choice":"A","before":7.1,"after":4.5,"delta":-2.6,"cost":"gapM"}
```

cost 取自该稿 costs 的一个键。它列出同对退化或不可比项，也可列出其他相邻组的净距损失，未见上述代价时提示活动待验。某一处变窄不会自动否决其他目标的改善。选择原稿只需提交 {"choice":"base"}。数值、方向、站位确认或代价与实测不符时，记录 contradiction 并允许 D 校正一次，仍矛盾则保留原稿。工具从已核对的数据生成 decision.advantage 和 cost，保留原有 decision 结构。无自动替选。

事件 focus、base、request、apply、built、observed、comparison、decision 和 mesh 分别记录立题、源构件哈希、工具实参、各稿实物、观察、差异、选择和正式复测。正式建造及后续首层修改用三角网格重新绑定叶件外框，再按同一目标与原稿试建值比较。收益消失则由既有 rollback 或 review_rollback 保留上一步。F 与保存重开验收仍独立。

## 限制与验证

仅支持同室同种组的共同叶件。外框投影不识别具体工具、工序、透明度、姿态或动态协作。站位随布局改变，可见率有像素采样误差，路径有网格误差。原稿基线是构件包络，不保证与正式网格等同。组织关系检查不判断语义设计优劣。额外一次原稿观察和至多一次选稿纠错会增加模型调用。专项测试见 [test_mas_layout_metrics.py](../../tests/test_mas_layout_metrics.py)，本轮离线证据与待验项见 [板块日志](../../MAS_TRACK_layout.md)。
