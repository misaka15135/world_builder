# 灯光与材质的局部试改

LightingTrial-1，r006，基线 312ec77。WIR-C2 与 Mesh-1 是源，平台导出为派生物。使用右手 ENU，建筑底面中心为局部原点，长度米，WIR 角度弧度，诊断镜头水平视角用度。首版在源码环境中工作，待集成接线和真实模型验证。

## 生产接线申请

调用方为 [composition/flow.py](../../wb/composition/flow.py) 的 construct_one。仅在初建、非街区、非跨楼、非区域原型、单栋单实例且未做实例材质映射的分室建筑上启用。在 architecture.design 返回成功后、scope 交付前插入以下调用。只有当前 E 拥有 owner 写权。若还有其他板块试改，必须串行传入最新 result。

```python
from wb import lighting_trials

if (not (street or linked or regional) and len(specs) == 1
        and len(by_key[k]) == 1 and not w.specs[owner][2]
        and result[0].get("subdivision", {}).get("level1")):
    result = lighting_trials.review(run, scope, owner, text, result, flow.builder)
```

已有额外保护时传入关键字 locked，如 ("level1/room1/reading1",)。传递原话和已确认约束。整栋禁改、无法映射的保护要求应跳过。不要把共享原型当单个实例写。review 返回同形的 (recipe, (asset, slots))。上游继续交付，World.construct 绑定槽，World.scene 用原材质表生成 materials，composition 写入实例 architecture 与 programs，Creation 继续 SceneCheck、F 复核及候选流程。工具不自动接受项目。旧调用与 WIR 版本不变。本分支没有修改这些共享文件。

[review](../../wb/lighting_trials.py) 调用 Scheduler.ask("E", "propose", ..., task)，由 Scheduler 转入 model.request。E 收到结构化观测，未发送图片。代理可在观察前后保留原稿。每次调用记录 lighting_call，实测为 lighting_observed，原稿与各候选成对记录 lighting_comparison，最终为 lighting_result。事件关联任务、对象、原配方与资产及槽摘要、原资产、叶路径、实参、帧摘要与候选资产。run.capture 存在时留 PNG。集成按最终 WIR 的实例 assetRef 和 overrides 核对是否真正采用，不能把试建或 E 选案当成 F 或用户接受。

## 代理决策与工具

1. survey 提供首层分室名称、边界和组内构件中心均值。E 区分 quotes 中的连续原话和 reason 中的假设，自选同室 1 至 3 个组、视点、目标和水平视角。眼高 0.6 至 2.1 米，视角 40 至 100 度，目标在首层范围。无导航可达性保证。工具验证摘录、范围、角色和版本，最多展开 96 个叶件。
2. [测量](../../wb/lighting_surface.py) 依据原稿实际三角面、其他面的遮挡与 Components-1 索引段形成叶面掩码。E 看到实际颜色、金属度、粗糙度、发光、可选项及逐件读数。由 E 决定过暗、过亮、色彩分离或辨识是否有问题。focus 是使用面，reference 是另一参照，均不得是 opal 或 work_light。两者可见内部像素均须达到 12。不能用亮灯替代缺件、可达性、支承或形体实测。
3. plan 允许 1 至 2 个不同策略，逐案从原稿只改一个已观察叶件。例如 E 可对比同材异调和既有灯罩切换，或只检查邻近构件。试案不叠加。E 从 compare 回执选择 base、已测方案，或依据结果用 revise 再试一次不同操作。工具不排序，评估仅凭灯罩自身、整图变亮或孤立噪声不可证明使用面改善。
4. [执行](../../wb/lighting_material.py) 使用副本的 geometry.architecture.overrides[path].color，重新调用 components.restore、architecture.realize、components.attach。建筑不能写普通网格的 partColors。核对配方只改指定叶、槽与网格分区对应、全部叶件三角形坐标及法线逐项相同，归一 WIR 的正负零。保留原有额外验收信息和未知字段，更新重建的层摘要。任何几何变化均拒绝。重开依据 WIR 的实际资产和配方，无需再次调用模型。

典型回执结构如下。路径、机位、策略及依据均由代理提供，示意值不构成设计默认值。

