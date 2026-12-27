# 紧凑样件的可编辑桥接

版本 Bridge-1，r005。调用入口沿用 SampleTools-1。长度为米，面积为平方米。建筑坐标为 ENU，装配局部坐标为 X 向右、Y 远离使用者、Z 向上。WIR-C2 及其资产为源，平台导出为派生结果。

## 适用范围

E 选择两根平行方杆，用一根横梁连接两杆外端，在父件与梁之间留下矩形孔。可用于六个贴面和任一面内轴。每一行仍对应一件，初稿仍为 3 至 5 件。内部桥接至少用掉父件和三根杆梁。外部支承的三件式扩展见末节。系统不按题材选择构件、尺寸、视角或朝向。

## 输入与展开

`content_trials.assemble` 和 `sample_review.design` 沿用 `sample_tools.DESIGN` 和 `expand(mounts)`。原 9 项方体、8 项正圆柱和返回值 `(rows, radial)` 不变。桥接行可选，格式为 `[名称, 第一杆号, "bridge", 第二杆号, 梁厚, 材料]`，编号从 1 开始。示例为四件局部装配。

```json
{
  "mounts": [
    ["基体", 0, "top", 0, 0, 0.10, 0.12, 0.17, "jade"],
    ["下杆", 1, "front", 0, -0.8, 0.04, 0.14, 0.024, "brass"],
    ["上杆", 1, "front", 0, 0.8, 0.04, 0.14, 0.024, "brass"],
    ["横梁", 2, "bridge", 3, 0.024, "brass"]
  ],
  "reason": "在基体前面留出沿 X 贯通的空隙"
}
```

两根杆必须是先前声明的等尺寸长方体，贴在同一长方体的同一面，两个面内尺寸均不超过父面。两杆只在 u 或 v 之一上分开。top/bottom 对应 XY，front/back 对应 XZ，left/right 对应 YZ。靠位在 [-1,1]，该轴中心偏移为靠位乘以父面与杆尺寸之差的一半。根件的父面取自 limitM。

梁沿两杆分隔轴伸展，第一杆是其挂接父件，梁末端接触第二杆。梁与杆的外端齐平，沿另一面内轴与杆等宽。净跨取两杆中心距减去分隔轴上的杆宽，中心距按装配分辨率下取整至微米。孔深取杆外伸量减梁厚。梁厚、净跨、孔深均至少 0.012 m。示例中中心距 0.1168 m，梁展开为 `["横梁",2,"top",0,-1,0.04,0.024,0.0928,"brass"]`，孔深 0.116 m。

## 验证与失败

1. `geometry_bridge.connect` 仅编译指定行。编号、形态、靠位、尺寸或孔隙不符抛出 `Invalid`，不替 E 改面或缩放。`sample_tools.limits` 对桥接行只报告第 5 项尺寸。
2. `preflight` 在根件局部坐标内检查横梁与两杆的接触、外端齐平和孔内占用。调用方仍须用真实 limitM 执行 `assembly_draft.inspect`，再经 `portable.package`、实建和网格验证。包围盒检测保守，可能拒绝曲面附近的空区。
3. `geometry_bridge.measure(cells, 4, 2, 3, "front", "top")` 可复测示例。cells 为局部中心 XYZ 和宽深高，后三个编号依次指定梁及两杆，最后两项为杆和梁的实际贴面。返回版本、单位、件号、净跨 spanM、孔深 depthM、局部孔边界 voidBoundsM 和两端包围面接触面积 contactBoundsM2。装配接触容差 0.000003 m。面积未扣倒角。网格复核应使用未过度舍入的坐标，专项测试另从实际三角面检查倒角后两端的共同平面区域。
4. 编译后各件使用普通 Assembly-2 行和 Portable-1 路径。WIR、转向和副本均无需新字段。保留原始 mounts 时，重新展开可联动重算横梁。WIR 保存展开后的实体和单父挂接，第二端接触不作为持久约束。对展开行另改形状、轮廓或位置后，须另行复测两端和孔隙，不能沿用原结论。通孔只说明局部几何，不能保证观察方向、无遮挡、承载强度或用途识别。

