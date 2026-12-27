# 项目外部静态资产库

## A01 · AssetSource-1 / AssetCatalog-1 / AssetTools-1 / AssetCopy-1

基线为 018c707，独立单件工具。WIR-C2 和对应资产仍是正式场景源。此处只在项目 library/assetlib-v1 登记外部原件、来源清单、候选决策和独立实例修订。分离 glTF 是单件派生副本。所有写入都不接触 scene.wir.json、library/records.json 或共享调度入口。

### 导入与检索

调用者在应用侧选本机受信的项目及来源目录。来源内容一律按不可信数据处理。只将已完成的 record.json 交给导入入口，不把文件路径授予模型。

```python
from wb.project import Project
from wb.assetlib_catalog import Catalog
from wb.assetlib_preview import render
from wb.assetlib_copy import export_copy, verify_copy

project = Project(project_path)
catalog = Catalog(project)
receipt = catalog.import_record(record_path)
hits = catalog.search(query, category=category, max_size_m=limit)["hits"]
facts = catalog.inspect(candidate_refs)
png = render(catalog.candidate(asset_ref), view="front")
choice = catalog.decide(reasons, selected)
original = catalog.reuse(choice["decision"])
edited = catalog.revise(original["instance"], original["version"], size_m=target_m)
current = Catalog(Project(project_path)).observe(edited["instance"], edited["version"])
copy = export_copy(catalog, edited["instance"], edited["version"], new_path)
verified = verify_copy(catalog, edited["instance"], edited["version"], new_path)
```

- 清单必填 schema、id、name、source、author、license、category、tags、model、files、units、up。仅支持 CC0-1.0 声明和 HTTPS 来源字符串，未联网验证授权归属。titleZh、licenseUrl、handedness、resolution 及未知元数据随原清单保留。files 每项含 path、bytes、sha256，可附 url 和 md5。文件哈希按原始字节核对。清单本身需要由调用方确认可信来源，摘要不承担身份认证。
- 原始米制右手 Y 向上，角度弧度。量测按列向量父子矩阵复合，转换为 ENU 米 (x, -z, y)。拒绝越界、链接、空路径、网络 URI、百分号转义、Windows 设备和数据流。只读清单列出的普通文件，限制 96 个文件、单项合计 384 MiB、单个 glTF 8 MiB。解析器只接收摘要匹配的内存快照。
- 仅支持单场景 glTF 2.0、外置 bin、JPEG/PNG、带材质和单位法线的静态索引三角面、浮点 UV0。检查缓冲、访问器、引用、索引、有限值、节点树、变换、三角面积、贴图实际解码与尺寸。拒绝蒙皮、动画、压缩、稀疏访问器、超过 100 万面或 150 万顶点的实例展开。允许 KHR_materials_emissive_strength、KHR_materials_ior、KHR_materials_specular 的受限因子。不能证明闭合、支撑、碰撞净空或真实材质成分。
- 原始记录和文件按 SHA-256 存储，重复导入同一快照二次核验，来源声明冲突拒绝覆盖。索引按项目标识隔离，FileLock 串行写，原子替换。检索只读索引，按摘要顺序返回匹配集合，不评分。中英文词以空格相交，category 精确匹配类别或词表别名，标签允许宽泛匹配。max_size_m、max_triangles、require_maps 限定三轴外廓、三角面和出现过的贴图通道。展示前和复用前从项目副本重验。仅 provenance 向本地维护方返回原始元数据。标签进入模型前只取应用词表，外部名称、文本、路径和地址不进入工具回复。
- reasons 按每个候选摘要逐项说明，selected 为其中一项或 None 全拒绝。reuse 生成独立实例，revise 只写目标的新修订，base 必须是当前版本。size_m 是原枢轴下 ENU 三轴目标全长。material 仅允许零起 slot 与线性 baseColorFactor、roughnessFactor、metallicFactor。原纹理及采样绑定保留。observe 可查父版本。禁止将外部网格解释为自产配方。
- render 输出 128 至 640 像素 PNG，支持 iso、front、side、top。按深度和真实网格 UV0 取样。仅近似基础色和方向光，未模拟透明、金属、粗糙度、法线贴图及自发光，不能据此证明完整 PBR 效果。export_copy 只接受新目录，原样保留二进制与图片，编辑时仅重写 glTF 根节点缩放及指定 PBR 因子。receipt.json 含来源、作者、许可、版本、量测和各文件摘要。verify_copy 依据项目修订逐字节复核并独立重解析。写出失败可能留下不完整目录，须以复核结果为准。

### 独立 MAS 接口

```python
from wb.tasks import Scheduler
from wb.assetlib_tools import run_asset_task

run = Scheduler(ready_model, project.base)
result = run_asset_task(project, run, original_text)
report = run.report()
```

调用端只传原话和独立运行环境。E 自主选 search、inspect、decide、reuse、revise、observe、submit 或 stop。search 单次最多 24 条摘要，inspect 一次至多 4 件，当前比较集最多 12 件，返回实际尺寸、截面、材质槽、纹理和面数。编号限定本次任务。decide 仅需逐项 reasons 和 selected。其他工具保留 reason。错误返回上笔调用、字段提示及修正或停止选项。手动复用接口不代表代理选择。无适配件可全拒绝。

Q 和 F 独立重读实物，Q 有视觉权限时只接收重建 PNG。F 不接收 Q 的意见。任一否决回 E。过期、损坏、停止或预算耗尽都不算通过。审阅待选草稿保留在独立目录。R 直接复用，A 编辑修订，G 纯生成由原有生成入口承担，三者分开统计。外部入口返回 accepted 仅表示单件复验通过，不能认作场景交付。