```json
[
  {"quotes":["阅读"],"reason":"从坐姿看桌面与支腿分界","groups":["level1/room1/reading1"],"camera":{"eyeM":[0,-3,1.1],"aimM":[0,0,0.8],"hfovDeg":65}},
  {"focus":"level1/room1/reading1/top1","reference":"level1/room1/reading1/leg1","diagnosis":"桌面与邻面亮度接近","plans":[{"path":"level1/room1/reading1/top1","color":"light_oak","reason":"试浅色桌面"},{"path":"level1/room1/reading1/leg1","color":"dark_walnut","reason":"改试压低支腿明度"}]},
  {"select":"base","reason":"两案均未能改善使用面的辨识，保留原稿"}
]
```

## 同条件与能力限制

- WIR 的 baseColor 为线性 RGBA，metallic、roughness 和可选 emissive 线性 RGB 分量在 0 至 1 内。Mesh-1 保存分区和槽索引，实例保存材质引用。只允许已有 FINISH_NAMES 材质族的原色、浅色、深色，以及 opal 或 shade 构件在 opal 与 work_light 间切换。后者同时改变反射颜色、金属度、粗糙度和自发光，不能单独归因于发光。未改共享材质或导出。
- 当前没有通用的 WIR 灯光对象、配光、功率或照度验证。预览 ui/preview.js 对 opal 额外设置自发光，对其他发光材质另设昼夜强度，reading 模式还临时加点灯。GLB 使用 emissiveFactor。投影快图不是路径追踪。以上均不能互证。若需独立调光，最小后续扩展是为灯具叶件增加可选线性 emissive 覆盖并绑定独立实例材质，约定重建、预览和导出一致读取。本轮不引入该字段。
- 只读复用 tools/lit_job.py，独立临时目录中以 Blender 工厂配置、Cycles CPU、4 线程、12 样本、4 反弹、降噪、AgX、EV 1.5、420×252、同一太阳和天空渲染孤立建筑。以建筑局部轴计算日照，不代表旋转后的世界环境。记录并逐项核对机位、环境、渲染参数和 Blender 版本。固定原稿掩码，仅在几何完全相同条件下复用。wb/lighting_pixels.py 在 Blender 中按 Non-Color 读回显示 PNG。每帧最多 90 秒。当前打包配置未带两份脚本，缺失时保留原稿。工具不写曝光或日照到 WIR，也不改变基准工具或评分。
- Y 为显示 RGB 码值按 0.2126、0.7152、0.0722 加权，范围 0 至 255，不是勒克斯。记录 10、50、90 百分位、RGB 中位数和 Y≤24、Y≥231 的像素数。投影按深度归属，去一像素边缘。surround 为同一可见叶轮廓外切比雪夫距离 2 至 4 像素的混合邻域，含其他物体和遮挡物，不指定为某个物件。少于 12 像素不计邻域差。surroundGap 为叶面减邻域的中位差，medianGap 为使用面减指定参照的中位差。delta 分全图、使用面、邻域报告有符号均值、绝对差均值、绝对差大于 5 的像素数。阈值用于描述变化，不是通过线。叶件可包含侧面，混合背景、透视、抗锯齿和低样本噪声限制解释。
- 已确认修改、显式保留语句、既有覆盖、不可绑定的实物、无效保护路径均保留原稿。原文明示的登记材料和灯光受保护，别名及复杂否定识别有限，仍需上游传入锁定范围与 F 复核。缺证、越界、过期、重复、渲染失败、选择未测稿或所选稿使用面和参照记录完全不变均回退原稿。用户取消继续向上传播。不写正式项目、不自动挑选次优方案。已测和待验范围见 [板块记录](../../MAS_TRACK_lighting.md)。

## r007 增量 · LightingRelations-1

基线为 r006 冻结提交 c42c2e9。保留 LightingTrial-1 调用签名、原回执、一次只改一叶的权限和回滚条件。增量不改 WIR、工具基准、渲染设置、共享调用点或导出。新增元数据 relationVersion。由集成在采用 r006 的同一入口串行试合，无需增加模型调用轮次。

### 关系目标与权限

- survey 的 rooms 增加 Components-1 关联的 windows 和 windowCentersM。坐标是窗组所有构件中心的算术均值，建筑局部 ENU 米，仅供选视角。E 在 reason 说明目标，在原 groups 之外可用 watch 指定至多两个不同的同室只读参照，如未选择的另一组或窗组。跨室、与 groups 重叠、子件冒充组、未知路径均拒绝。watch 不授予任何材质写权。
- plan 的 focus 仍是 groups 内可见叶。reference 兼容原叶路径，也可以是 @surround、watch 内一个组路径或其可用的窗洞键。一个可见使用面加有效背景即可比较。少于 12 个内部像素只报告样本数，不得用作决定性的主参照。窗洞、窗边、邻组、全图均不能作为写入路径。若邻组也要参与备选编辑，必须在 survey 中划入 groups，不能在比较途中扩权。
- 示例片段如下。示意路径由当次观测清单提供，机位和目标仍由 E 选择。