## 交接

无需改公共入口。集成可在 `proposal` 的原始 mounts 中检查第 3 项为 `bridge` 的行，再核对实建稿和最终保留稿。可选接线为在保有原始 mounts 的物件试建阶段，将梁及两杆的件号连同局部实测值送入 `measure`，向 E 返回两端和孔隙数据。实际调用、观察、返工及最终采纳应分别记录。专项测试见 `tests/test_mas_geometry_bridge.py`。

## r007 · 支承面与样件坐标

SupportFrame-1 仅测量已选空区及其主样件。输入为建筑实建结果的构造与网格、D 选中的完整支承面叶路径、E 从 `portable.rects` 选中的字符串编号。不接受组名、邻桌、空区排序代选或 `existing`。建筑坐标使用楼内 ENU，长度为米，未施加 WIR 场景对象的上级变换。

```python
from wb import geometry_support

selected = geometry_support.select(base, point, pick["site"])
# 实建后仅使用这一稿的原始装配行。复用旧样件时允许没有行。
frame = geometry_support.feedback(built, selected, reply.get("mounts"))
```

| 字段 | 约定 |
|---|---|
| support、front、siteId | 完整支承面路径、使用者所在的正面、E 所选空区编号。侧看不会改变装配坐标轴。 |
| supportOriginM、siteOriginM、sampleOriginM | 依次为支承面顶面中心、选区底面中心、样件包围盒底面中心，均为建筑 ENU 米。 |
| siteInSupportM、sampleInSiteM | 空区原点相对支承面原点、样件原点相对空区原点的局部位移。X 向使用者右方，Y 远离使用者，Z 向上。 |
| supportBoxM、priorTouch | 支承实体的建筑包围盒及添加样件前实测直接接触的叶路径。 |
| limitM、siteBoundsM | 所选空区的局部宽深高，以及以该区底面中心为原点的最小、最大 XYZ。 |
| parts | 逐件路径、实测样件 localM、空区 siteBoundsM、贴面 face、原始操作 operation、挂接编号 attachedTo、是否直接接触支承面 touchesSupport。 |
| sourceAssetHash、contextHash、assetHash、mountsHash | 选区源资产、原场景与支承绑定、实建资产、本稿原始行的摘要。原始行缺失时 mountsHash 为空。 |

例如朝北支承面中心为 [2.51,1.035,1]，所选空区中心为 [1.735,1.035,1]。使用者面向南，空区在其右侧 0.775 m。若样件原点为 [1.70896,1.1215,1]，则 sampleInSiteM 为 [0.02604,−0.0865,0]。把它加到 localM 前三项才得到选区内中心。反向换算由 `assembly_faces.local_point` 完成。Portable-1 的 offsetM 沿建筑东、北，`portable.origin` 与 `portable.anchor` 互逆。

### 反查与能力限制

1. 选区用原有水平面检查和空区计算。再次测量时只扣除当前主样件的完整有序路径，从网格重测可用范围与接触。核对原建筑尺寸、承载组节点、全部旧叶路径及单元数据、正面和精确空区。若原场景其他单元改变也须重新选区。原资产摘要保留作来源，新增样件或保存组件索引会改变成品资产摘要。没有独立实例身份时，无法区分路径、元数据和几何全部相同的替换。
2. 沿用 `portable.measure` 的贴装、越界及穿插检查，拒绝缺件、错序、异组路径和错配朝向。已存 WIR 组件索引还需与支承面和各样件的实际网格区间一致。反查实测边界与空区内原行边界的逐轴容差为 0.00003 m。接触为静态包围面事实，不能推出承载强度。
3. 有原始行时按本稿重新展开，核对轮廓、父件、贴面、材质及每件边界。单端悬挑只列其挂接父件。只有显式桥接通过双端和孔隙复测后才列两个杆号。Portable-1 没有原始行时 operation 为 null，bridges 为空，只报告 WIR 挂接关系。重开时从同稿事件取得 selected 和 mounts，不能用其他方案代替。任一绑定或几何不符均抛出 Invalid，调用方应保留有效稿并交 E 重选或修订。