### 最小集成请求

1. 经集成确认运行依赖 Pillow，实测 12.0.0。带图导入、复核及 PNG 需要此依赖，缺失会明确失败。产品代码不改解释器路径。
2. 由应用项目管理调用 Catalog.import_record 和 search，单独授权项目目录。在内容设计的 E 工具上下文注册独立单件任务，使用已有已检测模型与调度器，记录 report。不得把模型输出当成文件名或来源清单。
3. 正式接入前需由共享侧扩展 wb/geometry.py 的 Asset.record 来源与许可、wb/project.py 的媒体与复原、wb/scene.py 的完整纹理依赖和校验，以及预览与 wb/export.py 的多通道 PBR、采样和扩展转换。现实现会将 Mesh-1 标为 project-generated，且只跟踪基础色纹理。兼容性未解决前禁用正式场景写入。

## A02 · AssetTools-1.1

保留 AssetSource-1、AssetCatalog-1、AssetCopy-1 与原调用。单件入口、调度器和 E 默认 14 步预算不变。以下能力由 E 自主调用。

- `revise(uniform={"axis":"Z","target_m":0.5})` 表示在原件枢轴处等比缩放，使 ENU 的 Z 轴全长为 0.5 m。axis 也可选 X 或 Y。比例以原件全长计算一次，三个轴使用同一个倍率。与 size_m 互斥，两种尺寸工具均可同时改槽位因子。后续单独改材质保留锁定记录，显式 size_m 解除锁定。单轴目标不自动从原话提取。提交修订前先构建和复测派生网格，越界或误差过大不推进版本。
- observe 的 scaleCheck 含按非零原轴实测的 measuredScale、最大与最小倍率之比减一 relativeSpread、三轴声明相同且实测偏差不超过 1e-9 时的 uniformWithinTolerance。指定 uniform 的实例还核验目标轴 absoluteErrorM 不超过 1e-9 m。Q 和 F 各自重开并取得同一版本量测和候选尺寸。未声明锁比例的非等比调整如实报告，任务是否要求等比由代理依据原话判断。
- 有视觉权限时，E 在 inspect 后可调用 `{"tool":"look","views":[{"id":"c1","view":"side"}],"reason":"核对侧面支撑形态"}`。单次 1 至 3 个机位，候选与角度由 E 指定。Q 只收到匿名 PNG 和机位，不含来源描述、标签或偏好，逐图报告可见与不确定点。工具记录视角、编号、图像摘要与观察，E 可据此改选、放弃或继续。无视觉权限不开放 look，空投影、未知编号及异常回复拒绝。选后 Q 与 F 仍独立评审。
- inspect 和 observe 的 pbrSamples 逐槽返回 UV0 三角面重心处的金属度蓝通道与粗糙度绿通道 P10、P50、P90，并单列乘因子后的 effectiveMetallic 和 effectiveRoughness。每图元按索引顺序等距抽样最多 512 面，最近邻采样，按采样器环绕规则处理。不按面积加权，不能推断材料成分。无金属粗糙度贴图的槽位仅有原始因子。预览照明的限制不变。

## A03 · ExternalScene-1 / ExternalMesh-1 / ExternalPbr-1

初建场景先做全局 SceneCheck。调用 `surfaces(value, object_id, path=None)` 获取支承面列表，取其中由 E 指定的 site。对当前项目实例调用 `trial(catalog, value, instance=instance, version=version, site=site, xy_m=xy, yaw_rad=yaw, clearances=zones, target=None)` 返回独立 Scene 和普通量测字典。旧场景不改，调用方持有正式提交权。输入 xy_m 是旋转后实物包络底部中心的世界 XY，单位米，yaw_rad 绕世界 Z。clearances 各项含 id、minM、maxM，为外部测得的活动保留区。WIR 现有约束另由 SceneCheck 检验。

支承令牌绑定场景、宿主对象、实际网格摘要、构件叶路径与标高。按索引三角面计算水平朝上的覆盖并集。实物水平投影凸包必须落在选中面内，不许跨孔。按真实顶点调至面高，换算父链局部 TRS，拒绝不可表达的斜切。全局尺寸、碰撞与净空未通过则抛出 Invalid，薄面重叠不能证明无碰撞时保守拒绝。此处只验证几何接触，不证明力学稳定性。target 限本实例、同宿主的局改。变换、几何、槽位新建独立绑定，既有父子物件及共享资源不改。

外部网格使用 `wb.assetlib_bridge.ExternalAsset`，Mesh-1 的 externalRef 标识外部原件。ProjectFile.read 对 tool 为 external.gltf 的清单调用 `restore_asset(mesh, record)`。材质 externalPbr.maps 保留原通道、贴图 id、UV0 采样和色彩空间。资源跟踪须合并 `texture_ids(material)`。WIR、预览和平台导出接线由集成负责，字段和回执参见 MAS_TRACK_assetlib.md。search 每页 24 个结果，E 用 nextCursor 继续，游标仅对原任务和同一筛选结果有效。

### A03 场景循环与全库入口

应用可显式以 `Catalog(project).import_selection(root, manifest, sha256)` 导入本机受信清单。manifest 为相对 root 的文件名，必须匹配指定 SHA-256、AssetLibrarySelection-1、m、ENU。每项 path 都相对 root，逐项核验 record 摘要和预期 assetRef。A05 在全批校验通过后一次发布索引，失败可重试。导入不分配给模型。检索按全库筛选，不隐式加载其他项目。

