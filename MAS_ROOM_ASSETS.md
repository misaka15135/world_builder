# C2.95 · 让 E 在实景中摆放和换装家具

2026-12-27，北京时间。本机候选 `mas/e-library-priority`，代码 `9064be5`，从 C2.91 续做。工作源为 WIR-C2 及其引用资产，右手 ENU，长度米，姿态弧度，镜头水平视角和操作转角用度。静态 GLB 为右手 Y 向上派生文件。

[启动工作台](Start.cmd) · [原规则 1.15](MAS_GAME_BENCHMARK.md) · [设计与限制](spec/design/primary-assets.md) · [前一版](MAS_PRIMARY_ASSETS.md) · [本轮原始记录](../../assetlib/e-priority-95)

## 直接看结果

已验证的主要进展是实物选型、可分离附件的迁移和继续编辑。整室朝向已有真实改案，完整请求中仍未取得联合重排的正式采纳。C2.95 是最后一次在线建场。C2.96 保留其项目兼容性，验证了本地修复。DeepSeek 在理发室生成后段返回余额不足 HTTP 402，此后没有更换账户、模型或服务，也没有将离线回放登记成新的自然生成。

| W1 换装前 | W1 保存重开后 |
|---|---|
| ![原桌](../../assetlib/e-priority-95/preview/w1/w1_before/cross.png) | ![实物工作台](../../assetlib/e-priority-95/preview/w1/w1/cross.png) |
| ![原桌面](../../assetlib/e-priority-95/preview/w1/w1_before/workbench1.png) | ![真实木桌面](../../assetlib/e-priority-95/preview/w1/w1/workbench1.png) |

**W1。** [原题](../../assetlib/e-priority-95/w1.txt) · [C2.43、C2.80、初稿、保存稿四机位](../../assetlib/e-priority-95/w1/fixed.png) · [C2.91 同机位](../../assetlib/e-priority-95/preview/w1/prior_e-priority-91_w1/cross.png) · [入口](../../assetlib/e-priority-95/preview/w1/w1/entry.png) · [第二台](../../assetlib/e-priority-95/preview/w1/w1/workbench2.png) · [街面](../../assetlib/e-priority-95/w1/evidence/street.png) · [剖视](../../assetlib/e-priority-95/w1/evidence/cut.png) · [WIR](../../assetlib/e-priority-95/w1/project/scene.wir.json) · [GLB](../../assetlib/e-priority-95/w1/scene.glb)。

- E 为第一台选择同类检索，查看 c1、c3、c6，再选 c1 和 h1 层板。Q 在[同一稿的斜视与正面](../../assetlib/e-priority-95/w1/images/763771587fb9c12db944affefd6e8e2266594487bab08e960f9397a418cce438.png)看到了抽屉、蓝色箱体和台上物件。单件 F 通过。第二台增加了一组独立工具。总评仍为草稿，皮料用途、贴墙收纳和跨室展示未全部核实。四机位基础色图中外部网格可能显示为白色，实际木纹须看上表的 WebGL。
- [完整操作](../../assetlib/e-priority-95/w1/events.json) · [试装记录](../../assetlib/e-priority-95/w1/placement.json) · [逐件核对](../../assetlib/e-priority-95/transfer-audit.json)。27 条地址保留，22 件台面构件原位，5 件下层构件按 4 组移至世界高 0.423326 米层板。东西、南北、高程位移分别为 +0.025、−0.045、约 −0.001674 米。箱体和拉手保持相对关系，支承间隙 0 米。C2.94 相似稿保留 28 件但被否决，没有与本稿混计。
- 首次单独改色时，房间仍持有已删除的索引，随后重建的宿主编号变化、微小的几何重舍入也会令支承验证失败。C2.96 重放当时记录的 A 改色和 E 审核，经过真实候选、接受、重开、静态导出验证。仅 `level1/room1/workbench1/case3` 变为酒红，27 件顶点最大变化为 0 米。除两个直接外部子件的承载引用同步外，其他物件相同。此项为副本离线验证，未取得新的在线 F。[酒红箱体](../../assetlib/e-priority-96/preview/w1/prior_e-priority-95_exact-replay/cross.png) · [改色核对](../../assetlib/e-priority-95/exact-replay/result.json) · [副本 WIR](../../assetlib/e-priority-95/exact-replay/project/scene.wir.json)。

