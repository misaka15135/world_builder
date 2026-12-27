# C2.100 整室布局与朝向实测

[启动此版本](Start.cmd) · [设计规约](spec/design/primary-assets.md) · [测评规则 1.15](MAS_GAME_BENCHMARK.md) · [前次记录](MAS_ROOM_ASSETS.md)

代码冻结于 `9862ab9`。本机库共 540 件，沿用已登记的版本和 DeepSeek 配置。WIR-C2 及引用的本地资产为源，右手 ENU，米、弧度。文中水平视角及试摆转角用度。GLB 为右手 Y 向上派生物。本页证据保存在原机 .lab，含生成物的链接依赖该目录，未将其随产品发布。

## 先看同一批家具的位置变化

C2.99 的选书室原话为「为小型出版社设计一间读者选书室。靠墙放一只木质开放书柜，柜中摆些书。放一张有靠背的双人布艺沙发，坐下时正对书柜的开口，中间要能走到柜前选书。进门通畅，整体简洁明亮，家具细节清晰。」用户没指定哪一面墙，也没给摆放坐标。三件库家具在整室试建前已经换完。下列图使用相同相机，保留尚未摆书时的画面，单独检验位置改动。

| 选书室 | 同机位斜视 | 发生的变化 |
| --- | --- | --- |
| 换装后原位 | [看图](.lab/assetlib/e-priority-99/preview/unseen/unseen_trial-7c576ddc3794f4ea44afce0eb7a2d60d42edac7b8af57a5a0d3e71d10702cd31/room.png) | 沙发背对书架。 |
| 试稿 A | [看图](.lab/assetlib/e-priority-99/preview/unseen/unseen_pose-8b76f2b3acd21ffd09fc5ee0039927478e19fa1e7bebeea4e392e789ed49215d/room.png) | 沙发转 180°，边几随动，仍紧贴扶手。 |
| 试稿 B | [看图](.lab/assetlib/e-priority-99/preview/unseen/unseen_pose-82ca3ec4987ad24ff2e9feaf780b941de0c283275f9013dcf636d744edb47587/room.png) | 向东另试一处，重心偏右，边几仍紧贴。 |
| 返工 R1 | [看图](.lab/assetlib/e-priority-99/preview/unseen/unseen_pose-c7382a8de03588f43b56d1f54eb3789451c8c3e959380926a49065fbff49694f/room.png) | E 选择 A，将边几向南挪 0.875 米，恢复原角度。 |

[前后观察与操作](.lab/assetlib/e-priority-99/unseen/events.json) · [重开后的逐稿核验](.lab/assetlib/e-priority-99/unseen/room-audit.json) · [最终斜视](.lab/assetlib/e-priority-99/preview/unseen/unseen/room.png) · [入口](.lab/assetlib/e-priority-99/preview/unseen/unseen/entry.png) · [座面](.lab/assetlib/e-priority-99/preview/unseen/unseen/seating.png) · [WIR](.lab/assetlib/e-priority-99/unseen/project/scene.wir.json)

R1 经 Q 同位复验、E 送审与 F 同意。加书后场景摘要已变，系统复拍终稿。两件朝向 N、S，中线错位 0 米，间距 1.20 米，整场 F 通过。缺点是边几离座位变远，书只集中在底层一格，入门主要看到沙发背，开放前墙与均匀偏暖的光照影响完整性。

## 做了哪些修改