```python
from wb.assetlib_scene import enrich
value, report = enrich(self, value, text)
if report["accepted"]:
    evidence = SceneCheck().run(value)
```

在 CreationFlow.execute 初建场景第一次 SceneCheck 之后、diff 和全局 F 之前调用。flow 须含 project 和 run，不接管 run.conclusion、候选或正式文件。支持关键字 task（当前活动 E，缺省按现有额度建立任务）、budget（默认 14，最多 24）、catalog（同项目）、target（仅已绑定外部实例）、clearances（世界米制活动保留区）。集成须在 WIR 完整支持外部来源和纹理后启用。无目录不创建文件或请求模型。

- 代理从真实 Scene.objects 发现可定位对象，无须先有房间路由。hosts 和 zones 每页 20 项，nextOffset 可继续。surfaces 允许按宿主、叶路径、路径子串、最小水平面积和偏移筛选。普通网格按实际分区，Components-1 按叶节点。每块相连的朝上水平面独立编号，返回世界范围、面积、孔数与标高。
- headroom 按 E 请求的高度带返回支承面上未被周边三角形包络投影或保留区覆盖的区域及潜在占用者。不证明实体净空，实际 place 必须重测。place 返回真实世界矩阵、接触间隙、附近最多八组分区或实例的包络距离、三角面和资源标识。SceneCheck 的完整实物验证优先于距离推测。
- E 自主决定查找、看图、拒绝、复用与修改。修改后只能重新试放。submit 时 Q 和 F 各自重读实例，接收试放证据和活动区域。视觉权限下 Q 另看源件和真实场景局部裁剪，周边对象仅显示基础色因子，不能用裁剪证明远处视线或场景全局一致。整场仍由集成全局 F 做最终复核。
- 通过时 report.accepted 为真，status 为 reviewed，placement 定位新实物，track 为 R 或 A。no_library、task_limit、budget、stop、kept、build_requested 均保持原 Scene 和空赛道。request_build 只交回 brief 和 reason，由集成另行调用上游建模并验证后再统计 G。外部局改从目标版本分叉，拒绝试稿不会移动旧实例的版本或改写兄弟。无效试稿可保留在项目库供审计。

### A03 选集扩展兼容

不改变清单格式。按编入应用的类别和中英词表从已存检索文本重建显示标签，兼容缺失 category 的早期索引。分类只按大类及其别名匹配，检索标签不作为材质证明。原始描述不转发，A05 将未收录类别汇总为其他。

## A04 · AssetDemand-1 设计阶段交接

应用为一个活动 E 创建 `DesignSession(run, task, text, catalog=None, value=None, clearances=())`。调用方从现有调度任务授权写域取得目标标识，初建前可传预留物件编号。一个会话可处理同一负责人多个目标。没有库时仍可自建或保持原计划。

```python
from wb.assetlib_design import DesignSession

session = DesignSession(run, task, original_text, catalog=catalog)
allowed = session.menu()
facts = session.read(agent_read_order)
receipt = session.execute(agent_demand, build=owner_build)
asset, images, materials, binding = session.output(receipt["id"])
session.bind(trial_scene)
surfaces = session.read(agent_surface_order)
attempt = session.place(receipt["id"], **agent_pose)
if attempt["verified"]:
    draft = session.candidate(attempt["id"])
```

各方法是可选能力。只在 materialized 后读取 output。例中 owner_build 是应用提供的可信建模回调，接收需求包并返回现有工具的真实 (Asset, slots)，如 compose 的 compile_group 结果中按目标取出的资产对。异步时不传 build，按 build_requested 的 id 从 session.packets 取得交接包；工具执行后用 session.receive(id, pair) 回传。未回传、失败、无新增网格或只有说明文字均不算完成自建。

- read 接受 tool、reason 及对应参数。初建前支持 search、inspect、具备视觉权限时的 look。绑定后另有 hosts、measure、surfaces、headroom、zones。不会登记选择、创建实例或改场景。look 经既有权限单独请求 Q。绑定的试建源发生变化须重新建会话，重新观察。
- 需求含 target、action、reason、quotes、assumptions、brief。quotes 逐项核对为原话子串，推测另列。keep 保留，reuse 直接复用，adapt 对独立实例改造，build 请求真实工具。两种外部动作另需已查看编号 selected 和逐项 reasons，adapt 增加 edit，build 可附应用工具 inputs。由应用控制工具清单及参数校验，模型不能提交文件路径或可执行函数。
- 交接包绑定协议、运行、任务编号及版本、项目基准、试建摘要、目标、完整需求、上次回执。改稿带 parent 引用本目标当前回执，失败与冲突保留在原任务。output 返回网格、图片资源、材质记录和来源元数据。实际自建需字节摘要、Mesh-1 与材质键通过，R/A/G 的 materialized 均只指取得实物。
- place 需 site 为已查询的支承编号、xy_m、yaw_rad、reason。首次调用前绑定场景。检查活动空间、宿主与实际支承、父链、全局碰撞和差异，只生成独立试稿。重试必须改变位置、支承或朝向。measurement 含世界范围、投影凸包面积、朝向和间隙。候选与旧稿按试放编号独立保留。复用外部件使用上游预留的新对象编号，禁止覆盖现有普通件。G 可替换本任务现有的独立简单网格，禁止覆盖复合件、配方或外部件。每次试放以所绑定的基础场景为准，多件合成须由上游重新装配并复验。没有替全局 F 或正式 WIR 提交的权限。

### 授权人单步决策与多件组合

