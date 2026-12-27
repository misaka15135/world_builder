# 外部资产库进度

## A01 · 2026-12-26 18:03 +08 · 开发中，待接线

基线 018c707，分支 mas/assetlib，本地工作树 C:/Users/misak/.codex/worktrees/3ec6/world_builder。AssetSource-1 从主项目 .lab/assetlib/collection-v1/items/*/record.json 只读导入。独立索引 AssetCatalog-1 在本树 .lab/assetlib/project/library/assetlib-v1，米、右手 ENU，原 glTF 2.0 为米、右手 Y 向上。导入时校验声明与文件字节，许可真实性仍依赖来源维护者。

```python
from wb.project import Project
from wb.assetlib_catalog import Catalog
catalog = Catalog(Project(".lab/assetlib/project"))
hits = catalog.search("木质 凳子")["hits"]
facts = catalog.inspect([row["ref"] for row in hits])
```

实物先导入两只花瓶后重开，继而完成 12/12 件。重开检索 lighting 3、seating 3、kitchenware 4、木质 凳子和 wooden stool 各 2。首轮严格禁扩展拦下工业管道灯、复古油灯，补三类有界材质扩展校验后通过。证据本树 .lab/assetlib/import.py、first-two.json、imports.json。主项目虚拟环境缺 Pillow，实测仅在取证进程附加本机已装的 Pillow 12.0.0。检索无需 Pillow，导入纹理和详细复验需要。未改用户配置或共用入口，未运行真实模型或全量回归。

### 独立调用 · AssetTools-1

```python
from wb.assetlib_tools import run_asset_task
from wb.project import Project
from wb.tasks import Scheduler
project = Project(project_path)
run = Scheduler(ready_model, project.base)
result = run_asset_task(project, run, original_text)
evidence = run.report()
```

ready_model 使用已检测的现有 ModelClient。每题独立 Scheduler，终端只传原话并留存 report。仅授权集成端串行实跑。E 按菜单自主选择 search、inspect、decide、reuse、revise、observe、submit、stop。仅经 Q 与 F 独立审核的当次实物返回 accepted=True。R 是直接复用，A 是实例编辑，G 纯生成不在本入口内。当前为独立单件任务，无场景接线。拒收、停止、预算耗尽不交付。副本使用 wb.assetlib_copy.export_copy(catalog, instance, version, new_path)。实物两花瓶各两独立实例，单件增高 15% 并改粗糙度，重开父版本及兄弟实例不变，证据 .lab/assetlib/reuse.json。


### 视觉接口可用 · 18:08 +08

wb.assetlib_preview.render(model, view="iso", size=384) 返回 PNG 字节。已实测花瓶、茶具、工业管道灯三件，输出 .lab/assetlib/{ceramic_vase_01,tea_set_01,industrial_pipe_lamp}.png。按真实三角面做正交深度测试、UV0 取样和基础色近似着色。透明、自发光、法线贴图、金属粗糙度和环境反射仅在原件与分离副本保存，预览不还原。Q 使用当前版本重读后渲染，图片受现有权限控制。

### 18:10 +08 · 已修复 pilot-01 的 decide 退回，可独立复验

主项目 pilot-01/1 的 03、07、10、14 已提供逐项 reasons，旧接口又要求 reason，14 步耗尽，正式结果 0/1。现在 decide 只需 selected 和完整 reasons。额外 reason 若与选中项理由不一致、缺项、空项或候选越界均拒绝。保留工具原单和每项理由。last.previous、last.error 标出上一次实参与字段错误，允许 E 按原单修正或 stop，measurements 保留已查看各项量测。本树 tests/test_mas_assetlib_tools.py 7/7 离线测试通过。首轮模拟视觉链路 simulation.json、q.png 仅作接口证据，不计正式模型通过。

### A01 验证 · 18:13 +08 · 单件待集成，场景待接线

本树 12 件合计 65 个载荷文件，其中 43 张贴图，展开 27 个图元、103827 个顶点、162260 个三角面，零面积 0。索引保留 12 份 record 原件，77 个内容对象，共 71982747 字节。两件实物分别完成父版本、兄弟实例、编辑稿、重开及分离副本校验。模拟链路只用 Scheduler 与模拟响应。首轮正式故障已用 pilot-01/1 前三笔原单离线回放，见 .lab/assetlib/pilot-replay.json，已正确记录选中 c2 和拒绝 c1。

专项命令 `python -m pytest -q tests/test_mas_assetlib_catalog.py tests/test_mas_assetlib_tools.py`，主虚拟环境 38 通过、1 跳过，临时启用本机 Pillow 12.0.0 后 39 通过。`python -m ruff check wb/assetlib_*.py tests/test_mas_assetlib_*.py` 通过。负例含越界 URI、坏摘要、重复键、非法许可与单位、坏面与纹理、越界节点、陈旧修订、无权选项和 Q/F 分别否决。未运行全量回归。

#### 集成端真实单件回放 AssetEval-1

证据在主项目 .lab/assetlib/pilot-01 和 pilot-02，只读。deepseek-flash，每题 E 上限 14 轮。两次 input.json 含原话和各自当时的文件摘要，均为本地提交前工作快照，与后续格式化版本分列。输入分别要求比较并选较矮陶瓷花瓶等比改至高 0.25 m，以及比较并直接复用原高 0.40 至 0.45 m 的木凳。每轮 /1、/2 下 call-*.json、report.json、result.json 可核对实参和回执。SHA-256 如下。

| 文件 | pilot-01 | pilot-02 |
|---|---|---|
| input.json | 010365d7bdde68ccac57f27b3e966eefd2356f5023f352b0233f6e0c8402f4e4 | 23ee78444657ca420858e862ae7fbc6a1b4ac27b9afcd9597bcafc09262ddea1 |
| assetlib_catalog.py | e8ad6d03d792026a48d2c6c92c234b378e7f002652c7ebe82160fb401098ae14 | 同左 |
| assetlib_copy.py | 6d64a6afef113ad0e22b42a9663bfd2135ca81682195c95db649c3ddabb98c79 | 同左 |
| assetlib_gltf.py | f25626133017cc7bf83a001fb07497e0a4427d7c3d65de05c715221efabad88c | 481daee6920afb4ec690d2cd80674e9c4e68907d6f3be999549e14c13b22ffde |
| assetlib_preview.py | b6a28b2285fd82ce2684aa0758b458fbb58383917b9e6defdb16b35e0bbfa857 | 同左 |
| assetlib_source.py | 64d7497824ef128060399ca36ce5212cc1ce49c0a6999a9dace6be8dbd9410ff | 0f2e0c7b6028809ff739da57fcea3c93bb19b028f466605c077df816ee0614cd |
| assetlib_tools.py | ef6c294b9b02f2aa5e4069123c733fbcb61f8dc3945061c7955e96f9978289cc | 52f1f6081a4b9f2e49536733c311702d438fd3fea6640132471d0d64dab1143b |

- pilot-01 两项均在 decide 多余 reason 字段门槛失败。各 14 次 E，Q/F 0 次，采纳 0/2。
- pilot-02 两项各 7 次 E、1 次 Q、1 次 F，均获模型通过。每项都有 view-8-0.png、proof.json 和 export/。核对两份 proof 的重开、原件、纹理标记，并逐字节比对 R 全部 5 个文件、A 的 bin 与 3 张纹理和来源清单 SHA-256。
- A 花瓶从 0.309184808 m 改到 0.25 m，E 按 search、inspect、decide、reuse、revise、observe、submit 执行。三轴倍率 0.80868309、0.80867575、0.80857789，最大相对偏差约 0.013%，严格等比未通过。R 木凳原高 0.437352666 m 不变。第 4 步错写 reuse 嵌套对象，第 5 步自行纠正。E 曾据单一 metallicFactor 错判另一候选材质，选前缺少图像复查。G 0 题，不计场景分母。
- 下轮处理主动锁比例、重测误差与 E 自选视角请求 Q 观察。正式 WIR 及依赖变更请求见 spec/design/mas-assetlib.md。

## A02 · 2026-12-26 18:18 +08 · 专项验证通过，待集成复测

A01 本地提交 23bdd4d62510377a80b0f293d57949916b17f2df。A02 从该版本增补 AssetTools-1.1，兼容原库，不改调度器和 WIR。米、弧度、右手 ENU。复验只用本树副本及模拟，未重新调用模型。

| 集成实跑 | R 直接复用 | A 实例改造 | Q/F | 实测结论 |
|---|---|---|---|---|
| pilot-01 第二项 / 第一项 | 未产出 | 未产出 | 未触发 | 两题各 14 步，决定字段退回，0/2 |
| pilot-02 第二项 | 木凳 1 件 | 不适用 | 均通过 | 5 文件一致，原高与重开高均为 0.437352666 m。另一候选的材质解释有误 |
| pilot-02 第一项 | 不适用 | 花瓶 1 件 | 均通过 | 高度 0.25 m 达标。倍率相对差 0.000130105756，严格等比不通过 |

A02 增加可选 uniform 单轴等比目标、提交前重解析、重开复测、E 主动选机位的 look 及 Q 匿名预观察，保留自由 size_m。新增 PBR 原始通道与乘后分位数。用本树 .lab/assetlib/second.py 在新实例对照同一原件，结果见 second.json，旧实跑数据未改。目标高 0.25 m 时实测误差 0 m，倍率相对差 2.22e-16。重开父版本与分离副本校验通过。此为人工调用，不把 pilot-02 的严格比例结果改记通过。

- .lab/assetlib/reopened-12.json 为全部 12 件重开实测，16 个有金属粗糙度贴图的材质槽。seat-0.png、seat-1.png、seat-2.png 为折叠木凳、金属凳、木凳的真实网格斜视预览。前两件的 metallicFactor 都为 1，512 个重心取样的有效金属度中位数分别为 0.00784 与 0.89412。第三件因子为 0，有效中位数为 0。外观和样本只能作为证据，不能自动定类或代选。
- 沿用 A01 两个测试文件，Pillow 环境 46/46 通过，主虚拟环境 43 通过、3 个贴图或视觉用例跳过，Ruff 通过。覆盖三轴锁定、自由非等比报告、无效派生不推进版本、选前两机位匿名观察、选后独立复验、无匹配主动停止以及单因子误判反例。最初斜单面样例侧视退化无可见面，按真实投影拒绝，改为可见斜视与正面后通过。
- 依赖、能力边界和最小接线见 spec/design/mas-assetlib.md。下一步由集成端按空档复验新接口的真实触发、放弃和选用，按 R/A/G 分列。无整场交付结论，未扩展下载。

A02 代码与测试提交 000cdd190fda5a95934f9dc53b2d8a66e6db9531。复核范围为从 018c707 到此提交新增的本线文件。真实模型证据对应上表工作快照，新接口仍待真实模型复验。

## A03 · 2026-12-26 18:24 +08 · 开发中 · 对接约定

从 edf410f 开发，已读 8805ad8 的 creation、floor_review、scene、project、geometry、export。预期 18:33 前交付首个可调用适配与放置提交，18:43 前交工具循环与专项验证，均为北京时间预计。共享入口与 WIR 由集成处理。

- 生成端在 CreationFlow.execute 初次 SceneCheck 通过之后、value.diff 之前，对非 target 的新场景调用 `value, report = wb.assetlib_scene.enrich(flow, value, text, *, task=None, clearances=(), budget=14, catalog=None, target=None)`。示例 `value, report = enrich(self, value, text)`。返回值是 Scene 和普通数据，不提交候选。report["accepted"] 为真时对返回值重跑 SceneCheck，并向全局 F 附 report。无目录、拒用、无合适实物时保留传入 value；不自动开库。catalog 可显式传当前项目 Catalog。task 传活动 E 或由入口建独立 E。
- 低层 `wb.assetlib_scene.surfaces(value, object_id, path=None)` 返回含 site 令牌的水平支承面列表，path 为 Components-1 叶路径。坐标为世界右手 ENU 米。`trial(catalog, value, *, instance, version, site, xy_m, yaw_rad=0, clearances=(), target=None)` 返回新 Scene 与量测字典。xy_m 是世界底部投影包络中心，弧度绕世界 Z。clearances 为调用方实测的世界轴对齐保留区列表，每项 id、minM、maxM，可附活动说明。target 限外部旧实例单件改造。Invalid 拒绝过期或不适用，不改输入。
- WIR 最小请求为支持 tool="external.gltf" 的 Mesh-1 来源与 CC0 许可恢复，geometry.external 保留来源引用和实例版本。materials 的 externalPbr 保留完整贴图绑定，Scene.subset 扩展引用集合，正式预览与导出须识别这些通道。具体字段随第一提交更新。若原始网格非闭合，按薄面保留，现 SceneCheck 遇重叠可能保守拒绝，需共同复核。

### A03 接线字段已实测 · 第一份实物回执

本树 C:/Users/misak/.codex/worktrees/3ec6/world_builder/.lab/assetlib/bridge-example.json 可直接查看 object、mesh、materials、textures、report；bridge-scene.json 是 Scene.data，bridge-mesh.json 是 Mesh-1，bridge-preview.json 是当前共享 Preview-1。原件 ceramic_vase_02，11,128 个真实三角面，宿主 desk/part1，旋转父组与平移根下世界中心 XY=[14,4]，Z=1 m，yawRad=0.65，接触间隙 0 m。SceneCheck 通过。三张来源纹理均在 Scene.assets。未改共享入口前，Preview-1 只传一张基础色，不能宣称其余两张已显示。

- 对象 kind=item_external，parentId 为支承对象，geometry.type=instance，geometry.external 含 version=ExternalMesh-1、revision（含 instance、version、ref、track、overrides、parent、scale）、sourceRef、sourceId、meshId、textureIds、support、scaleCheck。support 含 host、assetRef、path、zM、xyM、yawRad。坐标 WORLD ENU，米、弧度。
- 网格 record.source.tool=external.gltf，source.version=ExternalMesh-1，source.parameters 含 origin、license、author、source、assetId、assetRef、modelSHA256、units、up、handedness。record.license=CC0-1.0。请在 ProjectFile.read 中按该 tool 用 wb.assetlib_bridge.restore_asset(decoded_mesh, m) 恢复，禁用自产标注。
- 材质保留 baseColorTextureId，新增 externalPbr={version:ExternalPbr-1,maps,extensions,alphaMode,alphaCutoff,doubleSided}。maps 的键用 glTF 原通道名（baseColorTexture、normalTexture、metallicRoughnessTexture、occlusionTexture、emissiveTexture），值含 id、texCoord、colorSpace、sampler 和可选 scale 或 strength。Scene.subset 对每个材质执行 used.update(wb.assetlib_bridge.texture_ids(m))，ProjectFile.read 资源用户、SceneCheck、预览和 GLB 同步追踪。材质因子仍在外层。纹理 record.version=ExternalImage-1，原始 JPEG 或 PNG，独立字节摘要。

首批验证 python -m pytest -q tests/test_mas_assetlib_scene.py，4/4 通过，包括变换链、支承标高、过期支承、保留区冲突、兄弟隔离与 51 项分页。第一提交仅低层 surfaces、trial、桥接记录、检索游标，enrich 循环在后续提交。

### A03 低层可接 · 18:30 +08

第一提交 7a630171203851436ae68c7a60045dae2fdd72d2。已可合入测试 surfaces、trial、restore_asset 和 texture_ids。场景 E 循环 enrich 仍在后续提交。全库应用侧导入接口为 catalog.import_selection(root, manifest, sha256)，root 取本地 assetlib 目录，manifest 取 collection-v2/verified-sources.json。冻结 SHA-256 为 9c28fa5b78029b63b493e75dc949b6d0c883a3d431ad87c5982e17f8dffc63bf。此处由应用传入，禁止模型指定文件。

### A03 场景 E 入口 · 18:38 +08 · 待集成正式验证

- 接线 `from wb.assetlib_scene import enrich`，`value, report = enrich(self, value, text)`。在首次全局场景检查后、diff 前调用。accepted 为真时重新获取全场 evidence，并将 report 传全局 F。循环自带任务内试放与独立 Q/F。未启用项目不建库。task_limit 表示上游 E 额度用尽，可由集成传仍有写权的活动 task。具体参数和返回状态见规约。keep 返回 kept，request_build 只返回 build_requested 和 brief，绝不计为已执行自建。
- 本树 .lab/assetlib/latest.py 使用冻结的 AssetLibrarySelection-1 导入独立 project-v2，a03-import.json 留存 37 个已核引用，重开后空查询第一页 24、第二页 13，共 37/37 无重复。清单外的 7 项不入库。模型可检索全项目、按原查询游标翻页、查看候选、放弃和重新选择。
- 只读主项目 .lab/assetlib/cafe-live/base/cafe/project 的已接受 Compose-1 场景，独立项目运行离线模拟，无房间路由条件。平级 item_* 非 Components-1 实例能够按实际材质分区和连通水平面发现。原桌面同高六块分离区域，单块不覆盖间隙。第一次落点跨空隙被拒，第二次人工落点在实面内，实测支承间隙 0 m、标高 0.664157 m、实物高 0.165 m、11128 面。原场景摘要不变。此为人工输入和模拟模型验证，不代表真实模型选用。
- 证据 .lab/assetlib/compose-trial.json、compose-trial.png（低层试放），scene-replay.py、scene-replay.json、scene-Q-0.png、scene-Q-1.png（真实场景、模拟 10 次 E、1 次 Q、1 次 F）。单次输入最大实测 13044 字符。未改封存对照、主项目或共享入口。
- 本地含 Pillow 的测试进程运行三份 tests/test_mas_assetlib_*.py，57/57 通过，Ruff 通过。新增普通独立实例、旋转父组、跨空隙、活动带占用、试放失败、过期支承、局改单件分叉、撤回再改、原稿保留、自建请求和无目录场景。真实模型复验和 WIR 交付由集成负责。

**当前可接代码提交 7ce0bb22c35e4f66f64fd22b4f250d701e06a149，含 7a63017。** 已按 8805ad8 接口试跑 Compose-1 现有独立实例和完整 37 项库。集成端请确认来源扩展接线后开启，在全局 F 前调用 enrich。

### A03 后续兼容 · 18:41 +08

首跑 7ce0bb2 冻结，后续独立提交。新选集有 5 项食物缺少可返回的标签，旧索引的受限词表现可直接补全。重新读取本树 project-v2 后，37 项均有中英文标签，10 类，食物 5、座椅 9、桌台 6。见 .lab/assetlib/a03-tags.json。只读查询未写回旧索引。三份专项 58/58，主虚拟环境 54 通过、4 跳过，Ruff 通过。

## A04 · 18:42 +08 · 设计交接开发中，首跑仍冻结在 7ce0bb2

从 b375f89 新增 wb.assetlib_design。最小调用为 `session = DesignSession(run, task, text, catalog=None, value=None, clearances=())`。要求上游传实际活动 E 和已授权对象编号集合，初建前可只传预留编号，试建后传真实 Scene。无库也可执行自建。session.read(order) 只开放 search、inspect、look，带场景时另可调用 hosts、surfaces、headroom、zones 和量测。无文件或模型自选路径。

`receipt = session.execute(order, build=callback)` 使用同一负责人。order 含 target、action（keep/reuse/adapt/build）、reason、quotes（原话逐段）、assumptions 和 brief。可选 parent 指向上一次试案，明确反馈后再改。外部再传 selected 和 reasons，改造传 edit。build 回调输入 AssetDemand-1 普通数据，返回现有构造工具的 (Asset, slots)；未回传实物不得算 G。session.output(receipt["id"]) 返回已核网格、材质、纹理与来源。session.place(...) 根据指定支承面、世界坐标和朝向作独立试放，失败回同一任务，不替换原稿。负责人可对任意获授权目标重复使用，禁止按件数或原话自动触发。接口定稿以后续验证记录为准。

### A04 最小接口验收 · 18:46 +08 · 待上游接线

基于 b375f89 的独立后续改动。接口按上述约定落在 wb/assetlib_design.py。例程及失败语义见 spec/design/mas-assetlib.md。只读接口在初建前、实物试建后都可使用，设计者主动选工具。位置和姿态来自调用方，米、弧度、世界 ENU。正式提交和全局 F 仍归集成。

`python -m pytest -q tests/test_mas_assetlib_design.py` 3/3。离线证据 .lab/assetlib/demand-01.json。真实本地 compile_group 回传 compose.shape_first 的 156 面 Mesh-1，初稿摘要 69ecc1fa2968ad6750eabd70a5f4474df7487a542567f4e329e0566b72ec4146。第一次支承越界，改位通过，实测投影凸包 0.119952 m²。回传到同一负责人，改尺寸后摘要 67984147203a4309fdb95b5d04f1d8f42ceaa9ed3ef4d73cd9a32b9b5c24d562，投影 0.099960 m²。复取前稿校验一致。未运行提供方模型，非正式 G 通过。另验证无库、只读不写索引、R/A、重复回传、越权、伪造文字、外部件冒充自建和陈旧负责人阻断。

### A04 复合试稿 · 18:49 +08

最小接口 8a9bba0bd61e69ba4783bb004386dea20c711ad4。新增可选 turn 与 combine。四份专项 63/63 通过。同一 E 经 Scheduler.ask 模拟一笔失败请求、自主改参、实物回传与停止。两件独立试放通过，合成同位时捕获 COLLISION，只改一件位姿后合成通过，前一单件稿可查。首跑 b38f428 实测保留原稿，accepted=false、track=null，未检索或观察，不得据其理由认定现有实物已满足需求。

### A04 · 18:58 +08 · ExistingView-1 待集成，冻结首跑不动

基线 72fb6850fff605f5697605f342f63db70c98f596。集成的 b38f428 实跑反例留在主项目 .lab/assetlib/cafe-live/live/{cafe,w1}。咖啡厅 t6 首次 hosts 缺 reason，自纠后未检索、未看图即 keep。W1 t13 直接 keep 且声称无候选。均 accepted=false，原稿保留不计验收成功。此次只在本树只读回放上述已保存 WIR，未重跑真实模型。

- 接口不改。已有 enrich 传当前 Scene、文本及启用的项目库即可。E 自选 hosts、leaves、scene_view、检索、改造、请求建模或保留。leaves 用 target、可选 contains、near_m 与 radius_m、offset，每页 20。scene_view 用 target、可选 path、世界三轴 eye_m 与 aim_m、hfov_deg，每笔带 reason。具体状态和限制见 spec/design/mas-assetlib.md。无新增包。观察使用既有投影和 PNG，实际 Q 需视觉权限及匿名调度上下文。WIR、正式入口、模型串行调度归集成。
- 本树证据根 C:/Users/misak/.codex/worktrees/3ec6/world_builder/.lab/assetlib/。existing.py、existing.json、existing-{entry,close,counter,chair,table}-{0,1}.png。咖啡厅 WIR 内容 SHA256 12b9388a24b6e06fe6d2cf10a14a510ec4c13326b6c8631afac29382be4cc883。入口目标 712/12678 px。柜台挡 10624 px，搁架挡 1342 px。近看画幅被绿色面填满，未见可读字。柜台目标 123960/123960 px，单凭此图未能识别专用咖啡器具。对照窗桌 45038/45038 px，能分辨矩形桌面、单柱、圆底，最低 64/64 个采样点接触地面。基础色图不能证明原件没有纹理或整场缺失某物。
- w1-replay.py、w1-views.json、w1-{building,hidden,near,detail}-{0,1}.png。W1 WIR 内容 SHA256 6deb7ac10e4c18fb85f5c073a24de4c75234259a8be0c36f6e50c48c35a92222。经 52 页遍历 1039 条唯一叶路径。街外整栋实例可见 335247 px。同一机位 level1/room1/workbench1/workpiece2 为 0/23 px，全部由同实例其他叶遮挡。近处该路径 52238/52238 px，可见薄矩形片，最低 4/4 个采样点接触 workpiece1，标高 1.135 m。另拍单条 graduation1，544/544 px，未将整尺或整桌像素计入。均为世界 ENU 米制基础色几何投影，人工观察，不能证明材质或用途。
- observe-replay.py 经 enrich 与 Scheduler 模拟 E/Q，证据 observe-cafe.json、observe-w1.json。本地 project-v2 全 37 项可检索，未指定候选。两份场景各 5 次离线 E、3 次 scene_view。咖啡厅 3 次模拟 Q，W1 2 次模拟 Q，完全遮挡时无视觉调用。两份都未搜库，回执均 not_searched、kept、unconfirmed、accepted=false，原场景摘要不变。无真实 Q 结论。测试命令 python -m pytest -q tests/test_mas_assetlib_{catalog,tools,scene,design}.py（逐文件展开），含下一笔设计会话测试共 67/67，通过 Ruff。主虚拟环境缺 Pillow，完整测试仅在本地测试进程临时添加可用依赖路径。

### A04 · 18:59 +08 · 最小观察接线冻结，分稿复查待接

**最小接线 SHA 6a342710797209a943e1c645ab54b2e147a9a9de**。沿用 b38f428 已有 enrich 调用即可。按 7ce0bb2 至该提交的资产线顺序取变更，包含 b375f89、8a9bba0、72fb685。三方文件差异检查未见与 b38f428 的本线文件冲突，尚未在集成树合并或发起模型请求。无需启用 DesignSession 即可使用本次已有实例及叶观察。真实调用和最终验收由集成在后续串行窗口记录。

独立后续在 AssetDemand-1 绑定后支持无库观察。hosts、measure、leaves、scene_view 可额外传 draft 查看具体单件或组合稿，取其世界 ENU 米制证据。上下文将 draftEvidence 和基础场景分开。离线两件试放同位冲突后，仅改第二件，保留旧稿中心 [14,4] m。新组合稿中心 [13,4] m，实测像素非零。验证冲突稿、跨稿挪用支承、过期稿均拒绝。专项四文件主环境 63 通过、4 跳过，测试进程可用 Pillow 时 67/67 通过，Ruff 通过。未改 6a34271 的 enrich 接线，未占真实模型。

**可选多件观察提交 51436f450b078ad8df3faaa3c42a6636fceae4cf**。两组共 18 张 PNG 逐张重算 SHA256 均与 ExistingView-1 记录一致，6 次 enrich 观察的图像摘要逐项一致。observe-cafe.json 的 SHA256 为 1c3f9d4e90c4f248674d04f60e255410bb2b36250597fe3bcec7b0405afbe537，observe-w1.json 为 a8420af0bde28c94602e06eebd06f963e57d9b4f8c2001226b4028b635c0314b。证据只存本树忽略区。

## A05 · 19:09 +08 · 500 件目录接口预告，开发中

沿用 `Catalog(project).import_selection(root, manifest, sha256)`，根、相对清单路径、小写 SHA256，以及 AssetLibrarySelection-1 的 entries[{path,sha256,assetRef}] 不变。仅将已通过的原件列入 verified-sources.json，隔离件留在独立审计表，勿写入选集。record.json 保留 AssetSource-1，中文 category 与中英 tags 尽量分词，不需另给 sidecar。若以状态标注，仅用 status=verified 或 quarantined。A05 将拒绝隔离或未知状态，支持 `catalog.quarantine(ref, reason)` 封锁既有项目条目。分类词表如有新增，可在本地清单中按实际大类补齐，模型不接收自由描述。

现版选集上限 1000 条、文件 256 KiB，A05 单独放宽选集到 4 MiB，单项 record.json 仍是 256 KiB。每项最多 96 个文件、384 MiB，总三角面 100 万、顶点 150 万、最多 4096 个 primitive、64 槽、单图最长 8192 且不超 16777216 像素、全件 128000000 像素。外置 glTF 最大 8 MiB，单个 bin 或图片 192 MiB。米制、右手 Y 上，观察用 ENU。保留零面积等既有检查。无需额外下载或人工填写技术等级。将从实测三角网和使用中的 PBR 贴图生成 geometrySHA256 与 quality.grade（A/B/C 技术覆盖，不作为审美排序）。旧索引可显式 `catalog.reindex()` 实测升级，`catalog.audit()` 取几何重复组。检索与观察不代选。

### A05 · 19:22 +08 · AssetTools-1.2 与 AssetProfile-1 待接线

沿 51436f450b078ad8df3faaa3c42a6636fceae4cf，工作树 mas/assetlib。初建前的 DesignSession.read 以及 enrich 继续接收平铺工具调用。search 为严格多词交集，可先 browse 取类别计数与技术分级。search 零命中另给 diagnosis。原话中的多意图只由 E 分解，按 split 与 indices 显式续查，所有非文本条件保持。分组样例每词至多两个、总计至多 16 个不同候选，全部标 partial。无暗选、自动放置或题目分支。具体字段、米制 ENU、来源与限制见规约 A05。

- 数据交接无需 sidecar，按原 verified-sources.json 传可信摘要和已核验条目。新导入会重测 profile，旧库用 reindex() 显式升级。原件与改造版本分列，audit() 取原件、隔离、几何组及改造版本计数，variants(ref) 分页取 A 稿。隔离后拒绝载入与复用。技术等级只描述实网格所用贴图覆盖。初次测试发现几何面字节视图的最后一轴只有三坐标，已改为每面完整九坐标后再排序。以换枢轴、绕序、材质与不同尺寸对照验收。选集失败时未发布条目，可能残留未索引的不可变文件。
- 本树 .lab/assetlib/a05-check.py、a05-37.json。对主项目只读选集 9c28fa5b78029b63b493e75dc949b6d0c883a3d431ad87c5982e17f8dffc63bf 新建独立目录重开。实物 37/37、几何组 37、A 35、B 1、C 1，无改造。该库同时用于复测下面两题，逐项核对与两份当时 library.json 的 refs 完全一致。未下载新资产。对 collection-v3 在途 355 项 record.json 只读检查分类与标签映射，均有已知类目和额外词条。此数不代表通过入库或质量验收。
- .lab/assetlib/a05-load.py、a05-500.json。合成 500 个不同尺寸的单三角形样本，独立项目批导、重开、浏览、全 21 页取回、直接跳末页、混合语言筛选与指定 c500 检查。前 20 页各 24 件，末页 20 件，零丢失。查询过程一次索引读取、零模型载入、单件检查只载入一次。最近一次元数据浏览与查询合计约 0.37 s，含校验的再次导入约 12.58 s。合成样本无法估算 500 件真模型的解码吞吐。
- .lab/assetlib/a05-diagnostics.py、a05-diag-cafe.json、a05-diag-new.json。读取主项目 .lab/assetlib/scene-02/{cafe,new}/events.json，各四笔真实 assetlib_design_read 的原始实参及空命中，完整原事件及文件 SHA256 随回放保存。复用生产 DesignSession.read 离线重放，8/8 严格命中仍为零，未放宽筛选。咖啡厅每笔 6 个部分匹配样例，首笔 7 词，命中数依次 0、16、0、0、4、0、4。阅读室每笔 9 个，首笔 11 词，依次 4、2、17、9、5、0、0、1、9、0、0。两题首笔共 18 词逐项拆分重查全部相符。所有部分样例复核尺寸、三角面及指定通道。0 次真实模型、0 次决策，不能推断自主修正已通过。
- 运行 python -m pytest -q tests/test_mas_assetlib_{catalog,tools,scene,design,discovery}.py（逐个文件展开）。测试进程临时可用 Pillow 时 73/73，主环境 68 通过、5 跳过。Ruff 和 git diff --check 通过。集成候选 7afffc755a7719ec0cf5c3dc82783877713cbdbb 的 external_scene.discover 仍可直接调用 session.menu/read，建议仅探测目录时改用 catalog.search(limit=1)["total"]。集成自有 session 接力、trialViews 应保留，大库 catalogHandles 不宜一次回传全部历史标签。真实复测由集成串行安排。

**A05 冻结代码 568ede5998480c06f6bb1877627fdd781488fbb0**。以 51436f4 为共同代码对照，git merge-tree --trivial-merge 检查 7afffc7 与本提交，双方涉及 wb/assetlib_scene.py，未出现文本冲突标志。仍待集成实际合并和串行复验。回放 SHA256 分别为 a05-diag-cafe.json 的 7b36664abbc692e299cbbebbe29689098a9ba819847197be8ecdc5d1d6b06e3f 和 a05-diag-new.json 的 53a8e740fcf464d76423801f45e2cd9bafd25198e5c00fae37e0aa8eea70ecde。

## A06 · 19:35 +08 · 预查交接与真实实例撤销待接线

以 568ede5998480c06f6bb1877627fdd781488fbb0 为已冻结基线。7afffc7 的外部接线已用同一 E、同一 session.bind(value)，旧版代码只传过编号、已看事实等内部状态，实景首笔 last 为空，预查分组和候选状态未完整进入 E 上下文，受隔离的已看项还可能出现。本轮 AssetTools-1.3 补 discovery、recall、look_current、undo 与交接重开。保留集成自有 enrich(session=...) 和试放视图补丁。无需新增共享入口。普通数据、世界 ENU 米制，实例角度为弧度。撤销仅追加目录修订，WIR 和最终接收仍由集成负责。

- 本树 .lab/assetlib/a06-init.py 和 a06-500.json。只读正式选集 ed70f656ee069b8477ee67ff75551714512ac968cf64ca6cc86c9fe3b50f2d48。500 条记录 SHA256 全部核对，500 个不同引用。两件陈列用品旧词表误归其他，新增 display、props 后 31 类，零未识别类别，每件除类别外有可见标签。仅为全量元数据检查，实物另抽六件进本树独立 project-a06。未读写主库 library-03 的在建项目文件，未改来源。
- 书组 67282 面，立式黑板 1988 面，两件各 2 槽 6 图。实际转换并验证全部图像 SHA256，绑定与 UV 采样见 a06-500.json 的 details。a06-book_encyclopedia_set_01.png 可见多册书脊。a06-standing_chalkboard_01.png 可见框架及无字深色板，不能证明已有可读菜单。人工基础色预览，未调用视觉提供方。
- a06-bind.py 与 a06-bind.json。沿用主项目 scene-02/new 既有英文组合查询实参，在六件实物样本上经同一活动 E 的 DesignSession.read 取部分候选，inspect 和离线模拟 Q 的 look 后绑定封存咖啡厅 WIR，recall 恢复完整分组，split 单词重查保留原件编号 c1，随后按陈列类独立查询黑板。眼前图与预查照片分开。无选择或真实模型结论。另以人工破坏测试副本、事后隔离分别验证旧候选和照片失效、新编号不复用。
- a06-edits.py 与 a06-edits.json。真网格重开 4 件各 5 版，包括 A 长椅 630 面 3 图、B 油灯 7208 面 7 图、C 纯色柜 64 面无图、C 餐车 27659 面 6 图。C 级未达到逐槽覆盖门槛，不能据此推断没有贴图。各自先复用两个实例，对其中一个分叉缩放、修改一个槽、撤销两次。每次重开比对网格、去槽号的 PBR 数据、纹理字节摘要、来源文件和兄弟实例。4 件均拒绝陈旧 base 与越过初始版本的再撤销。
- a06-pair.json 记录同一桌面上两件真实长椅的直接试放测量。一个目标从 1.164943576 m 改至 0.83 m，再改色，撤销两次后恢复原尺寸与预览摘要。每次局改或撤销后旧试放不可提交。重新试放差异只含目标，兄弟与原稿不变。场景为离线支承夹具，非正式保存验收。
- 主环境 python -m pytest -q tests/test_mas_assetlib_{catalog,tools,scene,design,discovery}.py（文件逐项展开）72 通过、6 跳过。仅在本地测试进程补 Pillow 时 78/78。Ruff 通过。真实自然语言接力、视觉判断和最终提交仍待集成串行验证。

**A06 冻结代码 d204328a7e73f30c906e4baf1cb08fc207c56c42**。相对集成 7afffc7 的三方文本预检只有场景桥文件双方修改，未见冲突标志。a06-500.json、a06-bind.json、a06-edits.json、a06-pair.json 的 SHA256 前 16 位依次为 278f0e7fc8d148ce、8eded03cdebce888、f8607b5314339a3e、2cd7b3bb5953974e。全部实物与证据仅在本树忽略区。

## A07 · 19:40 +08 · 可选只读库挂接开发中

独立于 568ede5 冻结实跑，从 d204328 延续。最小接口预告为 `shared = ReadOnlyLibrary(library_project_root, index_sha256)`（wb.assetlib_mount），`catalog = Catalog(project, library=shared)`。同一 shared 可传多个项目。摘要是 library-03/library/assetlib-v1/catalog.json 整文件 SHA256 a6e2b202ae50de239c6cc80912687e66ef476e4b3a30747e64f7a11c0062545e，与来源选集摘要不同。只有应用传入可信路径和固定摘要，不交给模型，不把挂接路径写入项目。search、inspect、decide 不复制原件，reuse 只提取选中项，后续 Catalog(project) 独立重开。共享入口仍归集成。

### A07 · 19:45 +08 · 500 件库双项目离线实测

AssetMount-1，接口与集成门槛见规约 A07。只读 library-03，500 个原件，库子树 2654 文件 2,233,199,303 B，索引 835,847 B。首次构造 shared 0.173350 s。两个独立空项目显式注入该对象。计时为本机单次墙钟，未控制缓存，库字节不含项目 WIR。真实数据、离线工具驱动，无模型调用。

|操作|项目 A 秒|项目 B 秒|
|---|---:|---:|
|挂接|0.012014|0.014002|
|浏览|0.010342|0.011289|
|查陈列用品|0.010496|0.011040|
|实测两件|0.931462|0.437776|
|决定|0.214877|0.203131|
|复用|0.145888|0.122834|
|离线重开及转换|0.128226|0.098694|

- 两项目各自检索和查看后写入 0 B 原件，决定后各 772 B 索引。夹具显式复用 standing_chalkboard_01，各提取 9 文件共 9,536,053 B，含记录、模型、二进制数据与 6 张图。含项目内索引各 9,539,207 B，较整库少 99.57%。无跨项目硬链接。此数仅对应本例。复用时即提取，不自动回收未采纳的试用件。
- 断开后 A 按 Z 锁比例改至 1.17 m、改槽位颜色、撤销两次。5 版重开核对网格、材质与纹理，A 恢复到 B 初始状态，B 索引和源库索引未变。全库比对文件名、大小和修改时间，所选原件核摘要，未重新散列整库。项目单位 ENU 米和弧度。无正式 WIR 写入。
- 本树 .lab/assetlib/a07-mount.py 和 a07-mount.json，项目 a07-7826b724/{A,B}。JSON SHA256 b95db10ef482dd3ff602f48a6116dd4c9d9c153e531db8c4bc57fa4283ce4885。资产线 6 个测试文件含挂接失败、替换、隔离和模拟场景接线，主 .venv 79 通过，缺 Pillow 跳过 6，测试进程临时提供 Pillow 后 85/85，Ruff 通过。未改共享入口、源库或 568ede5 实跑。

**A07 冻结 1c29a8d9785374f9863efbca1df86ae4fd56e7a7**。集成可按 A06 → A07 合入。宿主一次构造 `ReadOnlyLibrary(主项目根 / ".lab/assetlib/library-03", "a6e2b202ae50de239c6cc80912687e66ef476e4b3a30747e64f7a11c0062545e")`，每项目显式 `Catalog(project, library=shared)`，传给 DesignSession 和 enrich 的 catalog 参数。请使 discover 与 integrate 在项目尚无本地文件、已有可信挂接时也可用。无挂接沿用旧逻辑。只在宿主配置，禁止将库地址作为模型参数。

## A08 · 19:53 +08 · AssetCompare-1

- 新增 compare，对接现有 PlacementTools 与 DesignSession，不复建集成线实景观察与独立 Q 缺口流程。参数、ENU 米制、角度、画幅与限制见规约。原稿和候选先按同视角同尺度投影，试放后按真实当前路径与版本复验。改造不可沿用旧试放稿。初测发现中心随候选高度漂移 16 px，已固定底心像素并回归。资产线 7 文件临时提供 Pillow 后 95/95，Ruff 通过。
- 本树 .lab/assetlib/a08-compare.json（SHA256 前 16 位 2b18cce241349416）为 scene-03/cafe 与 new 封存 WIR 和挂接库的隔离对照。匿名图像接口只模拟，不计真实视觉结论。菜单板 4200 面及 part3 的 36 面与黑板对照，书车 23520 面及 part10 的 5592 面与书籍对照。原稿摘要不变。咖啡厅首次黑板超支承，缩小后薄面干涉无法判定。阅读室书籍在初选表面也被拒绝。a08-top.json、a08-patch.json 分列换支承片未覆盖及明确命中 0.78 m 最高桌面后仍因薄面被拒。没有绕过 SceneCheck，未获得实景放置通过。
- a08-positive.json（6cb5c441dbf50c6c）为独立支承夹具上同一真实书籍的 3 版本。R 原件高 0.237418 m、A 等比改至 0.23 m、A 撤销恢复，主体像素 1548、1447、1548，原件与恢复图 SHA256 相同。每次对照绑定路径、网格及新场景摘要。各 JSON 的 root 对应本树忽略区实物图与局部项目。无实跑、无共享代码改动。

**A08 初版 963481a1166cf24eb84d8c770fb47405ddce45f6**。推荐合入下述 A09 整体，保留集成已有 draft 实景观察。

## A09 · 19:57 +08 · 驿站回放与撤销后复验

- AssetNavigation-1。enrich 自带反馈，PlacementTools.call 可选 remaining_after，返回 navigation 与首个未读条目，规约见 A09。不同版本、过滤与范围独立记录，不代翻页、选资产或取消复查。仅覆盖 hosts、zones、leaves、surfaces。目录 search 保留原游标与 recall。
- 主项目只读 scene-03/extra/events.json SHA256 798252217e196f39eb36cd4af493e0ad326c6bb73139704f029174d8187026ae。按封存场景和 13 笔真实原始命令离线回放，唯一 Q 复用原回执，先验证同机位两张图片摘要。原单次 Q 仅确认后墙窗组。4 次缺 reason 均报错且不计入查阅。第 3、5 轮共读 40/239 条，第 9–13 轮反复第 0 页全部报告 noProgress，已看 [0,40)，首个未读偏移 40，剩余 4、3、2、1、0。核对每页项目未变。结果仍为 0 次查库、未采纳，不能推断新提示能让真实 E 自纠。本树 .lab/assetlib/a09-replay.py、a09-replay.json，回放 SHA256 249cbcbd89a9355a8ac855bcfbe0cc3d4e22d0c1ea26b2ed43e9207935365508。
- AssetCompare-1 增补实际主体尺寸与占幅。a09-positive.py、a09-positive.json（54e315f5c7308a900cce0b5dfc11c1991f425f6c3f12768fcc4a944deff527d9）重跑独立夹具。800×480 同尺度图中主体 55×40、53×39、55×40，像素占幅 0.403%、0.377%、0.403%，不能确认细节。图像通路模拟，仅留证，未运行视觉模型。改高、撤销各拒绝旧试稿，恢复后再试放仍拒绝初始稿；新图摘要相同而版本与 pairId 均不同。可自选 look、look_current、scene_view 补查。无正式场景通过声明。
- 资产线 8 文件主 .venv 92 通过、缺 Pillow 跳过 6。仅测试进程提供 Pillow 后 98/98，Ruff 通过。未运行全量回归或真实模型。

**A09 冻结 0fac2a32794ec0a603a69c95a6dbfaf2737584ae**。相对 568ede5 将本线整体与集成 d79fd31 做三方文本预检，未见冲突标志。未改写或运行集成候选。集成请保留既有 session 和实景 draft 逻辑及独立 Q 缺口反馈。宿主按 A07 显式传入已核准的 500 件只读库和 Catalog，未挂接按原逻辑。E 的 compare 在 inspect 后按 target、可选 path、view、candidate、yaw_rad 与可选 span_m 使用，试放后改用 trial_scene，DesignSession.read 的单件稿用 trial_id。分页进度由 enrich 自动反馈。实景薄面仍由 SceneCheck 拒判，建议集成复核非封闭实物与大范围相交包络的处理，禁止以跳过碰撞检查代替验收。回退资产线可用 A07 冻结点，集成实跑基线仍保留 568ede5。

## A10 · 20:07 +08 · 独立筛选热修

从 A09 独立冻结 AssetTools-1.4。只动筛选、目录、工具与专项测试。ENU 米，传轴对象或原三元数组。无需重导。未含在途局部接线。主环境筛选、发现与工具专项 26 通过、缺 Pillow 跳过 1。已在离线回放进程临时提供 Pillow，未调用模型。
- 本树 .lab/assetlib/a10-orders.py 与 a10-orders.json（SHA256 32eceacd589d146cfad20a158b4c0033c78c31f35e12aad74fc53dbefd1e5a6e）。原 scene-04/single 下 new、user 的 report.json SHA256 分别为 a3362598c42833d40a436828c8f22b4ec7096b6f15da6e14f566435f99a3ab0b、c85b425d2903f93aaa9c4cc6a603fb639a0be8881ed778483790ea2a5fca8402。
- 两份各 14 笔原订单回放。new 的 14 笔均已执行筛选。首笔严格相交原有 4 件，筛选后 0。单词拆查另列，第一词只限宽有 16 件，叠加原三贴图约束有 10 件均为 A，其中 9 件高度超过宽度上限，第二词 0。未代替角色拆词或选择。user 的第 3、4、6 笔依次检索、查看、模拟看图通过。11 笔按原实参退回，含空占位字段、缺 query、缺理由、非目录品名及重复。没有任何自动改写或采纳。

**A10 独立热修 e2e9ab59aeb0976f6a39509c187ed6ddc71f500b**。

## A11 · 20:09 +08 · 普通 E 的局部工具

原 AssetTools 可复用，run_asset_task 需要空调度器，DesignSession.bind 仅转移检索状态。本轮仅增加 LocalAssets-1 适配及不影响旧调用的编号隔离和显式写域试放。宿主示例见规约 A11。原调度器中的活动 E 可直接取 context、调用 call、绑定场景后继续调用。ENU 米，水平朝向弧度。没有另建调度器、隐式查询、默认采纳或自动布局。单件 WIR、入口和正式复核仍由对应线负责。
- 本树 .lab/assetlib/a11-local.py、a11-local.json（SHA256 bf3c520c029696d012ba514c51d0c005b00c59828100158eb628214ec0cd78f3）与 a11-a06ef74a。500 原件实际挂接，既有父任务和两子任务数量未变。手工离线工具序列验证单轴筛选、分词、两件 A 级陈列用品查看、选择、复用、重测与移交。重复使用既有视觉通路模拟两次 Q，非语义通过。试放仅新增授权对象，反馈后等比改高 0.237418 至 0.2 m 重试，拒绝旧令牌和另一任务的候选与回执。无共享文件改动。10 个资产专项文件，测试进程临时提供 Pillow，115/115 通过，Ruff 通过。

**A11 独立冻结 a861ea501d9c29bf34edf7594b0147c75adcc092**。

## A12 · 20:14 +08 · 拒判后局部接触诊断

规约 AssetContact-1。复用 A08 只读封存 WIR 和本树实例，未运行模型。本树 .lab/assetlib/a12-check.py、a12-replay.py、a12-contact.json（SHA256 757610ec74c5331848c76865a5133cdde58d18e1395f21339c4a40abac49a80b）。三次 SceneCheck 仍拒绝，原稿均未变。
- 咖啡厅 0.640009 m 支承、黑板缩至 0.23 m。墙体三个实体均未与试件包络相交。桌体第 11 号部件的包络窄区仅涉及面 715、718、719，逐面向两侧各扩 1 μm 的三棱柱均与封闭部件分离。boundsOnly，不承诺可放。
- 阅读室 0.7098 m 支承，书籍三角面 2 的顶点 1，世界坐标约 [6.763038,5.080400,0.711779] m，位于桌体第 2 号部件内。surfaceInsideSolid。改至 0.78 m 支承后仅与墙体总包络重叠，boundsOnly。两次均保留失败供 E 改做法。
- 四项测试通过，覆盖真实已知内部点、保守包络、证据不足、原工具和局部工具收到失败数据、自主移动后复测及原稿保护。

**A12 独立冻结 b4e86e8133b3362a0b220ce18a026992546d977a**。

## A13 · 20:19 +08 · 操作预算与显式合并调用

AssetTools-1.5。默认 22 步，显式 1–24 与 14 步基准保留，单位 ENU 米和弧度。新增 reviewBudget、decide_reuse、pendingLook、retry_look；宿主接口见规约 A13。资产线 12 个测试文件临时提供 Pillow 后 132/132，Ruff 通过。含跨第 14 步手动续办、显式预算耗尽、视角补交、越权、独立 Q/F 否决、局部工具纠错计步及同一 session 交接。
- .lab/assetlib/a13-replay.py、a13-replay.json（SHA256 fb6467e3e3a1ee50da152872b0ed7fd9a0389bed61f519b27e3c885872a05962）。挂接 500 原件，复用 scene-05/single 封存订单与原 Q 看图回执，每张先核图片摘要。没有调用模型。原阅读椅 14 步仍耗尽、0 实例，原茶杯 10 步全拒停止。原轨迹均未改写。
- 模拟一另列，使用原有修正后的合法请求和原逐项选择，改为合并操作，显式 submit，模拟 F 退回后自主停止，共 12 步。模拟二保留椅子全部 14 步含 4 次缺理由，使用默认 22，模拟 E 第 15–17 步逐笔 reuse / observe / submit，模拟 F 否决后第 18 步停止。两组均未采纳，不计生产复核通过。默认 22 与显式 14 都不自动加步或送审。

**A13 主功能 99fef0c5647b6293f1c28166e2ebf915d155c47c**。请合入下方兼容补丁。
- 只读试稿的宿主兼容反例来自 48a024c 的 test_trial_view_expires_without_polluting_source。未绑定当前实例时查菜单曾清空宿主试稿。修正为实际撤权才清除相关稿，单纯浏览可保留只读稿，不赋予送审权。新增正反测试。资产线 12 文件 134/134，Ruff 通过。
- 本树 .lab/assetlib/a13-host.py 以 Git 读取 48a024c 宿主和测试，在忽略区完成三方文本预检，进程内载入模拟合并代码。a13-compat/test2.log 包含 10 个宿主测试和 39 个资产专项，49/49 通过。6 个弃用提示来自内存加载测试的 __package__，无生产模型调用。未合入或更改集成工作树。
- 以 e2e9ab5 为共同点合到 48a024c，预检只有 wb/assetlib_scene.py 三处冲突。① SCENE_GUIDE 保留宿主 inventory、catalogHistory 及实物要求两行，接本线 decide 和 decide_reuse 的逐项理由说明。② enrich 保留 session=None 与预算 DEFAULT_ASSET_BUDGET。③ 保留本线 session._check() 和对 inventory、discovery 的兼容读取。保留宿主原先 draft 观察与 decisionReason。**共享入口另须集成处理**，48a024c 的 wb/external_scene.py 仍显式 BUDGET=14，覆盖工具默认值。请引入 wb.assetlib_tools.DEFAULT_ASSET_BUDGET 并保留扣减 session.spent；显式 14 步对照不变。

**A13 含兼容补丁冻结 ebfd4f874fd77954a0246e67c025ccec20138c25**。按上述三处处理后可复核。A10 后的分线提交依次为 a861ea5、b4e86e8、99fef0c、ebfd4f8。

## A14 · 20:59 +08 · 只读源节点浏览、量测和近景

从 ebfd4f8 继续，AssetTools-1.6 / SourceNodes-1。只在既有解析时记录源路径、父变换和图元范围，原 500 件库与索引无需重建。接口和界限见规约 A14。未更改 036af27、宿主或原料，未发模型请求。
- .lab/assetlib/a14-nodes.py 和 a14-nodes.json（SHA256 365f9a952680e93178018aeaf108d073e1e9cd2a46ece6826f5d318ee0179f19），图像在 a14-be92ebca。只读对照主项目 collection-v3/component-audit.json（c48dc9ac6e94a2b2ce63edac1f50844d58a59e95e459a21580819f067d61cfab）。审计总数 148 多网格原件，25 有间隙。本轮显式抽验 5 件，未将间隙作为可独立拆件结论。
- 实物对照。茶具套件 40296 面，路径 [1] 为 4156 面，ENU 米约 [0.106918,0.132965,0.067350]。实看近景可辨杯沿、花纹、圈足。与 [2] 组合保留杯碟原有间距。化学器具 50 节点三页，选 [2] 与 [41] 共 1356 面。柜体 [4] 子树 15668 面，手钻 [4] 子树 8338 面，拒绝重复纳入子节点。另一柜体 [2] 是空父节点，own 拒绝，subtree 核实 64 面、3 材质槽。5 件均逐项比对面数、索引实际边界、槽位。项目库写入 0 文件。
- 操作与 Q 仅模拟，六张图由真实三角网格生成。无生产视觉结论、无分件采纳。测试临时提供 Pillow，资产专项 139/139，Ruff 通过。覆盖重用 mesh、多级父链、分页、越权、撤销、篡改、同任务交接与全拒失效。

**A14 只读冻结 d2d576351d6db4930097da537e16001a9eeed91c**。对 036af27 的资产工具、设计会话和 glTF 读入层先前已对齐 ebfd4f8。接线方只在应用侧传入核准的绝对本机目录和已封存的目录索引摘要，`ReadOnlyLibrary(库项目根, "a6e2b202ae50de239c6cc80912687e66ef476e4b3a30747e64f7a11c0062545e")` 对应 500 件 library-03。不可按现场摘要自批。每项目显式 Catalog(project, library=shared)，每个活动 E 的精确写域目标使用 LocalAssets(run, task, target=target, catalog=catalog)。无挂接时保留原生成。不得将本地地址或原始描述传给 E。支承凸包须覆盖且不跨孔，父链反算须可表达、不能越活动保留区，非封闭体对整墙总包络重叠时仍可能被 SceneCheck 拒判。失败见 A12。A14 是只读近景，后续显式节点分支将另行冻结。

## A15 · 21:09 +08 · 由 E 明确建立独立节点分支

AssetTools-1.7 / NodeBranch-1，沿用 A14 的挂接授权、任务权限与轴系。源 glTF Y 向上米，实测 ENU 米。接线详见规约 A15。以 A14 的 selection 和明确复用的 R 调用 branch_nodes，新增 A，重新 observe 或 place。LocalAssets.handoff 的 nodeSelection 和 sourceNodeViews 随目标与版本核验。仅宿主凭有效 token 取 WIR 桥接实物。无自动拆件、选件或送审。

- 本树 .lab/assetlib/a15-branch.py、a15-branch.json，后者 SHA256 665aab55939bf7403738951b4705fb9de0f7c6f47cbe1f5b951047d7ae5d9784。独立项目、重开副本及 4 张真实几何图在 a15-a1cacb15。只读挂接 library-03 的 500 条，复用前项目资产目录 0 文件。每例明确提取一件后断开共享挂接，在本树独立项目继续操作。
- 真实网格按原件面数到分支面数记录。tea_set_01 [1] own 从 40296 到 4156，chemistry_set [2] 与 [41] own 从 41958 到 1356，chinese_cabinet [4,0] subtree 从 15668 到 651，metal_toolbox [5] subtree 从 14228 到 10117。各保留 3 张贴图，核对贴图、PBR、网格、重开与副本证明。杯子在离线桌面夹具上试放，碰撞检查 pass。未测试其实际容积或承重。
- 操作为人工离线输入。4/4 重开、转换实网与导出通过，均等比改高至原分支的 90%、改粗糙度、连续撤销三次，恢复每一版文件、网格、尺寸、材质与贴图。4/4 父件和兄弟实例不变。未触碰共享来源、项目配置及宿主，未调用真实 E/Q/F。单元测试的视觉回执为模拟。禁止以这些结果计正式采纳。
- 资产专项 143/143，Ruff 检查与改动文件格式通过。验证进程临时补 Pillow，产品仍依赖宿主提供 Pillow。原版本摘要和记录不改。测试覆盖被拒绝的伪造、跨任务、过期、全选、未使用材质槽、父链携带自有网格、选区近景随任务交接和撤销后旧凭据拒用。
- .lab/assetlib/a15-compat 以 ebfd4f8 为补丁基线，对 036af275cb1bdd1897dc2c3bd96b58cd113ac2e1 的 wb/assetlib_scene.py 三方文本预检无冲突，merged 摘要 3fc7daed9b09d77ae0d438b9a14b79b95eb3759404231e2a10a72b8b2a6ac36a。a15-host.py 的 test.log 为本线用例混合宿主 57/58，失败是本线 A13 的无 current 只读稿保留约定。036af27 未合该约定与两条相关测试，查询菜单会清空未绑定实例的试放稿。a15-check.py 按宿主实际预算测试及场景接口装入内存，叠加本线节点与局部专项，host.log 为 56/56，8 个弃用提示仅来自动态测试的 __package__。宿主请按其版本绑定 current、offer、report 与实际观察，勿将只读稿当成可提交实例。

**A15 代码冻结 e8f0fce86e48e39e37ad2d9a7ae37592da446c59**。036af27 已有 A13 主体。按顺序取 d2d576351d6db4930097da537e16001a9eeed91c 和 e8f0fce86e48e39e37ad2d9a7ae37592da446c59，f4028fe 只补 A14 交接文字。如带文档一起取，请在二者之间纳入 f4028fe，以保留原记录上下文。只需只读观察时停在 A14。

## C2.81 至 C2.87 桌面集成实测

2026-12-26。资产 A15 在桌面集成候选 mas/e-library-priority 中接入。原件与节点读取、检索、贴图、承托交接、局部与整场验收、未通过情形及单件副本修改见[实物复用报告](MAS_E_LIBRARY.md)。C2.87 冻结代码 4e52951，保留 C2.80 独立参照。

## C2.88 至 C2.91 主体实物

2026-12-26。候选 mas/e-library-priority 已接入主体提名、匿名观察、同位试换、旧稿选区替换和材质复核。冻结代码 0990f4b。见[分工与几何限制](spec/design/primary-assets.md)和[逐版实测](MAS_PRIMARY_ASSETS.md)。独立场景采纳与旧稿选区复验分开统计。

## C2.92 整室试摆与主体换装

本机 library-04 保留原 500 件，另纳入 28 件静态转换实物。100 件按外观核查补录特征。记录在 .lab/assetlib/collection-v4/，实机证据按版本存于 .lab/assetlib/e-priority-92/。目录不随程序发布。

## C2.93 逐项修订与移交

library-05 共 540 件，新入库 12 款基于本机 CC0 网格部件重新组合的静态家具，保留来源、各原件引用、UV 与 PBR 贴图。检查 .lab/assetlib/collection-v4/receipt05.json。坐标从 glTF 右手 Y 向上转换为 ENU 米，脚轮、旋转、抽屉均无机械运动。扩库仅作用于候选，不指定房间、任务或落点。

## C2.94 组合朝向与分层移交

启用 PairPose-1 换装后实景复核和联合重排。Carry-1 增加带子件的下层组合、层板候选及实际接触复验。冻结后按原 W1、既有书房与未调试新题独立实跑，正式采纳与固定稿能力分别记录。

## C2.95 位置决策与移交取证

之前书房实跑的相对测量连续五次没有进入落点选择。分阶段提供动作，沿同一草稿核实是否撤回，几何不合先退回。双视角取证用于有可移交物件的试案，保留 Q、F 审核。

## C2.96 关系复验与附着物保护

C2.95 从应用生成三题。W1 实际采纳带 27 个旧构件的新工作台。理发室终审和后续编辑遇到 DeepSeek HTTP 402。C2.96 修复固定占地、方向关系和带附件建筑的改色，使用真实已存响应与 WIR 做离线重放及专项回归，未补报在线生成。

### C2.96 交付核对

[同机位、实测记录与边界](MAS_ROOM_ASSETS.md)。代码 eedb6e3。12 场中 7 场保存了主体替换，整室重排尚无完整自然请求通过。C2.95 的 W1 保留 27 条附件地址，C2.96 沿用旧决策离线复核单件改色和位置，未得到新在线终审。43 个文件共 606 项通过。

## 2026-12-27 · C2.97 至 C2.101 整室试建

- 代码版本 78a8300、2cefdaa、09b7bc4、c5c737a、a867cbb、9862ab9。[实跑与回归](MAS_ROOM_STUDIO.md)按版本区分自然生成、固定场景续测和未采纳方案。
- 14 次应用生成含 10 次单室，4 次采纳摆法，独立复看确认其中 3 次朝向改善。C2.100 书房 60.4 分，W1 42.0 分。最后修复覆盖逐件特征、引用缺失、独立随动与已转向实物再绑定。C2.101 专项 95 项通过，未重跑全量自然题。

## 2026-12-27 · C2.102 至 C2.107 多层分室实测

- 实现 b8ef552、430f342、8e6ada9、d0d745d、8746933、96f529c。楼层分室观察、双稿试建、主动返工、分件查库、同组保留、增补复验和真实试装复核见[实测记录](MAS_STOREY_STUDIO.md)。
- 末版原题和新题八室均查库，九个初案及八个返工稿实建对照，两室采纳返工，两个库件保留。W1 46.5 分，咨询中心 51.0 分，整场均为草稿。回归分组 396、105、137 项通过。
