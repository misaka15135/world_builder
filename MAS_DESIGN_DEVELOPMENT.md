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

## 003　C2.72　试排观察与保留稿复核

2026-12-26，UTC+8。从 `4dc43a5` 开始。[设计 74](spec/design/74-layout-followup.md)。证据根 [r003](.lab/mas_design/r003/)，沿用 WIR-C2 与内容寻址资源、局部右手 ENU、米、弧度、水平视角度。通过 Workbench / CreationFlow 和本机 deepseek-flash 真生成，图像只交 Q。输入、确认和取证脚本不指定设计题眼、房间、家具、胜案或动作。原话分开留存，未见题从[预存池](.lab/mas_design/r003/pool.txt)选取后首次运行，四道题各一次。没有重新生成 r002 乐器稿。

### 14:30 核验记录

- `8d64a05` 隔离主观意见和实测得失，增加正式网格检查点与一次后续请求。[A3](.lab/mas_design/r003/a3.log) 14:15:09 至 14:17:02，进程 55900。[寄售店](.lab/mas_design/r003/new.log) 14:17:03 至 14:18:43，进程 2676。两次均在试排 Q 前停止，保存重开与局改成功。
- `c5b756b` 过滤无实体变化的半转，补测平移范围，并允许 D 从已经实建、合格且与原稿存在至少两处结构差异的稿件中选择对照，差异门槛不变。[A1](.lab/mas_design/r003/verification/a1.log) 14:22:54 至 14:25:57，进程 57056，四次实建仍未修通座位。[地质馆](.lab/mas_design/r003/verification/new.log) 14:25:58 至 14:28:07，进程 45256。两题均保存重开。
- 地质馆[原始事件](.lab/mas_design/r003/verification/new/events.json)出现两次 observed、decision B、mesh、checkpoint、followup review 和 realized true。实测第一组隔板向南移动 1.2 米，第二组 panel1 从不可达变为 11.84 米可达，正式网格两个面板站位连通，整楼抽查从 9/10 到 10/10。[保留稿核验](.lab/mas_design/r003/verification/new/witness/audit.json)。实际没有证实任何岩石标本。F 拒绝通过，只留草稿。D 口述成北移，Q 曾认可原稿受阻位置，复核建议进入首层流程后未出现在活动绑定调用中，三项均按实跑缺陷记录。
- [十一模块回归](.lab/mas_design/r003/regression.log) 183 项通过，410.07 秒。14:30 时复验副本编辑、相机取证与补正回归仍在进行，分别为本机执行会话 95803、97428、17234。下面分列实跑、试稿、补正与夹具。

### 实跑原话与试建

1. [A3 原题](.lab/mas_design/r003/a3.txt)　建一座当代公共图书馆的单层服务楼，长24米，宽16米，高6米，正门朝南。左前方设独立的还书室，后排是分开的阅览室和馆藏室，入口右手边是开敞的休息等候区。
2. [未见题一](.lab/mas_design/r003/new.txt)　建一座单层陶艺合作社的寄售店，有多组独立的陶器货架，来店的人能走到每组前挑选器皿，入口附近能结账，后面另有一间包装室。
3. [A1 原题](.lab/mas_design/r003/verification/a1.txt)　建一栋现代社区服务中心，单层，长22米、宽16米、高7米，南边主入口。独立的前台接待室、档案室和会议室，门内留出等候和办事的地方。
4. [未见题二](.lab/mas_design/r003/verification/new.txt)　建一座单层地质科普馆，主厅里分散陈列多组岩石标本，参观者可以走到每组跟前仔细看，侧面有一间独立的标本整理室。

以下均为一次应用生成内部的试稿。目录下 events.json 记录全部动作与失败，requests 按 action_id 存上下文、通过适配层的返回、耗时和图像哈希。layout-geometry-*.json 含逐稿构件、路径、摆放和可复建参数。trials.png 为包络投影，witness.png 为取证用[网格复建](.lab/mas_design/r003/witness.py)与重开资产。每个试稿实际产生过的入口、去顶和站位镜头在各版固定复拍。站位受阻时旧稿对应眼点仅供对照。不同稿共用相同构件签名只复建一次。局部复建不算新候选。

| 题 | MAS 立题、动作和拒收原因 | 保留结果 |
|---|---|---|
| [A3](.lab/mas_design/r003/a3/events.json) | D 选 room1/reading1/seat1 旁坐读。E 将第一桌从朝南转到朝北，26 个叶件改位，按编号测得 21.64 米可达。无序实体等价，[同机位](.lab/mas_design/r003/a3/witness.png)入口、顶视与近景逐像素相同。工具拒收，E 申请上级处理。 | 保留原稿。第一、三组座位仍未达。[补正后离线预检](.lab/mas_design/r003/a3/action-recheck.json)排除三组无效半转，发现一处可试平移，东 2.60444、北 1.18 米。未提交 MAS，未证实修通。 |
| [寄售](.lab/mas_design/r003/new/events.json) | D 选 room1/archive1/shelf1。A 两组相向各移 1.2 米，B 首次与台面冲突，第二次多交一稿，第三次相向各移 0.7 米。两稿各变 66 件，相互只差 0.5 米，未达 0.6 米门槛。原、A、B 路径 18.44、17.24、17.74 米，入口叶件 38、30、35 像素，跟随位均 2462 像素。 | 三架原本已连通，未因路径变短采纳。[近景对照](.lab/mas_design/r003/new/witness.png)仍为书状物。后加原稿对照通路，本题没有复跑。 |
| [A1](.lab/mas_design/r003/verification/a1/events.json) | D 选 room4/lounge1/seat1。E 首次 A 第一组南移 1.2 米、第二组西移 1.2 米，B 第一组转东、第二组西移 1.2 米。第二次 A 转东加西移 0.7 米，B 序号错误。第三次 A 越出可用动作，B 重复首次 B。四次建成三份不同改稿，每次涉及 24 件，均未到达样本座位。 | [顶视](.lab/mas_design/r003/verification/a1/witness.png)能看到改位，入口几乎无变化。A 第一稿实测首撞同组 top1。两组正面可达，两组 seat1 均未证实，保留原稿。 |

### 地质馆的真实采纳及其边界

[D 立题](.lab/mas_design/r003/verification/new/requests/46291896dced456d87cf23a525df6222.json)把第二组隔板当成展台，关注正面近看。原案入口至 `level1/room1/divider2/panel1` 受阻，首次撞到 divider1/frame3。[E 选择](.lab/mas_design/r003/verification/new/requests/ef1dd3d6877c4afeac5a34dc816eeec8.json)只将第一组南移 1.2 米，保留朝南。原点为房间西南角，中心从 (14.47615, 6.505) 到 (14.47615, 5.305)。[原稿 Q](.lab/mas_design/r003/verification/new/requests/cc0f60bbed704731825c351f69b596ae.json)只收到入口和俯视，[B 稿 Q](.lab/mas_design/r003/verification/new/requests/d8e5c291edc04e9288ebc25b4d5b6d6b.json)另收使用位，两者均只能辨认栏杆、窗和柜状物。Q 两次都答 safe=true，原稿判断与工具矛盾。[D 决定](.lab/mas_design/r003/verification/new/requests/1e62fbda6be24b8eb5c197334e4f484a.json)依据第二面恢复通行、同室连通、未丢失站位选择 B，说明需确认入口集散和核心物件，但把实际南移口述为北移。程序按 B 签名建造，未按文字重新移动。

| 同一局部相机，420 像素宽 | 原稿 | B 试稿 | 重开保留稿 | 原稿至保留稿差异 |
|---|---|---|---|---|
| 入口 | [原](.lab/mas_design/r003/verification/new/witness/0base-entry.png) | [B](.lab/mas_design/r003/verification/new/witness/1B-entry.png) | [重开](.lab/mas_design/r003/verification/new/witness/saved-entry.png) | 右侧两组隔板从重叠变成前后分开，2.744% 像素改变 |
| 第二面板站位 | [原](.lab/mas_design/r003/verification/new/witness/0base-use.png) | [B](.lab/mas_design/r003/verification/new/witness/1B-use.png) | [重开](.lab/mas_design/r003/verification/new/witness/saved-use.png) | 右边多出空地，仍只见隔板，5.731% 改变。原稿无法从门口走到此处 |
| 去顶 | [原](.lab/mas_design/r003/verification/new/witness/0base-plan.png) | [B](.lab/mas_design/r003/verification/new/witness/1B-plan.png) | [重开](.lab/mas_design/r003/verification/new/witness/saved-plan.png) | 0.115% 改变，位置差异仅在一组 |

检查点和保存稿构件签名均以 `0472c058b0` 开头，绑定前网格 `56475d8ffe19`，WIR 资源 `164b922313ef`。17 件差分均属于 divider1，含两底座、十个连接件、四根框和一块面板。原有站位无丢失。两面板前实测站位分别为 (2.7, −0.92)、(2.7, 1.08)，入口路径 9.84、11.84 米。第二处入口叶件投影由 89 增到 450 像素。没有从这些证据推出已能观看标本。

[D 追加复核](.lab/mas_design/r003/verification/new/requests/9942439b468b4e0ca565d449a3b5b085.json)选择 review，要求确认第二组的实物和用途。两面板已连通，没有触发第二次移动。D 所称未记录观看位置也不准确，工具已给出站位。实跑中 floor_review 收到建议，后续活动绑定重建上下文时丢失。Q 另选 [altar1 柜体](.lab/mas_design/r003/verification/new/fixture-t6-1-face.png)，起初判断可用，复看近景认出空柜。E 另做[单展位预览](.lab/mas_design/r003/verification/new/inspect-t6-preview-front.png)，尝试增加第二处但发生基座冲突，未交付。此次后续实物检查不能归功于建议传递成功。F 拒收，保留已有站位和警告，未重试生成。

**实跑后补正**　`ab138e1` 将实际组名、位移方向和绝对量直接附在 D 输入和决定事件。Q 原意见留在记录，受阻时肯定意见被标为冲突。复核建议携网格签名、使用面与站位进入非匿名绑定和同室处置。[原始回答离线回放](.lab/mas_design/r003/verification/new/decision-recheck.json)复测出南移 1.2 米，原稿 stationConfirmed 为假，B 为真。七个上下文中选物、近检选点、近检核对与 E 处置收到建议，盲辨及独立资格核查均未收到。[回放脚本](.lab/mas_design/r003/recheck.py)在 E 再决策前停止，没有重新推理、修改存档或补造成功次数。不能证明下一次 D 会读对方向或 Q 会识别正确实物。

### 调用、重开与 1.15 评分

[逐次索引](.lab/mas_design/r003/index.json)与[核验脚本](.lab/mas_design/r003/index.py)检查全部角色上下文和图像哈希、原话、逐稿构件复编、源档、去除附加构件绑定的网格、使用面测量和相机。四份均为 Compose-1 警告草稿，重开时网格与最终测量一致。角色按 A/B/C/D/E/Q/F 排列。秒数为角色累计 / 应用起止。新建合计 195 次角色调用，21 次带图，261.313 / 525.46 秒。每个副本各调用 A、E、F 一次，合计 12 次，9.870 / 238.75 秒。另计 16 次连接检测。编辑原话均为“只把选中的这个部件改成酒红色，位置、尺寸和其他构件保持不变。”四份副本均保存重开，仅选中叶件颜色改变，尺寸、位置、其他实例、其他构件和原档未变。

| 题 | 角色 | 次数 / 带图 | 新建秒 | 警告 | 副本秒与实际改色叶件 |
|---|---|---|---|---:|---|
| A3 | 5/1/6/4/17/10/2 | 45 / 5 | 63.661 / 113.86 | 3 | [2.267 / 64.18，reading1/top1](.lab/mas_design/r003/edits/a3/audit.json) |
| 寄售 | 5/1/6/3/21/8/2 | 46 / 2 | 54.267 / 100.23 | 5 | [2.681 / 54.67，archive1/case1](.lab/mas_design/r003/edits/new/audit.json) |
| A1 | 5/1/6/3/21/13/3 | 52 / 8 | 78.299 / 182.76 | 3 | [2.607 / 64.35，archive1/case1](.lab/mas_design/r003/verification/edits/a1/audit.json) |
| 地质 | 5/1/6/4/24/11/1 | 52 / 6 | 65.086 / 128.61 | 2 | [2.315 / 55.55，altar1/plinth1](.lab/mas_design/r003/verification/edits/new/audit.json) |

[A3 repair53](.lab/game8/repair53/a3/arrival/views.json)、[A1 release53](.lab/game8/release53/a1/arrival/views.json)各复拍 10 张，世界眼点、目标、水平视角、840 像素宽及隔离方式一致。对照页左旧右新。[逐镜差异](.lab/mas_design/r003/view-delta.json)是 RGB 变化比例，不能代替质量判断。保留稿图表另含全景、入口、室内、顶视、侧剖、跟随使用点与光照。站位统计包括组正面和门内，不代表每个叶件。七维按 P F I L D V T，权重 16、18、18、14、16、10、8，满分 100。仅评最终重开稿。

| 题 | 米 | 站位 | 七维 | 诊断分 | 依据与扣分 |
|---|---|---|---|---:|---|
| [A3](.lab/mas_design/r003/a3/retained.png) | 24×16×6 | 20/23 | 3221222 | 50.5 | [同机位](.lab/mas_design/r003/a3/compare.png)大窗改窄窗和门边装饰，原有空走廊仍在。四区方位和开敞关系成立，后排阅读、藏书可辨。两组座位受阻，左前室只见高柜，未证实还书交接。室内曝光不足。 |
| [寄售](.lab/mas_design/r003/new/retained.png) | 18×14×4.2 | 11/11 | 2211122 | 38.0 | 门边接待桌、橱窗与台上带盖器物可见，货架上仍是书状块。包装室有门但与主厅东西并排而非后置，方位要求落空。柜台用途和器皿挑选均缺证，按硬约束失败。 |
| [A1](.lab/mas_design/r003/verification/a1/retained.png) | 22×16×7 | 15/15 | 3221222 | 50.5 | [同机位](.lab/mas_design/r003/verification/a1/compare.png)档案室和等候区与旧图逐像素相同，会议室多一组桌椅。三个独立房间和开敞等候区齐全。接待处仍像普通书桌，两座位前无法站立。暗部与重复陈设未改善。 |
| [地质](.lab/mas_design/r003/verification/new/retained.png) | 24×16×6 | 10/10 | 2221022 | 38.5 | 高窗和独立整理室可见，侧室有工作台和层架，室内偏暗。大厅空旷，复查两面板和柜台均无标本。核心陈列缺失，硬失败。 |

**测试与交接**　首版[专项 37 项](.lab/mas_design/r003/special.log)，对照补正后[专项 41 项](.lab/mas_design/r003/verification/special.log)，十一模块 183 项，最终补正后[六模块 84 项](.lab/mas_design/r003/verification/observer-followup.log)均通过，末组 178.38 秒。有重叠，未跑全仓。双阻挡夹具覆盖二次采纳、拒绝、否决、正式失败及交还，成功路径以 Blender 实测。实际生成中仅地质馆完成一次局部改案保留，未出现第二次局部修通。四题各一次均不通过。下一缺口是将选中的实物与原话活动对应，尽早识别空载体和缺失的核心物件。所有本轮运行、编辑、取证和测试进程均已退出。

## 004　C2.73　使用实物与承载面试建

2026-12-26，UTC+8。从 `bab8326` 开始，首版 `b344480`。[设计 75](spec/design/75-content-trials.md)，[证据目录](.lab/mas_design/r004/)。WIR-C2 与内容寻址资产为源。建筑局部右手 ENU，米、弧度，HFOV 度。沿用本机 Workbench、CreationFlow、deepseek-flash 和既有图像权限，只有 Q 收图。先冻实跑版本，再从[留存原话池](.lab/mas_design/r004/pool.txt)随机抽取未见题。驱动只提交原话、确认、记录与保存，无题目到方案或实物的配置。

- [W4](.lab/mas_design/r004/w4.txt)　做一座单层建筑模型教室，入口面朝南，室内有宽敞的模型制作区和独立材料库。每组都有工作台，台上能看见裁切和装配的过程。
- [未见题](.lab/mas_design/r004/new.txt)　做一个单层的复古通信体验馆，参观者进主厅能在几张桌子边体验旧式电话，桌上能看到带听筒的电话机，旁边要有独立讲解室。

### 14:56 中间记录

[上轮寄售店清单](.lab/mas_design/r004/inventory-new.json)显示六个层板各接触六个书状物，另两处台面接触带盖器物。[地质馆](.lab/mas_design/r004/inventory-verification-new.json)的展示柜顶没有接触物，可用空区一处。[旧阅览室](.lab/mas_design/r004/inventory-a3.json)用于检查密集清单。均仅离线测量。[首版专项五项](.lab/mas_design/r004/special.log)通过，14.65 秒，含 Blender 实建两稿、单件修订和再编译。夹具不计新建样本。

