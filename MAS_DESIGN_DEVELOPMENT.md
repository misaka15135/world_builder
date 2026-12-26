# MAS 自主设计开发记录

本机分支 `simplification4class`。仅记录开发与实测，审阅结论另记。以 WIR-C2 和内容寻址资源为源。坐标为局部右手 ENU，X 东、Y 北、Z 上，长度米、旋转弧度、水平视角度。视图及构件投影均为派生证据。时间为本机 UTC+8，事件文件使用 UTC。

## 001　C2.70　正式建模前的整室试排

2026-12-26 13:07 起，基线 `5e88850`，首批代码 `e14c6cd`，末批冻结 `a60c467`。本轮只改变单层室内重复组布局的决策流程，保留原室内工具、模型、图像权限及正式渲染。见[设计](spec/design/72-layout-trials.md)和[证据目录](.lab/mas_design/r001/)。

- **夹具**　13:14 首次运行 [15 项专项测试](tests/test_layout_trials.py)通过。模拟两种选择和拒绝，检验同基底、几何差异、独立观察、保护范围与拒绝无效动作。随后为正式网格增加通行复核。
- **固定稿诊断**　读取 release69/w4 原工程，未调用角色，未改原档。按构件包络投影得到[入口](.lab/mas_design/r001/diagnostic/workbench-entry.png)、[顶视](.lab/mas_design/r001/diagnostic/workbench-plan.png)、[使用位](.lab/mas_design/r001/diagnostic/workbench-use.png)。第一台正面抽样路径 6.74 米。只用于核对工具。
- **首跑安排**　13:08 单独留存[候选池](.lab/mas_design/r001/pool.txt)。代码冻结后随机抽取并另存[新题原话](.lab/mas_design/r001/new.txt)。[W4 原话](.lab/mas_design/r001/w4.txt)从 release69 首行提取。两题均由 Workbench / CreationFlow 新建，按顺序各一次。使用配置中的 deepseek-flash，只有 Q 可收图。驱动只负责确认、记录、保存和重开。每题同名日志含进程与时间，requests 下按调用标识存模型输入与答复，roles.json 排除连接检测。采样未固定。
- **中间检查**　13:15:30 启动 [批次](.lab/mas_design/r001/batch.py)，[W4 日志](.lab/mas_design/r001/w4.log)记录 PID 11784，已确认 compose。候诊中心随后在同一串行批次执行。保留首跑全部结果。

### 13:27 中间交接

六次自然语言新建均已确认 Compose-1、保存、重开。首六次没有形成一对可独立观察的有效稿，不能计为采纳。表中的建成稿按实际执行记录，含重复、未通过的投影，不含基底。各目录下 requests 保留每次决策的上下文和回复，events.json 中按 layout_trial 筛选。layout-geometry 文件按几何哈希去重，保留构件、路径、配方和量测。PNG 名含步骤和稿号。

| 冻结与目录 | 固定题 W4 | 不参与该批调试的新题 | 后续处理 |
|---|---|---|---|
| e14c6cd · 根目录 | [60 次](.lab/mas_design/r001/w4/events.json)，六份提案都只动第一台，均碰撞或出界 | [候诊中心](.lab/mas_design/r001/new/events.json)，41 次。A 沿用原案，B 越界，补一稿时交两稿 | 给 E 单件转向、平移测量和明确补交数量 |
| 47730de · verification | [38 次](.lab/mas_design/r001/verification/w4/events.json)，A 错列建成，B 三次重复碰柜 | [义卖店](.lab/mas_design/r001/verification/new/events.json)，39 次。货架 B 内移，A 两次试建都只有一处相差至少 0.6 米 | 补交改为点选已测动作及对象子集 |
| 9cc211c · release | [43 次](.lab/mas_design/r001/release/w4/events.json)，末次 A 后两台南移 1.2 米，B 重复指定序号 | [棋牌中心](.lab/mas_design/r001/release/new/events.json)，41 次。未动座椅的原有间距挡住了其他组预检 | 补交有整组自由度时只用一个动作，未动件保留原有净空 |