session.turn(build=callback, capability=description) 仅请求当前 E 一笔操作，外层控制预算、停止与交付。可调用只读工具、design、place、combine、stop。session.combine(trial_ids, reason=reason) 只接收同一负责人的显式选稿，每目标一件。合并后重新检查支承依赖、世界变换、全部碰撞与净空。失败附冲突并保留单稿，成功按合成 id 取候选。全局复验、接收和正式保存仍由应用负责。

## A04 · ExistingView-1 · 已有场景的可见证据

保持 ExternalScene-1 入口 `enrich(flow, value, text, *, task=None, clearances=(), budget=14, catalog=None, target=None)`。集成复用现有调度器、已试建的世界 Scene 与项目自己的目录。无需调整 WIR 或共享工具表。未启用目录时仍直接返回 no_library，不触发 E 或 Q。启用后由 E 选择操作，未额外启用自动搜库或自动拍摄。测量用世界 ENU、米和平方米，朝向用弧度，相机水平视场用度，像素原点在左上。镜头不要求代表人可到达位置。

- `hosts` 只供定位。调用 `leaves` 时填 target 实例编号和 reason。每页 20 行，可直接给零基 offset，或用 nextOffset 继续。可按 contains 对路径做子串筛选，或给 near_m 三轴和 radius_m，按世界包络距点的下界筛选周边。路径按字典序，返回场景摘要、路径、实测世界范围与三角面数。复合件读取校验过的 Components-1 分区，平级实例回退为材质分区，分区不保证等于独立功能件。
- `scene_view` 接受 target、eye_m、aim_m、hfov_deg（15 至 110）、reason 和可选的准确叶路径 path。省略 path 只证实整体投影。每次重算世界变换并核对网格摘要，以实例编号与叶索引分区共同分配深度缓冲 ID。全场景实见与相同镜头下单独目标投影相交。返回目标版本、路径、画幅、轮廓采样、遮挡物前八名及图像摘要。visibility 区分 not_projected、occluded、partial、visible。支承抽样检查最低顶点与朝上水平三角面，容差 1e-6 m，最多列 12 项，不能证明力学稳定。
- 有可见像素、视觉权限且调度器不会附加 approvedChanges 时，Q 仅接收几何基础色实景与同机位亮区、轮廓统计及调度器基础标识。Q 不接收原话、E 理由、物件名称、实例编号或叶路径。返回 outline、features 和 unknown。status=observed 只表示有本视角 Q 报告。不可见、无权或无法匿名时 status=unconfirmed。文字只作观察数据。800×480，不透明、背面剔除、近裁剪 0.17 m，全景最多 150 万三角面，未渲染纹理、透明或发光。不可用图上看不见推断场景不存在该功能，不能代替通行测量、来源校验或全局验收。
- E 可换机位、搜库、改造、请求上游建模或保留。searchStatus 区分 unavailable、not_searched、matches、no_match_for_query。只计 E 成功调用的 search，含分页。lastSearch 只反映末次筛选。每步记录完整事件，后续上下文和回执保留最近三次观察摘要。keep 或 stop 的 verification 固定为 unconfirmed，accepted=false，无赛道。原始理由只留在事件中，不把猜测写入结论。request_build 仍只请求建模。实例观察与最终试放 Q/F 分开记账。

### AssetDemand-1 的分稿复查

绑定试建场景后，DesignSession.read 和 turn 另开放 leaves 与 scene_view。无资产库也可观察。初建前的检索页、已查候选和查询记录沿用到绑定后的会话。keep 的回执始终保留 verification=unconfirmed。试建产物只在应用完成上游回传和实测后才可查看。

调用 hosts、measure、leaves 或 scene_view 时，E 可显式增加 draft，取本会话中几何检查通过的单件试放或组合稿编号。省略时只看基础场景。回执附稿号和场景摘要，draftEvidence 与基础场景 existingEvidence 独立。失败稿、外部任务稿、已变场景均拒绝。支承编号和净空测量只对基础场景开放，使用另一稿的支承面须由上游以该稿为新基准重新绑定。观察不会改选稿、创建实例或代替全局 Q/F。

## A05 · AssetTools-1.2 · 大库发现与分词纠错

仍使用 AssetSource-1、AssetLibrarySelection-1 与项目 AssetCatalog-1。源 glTF 是右手 Y 上、米制。目录返回世界 ENU 轴序的米制外廓。来件均须符合原静态网格、贴图、资源和声明校验。选集上限 1000 项和 4 MiB，单项 record.json 上限 256 KiB。选集只列已通过条目。status 可省略或填 verified，其他值、quarantined=true 均阻止发布。应用按来源清单的字节摘要和 assetRef 二次核验。未对外部授权或作者身份作线上认证。

### 批量和维护

`Catalog(project).import_selection(root, manifest, sha256)` 分件解码与暂存不可变内容，最后一次原子发布索引。中断不改变原索引，可能留下未索引内容寻址文件。再次导入时仍核验文件，来源冲突不覆盖。整库只缓存已验项目索引，同一 Catalog 对象按文件身份、大小和修改时间识别替换。未选条目的模型、图片不因检索而读取。早期索引缺分类时需一次读取原清单。应用只需一个条目判断是否启用时，可用 `catalog.search(limit=1)["total"]`。保持旧 API 的无 limit 全量元数据返回。

`catalog.reindex()` 显式重读既有原件，为旧索引补测。升级前缺失的等级记 unrated，来源类别记 unclassified，未测项不声称满足贴图筛选。`catalog.quarantine(ref, reason)` 仅供本地维护方调用。隔离后浏览、检索、分词示例、既有句柄再检查、复用与重新导入均不能使用。不会自动撤销已经写入 WIR 的实物。记录已通过的选集不会自动移除索引中其他条目，精确复现实验需独立项目。

