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