13:25 冻结末批，18 项专项通过。事先写入[第二组候选池](.lab/mas_design/r001/final/pool.txt)，冻结后抽取[印相展馆](.lab/mas_design/r001/final/new.txt)，末批无论成功与否均全量交接。前六次副本编辑进程 43360，末批在其退出后串行新建。已提交的存档没有被证据工具改写。另有取景进程 52676 和[相关回归](.lab/mas_design/r001/regression.log)。

第一批 W4 已按[原机位](.lab/mas_design/r001/w4/fixed51/views.json)重拍[入口](.lab/mas_design/r001/w4/fixed51/entry.png)与[斜向](.lab/mas_design/r001/w4/fixed51/cross.png)。入口左下只见木框与条料，斜向近处能看到直尺与裁切面，但没有 C2.51 同位置的白色剖切模型。九台原布局保留，另一个交接试案的层板没有进入正式库房。此处差异来自首稿，不可归功于整室试排。

### 13:32　末批首次完成全室两稿观察

[W4 日志](.lab/mas_design/r001/final/w4.log)，PID 18448。第 25 次调用 [D 立题](.lab/mas_design/r001/final/w4/requests/835457a1944c4ad4b57de8a6b562be4a.json)，要求检查操作朝向、入口集散和通往库房的主通道。第 26 次 [E 首交](.lab/mas_design/r001/final/w4/requests/e9d2434cf0bc40938faffae6776a5471.json)的 A 为原案，B 碰边。第 27 次 [E 补交](.lab/mas_design/r001/final/w4/requests/44af98f26a72441490e7f316883ecd15.json)选择 m5 和 2、4 两台。第 28、29 次 Q 分别收到各自三张图及匿名量测。第 30 次 [D 决定保留基底](.lab/mas_design/r001/final/w4/requests/d174665c662c476c80c8fc6accbfda6f.json)。至此尚未调用正式 Blender 建模。

| 稿 | 入口与顶视 | 1 号台使用位 | 独立观察 |
|---|---|---|---|
| A 与基底相同 | [入口](.lab/mas_design/r001/final/w4/layout-t2-7d0d43b2-1-A-entry.png) · [顶视](.lab/mas_design/r001/final/w4/layout-t2-7d0d43b2-1-A-plan.png) | [正面](.lab/mas_design/r001/final/w4/layout-t2-7d0d43b2-1-A-use.png) | [Q 认出白盒和绿色板](.lab/mas_design/r001/final/w4/requests/b76ae5b334fb4c4186a0863a75a8c55f.json)，用途不明 |
| B 局部试案 | [入口](.lab/mas_design/r001/final/w4/layout-t2-7d0d43b2-2-B-entry.png) · [顶视](.lab/mas_design/r001/final/w4/layout-t2-7d0d43b2-2-B-plan.png) | [正面](.lab/mas_design/r001/final/w4/layout-t2-7d0d43b2-2-B-use.png) | [Q 认出盒状容器和工具状物](.lab/mas_design/r001/final/w4/requests/296a10710c394c17b390fe266c3c2213.json)，用途仍不明 |

**原话与实物之间的错误**　E 把 A 的空动作说成微调，把 B 说成东列两台北移。实测是后排两台的 Y 从 4.40 降到 3.70 米，X 分别保持 1.28 和 5.92 米。D 照用了错误解释。两稿保留四台和相同朝向，只改变两排间距。达到几何门槛，但对主次和协作方式探索很弱。

入口、顶视、使用位的相机参数逐项一致，420 × 252 像素中 RGB 不同的分别为 5586、3630、9187，约 5.28%、3.43%、8.68%。后排台面更接近前排，入口中 2、4 号组可见像素分别由 3008、1282 降至 2626、1093。1 号台仍为 42533 使用位像素，南门到正面均 6.64 米。不能据此证明裁切和装配更容易辨认。D 拒绝有实际依据，不计为实改。独立的库房交接另行评估。