| 书房自然生成的保存稿 | 固定书房 E 试摆，未获正式采纳 |
|---|---|
| ![书房原位置](../../assetlib/e-priority-96/preview/study/prior_e-priority-95_office/entry.png) | ![E 试摆](../../assetlib/e-priority-96/preview/study/pose-replay/entry.png) |

**书房。** [原话](../../assetlib/e-priority-95/office.txt) · [C2.91 固定机位](../../assetlib/e-priority-95/preview/office/prior_e-priority-91_office/entry.png) · [C2.95 固定机位](../../assetlib/e-priority-95/preview/office/office/entry.png)。C2.95 的房间为 9 × 7.5 米，上表另用适合本稿的固定入口视角。新桌抽屉和椅子软包、滚轮改善明显。原始保存稿仍背离所需使用关系，F 也报告了问题。

C2.94 连续五次量测没有落点。C2.95 的 E 已明确提出两件相向，试摆却落在未计入可动清单的薄地毯上。加入固定占地后，在同一份书房上调本机 DeepSeek，Q 观察，E 指定方向和区域 r2，转椅绕竖轴转 180°。与写字台横偏从 1.585 米减至 0，两件中心相距 1.19 米，轴向间隙 0.45 米。E 选择送审，F 格式无效，未采纳。另一次固定稿续测把相对方向填反，两稿均未留下。[首次事件](../../assetlib/e-priority-95/pair-diagnostic/events.json) · [反例](../../assetlib/e-priority-95/pair-verification/events.json)。C2.96 在本地按此前首次真实操作原参数重放，核对试稿摘要相同，保存为独立取证副本。桌椅偏向左后角，中央仍空。[斜视](../../assetlib/e-priority-96/preview/study/pose-replay/east.png) · [重放证据](../../assetlib/e-priority-96/pose-replay/evidence.json)。新增的相对关系声明只做了自动化测试，尚无新在线通过案例。

| 理发室初稿 | 理发室保存的草稿 |
|---|---|
| ![初稿](../../assetlib/e-priority-95/preview/barber/barber_before/entry.png) | ![理发室](../../assetlib/e-priority-95/preview/barber/barber/entry.png) |

**未调试新题。** [理发室原话](../../assetlib/e-priority-95/barber.txt) · [背面](../../assetlib/e-priority-95/preview/barber/barber/chair.png) · [柜顶](../../assetlib/e-priority-95/preview/barber/barber/tools.png)。软包理发椅的皮面、头枕、脚踏和金属结构明显优于粗模，工具柜使用了 90° 库件转角。保存的椅子却背对镜子，柜顶没有剪刀与梳子。模型余额在后段不足，后置联合重排、整场终审及选区局改均未完整完成。此题硬失败。

## 怎么使用

工作台现已登记 [library-05](../../assetlib/library-05)，可在「本机配置」查看、切回仍保留的 [library-03](../../assetlib/library-03) 或断开。要复现实测，在本机配置同等权限的模型并允许 Q 看渲染图，用自然语言描述空间、哪些物件需要相互配合和必须保留的东西。确认建造方案后查看候选。保存草稿、接受候选和最终质量达标分别判断。本次没有改模型或放宽图像权限。只有 Q 接收实景图，E 收到其观察、真实物件测量和试稿差异。

