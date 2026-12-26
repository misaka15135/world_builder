# MAS 并行开发与集成

协议 1.1，2026-12-26，北京时间。起点为 C2.73 / aa5b5bc，主分支 simplification4class。世界坐标 ENU，米，角度依协议注明弧度或度。WIR 和对应资产为源，平台导出为派生结果。旧八小时任务已结束。

## 责任边界

| 代号 | 方向 | 可改已有文件 |
|---|---|---|
| layout | 空间布局与方案比较 | wb/layout_trials.py、wb/layout_followup.py、wb/use_routes.py |
| content | 物件设计与主动返工 | wb/content_trials.py（保留 describe 和 record_geometry 两函数由集成接线）、wb/content_mounts.py |
| geometry | 几何与可编辑装配 | wb/sample_tools.py、wb/portable.py、wb/assembly_faces.py |
| vision | 匿名观察与实物证据 | wb/content_evidence.py、wb/sample_review.py、wb/draft_observation.py |
| handoff | 房间协作与活动交接 | wb/handoff.py、wb/cross_review.py、wb/responsibility.py |
| lighting | 灯光与材质设计 | wb/finish_brief.py，新增 wb/lighting_*.py；工具基准、共用材质表及导出不改 |
| facade | 建筑外观与入口设计 | wb/frontage.py、wb/roofline.py；共用 wb/architecture.py 交集成接线 |
| nature | 自然环境与生态空间 | wb/stand_design.py、wb/land_regions.py、wb/planting.py；共用场地入口由集成接线 |
| art | 场景美术与整体构图 | 首版仅新增 wb/art_*.py，复用现有观察和局改接口，不动其他板块写域 |
| 集成 | 接口接线、版本、发布规约、真实生成和集成验证 | 主工作区的共用代码、总规约与 MAS_DESIGN_DEVELOPMENT.md |
| 审阅 | 每 25 分钟查证、派工和验收 | MAS_DESIGN_REVIEWS.md、MAS_PARALLEL.md |

各板块在独立 Git 工作树和 mas/<代号> 分支并行。除表中范围外仅新增本板块 wb/<代号>_*.py、tests/test_mas_<代号>_*.py、spec/design/mas-<代号>.md 和 MAS_TRACK_<代号>.md。涉及其他文件先写出接口变更申请和最小接线位置，交集成处理。共享入口、应用版本、运行配置与总文档统一由集成维护。文档只改 Markdown。各板块只提交自己的文件，禁止推送、打包、复制密钥、重写其他分支或覆盖未提交成果。仅访问本地既有资源和已配置的模型权限，不新增服务。

## 边界与接口

1. 传递带版本的普通数据，保留未知字段和旧调用方式。注明源场景、方案和实物路径、单位、坐标系、工具实参及结果。新增字段默认可选，变更写明调用者、示例、失败语义和兼容验证。不得依赖其他板块未合入的代码、证据目录或私有状态。
2. 布局输出含原稿、候选、测量对象对和差异。几何只执行 E 自选操作与实测。观察接收匿名网格、视角和实例编号，返回可见、缺失或不确定的具体依据。物件设计读取观察，负责修订与有效稿保护。交接复核活动、跨区取用及约定。F 独立复验硬约束，任何一条线都不能用推断覆盖实物否决。禁止按题词、题号、答案做分支。
3. 代码、专项测试、失败回放和模拟可以并行。各自证据放本工作树 .lab/mas_design/<轮号>/<代号>/。主目录 .lab/ 既有证据只读。使用主目录 .venv/Scripts/python.exe 时先核对 wb.__file__ 在自己工作树。测试不读取或改写真实用户配置。分支不得自行占用应用真机、真实模型或启动全量回归。
4. 每个板块每次变更同步自己的规约设计与日志。记录轮号、时间、基线、目标与非目标、接口版本、变动原因、代码提交、验证命令和结果、证据路径、失败与局限、跨线请求、下步和状态。区分开发中、待接线、待合并、已合并待实测、实测通过、退回。没有实跑不得写通过。可先提交代码再提交含代码哈希的日志。

## 九个板块共用的自主性验收

1. 按原话分开用户硬约束与代理假设。由 MAS 选择要解决的问题、备选策略、调用的工具、观察点和修改对象。程序负责提供能力、量测、约束验证、执行与保存。禁止固定生成脚本、题材配方、自动挑赢家或因看见题词直接改场景。
2. 每条线都要给出至少一个生产入口和可追踪的真实调用链。记录代理提案与实参、可区分的候选差异、真实图像或几何观察、返工前后和保留或拒绝的依据。保留原稿，能说明何时不该改。验证不同用途及反例。只增提示词、未接线原语、模拟调用或自报成功均不足以证明自主能力。
3. 场景美术负责从体验和画面发现问题并向执行方提案，不直接改写多块资产。视觉线负责同一实物的证据。灯光材质负责可持久化的局部光材变化，建筑外观负责外部构造，自然环境负责场地实物与区域衔接。执行方核实源版本、实物路径、选区和可行性后可接受、反提或拒绝。集成端串行应用操作，过期证据须重测。
4. 保持原基准镜头、照明条件和评分口径。光照或材料实验只改待验因素，曝光、后处理及镜头一致。美术自选机位仅作补充。自然题另取适用的原基准和未见新题，检查俯视、人视、边界与未选区。建筑题不计入自然线覆盖。按分支记录未触发、触发但未采用、已采用和整题结果。

## 集成与验收

一个开发轮覆盖并行改动、合并候选和真机实测。25 分钟为审阅间隔，进行中的轮次接续，禁止重复生成或并发合并。审阅逐线核对代码、状态与证据，按影响和风险派工；无需等待无依赖的慢分支。就绪分支由集成在独立候选工作树按明确提交合并，逐项检查冲突、接口、回归和未授权文件。冲突退给责任方，保留已验证基底，不在主工作区强制回退。后续开发从已接收的集成基线向前同步，保留本地历史。