### 请求集成接线

以 5637f13 为基线。集成在 `content_trials.rehearse` 校验 E 的非 existing 选区后调用 select，把 selected 放入该稿的 scope 及日志，使 E 看到可用范围。把同一选区传给 `materialize`，在实建测量后、匿名观察前调用 feedback，将结果另存到 proof.supportFrame。沿用已实测的 frame.bridges，无需重复 measure_bridges。保留原 proof.parts 供匿名观察绑定。`describe` 向 E、D、F 转交 supportFrame，`content_revision.review` 从 frame.parts 逐件读取 face 和 operation，避免把 bridge 作为贴面。不要向匿名 Q 传递原始行或路径。集成负责核对真题选区、候选差异、修订原稿和最终保留稿。未接入前仅有分支实测，不计真实代理采用。

## r007 增量 · 零号支承与 Portable-2

零号是已选外部水平面上的空区，供同一样件的两根方杆落脚。E 自选该空区、两杆的靠位和尺寸、梁的两端与厚度。两杆均写 `0, "top"`，再交同格式的显式 bridge 行。只允许两个这样的根件和一根直接连接两根件的梁。保持 3 至 5 行和逐件编辑。内部正编号父件仍可选六面。单端悬挑不会补梁，两个独立支点也不会自动造底座。

局部 XY 以选区底面中心为原点。各根件的中心为 `[u*(limitX-w)/2, v*(limitY-d)/2, h/2]` 米，按 `assembly_faces.resolve` 分别舍入至微米。两杆等尺寸，只在一个面内轴上分开。用两个实际中心的距离减该轴杆宽求梁长，孔高为杆高减梁厚。梁长、梁厚、孔高均至少 0.012 米。不得用支承实体的整面宽深、居中后的样件尺寸或建筑偏移替换空区 limitM。

### 接线与重开

以 c548a7d 的 content 入口为参照。只对已接通以下调用的入口向 E 在设计和修订说明中追加 `sample_tools.EXTERNAL`。

1. `content_trials.assemble` 的新稿用 `rows, radial = sample_tools.expand(reply["mounts"], limit=site["limitM"])`。通过展开后用 `binding = geometry_bridge.external(reply["mounts"])` 取出显式声明。继续以原选区 inspect、去重、转向和居中。复用时取 `binding = model.get("supportBridge")`，沿用已存实体尺寸。
2. 打包用 `portable.package(parts, paths, placements, radial, support_bridge=binding)`。仅外部桥接写 Portable-2 和 `supportBridge=[梁号, 第一杆号, 第二杆号]`。其余保持 Portable-1，无新增字段。WIR-C2 外层版本不变。
3. `content_trials.single` 从调用处接收本稿 `site["limitM"]`，旧稿和改稿的两次 expand 均传 `limit=limit`。`content_mounts.inspect` 也传已有的 limit。修改靠位后应重算梁，回到原检查、试建和复测。未接线的单根入口仍拒绝双根。若另接 `sample_review.design` 或 `cross_review.reshape`，须同步更新唯一底件检查与打包引用。
4. `portable.build` 和 `measure` 复查引用、两根件的实际贴面、两端接触、齐平和通孔。外部邻件进入孔内也会拒绝。重开只从 WIR 保存的双端引用恢复该梁的 operation 与 attachedTo。原稿缺失时仍需同一 selected 才可做选区反查，不能恢复其他操作或原始靠位。`portable.clusters` 对已有双根主样件按原装配整体提供给 E 选用，不从相触的散件推测桥接。`copies` 保留引用。
5. 通用验证基于几何包围面。正面积接触不代表力学安全，也不保证视觉识别。专项用例见 `tests/test_mas_geometry_external.py`。正式代理调用、不同方案、修订和取舍由集成复核。