已完成[相关九个模块的 120 项回归](.lab/mas_design/r001/regression.log)，含 18 项本轮专项，耗时 306.10 秒。前六次副本局改均只改变一个叶件颜色，外包尺寸与邻件不变。末批仍在完成应用保存、局改与独立取景。

### 13:37　取证进展

末批两个应用任务与两个副本局改已退出，八次均保存重开。印相展馆的[记录](.lab/mas_design/r001/final/new/events.json)显示跳过试排。两个房间都有 workroom，按现有保护范围仅允许移动工序台，而各只有一张。主展厅四件 altar 与保管室两件 archive 均未参与。全轮一次完成两稿观察，零次采纳改变布局的稿。末批 [W4 原机位](.lab/mas_design/r001/final/w4/fixed51/views.json)及[另一套机位](.lab/mas_design/r001/final/w4/fixed64/views.json)已落盘。会话 82354 正离线取景展馆，不再重跑生成。

### 应用交付与副本局改

固定题每批完全相同。“做一座单层建筑模型教室，入口面朝南，室内有宽敞的模型制作区和独立材料库。每组都有工作台，台上能看见裁切和装配的过程。” 新题在各批调试之外先留原文，每题仅第一次生成。

1. [首批](.lab/mas_design/r001/new.txt)　建一座单层社区候诊中心，进门能找到接待处，等候区能坐下多组家庭，另有一间独立问诊室。
2. [verification](.lab/mas_design/r001/verification/new.txt)　做一座单层社区旧物义卖小店，顾客能绕着货架挑选，付款处靠近出口，有独立的捐赠品整理间。
3. [release](.lab/mas_design/r001/release/new.txt)　建一座单层社区棋牌活动中心，有宽敞的对弈大厅和独立茶歇室，围观的人能走到不同桌旁。
4. [final](.lab/mas_design/r001/final/new.txt)　做一个单层印相作品展馆，主展厅摆多组独立展台，观众从入口进来能在展台之间穿行，旁边另设保管室。

每次新建与副本编辑各一份 Compose-1，均实际保存并重开。下表按 A/B/C/D/E/Q/F 排列角色调用次数。带图次数仅计新建时 Q 的全部任务，不能全算入试排。耗时为角色调用累计秒数 / 应用起止秒数，后者含连接检测，不计离线渲染。共新建 353 次角色调用（其中 30 次带图），436.817 / 773.77 秒。编辑各 3 次，合计 24 次，17.508 / 327.84 秒。另有 16 轮共 32 次连接检测。所有原始证据仅在本机。

| 结果 | 角色调用 | 总次 / 带图 | 新建耗时 | 警告数 | 副本耗时与差分 |
|---|---|---|---|---|---|
| 首批 W4 | 6/1/6/3/26/15/3 | 60 / 9 | 83.561 / 126.17 | 4 | [2.735 / 45.83](.lab/mas_design/r001/edits/w4/audit.json) |
| 候诊 | 5/1/6/2/19/7/1 | 41 / 2 | 44.654 / 60.36 | 5 | [1.630 / 32.40](.lab/mas_design/r001/edits/new/audit.json) |
| verification W4 | 6/1/6/3/15/6/1 | 38 / 1 | 45.304 / 65.82 | 3 | [1.915 / 37.26](.lab/mas_design/r001/verification/edits/w4/audit.json) |
| 义卖 | 5/1/6/2/15/8/2 | 39 / 2 | 43.374 / 91.25 | 4 | [2.330 / 31.88](.lab/mas_design/r001/verification/edits/new/audit.json) |
| release W4 | 5/1/6/3/20/7/1 | 43 / 2 | 53.355 / 90.51 | 3 | [2.068 / 50.73](.lab/mas_design/r001/release/edits/w4/audit.json) |
| 棋牌 | 6/1/6/2/16/8/2 | 41 / 2 | 42.874 / 83.76 | 3 | [1.736 / 36.17](.lab/mas_design/r001/release/edits/new/audit.json) |
| final W4 | 6/1/6/4/20/16/3 | 56 / 10 | 85.004 / 162.51 | 2 | [2.850 / 53.87](.lab/mas_design/r001/final/edits/w4/audit.json) |
| 印相 | 6/1/6/1/11/8/2 | 35 / 2 | 38.691 / 93.39 | 0 | [2.244 / 39.70](.lab/mas_design/r001/final/edits/new/audit.json) |

