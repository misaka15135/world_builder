# 需求、模型、实现与验收对照

C2.120 · WB-Course 1.0 · WIR-C2 · 右手 ENU · 米、弧度。下表引用代表性检查，单个检查只覆盖该项的部分条件。现场验收见各 AT 项。

| 要求 | 名称 | 用例 | 主责 | 实现入口 | 自动检查 | 验收 |
|---|---|---|---|---|---|---|
| R01 | 配置与检测 | UC01 | 身份与会话 | [wb/application/settings.py](../../wb/application/settings.py) | `tests/system/test_http.py::test_probe_authorization_and_projection` | [AT01](#at01) |
| R02 | 创建与打开项目 | UC02 | 项目与版本 | [wb/application/projects.py](../../wb/application/projects.py) | `tests/system/test_http.py::test_concurrent_switches_expose_whole_snapshots` | [AT02](#at02) |
| R03 | 预览与选择 | UC03 | 前端工作台 | [ui/scene-index.js](../../ui/scene-index.js) | `tests/test_c2.py::test_projection_and_transform` | [AT03](#at03) |
| R04 | 决定候选 | UC04 | 项目与版本 | [wb/project.py](../../wb/project.py) | `tests/acceptance/test_creator.py::test_edit_accept_reopen_export` | [AT04](#at04) |
| R05 | 管理与检索资料 | UC05 | 资产、知识与技能资源 | [wb/application/knowledge.py](../../wb/application/knowledge.py) | `tests/system/test_http.py::test_projects_knowledge_and_draft` | [AT05](#at05) |
| R06 | 验证技能 | UC06 | MAS 与任务 | [wb/study.py](../../wb/study.py) | `tests/test_c2.py::test_failed_trial_and_disabled_skill` | [AT06](#at06) |
| R07 | 生成场景 | UC07 | MAS 与任务 | [wb/creation.py](../../wb/creation.py) | `tests/test_c2.py::test_full_replay` | [AT07](#at07) |
| R08 | 局部修改 | UC08 | 场景建模与校验 | [wb/scene.py](../../wb/scene.py) | `tests/test_composition.py::test_family_edit_is_atomic_and_scoped` | [AT08](#at08) |
| R09 | 预览与登记资产 | UC09 | 资产、知识与技能资源 | [wb/application/assets.py](../../wb/application/assets.py) | `tests/system/test_http.py::test_catalog_preview_and_stale_sources` | [AT09](#at09) |
| R10 | 导出正式场景 | UC10 | 导出与交付 | [wb/application/delivery.py](../../wb/application/delivery.py) | `tests/acceptance/test_creator.py::test_edit_accept_reopen_export` | [AT10](#at10) |
| R11 | 接入共享库 | UC11 | 资产、知识与技能资源 | [wb/asset_source_settings.py](../../wb/asset_source_settings.py) | `tests/test_mas_assetlib_mount.py::test_mounted_discovery_and_materialization_without_source_writes` | [AT11](#at11) |
| R12 | 分室试建与复核 | UC12 | 场景建模与校验 | [wb/storey_studio.py](../../wb/storey_studio.py) | `tests/test_storey_studio.py::test_veto_keeps_the_exact_original` | [AT12](#at12) |
| R13 | 登录与会话 | UC13 | 身份与会话 | [wb/application/identity.py](../../wb/application/identity.py) | `tests/system/test_studio_http.py::test_anonymous_origin_rotation_and_revocation` | [AT13](#at13) |
| R14 | 列出与打开共享项目 | UC14 | 项目与版本 | [wb/application/studio_projects.py](../../wb/application/studio_projects.py) | `tests/system/test_studio_http.py::test_one_writer_isolated_candidate_and_formal_refresh` | [AT14](#at14) |
| R15 | 取得与释放编辑权 | UC15 | 项目与版本 | [wb/application/studio.py](../../wb/application/studio.py) | `tests/acceptance/test_studio_handoff.py::test_two_accounts_from_model_plan_to_delivery` | [AT15](#at15) |
| R16 | 迁入与迁出 WIR | UC16 | 项目与版本 | [wb/application/studio_projects.py](../../wb/application/studio_projects.py) | `tests/system/test_studio_http.py::test_formal_package_and_scoped_downloads` | [AT16](#at16) |
| R17 | 维护账号与部署 | UC17 | 身份与会话 | [wb/studio_server.py](../../wb/studio_server.py) | `tests/unit/test_studio.py::test_account_maintenance_and_canonical_name` | [AT17](#at17) |
| R18 | 任务确认、停止与恢复 | UC18 | MAS 与任务 | [wb/application/jobs.py](../../wb/application/jobs.py) | `tests/acceptance/test_studio_handoff.py::test_two_accounts_from_model_plan_to_delivery` | [AT18](#at18) |
| R19 | 园区建筑和座位复核 | UC19 | 场景建模与校验 | [wb/seating_layout.py](../../wb/seating_layout.py) | `tests/test_seating_layout.py::test_front_clearance_view_and_individual_access` | [AT19](#at19) |
| R20 | 跨项目复用资源 | UC20 | 资产、知识与技能资源 | [wb/application/studio_resources.py](../../wb/application/studio_resources.py) | `tests/test_studio_resources.py::test_named_asset_reuse_is_an_independent_wir_copy` | [AT20](#at20) |
| N01 | 场景一致性 | UC02 | 项目与版本 | [wb/project.py](../../wb/project.py) | `tests/test_c2.py::test_loading` | [AT02](#at02) |
| N02 | 修改隔离 | UC08 | 场景建模与校验 | [wb/scene.py](../../wb/scene.py) | `tests/test_c2.py::test_scope` | [AT08](#at08) |
| N03 | 技能可信 | UC06 | MAS 与任务 | [wb/study.py](../../wb/study.py) | `tests/test_c2.py::test_full_replay` | [AT06](#at06) |
| N04 | 交付保真 | UC10 | 导出与交付 | [wb/obj.py](../../wb/obj.py) | `tests/test_c2.py::test_glb` | [AT10](#at10) |
| N05 | 授权与隐私 | UC01 | 身份与会话 | [wb/model.py](../../wb/model.py) | `tests/unit/test_services.py::test_provider_credential_isolation` | [AT01](#at01) |
| N06 | 执行边界 | UC07 | MAS 与任务 | [wb/tasks.py](../../wb/tasks.py) | `tests/test_c2.py::test_late_and_limits` | [AT07](#at07) |
| N07 | 交互性能 | UC03 | 前端工作台 | [ui/preview.js](../../ui/preview.js) | `tools/workbench_bench.py --fly` | [AT03](#at03) |
| N08 | 受限运行 | UC10 | 导出与交付 | [wb/export.py](../../wb/export.py) | `tests/system/test_http.py::test_catalog_preview_and_stale_sources` | [AT10](#at10) |
| N09 | 显示独立 | UC03 | 前端工作台 | [wb/application/view.py](../../wb/application/view.py) | `tools/ui_check.py` | [AT03](#at03) |
| N10 | 本机会话 | UC01 | 身份与会话 | [wb/http/api.py](../../wb/http/api.py) | `tests/system/test_http.py::test_http_boundary` | [AT01](#at01) |
| N11 | 可维护性 | UC02 | 项目与版本 | [wb/application/workbench.py](../../wb/application/workbench.py) | `tests/unit/test_services.py::test_layer_dependencies` | [AT02](#at02) |
| N12 | 身份、会话和凭据隔离 | UC13 | 身份与会话 | [wb/application/identity.py](../../wb/application/identity.py) | `tests/system/test_studio_http.py::test_shared_resources_and_user_credentials` | [AT13](#at13) |
| N13 | 单写并发及只读一致性 | UC15 | 项目与版本 | [wb/application/studio.py](../../wb/application/studio.py) | `tests/system/test_studio_http.py::test_one_writer_isolated_candidate_and_formal_refresh` | [AT15](#at15) |
| N14 | WIR ZIP 可迁移与导入完整性 | UC16 | 项目与版本 | [wb/application/studio_projects.py](../../wb/application/studio_projects.py) | `tests/unit/test_studio.py::test_failed_import_is_invisible` | [AT16](#at16) |
| N15 | 任务中断恢复与幂等 | UC18 | MAS 与任务 | [wb/application/jobs.py](../../wb/application/jobs.py) | `tests/acceptance/test_studio_handoff.py::test_two_accounts_from_model_plan_to_delivery` | [AT18](#at18) |
| N16 | 园区空间可用性与座位复核 | UC19 | 场景建模与校验 | [wb/seating.py](../../wb/seating.py) | `tests/test_seating.py::test_measurement_counts_only_actual_components_in_the_matching_room` | [AT19](#at19) |

## 现场走查记录

执行时将日期、设备、参与者、项目修订、预期、实际、证据路径和通过或退回结论另存到本次验收单。以下为验收设计，不表示签收。

### AT01

**配置与检测**　两账号各对两个服务域检测。检查四个不同的凭据引用，浏览器状态和导出报告不得包含任何测试密钥。

**反例**　误把个人临时网关当作工作室允许的服务时，先核对域名，再由维护者登记。拒绝发生在密钥入库之前。

**判定**　检测成功只证明对应模型在本次请求中的行为。换域后不得携带旧密钥，图像权限须同时有文字许可。

### AT02

**创建与打开项目**　建立空项目检查第零版，再两次复制同一示例。比较初始摘要，验证改动只发生在一个副本。

**反例**　若目标工程缺一个纹理文件，记录损坏资源并保留当前工作区。重新取得完整副本后再打开。

**判定**　不能把目录同名、工程标识相同和同一工作室实例混为一谈。读取失败不得撤销旧选择。

### AT03

**预览与选择**　连续切换两个同名房间、返回整层、关闭再启用预览。对比修订摘要、选区与属性中的外窗关联。

**反例**　同层两间房都叫普通教室时，按名称复用会把第一间的窗和座位挂到第二间。按房间路径重新查找。

**判定**　增量投影中的复用标记只指向浏览器已持有的相同资源。相机改变无需写回源场景。

### AT04

**决定候选**　分别提交错误修订与正确修订，再重发同一确认。观察正式版只增加一次，旁观账号只看到已提交版本。

**反例**　浏览器回退刷新了旧差异页，此时新候选已完成。拒绝旧号，展示新候选并让编辑者重新判断。

**判定**　提交以前再次读取磁盘基准。一次接受的应答丢失后，仅相同候选的已提交结果可按现有幂等规则确认。

### AT05

**管理与检索资料**　甲导入不外发的手册，乙跨项目检索成功。以仅外发模式复查应无该命中，删除后再查索引。

**反例**　将同名手册改为不同文本后，旧命中不能作为新版本的证据。重做查询并检查已失效引用。

**判定**　内网成员可见的文档仍可禁止模型引用。网页搜索许可属于当前工作区，不能从另一个成员的设置推导。

### AT06

**验证技能**　选择失败试做与已停用组合，核对可用列表和登记条件。检查成功试样可追到证据且不改项目修订。

**反例**　生成试样期间另一名成员停用了技能。迟到的成功结果不得无意把停用状态重置为启用。

**判定**　模型给出的工具名必须映射已登记能力。验证结果只在本次支持参数和构件版本内有效。

### AT07

**生成场景**　以简单场景描述启动，观察草案、授权和结果。拒绝草案，确认没有正式写入；重新执行并核对生成对象和模型调用记录。

**反例**　生成大型园区时某栋楼超出分配范围。返回已完成与冲突对象，按可恢复决定修改分配，禁止写入无效正式版。

**判定**　草案中自行补充的设计不同于用户硬约束。单个代理自评通过不能代替构造工具的实际回执。

### AT08

**局部修改**　在研究室选择第二盏环灯，仅调整半径。核对变更列表、两盏灯的资源引用以及正式稿在接受前后的差异。

**反例**　用户只指定第二盏灯，模型同时改动了第一盏。由级别独立的差异检查拒绝整个提议，保留原灯。

**判定**　源候选和组件路径共同确定修改起点。目标变化不会扩大对邻室、父对象或场景公共设置的权限。

### AT09

**预览与登记资产**　以长方体工具生成试样并登记一次。第二次直接登记应失败。另一项目可检索第一次登记的条目。

**反例**　在项目甲预览后切换到项目乙，继续点击旧登记按钮。旧样件应已失效，须重新预览。

**判定**　同时传入对象号与工具参数会使来源含糊。每次预览最多形成一个有效待登记对象，登记后不可重复使用。

### AT10

**导出正式场景**　对同一正式修订导出两种格式，核对报告来源、几何、坐标、面索引和摘要。换账号请求下载标识应失败。

**反例**　目标被另一程序更新或源摘要在编码期间改变时，放弃本次替换。网络下载丢失时先核对是否仍持有同一会话。

**判定**　导出时存在未接受候选，交付依据仍为已保存版本。GLB 保留的层级和材质不能当作 OBJ 的承诺。

### AT11

**接入共享库**　比较挂载前后原件摘要，使用其中一个对象创建副本，断开并重开工程，核对网格、比例和材质。

**反例**　库声明灯具存在而文件已被移走。禁止登记悬空引用，告知使用者重新查库或取消此项。

**判定**　挂载配置属于主机。客户端不能传绝对路径改变主机读入范围。复制时用条目和内容共同确认源。

### AT12

**分室试建与复核**　使用带凹口的公共建筑，逐层从入口走到房间，观察窗外光线与门扇位置。否决方案后比对原对象。

**反例**　内廊挡住主要入口或转角处楼梯越出外墙。应指出受影响楼层并允许放弃，保留原建筑。

**判定**　先由实体推导净区和开口，再检验提案。数量和用途有硬要求时不能通过悄悄删房或扩壳消除冲突。

### AT13

**登录与会话**　先以同一账号依次登录两次，验证第二次可访问原项目且第一次返回未认证。推进时钟，确认编辑权回收。

**反例**　同一账号在另一浏览器登录后，旧页面仍显示历史画面。服务器拒绝其下一次受保护请求，不能凭画面推定仍在线。

**判定**　票据只用于请求认证。账号重登后旧票据失效。空闲三十分钟或连续十二小时应终止票据的有效性。

### AT14

**列出与打开共享项目**　让两人打开同一项目，第一人构造候选，第二人刷新。对照提交前后对象、版本和候选字段。

**反例**　用户保有旧列表，点击时目标已被抢先占用。申请写入失败，须重新确认以只读方式打开，不得失去原项目。

**判定**　显示名不是存储地址。同名导入仍有不同编号。只读者看到的内容以正式修订为准，活动候选只由提交者持有。

### AT15

**取得与释放编辑权**　并发申请时记录两份响应及实际可写标志。构造待决候选后尝试交接，完成决定后再次申请。

**反例**　两人从同一空闲快照同时发起申请，只有一人成功。失败者仍可查看最新正式稿，不能提交旧决定。

**判定**　持有者判定依靠工作区身份。只有当前持有者可释放同一关系，切换失败应保留旧项目并撤销新增占用。

### AT16

**迁入与迁出 WIR**　把同一归档交给另一账号导入两次，对比内容摘要和项目号。分别修改其中一份，重开另外两份核实互不影响。

**反例**　归档内增加一个名称符合摘要规则但没有被清单引用的文件。拒绝登记，项目列表与原始文件保持不变。

**判定**　拒绝绝对路径、重复名、链接和未引用的附带文件。上传不超过 256 MiB，展开不超过 512 MiB，文件不超过 4096 个。

### AT17

**维护账号与部署**　使用临时数据根完成创建、停用、拒绝登录及重置。核对命令行没有密码参数，再以测试证书核对来源。

**反例**　在同一数据根启动第二个进程，或把未经加密的监听地址从回环改成局域网地址。应阻止启动且不改变原有进程。

**判定**　管理命令在服务停止时运行。局域网地址必须使用证书和私钥。主机资产库、建模程序及可访问模型域由管理员确定。

### AT18

**任务确认、停止与恢复**　模拟延迟和错误问题号。确认一次后立即重发，检查代理未重复执行。另一次在待答时撤销授权并检查正式稿。

**反例**　用户在慢网中双击确认，第二个请求携带已消费的问题号。拒绝第二次推进，活动任务仍由第一次决定驱动。

**判定**　只有运行号和当前问题号同时吻合时决定才有效。恢复页面应复用仍活动的运行号，不能重发同一付费请求。

### AT19

**园区建筑和座位复核**　对不同用途和长宽的房间检查通道、视线及每个座位工作面，核实跨层汇总无重计并列出未知区域。

**反例**　教室数量达标但通道被工作台封死。报告房间和受影响的通行条件，禁止将名义容量作为全部可用的证明。

**判定**　保留入口、转向与主要通道，按建成构件计数。没有足够证据的房间不能用总面积乘密度替代可达席位数。

### AT20

**跨项目复用资源**　双成员分别打开不同项目，核对资料检索和外发策略，再复制实物并断开原库，验证独立重开。

**反例**　成员甲允许外发并添加资料。成员乙从另一工程读到标题，未授权时不得将资料片段发送给自己的模型。

**判定**　共享可见性和模型发送许可分别判断。跨项目复用不得共享个人凭据，技能是否可用依赖来源与验证条件。