```json
{
  "groups": ["level1/room1/reading1"],
  "watch": ["level1/room1/reading2", "structure/facade/north/level1/window2"],
  "reason": "核对窗边与阅览面能否同时辨认，并观察另一组的暗部细节"
}
```

E 可选 reference 为上述窗路径、对应窗洞键 structure/facade/north/level1/window2#opening、另一组路径或 @surround。lighting_context 保留初测只读区域。plan 收到原稿测量，compare 收到每案的 relations。E 结合具体使用要求判断仅有小块收益、无关区域变化和未选区受损，按原协议反提不同单叶试改或选择 base。工具拒绝失效证据，不按指标分配优先级或选案。

### 关系测量与限制

- [掩码](../../wb/lighting_surface.py) 使用原稿索引段与全建筑遮挡。只读组统计该组叶件可见区域的并集，外缘内缩一像素，保留组内边界。窗组包括洞口周边实体。仅对具有上下对齐 wall1、wall2 的矩形窗，由两段实际网格的高程间隙和水平范围构建诊断投影面，与原稿空背景像素求交得到 #opening，不写入 WIR。被遮住的窗不借用其他窗的天空。不支持复杂洞型时省略窗洞键。窗洞只反映孤立建筑视角下直视天空的显示值。
- [关系回执](../../wb/lighting_relations.py) 中 @frame 为全图，@focus 为使用面，@surround 为原有外圈，@siblings 为同一选中组其余叶面分别去边后的并集。focusGap 为使用面中位亮度减对应区域中位亮度。不同掩码可相交，不可相加。每个试案复用同一批掩码，和原稿对应像素比较。
- 暗部 Y≤24、亮部 Y≥231，blackPx 和 whitePx 为 Y≤1、Y≥254 的近端点计数。newDarkPx、leftDarkPx、newBrightPx、leftBrightPx 分开报告进入与离开各区间的像素数，避免两处增减抵消。over5Px 为绝对变化大于 5 的像素数。step90 为区域内部水平和垂直相邻像素绝对亮度差的 90 分位，少于 12 对省略。亮度与差值均用 0 至 255 显示码值。色调映射、噪声、遮挡和取样尺度都会影响结果，不能由这些统计推断物理曝光截断、可读性合格、内容完整或窗边照度。不同分辨率应各自与同像素尺寸原稿比较。

## r008 增量 · LightingRecheck-1

基于 e2d024b，按 c548a7d 的调用链核对。本节更新前文的试改时序和引文要求。建筑局部右手 ENU 米，WIR-C2 角度弧度，水平视场角度，影像读数为显示 RGB8 及像素。此接口仅返回待复核材料，绝不生成 floor_evidence 或验收决定。

### 原因与接线申请

c548a7d 的 wb/composition/flow.py:1024 在 architecture.design 返回之后才调用 design_review.finishes。此时 architecture.py:1899–1908 已对绑定资产发出 floor_evidence。design_review.py:100–110 因新旧资产不同退回，creation.py:284 仅将当前资产的 floor_evidence 送 F。后置替换资产会使原来的不确定项从当前筛选中消失。不得修改旧事件的 assetHash，不得只换摘要或复制 assessment。

最小接线由集成完成。沿用 composition/flow.py:1016 的非街区、非跨楼、非区域原型、单实例、无映射检查，将布尔资格作为可选参数传给 architecture.design，默认关闭。在 architecture.py:1740 的 floor_review.inspect **之前**、art_review.inspect 返回和写域核对之后插入。复用现有 design_review.allowed 授权。以下是调用片段，不能将返回值直接交付。

```python
from . import lighting_recheck

original_input = review_input
pending = None
if allow_lighting and first_floor and design_review.allowed(
    run, task, owner, "lighting_review"
):
    locked = set(checkpoint["groups"] if selected else ())
    if content:
        locked.add(content["proof"]["support"].rpartition("/")[0])
        locked.update(content["kit"]["sourcePaths"])
    if "supportQuestion" in study:
        locked.add(study["supportQuestion"]["group"])
    pending = lighting_recheck.before_floor(
        run, task, owner, text, original_input, flow.builder, locked=locked
    )
inspection_input = pending[0] if pending else original_input
proposed, review = floor_review.inspect(
    flow, task, owner, text, item, study, inspection_input
)
```