副本均由[局改驱动](.lab/mas_design/r001/edit.py)按首个家具叶件选择，原话为“只把选中的这个部件改成酒红色，位置、尺寸和其他构件保持不变。” 八份差分均只有所选构件的颜色变为 wine，外包、其他实例和原档内容哈希不变。义卖店副本仍有付款处位置警告。局改不计为自主返工。

### 交付画面与 1.15 诊断

[本机核验索引](.lab/mas_design/r001/index.json)逐次记录调用、原话、源哈希、资产、几何、拒绝原因、站位、警告和编辑差分。[核验脚本](.lab/mas_design/r001/index.py)已查全部调用上下文哈希、试建构件及投影哈希、四套 W4 保留稿相机和局改来源。每例 retained 图表含全景、入口、室内、剖视、局部光照和使用位。原分辨率文件见同目录各子目录。布局试案放在单独的 trials 图表。无效指令仅有事件，未实建时无图。

按 [1.15 规约](MAS_GAME_BENCHMARK.md) 的 P F I L D V T 顺序，权重 16、18、18、14、16、10、8。开发端看图诊断，未独立盲评。尺寸为建筑宽 × 深 × 高，单位米。站位为从南门可达的家具组正面与房间门内数量，取 0.6 米方形包络。不保证具体叶件、连续绕行或动态操作。七份有警告的保留稿均为草案，展馆虽无警告也未通过，八份全部低于目标线。

| 保留稿 | 尺寸 | 站位 | 七维 | 分数 | 实物证据及失败 |
|---|---|---|---|---:|---|
| [首批 W4](.lab/mas_design/r001/w4/retained.png) | 16×14×4.2 | 15/15 | 3231222 | 55.0 | 九台有裁切工具，装配检查失败，木框与条料难读成在制模型。室内偏暗。[同机位](.lab/mas_design/r001/w4/compare.png) |
| [候诊](.lab/mas_design/r001/new/retained.png) | 18×14×4.2 | 9/9 | 2221122 | 42.5 | 独立问诊室成立。入口正对墙，侧面桌子难认作接待，少放一组休息座。多组家庭就座待验。[试排](.lab/mas_design/r001/new/trials.png) |
| [verification W4](.lab/mas_design/r001/verification/w4/retained.png) | 12×10×4.2 | 9/9 | 3231322 | 59.0 | 四台交替裁切与装配，近处有白模和工具。架子挡窗，照度低。跨室试件返回重复键。[同机位](.lab/mas_design/r001/verification/w4/compare.png) |
| [义卖](.lab/mas_design/r001/verification/new/retained.png) | 16×12×4.2 | 8/8 | 2211122 | 38.0 | 三架贴墙，不能按要求绕架，按必经路径受阻记硬失败。付款台偏到一侧，整理间台面空。[试排](.lab/mas_design/r001/verification/new/trials.png) |
| [release W4](.lab/mas_design/r001/release/w4/retained.png) | 16×14×5.2 | 14/14 | 3232322 | 62.5 | 八台有四种工序，高窗采光，近处有刀尺白模。库房交接初稿件数无效。[同机位](.lab/mas_design/r001/release/w4/compare.png) |
| [棋牌](.lab/mas_design/r001/release/new/retained.png) | 16×14×4.2 | 15/16 | 2221122 | 42.5 | 八张双人桌旁均有站位，第二屏风正面不通。椅背挡住抽查使用面，桌面无可辨棋局，茶歇室有沙发。 |
| [final W4](.lab/mas_design/r001/final/w4/retained.png) | 12×10×4.2 | 9/9 | 3231322 | 59.0 | 四台两对，入口中轴见架子，台上有切板和半成品。补光图室内仍暗。两次库房交接均被拒。[同机位](.lab/mas_design/r001/final/w4/compare.png) · [试排](.lab/mas_design/r001/final/w4/trials.png) |
| [印相](.lab/mas_design/r001/final/new/retained.png) | 24×18×6 | 13/14 | 2221222 | 46.5 | 四组框画柜，保管室分开。正中绘图台抢眼，框内重复色块，天窗下画面偏暗。第四组正面不通，不能认定全展线贯通。 |