### AssetProfile-1 的判据

- 原始文件共享按 SHA256，源模型引用仍由 glTF 路径与文件摘要表产生。geometrySHA256 从展开后的实测三角网计算，以三轴最小角为原点、1 微米量化，对每个三角面的顶点及面集合排序。忽略枢轴平移、索引顺序、绕序、UV 接缝、图元拆分与材质差异。保留尺度、旋转、三角剖分和重复面数量。此为几何相同线索，量化可能合并微小差异，不能检测所有相似形体。
- `catalog.audit()` 返回可用原件计数、技术等级计数、已测几何组数、重复组各自引用、隔离列表及改造版本数。相同几何的外观变体按独立来源保留，不能自动选代表件。search 仅返回原件，sameGeometryInResults 表示同一筛选集中的同形件数，geometry 可按摘要展开。改造历史按 `catalog.variants(ref, offset=0)` 分页独立查看，每页 24 个版本，沿用 resolve(instance, version) 取实物。
- 贴图覆盖仅统计实网格引用槽，逐槽核对 UV0、绑定及图片解码尺寸。A 表示所有使用槽的基础色、金属粗糙度和法线图短边均至少 1024 px。B 表示每槽基础色短边均至少 512 px，未达到 A。其他已通过来源检查的件为 C。等级不评价风格化、面密度、美感或适用性。require_maps 表示已用槽的通道并集，baseColor、normal、roughness 等简写按 glTF 通道规范化，粗糙度对应 metallicRoughnessTexture 的绿通道。不能推断贴图内容具有有效细节。
- 大类取自来源记录的 category，双语词表和同义词用于导航。标题与标签为检索线索，不转发自由文本。provider 按来源 URL 受控映射为 polyhaven、kenney 或 other。原始来源记录和证据仍用 provenance 在本地查验。

### 代理调用

初建前 DesignSession.read、场景 enrich 及独立 AssetTools.call 可用同一组只读操作。每次填写 tool、reason 及参数。

1. browse 展示当前筛选下双语类别、来源计数、等级与判据、已测几何组数及标签。标签按 offset 与 nextOffset 分页，每页 32 条。
2. search 的 query 按多词交集处理，空串可浏览。可用 category、provider、grade、min_size_m、max_size_m、max_triangles、require_maps、geometry。每页 24 项，可用 offset 任意跳页或只给 cursor 延续任务内快照。编号只在当前会话有效。结果顺序按内容引用，未评分或选择。
3. 非空查询严格命中为零时，hits 保持空，原查询在 diagnosis.originalQuery。groups 给出各词 index、term、count、status 与示例编号。matched 表示该词在当前条件中有匹配，filtered 表示仅在筛选范围外有该词，unrecognized 表示可用库中无该词。partialExamples 每组最多两个、全次最多 16 个不同候选，单列 match=partial 和 matchedIndices，保留全部非文本条件。E 可查看指定候选、拒用或执行 `{"tool":"search","split":"q1","indices":[1,3],"reason":"核对同一物件所需的两个属性"}`。split 只引用当前会话的诊断，沿用原筛选，不能夹带修改筛选的参数。拆分只由 E 发起。
4. inspect 重开对应实物并复核几何和贴图，look 按 E 的视点请求 Q 观察。decide 逐件记录拒绝或采用依据。全部拒绝后清空当前比较集，审计保留。局改、试放、收回和正式复验规则不变。

## A06 · AssetTools-1.3 · 查询交接、复验与撤销

现有入口继续在同一活动 E 和同一项目 Catalog 上先调用 `session.read(order)`，试建后仅一次 `session.bind(value)`，继续使用 `session.reader.context()` 和 `session.reader.call(order)`。交接保留初建前的查询、分页游标、分词编号、候选编号、实物量测与已看的图片摘要。只传递查询和证据，不把候选自动转为场景选择。会话内有效，不支持跨进程续跑。原有 ENU 米制与弧度、图片像素、WIR 源文件规则不变。

- discovery.recent 给最近三笔查询的 searchId、原查询、命中数、有效候选、词项计数和下一页游标。discovery.measured 与 seen 分别记实物复核和 Q 看图。调用 `{"tool":"recall","search_id":"q1","reason":"核对前次筛选与观察"}` 可回看指定历史页，historical=true。历史数量只描述当时的检索。沿用 split 和 indices 可主动二次查询，不改变原硬筛选。原场景证据仍须 scene_view，候选照片不证明已经放入场景。
- 切换时只重开已量测候选的模型和贴图。按源记录摘要、实物摘要和当前有效性剔除过期项。编号不再分配给别件，失效记录显示在 expired 和 expiryReasons。看图、选择、复用及送审均有独立校验。对仅搜索过的条目继续懒加载。无硬性看图或采纳要求。看图所需匿名条件不满足时不能把既有修改指令附给候选 Q。
- look 针对原件。look_current 接受 view 和 reason，针对当前实例精确版本请求 Q。currentVisual 只返回当前版本的视图。修改或撤销后清除旧量测和试放，需再次 observe 或 place 方可送审。最终 Q/F 仍重开实物独立复核。
- `catalog.undo(instance, base, fork=False)` 及工具 undo 只撤销上一笔有效局改。检查当前版本后沿父版本或分叉来源寻找前稿。连续撤销越过已恢复的步骤，到初始复用后停止。复原尺寸、等比记录与槽位修改，逐文件对比前稿和复原稿，并核对重测结果，再追加带 restoredFrom 的 A 版本。已存在的场景目标首次改动或撤销使用 fork=True，保留原实例和兄弟实例。版本恢复不等同于回写 WIR 或撤销主项目提交。
- 陈列用品的通用双语类目为 display、props，扩充书籍、指示牌、书写板等词汇。标签不证明具体文字、用途或交互能力。