- **E 负责设计。** 由模型从原话选择主要使用关系与参照物，给两份可独立执行的摆法，决定相向或单向、外沿间距、侧向偏移、朝向、随动件和落点。也能直接给多件位置。每份方案基于同一份未提交 WIR。未规定题目、物件名与坐标的对应表。
- **测量工具报告限制。** 使用实物网格、支承面、门前留空和其他件给出冲突、相邻件可移动区域和候选中心。固定边界阻挡时测量四向可协商区域。紧靠地面的薄垫可通行，仍不允许任意几何重叠。多级随动禁止成环。靠边操作按转后的外沿计算。
- **Q 观察，E 修改。** 仅按原授权让 Q 接收图像。Q 看全室俯视、斜视及起点平视，最后一张在无唯一起点时改用另一斜角。未知使用面另外拍四侧和斜角，Q 描述各侧，E 读实物观察和任务选择特征面。每稿都与同一个原位同镜头对照，E 可以选择某一稿继续局改，也可撤回、另作设计、停止或送审。新加的整组平移保留实测过的间距和转角。
- **验收和回滚。** 原有使用面丢失、碰撞、方向不成立、原本可达的邻件完全不可达等问题阻止送审。Q 与 F 都有否决权。同一实物稿不得以恢复名字或改写理由重复送审。布局通过后还有整场检查，追加物件导致场景改变则重新观察。保留原 WIR、选区与已确认内容。
- **边界。** 启用于有图像许可、同一地面的 2 至 20 件独立落地实物新建场景。主要关系一次一对，另可协调多件，转向按直角。站位核对使用 0.60 米宽包络，从有唯一边缘留空的室内起点出发，不证明门外连通、开柜门或拉椅动作。多层建筑的内嵌构件继续走原分区流程。程序化原型中合并烘焙且无独立地址的桌面装饰仍可能在换装时消失。

## 验证口径

表中调用次数不含连接探测。仅统计从应用自然语言入口发起的独立请求。原话、确认、候选、操作、Q 图片、逐稿 WIR、保存重开、导出及局部编辑存放在 `../../assetlib/e-priority-版本号/`。生成驱动只提交需求、确认和取证，不参与布局。桌面候选选择中，保留草案用于检查不算通过。开发调试中的固定稿续测、几何单测、候选局改以及同一请求里的多次试摆均未计成额外自然生成。

用 [1.15](MAS_GAME_BENCHMARK.md) 的 P、F、I、L、D、V、T 维度独立看图和复核实物。单室无外立面，去掉第二维后按其余权重归一。表中 F 为整场终审角色，和向量中的外立面项分别看。只计实际保留稿，试稿的最好图不计入总分。达到 85 分且适用项不低于 3、没有硬失败才可谈基准通过。