[W4 应用日志](.lab/mas_design/r004/w4.log) 14:51:17 启动，PID 37408，前两次连接检测分别为 31.392 和 36.001 秒。已保存重开一份 Compose-1 警告稿。[事件](.lab/mas_design/r004/w4/events.json)可核对两次观察、选 B、网格实测与 realized true。两次独立材料库交接试改均遭拒绝。14:56:38 串行进入[未见题](.lab/mas_design/r004/new.log)，PID 13780，执行会话 85438 还负责两个副本的局改。

### 15:04 复验在途

两道首跑和各自的局改副本已保存重开。通信馆的 D 指到空桌，整组前缘可达，但叶件前是座椅。旧版未继续内容试建。布局改案把座椅连桌一起平移两次，仍然受阻。后续独立样件被 Q 辨成展示牌，未保留。W4 原桌有五个接触件，Q 看不清用途，E 却根据名称认可。布局 D 本次读对南移，误报间隙变宽，实际相邻两排的最近净距从 1.60 降到 0.40 米。

`b87f04b` 在原前缘受阻时另测同一承载面的三侧，D 只有明确合适才可选侧面检查内容，原前缘状态单列并保留警告。增加对既有接触物的双机位可见性、F 复查和布局相邻边净距量测，限制修订为一个参数。[专项十项](.lab/mas_design/r004/special2.log) 19.45 秒，包含先前五项，静态检查后删除重复的同名用例。未重抽原题。补正后另取一对，每题一次计入总分母。

- [第二道未见题](.lab/mas_design/r004/verification/new.txt)　建一间单层的下午茶小铺。几组小桌上能看见带把手的茶壶，客人能走到桌边坐下，后面有一间单独的备餐室。
- [A3](.lab/mas_design/r004/verification/a3.txt)　建一座当代公共图书馆的单层服务楼，长24米，宽16米，高6米，正门朝南。左前方设独立的还书室，后排是分开的阅览室和馆藏室，入口右手边是开敞的休息等候区。

15:03:02 串行启动[复验日志](.lab/mas_design/r004/verification/new.log)，执行会话 62728，父进程 16948，下午茶 PID 34824。D 选侧边检查，理由漏读坐下要求，本次仅核查内容。E 发现展示台有器物而小桌空，提出直接承托与另加底座。A、B 各两次均把多个附件挤在顶面，预检穿插，未取得可观察实稿。随后按原顺序 A3 与两次隔离局改。候选对照、回归及评分未完。

15:07:40 四份候选及四份隔离局改副本均已保存重开，62728 正常退出。A3 由 D 将位置要求误交桌面检查，Q 仅见台灯和薄板，F 明确拒绝。15:07:43 起会话 34811 串行离线复测、复拍，父进程 39712。可先核对 [W4 净距、接触像素和通信馆三侧测量](.lab/mas_design/r004/postcheck.json)、[下午茶四次预检拒绝](.lab/mas_design/r004/verification/new/events.json)和 [A3 误选](.lab/mas_design/r004/verification/a3/events.json)。另在补正装配预检，把冲突子件换面后的实际位置交 E 自选，未改动此次生成结果。继续本轮。

### 应用实跑与留存证据

同一题未重开生成。两版共四道题，每题首跑一次，全部保留。每份候选对应独立的本地 `project/scene.wir.json` 和 `project/assets/`，原话与控制台在外层同名 txt、log。角色输入输出、图像散列与用时在各题 `requests/`、`roles.json`，工具结果、选择、退回见 `events.json`。按动作 ID 前缀定位。取证另存底稿、全部有几何的分支配方与能实建的网格，原料见 `layout-geometry-*`、`realized-*` 和 `mesh-*`。所有图像仅作观察，失败预检无实建图。

| 题及事件 | A/B/C/D/E/Q/F | 次数 | Q 收图次数 | 角色累计秒 | 含检测总秒 | 警告 | 局改累计秒 / 总秒 |
|---|---|---:|---:|---:|---:|---:|---:|
| [W4](.lab/mas_design/r004/w4/events.json) | 6/1/6/6/23/18/3 | 63 | 12 | 201.921 | 320.60 | 1 | 2.818 / 31.11 |
| [通信馆](.lab/mas_design/r004/new/events.json) | 7/1/6/4/19/8/1 | 46 | 3 | 93.233 | 118.72 | 5 | 2.851 / 20.61 |
| [下午茶](.lab/mas_design/r004/verification/new/events.json) | 5/1/6/5/21/9/1 | 48 | 4 | 66.476 | 85.41 | 5 | 2.708 / 27.69 |
| [A3](.lab/mas_design/r004/verification/a3/events.json) | 5/1/6/5/28/12/3 | 60 | 7 | 77.834 | 117.93 | 5 | 2.692 / 32.95 |

**W4**　D `430fb0a7` 选 `level1/room1/workbench1/top1`。台面直接接触 stockSheet1、workpiece1、toolGrip1、knifeBlade1、piecePart1。E 选 existing，Q `50a95a` 选高位，[双图与保留稿](.lab/mas_design/r004/w4/content.png)可见刻线尺、深色手柄、刀片和竖板。Q `4d31a2` 未确认用途。E `fa6263` 仍认可，首版没有单独的既有物 F 检查。补测同一底稿的站位五件像素为 351、7014、1732、343、21158，近景为 111、663、427、37、13533。可见性不能证明每组都有完整工序。

[布局实物对照](.lab/mas_design/r004/w4/witness.png)按原稿、B、A、保留稿排列。首对因 5、6 与 7、8 冲突和第 10 桌挡柜拒绝。第二对 A 使用不可用序号，B 将 3、4、7、8 南移 1.20 米。第三次 A 将 1、2、5、6、9 北移 0.70 米。两次 Q 后 D `54a9b29f` 选 B。原、A、B 对应目标路线 9.14、9.84、9.14 米，投影使用面同为 18472 像素。局部近景的后方台面和叠材更近，入口看不到 D 所声称的普遍拓宽。D 正确点名移动组和方向，却把间距说成约 1.0 增至 2.2 米。对 1–3、2–4、5–7、6–8，实测原 1.60、A 0.90、B 0.40 米。对 3–9、4–9、7–10，B 才从 2.40 增至 3.60 米。补正后会给出 `edgeGapsM` 的对象、轴向和两端数值，本轮后两题没有再进入整室双稿决定，仍未实证 D 能准确引用。原 `af22d3b7` 到 B `4b7e2d99`，正式绑定前网格 `f94821bf`。10 个桌面前均可达。另两次交接的层架薄板难辨用途，F `1a647df5`、`0b451cf4` 均拒绝，最终 F `fc90cce7` 的通过没有消除首层抽查警告。

**通信馆**　D `1ecc1f8c` 核查 `level1/room1/pair1/top1`，没有直接接触物。组前可达，桌面前被自带座椅挡住。D `89e422` 后选第三桌，E 连桌带椅北移 0.70、1.20 米，[两次试案和回退](.lab/mas_design/r004/new/witness.png)仍有三处桌面前受阻。后续另一次交接样件的[正面](.lab/mas_design/r004/new/sample-t5-draft4-view1-front.png)近似展示牌，Q `25e7aa` 也没有认出电话。E `871cffa` 改圆柱轮廓因第五件不同轴失败，`f5f3e58` 停止。F `3e96576f` 拒绝。离线补测第一桌南北两侧路径分别 5.04、9.54 米，第二桌东西两侧 12.64、14.54 米，第三桌西侧 10.44 米，均未用于该次生成。

**下午茶**　D `01a54571` 选 `level1/room2/pair1/top1`，正面被同组椅背等遮挡。西侧站位 [-1.00, -1.72] 路径 5.34 米。`3a9173` 误说未要求坐下，原正面没有被改判。[内容近检](.lab/mas_design/r004/verification/new/content.png)可见空桌，Q `45350d` 不能确认下部支撑。E `0c76a1` 指出三件器物在展示台。A 为四件直接承托，B 为五件另加底座。两者均把嘴、把与盖叠到同一顶面。A 的 2–3、2–4、3–4，B 的 3–4、3–5、4–5 各三处穿插。二次回执 `c90b1b`、`08b51e` 与初稿 `58d8cf`、`a59bd2` 逐项相同。没有可供 Q 看图比较的内容新稿。布局没有独立可调重复组，后续交接也未保留。F `2758e494` 拒绝，四张小桌仍空，备餐室在西侧。

**A3**　D `09279a42` 把方位核查错交到 `level1/room3/reception1/top1`。Q `d00429` 双图只见台灯和薄板，E `6f1635` 认为现有物足够，F `adf0dc95` 拒绝，未增加桌面物件。布局选休息区两组，三轮六个提交中三个未实际改变至少两件、三个引用无效序号，保留原稿。两处座面前受阻。另一次层架交接只见八个彩色盒子，F `3d55ae0c` 拒绝，最终 F `ee9f587a` 未通过。

**上轮传递复核**　W4 的 D `80ebca` 提交复核，Q `2e18baad` 和 `7e724e0d` 收到 `layoutQuestion`，含相同资产散列、工作台 1、站位 [-5.20, -3.12] 和活动未验收。另三题的非匿名 Q 分别为 `790f5be5/5e58c7bb`、`74ed08d6/5587f5f6`、`0ad7c7fe/cd09944f`，传递的是内容建议。匿名图未收该问题。四题走首层复核，未覆盖独立的 activity 和 fixture 绑定通路。

### 复拍、局改与七维评估

[核验索引](.lab/mas_design/r004/index.json)已核对请求散列、相机、几何、素材及源文档关联。[像素差分](.lab/mas_design/r004/view-delta.json)只比较原分辨率 RGB，不据差值加分。W4 对 C2.51 与 C2.69 使用原 entry、cross 眼点、目标、HFOV 和图宽，另按 base64 原 11 机位重拍。A3 对 C2.53 的 [10 个原机位](.lab/mas_design/r004/verification/a3/fixed53/views.json)还保留原隔离条件。`station/`、`arrival/`、`use/`、`contact/` 为跟随本稿的观察图。所有保留稿查看全景、入口、室内、剖切、照明和实际使用位置。W4 的 B 与重开稿绑定后资源同为 `c9d03a82d1`，入口、俯视与两个使用机位均零像素差，原稿到保留稿分别改变 9551、5073、12894、26633 像素。通信馆两次试排的整组站位均由 9/11 增至 10/11，关键三处桌面前仍为 0/3，回退后与原稿入口、俯视一致，未用总数替代使用结果。

四份 Compose-1 新建累计 217 次角色调用，26 次 Q 收图，累计 439.464 秒，含检测总时长 642.66 秒。四份副本均用“只把选中的这个部件改成酒红色，位置、尺寸和其他构件保持不变。”每份 A、E、F 各一次，累计 12 次、11.069 秒，总时长 112.36 秒。新建与局改共另有 16 次连接检测。八份均保存重开。局改仅改变所选叶件材料，源档、包围盒、其他实例不变。按原站位从副本重新取景，变色像素数与目标可见像素数逐例相等。

| 原案与局改 | 选区 | 改变像素 |
|---|---|---:|
| [W4 原稿](.lab/mas_design/r004/edits/w4/before-leaf.png) / [副本](.lab/mas_design/r004/edits/w4/after-leaf.png) | level1/room1/workbench1/top1 | 19368 |
| [通信馆原稿](.lab/mas_design/r004/edits/new/before-leaf.png) / [副本](.lab/mas_design/r004/edits/new/after-leaf.png) | level1/room1/pair1/top1 | 9342 |
| [下午茶原稿](.lab/mas_design/r004/verification/edits/new/before-leaf.png) / [副本](.lab/mas_design/r004/verification/edits/new/after-leaf.png) | level1/room1/kitchen1/case1 | 532 |
| [A3 原稿](.lab/mas_design/r004/verification/edits/a3/before-leaf.png) / [副本](.lab/mas_design/r004/verification/edits/a3/after-leaf.png) | level1/room1/reading1/top1 | 14021 |

按 [1.15](MAS_GAME_BENCHMARK.md) 的 P F I L D V T 顺序，权重 16、18、18、14、16、10、8。尺寸单位米。站位含房门内和家具组前，包络宽 0.60 米。开发端看图诊断，未独立盲评。四份均为警告草稿，均未通过。

| 候选 | 尺寸 | 站位 | 七维 | 分数 | 依据与未达项 |
|---|---|---|---|---:|---|
| [W4](.lab/mas_design/r004/w4/retained.png) | 18×14×5.2 | 16/16 | 3222322 | 58.0 | [原机位](.lab/mas_design/r004/w4/compare.png)可见南门、高窗、吊灯、四类工序和独立库房。与 C2.51 比，近处白模内部细节减少。对 base64 入口前景更挤。相邻排净距收窄，层架仍像书架，未证实每组都有裁切和装配过程。 |
| [通信馆](.lab/mas_design/r004/new/retained.png) | 18×14×5.2 | 9/11 | 2221012 | 36.0 | 讲解室独立，入口和大窗可辨。主厅过空，座椅和隔断重复，内景偏暗。无电话和听筒，核心对象缺失，硬失败。 |
| [下午茶](.lab/mas_design/r004/verification/new/retained.png) | 14×12×4.2 | 10/10 | 2211122 | 38.0 | 橱窗与柜台有色罐，备餐区有灶具和清洗台。室内偏暗。小桌无带把手茶壶，坐下未验，备餐室未后置，硬失败。 |
| [A3](.lab/mas_design/r004/verification/a3/retained.png) | 24×16×6 | 20/20 | 3221222 | 50.5 | [原机位](.lab/mas_design/r004/verification/a3/compare.png)门内通道新增吊灯和壁面装饰，后排视角被门框部分遮挡。四区位置成立，阅览、藏书和等候可辨，但两处座面受阻，灯下偏暗，左前室仍只有普通桌面，未证实还书交接。 |

### 隔离装配诊断

在四题全部结束后补正 `content_mounts`。工具对冲突子件逐个换面测量，不替代理选择或组合。首次[诊断启动](.lab/mas_design/r004/verification/diagnostic.log)因父目录不存在，模型未调用。补建目录后 15:15:37 至 15:15:59 在本机以原配置单次核验，见[日志](.lab/mas_design/r004/verification/diagnostic2.log)、[原稿、复交、选择、实测和复建](.lab/mas_design/r004/verification/diagnostic/new/summary.json)。只取已有两份无效稿，未重新生成场景。新调用 E 两次、Q 两次共 6.040 秒，另两次检测 1.141 秒，含复建总时长 22.58 秒。仅核查 E 选择、网格与 Q 独立辨认，不调用 D/F 选稿，不计正式采纳或分数。

[原站位](.lab/mas_design/r004/verification/diagnostic/new/base-station.png)和 [Q 原选近景](.lab/mas_design/r004/verification/diagnostic/new/base-high.png)固定，沿用原空桌 `level1/room2/pair1/top1` 和原基底 `bc93d239`。两稿各有 12 个实测单件动作，E 每稿只选一次。每项单独执行还剩 1 对穿插，组合后整套重检。实际新增路径前缀 `level1/room2/pair1/portable1/module`，只追加 A 的 1 至 4 或 B 的 1 至 5，底件均实接触，侧位和邻组未失，原正面仍受阻。按配方各自独立编译后均与试建网格签名一致。

| 实稿 | 旧回执与新选择 | 实际装配与穿插 | 观察与边界 |
|---|---|---|---|
| [A 站位](.lab/mas_design/r004/verification/diagnostic/new/content-t2-A-station.png) / [近景](.lab/mas_design/r004/verification/diagnostic/new/content-t2-A-high.png) | [旧](.lab/mas_design/r004/verification/new/requests/c90b1b88b3484ae28466558ed3f1b1bf.json) / [E 新](.lab/mas_design/r004/verification/diagnostic/new/requests/f933dff3cc254337a4c4be99cb870d34.json) | 盖 2 由顶到前，嘴 3 到右，把 4 到左。3 对降至 0 对。网格 `3955ebfdae` | 站位像素 1286、294、0、290，近景 3132、635、0、609。Q `917374f2` 仅见酒红体和黄铜块。盖已侧置，嘴完全遮挡。 |
| [B 站位](.lab/mas_design/r004/verification/diagnostic/new/content-t2-B-station.png) / [近景](.lab/mas_design/r004/verification/diagnostic/new/content-t2-B-high.png) | [旧](.lab/mas_design/r004/verification/new/requests/08b51e94455e4c67ace395fa0bff075a.json) / [E 新](.lab/mas_design/r004/verification/diagnostic/new/requests/11901e39b7f14cb9b23ac6229ce1fe97.json) | 盖 3 到左，嘴 4 到右，把 5 留顶。3 对降至 0 对。网格 `f0dea101ef` | 站位像素 140、768、341、0、148，近景 342、1698、867、0、317。E 把 3、4 误称为嘴、把。Q `4a3d1a74` 可认底座、方体与竖条，嘴仍完全不可见。 |

两稿达到结构差异条件，均无法辨认为带把手茶壶。正式题中没有一次从双稿盲辨、单参数返工到 D/F 保留与重开的内容闭环。旧案诊断只证明可从冲突稿得到真实结构，未改变此结论。

### 回归与交接