## A07 · AssetMount-1 可选本地只读库

宿主在进程内提供独立的库项目根目录及发布时核准的 `library/assetlib-v1/catalog.json` 文件字节 SHA256。不得用现场读取到的摘要自行批准替换。来源清单的摘要不能代替索引摘要。沿用项目 WIR、ENU 米与弧度、原始 glTF 米与 Y 向上、AssetProfile-1 和原有本地项目格式。

```python
from wb.assetlib_mount import ReadOnlyLibrary
from wb.assetlib_catalog import Catalog

shared = ReadOnlyLibrary(library_project_root, index_sha256)
catalog_a = Catalog(project_a, library=shared)
catalog_b = Catalog(project_b, library=shared)
# 仅重开本项目已提取的资产
offline_a = Catalog(project_a)
```

- 已配置的宿主向 DesignSession 和 enrich 传同一 `catalog=...`，单项入口 `run_asset_task(project, run, text, library=shared)`。省略挂接时保留原行为。集成若在 discover、integrate 按本地索引文件是否存在提前返回，应同时接受已核准的显式挂接。无库、无本地索引时仍允许普通生成。路径、凭据及文件地址均不得进入模型工具参数、输出或 WIR。
- 只接受独立的本机库根，拒绝目录嵌套、同项目身份及索引超 32 MiB。挂接只读有效的来源条目，不传递选择或派生实例。列表合并按引用去重，本地隔离优先，来源记录冲突拒绝。browse 是可用集合，audit 是本地项目。挂接时与后续访问重验索引，实物按需验证原始声明、分类、摘要、网格和贴图。缺失或替换时报错，不静默切换来源。挂接无源库写操作，文件系统权限由宿主管理。
- search、inspect 和 decide 不提取原件。decide 只写选择理由及溯源摘要。reuse 在本地保存选中项的原始记录与完整文件，不跨项目硬链接，校验后提交项目索引。此后可脱离挂接，项目内重开、修改、撤销、重新测量。带走项目需保留项目内 library 子树。断开后不能继续使用尚未提取的候选或自动感知发布端撤销。
- 提取边界为 reuse。未入场的试用件也可留在本地，写入中断可能留下未引用文件，本版不自动清理。共享库不接收修改。正式场景仍以 WIR 为准。

## A08 · AssetCompare-1 同尺度主体对照

已绑定场景且 inspect 后，可通过 PlacementTools.call 或 DesignSession.read 自主调用 compare。填 reason、target 为原稿对象 ID、可选 path 为 leaves 的完整叶路径、view 为 front / side / top / iso。原件对照另填 candidate 和 yaw_rad。试放后以 trial_scene=trial.scene 代替这两项，DesignSession.read 的单件试稿使用 trial_id。改造或移动后使用新的试放标识。保留、拒绝、继续查找均由 E 判断。

两图世界 ENU 米，水平转角为弧度，完整父链参与坐标变换。按索引三角面世界包络底心平移对齐。共同正投影 800×480 px，固定方向、底心像素和每米像素数。可选 span_m 固定共同宽度用于前后复验，裁边会拒绝，省略时每对自动取景。原件旋转后只测量，无场景路径。入场试稿绑定 scene、target、网格 ID、索引范围、版本和来源。按相同参数与版本重做核对 pairId、两幅 pngSHA256 和轮廓。pairId 不含自由文本观察。

仅基础色、背面剔除、无场景遮挡。匿名 Q 只看图和方向，图序为原稿、备选。无视觉或任一无投影时仅报告量测。isolatedComparisonHistory 为最近三笔历史，不计入 existingEvidence，无法证明已读文字、支承、材质或实际可见性。纹理另查 look 或 look_current，实景另查 scene_view。最终验收仍由集成方独立 Q/F 进行。

## A09 · AssetNavigation-1 与 AssetCompare-1 补证

- enrich 按预算自动传入 `PlacementTools.call(order, remaining_after=...)`。独立调用可省略，未提供的预算记为 null。hosts、zones、leaves、surfaces 有效页新增 navigation。按场景摘要、工具、规范筛选和总数分组，忽略 reason 与参数顺序。contains 匹配不区分大小写，空串与省略等价。数字筛选的整型和浮点等值归一。未通过校验的请求不计已读或重复，不影响纠错重试。
- rangeHalfOpen 和 seenRangesHalfOpen 是从零计、左闭右开区间，newCount 为页内新增条数。firstUnseenOffset 为首个未读条目，读完是 null。nextOffset 仍仅指相邻页。noProgress 为真时仍返回原页，给出按当前工具能力可选的分页、收窄、观察、查库或停止方式，允许有据复查。remainingAfter 表示完成本次调用后的剩余轮次。下一轮 context.navigation 与最终回执提供最近三组范围及累计无进展次数。不同场景分别统计。不替 E 选择操作或臆测停滞原因。
- 对照两侧另报 pixels、subjectSizePx、frameFraction，与 camera.imageSizePx 对读。仅代表孤立投影像素。小图无法分辨的功能、字符和材质仍然未知。历史只留编号、基准、范围、路径及像素用于追溯，禁止把旧观察当作新版本结论。试放再核对最新修订。撤销后即使图片完全相同也需用新版本重新试放和对照。