- 上游合并其他禁改路径。此处 owner 必须仍为实际写域内的建筑编号。该分支跳过原来的后置 finishes，防止重复试改。旧后置路径保留原有回退保护。不得在 floor_evidence 之后补调本接口。
- [before_floor](../../wb/lighting_recheck.py) 接收原生 (Construction, 未绑定 Asset, slots, evidence)，以现有构造参数创建临时副本，剔除原验收报告，绑定后调用 lighting_trials.review 的生产 E 入口。原稿不动。若选试稿，只返回 ((待验构造, 未绑定试稿 Asset, slots, 新建模报告), 局部凭据)。试稿拆去 Components-1 绑定供现有首层流程使用，重绑摘要须完全一致。无选案、已有覆盖、已有首层验收、无权限、旧证据、参数或实物变化时返回 None。取消、鉴权和拒绝类调用失败向上传播。原文摘录现在必须至少一条且逐字连续，E 可保留原稿。
- pending 的状态只能为 pending_floor_review。保留现有 layout_followup.retain_review、content_trials.protect、journey.finish、layout_trials.final_check、furniture_brief.report 及 F 复核。对 pending 必须核对新首层输入、最终未绑定资产 trialRaw、重绑后的 trialAsset、实际控制的 owner 和最新配方。若首层再改实物，原光材凭据失效，不能把它算作已核验试稿。新用途、交接与观察必须绑定最终实物。c548a7d 的 floor_review.revise 在 route 且 c.overrides 非空时会禁用移动选项，若需移动，退回无光材覆盖的原稿重新处理，不得去掉覆盖伪装相同实物。
- 无返回、跳过、revision 为 0、uncertain、conflict、repair、局部待证、交接或路线未证、写域变化等情况都不能据此采纳。退回 original_input 并重新复核实际保留稿，清除被退回试稿引用。若额度或任务状态不允许重验，原稿保持待核实并向 F 明示缺口，不能让筛选过程消除否决或产生默认通过。只有上游真实复验流程有权发布新的 floor_evidence。集成未接线时维持后置回退。

### 可调用局部证据

`lighting_recheck.local(before, after, events, task=task.id, owner=owner, text=text, locked=locked)` 接受两份 (recipe, (已绑定 Asset, slots)) 与同一轮受信 Scheduler 事件。核对任务、所有者、原稿绑定摘要、原文、观察组、操作和 E 决定。要求仅声明的一叶发生合法材质变化，原稿与候选的全部叶路径、索引归属对应的三角形坐标和法线相同，重新核对材质槽、配方与 Components-1 的对应。禁止用单一资产摘要替代逐叶比较，允许重排材质批次。对原稿与试稿分别在同一机位重投影，逐件比对内部掩码及观测样本数，建筑实例在世界中的变换与摆放不在此凭据范围。失败不出具有效记录。

lighting_recheck 事件记录资产摘要、单叶路径、改前后材料、局部包围盒、同组其余叶的材质和读数、全部叶几何摘要、掩码摘要、相机、渲染参数和两张图像摘要。imageHashes 对 PNG 文件，rgbHashes 对解码后按行 RGB8 字节，老事件缺后者时为 null。局部投影复核不认证任意外部提供的图片，离线核验须查源文件。诊断机位固定为 E 选定的补充视角，不保证它是用途验收镜头。

### 必须失效并重验

1. 旧资产的匿名观察与点位命中、部件辨识、房间视图、装配盲辨、入口与站位视线、光照或默认预览。新诊断图不能替代原验收镜头。即使遮挡掩码相同，间接光、边缘辨识、图像颜色仍可能改变。
2. 布局保护、内容与承载面绑定、家具可达性、用途站位、取用路径与净空。重跑相应的几何保护，不将原报告迁入新资产。
3. 活动实物是否存在、结构是否可认、数量与同款关系、跨室交接、使用顺序、全程路线和局部遗留问题。灯光改善不补足缺件或证明功能。
4. 原 floor_review、floor_evidence、scene_check 和 F 结论。旧失败和待证问题作为重验清单保留，不可当作新资产验收记录。未接线时没有任何新增采纳权限。

## r009 · 调查纠错和证据覆盖