## r008 · Portable-2 副本来源与局部修改

沿用 WIR-C2、Portable-2、Bridge-1，无新配方字段。长度为米，面积为平方米。建筑 ENU，实例局部 X 向使用者右方、Y 远离使用者、Z 向上。主件和各副本各自按承载物正面旋转。

1. 代理决定复用哪个主样件及目标层位。调用方将主样件、层位订单和实测正面传给 `portable.copies(model, stock, frames)`。先检查完整的来源列表和明确的双端引用，再复制装配数据和计算各自位置。保留原有对订单版本的更新。副本和主件不共享可变装配列表。
2. `handoff.construct` 和 WIR 的 `components.restore` 经过 `portable.verify`。层位订单只引用第一件，不能证明第二支杆和梁的来源。每组 Portable-2 层架副本须唯一匹配同一场景中非层架的主装配，逐项核对有序 sourcePaths、parts、sizeM、roundParts 和 supportBridge，另验每个实例的方向、落脚、接触、通孔和穿插。删除主件、错序、同名异组或中途换件均拒绝。旧版单根装配继续使用原检查。
3. 只改一个实例时，调用 `component_edit.apply(recipe, leaf, change)`，leaf 使用 `portable.addresses(kit)` 返回的完整实例子件路径。例如修改某份副本横梁的倒角传 `{"bevelM":0.004}`，保留原始装配及其他实例。候选须重新构造、实建、保存和重开。拒绝悬空或断开的变换。交接的 `portable.verify_pair` 仍检查原材质、轮廓和位置。单独改色不保证继续满足同材质交接要求。
4. `tests/test_mas_geometry_copies.py` 在异向支承上实建原件与两份副本。重开后按组件区间取实际三角面，对本例的平整矩形贴面取交集，比较全部组件的顶点、绕向、法线和重复面。mesh.json 同时记录原始顶点序列摘要和忽略面顺序、三角形循环起点的有向面摘要。此验证只覆盖静态几何及指定修改，不评估强度、用途或真实代理决策。

### r007 集成来源兼容性判读

适用于 3bf679e 与包含修复 8eb3bbb 的 8ce1f41。使用同一 WIR-C2 的架构配方与保存资产。重开用 `components.restore`，依据 `portable.addresses` 逐实例取路径。对未改的第二副本单独做 `measure`（传实际颜色）和 `silhouettes`，再对整批做 `verify_pair`。单件局改写入 overrides，不能改写副本的来源编号或共享配方。

| 检查输入与操作 | 3bf679e | 8ce1f41 |
|---|---|---|
| Portable-1 无 supportBridge，第一副本第 4 件改色，重开后追溯第二副本 | 通过，5 件对应主件 | 相同 |
| 上述改色后要求整组与原材质一致 | 拒绝，副本材质与来源不同 | 相同，保留可编辑稿 |
| Portable-2 第一副本第 3 件倒角改为 0.004 米，重开、整组交接、再次取回主件 | 通过，第二副本 3 件对应主件，主件完整返回一次 | 相同 |
| 在上行已局改配方中只把 sourcePaths[1] 换成第二副本自身的 module2，保持订单、第一件和双端编号不变 | 错误放行 | 拒绝，缺少完整主样件 |
| 删除主件、中间路径缺失、换成其他叶、错序或改副本共享材质 | 错误放行 | 拒绝，见已有专项 test_reopen_rejects_broken_source |
| 删除 supportBridge 或悬空 | 拒绝 | 拒绝，见已有专项 |

前四行由保存稿对照复核。末两行引用修复前反例和已交专项，未重新实建。Portable-1 不要求补录双端，Portable-2 不能丢弃原有声明。上述接口行为不证明生成入口已传递选区或代理实际选择桥接。

## r008 增量 · existing 观察后重新选区预览

适用 SupportFrame-1、Assembly-2、Portable-1/2。长度为米，建筑 ENU，选区局部 X 向使用者右方、Y 远离使用者、Z 向上。WIR 和实建网格为来源。预览是装配几何计算，不证明可辨认、可达或已经实建。