## A10 · AssetTools-1.4 / AssetFilters-1 单轴筛选热修

search 与 browse 沿用 ENU 米制。min_size_m、max_size_m 可传原有 [x,y,z] 或非空对象如 `{"z":1.35}`，只约束写明的轴。轴名大小写等价，拒绝重名、未知轴、非法值和同轴上下界倒置。对象中未列轴不参与筛选。cursor 为 null 视为未翻页，仍需 query 或有效拆词操作。category 取 browse.categories 的受控类目或别名。具体品名可由 E 放入 query。失败一次汇总字段更正说明，不清除已有候选，不自动更改要求。

browse 的 mapKeys、mapAliases 和 mapCoverage 说明 glTF 槽位贴图键、大小写无关别名和通道。require_maps 要求每个指定键在实用材质槽位并集中出现。roughness 指金属粗糙度贴图 G 通道，metallic 对应 B。全槽覆盖另查 quality.allSlotsMinPx。严格相交为零保留零命中，diagnosis.strictBeforeFilters 和 groups[].beforeFilters 仅计数。count、retainedFraction 和部分示例沿用全部非文本约束，拆词后的查询也不放宽。重复无效筛选提示修正，重复有效页在 discovery.recent 标注 repeatOf。

## A11 · LocalAssets-1 已分派 E 的可选工具

```python
from wb.assetlib_local import GUIDE, LocalAssets
local = LocalAssets(run, task, target=target, catalog=catalog, size_m=size_m, purpose=purpose)
context = local.context()
response = local.call(order)
# 试建后按需绑定一次，再用同一接口读取、试放与修订
baseline = local.bind(value)
```

只在宿主为当前已授权目标建立一次对象。catalog 是本项目 Catalog，可显式挂接 A07。缺库可传 None。size_m 为可选 ENU 米制三轴参照，purpose 为可选用途说明。传入 GUIDE、context、实际工具反馈至已有 E，上游保留模型调用、预算、角色及验收权。菜单随阶段变化，非法输入抛 Invalid 供 E 纠错。仅主动看图请求使用原匿名 Q 通路。有附带修改指令时不启用匿名候选看图。不创建或结束调度任务。

- 复用现有 search/split/recall/inspect/look/decide/reuse/revise/undo/observe/look_current。用途和参考尺寸不隐式转成硬筛选。inspect.limits 与 context.measurements 给尺寸差、等比可选轴、独立缩放可用性、已用槽贴图及可改因子。保留原始贴图、网格、许可。选中或拒绝均要求逐项依据。局部工具无正式提交权。
- 绑定场景重新校验实物、索引和选中版本。支持 compare、surfaces、headroom、place 等。place 在副本新增当前写域目标，拒绝覆盖同 ID 既有构件。局部虚拟任务可交回独立实物，不能借此取得父件写权。相邻对象只读。正式 WIR 写入与既有对象替换由上游按写域处理。
- 调用 observe 或成功 place 后，宿主用 `packet=local.handoff()` 获取候选、来源摘要、当前修订、图片摘要与量测。在同一活动任务内使用 `local.output(packet["token"])` 取外部网格、纹理、材质和溯源元组。仅宿主接收，禁止把原始来源地址交给模型。试放后可调用 `local.trial(token)` 取场景副本及 `local.feedback(token, reason)` 回传有据意见。版本、场景、授权、选中项或观察变化时重新获取回执。不得把回执作为最终通过。候选、查询、分页和支承编号限定在当前局部会话，禁止跨目标复用。

## A12 · AssetContact-1 薄面拒判诊断

仅处理 SceneCheck 明确返回薄面干涉无法判定的试放。仍抛出 Invalid 子类 UnverifiedContact，detail 是失败的试放记录，accepted 恒为 false。enrich 返回 last.contact，DesignSession.place 将记录放在 conflict，LocalAssets.context 提供当前版本最近的 contact。复查或调整支承、位置、朝向、物件均由 E 自主决定，必须重新试放。无新提交路径。

根局部系下裁剪重叠包络和封闭邻件，注明 rootId。按真实三角面顶点或重心并在点周围验证半宽 1 μm 的小立方体完全处于实体内部，才报 surfaceInsideSolid，给出世界 ENU 米坐标和面号。boundsOnly 表示只有边界容差带或保守包络重叠，未能证明穿插。unresolved 表示薄面、采样或资源预算不足。世界底部高差和 1 μm 带内的顶点数不证明稳定。只诊断当前试件，最多 50 万面、8 个邻件、每邻件 30 万面 128 个闭合部件。局部投影或抽样不能证明整体无碰撞。

## A13 · AssetTools-1.5 预算与显式复用

- `wb.assetlib_tools.DEFAULT_ASSET_BUDGET = 22`。run_asset_task、enrich、LocalAssets 统一默认值，显式 budget 仍为 1–24 的整数。每笔 E 工具操作计一轮，含参数错误与补交。提前停止合法。视觉与独立 Q/F 仍走宿主原角色和额度。局部宿主通过 LocalAssets(..., budget=...) 指定，context(remaining=...) 与 call(..., remaining_after=...) 可按宿主余量收紧，不能追加。局部宿主取回执不需要再调用 E。
- 每轮 reviewBudget 给出 remainingIncludingThisTurn、minimum、steps、stepwise、spare 与 destination，表示在可找到合适件、各步骤成功时的操作下界。场景计入获取支承和试放。局部入口仅计算至可交接当前实物，正式送审由上游负责。负余量提示当前轮数不足，仍可拒绝、停止或进行授权内的局部操作。
- 新增 `decide_reuse`，仅允许明确的 selected 已查看编号及完整 reasons。重用 decide、reuse、observe 的逐项校验与独立实例重开。返回 revision、actual、submitted=false，不能隐式送审。全拒仍用 decide 的 selected=null。逐步操作原样保留。修改后必须重新量测或试放再显式 submit，独立 Q/F 均通过才能采纳。
- look 仅漏写合法单行理由时在 pendingLook 保留已验证候选与角度。自选 retry_look 只填 reason 可补交，或改写 look。不会自动请求图片。候选失效、重新选择或新看图请求取消旧补交。已有宿主 session 的身份、授权、场景及试放稿隔离继续有效。