沿用 LightingTrial-1 和 LightingRecheck-1，新增可选事件和上下文字段。集成继续调用 `lighting_recheck.before_floor` 或已有 `lighting_trials.review`，同一轮只用一个入口。若外层限制模型调用次数，调查阶段最多多一次 E.propose。无新增渲染轮次。正式镜头取证与 E 的调查互相独立。

1. E 结合 intent、实际首层房间名、构件组和局部坐标说明要核对哪一处使用面。房间大小、编号、已有镜头、同类构件的出现均不能确定主区。工具不选房、不截短选组、不补写原话。
2. 首次 survey 的引文缺失、空白、脱离原文或组数超界时，`survey_issues` 一次列出相关字段。记录 `lighting_survey_rejected`，将 `correction.previous` 和 `correction.issues` 连同同一用户原话、房间清单、锁定项与源摘要交回 E。只允许一次 `survey_retry`。有效首答和主动 keep 沿原路径处理。
3. E 可重交完整调查，改选区域或机位，收窄至同室 1 至 3 个不同组，将纯参照移至最多两个只读 watch，或交 keep 停止。引文均须逐字存在，相关性由代理判断。两次均未通过则保留原稿，不进入实测。权限、禁改、组与窗的归属、展开上限、相机和写入校验仍适用。
4. 实测原稿后，`lighting_context.coverage` 随 plan 和 compare 输入 E。room、name 标识所选房间，visibleLeaves 分组统计去边后至少 12 px 的叶件数，含零。outsideSelection 仅列选区外的首层房间，不能断言其完全不入镜。结合 surfaces 中的具体叶、样本和读数决定是否继续。只看见灯具、同款家具或邻室不能证明目标可读。未覆盖时说明缺口并停止。
5. `local` 在同任务、对象、源摘要和原资产内复查首次调查、拒因、重交、原稿测量的先后和唯一性，按重交后的引文、组及相机重新校验。缺失、重复、拒因不符或原稿测量后改选均拒收。没有重交的旧回执仍需通过原校验。开始测量后固定机位、EV 1.5 及其余诊断设置。沿用上节全部失效规则，局部记录只到 pending_floor_review。

仓内专项使用模拟回执。离线 `LightingCoverage-1` 以旧 WIR 实物遮挡投影检查叶面，单位为局部 ENU 米、水平视角度、去边像素数。普通投影不提供同曝光的亮度，入口远观也不能替代目标使用位置的观察。后续正式取证若缺少目标使用区镜头，由集成另行补证。

## r010 · 改色与首层验收的接口边界

核查对象为集成快照 `8ce1f41` 的单栋、单实例新建路径。其中光材实现对应 `ebf08d2`。另用 `45633e7` 对照同一接口。下列行号按集成快照定位。

- **当前后置入口**。architecture.py 第 1740 行先检查首层，第 1902 行将复核结果绑定到附带构件索引的资产。composition/flow.py 第 1024 行再调用 design_review.finishes。它看同任务且 assetHash 等于原资产的 floor_evidence。存在时，无论旧决定是 keep、uncertain 还是其他值，只要候选资产改变就退回原稿。判断最终稿看 lighting_retention.retained 和 WIR 的 assetRef。
- **证据缺失**。architecture.py 遇到可恢复检查失败可令 review 为空。没有匹配的 floor_evidence 时，finishes 可以返回变色候选。creation.py 第 284 行只将当前场景仍引用的资产对应的首层记录送入后续审阅。这个筛选无法证明每个候选都有新记录。不得把无旧证据、过滤后列表为空或 E 选中当作首层通过。
- **待接的前置入口**。快照中没有调用 before_floor。该函数在试改前后核对既有首层记录，同任务或同原资产已验即拒收。local 允许独立检查历史两稿，成功只产生 pending_floor_review 和失效清单。它不会授权写入旧验收，也不能阻止调用方在返回后错误挪用事件。接线位置仍为 art_review 后、floor_review.inspect 前，保留原稿整组输入，禁用本轮重复的后置试改。

### 光材写入方的最小复测清单