| 版本 | 原话与证据 | 调用 / 带图调用 / 图片 | 秒 | 主体采纳/提议 | 布局实建 → 采纳 | 整场 F | 向量 | 分数 |
| --- | --- | --- | ---: | --- | --- | --- | --- | ---: |
| C2.97 | [书房](.lab/assetlib/e-priority-97/office.txt) [图](.lab/assetlib/e-priority-97/office/side.png) [过程](.lab/assetlib/e-priority-97/office/events.json) | 60/15/27 | 119 | 2/3 | 0 | 否 | 1–12212 | 36.6 |
| C2.97 | [咨询室](.lab/assetlib/e-priority-97/unseen.txt) [图](.lab/assetlib/e-priority-97/unseen/side.png) [过程](.lab/assetlib/e-priority-97/unseen/events.json) | 79/24/44 | 154 | 0/3 | A B → 保留 | 是 | 2–21212 | 42.7 |
| C2.97 | [W1](.lab/assetlib/e-priority-97/w1.txt) [图](.lab/assetlib/e-priority-97/w1/fixed.png) [过程](.lab/assetlib/e-priority-97/w1/events.json) | 112/14/22 | 189 | 0/1 | 建筑 | 否 | 2221222 | 46.5 |
| C2.98 | [书房](.lab/assetlib/e-priority-98/office.txt) [图](.lab/assetlib/e-priority-98/office/side.png) [过程](.lab/assetlib/e-priority-98/office/events.json) | 60/19/35 | 158 | 2/3 | A B → 保留 | 是 | 3–32222 | 60.4 |
| C2.98 | [卧室](.lab/assetlib/e-priority-98/unseen.txt) [图](.lab/assetlib/e-priority-98/unseen/side.png) [过程](.lab/assetlib/e-priority-98/unseen/events.json) | 79/13/29 | 181 | 1/2 | 0 | 否 | 1–12112 | 31.7 |
| C2.98 | [W1](.lab/assetlib/e-priority-98/w1.txt) [图](.lab/assetlib/e-priority-98/w1/fixed.png) [过程](.lab/assetlib/e-priority-98/w1/events.json) | 131/13/21 | 250 | 0/1 | 建筑 | 是 | 2221222 | 46.5 |
| C2.99 | [卧室](.lab/assetlib/e-priority-99/bedroom.txt) [图](.lab/assetlib/e-priority-99/bedroom/side.png) [过程](.lab/assetlib/e-priority-99/bedroom/events.json) | 70/12/30 | 179 | 0/2 | B R1 R2 → 保留 | 否 | 1–12112 | 31.7 |
| C2.99 | [选书室](.lab/assetlib/e-priority-99/unseen.txt) [图](.lab/assetlib/e-priority-99/unseen/side.png) [过程](.lab/assetlib/e-priority-99/unseen/events.json) | 81/24/52 | 324 | 3/3 | A B R1 → R1 | 是 | 3–32222 | 60.4 |
| C2.99 | [书房](.lab/assetlib/e-priority-99/office.txt) [图](.lab/assetlib/e-priority-99/office/side.png) [过程](.lab/assetlib/e-priority-99/office/events.json) | 57/18/38 | 188 | 2/3 | A B R1 R2 → A | 是 | 3–32222 | 60.4 |
| C2.99 | [W1](.lab/assetlib/e-priority-99/w1.txt) [图](.lab/assetlib/e-priority-99/w1/fixed.png) [过程](.lab/assetlib/e-priority-99/w1/events.json) | 127/13/24 | 332 | 0/1 | 建筑 | 否 | 2221222 | 46.5 |
| C2.100 | [卧室](.lab/assetlib/e-priority-100/bedroom.txt) [图](.lab/assetlib/e-priority-100/preview/bedwide/bedroom/cross.png) [过程](.lab/assetlib/e-priority-100/bedroom/events.json) | 57/16/36 | 255 | 0/3 | R1 R2 → 保留 | 是，存疑 | 1–12112 | 31.7 |
| C2.100 | [观影室](.lab/assetlib/e-priority-100/unseen.txt) [图](.lab/assetlib/e-priority-100/preview/unseen/unseen/room.png) [过程](.lab/assetlib/e-priority-100/unseen/events.json) | 54/12/24 | 131 | 1/3 | A B → A | 是，存疑 | 1–12212 | 36.6 |
| C2.100 | [书房](.lab/assetlib/e-priority-100/office.txt) [图](.lab/assetlib/e-priority-100/preview/office-actual/office/side.png) [过程](.lab/assetlib/e-priority-100/office/events.json) | 64/18/36 | 239 | 2/3 | A B R2 → B | 是 | 3–32222 | 60.4 |
| C2.100 | [W1](.lab/assetlib/e-priority-100/w1.txt) [图](.lab/assetlib/e-priority-100/w1/fixed.png) [过程](.lab/assetlib/e-priority-100/w1/events.json) | 118/9/13 | 245 | 0/1 | 建筑 | 否 | 2211222 | 42.0 |

C2.100 的 W1 固定斜视被墙面挡住，入口和两台近景还能看到台面、尺、色块和箱体。皮料与工具仍没有通过实物验收，原相机保留，按当前可见性评 42.0 分。

## 实际收益与误判