材料和灯具差分另查 [W4 逐稿清单](.lab/mas_design/r004/w4/witness/audit.json)。B 的 178 个变化只涉及工作台 3、4、7、8 的 162 个叶件和对应任务灯的 16 个叶件。A 的 217 项均在其五张工作台及对应任务灯内。通信馆两次均只动第三组九个叶件，回退后零差分。下午茶和 A3 核查前后的承载面图、入口和近景均为零差分。

装配补正提交 `5709972`。该补正只做了上述两份旧稿真实选择和回归，没有再开一批新建。[最终十模块 137 项](.lab/mas_design/r004/regression.log)全部通过，耗时 185.20 秒。覆盖内容试建、实测换面、重复选件和组合碰撞拒绝、两稿与修订实建、可移植样件、布局与续试、使用面、活动、构件复核、首层及跨室复核、建筑。夹具覆盖保留路径，不能充当自然生成成功例。前两次专项与本次有重叠，未跑全仓。8 个改动 Python 文件通过 Ruff 检查及格式核对。四份诊断分与本节证据链接复核通过。

15:19，UTC+8。生成、局改、取证、诊断和回归进程均已退出。下一缺口是把 E 说的部件、实际挂面和 Q 双图中缺失的形态对应起来，并验证真实 D/F 的保留或否决。布局 D 的净距引用仍待实证。仅本地提交，未打包、推送或调整调度。等待审阅。

## 005　C2.74　四板块接线与独立候选验证

2026-12-26 15:26 至 15:33，UTC+8。按主目录 [并行协议](MAS_PARALLEL.md) 执行。起点 `9ca7ec1` / C2.73，候选分支 `mas/integration-r005`，工作树在主目录 `.lab/mas_design/integration-r005`。候选版本和共用测试提交 `cba8cf4`。主线最新审阅登记 `7d9262b` 未改动。未合回主线。文档仅更新 Markdown，详见 [设计 76](spec/design/76-mas-integration.md)。

本节证据以主目录 `D:/TongJi_Bache/RIKA/world_builder/.lab/mas_design/r005/` 为准。WIR-C2 与资产为源，坐标右手 ENU，长度米，角度弧度，图像水平视角度。未开始正式生成。未使用模型、改配置或复制凭据。

- **源码与兼容性**　`baseline.json` 确认解释器为主目录 `.venv/Scripts/python.exe`，wb、应用、板块、测试和取景模块均来自候选。每次调用前由 `candidate_source.py` 校验工作树、分支和导入来源。以候选为工作目录，运行 `../../../.venv/Scripts/python.exe -Xutf8 -u ../r005/smoke.py`，`baseline-smoke.log` 记录 28 项通过，70.38 秒。覆盖布局选择与保护、内容试建、旧装配接触与复用、匿名图像权限和交接。升级版本后 `tests/test_mas_integration.py` 两项通过，见 `common.log`。这两组均为兼容验证。
- **历史复测**　`legacy.py` 读取 r004 四份源文档与资产，复核重开后构件签名。两份旧装配按原镜头复测，站位与高位分别保留 A 第 3 件、B 第 4 件的零像素结果。原正面受阻与侧面可达仍分列。记录见 `legacy-baseline.json`。无新题生成，未将遮挡认作缺件。
- **提交边界**　`audit_tracks.py` 逐提交检查可改路径、新增文件、函数签名与接线保留区，并以 `git merge-tree` 验证试合并。清单 `tracks-initial.json`、`tracks-prepared.json` 均对应起点五条分支。仅供预检，接收前还须核对板块日志、设计、专项证据和实际调用方。未提交工作不进入候选。
- **原话与镜头**　15:27:34 在 `sealed.json` 封存 W4 原文和一题不同用途的未见原话，以 UTF-8 和 LF 计散列。未见题不写入板块文档和调试用例。W4 与 1.15 及 r004 相同。原 C2.51 五个机位、C2.69 的 entry 与 cross、base64 的十一机位存于 `cameras.json`，逐个核过原图宽度和文件散列。前两套的入口和斜向镜头相同，base64 单列。相机只供保留稿取证，未传生成逻辑。
- **实跑准备**　应用驱动沿用 Workbench 和 CreationFlow，核对封存原话与冻结提交，保存调用、拒绝、试建和正式实物，局改仅操作重开后的独立副本。待审阅确认首批合并范围后记录具体 SHA、接线和候选头，再执行正式生成及大回归。证据不可覆盖，未触发单列。

### 15:33 板块状态

| 分支 | 已提交头 | 进度与待核查的生产路径 |
|---|---|---|
| mas/layout | 9ca7ec1 | 开发中。核对 D 选择对象与两端净距、方向、站位变化和最终保留稿，防止用总可达数覆盖局部损失。 |
| mas/content | 9ca7ec1 | 开发中。日志自报旧专项 12 项已过，尚无就绪提交。验 E 自选特征和挂面与实物路径是否对应，观察后的单因素修订与 D/F 保留或回退分列。 |
| mas/geometry | 9ca7ec1 | 开发中。检查新结构是否由 E 明确选择，旧行和可移植装配契约保留，复查接触、间隙、编辑、复用和重开。 |
| mas/vision | 9ca7ec1 | 开发中，待接口确认。集成保留 content_trials.record_geometry 与 describe。原站位、原近景、匿名补拍和同一件号绑定，实测与 Q 判断分开传递给 E、D 和 F。 |
| mas/handoff | 9ca7ec1 | 开发中。核对跨室实物路径、取用至主区和 F 的真实输入，区分设计约定与用户硬要求。 |

五线均有在途修改，尚无就绪提交。未试合并其他线，正式样本数为零，未作 1.15 评分。基线流程已结束，等待审阅决定实跑范围。

### 15:55 冻结范围与两次实跑

本节证据均在主工作区 `.lab/mas_design/r005/`。候选树为同级 `integration-r005`。按协议 1.1 保留各线提交历史，依次合并布局 `d53cc1f`、物件 `f2c556d`、几何 `1dd953b` 和观察 `009edfa`。范围及函数签名核查见 `tracks-review.json`。接线冻结在 `1f11118`，见 `release-input.json`。跨室 `3c1fac5` 晚于冻结，沿用原有能力。新增灯光材质、建筑外观、自然环境和场景美术均不在本批。新增测试核对 Q 的匿名输入、保留门槛、实际装配测量及既有接口，合并专项 95 项通过（89.43 秒，`combined.log`）。

15:46 至 15:53 通过候选的 Workbench / CreationFlow 串行完成原 W4 和封存新题各一次，再对两个重开副本各局改一次。原话见 `w4.txt`、`new.txt`，封存校验见 `sealed.json`。每题仅一个 Compose-1，均有警告。四次保存与重开通过，局改均只将 `level1/room1/workbench1/top1` 材质从 dark_oak 改为 wine。未重抽。模型原始收发、时序、逐稿数据、保存文件分别见每题 `requests/`、`roles.json`、`events.json` 和 `project/`。

- W4 的 D 原始回执 `eaaf4b66` 选择 A，填入 walkM 5.2 → 4.5 米、差值 −0.7 及代价指标 visiblePct。长句由工具按实测展开。重开网格复测为 4.5 米。第 2、4 桌各南移 0.70 米，E 的北移描述相反。固定第一、二桌使用面对照，包络净距从 1.40 缩至 0.70 米。跟随目标的包络可见率 60.31% → 57.05%（−3.26 个百分点），可见像素 1366/2265 → 2297/4026。B 转向后是 2.4 米、0.30 米、33.82%。这些数据只证明几何关系。D 交回工序核实，Q 对两室回了六项重复编号，首层抽查未完成，整题 F 虽给通过仍只能留草稿。
- 两题 E 都看到了真实基底和匿名观察，均写出两种意图。W4 的原话特征仅 2/4 逐字匹配，新题 0/4。两次均在内容方案校验处停止，内容试建、单因素修改、桥接和内容保留均未触发。W4 的布局 A/B 与新题后续旧装配的两次试建另列。
- 新题 `events.json` 从零计数。第 17、19 条中 D/E 已选工作台顶面及空区。第 23 条转交只留工作台组、问题及正面状态。第 51 条 Q 重选该组，第 55 条 E 选 add。第 57 条 existing.paths 又有台面，但 sites 全是地面位置。第 72、94 条两次均选北墙同一地面位置，第 81、107 条拒收，第 108 条退回原资产 `35f39329`。F 明确指出没有落在目标台面。原机位重拍、逐项对账与大回归在继续。

### 调用与保存

[校验索引](.lab/mas_design/r005/index.json)逐项核对候选源码路径、原话、请求输入和图片散列、候选配方、实存 WIR-C2 和编辑前后资产。[逐线实测](.lab/mas_design/r005/tracks-result.json)关联原始回执、盲辨视图、可送审条件、两端量测和未采纳稿。各链接相对主工作区，原话与实物留在本地取证目录。角色数顺序 A/B/C/D/E/Q/F。耗时为角色调用累计和应用起止跨度，单位秒。每次运行另有两次连接检测，计入跨度。

| 样本 | 角色分布 | 调用 / 带图 | 耗时 / 跨度 | 告警 | 源场景 / 建筑资产 |
|---|---|---|---|---:|---|
| [原 W4](.lab/mas_design/r005/w4.txt) | 7/1/6/5/21/9/1 | 50 / 6 | 71.431 / 107.76 | 2 | [225ea337 / dcbbb3e9](.lab/mas_design/r005/w4/project/scene.wir.json) |
| [封存新题](.lab/mas_design/r005/new.txt) | 5/1/6/4/35/22/3 | 76 / 17 | 94.767 / 163.29 | 4 | [742375b5 / 7fac99d5](.lab/mas_design/r005/new/project/scene.wir.json) |
| [W4 局改](.lab/mas_design/r005/edits/w4/audit.json) | 1/0/0/0/1/0/1 | 3 / 0 | 2.542 / 35.84 | 0 | ecad2bbf，独立副本 |
| [新题局改](.lab/mas_design/r005/edits/new/audit.json) | 1/0/0/0/1/0/1 | 3 / 0 | 2.364 / 42.26 | 1 | 7cb82e97，原室内要求仍待核实 |

合计 132 次角色调用、8 次连接检测。仅 Q 收图。W4 原始请求 [6bb40c9](.lab/mas_design/r005/w4/requests/6bb40c97f4e64e30b5e52d98e1158882.json)、[c5c1a17](.lab/mas_design/r005/w4/requests/c5c1a1792e254f6f870231aca8e1e5f5.json) 分别为回复格式和工具字段错误，计入分母。两次生成另有 4、2 条 design_rejected 事件，与请求层错误可能重叠。两次局改均提交“只把选中的这个部件改成酒红色，位置、尺寸和其他构件保持不变。”[W4 前](.lab/mas_design/r005/edits/w4/before-leaf.png) / [后](.lab/mas_design/r005/edits/w4/after-leaf.png)及[新题前](.lab/mas_design/r005/edits/new/before-leaf.png) / [后](.lab/mas_design/r005/edits/new/after-leaf.png)分别改变 21,243 和 34,534 像素，等于台面可见像素数。尺寸、其他叶件与原稿不变。

### 逐线判定

- **布局，W4 采纳一次。** [时序](.lab/mas_design/r005/w4/events.json)中 D [aafe5a3e](.lab/mas_design/r005/w4/requests/aafe5a3e23404a8f963ff8ecc1d0eab4.json) 定对象与步行目标。E 三次提案，四次因编号、边界或操作面冲突无效，[cd0903e9](.lab/mas_design/r005/w4/requests/cd0903e99b85406ab7c38ef2e70d6fdd.json) 给出最终两稿。Q 分别观察 [c6ca5812](.lab/mas_design/r005/w4/requests/c6ca58126011491c8e7c6d30a9ddea1a.json)、[4da31a45](.lab/mas_design/r005/w4/requests/4da31a4519514753902ce501bec27698.json)、[001a773a](.lab/mas_design/r005/w4/requests/001a773aaab6442f853f9e6440a26655.json)，D [eaaf4b66](.lab/mas_design/r005/w4/requests/eaaf4b66c5c9498880f42505bc0545bf.json) 作数值选择，[baa5a912](.lab/mas_design/r005/w4/requests/baa5a912a36341ad84943c23e561747b.json) 交回未验活动。A 相对原案只改第 2、4 台及对应工作灯，分别 42、45、4、4 个叶件。B 旋转四台，改 165 个叶件。[复建](.lab/mas_design/r005/w4/witness/audit.json)核对 A 与保留稿四组无丢失。首层 Q [f754c0d](.lab/mas_design/r005/w4/requests/f754c0d217554edc86cc1ca75f709856.json) 回两室各 4、2 条，违反逐室一条，最终 F [a8a8cb7](.lab/mas_design/r005/w4/requests/a8a8cb77f1b34b9db2fa6203cc2d1828.json) 未收到 floorObservations。F 的通过未消除告警。
- **布局，新题未采纳。** D [9fa26a06](.lab/mas_design/r005/new/requests/9fa26a06f611477aa93c68857ffcba9d.json) 自选库内两架的 gapM。A 将两架南移 1.20 米，66 个叶件改变，间距 1.81636 米、步行 0.9 米、包络可见率 31.97% 均不变。B 三次失败，首次操作面出界，另两次实际只改一架。D [28954c8c](.lab/mas_design/r005/new/requests/28954c8c1b0b4202a4244a4d8f94b01d.json) 选 none，无布局 Q 对照。D 把南移写为北移，且把包络间隙误称为站位间距。预览按六位、网格按五位小数取坐标，原始边界差最大 0.000004 米，逐项差值保存在 coordinateCheck。
- **观察，验证至 E。** W4 的 D [72094945](.lab/mas_design/r005/w4/requests/72094945a9384df1b9834cc499171c55.json)、E [72dcd351](.lab/mas_design/r005/w4/requests/72dcd35102304adaa8abc370ef9e77fd.json) 选第一张桌面和第 8 空区。Q [0ca8d656](.lab/mas_design/r005/w4/requests/0ca8d656b90d411d9407a79c837a8247.json) 选 high，[8b485691](.lab/mas_design/r005/w4/requests/8b48569102a94c21ba9a4c089b8d735f.json) 复选仍用 high。[aaa887ee](.lab/mas_design/r005/w4/requests/aaa887eea86646bf973b0e0e2877fc3f.json) 的匿名输入只有编号、像素、锚点、图宽高、支承可见量和请求元数据。第 6 件轮廓有命中，第 5 件在站位 541 像素、高角 0 像素，双图共同可见为 1、2、3、4、6。原状达到送审的最低可见条件。新题 D [5188b5bc](.lab/mas_design/r005/new/requests/5188b5bca0d4407fbaac6888de5860e2.json)、E [9690995f](.lab/mas_design/r005/new/requests/9690995f3d804e0fb43d478af19990b1.json) 定位同类空台面。Q [fb67052c](.lab/mas_design/r005/new/requests/fb67052c3dfe431ab51f85f53869ba07.json) 选 left，[7c28aab3](.lab/mas_design/r005/new/requests/7c28aab37190462c854b4d9e671c837a.json) 明报无编号件，原状不可送审。两次均核对 E 的 baseline.vision 与实际观察一致。没有内容 D/F 收到改稿的实证。
- **物件，方案退回。** E [a1854890](.lab/mas_design/r005/w4/requests/a1854890e89e4b3aaef268c5cfb040b3.json)、[c74e70d0](.lab/mas_design/r005/new/requests/c74e70d0a40444e4a24b2f1a16707fdd.json) 的 features 各有 2、4 项不属原文。各两种文字方案，实建 0/4，修订 0，采纳 0。W4 的刀尺、白模来自更早的 bench_piece 和 studio_plan。新题前期两次遇到工位重复和工序键限制，最终四张桌面均为 none。
- **几何，待验。** 两次均未走到携带 bridge 选择的内容构造请求。所有模型输出中六项桥接行计数为零。专项装配、接口和历史复测分列，旧补建的九项行不能证明桥接。
- **跨室及其他板块。** 未包含新跨室代码，旧 handoff_result 也未触发。灯光材质、建筑外观、自然环境和场景美术四线均未纳入冻结范围，建筑渲染不计自然覆盖。

### 新题旧补建路径诊断

[完整事件](.lab/mas_design/r005/new/events.json)中的 t2 选中 `workbench1/top1`，可用中心为 (−4.15909, −2.135, 1.11) 米。旧交接链仍有原话、组路径、缺口和站位状态，通过 contentReview、layoutQuestion 到达布局和首层。t5 重新盲辨 [5fd8177e](.lab/mas_design/r005/new/requests/5fd8177e33db4097b985da0a56844de2.json)、[5f47a2aa](.lab/mas_design/r005/new/requests/5f47a2aab38f4a5e9322c7328ef77035.json)。E [b363bf26](.lab/mas_design/r005/new/requests/b363bf26c43d4ac591802ac16e04a4d6.json) 的 existing.paths 含顶面，goal 仍有问题。[e3304807](.lab/mas_design/r005/new/requests/e33048078af841c5bcd8ac7466e37586.json) 已只收到四处靠墙位置、组内清单和缺件描述，不能选择已知顶面。工具只提供楼地面根件。两次实建均选北侧 (−1.79741, 4.365)，底面 Z=0.16，根件支承 0，路径 `level1/room1/assembly1/module1`。首稿 Q 曾误认桌面，实测位置和 F 均不支持这一判断。