| 对象 | 需要重新核实的事实 |
| --- | --- |
| 资产和写权 | 确认任务、实例、授权、禁改路径和原稿摘要未变。分别记录原稿与候选的裸网格、附构件索引的资产、配方、材质槽和实例变换。将实际送验的网格重绑，与最终 assetRef 核对，不能用裸网格摘要指代绑定资产。 |
| 逐叶改动 | 只允许所报一叶的合法材质变化。比较 overrides、构件路径和层级、全部叶的三角形、法线及实际槽对应的颜色。同组邻件也要核实，不能仅比较槽编号。后续返工若再次改变资产，先前的对照报告只能指向试验当时的两稿。 |
| 相机和影像 | 对两稿核对实物、PNG、局部 ENU 米机位、水平视角度、分辨率、曝光和渲染设置。看使用面、参照与邻件遮挡及读数。独立补验入口、各室操作与取用站位，旧图、旧盲辨和局部诊断均不能代替新用途证据。 |
| 逐室和交接 | 使用新资产重新核对布局保护、支承与内容、独立辨识、各室陈设与活动、站位、朝向、视线、可达和净空。核对跨室同款实物、起终点和取送路线。保留所有旧缺口，交由本次实物复核。仅在本次首层检查实际完成后按最终资产发布新 floor_evidence。 |
| 场景、F 和回滚 | 用最终实物重跑 scene_check 与 F，显式保留逐室未决项。缺证或复核失败时不宣称通过。回退时整组恢复原配方、构件、网格、槽和相应报告，重开 WIR-C2，逐叶核实材质并排除候选资产残留。原稿原有的失败仍然有效。 |

### 集成前置接线草稿的复核缺口

17:39 另查 integration-r007 工作树。此处按文件内容区分已提交快照与并行修改，见本树 `.lab/mas_design/r010/lighting/draft.json`。design_review.py 文件 SHA-256 前缀 `cca39d52`，architecture.py 为 `f5e68a42`，floor_review.py 为 `28ef3a28`。

- 草稿的 architecture.py 第 1772 行改由 design_review.floor 先取待验稿，再通过 inspect_floor 对该稿执行首层检查及布局与内容保护。第 1929 行检查最终绑定的 trialAsset。失败时 floor 记录回滚，再以原稿调用 inspect。这里没有直接读取旧 floor_evidence 作为新结论。
- 资产一致与复核充分是两个条件。checked_light 第 85–88 行对 `assessment.get("checks", ())` 逐条验证状态。空集合会通过，未核对房间集合。floor_review.activities 的逐室分支已验证房间集合，但视线分支第 675–698 行可以只给 decision、reason 和局部观察。局部 keep 不能替代其他房间的用途复核。
- 用真实旧三稿与隔离回调，缺 checks 的 keep、两室中只报一室 supported、附旧资产标记但返回新网格的模拟 keep 均被该草稿留下。后两项为人为构造的接口反例，不能据此认定生产回调实际迁移了旧验收。正式 r006/new 未使用该草稿。
- 建议集成在 checked_light 接纳前，核实本次检查实际对应返回的候选资产，复用现有逐室检查，要求房间编号与当前首层一一对应且全部 supported。若本次仅有局部观察、绑定不符或覆盖不足，沿已有回滚分支复核原稿。不要将旧结果改写为新资产摘要。光材写入方先于此回调返回，无法核实后来的逐室结论。

## r011 · 同室重选和已有照明的实物依据

### E 的选区回执

沿用 LightingTrial-1 的 survey → 可选一次 survey_retry → plan → compare。首次组数、只读参照数超额，关联房间不一致、选组和参照重叠或引用不合要求时，Scheduler 通过原有 E.propose 把以下字段送回模型。有效首答不增加调用。

- `correction.previous` 保存完整首答，`issues` 分列拒因，`requested` 列本次 groups 和 watch 的数量。绝不截短列表、改写原话或选定房间。
- `quota` 给出一室、1 至 3 个不同观察组、最多 2 个独立只读参照、最多展开 96 叶的限制。`byRoom` 按真实房间 ID 列出 groupLeaves（各组展开叶数）、windows、requestedGroups 和 requestedWatch。沿用 rooms 中的中心点、名称和关联窗，入口等非数字房间同样按实物处理。组和窗只按真实归属与关联校验。仅有组资格不代表可改，locked 仍有效。
- E 可换室、换组、换机位、放弃，或把同室纯参照移到 watch。不会把第二室当作已核查。第二答仍不合格则直接保留原稿。local 按同一源资产恢复房间清单，核对首次拒因和重交时序。其余写入权限、诊断设置、失效与复测规则不变。

### 供 content 读取的 LightingOverhead-1

最小接线位置在已有实物检查中，代理已给出具体承载叶、尚未决定改建时。传入本次实际 `built = (c, asset, slots, report)` 以及代理明确选择的承载叶路径，返回只读事实。当前未改共享调用方。