每轮使用已配置的 DeepSeek 经应用自然语言入口，至少一题原 MAS_GAME_BENCHMARK.md 1.15 原话同机位、一题未参与调试的不同用途新题。优先一组实跑覆盖多线，未触发的板块标为待验，下一批针对覆盖空缺安排异题。驱动只提交、确认与取证。记录每题真实触发的板块与提交、角色和工具、原稿与试建差异、自选视角、返工或拒收、最终保存重开、单件局改和评分。按最终保留稿报告分母，诊断、模拟、回滚与整题通过分列。证据存主目录 .lab/mas_design/<轮号>/，不覆盖既有结果。既有硬约束和授权不变，严禁刷题。保留失败实景并归因，回归退步隔离，未验证成果不得当作通过。

## 聊天和工作树登记

本机 local，主目录 D:/TongJi_Bache/RIKA/world_builder。审阅聊天 `01a2ad84-7c9e-78c3-a986-a596ddea4a6e` 维护唯一调度 `00bb1de5-97e3-404c-9b4f-65c3c45c376b`。每 25 分钟审阅，直至用户暂停、停止或调整。用户要求变更后，以此处与最新派工为准，历史日志内的半小时设置只描述过去。

| 代号 | 本地聊天 ID | 工作树 | 专属记录 |
|---|---|---|---|
| layout | `01a2b13d-f5e1-7a01-bf21-06d174dad5bd` | `C:/Users/misak/.codex/worktrees/933b/world_builder` | MAS_TRACK_layout.md |
| content | `01a2b13e-3974-7b12-ac2a-f9a99ded39d3` | `C:/Users/misak/.codex/worktrees/f2be/world_builder` | MAS_TRACK_content.md |
| geometry | `01a2b13e-4a67-7431-8362-a9b602d5e51a` | `C:/Users/misak/.codex/worktrees/c2d3/world_builder` | MAS_TRACK_geometry.md |
| vision | `01a2b13e-6edf-78d0-9dcc-bb41f8e2ba7a` | `C:/Users/misak/.codex/worktrees/b3d4/world_builder` | MAS_TRACK_vision.md |
| handoff | `01a2b13e-5a24-7fc1-a9c8-7c66e2c101bb` | `C:/Users/misak/.codex/worktrees/790c/world_builder` | MAS_TRACK_handoff.md |
| lighting | `01a2b14c-9a2a-7903-96b0-11520b3f16d3` | `C:/Users/misak/.codex/worktrees/4c5e/world_builder` | MAS_TRACK_lighting.md |
| facade | `01a2b14d-220e-7ae2-8ef3-e03bad382558` | `C:/Users/misak/.codex/worktrees/39b5/world_builder` | MAS_TRACK_facade.md |
| nature | `01a2b14c-df67-7cb3-8773-faa2eac0527e` | `C:/Users/misak/.codex/worktrees/f114/world_builder` | MAS_TRACK_nature.md |
| art | `01a2b14c-b57b-7ec0-9c5c-139af1c2ff9e` | `C:/Users/misak/.codex/worktrees/ca2c/world_builder` | MAS_TRACK_art.md |
| integration | `01a2b0bf-24eb-7a93-b6f4-b170fc8869cc` | 主目录与 .lab/mas_design/integration-r009 | MAS_DESIGN_DEVELOPMENT.md |

## 审阅和交接

r005 首批五线与 r006 新增四线并行，序号标识集成批次。后四线从 312ec77 切出，已有生产代码与 9ca7ec1 一致。候选基线准备时先核对主线最新协议与审阅日志，禁止旧快照覆盖新记录。对于跨板块请求，签明源版本、目标路径、责任人和由谁复测。灯光、建筑与美术可在同一建筑批次实测，先独立取证再比较组合效果。自然环境安排适用的独立题对。保留各线实际触发和未触发记录，不按一次全局运行推断九线均已验证。

- 打开各板块最近的聊天状态、工作树里的专属日志和分支实际差异。以 git worktree list 和 git log 为准，保留未提交工作。逐线记录已验证事实、阻塞、依赖、可集成提交和任务。检查接口数据能否从生产调用到达实际消费者，孤立未接入的函数不得记为已交付。
- r005 已随 5637f13 在本地接收。r006 冻结为 c548a7d，交付 ee95bf0。r007 从 ee95bf0 试合至 8ce1f41，C2.76 冻结 [597d3ba](.lab/mas_design/r007/release-input.json)，交付 8805ad8。四题首跑与 17 模块回归已审，只用作后继基底，暂不合回。单件研究独立核算，不计入场景分母。
- mas/integration-r008 从 8805ad8 起，合入 58a41eb 与[九线指定提交](.lab/mas_design/r008/approved.json)至 282afb7。C2.77 冻结 [2dbad0c](.lab/mas_design/r008/release-input.json)，交付 9fb9004。四题与局改、原位补证、17 模块回归已查。两建筑的构件归属问题只在后继版本离线复验，原失败保留。
- mas/integration-r009 从 9fb9004 起，合入 4b5df57 与 19:09 审阅表指定的九线提交至 [984ded8](.lab/mas_design/r009/merge.log)。此处只记录试合，接线和真实效果待验，暂不合回。之后各线独立增量排队。
- 保存每批确切基线、各线提交、接线版本与候选哈希。审阅端验收后派集成端合回本地主分支，再核对最新审阅与主线未丢失。允许单独接收验证充分的修复并保留明确的整题失败记录。故障必须能定位到提交，退回有问题的分支继续迭代，不用历史最佳图替代合并稿。