### 最小接线

`existing` 仅供观察，保留原稿和观察证据。若 E 依据观察明确请求试建，由 content 在进入试建前接收 E 自选的空区编号字符串。沿用 `portable.rects` 及其已有编号，不能默认第一个、继承观察位中心或将 available 改为 true。无有效编号则保留原状、请 E 更正或上交。以 597d3ba 为参照，接线点在 `content_trials.attempt` 的 diagnosis 之后和 trial 可用性检查之前。重设 brief.limitM 等依赖选区的值，观察机位与新选区分别记录。

以下为接线方已有参数的用法。base 为同一稿的构造与资产，point 为已核准的完整支承叶路径，proof 与 sites 来自基线测量和已展示的候选表，site_id 和 mounts 均由 E 提交。

```python
require(proof["support"] == point and proof["assetHash"] == base[1].id, "请重新观察")
require(proof["cellsHash"] == digest(canonical(base[0].cells)), "构造已变")
frame = geometry_support.select(base, point, site_id)
site = sites.get(site_id)
require(site and site.get("available", True) is True, "请重新选区")
limit = frame["limitM"]
require(site["centerM"] == frame["siteOriginM"] and site["limitM"] == limit, "选区已变")
located = dict(site, wall=portable.WALL[frame["front"]])
rows, radial = sample_tools.expand(mounts, limit=limit)
parts, view = assembly_layout.preview(rows, limit, assembly.MATERIALS, located)
```

1. 如果只需局部边界和父件链，沿用 `assembly_draft.inspect(rows, located, assembly.MATERIALS)` 即可。需要楼内边界时读取 preview 的 boxesM。两者都要用原始空区宽深高。携带 wall 和三维 centerM 时，楼内 Z 使用空区底面高程，旧二维场地沿用 0.16 米。wall 由支承正面换算，不用观察方向。完整 site 有 available=false 时拒绝。只传 limitM 会丢失此标志，调用方仍须先核实选择。
2. `portable.rects` 必须核对全部实际叶包围盒，在台面以上 0.37 米的范围内排除邻物和悬在上方的物件，水平边缘与邻物留 0.012 米。直接接触列表与上层观察清单均不能替代全场边界。候选可以重叠，只代表各自可选。空区编号仅在本稿有效。上方遮挡变化时即使 touch 不变或编号仍存在，也要重新给 E 展示候选。
3. parent=0 绑定本次所选支承面，正编号只能引用同稿先声明的装配件。原有叶路径、观察编号与空区编号都不能冒充父件。外部桥接保留 `geometry_bridge.external(mounts)` 的双端编号，展开后单条 parent 链仅能表示第一端。整组复用沿用已验证的 sources，不能用任一旧件充当新根。
4. 预览的 outside、overlapsM 和 inspect 的 valid 用于反馈。正式组装仍交 `content_trials.assemble` 复核本稿，传换区后的 site、frame.front、point 与 frame.supportBoxM，保留对备选来源和重复几何的既有检查。实建后用同一 frame 和原行 `geometry_support.feedback` 反查。不得把预览记成已建或已采纳。

## r009 · 重开后的贴面精度与干涉边界

沿用 Assembly-2、Portable-1/2、SupportFrame-1、WIR-C2。建筑 ENU、局部 XYZ 和场景 ENU 均为米。二维 centerM 描述旧式首层 XY 场地，装配在 0.16 米地面上。三维 centerM 描述空区底面中心 XYZ，正式试建经 portable 的支承叶锚点，不能把三维空区当成旧二维房间装配。建筑边界在父级变换之前。重开后应用 scene.world 返回的完整变换矩阵测世界坐标，转回局部需先还原建筑坐标，再按支承正面和选区原点逆变换。