```python
from wb import lighting_overhead

receipt = lighting_overhead.measure(built, [support])
```

实建时默认用当前 kit 的材质定义。核验已保存 WIR 时显式传 `materials=scene["materials"]`，使用本实例实际槽和 Mesh-1，限无实例改色的纯色建筑。调用方核对 WIR 内容摘要、assetRef、实例变换和材质来源。更改网格、配方、槽、发光值或目标路径后重测。回执中 inputAsset 为输入网格摘要，sourceAsset 为重绑后的资产摘要，materialHash 为按槽顺序取用的材质摘要。

`emitters` 来自实际非零发光叶，含线性 RGB、包围盒中心平面位置和该处最低交点。按目标逐一返回 `targets[path]`。每行给出发光叶、目标最高交点高度 surfaceM、垂直间隔 gapM 和两点之间的遮挡叶 blockers。使用建筑局部右手 ENU 米，剔除水平投影退化的三角形。只检查本建筑内这一条竖线，空心灯、偏置光源可能不命中。多条命中全部返回，不指定最佳灯具。无命中不证明缺灯，无遮挡也不证明照度足够、过程可辨或必须添置桌面灯具。

content 可将此回执作为已有实物及空间关系的一项证据，结合另行取得的同源、同曝光使用面读数交代理决定是否补查。普通构件投影、中心竖线、发光材质和验收图不得互相替代。不要据此给识别或首层活动直接判通过。

## r012 · 单叶改色的几何拒收记录

实建与局部复验共用 `lighting_material.check_geometry(old, new)`。仍以每个叶路径下按原顺序展开的三角角点位置与法线摘要完全相同为几何条件。全局材质分组可改变部件与索引起点。只规范正负零，所有其他非零差异均保留。WIR 持久化、同机位同曝光比较和后续验收规则不变。

不一致时抛出原 Invalid 类别下的 GeometryMismatch，先拒收，再附加差异说明。试建失败返回原稿，事件 `lighting_result.selected` 为 base。独立局部复验抛错由前置入口记录为 `lighting_recheck.status` 为 rejected。两处均可读取可选的 `geometryMismatch` 字段，无新增调用、渲染或重试。集成只需保留现有事件的该字段及相邻试案回执。

LightingMismatch-1 记录两份已绑定 Mesh-1 的资产摘要、差异叶总数 changedLeaves、路径字典序第一处 firstLeaf 和该叶双方摘要。kind 仅描述这一叶，其他叶仍需核实。双方有此叶则列角点数，等长时另列零基首个差异角点和 `xyzMNormal`，两行依次为原稿和试稿的建筑局部右手 ENU 米坐标及无量纲法线。

| kind | 已拒收后的定位依据 |
| --- | --- |
| membership / count | 叶路径缺失或该叶展开角点数不同 |
| order | 忽略面列序和单面起始角后，带法线的有向三角形多重集相同 |
| normals | 有向三角形位置多重集相同，但所附角点法线不一致 |
| triangles | 顶点坐标集合相同，有向三角形位置多重集不同，包含绕序或不同剖分 |
| vertices | 顶点坐标集合不同 |

分类只用于定位。即使 order 也不能采纳。差异被隔离在该试案及其依赖证据内，禁止自动再建直至通过。未取得原始两稿时，无法从一条旧错误文案倒推出差异类别。若再发生，优先关联原始任务、叶件、Blender 输入与原型、材质槽和两份绑定网格，再核对各自 WIR 持久化。不能因单一分支失败调整曝光、跳过失效检查或放宽其他场景的验收。

## r013 · 无合适改案时保留或请求转交

LightingTrial-1 沿用原 E.propose 入口。plan 收到的每个可见叶件增加 `restrictions`。只允许实际 choices 列出的操作，仍由原权限、原话和材质能力共同决定。多个限制可同时出现。

| 字段 | 可证事实 |
| --- | --- |
| lockedPaths | 调用方保护的本叶或上级路径。保护原因要查原任务，不能据此推定用户指定了该材质。 |
| finishMention / lightMention | 原话中的材质或灯光词项命中保守限制。词项命中本身不能证明指向某个具体对象。 |
| noToneFamily | 当前材质没有开放同材深浅选项。 |

没有可见叶时直接保留。存在可观察叶但全部只读时也允许 E 看实测、解释放弃或请其他责任方复核。此种情况下比旧入口多一次 plan 调用，不增渲染。当实测使用面与独立参照均有效时可交下列回执，referral 可省略。未能核实使用面时仍可直接交 keep。