- 实物检索支持同类比较。E 可以给出希望和避免的特征，候选显示命中、冲突、尺寸、朝向、拉伸比例和贴图等级。相同几何去重，单页最多九件，代理选择查看及试用，类别不吻合或证据不足可以保留原稿。优质贴图和名称均不能证明用途。
- 新建室内先看片，再由 E 多件试摆、转向和局部撤回。换装后可选定两件，给出相对方向、净距和偏移，工具测算可用范围，E 选位置，Q 比较实际摆法，E 明确选择送审，F 判定。旧成品、已确认目标和选区局改不会顺带重排全屋。已知使用面中部 60% 设有局部净距检查，不能据此证明全程通行。
- 分室建筑中可替换一个有构件地址的陈设组。保留顶面附件及其内部接触关系。E 可平移顶面分组，重排或叠放独立件，也可在已选实物的层板上迁移下层组合。工具核对实际朝上三角形、接触、占地和碰撞。未过则保留原物。旧原型如仅有材质段与整体尺寸，无法可靠拆分内置的每本书。焊接结构、外部绑定和多个房内组联动仍有限制。独立原型的选区换装保持原有范围。

## 资产来源与边界

原库 500 件保持独立。增加 28 件从已有本机 CC0 来源整理的静态实物，再从原有 Poly Haven 部件重组 12 件保留 UV 与材质贴图的家具，包括五种桌台、四种开放收纳、两种抽屉柜和一款带脚轮的扶手椅。[十二件检查图](../../assetlib/collection-v4/studio.jpg) · [来源、整理与复核](../../assetlib/collection-v4/README.md) · [逐件复核结果](../../assetlib/collection-v4/receipt05.json)。

540 件可读，540 组几何，112 件有专门的结构或方向标注。A 376 件、B 8 件、C 156 件。等级只评价贴图覆盖。库索引 SHA-256 为 `f698ada056cec05584be12373f98c1e2f10c2ccf61fe03f91d3f7992fdec7743`。库在本机独立目录，制作工具只在离线建库时使用，不读取题目或参与运行时摆放。部分导入件省略动画、顶点色或高级材质通道。图库不是应用安装包的一部分。

## 实验口径

各版本均从工作台自然语言入口独立建场。取证程序提交原话、确认、保存候选和采集证据，不指定资产、设计、坐标或修复操作。每版一个原题 W1、一个复测书房、一个全新用途。重测沿用原话和机位，生成种子及方案可以不同。四机位图为基础色投影，纹理另看加载实际 WIR 的 WebGL 图。分数按 1.15 适用权重人工复核，顺序 P/F/I/L/D/V/T，每维 0 至 4。纯室内去掉 F。角色 F 给出的通过意见不覆盖人工核对的硬缺项。

“派单 / 实建 / 采纳”分别为执行的主体任务、真的进入实物比较的试装次数、最终留下的主体数。一次派单可有多次实建。另增小件、试摆、选区编辑和固定稿诊断单列。调用按自然生成 roles.json 计，排除连接探测和局改。秒数四舍五入。每行链接目录内的同名 txt 为原话，子目录中的 before、trial-*、pose-*、project 分别保留换装前、试装、试摆和最终设计。requests、images、events.json、placement.json 可按编号串联角色输入与几何结果。