**展馆漏检**　[实测](.lab/mas_design/r001/final/new/access.json)第四台南缘 Y 为 3.151 米，[屏风](.lab/mas_design/r001/final/new/use/level1-room1-divider1.png)北缘为 2.785 米，二者在 X 上覆盖整段台面，正面仅余 0.366 米。[顶视](.lab/mas_design/r001/final/new/rooms/level1-top.png)可见其余区域仍有大片空地。第四台无法从正面使用，不能由此断言所有展台间的通路都堵死。

**同机位比较**　[原 C2.51](.lab/game8/final51/w4/stations/cross.png)高窗下的近处白模能读出剖面。[C2.69](.lab/autonomy8/release69/w4/station/cross.png)同位置以台灯为主。[release](.lab/mas_design/r001/release/w4/fixed51/cross.png)可见尺、刀与白模，仍缺少库房内可信的制作材料。四次独立库房均以书和柜为主。未保留的跨室试件不计分。

末批 [fixed51 入口](.lab/mas_design/r001/final/w4/fixed51/entry.png)对照[原入口](.lab/game8/final51/w4/stations/entry.png)与[上轮入口](.lab/autonomy8/release69/w4/station/entry.png)。房屋缩小后，[fixed51 斜向](.lab/mas_design/r001/final/w4/fixed51/cross.png)落在窗外。独立的 [base64 入口](.lab/autonomy8/base64/w4/fixed/entry.png)中部开阔，只见远桌，[本次同组入口](.lab/mas_design/r001/final/w4/fixed64/entry.png)出现两侧工作台，[斜向](.lab/mas_design/r001/final/w4/fixed64/cross.png)仍被窗框挡住。[跟随斜向](.lab/mas_design/r001/final/w4/station/cross.png)和[正面站位](.lab/mas_design/r001/final/w4/use/level1-room1-workbench1.png)才可看清尺、刀和白绿隔板。两套固定机位仅在保存后读入，均核对世界眼点、目标、水平视角及图宽。跟随图不计入同机位提升。

### 交接

八次中六次未得到有效对照，一次因保护范围跳过，一次完成独立观察后拒绝变动。末批 W4 重开实物组哈希与 D 选择和原案均相同。四次跨冻结 W4 诊断中位数 59.0，最低 55.0，四次均未通过。与 C2.69 同分、低于 C2.51 的 62.5。没有可归因于改布局的正式画面提升。胜案写入及回退有专项夹具覆盖，真实调用尚未证明改案采纳。未运行全仓回归。

优先待审的是同室混合家具被整类锁住、动作说明与实测相反、独立观察难以辨认操作过程，以及复核未触发返工。上述四个问题都有本轮实物证据。所有生成、编辑和取证进程已退出。至此停止本轮开发，保留记录供审阅派工。

## 002　C2.71　混合陈设与使用面通行

2026-12-26 13:39 接单，13:40 完成上一轮收尾。产品起点 `eaffe10`，第一次冻结 `48bb1ba`，接口补正 `00cc281`。见[使用面规约](spec/design/73-use-routes.md)、[证据目录](.lab/mas_design/r002/)和[首跑前留存的候选池](.lab/mas_design/r002/pool.txt)。坐标沿用建筑局部 ENU，距离米，角度弧度，水平视角度。入口与旧档复拍使用世界 ENU。全部由原应用和本机已配置的 deepseek-flash 完成，图像只交 Q。两批四题各首次生成一次，冻结后无放回抽取各自新题。

### 离线诊断与夹具