```json
{
  "focus": "<已测使用面叶路径>",
  "reference": "@surround",
  "diagnosis": "<引用实际读数和操作限制，区分观察与待核假设>",
  "plans": [],
  "referral": {"to": "content", "question": "<需要另行核实的实物问题>"}
}
```

空数组代表代理决定无合适试改。只读组以外有可写叶也允许放弃。必须通过原机位下的使用面、参照、非灯罩、有效样本、来源、写域和原稿摘要检查。仅空数组允许带转交请求。错误对象、问题为空、缺失参照、过期资产、同时提交修改与转交都不能形成有效请求。非空方案仍执行原先的一至两案、严格重建、固定曝光、比较和验收失效规则。

`lighting_result` 保持 selected=base，增加 outcome=no_trial。agentHypothesis 保存代理说明，evidence 独立记录引文、使用面与参照读数、同组受限路径和可选叶、选区内其他组可写叶数。数据范围仅为这次实际可见的叶件。objectPresence=unverified 表示光材读数无法确认承载叶上的目标物。settings 和 rgbHash 绑定本次原帧。该结果不进入试建、比较或首层待验稿，不宣称用户要求已满足。

**最小接线**。在现有 design_review.floor 调用 before_floor 前标记事件起点。若未返回待验稿，只取本次同任务、同 owner、同源摘要、同绑定资产且 outcome=no_trial 的明确 `referral.status=requested`。由上级核对目标和来源后，将问题交给 content、layout 或 owner。若已有同承载叶的 supportQuestion，附加问题并保留原始未决项，避免重复派单。只传原话、实际测量与待核问题，禁止把 agentHypothesis 升格为已证实实物。没有明确请求时不自动转交。本线只产生结构化请求，未更改共享调度、授权和验收。

## r014 · 使用面与逐叶邻面的同条件比较

沿用 LightingTrial-1、LightingRelations-1 和 LightingRecheck-1。入口为 `lighting_recheck.before_floor` 内的 `lighting_trials.review`。E 在 plan 自选可见使用面、参照与最多两个独立单叶变量。在 compare 中接收原稿和各案实测，自主保留、反提或选择待复核稿。不增加模型调用、渲染轮数或新的评分。集成只需保留原入口、完整 trials 数据和原有首层复验与撤回路径。

### 真实可写范围

- 以当前授权和原话为先。已知同材色系可选原色、浅色、深色中区别于当前项的值。合格的 opal 或 shade 叶在 opal 与 work_light 之间切换现成材质。两者同时改变反射、粗糙度等项，无法单独归因于发光强度。所有选项必须来自本次实物测量给出的 choices。
- 每案都从原稿只写一处 `geometry.architecture.overrides[path].color`，重建、检查全部叶的几何法线并重绑。WIR-C2 通过实例的材质槽和源材质持久化，平台文件是派生物。未改共享材质表。没有新增灯具、移动光源、任意调功率、光束、曝光或全局增亮的操作。若未来需要只调发光，最小独立扩展是让 WIR 合法描述单叶发光值变体，保持其余材质参数不动，同时让重建、预览和导出消费同一变体。本次没有引入该能力。

### E 的观测字段

- `trials[案号].relations["@focus"]` 仍计整叶可见内部。新增可选 `@upper`，只计该叶最高处水平三角形的可见内部。按建筑局部 ENU 米取实际最高高程 zM，仅从其上方观察。其余几何连同该叶侧面参与遮挡，投影去边后再与原整叶掩码相交。三角形严格同高，不推断倾斜工作面或其他部位的用途。没有平顶或机位过低则省略，少于 12 px 不给亮度结论。
- 新增 `trials[案号].neighbors`。按实际叶路径列出使用面同组其余达到可见样本下限的叶件。记录 px、y50、darkPx、brightPx 和 focusGap。y50 是显示亮度中位数，focusGap 是整叶使用面中位值减邻件中位值，正负保留。亮度取值 0 至 255，暗部不高于 24，亮部不低于 231。同组不推定接触，观察不扩权。
- 所有比较共享 E 的原始机位和诊断设置。只在原稿计算一次额外遮挡投影，严格重建确认几何不变后共用。E 应同时权衡目标面、整叶、单个邻件、原参照和全图，尤其检查只亮桌沿、灯体刺眼或局部对比损失。固定镜头的读数不能证明入口可见、目标物存在、功能验收或真实照度。