- [原门口](.lab/mas_design/r005/new/sight-t5-1-before-doorway.png) / [第 6 稿门口](.lab/mas_design/r005/new/sight-t5-1-after-doorway.png) / [斜面](.lab/mas_design/r005/new/sight-t5-1-oblique.png)。首件为 0.42 × 0.28 × 0.06 米。Q [d3fd311b](.lab/mas_design/r005/new/requests/d3fd311b96b34461bf4f359a0450ee57.json)、F [fcf1cec9](.lab/mas_design/r005/new/requests/fcf1cec9415f4684b8d844910b784757.json) 否决。E [a10207a1](.lab/mas_design/r005/new/requests/a10207a1bfdb4328bb104e70bc6de80b.json) 要求复看斜面及正面。修改顶部件长高，从 0.26 × 0.10 到 0.34 × 0.08 米，移动前件并把细杆从上贴改为下贴，属于多处修改。第 9 稿尝试另加两块桌面和两条腿，发生底件冲突，E 回选第 8 稿。
- [第 8 稿门口](.lab/mas_design/r005/new/sight-t5-2-after-doorway.png) / [斜面](.lab/mas_design/r005/new/sight-t5-2-oblique.png)。Q [3ecae5c4](.lab/mas_design/r005/new/requests/3ecae5c403af459d81889eafb49c306b.json)、F [6a8c4bf](.lab/mas_design/r005/new/requests/6a8c4bfb08864ea7ae4fc39ff3a2fe0e.json) 再次否决。两次试装网格 `044e3875`、`598e2a50` 均未留存。保存后移除构件索引再算网格散列，与原稿和回退事件相同。最终 F [1f57c97](.lab/mas_design/r005/new/requests/1f57c972c3a344a582d5d2c470f327e7.json) 按缺件、跨室、视线及通道缺证拒收，保存警告草稿。
- [最小接线建议](spec/design/76-mas-integration.md)为附带原支承路径和源资产，add 前复测支承，超出地面装配能力时交还内容负责人。本轮不改变交接或特征校验。

### 画面、重开与基准 1.15

[W4 对照图](.lab/mas_design/r005/w4/compare.png)含 C2.51、C2.69、base64 及相对机位。[固定 51](.lab/mas_design/r005/w4/fixed51/views.json)复拍 5 张，entry、cross 与 C2.51 和 C2.69 的世界眼点、目标、水平视角、900 像素图宽一致。[固定 64](.lab/mas_design/r005/w4/fixed64/views.json)另拍 11 张。[入口](.lab/mas_design/r005/w4/fixed51/entry.png)中轴更空，远处单架，原 C2.51 的高窗与前景模型细节减少。[斜向](.lab/mas_design/r005/w4/fixed51/cross.png)已在窗外，窗框遮挡，另见[室内相对机位](.lab/mas_design/r005/w4/station/cross.png)。新题无历史固定镜头，station 随 D 所选的库内架子，工作区另看 arrival、use。

[逐帧差分](.lab/mas_design/r005/view-delta.json)按原尺寸比较 RGB。[W4 同机位复建](.lab/mas_design/r005/w4/witness.png)中 A 与保留稿 7 个镜头零差分。基底对保留稿的入口、第一台使用点各变 5,959、9,031 像素，后排进入前景，近桌工具未换。[新题同机位](.lab/mas_design/r005/new/witness.png)中 A 对原案入口零差分，架前固定视角变 40,570 像素。保留稿与原案 6 个镜头零差分。像素变化不代表画质提高。

[保存后独立检查](.lab/mas_design/r005/supports.json)复测 D 所选叶件及同类兄弟组。用 0.60 米宽、1.80 米高包络和 0.10 米网格，两题各 4 个顶面正面站位连通。台面直接接触叶件数依次为 6/11/6/11 和 0/0/0/0。新题同列间隙 1.87 米，同行间隙 2.78182 米。仅表示当前空桌几何。两题局改前后接触、站位、间隙和构件种类均一致。此项不计应用自主验收。

| 保留稿 | 尺寸，米 | 门内与组正面 | P F I L D V T | 诊断分 | 扣分与结论 |
|---|---|---|---|---:|---|
| [W4](.lab/mas_design/r005/w4/retained.png) | 12 × 10 × 4.2 | 10/10 | 3 2 2 2 3 2 2 | 58.0 | 南门、主通道和独立库成立。入口和外墙少用途特征，排间缩窄，灯下偏暗。两对工位有刀尺、木框和不同完成度的白模，第一与第三桌相似。库内两架各 24 个 book。未证实每组均能看清两道工序，首层复核未完。 |
| [未见题](.lab/mas_design/r005/new/retained.png) | 14 × 12 × 4.2 | 9/9 | 2 2 2 1 0 1 2 | 36.0 | 门内可见桌子，独立库和门洞存在。通用店面，四桌均空且重复，缺设备后的操作空间未验。库内偏暗，工作区和库内三架各 24 个 book。核心实物与跨室内容均缺失，硬失败。 |

两题各一次，分母 2，整题通过 0。按 P/F/I/L/D/V/T 权重 16/18/18/14/16/10/8 加权。未重抽、未补算旧稿、未达到重复抽样要求。

### 16:09 回归和交接

合并专项执行 `python -m pytest -q`，范围为 test_mas_integration、test_content_trials、test_mas_content_revision、test_mas_vision_content、test_mas_geometry_bridge、test_mas_layout_metrics。[13 模块大回归](.lab/mas_design/r005/regression.log)同样使用候选目录和主目录虚拟环境，覆盖 portable、layout_trials、layout_followup、use_routes、activity、fixture_review、floor_review、architecture、cross_review、assembly_faces、handoff、responsibility、draft_observation，201 项通过，267.13 秒。两批共 296 项，未跑全仓。此前基线专项不重复累计。变更 Python 文件通过 Ruff。用 `legacy.py` 对照[合并前](.lab/mas_design/r005/legacy-baseline.json)和[候选](.lab/mas_design/r005/legacy-candidate.json)，四份历史 WIR 与两份旧装配测量一致。仅本地候选，等待审阅验收，未合入主线。

## 006　C2.75　七线试合与分区复核

### 16:29 北京时间 · 冻结前接入表

收到 16:17 验收后在主目录以非快进合并 `9043069`，主线 `5637f13`。核对原主线 `6307d7d` 的审阅与协议未改。新建独立候选 `mas/integration-r006`，工作树 `.lab/mas_design/integration-r006`。证据按主目录定位在 [r006](.lab/mas_design/r006/)。[提交范围](.lab/mas_design/r006/tracks-input.json)按各自 merge-base 核对。只在候选树合并，八次试合结束于 `31defa9`。未取得后续在途分支改动。主目录虚拟环境的 wb、tests 和 tools 均从本候选导入。应用版本 C2.75，源为 WIR-C2 与资产，局部右手 ENU，长度米，角度弧度，水平视角度。

| 方向与提交 | 接入位置 | 冻结前边界 |
|---|---|---|
| 物件 73e3fc5 | content_trials.diagnose | 区分原文和假设，引用校正一次。原承载路径与布局问题分开发送，首层重测。 |
| 观察 2b3a783 | vision_content.record_geometry | 只把原双图与同稿有效补看交给 E。修订引文须在所改稿中成立，不能跨稿。 |
| 跨室 c5e5a4b | floor_review.after_targeted → handoff.review | 保留单室证据，检查当前资产和逐室编号，再由 D 独立决定。指定支承缺件不能转作落地增补。 |
| 外观 fa90f7c | frontage.design → facade_trials.study | 保留 E 请求条件，另查最终门前和街面。 |
| 光材 c42c2e9 | composition.flow.construct_one → design_review.finishes | 仅单实例，固定曝光对照。已有首层证据绑定原资产时只试验，不以旧证据验新光材。 |
| 美术 95fd7b3 | architecture.design → art_review.inspect | 布局后首层复核前，保留已选组及承载组，已有内容保留稿不改。 |
| 自然 8d48181 | open_land.generate → design_review.land | 回写同版分区与实建状态，核对局部选区、步道和水岸。单独实跑。 |
| 布局 0080ea6 | 仅日志 | 未改变 C2.74 的生产实现。几何沿用已合基底。 |

[接线说明](spec/design/77-review-link.md)与[共用专项](tests/test_review_link.py)。7 项隔离测试通过，覆盖写域、图像权限与修复额度、过期补看、支承退回、未决保留、自然参数和光材回退。[合并专项](.lab/mas_design/r006/combined.log)自 16:24:52 起运行，非真机结果。16:18:19 [封存](.lab/mas_design/r006/sealed.json)原 W4、P1 和两项不同用途未见题。[相机清单](.lab/mas_design/r006/cameras.json)只供生成结束后取证，保留 C2.51、C2.69、base64 和 P1 的 base52、verify52。同一题只取一次正式生成，不因未触发重抽。

### 16:35 候选冻结

[合并专项](.lab/mas_design/r006/combined.log) 205 项通过，575.53 秒。主目录虚拟环境执行 `python -m pytest -q`，测试模块为 test_mas_integration、test_mas_content_revision、test_mas_vision_content、test_mas_vision_relook、test_mas_handoff_transfer、test_mas_facade_screen、test_mas_lighting_trials、test_mas_art_review、test_mas_nature_trials、test_mas_layout_metrics、test_mas_geometry_bridge、test_content_trials。随后明确 F 对告警的解释，新增有效否决不重问检查。[末次共用专项](.lab/mas_design/r006/links-final.log) 8 项通过，1.01 秒，替代早先 7 项。合计 213 项，不作为实景通过。Ruff 已检查所有变化的 Python 文件。冻结标识、加载路径和试合提交见 `.lab/mas_design/r006/release-input.json`。下一步由唯一通道顺序提交原题、异题、重开局改，再按相同流程单独执行自然题。只沿用配置中已有的模型与图片授权。

### 冻结后实测 · 接入逐项查证

只验 `mas/integration-r006` 的 [c548a7d 加载记录](.lab/mas_design/r006/release-input.json)。下列事件下标从 0 起。[原话与哈希](.lab/mas_design/r006/sealed.json)、[建筑主辅两题的实物审计](.lab/mas_design/r006/scope-trace.json)、[W4 事件](.lab/mas_design/r006/w4/events.json)、[未见建筑事件](.lab/mas_design/r006/new/events.json)。单位为 WIR-C2 东北天米、弧度，水平视角为度。首层未绑组件表的网格哈希与存档资产哈希分记。

#### W4 模型教室

- D [bf662ac](.lab/mas_design/r006/w4/requests/bf662accd155430f827a449932b30b4e.json) 要查各组切割与装配，却取了材料库 `level1/room1/workbench1/top1`。Q [d5ec81e](.lab/mas_design/r006/w4/requests/d5ec81ef7170425a85faa5be4c2ac478.json) 选高角，[bf1c8c4](.lab/mas_design/r006/w4/requests/bf1c8c46ab7449bcacc39bc4e8a06176.json) 有刀尺与板件可见，未请求补看。E [c29b53f](.lab/mas_design/r006/w4/requests/c29b53f94c3847b7beb7ad5c2c155cfc.json) 转交，D [c0da441](.lab/mas_design/r006/w4/requests/c0da441e4ee34f508d16b772d21d8423.json) 延续该问题，上报布局，未试排。制作区实际另有四组工位。库内另配工作台未违反明确禁令，不按此判硬失败。原有工位生成与附加材料架放不下的告警分记。
- C [4dec0e0](.lab/mas_design/r006/w4/requests/4dec0e08c5a14f1f8c06bed254d91c7e.json) 选制作区第一组。门槛、过道两处目标叶合计各 0 像素，[caf671d](.lab/mas_design/r006/w4/requests/caf671d3990c424ba545ba5575127fd4.json) 补看工位才覆盖 43437 像素。只有一个有效位置，45 退回，没有执行构图改动。E 外观为 work、无货品，未请求屏风试建。E 光材 [f6c8112](.lab/mas_design/r006/w4/requests/f6c8112891e843ffa2ea2ed08a8f2c26.json) 原文引证为空，85 未进入 Cycles 试排。
- 首层 Q [a763897](.lab/mas_design/r006/w4/requests/a7638978c8074a4f93a21d6b76a41308.json) 与 [20698db](.lab/mas_design/r006/w4/requests/20698db9b35145baa57b025bce880284.json) 区分材料库和制作区后，D [c4e5eb6](.lab/mas_design/r006/w4/requests/c4e5eb619af74657b62a6c60f738c677.json) 改查取料交接。56–63 以原资产、主辅室和 t7→t8 绑定，属于自拟供料关系。Q [e2e80c9](.lab/mas_design/r006/w4/requests/e2e80c9b01fc4d728df36487970e2303.json) 把主区台看作书写桌，E [f5c52f4](.lab/mas_design/r006/w4/requests/f5c52f4765fe4940b6558e02bd5e90e0.json) 选装配，[d7e61a4](.lab/mas_design/r006/w4/requests/d7e61a4660c342758c335cc263a970a7.json) 提五件，[c7bfde7](.lab/mas_design/r006/w4/requests/c7bfde78c7074106a441da50ec79b03e.json)、[eeca141](.lab/mas_design/r006/w4/requests/eeca14145a21496b9e76be56c728beec.json) 自选修正。Q [8be67a4](.lab/mas_design/r006/w4/requests/8be67a471d874dd3ae96fafe242228df.json) 只见实心块，E [cd1ead4](.lab/mas_design/r006/w4/requests/cd1ead462b124cd3b3eaaae5399e0053.json) 加四件。对比[第三稿](.lab/mas_design/r006/w4/sample-t7-draft3-view1-front.png)和[第四稿](.lab/mas_design/r006/w4/sample-t7-draft4-view2-front.png)，多出凸条，更像有盖盒。Q [1732ec7](.lab/mas_design/r006/w4/requests/1732ec7960a54eb6a4a419799ca1df3c.json) 未确认取料，E [060e602](.lab/mas_design/r006/w4/requests/060e6025d7fa493da6519d8a1be35eb0.json) 主动停止。77 回退，辅室未落件。F [e3fd90d](.lab/mas_design/r006/w4/requests/e3fd90d2a0ba427992d01a9b573c45d4.json) 收到未决项并拒收。没有由新样件证实材料库存取。

#### 未见建筑 · 器材借用