### A13 宿主只读试稿兼容

宿主可提供只有 offer 和 report 的只读试稿。查菜单、浏览实例不会清除它，无当前选择及对应复测时不可 submit。当前选择撤销授权、局改、撤销修改或重新选择仍令该试放稿失效。已有 session 需要传同一个 run、task、catalog、text 和 clearances。共享流程若显式分配预查与场景阶段总额度，应使用 DEFAULT_ASSET_BUDGET 减去已用预查步数，保留显式基准额度。

## A14 · AssetTools-1.6 / SourceNodes-1 只读源节点观察

沿用 AssetTools.call、LocalAssets.call 或 DesignSession.read，均由 E 自主选用并给单行 reason，不额外创建任务。inspect 实测原件后可用下列工具。

- nodes 传候选 id 和可选 offset，每页 20 项。源 glTF 单场景按 DFS 顺序，path 为从根起的零基节点索引数组，parentPath 为空表示根节点。mesh 指向原始网格编号。ownPrimitives 只计自身，大小、面数、槽位按完整子树统计。不使用名称、连通性或分离距离推断物件。
- measure_nodes 传上一步的 source、paths 和 scope。一次选同来源已列出的 1 至 64 条完整路径，own 取每个节点自身整张网格，subtree 取完整子树。空几何、重复或重叠子树均拒绝。不同节点共用网格时仍按各自父链变换绘制。返回 selection、父原件 parentRef、来源记录和 glTF 摘要、图元区间、槽位及贴图引用、图像摘要、世界边界、尺寸与三角面数。图元区间左闭右开。矩阵为列主序，局部 glTF 右手 Y 向上转至原件世界 ENU 米，未放入 WIR。
- look_nodes 由有视觉权限的 E 传 selection 和 view，角度可选 iso、front、side、top。匿名 Q 只接收方向和实物近景。512×512 正投影，按实际索引引用的顶点取景，保留所选节点相对位置与 UV0 基础色。隔离投影不证明独立功能或实景可见性。未模拟完整 PBR、透明、碰撞和支承。
- source 和 selection 限当前会话，原始文件和摘要在使用时重验，视觉返回后复核。nodeEvidence 只存源选区，允许同一活动任务在 bind 时继承。全拒、隔离、源损坏或任务失效后不能沿用旧证据。选择编号不能充当整件候选。此版 decide/reuse 只针对父原件，无分件入库或改写。

## A15 · AssetTools-1.7 / NodeBranch-1 可逆节点分支

原件为静态 glTF 2.0，右手 Y 向上，单位米。节点近景、量测和分支尺寸为原件 ENU 米，试放才给出 WIR 世界姿态。源路径始终以封存父原件为准，派生文件的节点编号可变化。WIR 为场景源数据。此处只产生项目版本、可复验试稿和独立 glTF 副本。

1. 沿用 A14 观察。E 明确选中父原件并对每个已查看候选给理由后，decide_reuse 或 decide 后 reuse 得到独立 R。不得把 nodeEvidence、节点标签或路径当作整件选择。DesignSession.read 只读权限不变。
2. 只有当前 R 与本会话已量测选区同源时，AssetTools、LocalAssets 或新增试放才提供 `{"tool":"branch_nodes","selection":"<measure_nodes.selection>","reason":"<选择依据>"}`。一次消耗一步。拒绝跨会话、已过期或失效来源、全图元空改和重复路径。不得从已有场景目标直接换件。E 可以继续用整件，也可拒绝或停止。
3. 宿主内部 Catalog.branch_nodes(instance, base, measurement=完整内部量测, reason=依据) 取项目锁重验当前版本、原件摘要和实测。不向 E 暴露此底层方法或接收其伪造量测。新 A 以 forkOf 追溯原 R，nodeSelection 保存路径、范围、原槽位、父引用、来源与 glTF 摘要、选区令牌及理由摘要。理由原文由工具调用记录保存。原型库和检索目录不新增分件，不覆盖原 R。
4. 从原文件重建所选完整网格和父变换，按索引重排所需顶点并复核面、槽位、坐标、法线、UV0。保留原材质编号、PBR、图像和采样器，可能包含未绑定槽位及纹理。observe 的 quality.usedSlots 与贴图等级只计实际绘制的槽。组内间距和源枢轴保持不变，不自动补底、拼合或居中。尺寸修改用分支本身作基准，改材质只收绑定槽。undo 以追加版本逐步恢复，回到整件几何后仍保留 A 历史。
5. 分支、修改和撤销使旧试放、当前版本复测和交接令牌失效。重新 observe 或 place 复测后方可交接。LocalAssets.handoff 分列原件 candidateViews、精确匹配该选区的 sourceNodeViews、实际修订 revisionViews，当前版本仍须独立复核。只有宿主可用 output(token) 取实物。试放继续受支承、净空和 SceneCheck 限制。只读预览、试放及本地导出均不能证明已送审或已交付。