- [旧展馆正式资产](.lab/mas_design/r002/old.json)采用 r001 存档和人工指定的同类公共柜面，零模型调用，未写回原档。逐个检查 displayCounter1 的南侧，前三组站位路径 18.24、12.64、16.04 米，均可在室内互通。第四组正面确证阻断，探针首先接触屏风框。此前应用抽查一件且零警告，不能据此认为全厅可用。此诊断没有交付改案。
- [夹具](tests/test_use_routes.py)中分别试改阻挡物或受阻目标，核实逐叶差分、灯与工位保护、站位和同室连通、邻组退化、Q 否决与申请上级复核。[第一批 26 项](.lab/mas_design/r002/special.log)与[补正后 28 项](.lab/mas_design/r002/verification/special.log)均通过。夹具采纳不计入实跑。

### 13:57　实跑进展

- 13:48:25 开始首批。[A3 原话](.lab/mas_design/r002/a3.txt)为“建一座当代公共图书馆的单层服务楼，长24米，宽16米，高6米，正门朝南。左前方设独立的还书室，后排是分开的阅览室和馆藏室，入口右手边是开敞的休息等候区。” [D](.lab/mas_design/r002/a3/requests/0e7d230a23f14764a217cb43189536b2.json)选择阅览室第二桌 top1。[正式站位](.lab/mas_design/r002/a3/access.json)为 23/25。第一桌可达，第二桌与一处屏风不通。第二桌原位转向和短步动作均未通过边界与邻组净空。E 收到空动作集，却自报东移 1.6、北移 0.6 米，越过授权参数，未执行。三次请求被模型适配层拒绝，保留输入、计时和用量，无有效输出。一次解码成功但工具字段错误。布局没有完成对照，保留三项警告。见[事件](.lab/mas_design/r002/a3/events.json)。
- [首批新题](.lab/mas_design/r002/new.txt)为“建一座单层社区缝补工坊，大厅里设多组独立的缝补工作位，顾客可以走到不同工位前交衣服，旁边另设一间熨烫室。” [D](.lab/mas_design/r002/new/requests/d13d50adfd1745338ec9f8527b280a34.json)从扩写说明中引用文字，且把屏风选为使用对象。原话检查拒绝，未建改案。九台总体正面均可到达，两个屏风正面不通。未能核实各台交衣动作。四项警告。见[事件](.lab/mas_design/r002/new/events.json)。
- 补正了动作键与外层模型动作同名的问题。当短步和原位转向均不可用时，另测同朝向的稀疏平移位置，仍无动作则请求上级复核。D 引用或实物选择无效时可重新立题一次。旧失败原样保留，未把扩写当成原话。
- 13:54:31 开始补正验证，PID 57412。[A1 原话](.lab/mas_design/r002/verification/a1.txt)为“建一栋现代社区服务中心，单层，长22米、宽16米、高7米，南边主入口。独立的前台接待室、档案室和会议室，门内留出等候和办事的地方。” [事件](.lab/mas_design/r002/verification/a1/events.json)记录 D 选中等候办事区两桌。原稿、A、B 均朝北，A 两桌南移 1.20 米，B 两桌西移 0.70 米。E 所述错位转向与实际不同。首桌桌面路径分别 15.02、16.22、14.32 米，站位两两互通。三个入口图目标桌均不可见，跟随图首桌桌面均为 23997 像素。[Q 的第一份回复](.lab/mas_design/r002/verification/a1/requests/96f9511af1f8460f90351a862bca52d5.json)原样带回了 checks 和 neighbors 两项输入，严格字段检查中止。无第二份独立观察，无 D 决定。最短路径稿未自动选入。
- [验证新题](.lab/mas_design/r002/verification/new.txt)为“做一座单层社区乐器借用中心，进门能找到借还柜台，主厅有好几组乐器陈列架，大家能走到各组跟前试选，旁边有独立的调音室。” 应用串行会话 81426，离线取景 73511，相关回归 41813。已完成前两份副本局改，正在收集后两份证据。