- 13、29 由 D [102cbd9](.lab/mas_design/r006/new/requests/102cbd9966994d60aa8473f20769e54c.json) 指向 `level1/room1/altar1/displayCounter1`。Q [06b32a8](.lab/mas_design/r006/new/requests/06b32a861b894bd998977fa7077283e2.json) 看站位和正面，空面无编号目标，8 个点未纳入实物证据，补看为 empty。E [0b815ed](.lab/mas_design/r006/new/requests/0b815ed7bba94707a7f189e84c3616fb.json) 通过原话与假设区分，提出并排和前后错位。A [7f0847e](.lab/mas_design/r006/new/requests/7f0847e0d1f7495dbf7ae44528915911.json)、[3343a6d](.lab/mas_design/r006/new/requests/3343a6da8e474053b82ddde4aba2e564.json) 和 B [bc3e358](.lab/mas_design/r006/new/requests/bc3e358b28484dbcb8e1e61875cb2bbe.json)、[45d3f48](.lab/mas_design/r006/new/requests/45d3f48566c54838b2a30eb157f25377.json) 共 4 回，带名称的装配表 2 种，去名称剩 1 种，前后偏移始终为 0。两杆直接挂在 0 号支承，桥需要共同长方体父件的同一面，22、26 拒建，24、28 拦原样重交。台面 A/B 新实建 0，无可供 Q 与 E 继续观察和修订的稿。31 无独立可排重复组。两题均未证实有效 relook 到实物改案。
- E 外观为 retail、无货品，未发起屏风。C [ad6372f](.lab/mas_design/r006/new/requests/ad6372f6b0de43ac8316e143012039a7.json) 选 `room1/reception1`，从过道、库房架位都没有目标像素，补看达 48920 像素，仍只一处，37 未改。两题均保留街面实拍，不能把原立面算试建胜案。
- **异室派工绕过承载约束**。38 已重测主室空台面，42–54 追查的是库房取送。共享入口 [fixture_review.review](wb/fixture_review.py#L341) 因目标切换至 room2 清掉 support，56 Q [ab4761d](.lab/mas_design/r006/new/requests/ab4761d1271247dd95ea1fbc82e3face.json) 引了原句却取同名异室 `room2/altar1`。60 E [9a4dafe](.lab/mas_design/r006/new/requests/9a4dafe1336842b3aedeaef64c901adb.json) 收到 4 个落地点，误当可用台面。另计[地面预览](.lab/mas_design/r006/new/inspect-t5-preview-front.png)与[地面改稿](.lab/mas_design/r006/new/inspect-t5-trial-front.png)。F [cb3fd09](.lab/mas_design/r006/new/requests/cb3fd09f989d404084c82c7845994601.json) 明确底高 0.16 米、顶高 0.28 米，形似成对金属块。89 通行未核过，反复冲突后 104 回滚，106 重测、127 末稿仍为 d1548c66，未留下 assembly1。最终 F [ab60d72](.lab/mas_design/r006/new/requests/ab60d7242a71404ba7ce74d44f4b9303.json) 收到未决，柜台与货架均缺核心物，取送关系未成立。
- 本轮保留冻结代码。下次由集成端在同一入口保留跨室原句与绑定来源，分开“当前室可写”和“原要求有效”。先验当前资产，再把同一承载义务带到 Q 和 E，异室同句也不给落地点，退还内容或跨室主责。独立活动仍可另查。补异室原句、无关异室、过期资产和实际回退的专项。不得因组末名相同把另一件认作原支承。
- 106–126 已在回退后的网格复核各室。D [4367ee6](.lab/mas_design/r006/new/requests/4367ee6a1e764905b17911fe2e0e2c00.json) 发起跨室，Q [71eaf27](.lab/mas_design/r006/new/requests/71eaf2770796446e8e34756c8af4df71.json) 认定用户指定装配，E [0c37327](.lab/mas_design/r006/new/requests/0c373270ca58457887916c38c9a77605.json) 选另一接待台 `room1/reception1/top1`，Q [8a866d4](.lab/mas_design/r006/new/requests/8a866d4309d949d7b7c63bb8f4584346.json) 只见台灯和纸，E [4cd0461](.lab/mas_design/r006/new/requests/4cd04614517245fe84b0c8553e73b0b8.json) 要在空区组装。[8466a73](.lab/mas_design/r006/new/requests/8466a7302acb48b18a82c4121725d993.json) 交了六件，超过 3–5 件首稿范围，123 撤销。未发生辅室复制，未完成主辅交接。
- **光材有实拍和选案，未采纳**。E [c32c2d4](.lab/mas_design/r006/new/requests/c32c2d4aaaf24968b72d5d457c8ec1eb.json)、[d048e1a](.lab/mas_design/r006/new/requests/d048e1afac1044aa99037b9c5b041300.json) 选接待台 top1 和 panel1，同眼点、70°、AgX +1.5 EV、Cycles CPU 12 样本。台面亮度中位数和暗像素分别为[原稿](.lab/mas_design/r006/new/lighting-t2-item_borrow_station_0001-base.png) 20.18 / 5750、[浅色](.lab/mas_design/r006/new/lighting-t2-item_borrow_station_0001-trial1.png) 38.33 / 0、[深色](.lab/mas_design/r006/new/lighting-t2-item_borrow_station_0001-trial2.png) 17.06 / 6111，台面共 7589 像素。原画面台灯下的纸和木台可分，实物仍缺。E [c184754](.lab/mas_design/r006/new/requests/c1847540bb144581a0f1d52ca415d79a.json) 选浅色 46571da7，140 发现首层原证据绑定，退回 aad2a479，重开 WIR 为 walnut。后续需重绑候选、复测支承与使用面、复拍相同首层视点并重做逐室辨认和 F 验收，保留全部原未决。不能把亮度变化当作补齐器材。

#### 两次自然任务 · 单独计数

[原 P1](.lab/mas_design/r006/p1/events.json)与[未见自然题](.lab/mas_design/r006/wild/events.json)均为 OpenLand-1。均由 E 在实建分区选定位置、眼点和朝向，工具按原分区校验移植并产出俯视、人视和遮挡表。E 读取量测摘要作取舍，不把这些帧算作额外的 Q 图像调用。均未请求 C 稿。效果按保存原稿评。

- P1 的 E [08854b6](.lab/mas_design/r006/p1/requests/08854b68744a46aa9b0f9837a22b70ff.json) 选 land2，站 11 看 17。[eb622ff](.lab/mas_design/r006/p1/requests/eb622ffdca3f45c99305aa3c65ad6ac6.json) 试移 2 棵、3 棵，320 × 192 [逐像素核对](.lab/mas_design/r006/p1/nature-delta.json)俯视变化 758、1000 像素，人视都为 0。[f88d04b](.lab/mas_design/r006/p1/requests/f88d04b92b2e4d18b045f9ca6c0fbc17.json) 保留原稿合理，口述步道清晰缺证。F [4957403](.lab/mas_design/r006/p1/requests/49574030e81a4ec996179431bad7ac25.json) 通过。按[地格](.lab/mas_design/r006/p1/grid.json)查 360 × 240 米，主溪大致东西向，两岸按局部河轴分南北，不能把南北计数当作东西。47/47 果园格中心在场地东半部，分处北 12、南 35，中心高差 17.76 米。草甸 37 格中 28 格接溪，林区地格 57/57 在北岸。林下步道 256.512 米，最大分段坡比 5.1%，仅中心线。
- 未见自然题 E [133c66d](.lab/mas_design/r006/wild/requests/133c66d8bbde4d5e875d16712a99f218.json) 选林缘 13、步道 31 看水面 0，[6778094](.lab/mas_design/r006/wild/requests/6778094e1e2145cfa99c9b7f590117ed.json) 两稿各移 2 棵。俯视变化 1471、1178 像素，人视仍为 0，受测移植树在三稿人视均未命中，水面均 1741 像素。[e244708](.lab/mas_design/r006/wild/requests/e2447089dee3435eb0378929de38919c.json) 保留原稿。F [5d58d36](.lab/mas_design/r006/wild/requests/5d58d363198745eba9c1e78abde146ac.json) 通过却漏查步道终点。[地格](.lab/mas_design/r006/wild/grid.json)和[原参数复测](.lab/mas_design/r006/wild/nature-delta.json)显示主水体为 pond。西侧林地有 127/153 格中心在西半部，湿地 131/131 在东半部。两段中心线长 352.056、126.441 米，最大坡比 0.9%、0.4%，相距至少 43.017 米。第一段中途最近距主水面边缘 4.747 米，两个端点距岸 27.549、63.363 米。第二段端点距岸 158.103、59.406 米，未形成通到主水岸的连贯游径。水平线段投影不含路面宽度和小洼水，不能据此断言人绝对走不过草地。

### 17:00 · 唯一应用通道结束，离线取证中

16:35:15–16:59:34，使用主工作区虚拟环境在隔离候选工作树执行 [batch.py](.lab/mas_design/r006/batch.py)、[edit.py](.lab/mas_design/r006/edit.py)、[land_edit.py](.lab/mas_design/r006/land_edit.py)。运行时检查 HEAD、工作树及 wb 来源。经 Workbench 和 CreationFlow 的 [run.py](.lab/mas_design/r006/run.py) 依次提交封存原话，正常确认或接收告警稿，未重抽。DeepSeek Flash 沿用原配置。[全分母回执](.lab/mas_design/r006/receipts.json)核过输入摘要、图片授权和文件，含操作耗时。8 次执行另各有 2 次连接检查。生成共 181 次角色调用，27 次带图，均为获授权的 Q。局改 10 次。均为单次候选，有效样本量不足以报告稳定性。

| 样本 | 生成调用 / 带图 | 生成墙钟 / 角色合计秒 | 告警、末次 F | 局改调用 / 墙钟秒 | 重开与局改事实 |
|---|---|---|---|---|---|
| W4 | 59 / 9 | 114.81 / 77.151 | 5，拒收 | 3 / 24.56 | 两次重开，room1/archive1/case1 单件酒红色 |
| 未见建筑 | 88 / 18 | 180.07 / 113.599 | 3，拒收 | 3 / 20.39 | 两次重开，room1/reception1/top1 单件酒红色 |
| P1 | 16 / 0 | 113.49 / 20.662 | 0，通过 | 2 / 303.29 | 两次重开，land1 草丛 234→247、林下植被 320→328 |
| 未见自然 | 18 / 0 | 129.52 / 22.716 | 0，通过 | 2 / 327.90 | 两次重开，land1 灌丛 624→643、林下植被 1220→1252，乔木 294→302 |

重开 8/8。四次编辑均保留原稿，选区外签名或实例、建筑几何边界无变。局改目标只要求增加低矮植被，未见自然却连带增加乔木，严格局改不能通过。分区审计的 passed 仅指边界隔离。按[分区规约](spec/design/32-land-regions.md)从 geometry.landRegions 读取现状，settings.parametric 仍是初始分地依据。四份局改收据分别见 [W4](.lab/mas_design/r006/edits/w4/audit.json)、[借用站](.lab/mas_design/r006/edits/new/audit.json)、[P1](.lab/mas_design/r006/edits/p1/audit.json)、[湿地](.lab/mas_design/r006/edits/wild/audit.json)。

[W4 逐室](.lab/mas_design/r006/w4/room-check.json)九组正面均可达。0.60 米包络测得材料库台面和主室四张 top1 都能从入口到达，四处主室站位内部连通，台面直接接触件数分别为 5、10、7、10。相邻组投影净距为 0.24 和 1.52 米，不能把窄缝算通道。库中两书架各 24 本。[未见建筑逐室](.lab/mas_design/r006/new/room-check.json)四组正面可达，两室 displayCounter1 直接接触均为零，库中 24 本书。两题改色后复测相同。此时仅在执行离线镜头和回归，不改代码，不并入主线。

### 17:05 · 对照进行中

建筑[原镜头对照](.lab/mas_design/r006/w4/paired.png)与 [base64 逐帧](.lab/mas_design/r006/view-delta.json)完成。C2.51、C2.69 的 entry/cross 严格同眼点、目标、水平视角和 900 像素宽，C2.75 入口近墙与桌遮挡、横看可见模型和刀尺。base64 独立复拍 11 帧。paired 末行是面积最大的材料库跟随位，不能代替制作区，待补另一室。两题的调查台面站位、近景与入口在基底和保存稿间逐像素一致，编辑镜头分别只变化 4615、30328 像素，与叶面可见面积一致。见 [W4](.lab/mas_design/r006/w4/pre-post.png)、[未见建筑](.lab/mas_design/r006/new/pre-post.png)。[建筑索引](.lab/mas_design/r006/index.json)校验 11/11、6/6 个入口或组正面抽样。自然离线取证 PID 38852，P1 基底和两稿已重放，原机位、湿地、另室补拍与大回归继续串行处理。局改无需再次提交。

### 同机位、实测关系与 1.15 诊断

- [W4 街面、门槛、剖视与工位](.lab/mas_design/r006/w4/saved-rooms.png)里，南向青绿色门窗有明确开间，沿街效果与借用站相近。入口前后留空多，右侧空场未用于扩展制作区。门槛仅能看见左侧局部陈设。固定 entry 失去历史样本的中轴纵深，cross 还能认出刀尺和吊灯。另拍制作区[随室入口](.lab/mas_design/r006/w4/station-level1-room2/entry.png)与[横看](.lab/mas_design/r006/w4/station-level1-room2/cross.png)，可见两列桌间主通道。四个实际使用面分别看到切垫刀尺、框条装配、图纸比样、带屋面的模型，单张桌不都同时具备裁切和装配。库房另有板料与工具，不能仅凭书架判定无材料。[20 对跨室站位](.lab/mas_design/r006/w4/interior-links.json)均可在楼板内连通。工作面排布有变化，固定曝光下窗亮桌暗。
- [借用站街面、门槛、剖视与使用面](.lab/mas_design/r006/new/saved-rooms.png)里，门口正对空厅与后窗，柜台偏左，接待台上为纸与台灯，架子上是书。原入口视线不见核心物。室内[4 对跨室站位](.lab/mas_design/r006/new/interior-links.json)均可通，库中架前到接待台正面 18.7 米，到 D 原选展示柜正面 21.1 米。这是按 0.60 米方形包络在楼板内走格，未证明可携物、可取用或看见用户要求的器材。
- [P1 对照 C2.51](.lab/mas_design/r006/p1/fixed-base52.png)与[对照 C2.52](.lab/mas_design/r006/p1/fixed-verify52.png)各 9 帧，原眼点、目标、正交跨度或水平视角及 840 像素宽。两套旧步道眼位的新图均有近处树冠挡住视野。按[当前分区和两端](.lab/mas_design/r006/p1/relative.png)回看，林下步道连续，林缘灌木可辨，东侧果园随坡折转，树列和溪岸材质单一，地块切边生硬。未逐段证明净空。保存网格 3ae1ef83 与[基底复建](.lab/mas_design/r006/p1/land-audit.json)相同，ec72d13、bc810c0 仅 land2 改变。
- [湿地全景、分区及四个路端](.lab/mas_design/r006/wild/relative.png)能见林缘和水洼，但主水体是封闭池面，水洼与沙地边界呈直角拼块。望岸一侧有大石遮挡，另一些端点只有狭窄的水带。未形成连续海湾及可证实的观鸟空地。保存网格 a783feda 与[基底复建](.lab/mas_design/r006/wild/land-audit.json)相同，a9a1c23、503592d 仅 land1 改变。
- 局改见 [P1 同位对照](.lab/mas_design/r006/edits/p1/compare.png)、[变化](.lab/mas_design/r006/edits/p1/changes.json)、[湿地同位对照](.lab/mas_design/r006/edits/wild/compare.png)、[变化](.lab/mas_design/r006/edits/wild/changes.json)。平面图分别变化 3872、5622 像素。湿地保留初始密度字段，修改生长分布同时改变上层，林冠簇 1307→1345。下批须按原分层及选中动作复查，不能只看分区签名。

按 [1.15](MAS_GAME_BENCHMARK.md) 顺序 P/F/I/L/D/V/T，建筑权重之和 100，自然预先剔除 F、I 后为 64。按保留稿人工评阅，每题一份。视线、支承与高度证据缺口不按通过。

| 题目 | P | F | I | L | D | V | T | 分数 | 主要扣分与判定 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| W4 | 2 | 2 | 2 | 2 | 3 | 3 | 2 | 56.5 | 工序变化可辨，主区偏小，入口和库房证据不足，告警稿 |
| 未见建筑 | 1 | 2 | 2 | 1 | 0 | 1 | 2 | 32.0 | 入口主视线空，核心物缺失，硬失败 |
| P1 | 3 | — | — | 2 | 3 | 3 | 2 | 66.4 | 果园与林下层次成立，沿路遮蔽未查全，林缘与水岸过渡弱 |
| 未见自然 | 1 | — | — | 2 | 2 | 2 | 1 | 40.6 | 海湾形态和到岸游径未实现，局改影响非指定植被层，硬失败 |

建筑 0/2、自然 0/2。两条线各为固定 0/1、未见 0/1。没有新增设计效果通过的结论。工具确有实建和拒收，未见由新分支试稿进入正式保留稿的净改善。

### 17:21 · 补拍及回归

[制作区曝光](.lab/mas_design/r006/w4/lit-room2/room2.png)和[器材库曝光](.lab/mas_design/r006/new/lit-room2/room2.png)均按 arrival/room2 固定相机、AgX +1.5 EV，窗前柜体暗，工作台仍可见半成品。历史兼容 [旧 WIR 与样件](.lab/mas_design/r006/legacy-candidate.json)相对 r005/legacy-baseline.json 仅 app、head、root、wb 不同。四份旧场景和两件旧样件的摘要、构件与量测不变，不计正式生成。[大回归](.lab/mas_design/r006/regression.log) 17:12:17 启动，PID 32544，已输出 144 项。模块为 test_portable、test_layout_trials、test_layout_followup、test_use_routes、test_activity、test_fixture_review、test_floor_review、test_architecture、test_cross_review、test_assembly_faces、test_handoff、test_responsibility、test_draft_observation、test_composition、test_recovery、test_frontage、test_habitat、test_land_regions、test_spatial_land、test_stands、test_journey。在此会话结束前不启动其他应用或 Blender。r006 暂不合回主线。单件线独立 G 题对已登记，待串行窗口，另计分母。

### r006 交付 · 17:23

大回归 371 项全部通过，660.16 秒。另有冻结前组合专项 205 项、共用专项 8 项。冻结后只补本记录。应用与回归均已退出，固定和未见场景各两项全部在案。结论为工程验证完成、整题 0/4。保留 c548a7d 的实际失效与未触发记录，未改分支代码或主线。待后续候选修复后由审阅决定是否接收。

## r007 · C2.76 · ReviewLink-2

12 月 26 日 17:33，独立候选自 r006 交付 ee95bf0 建立，保留 d0a2cae 的审阅记录。九线分别试合物件 5b5b438、几何 90c327a、跨室 55cacb4、观察 83303ae、布局 7bd3b36、光材 ebf08d2、外观 126cc98、美术 392e31d、自然 f53c23c。首组 17 模块 248 通过后追加几何 8eb3bbb，未引入后续自然提交。范围与证据见主目录 `.lab/mas_design/r007/{tracks-input.json,tracks-reviewed.json,tracks.log,links-first.log}`。已封存 W5、P1 和两道独立未调试题。17:30:35 单件线释放模型窗口。当前串行复核副本来源、转交和使用面保护，尚未启动应用生成。r006 保持隔离。

### 17:40 冻结前复核

- `links-first.log` 原始 160 通过、12 失败、8 项启动错误。Windows 默认 pytest 临时目录拒绝访问，改用本轮新目录。物件输入比较的替身现在强制核对 limitM；接触核验位于实建后、首次观察前，隔离的提案替身没有网格，不能计作验证。物件指令保留统一 DESIGN 常量。修正后相关 72 项通过，收紧同件补看令牌后 50 项通过，两批有重叠。四份旧 WIR、两份旧实物与原基准相同，详见 `links-repaired.log`、`final-wiring.log`、`legacy-pre.json`。
- `prior.json` 用 r006/new 保存网格复核 29、38、56、57、59、60 事件。原实物摘要 d1548c66。room1 的 displayCounter1 任务换到 room2 时同一引文保持 protected，禁止 use。伪造过期交付信息也被拦下。仅诊断，不计入新生成。
- 九线均保留原角色与额度。内容试建显式启用外部双支点，既有其他单支点入口未扩展；逐根核验与副本来源分开。观察只用本稿本件的补看引用，逐室异议回到原局部报告。跨室保持唯一 after_targeted。布局拒收也传回问题，构图连入选择和检查点。光材移到首层复核前，核对终稿或重验原稿。外观后置只读建议，layout 写回未授权。自然仅接路径视点，未加入 c2b0d0e 的层编辑变更，局改必须核验层差异。
- 原始对照为 W5 的 C2.51 七镜头，P1 的 verify52、base52 两组。镜头与原图摘要见 `cameras.json`，仅离线取证。使用主环境解释器、候选来源校验和已配置模型。驱动分别交原话、确认、留档及在副本上申请一次局部修改。每题一次，拒收与未保存保留全部分母。

### 首跑与未获采纳的部分

以下相对路径均以主目录 `.lab/mas_design/r007/` 为根。冻结 597d3ba，主环境 Workbench 与 CreationFlow，deepseek-flash，已启用原有图像权限。每题只执行一次。正式角色请求 136，Q 实际带图请求 11。模型 F 返回与应用硬约束分别列出。镜头和实物复算均不参与代理决策。

**W5**　53 次。[c060db9](.lab/mas_design/r007/w5/requests/c060db93a67c473c92823d6c9a1eed30.json) 选择工坊立面，高窗、无外摆，回执 kept，未申请完工复看。D [a23a9ef](.lab/mas_design/r007/w5/requests/a23a9ef671e648e083d208ff7d6ee00a.json) 选西侧第一台 top1，E [9fb0a48](.lab/mas_design/r007/w5/requests/9fb0a483bd314108889be2ec4be69cf8.json) 在 18 个可选空区中改选 existing，Q [ef301ba](.lab/mas_design/r007/w5/requests/ef301ba20bd34a3b96a696d332c95cc9.json) 仅能描述台面色块和竖件。[f11f28d](.lab/mas_design/r007/w5/requests/f11f28d56e614da08051fa6916947e58.json) 选择 ccw，[1762e96](.lab/mas_design/r007/w5/requests/1762e96ecb4f470bab9da66d57f80a53.json) 在额外图中定位 6 号底座，仍不能确定用途。E [f0fb547](.lab/mas_design/r007/w5/requests/f0fb547ac0b348d2ae81ef79693b38d1.json) 提台灯和夹灯思路，4 条原话引用有效。未重新申请可写空区。0 次 mounts，0 份实建，未进单因素修改。已有工位灯另核，不能将“台上方照明”推成缺少桌上台灯。

- 布局 [f9e1c83](.lab/mas_design/r007/w5/requests/f9e1c8386a674d56add6b6bc35adc28f.json) 与 [e9a8260](.lab/mas_design/r007/w5/requests/e9a82609ddaa47f48a20cac45ab38bc9.json) 的原文均正确，参数完全一致。site 仅允许两组 archive，仍两次选受保护的工位，0 次实建。错误文本混列了引文和可选组。构图 [8cff6f3](.lab/mas_design/r007/w5/requests/8cff6f3dfd56421dbed3d158e2e33709.json) 提交房间而非绑定的构件组，未执行。光材 [4f331cf](.lab/mas_design/r007/w5/requests/4f331cf581454bdb8f57860e3c634085.json) 请求 4 组，超过上限，未试换材质。
- 事件 70 允许沿用已有实物。E [ac6113b](.lab/mas_design/r007/w5/requests/ac6113b775264bed91ec52851ac3d493.json) 和 F [6b91d7d](.lab/mas_design/r007/w5/requests/6b91d7d640164f81b52117b57ef8df3b.json) 认可一台。通行 [b085e54](.lab/mas_design/r007/w5/requests/b085e5412e00478aa9c42fce050212d6.json) 选的终点仍为第一工位，未证明到后墙。末次 F [09e652d](.lab/mas_design/r007/w5/requests/09e652daeab14c81b173e89d8ff6d7c2.json) 回 pass，应用保留三区未绑定与通行待核告警。原始五条告警含重复描述，按草案核查。

**建筑新题**　49 次。[5e0ece6](.lab/mas_design/r007/new/requests/5e0ece6ae1ea4952843767415dd203bc.json) 选普通街面，未申请后验。D [4e780b3](.lab/mas_design/r007/new/requests/4e780b3648b24180a2cd3b64b68c582f.json) 选 room1/lab1/top1。E [f9878e0](.lab/mas_design/r007/new/requests/f9878e07a68d49d981471a9562e9a4c5.json) 在 5 个可写空区之外选择 existing。Q [aebceee](.lab/mas_design/r007/new/requests/aebceeeb773d4b518d44e7dded927af0.json) 和 [bf3ec15](.lab/mas_design/r007/new/requests/bf3ec1585ded4276ab76173e872645e5.json) 只见青灰色块体，未见连接。E [5d56dab](.lab/mas_design/r007/new/requests/5d56dab48427481192823b8e61bc4c77.json) 提出双管直接支承与带底座两种计划。3 条引文已进入交付包，取自后段只提“也放一副”的要求，原任务全文仍在。与 W5 同样在取证后无法新增，实建 0。没有可重排重复组。[3dd44ba](.lab/mas_design/r007/new/requests/3dd44baf70ed49b5b0c2aaaf6c8b29b7.json) 选择接待台，构图实物清单确认目标缺失，转交未改。光材 [845815f](.lab/mas_design/r007/new/requests/845815fb4549466b9dba0ff529f98af6.json) 申请跨室观察，未达同室要求。两题均未触发光材重验与实物采纳。

- [492f3d7](.lab/mas_design/r007/new/requests/492f3d7be15b433b85e3c6bd6575fa75.json) 把 folio 提作目标，[fa156b6](.lab/mas_design/r007/new/requests/fa156b6fa68a45a3a9b94ced25758f27.json) 明确否决。随后 [cdf91e9](.lab/mas_design/r007/new/requests/cdf91e9273b64de89c7d47ef28e8cda1.json) 把样品室同句指向 entry/lab1，[0d53118](.lab/mas_design/r007/new/requests/0d53118157264b98983687738bff584a.json) 未确认实物。事件 70 权责保护识别异室，传入原叶且无落地点，[b8e35bc](.lab/mas_design/r007/new/requests/b8e35bc3ba57450fbf687752cce5df25.json) 选择 defer，72 原样交回。75 的真实清单包含 level1/room1 与 level1/entry。VisionRooms-1 只接受带 room 数字号，76 在发起盲辨前拒绝实际入口地址，after_targeted 中断。保留原告警和末次 [4f8cbb5](.lab/mas_design/r007/new/requests/4f8cbb528c25458d8bce3599db6b8d1d.json) 的实物、取送和方位否决。详见 `causes.json`。这次正确拦截与后续未接通同时成立。

**自然原题 P1**　15 次。E [494350c](.lab/mas_design/r007/p1/requests/494350cc080c430d879307b65236becd.json) 选林缘，[d0fe6eb](.lab/mas_design/r007/p1/requests/d0fe6eb42fcc450d84f2eb493bcf423b.json) 自提两案。[e75b9ef](.lab/mas_design/r007/p1/requests/e75b9ef1d17d4f37aba50096760980ef.json) 引用原稿树 4.8.0 的俯视 304、人视 16 px。焦点非步道格，最近步道节点 66.78 m，代理未据此声称改善，保留原稿。F [d8b429c](.lab/mas_design/r007/p1/requests/d8b429c2847f445ea2095b818ccb3cdf.json) 返回通过。人视水面原稿 724、A 720、B 724 px。

**自然新题**　19 次。E [b0805a2](.lab/mas_design/r007/wild/requests/b0805a202aaa4dca954871c353a7d87c.json) 选临水树，[b4b3144](.lab/mas_design/r007/wild/requests/b4b3144f136a4da4a60570dc56cccfef.json) 提两案，[d7bf873](.lab/mas_design/r007/wild/requests/d7bf87320afd49e4af8ba62bcafc2596.json) 选 A。焦点距最近步道节点 21.36 m。13.10.1 在 A 的俯视 394、人视 885 px。人视水面原稿 4354、A 4366、B 4444 px。A 仅比原稿多 12 px，不能据树像素增多断言通道或取水视线改善。F [56abc69](.lab/mas_design/r007/wild/requests/56abc697647d4777bc950971a1c6ab4d.json) 返回通过。两道自然题均向 E 提供 trailOptions，均未主动申请第二步道观察，未试 C。代理读本地投影量测，未接收原图。另行离线测量不计作主动观察。

### 17:53 在测记录

应用批次 81856 已退出。4 项生成、4 项局改中产生 7 份新候选且全部重开。另有一项局改原样保留。局改 13 次正式调用，另有 8 次应用执行各 2 次连接检查。诊断文件 `receipts.py` 初次检查未识别新版 Q 的 supportPoints、topPx、zero 三组数值，原错误见 `post.log`。按实际协议补充字段和数值检查后 `receipts.json` 核验通过。未再次请求模型。

- W5 修改 archive1/case1，建筑新题修改 room1/lab1/top1。各仅一叶改为 wine，其他位置、尺寸和无关对象不变。P1 的 land1 林下簇 320→344，草丛 232→261。自然新题 land1 收到 5 次完全相同的 E 提案，均与当前设计一致，被拒。保留原场景且哈希相同，不计局改成功。
- 当前同机位、剖视、独立路径、局改层差异和实物复算会话 96391，证据见 `post.log`、`causes.json` 及各题目录。随后串行大回归。候选未合回主线。

### 建筑实物复核

同镜头文件、编号与投影差异见 `cameras.json`、`camera-distance.json`、`view-delta.json`。场景原点不动，W5 建筑世界平移由 [10,7.5,0] 变成 [15,12,0] m，外包由 20 × 15 × 5 变为 20 × 15 × 5.2 m，原话未约束高度。C2.51 的 7 个世界镜头均按原眼点、目标、水平视场和图宽复拍。[三列对照](.lab/mas_design/r007/w5/world-and-relative.png) 中固定入口隔着窗格，cross 落到街外，工位 1、2 原机位仅见地面和天空。跟随镜头的入口、cross 和前两台局部坐标相同，后三台的眼点和目标各西移 0.1 m。跟随入口仍主要看到大块空地和后架，西排台面多出竖件，东排多出小型框架。不能把固定画面大变计作活动设计改善。

- [工坊街面与剖视](.lab/mas_design/r007/w5/retained.png) 显示顶部采光带、蓝绿开间和连续高窗。实物有西三台的刨体、刨铁、握把与余料，东三台的木槌、凿子及框架。后排两组 supply 各有 4 层和 8 个木料件，另有两组书柜。6 盏带罩工位灯，发光叶下缘距桌面 1.598 m，水平中心偏移 0 至 0.10 m，未测照度。大片同色地面，近景器具简化成块，不能由部件名认定刨、凿均已辨识。
- 6 个 top1 正面均到达，入口路径 12.04 至 18.04 m，单排组间净距 0.90、0.70 m，跨排 16 m。从实测南门正中直走，按 1.8 m 高和 0.60、0.75、0.90 m 宽包络初测，原版和本版都只撞到后墙内衬。原终点伸进了护墙板。实际内表面 Y=6.64 m，距内表面 0.02 m 处停止时三个包络均无阻挡。原始与修正范围分列在 `aisle.json` 和 `finish-reach.json`，该项为独立复核，代理没有走到后墙。
- [检测站](.lab/mas_design/r007/new/saved-rooms.png) 15 × 17 × 4 m。临街有窗、门和入口板，门内正视只有指示板与内门。接待台上有灯和纸册，入口另一台与后间台面是相似的方块。缺两副可辨的取样架，后间开口具备但大面积空置，室内照明图偏暗。入口与后间三组正面都能找到站位，`new/interior-links.json` 室内 0.60 m 走网格连接两对站位 13.3、14.3 m。入口区的两处 top1 在使用面工具中因“未经过目标室前缘”仍未证实，后间一处通过。没有证实取用动作、搬运和入口可见。
- 两题的原始台面与保存稿在入口、站位、左近景的像素差都为 0。局改后同机位变化分别为 6628、26379 px，与目标叶投影面积相同。[工坊改色](.lab/mas_design/r007/w5/pre-post.png) 是柜背板，[检测站改色](.lab/mas_design/r007/new/pre-post.png) 是台面。两题都是单件材质局改，没有重做结构。设置、位置、接触与其他实例详见各自的 `room-check.json`、`edits/*/audit.json` 和 `edits/*/view-audit.json`。

### 检测站首次错绑与后续阻断

- 最早的错误出现在建筑外廓估算 A [24031f2](.lab/mas_design/r007/new/requests/24031f21b01549949f6363f57eef9bc5.json)。入口接待台之外，又把“台上有一副带提手的双管取样架”绑定为独立 lab，后间也按 lab 计量。E [c2c70af](.lab/mas_design/r007/new/requests/c2c70afccf4040cb8565aea0e477d71e.json) 再把两个取样架按落地家具索引，前件绑定 entrance。[ec43ed9](.lab/mas_design/r007/new/requests/ec43ed911e0c4e11bc640b43b6516057.json) 收到入口已有 lab 和 reception 的冲突，[64e3064](.lab/mas_design/r007/new/requests/64e30648050e4a12a489447e0d8eeaa9.json) 改成只有后间和入口附属区。[0f43df2](.lab/mas_design/r007/new/requests/0f43df204f9b4beba38356759f444793.json) 想用同室家具邻接表达承载，[454d0c1](.lab/mas_design/r007/new/requests/454d0c15762c43b187ef3c8680dde83a.json) 因该室只有 lab 退为空关系。此时双管架与承载物尚未区分。
- 实物阶段 D 选了后间 lab 台面，E 先选 existing，之后未重新申请空区。Q [492f3d7](.lab/mas_design/r007/new/requests/492f3d7be15b433b85e3c6bd6575fa75.json) 在入口的候选指向 folio，资格检查否决。后续又跨区指到 entry/lab1，支承保护正确拒绝。再后的入口地址校验失败是独立问题。允许 entry 只解决逐室观察的入口，仍需在原任务内修复物件与承载者的区分，保留原叶、同一物件两处需求及未决接力。

### r008 可独立接入点，等待审定

下列为 `intake-snapshot.json` 当时的只读差异清单，仅用于讨论依赖，不代表已验收、已合并或允许跟随分支头。候选保持 597d3ba。

| 板块 | 只读快照 | 共用入口与独立验证 |
| --- | --- | --- |
| 物件 | 1b43c38 | 对照 content_trials 的同稿同件补看、桥接与增量记录。需要新接口让 E 在 existing 的匿名核查后，若主动提 trial，可从同一叶仍可用的空区再选一次，或上交。按新空区重取原稿近景再比较，原观察保留，工具不得默认选最大处。当前两题均未走通。 |
| 几何 | b9a8c2e | 此快照相对已纳入的 8eb3bbb 仅补说明。沿用双根来源校验，重验原件删除、第二来源换成台面、材质篡改与单叶编辑。暂无新增造型入口。 |
| 观察 | 4da9f4b | vision_room_scope.probe、pending 校验实际资产与观察来源。应以 WIR 生成的当前实物清单为准，支持合法 entry 编号，拒绝外来编号和过期图片，不能把入口虚构成 roomN。仅合这个快照不能修复 vision_rooms 的编号过滤。 |
| 跨室 | 83b044e | 首稿 handoff_draft.seed 只接入一次，保留原引用、支承叶与双根，单室拒收仍从 after_targeted 进入。相同任务交原内容负责人，独立交接由 D 认领，避免追加同一落地设施。须先核实入口编号和原叶交付，未决送 F。 |
| 布局 | cb9e878 | layout_space 与 use_routes 可先做只读分布和通行观察。将不可移动但需要验证的目标与可改组分开，绑定工位和灯具仍锁定。分别验证室内开口、入口附属区及真实终点。 |
| 光材 | 88193c2 | 原 survey 提供多项拒因仅限一次重选；核对是否与重新审查的完整房间集合一一对应。checked_light 不应从一个工作台的 keep 推断整室通过。沿用新资产重验和失败退回。 |
| 外观 | 4d7a496 | facade_review 区分出画与遮挡，先接只读。若要 D 回答须单独授权，核实同稿、同开启位置和使用面。同一疑问与美术去重，不能以建议发布改动。 |
| 美术 | ec40d67 | art_activity 绑定已建组与观察站位，entryConflict 保留原始图、受影响叶与对应角色。先核验记录，再考虑在原任务内转交一次，需与外观、布局的同稿问题联测。 |
| 自然 | 0190aa4 | land_regions 先让 E 自选层，再复核受支持的溪流非步道区低层改动。旧湿地越层和本轮重复零改动分别回放。河岸与路径本体、选区外和上层树位继续锁定，路径连通与到岸单列。 |

共用前置问题仍是外廓和家具分解把台上内容当作独立家具。应先保留代理对具体实物、承载叶、空间和两处引用的区分，不能用新增题材规则推断答案。上述未实现项留待审定。

### 自然区重开、步道与岸线

[树位回查](.lab/mas_design/r007/tree-check.json) 将代理回执、WIR 的区域参数、重新构建的网格与分区签名逐稿核对。每题三份实物均有不同摘要。只在选择的单一区域存在差异。量测单位为米，地表局部右手 ENU。路端到岸及路段间取平面最短距离。净空沿路中心线最多每 0.30 m 一站，另取横向 ±0.30 m。先找到实际路面，再沿竖直方向测 2 m 内首次相交。仅属离散抽样，不能证明全宽连续扫掠或人体一定可达。

- P1 360 × 240 × 120。保留原稿 0096b5ba，A ac4953cf，B 6004c756。A 与 B 在同一人视只改变 31、44 px。东半场果园 47 格，94 级台地、15 条种植行、568 棵树，中心高差 17.62 m。北侧步道 289.372 m，最大坡度比 0.060，2,964 个探点均有路面，2 m 内未命中。两端距主溪 63.711、87.659 m。此题没有要求步道到岸。草甸有 28 个临溪格，溪面和岸线仍较平整。果园由相似树冠整排复制，生长层次比基准 base52 更丰富。
- [P1 原位一](.lab/mas_design/r007/p1/fixed-verify52.png) 与 [原位二](.lab/mas_design/r007/p1/fixed-base52.png) 各 9 张、图宽 840 px，两套镜头不同。verify52 的旧步道人眼落在新坡边，保留遮挡，base52 的原位仍可见路面。另附[跟随镜头与路端](.lab/mas_design/r007/p1/relative.png)。[低矮植被局改](.lab/mas_design/r007/edits/p1/compare.png) 后只有 land1 的实物签名变化。可登记的林区和荒地 332 + 7 棵树逐树三角形散列未变，果园无逐树索引，依独立分区签名核对。原始 settings.parametric 仍保存初案，局改以后看正式 landRegions 与资产。
- [自然新题](.lab/mas_design/r007/wild/relative.png) 240 × 180 × 90。原稿 bc4c8ff7，A d422ac0d，B 79b879ac。重开只与 A 全部相同。13.10.1 移 2.030 m 至 [126.2,76.2,1.187]，13.10.0 移 2.120 m 至 [122.2,81.4,0.606]。树根离岸各从 5.107→6.496 m 和 3.878→2.379 m，一株靠岸更近。A 人视改 1,482 px，水面仅增加 12 px。选择获执行，取水方向改善没有充分证据。
- 溪轴 89 个等距横断面中仅 45 个在场地中线以西，平均 X=123.45 m，中线 X=120 m。两片草甸均在河东。3 段独立步道各长 127.129、77.264、53.055 m，最大坡度比 0.138、0.204、0.197。各段中心线间最小距离分别为 19.892、107.293、141.526 m。最近的路端离岸 13.577 m，整条中心线最近处离岸 11.306 m。12 张路端照片中，所见溪面隔着坡地与植被。未修通通往溪边的取水路径。
- 自然新题的 2,762 个探点均有路面，27 点在 2 m 内命中枝叶，其中 24 点低于 1.8 m。6 点位于路心，最低约 0.962 m。路心采样坐标 X=151.739、Y=123.896 m 处为 land2/cypress。横向探点最低约 0.567 m。不能据此推断无法绕行。五份 E 局改提案完全相同，五次均被判定无变化。无新增候选，原摘要 ab46a0e1 保留。两个自然题都没有建筑。

### 1.15 诊断与实改率

[评分文件与封存原话](.lab/mas_design/r007/scores.json) 按 P、F、I、L、D、V、T 排列。自然题的 F、I 预先排除。时间为各次运行记录段，包含项目处理与验证，不包含随后离线回放和取证。

| 题目 | 七维 | 诊断分 | 生成次数 / 秒 | 局改次数 / 秒 | 未通过原因 |
| --- | --- | ---: | ---: | ---: | --- |
| W5 | 3 / 2 / 3 / 2 / 3 / 2 / 2 | 62.5 | 53 / 117.95 | 3 / 33.38 | 警告草案，工序实物有差别但近看难认，中央空旷，后墙通道另验 |
| 检测站 | 2 / 2 / 2 / 1 / 1 / 1 / 2 | 40.0 | 49 / 84.05 | 3 / 22.11 | 两处核心物件均缺，入口观察和取送不成立，后室空且偏暗 |
| P1 | 3 / — / — / 2 / 3 / 3 / 2 | 66.4 | 15 / 88.08 | 2 / 113.47 | 分区与树群层次成立，水岸、地面材质与坡面变化仍有限 |
| 露营地 | 1 / — / — / 2 / 2 / 2 / 2 | 43.8 | 19 / 116.88 | 5 / 34.41 | 林间路分段且未到岸，林下净空有反例，局改无变化 |

表内次数为正式角色调用。独立首跑 4 次、局改 4 次，正式请求 136 + 13，角色调用累计 179.059 + 10.374 s。另计连接检查 16 次。完整调用、时长、输入输出摘要及失败原文见 [回执索引](.lab/mas_design/r007/receipts.json) 和各题 requests 目录。

- 按题计，实际建出至少两种非原案并同条件观察 2/4，均为自然题。两题建筑的构造思路共 4 条，进入内容几何提案 0 条。布局、构图、光材均无保留改稿，外观未请求完工复看。程序生成的既有工具、初建家具和投影不计自主改案。
- 自主比较后保留非原稿，且重开证实所选实物 1/4，已建 A/B 的题中为 1/2。没有选后主动申请第二步道观察或再造 C。用户核心缺口由已保留改案明确修复 0/4。局改成功 3/4，分列建筑 2/2、自然 1/2。1.15 整题达标 0/4，单次证据不外推稳定性。

### 18:15 交接

- [证据索引](.lab/mas_design/r007/README.md) 汇集四个 WIR、原话、机位、改稿和拒收。另核对 [25 幅原位](.lab/mas_design/r007/camera-audit.json) 的眼点、目标、水平视场或正交跨度、图宽、尺寸、原图与留存图摘要，28 个基准文件未变。跟随相机不计入这 25 幅。
- [露营地铺装边缘](.lab/mas_design/r007/wild/mesh-connected.json) 按留存资产 d422ac0d 上表面三角形投影，与路心线相交的铺装和路缘一起计算，忽略散落的同材质面。至正式主水面最近为 10.799、31.427、57.677 m。三段铺装之间最近为 18.511、104.836、139.195 m。与[按路心附近 1.5 m 筛取](.lab/mas_design/r007/wild/mesh-bank.json)计算结果一致。不能从这些平距推断裸地无法绕行。
- [冻结后复核](.lab/mas_design/r007/legacy-frozen.json) 与 17:40:17 的 legacy-pre 仅 head 不同。首次回放后 content_trials 再有改动，故在 597d3ba 核实最终读回。对 r005/legacy-baseline 仅 app、head、root、wb 有别。四份 WIR 和两份样件一致，无新增生成。
- [大回归](.lab/mas_design/r007/regression.log) 18:06:06 至 18:14:41，17 模块 311 通过，pytest 512.77 s。模块为 layout_trials、layout_followup、use_routes、activity、architecture、cross_review、assembly_faces、responsibility、draft_observation、composition、recovery、frontage、habitat、land_regions、spatial_land、stands、journey。此前专项与接线结果分列，未跑全仓。场景进程全部退出。提交只更新本记录。r006、r007 均隔离待审，不合回，不开下一批。

## r008 · C2.77 · ReviewLink-3

12 月 26 日 18:40。独立自 8805ad8 建立 mas/integration-r008，接收审阅 58a41eb。未合回主线。范围见主目录 .lab/mas_design/r008/approved.json。首批 W1、P1 和两项异用途新题已预先封存，W1 参考 verify43/w1，P1 沿用两套原镜头。镜头只用于取证。独立外部资产线与单件线不计本轮，未纳入任何相关代码。

- 仅试合指定的布局 9d203cd、物件 6dcbdc6、几何 1fa2216、观察 ccddfbd、跨室 90fd4b4、光材 acee7fe、外观 27eb80d、自然 e1e8882、美术 9122b09。冲突仅物件设计说明，保留 sample_tools.EXTERNAL 和 content_proposals.REVIEW。各提交均为候选祖先。
- 原件核查后由 E 选择补测、回选承载叶空区、沿用或上交。提案、结构、实建、补看与审批各自核对。照明按目标叶补测发光件。布局保留受保护对象，几何不代改参数，原有外观复核仍需申请。
- 匿名观察传入当前实物。补看核对任务、实物、房间、来源和可见组，入口只读。逐室覆盖不全不得据单台通行保留光材。单室之后的交接只走 after_targeted，主稿尚未建档可由 E 校正一次。新造双根仍限物件试建，跨室沿用先前保留件或单根。构图由原任务核验同稿同域后交收件角色只读复议，回报不授予写权。自然路径量测保留稀疏与密采冲突，F 按最终实物附未证实项。未借后续分支修改。
- 首轮独立光材旧实建 1 通过，既往偶发差异未复现、未定位。其余专项 306 通过，首个光材用例排除。接线首检 163 通过、4 失败，因三处替身无 model 和一处匿名清单用例缺资产。修正可选权限读取与用例来源后四项通过，含回选、双实物和单次修改。四份旧 WIR 和两件样件与 r005/legacy-baseline 对应记录一致。见 light-rebuild.log、tracks.log、links.log、links-repaired.log 和 legacy-pre.json。未跑全仓。独立项目使用同一真机窗口时不并发场景生成。

### r008 首跑与交付 · 12 月 26 日 19:05

[现场索引](.lab/mas_design/r008/README.md) 保存在原工作区。候选分支 mas/integration-r008，代码 2dbad0c，原话及原镜头已封存，未并入其他批次。WIR-C2 连同 assets 为源，米、右手东、北、上，弧度，HFOV 用度。Workbench 配置、CreationFlow 与已配置 deepseek-flash。4 题均首跑，未补抽。建筑两题 Compose-1，自然两题 OpenLand-1。18:40 至 18:46 首跑，18:49 至 18:52 隔离局改。[调用记录](.lab/mas_design/r008/receipts.json) 生成 137 次，累计 163.560 角色秒，墙钟 328.31 秒。10 次图像请求均为 Q，15 张。局改 13 次，累计 8.062 角色秒，墙钟 120.71 秒。另有 16 次连接检测，共 166 次请求。生成重开 4/4，总 F 通过 2/4，应用带警告 4/4，按 1.15 整题 0/4。局改落盘 2/4，拒收后原文档和资源未变 2/4。实建双局部变体 1/4，进入正式保存的自主实改 0/4。局改和离线回放均未计入实改。[评分](.lab/mas_design/r008/scores.json) 为人工看图与实测诊断。原位核对 4+9+9 张，旧宽框、跟随、固定光照及隔离使用面分列。

|题目|P F I L D V T|分数|角色决定、实物与边界|
|---|---|---:|---|
|[W1](.lab/mas_design/r008/w1/world-and-relative.png)|3 3 2 2 3 2 3|64.5|接待展示、双台工作面、片材工具、收纳和楼上分室可辨。实灯后间暗，红色在制件连小台架压住近景的工序主次。两台站位通，楼上全程未核。构图申请没有写权，外观 outOfScope。|
|[未见钟表铺](.lab/mas_design/r008/new/saved-rooms.png)|2 2 2 1 1 2 2|42.5|柜台有灯座和薄板，方表在邻台。后桌为齿轮和圆表面共背板，拿起开后盖的钟再交还未证。Q 识别疑点，D 外层字段两次失败，总 F 拒收。|
|[P1](.lab/mas_design/r008/p1/fixed-verify52.png)|3 — — 2 3 3 2|66.4|东果园 47/47、西林 57/57，林路长 203.288 m。树位两案实际重建，E 四次选 A，均超字数，正式保留 draft。F 通过，连续净空未证。|
|[未见骑行地](.lab/mas_design/r008/wild/relative.png)|1 — — 2 2 2 2|43.8|北林、东草地成立，碎石区高差约 55 m。落点近格边，四回提案只测得原稿，无有效择案。三条路不连，F 拒收。|

- W1 和钟表铺的当稿复建逐个核对 cells、paths 与清单计数。两题 room1 都多收四根 structure/stairs/guards/level1 下的柱，零基首错为 737 的 post17 和 397 的 post1。无重复，room2 无异属。详见各题 attribution.json。检查在匿名逐室 Q 前停止，跨室交接未完成。W1 未形成 floor_evidence，confirmedAlternatives 带有旅程和清单两条未决。creation.execute 只对已有观察的 required_journey 做硬检查，F 给出通过后应用仍保留警告。原实建与保存网格的字段差异仅为 components 索引。
- 新题入口 2.30 m，后门洞 1.04 m，0.60 m 包络至后桌 12.94 m，至接件柜台 14.94 m，最窄处分别 0.83714 和 0.74572 m。路径接通不证明可携物完成。E 先选接件台空区 5，观察现有灯与薄板，引用 3、4 决定试建，自述平底和斜撑。四稿只有一组去名参数，时针厚 0.008 m 低于 0.012 m 下限，剩余三次同参。未触发双根桥、回选、实建、修订或保留。原叶与引用有记录。布局没有可独立改的重复组。后桌 Q 发现背板，交接停在 D 回执。光材只锁 reception1，15 片可见叶有 4 片可改，E 交空 plans，未执行第二曝光。补看机位和外观说明均未过校验。
- P1 的 [两稿](.lab/mas_design/r008/p1/trials.png) 仅改 land2。A 移一树 1.8878 m，人视 1607→1245 px，离路仍逾 28 m。四回理由 349、348、348、348 字，决定与附带路线请求均未生效。两题最终网格和区域签名与 draft 相同。异题 gap 0 是岸距 70.5529 m，F 混为段间距，实算三段路心间距 133.2245、86.7291、65.1813 m，实际路面最近仍差 63.6706 m。P1 和异题独立路心与两侧密采 2112 和 5185 点，高 2.30 m，零命中，仅限采样处。r007 点测冲突仍待独立定位。
- 建筑两次只改 locker1/case1 为酒红，其他实例和站位一致。正面目标均零像素，背面补拍均 105840 像素，已确认变化。P1 的 E 选 both，五次把倍率包在 targets 内，平铺契约拒收。异题选 unsupported，因路缘种植不能隔离终止。旧版 4 份 WIR、两件样件与冻结前记录仅 head 不同。另核 r007 三份已交局改及一份拒收稿，写域和保存状态一致。17 模块 [311 项回归](.lab/mas_design/r008/regression.log) 全部通过，260.08 秒。未跑全仓。期间外部资产和单件独立序列另存 .lab/assetlib/cafe-live 与 .lab/precision/r007-live，未计本轮。

### 后继共享接线建议 · 尚未实施

1. 在 composition.flow._propose 取得结构合法的原始回执后，由纯校验步骤返回可改字段路径、类型、限制、相关约束与当前失败值。以任务、角色、动作、原话、基底、实物、原回执摘要固定上下文。只在仍有预算且无副作用时允许原代理补一处，不增加角色权限。权限、基准、跨组、拒绝和取消直接沿用现有处理。缺外层 action 与 arguments 时尚无可信字段，交 Scheduler.ask 的格式校正。已有效的否决不重问。
2. 沿用 content_proposals.apply 的限定修改思路。只收允许路径及替换值，原回执的其他字段保持逐字节相同。校验前不执行几何，不替模型截字、解包、换码、改尺寸或替它决定 A/B。E 可仅压缩理由，保留 choice、reading 和 routeRequest。倍率层级错可请求同一组数值按指定层级重交，不能重选地块。遇到多处耦合或实质换案回原负责人，原草稿仍保留。
3. 合成后重过全套原校验、同稿检查、预算、写集和保存复读。checkpoint 只保存通过的完整稿，失败独立记下原文、修正路径、字节差异及原因。先用 P1 保留 A、外观理由超限、目标倍率层级、跨室 D 外层缺失作离线反例，另测取消、混稿、偷改未授权字段和已有效拒绝。未经新题实证不能算通过。

## r009 · C2.78 · ReviewLink-4

### 19:31 北京时间 · 冻结前检查

独立树 .lab/mas_design/integration-r009，分支 mas/integration-r009。撤回点 9fb9004，未改主线。指定审阅 4b5df57、布局 941f78a、物件 57e9d06、几何 3d0ed44、观察 18cdd90、跨室 eb5b025、光材 c0eccf0、外观 bbbd524、自然 8693fd0、美术 5a431ea 均以明确 SHA 保留历史。合后 984ded8。73 文件与九线及审阅差异并集相同。物件保留已验的几何桥、匿名视图、外支承和 REVIEW，不取其他增量。旧版本、同条件复测与本轮新生成分列，单件及外部资产库另树。

- 主目录 .lab/mas_design/r009 下 approved.json、merge.log、sealed.json 与 cameras.json 记录来源、输入和原相机。W1、P1 及两道未调试题已封存。真实首跑尚未开始。计划 19:40 前冻结，19:35 供核查。原项目 .venv 严格校验候选源码。WIR-C2 及资源为源，局部右手 ENU 米、弧度、视场为度。没有修改用户模型、图片权限或调度。
- replay 和 replay-q 使用 r008 两栋首次实建实物。每栋 4 个柱均可按家具生成记录归属，原 path 未改。匿名 Q 两次真实请求只发房间计数，各一轮收齐。两栋仍有 uncertain，不能判为活动成立。legacy-pre.json 核对四件旧 WIR 及两份原试样，legacy-edits.json 读回两件保存和两件未改副本。
- 首轮专属 21 模块 378 通过、4 个构图回放失败，见 tracks.log。接线首检 81 通过、5 失败，见 links.log。其中三处旧保护用例仍用内层 action，已改用 mode，原写域、断言和外层验证保留。其余两项构图失败与专项重叠。art-before.log 对相同输入保留首次实建失败，源与试移重复复建 6 对，1 对报外壳和屋顶变化。art-order.json 证明两次试移的 70 个原型有向三角形、顶点相同，仅顺序不同。建筑组装前稳定面片顺序，真实签名、反向三角形、接触、几何和锁层检查全部保留。涉改专项正在串行复测，禁止把真实拒收替代为模拟通过。
- 当稿缺证进入总 F，未完成的首层提取不会制造必经要求。布局 Transfer 在绑定后的可授权保留稿独立运行，按同一原话和网格核对，4 项追加接线通过。步道区分 gapIds 和测线真实去重数量，保留缺测。首轮 37 件库应用已释放。500 件库仅离线入库，模型优先九线。

### 19:32 · 冻结

- links-repaired.log 复测 270 项全部通过，183.05 秒。包含四个原失败构图实建、三项同室和异室保护、反转面片顺序和翻面反例、旧光材重建及 E 平铺和封装回执。transfer-live-binding.log 另验 4 项。各批有重叠，不能累加计为总覆盖。实景每题各一次，先行保存失败，无补抽。当前未审不得合回。

### 19:47 · 四题首跑与反例

冻结 83bd714。主目录 .lab/mas_design/r009，读取 release-input.json、receipts.json、scores.json 和 camera-audit.json。仅应用空项目各一次，DeepSeek Flash，图像只交 Q。生成 130 次角色调用，7 次带图共 8 张，模型累计 139.616 秒，应用累计 389.19 秒。局改另 13 次、7.981 秒、108.14 秒。每组各 8 次连接检查另计。保存确认只为验 WIR-C2 及资源，四题都重开，均留警告。以下按 1.15 诊断，0/4 整题通过，非盲评。事件号从零起。

| 题与证据子目录 | 调用 / 局改 | P F I L D V T | 分 | 总 F / 局改 | 实际保留 |
| --- | --- | --- | ---: | --- | --- |
| W1 皮具 w1 | 45 / 3 | 3 3 2 2 2 2 3 | 60.5 | 过 / 保存 | 入口到两张台 12.74、9.84 米。刀尺及片材成组，彩块难辨皮料。楼梯至二层未证。 |
| 花艺 new | 51 / 3 | 2 2 2 1 1 2 1 | 40.5 | 拒 / 保存 | 前台灯座和册，后场刀片料板。花束、剪刀、花瓶、彩带和入口见花缺证。 |
| P1 溪谷 p1 | 16 / 6 | 3 — — 2 3 3 2 | 66.4 | 过 / 拒 | 林下路可见，东侧果园 47/47，草甸临水。读数纠正后保留单株 A。 |
| 防风林 wild | 18 / 1 | 1 — — 2 2 2 1 | 40.6 | 拒 / 拒 | 地表 water=none，草坡、沙地和林间均有小径，无大海、连续到岸和沿途见海证据。 |

| 线 | 当稿调用、证据、撤回及限制 |
| --- | --- |
| 布局 | new 31 无重复可移组。84 D 自定两端与 0.75 米通行包络，工作台至前台 7.50 米，隔断 partition2 处 0.78142 米。未测抱瓶。W1 为区域原型，未授权 Transfer。 |
| 物件 | new 21 选 reception1/top1，24 选沿用，27 Q 盲看台灯与矩形物，28 E 收到空区但选上交，29 保留原引文和原叶。无双稿。W1 未进内容试装。 |
| 几何 | 两建筑无新组合件，未触发外支承及结构修订。W1 早期修复属建造器，不能算代理自主改案。 |
| 观察 | 两栋首层匿名归属与补看完成。两题均未以局部物件替代活动。新题同条件 base 与 saved 入口、站位和左近景 RGB 差异均为零。旧稿两次匿名 Q 另列。 |
| 跨室 | W1 58–63 D 一次补正，自拟成品流转不作用户硬要求。new 46 光材外稿 9b1a900b 仍带内包 ee28d803，57 拒混稿。退回后 70–74 D 把前台明确派给辅室，两题均在 exchange 的柜架与地面门槛处中止，未到 E。柜架不能替代原承面。后继应先验原写域、原叶和同稿，原位选择与两室验收分开。 |
| 光材 | new 35–45 E 同曝光比较两稿，选工作台 oak，亮度中位 44.76 到 58.8，暗部 685 到 4。58 首层未决撤回。原稿重新核验，正式稿仍 dark_oak。W1 未授权。 |
| 外观 | W1 68 原型无权。new 80–83 遮挡误判为完全出画被拒，未转问室内。 |
| 自然 | p1 原、A、B 实建同站，E 首报沿用原读数，经定点修正取 A 的 1095 / 3330。人视天空 10404 到 11033。重开资产 af302789ac 与 A 一致，仅 land2 相对原稿改变，0.7.3 东移 3.335 米、北移 0.572 米。wild 同对株距不合，四次拒绝，只存初稿。 |
| 美术 | W1 39–47 双视点，目标只读，C 保留。new 34 构图说明或引用无效，回退。 |

- 真实变化按每题是否有上述九线局部改案在确认稿可核，1/4。两栋没有保留实改。P1 步道 291.514 米，最大坡比 0.052，路段缺口零与最近岸距 61.9092 米分列。P1 和防风林各 2991、15514 个点，路心命中、全测线命中和未支撑均为零。防风林 136 棵为区域树量。测点不能证明全宽或到岸。
- 相机文件 25 份，W1 原 C2.43 四视，P1 verify52 和 base52 各九视，22 对均验眼点、目标、视角、跨度、像宽与原图摘要。另列跟拍、室内、边界和人视。W1 选 locker1/case1，正面被门挡，诊断背视 105840 像素可见。花艺 workbench1/top1 正面变化 36252 像素。两题只改所选叶材质，几何及邻件不变。P1 局改避开不了越层字段，防风林选区含步道无法隔离，均拒收，WIR 逐字节和全部资源摘要不变。

### 19:49 · 工程交付

- 回归 regression.log 254 项，247.60 秒，全过。与先前复测有重叠。legacy-frozen.json 与 legacy-pre.json 仅 head 变化。证据索引见主目录 .lab/mas_design/r009/README.md。19:44 起模型停用，回归释放后仅独立资产树继续预封异题和局改。
- 本轮可作为保留工程基底，不作整题达标。只交开发日志，产品仍 83bd714。未改用户主树或其他开发线，待审阅。

## r010 · C2.79 · ReviewLink-5

### 19:50 北京时间 · 试合与接线范围

- mas/integration-r010 在主目录 .lab/mas_design/integration-r010，基底 83bd714，撤回 24fa86b 仅含前轮交付记录。先合主审 545d48e，再合布局 4ce222c、物件 9a06168、几何 9030028、观察 c7ec5a2、跨室 85e5d5b、光材 b701171、外观 22d8f67、自然 d5ab264、美术 d086c14。a7a4c00 的文件差异为指定提交并集，content_trials 保留前轮已验几何桥。后合 24fa86b。未进主线，未取其他增量。生成首跑未开始。证据根 .lab/mas_design/r010，approved、sealed、cameras、merge.log 已存。
- 接线请求位置为 handoff.review 在同稿 D 绑定辅室后、创建虚拟子任务之前，仅转交给共享层，保留旧柜架接口与授权边界。源稿归原持有写域的 E。只接受同稿原引文原叶的已有转交，不重复已试或否决动作。按独立 F 和同条件实测查局部变更，保留其他需求未决。光材试案须对当前实物重测，不可把旧盲辨签成新证据。授权、装配、原始需求和过期拒绝仍有效。
- 物件及几何沿已有接口。匿名关系通过 fixture_review 按原图在 Q 自选时查询。步行和取放仅有同稿复核才进入 F。未接上的试建单列。单件、外部库为另一工作树，九线仅串行使用真机和模型。四道原新题各一次 W1、花艺之外的未见异题、P1 和未见自然异题。

### 20:08 · 代码冻结前记录

- tracks.log 为指定增量专项 149 项。compat.log 193 通过、2 失败，初版把正常双脚件接收和异叶拒收误拦为原面回交。现只接收同一父任务最后一次合法明确转交，核对来源、原图、引文与叶。此前两项均恢复，portable-link.log 8 项过。link5a.log 7 过 1 失败，隔离测试把 D 的选稿误答成分室计划，修正测试分派，产品校验未放宽，link5b.log 8 项过。
- link5c.log 43 项通过，包括 AssemblyContact-1 对实际冲突的原件号、预览间距通过 priorAttempts 交 E，非法转交、关系查询错点、过期图票及缺测拒证。link5d.log 60 项过，覆盖已有可通行稿后改堵路、未决交付隔离构图试案、普通首层失权。各批有重叠。冻结后复跑原失败及共享接口。
- 接收者在 handoff.review 唯一入口、分派虚拟子任务前回到原 E，保留原柜架路径。同稿实测与独立 F 仅处理当前叶。原任务仍未决时，光材只能重测，禁止签回旧图。构图实改隔离。原活动与其他位置不得据此消项。受权独立单组试排后按原起终点和原宽度复验，初稿已通与试修通都保留检查点。取放核实只用绑定资产。
- 旧稿诊断 guarded-replay.json 使用 r009 花艺首次实体和隔离光材稿。9b1a900bd 上实测原叶两接触件、北侧站位、步行 12.84 米，原观察图未继承，状态仍 pending。退回原稿后原 E 收到 7 空区及同稿盲辨。复用原拒绝回执，失权与重复回交被拒，未调用模型或补生成。legacy-pre.json 旧 WIR 四件、装配两份，legacy-edits.json 两次局改与两次拒收均读回。
- 隔离项为外观 supportQuestion 的消费端与内容决策中的逐件网格面接触面积细表。外观只取证，未按同名问题借权。自然试线只测量与交待办，未改真实铺装。外部资产和单件工作树独立。未改用户配置，未合主线。


## r010 交付 · 2026-12-26 20:28

- C2.79 产品 c70c98bc37c641829efdbc0bd08712e121bee7d3，mas/integration-r010，回退点 r009 的 24fa86b。主目录 .lab/mas_design/r010/README.md 为总索引，附九线结果、原机位、逐项评分和交付边界。批准 SHA 见 approved.json。本次只交本地候选，未合主线。
- 在主项目 PowerShell 运行 `Set-Location .lab/mas_design/integration-r010`，再运行 `& ..\..\..\.venv\Scripts\python.exe .\launcher.py`。沿用 `%LOCALAPPDATA%\WorldBuilderC2\settings.json`。候选已由本机 esbuild 编译未跟踪 ui/app.bundle.js，startup.json 确认候选 wb.app、WebView 模块及 HTML 载入，未操作用户窗口或修改配置。
- 配置 DeepSeek Flash 从空项目经应用生成 4 次，原话和相机预封存。141 次角色调用，10 次图像请求 12 图，模型 167.019 秒。4 次初建确认重开，含 2 次 F 拒收后留草案。隔离局改另 13 次，模型 9.031 秒，2/4 通过。两类各另 8 次连接探针。原基准对齐 4+9+9 镜头及摘要。1.15 诊断 W1 60.5，录音资料馆 40.5，P1 66.4，河谷牧场 47.7。整题未判通过，主动选案后保留改动 0/4。
- W1 区域原型 39 是 architecture.py 1619、1668–1676 固定 0.30 米重建路径，不计代理决策。两工位站位均可达，原位右桌裁出，照明下后场较暗。成品跨室交接为 D 推断，未通过，留用户可见告警。F 通过不能撤销。柜背局改只改一叶，正面无差，背面可核。
- new 32 原 E 明确 refer，47–56 试改座面，亮度中位 98.60→60.76，dc10e743 对应原叶和接触重测，82 撤销未决。71 子任务 t5 申请 assemblyRevision。74 实测 part 7 对 6，前者可见 0/810、后者 630/868，接触和同装配未知。requests/277cc07d7e33495c86e3500c177e0d90.json 的 observed 78 字，unknown 42 字，pair 有效。多报 assembly、contacts、parts、view、visible、xy。fixture_review.py 取出 pair 后按两字段检查，75 首次拒收。76 交回。82 光材撤销未释放 t2.delegated 中的虚拟子域，97 复查原稿重复申请被挡。仅 5 个任务、t2 深度 1，非额度耗尽。branch-replay.json 用真实事件重现，保留既有 t3、t4 是后续回滚要求。末稿 83b554dd，入口仅见台组 667 像素，耳机与磁带未证。空手 6.90 米，瓶颈 0.75286 米，拿取失败，F 拒收。副本工作台局改通过。
- P1 移树提案连续 4 次越界，保留原稿。wild E 修正格边落点，同视点比较实建 A、B 两组移树，河滩区域像素 2535→2543、2534，收益有限，主动保留原稿。三稿差异只在 land1，重开网格 eb7dafba。路间 74.084 米，至岸 30.0202、11.0347 米，侧线四处命中。F 拒收。两份自然局改分别因低层越权、路缘无法隔离而不写入。原 WIR 和资源逐项相符。
- 冻结后关键联测 241 通过，回归 254 通过。初次 2 项柜架兼容失败属产品拦截过宽，修正后原用例通过。link5a 的另一次失败是模拟 D 没有区分提案与决策。旧 WIR 四份、两组装配实物和 r009 局改均核对。外观承载提议无授权消费者，几何接触细表未进内容选择。单件和外部资产使用独立工作树与分母。

## r011 · C2.80 单点隔离修复

基于 fc46633。唯一产品行为改动在 design_review.floor，试稿撤回时清退该稿新分派的虚拟后代。原有任务、真实委派、拒绝与鉴权保护不变。沿用 ReviewLink-5 和 WIR-C2。新旧题、配置和相机记录在主目录 .lab/mas_design/r011，r010 录音案例只作离线复现。未混入其他分支或单件、资产任务。专项 scope.log 20 项通过。

### 冻结交付

生产 bad53084bd8ad6fbb61787171ec863ff932d0adb。主项目 .lab/mas_design/r011/README.md 有九线表、镜头、分母和失败目录。PowerShell 从主目录进入 `.lab/mas_design/integration-r011` 后执行 `& ..\..\..\.venv\Scripts\python.exe .\launcher.py`。r010 目录也可同法运行。两候选均有本机编译的前端与启动模块核查，未弹出窗口。原用户设置在 `%LOCALAPPDATA%\WorldBuilderC2\settings.json`。

- 复现 r010/new 试稿 71、76、82 回滚。t3、t4 保留，t5 虚拟申请释放，原稿可由 t6 重新申请同一子域，见 branch-replay.json。未重抽录音题。本轮无光材试稿回退，不能据此宣布现场复核已修通。
- 冻结后专项 84 通过，回归 254 通过。legacy-frozen.json 核对旧四档、两套装配，legacy-edits.json 核对 r010 局改。配置 DeepSeek Flash 四题各一次，初建 151 次角色请求含 8 次带图 12 张，另 8 次连接探针。4/4 备选确认重开，含拒收草案。隔离局改另 18 次加 8 探针，2/4 保存。W1 柜背和工坊阅读桌面均只改材质。后者阻挡记录换到同椅座面，通行状态与接触未变，见 edit-check.json。自然两题均在低层权限处拒收，原档与资源一致。
- 1.15 诊断 W1 60.5、木版画工坊 46.5、P1 66.4、湖滨观鸟区 40.6。22 幅基准同机位核验，跟拍另列。F 通过 3/4，整题 0/4，主动改案净留 0/4。W1 38 是内建退让。工坊 31 拼接非连续原话，98 原面任务失败，108 无独立取纸，F 拒收。布局 37、44、49、53 生成原稿与三种改稿投影，B2、B3 未满足两组结构差。Q 独立观察基底和 A1，D 依据实测退回原稿，步行均为 4.80 米。正式网格 781734d8 复核，互见 68.98%、间隙 0.75 米。P1 和湖滨均只保留初稿。湖滨两路差 263.1067 米，至岸 68.1126、122.7229 米，F 有报告仍误放行，到岸硬要求失败。未合回主线。
