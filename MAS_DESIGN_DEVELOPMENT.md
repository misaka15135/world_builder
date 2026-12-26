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