| 版本与题目 | 调用 / 秒 | 派单 / 实建 / 采纳 | 另增 | 整场 F | 人工向量 | 分数 | 实看缺口 |
|---|---:|---:|---:|---|---|---:|---|
| [92 W1](../../assetlib/e-priority-92/w1/fixed.png) | 115 / 178 | 1 / 0 / 0 | 0 | 否 | 2 2 2 1 3 2 2 | 50.5 | 台下物无法移交，保留原桌 |
| [92 书房](../../assetlib/e-priority-92/preview/office/office/entry.png) | 59 / 79 | 3 / 1 / 0 | 0 | 是 | 1 — 1 1 1 1 2 | 27.4 | 位置和轮座不可信 |
| [92 咨询室](../../assetlib/e-priority-92/preview/consult/fresh/entry.png) | 24 / 49 | 0 / 0 / 0 | 0 | 是 | 1 — 1 1 1 1 2 | 27.4 | 墙架空置、桌椅过挤 |
| [93 W1](../../assetlib/e-priority-93/w1/fixed.png) | 127 / 270 | 1 / 2 / 0 | 0 | 否 | 2 2 2 1 2 2 2 | 46.5 | 台下料移至顶面，箱体丢失，换装回滚。材料架缺证 |
| [93 书房](../../assetlib/e-priority-93/preview/office/office/entry.png) | 57 / 119 | 3 / 4 / 2 | 0 | 是 | 1 — 1 2 2 1 2 | 36.6 | 桌椅同向并排 |
| [93 会客室](../../assetlib/e-priority-93/preview/salon/salon/entry.png) | 84 / 193 | 3 / 3 / 3 | 0 | 否 | 1 — 1 2 2 1 2 | 36.6 | 茶几在侧面，缺单只带盖壶 |
| [94 W1](../../assetlib/e-priority-94/w1/fixed.png) | 131 / 218 | 1 / 1 / 0 | 1 | 否 | 2 2 2 1 3 2 2 | 50.5 | 工具留稿，换桌因抽屉无法确认回滚 |
| [94 书房](../../assetlib/e-priority-94/preview/office/office/entry.png) | 63 / 147 | 3 / 4 / 2 | 0 | 是 | 1 — 1 2 2 1 2 | 36.6 | 侧距 0.03 米。空书架被拒，原书保留 |
| [94 鉴赏室](../../assetlib/e-priority-94/preview/gallery/gallery/table.png) | 71 / 161 | 3 / 5 / 1 | 0 | 是 | 1 — 1 1 1 1 2 | 27.4 | 无陶器，两把交谈椅不协调 |
| [95 W1](../../assetlib/e-priority-95/preview/w1/w1/cross.png) | 110 / 219 | 1 / 1 / 1 | 1 | 否 | 2 2 2 1 3 2 2 | 50.5 | 单台改善，整体光照和其他工位仍粗略 |
| [95 书房](../../assetlib/e-priority-95/preview/study/office/entry.png) | 59 / 137 | 3 / 4 / 2 | 0 | 否 | 1 — 1 2 2 1 2 | 36.6 | 地毯占地漏报，改案未留 |
| [95 理发室](../../assetlib/e-priority-95/preview/barber/barber/entry.png) | 50 / 85 | 3 / 2 / 2 | 0 | 中断 | 1 — 1 2 2 1 2 | 36.6 | 朝向退步，缺少柜顶工具 |

[逐场汇总](../../assetlib/e-priority-96/rollup.json) · [92 审计](../../assetlib/e-priority-92/audit.json) · [93 审计](../../assetlib/e-priority-93/audit.json) · [94 审计](../../assetlib/e-priority-94/audit.json) · [95 审计](../../assetlib/e-priority-95/audit.json)。

12 次独立建场均留下候选并重开，含 1 次终审中断。共 950 条角色调用记录，包含失败和重试，275 张次图像。25 个主体任务、27 次有效主体试建、13 个主体留稿，分布于 7 个场景。另留 2 组附件。11 次选区局改仅改变目标且原场未动，理发室未完成。四版 W1 的 16 个机位均与历史参数逐一核对。单间共 8 次，前置重排和后置双件重排正式留稿均为 0。含未进入该步骤的场次，不能解释为工具调用成功率。单件的库件旋转另计。C2.91 的 W1 基准 50.5、书房 27.4。评分保持原粒度，单桌木纹改善不足以将全场材质与光照提升一档。当前无法作整场达标结论。

## 交付检查

C2.96 [代码版本](../../assetlib/e-priority-96/tested-head.txt)，[主体与外部资产 374 项](../../assetlib/e-priority-96/release-tests.log)、[核心 137 项](../../assetlib/e-priority-96/core-tests.log)、[建筑与编辑范围 95 项](../../assetlib/e-priority-96/building.log)通过，43 个不同文件共 606 项。未跑全仓。工作台自带解释器已读到 540 件登记和选库控件。C2.95 同步保留在线结果。所有证据在本机，未推送、未启动调度，未将凭据加入项目。

后续优先验证新关系声明能否稳定变成最后的成品，尤其是更换会改变原使用面的家具。需在有可用在线模型后复跑原题与新题。再扩展旧单体中附件的独立可编辑地址。此前固定稿得到的相对改善不能代替这两项验证。