- 上一轮 C2.92 至 C2.95 的 12 次生成没有整室联合改案被正式采纳。此轮从应用入口真实生成 14 次，其中 10 个独立单室请求中有 4 个被系统采纳，独立复看确认其中 3 个朝向改善，包括两次书房和一次选书室。观影室原判不能算成功。其余 6 个保留换装后原位。一次采用经修改的 R1，其他选择首轮方案。属于多版本开发观察，题目重复且样本量小。
- C2.97 书房在边界冲突时没能试建。咨询室两案改变了椅子间距，但边桌和地毯的问题仍在。C2.98 [书房](.lab/assetlib/e-priority-98/preview/inside/office/angle.png)在换装时先转了椅子，前后净距 0.86 米，未采纳后面的两稿。卧室未能化解占地冲突。
- C2.99 书房试建四稿。[抽屉与座面](.lab/assetlib/e-priority-99/preview/wide/office/east.png)对正。两次返工把间距压到 0.25、0.30 米，均未通过。最终 A 稿保住 0.75 米，椅背距墙约 0.17 米，拉椅动作仍受限。[卧室](.lab/assetlib/e-priority-99/preview/bedwide/bedroom/cross.png)无法可靠分辨目标端，灯与侧柜间过窄，三次试建均退回。
- C2.100 书房实建 A、B 和 R2，R1 因重复未实建。E 选中 B 稿的桌椅一起向东试移 0.95 米，保持间距后复看，最后仍选择 B。保存时椅子转 180°，与写字台中线对齐，净距 0.75 米。比较[原位](.lab/assetlib/e-priority-100/preview/office-actual/office_before/side.png)、[保存后](.lab/assetlib/e-priority-100/preview/office-actual/office/side.png)、[入口](.lab/assetlib/e-priority-100/preview/office-actual/office/entry.png)及[重开核对](.lab/assetlib/e-priority-100/office/room-audit.json)。仍有过远、墙面层板缺少明显支承、烘焙在原桌上的灯未迁移等问题。
- C2.100 的卧室缺少原话引用且床尾未辨明，终审仍显示通过。观影室把电视背面当成观察面，房间终审同样误判。以上两次按实物扣分。W1 四次均走原建筑分区通路，不能计入独立房间布置率。对比 [C2.95](.lab/assetlib/e-priority-95/w1/fixed.png) 的 50.5 分和本轮四机位，制作台的通用块件、重复摆法和工种细节仍是弱点。

## C2.101 更新与保存稿复验

C2.101 在 C2.100 上完成收尾修复。布局前区分原话和自拟关系，逐物绑定要看的端面。缺失有效绑定或用户要求的使用轴未证时不得无警告通过。独立移动的邻件可带随动组。重新读取库件时将初装朝向按 WIR 实际偏航差修正。原始自然生成与以下两个固定场景的复验分列。

1. [卧室](.lab/assetlib/room-97/bed101/events.json)从实际存稿重新观察。E 分别把床尾、柜门绑定到 m5 与 m6，测得中线无偏移。三次试建没有改善床侧与台灯净空，保留原稿。灯仍落地，不能算整室改善。
2. [观影室 C2.100](.lab/assetlib/e-priority-100/preview/unseen/unseen/room.png)里电视背面朝向沙发。首次续试又把已转向的沙发按初装朝向解释，[误判图](.lab/assetlib/e-priority-100/preview/unseen/prior_room-97_tv101/room.png)可见沙发背对屏幕。代码修复后，用完全相同的保存稿和用户需求再调用已配置模型。E 根据独立部位选择保留沙发角度、转电视 180°。三稿中 A 经复验采纳，中线错位 0 米，外沿净距 1.20 米。重开复核 WIR 和 GLB，实看[屏幕侧](.lab/assetlib/e-priority-100/preview/retained/prior_room-97_retained101/room.png)与[座位侧](.lab/assetlib/e-priority-100/preview/retained/prior_room-97_retained101/seat.png)。地毯仍偏后。查看[角色选择](.lab/assetlib/room-97/retained101/events.json)、[复验](.lab/assetlib/room-97/retained101/current.json)及[独立保存的修复样例](.lab/assetlib/room-97/retained101/project/scene.wir.json)。没有覆盖原场景或计入自然生成。

## 回归与复查

- C2.97、98、99、100 分别通过 612、615、618、625 项分组回归。C2.100 见[资产和布局 393](.lab/assetlib/e-priority-100/release-tests.log)、[核心 137](.lab/assetlib/e-priority-100/core-tests.log)、[建筑 95](.lab/assetlib/e-priority-100/building.log)。最后修复的代码为 9862ab9，[C2.101 专项 95 项通过](.lab/assetlib/e-priority-100/rebind101.log)。各版本测试有重叠，不能相加为唯一用例数，未重跑全仓。
- [C2.97](.lab/assetlib/e-priority-97/audit.json)、[C2.98](.lab/assetlib/e-priority-98/audit.json) 与 [C2.99](.lab/assetlib/e-priority-99/audit.json) 的十个候选均复查保存、重开、派生导出和单选区编辑。C2.100 三个独立房间的 room-audit.json 核对每稿场景哈希、实际网格中心、包络与支承。另用应用局改副本，分别只改变选定床、沙发或写字台。最后一轮 W1 沿用候选保存、重开与同位取证。