### 单因素试改与离线复建

乐器借用中心的 [D](.lab/mas_design/r002/verification/new/requests/14f4fc8e97e940ae93cbabb03e7779ba.json)按顾客走近各陈列架的原话，选择第二柜 case1。四柜朝南，第一与第二柜面从入口都受阻。三、四号柜面分别为 15.54、11.14 米，可在室内互通。[E](.lab/mas_design/r002/verification/new/requests/c585ffd34af84dbbb71ba5f624ec6a6f.json)选 m4，第二柜向西平移 4.62616 米，其余不变。见[逐稿构件投影](.lab/mas_design/r002/verification/new/trials.png)和[事件及实际坐标](.lab/mas_design/r002/verification/new/events.json)。入口该叶件的可见像素由 198 增至 509。新站位图只有 218 像素归属柜体，不能证明出现了可试选的乐器。

[Q 查看基底](.lab/mas_design/r002/verification/new/requests/337cc25caa9240a4ba54a7f57c999743.json)给出否定。回复把第三组也说成未达，与工具结果冲突，并附带改写过的输入字段。严格字段校验中止，B 尚未获 Q 观察，D 尚未选择。两份候选均保留在证据中，正式保存的是原布置。第一柜仍未解决。

**固定试稿诊断**　[离线复建](.lab/mas_design/r002/mesh.py)只恢复 E 已提交的唯一 B 稿，未请求模型，未改原档。先核对基底与试稿各 452 个构件的哈希，再使用原 Blender 工具重建。[正式网格量测](.lab/mas_design/r002/verification/new/diagnostic/proof.json)仅第二组九个叶件改变，站位由受阻变为 8.74 米可达。第二、三、四柜前在室内互通。未丢失既有站位。离线稿不能计作真实交付采纳。

| 同机位，世界 ENU，680 像素宽 | 保留稿 | E 试稿的离线网格 | 实物变化 |
|---|---|---|---|
| 入口 | [原](.lab/mas_design/r002/verification/new/diagnostic/source-entry.png) | [试](.lab/mas_design/r002/verification/new/diagnostic/trial-entry.png) | 第二柜从右侧桌组后方转至左侧空地，变色像素 2.78% |
| 试稿新站位，两图不跟随 | [原](.lab/mas_design/r002/verification/new/diagnostic/source-contact.png) | [试](.lab/mas_design/r002/verification/new/diagnostic/trial-contact.png) | 从空地变为近处空柜台，变色像素 43.80%。旧图眼点不代表旧柜前可达 |

**回执补正**　实跑后提交 `a10ed37`。Q 回传输入表时，丢弃复述字段并记录差异。改写量测的回答不能据以确认站位，保留否定意见。动作、选择和其他越权字段仍被拒绝。[两份回执离线回放](.lab/mas_design/r002/q-replay.json)验证 A1 原样复述而乐器题改写三项输入。未重新生成、补问 Q 或代 D 选择。实跑是否完成后续采纳仍待验证。[十模块 170 项](.lab/mas_design/r002/regression.log)在 `00cc281` 通过，297.08 秒。[回执补正后 29 项专项](.lab/mas_design/r002/observer-tests.log)通过，36.50 秒。两组有重叠，未跑全仓回归。

### 应用证据与 1.15 评分

[逐次索引](.lab/mas_design/r002/index.json)及[核验脚本](.lab/mas_design/r002/index.py)核对原话、调用上下文、图像、构件、相机、保存与局改哈希。正式网格测量时还没有附加构件绑定。重开后去掉附加的 components 数据，四份网格哈希均与量测时一致，复测各组和门内站位一致。requests 下按调用编号保存输入、交给模型的图像哈希及通过适配层的返回值。日志与事件记录有效动作和失败。两道基准分别以 [A3 repair53](.lab/game8/repair53/a3/arrival/views.json)、[A1 release53](.lab/game8/release53/a1/arrival/views.json) 为准，各 10 张保持世界眼点、目标、HFOV、840 像素宽及隔离方式一致。只有取证工具读取基准相机。