1. Preview 使用传入的限界和原始靠位，报告越界与件间穿插。它不读取场景。先用当前完整叶集合复核空区，上方非接触物也可能堵住空间。实际构造与重开按来源叶、双端编号、所有实例、悬空和干涉再核对。旧 WIR 没有保存原空区证据时，不能仅由配方证明原选区有效。保留对应的 selected 供 feedback 反查。
2. 原空区编号沿用全场勘测精度。将 `geometry_support.feedback(built, selected, mounts)` 的实测结果给 E 时，支承和样件的接触边界从原网格组件重新读取。传入已舍入的包围盒只能复核该精度下的几何。不得把原稿标称尺寸写回实测值。
3. `portable.measure` 保持原有返回结构，局部中心和尺寸保留至小数点后七位，以表达微米边界中点。梁两端接触容差仍为 0.000003 米。只在最终展示时简化精度。两端与孔隙使用同一稿的 frame.bridges，不能再用展示值反算接触。
4. 已有接口无需增加参数。若 content 只取 access.geometry 的五位小数边界，净跨仍可能与实际顶点相差数微米。交接时保留原资产及相应选区，不移动零件来抵消舍入误差。检查范围为轴对齐样件的静态几何。旋转后的世界边界以实际顶点为准。

## r010 · 按原字段报告尺寸冲突

沿用 SampleTools-1、Assembly-2 与 ContentProposal-1。装配局部 XYZ 为使用者右方、远离使用者、向上，单位为米。件号和原行字段号从 1 起，均以 E 当前提交的 mounts 为准。每个越界原字段只列一次。直径约束两轴，仍是一个输入。

| 形体 | 原字段号 | 对接 content 的 parameter | 实际受限轴 |
|---|---|---|---|
| block | 6、7、8 | widthM、depthM、heightM | X、Y、Z，换面不交换 |
| cylinder | 6 | diameterM | 顶底面 XY、前后面 XZ、左右面 YZ |
| cylinder | 7 | lengthM | 顶底面 Z、前后面 Y、左右面 X |
| bridge | 5 | thicknessM | 两杆所贴父面的法向，外部零号支承为 Z。不是梁长，也不是第二杆引用。 |

`sample_tools.limits(mounts)` 沿用原有 part、field、value、rangeM，增加 version、profile、parameter、axes、units 和 cause。允许范围为 [0.012, 1.95] 米，含两端。belowMinimum、aboveMaximum 和 invalid 分别表示过小、过大、不是有效有限数值。invalid 的 value 为 null，原始输入仍归原稿。不能从贴面或桥接引用确定轴时 axes 为空，仍须通过原挂接检查。

### 接线与修改

1. 带选区的 `sample_tools.expand(mounts, limit=site["limitM"])` 在展开前检查同批原尺寸，失败抛出 `sample_tools.DimensionError`，继承 Invalid。其 violations 保存完整逐项回执。简述按 ContentTrial 的 240 字符预算生成，较长时按错因汇集件号、字段名和轴，原值仍在 inputs。输入行结构损坏时先修复行格式。成功仍只返回 (rows, radial)。
2. 2dbad0c 的 `content_trials.assemble` 已传 limit，`attempt` 现有 error 与 priorAttempts 可传达简述。若要记录结构化数组，集成可在捕获 Invalid 时仅对 DimensionError 附加 `receipt["violations"] = exc.violations`，不占用装配或穿插检查的 failedParts。原样重交继续按 duplicateOf 追溯。
3. content 单字段修改按 `change.part = issue["part"]`、`change.field = issue["parameter"]` 绑定原稿，value 由 E 明确选择。原来的 field 是数字序号，供旧 setM 接口使用。每次重验完整稿。跨行关联时由 E 决定是否按既有协议另交完整 mounts 或停止。程序不填数、不换形体，不增加重试。
4. 旧交接仍可先 `expand(mounts)` 解析，再用 limits 与 resize 一次处理全部越界维度。保留原四字段回执兼容性。无尺寸冲突、旧值不符、轴映射已变或修改后仍越界均拒绝。可用空间、派生梁长、通孔、穿插、圆柱端盖同轴性与真实可辨认性仍须分别复核。任何尺寸回执均不代表已建造。