四次新建均一份 Compose-1 警告草案。实测时间为角色累计 / 应用起止秒数。角色列按 A/B/C/D/E/Q/F 排列。生成合计 183 次角色调用、15 次带图，251.449 / 418.86 秒。另在四个副本选首个家具叶件，沿用首轮酒红色原话各改一次，每次 3 个角色调用，合计 10.266 / 183.58 秒。共另有 16 次连接检测。四份新建与四份编辑均已保存重开，编辑仅改变所选颜色，原尺寸、其他构件、实例和原档均未变。

| 场景 | 角色 | 次数 / 带图 | 新建耗时 | 警告数 | 副本耗时与差分 |
|---|---|---|---|---|---|
| A3 | 5/1/6/4/26/7/1 | 50 / 3 | 66.456 / 111.10 | 3 | [2.484 / 45.89](.lab/mas_design/r002/edits/a3/audit.json) |
| 缝补 | 5/1/6/2/24/8/2 | 48 / 2 | 64.196 / 107.92 | 4 | [2.172 / 31.31](.lab/mas_design/r002/edits/new/audit.json) |
| A1 | 5/1/6/3/20/10/2 | 47 / 5 | 66.783 / 114.61 | 3 | [2.671 / 62.97](.lab/mas_design/r002/verification/edits/a1/audit.json) |
| 乐器 | 5/1/6/2/12/11/1 | 38 / 5 | 54.014 / 85.23 | 4 | [2.939 / 43.41](.lab/mas_design/r002/verification/edits/new/audit.json) |

只给重开保留稿评分。P F I L D V T 权重同首轮。站位列包括房间门内与组正面，不等同于全部叶件可达。retained 图表含全景、入口、内部、使用位、顶视、侧剖与光照图。两套固定镜头对照图左为 C2.53、右为本次。跟随取景和局部试案不计同机位提升。

| 保留稿 | 宽 × 深 × 高，米 | 站位 | 七维 | 分数 | 画面与约束 |
|---|---|---|---|---:|---|
| [A3](.lab/mas_design/r002/a3/retained.png) | 24×16×6 | 23/25 | 3221222 | 50.5 | [同机位](.lab/mas_design/r002/a3/compare.png)入口有吊灯和导视，旧 room1、room2 视线落在隔墙。跟随图见后排藏书与阅览、右前等候。左前还书室近似空办公室，第二桌阻挡，照明偏暗。 |
| [缝补](.lab/mas_design/r002/new/retained.png) | 18×14×4.2 | 16/18 | 2221122 | 42.5 | 入口与大厅能辨九台和货架。近处刀尺、板材像木工，独立熨烫室缺可辨熨具，未证实缝补和交衣。 |
| [A1](.lab/mas_design/r002/verification/a1/retained.png) | 22×16×7 | 13/13 | 3231222 | 55.0 | [同机位](.lab/mas_design/r002/verification/a1/compare.png)通道相差 0.79%，room4 从两组沙发为主变为两桌加侧边沙发。独立厅室齐全，办事桌面路径 15.02、18.62 米。桌面只有灯与纸，室内偏暗，跨室交接另案未采纳。[两稿](.lab/mas_design/r002/verification/a1/trials.png)不计分。 |
| [乐器](.lab/mas_design/r002/verification/new/retained.png) | 18×14×4.2 | 11/13 | 2211122 | 38.0 | 从门外可见侧边柜台，厅中空柜、桌椅，调音室近似普通工位。乐器缺失，四柜中两处正面受阻，按核心对象和必经路径硬失败。 |

**交接结论**　四题各一次均不通过。二题进入实物对照，均中止于第一份 Q 回执，正式采纳零次。乐器题首次证明 MAS 选择、试建的一处改动能修通一个真实使用面。未证明其他使用面都可达、物品用途正确或主动返工已完成。下一步应核实第二份观察与 D 的真实决策能否进入保留稿，并检验剩余阻挡能否被继续处理。应用、取景、离线复建和测试进程均已退出。