## r011 · AssemblyContact-1 与实建触点

### 预检回执

仅解释一稿，不写回配方、WIR 或验收结果。复用 sample_tools.expand 的 radial 和 assembly_draft.inspect 的 state、parts。三者须来自同一次提案，勿把打包后已重新定心的 parts 代入。选区底面中心为原点，XYZ 依次向右、向后、向上，长度为米。编号从 1 起，父件 0 为所选外部支承。

在 984ded8 的 content_trials.assemble 中，展开成功且 inspect 返回后，按以下方式接入。只需冲突回执时，可将赋值放在写 failedParts 的分支。若还要覆盖包围盒合法但端盖偏心的情况，使用下列条件。

```python
from . import geometry_contacts

if receipt is not None:
    contacts = geometry_contacts.diagnose(state, parts, radial)
    if not state["valid"] or any("capError" in p for p in contacts["parts"]):
        receipt["contacts"] = contacts
```

保留现有 failedParts、outside、overlapsM、端盖校验和错误处理。原始尺寸失败不能产生挂点。content_proposals.failed 保留回执，attempt 的 priorAttempts 可携带到下次询问。重复稿沿 duplicateOf 查原回执。E 自选改尺寸、重挂、改构造或停止，工具不选操作、不推位置、不增加轮次。

| 字段 | 解释 |
|---|---|
| pairs | 默认只列 preview 已判冲突的全部件对。若要核对已分离的指定件对，可传 compare=[[2,3]]，只接受一对内编号严格递增的实有件。 |
| deltaM、boxGapM、boxConflict | 后件中心减前件中心。每轴间距为中心差的绝对值减两半尺寸之和，负值为该轴分离所缺距离，包容情形不能当成相交区域宽度。零中心差无正负方向。boxConflict 只读原 overlapsM 的判定，不以回执舍入值重新裁定。 |
| idealCylinders | 仅两平行圆柱提供。axis 是公共轴，axialGapM 为该轴间距，circleGapM 为面内中心距减两半径之和。两者均负表示理想实心圆柱相交。任一为正即分离。零边界需结合另一个间距判断。斜向分离仍可能违反包围盒约束。实际网格有分段和倒角，不能据此认定实际网格相交或放行。 |
| parts | parent、face、normal 和 axesUV 指明支承、法向和两个可调轴。mountCenterM 仅为预览贴面中心。圆柱父件额外给出 capFace、capAxes 和沿父面两轴的 capOffsetM。沿每轴偏差上限 capToleranceM 为 0.000002 米，且面须同向。capError 与 portable.validate_profiles 共用单件检查。 |

### 实建与重开

仅在 E 已选择且仍持有原 site_id 的主样件上，用 geometry_support.select(base, point, site_id) 绑定原场地。试建后在 content_trials.attempt 的 build 中调用 geometry_support.feedback(trial["built"], selection, reply.get("mounts"))。将返回的 parts 按 id 和 path 核对到 trial["proof"] 的同序 parts 和 paths，传递 meshContacts。content_proposals.built 的 measured 白名单须包含该字段，并标明建筑 ENU 米制。重开时复用原 selection。复用稿没有 mounts 时按已有 WIR 引用复验，不猜第二端。未保留选区编号时不能按近邻补选。

SupportFrame-1 的 parts[].meshContacts 每项含 parent 和 pointBuildingM。零号为真实台面，显式桥接按两端引用分别核对。先从绑定网格取贴面中心，再验证两个相向极面在 0.000003 米容差内贴合，且双方各有非退化共面三角形覆盖该点。点坐标为建筑 ENU 米制，未应用 WIR 场景父变换。null 仅表示此中心未得到双方网格证实，不能推断整面悬空。单点不能证明承载面积、稳定性或无其他穿插。此字段不改变原门槛。

该接线在几何板块仅作离线验证。984ded8 的生产 content 尚未调用新增回执及 SupportFrame-1，真实代理是否依据反馈改案待集成核验。
