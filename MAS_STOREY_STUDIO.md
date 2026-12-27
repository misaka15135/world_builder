# C2.107 多层建筑的房间设计与实物替换

[启动](Start.cmd) · [规约设计](spec/design/primary-assets.md) · [测评规则 1.15](MAS_GAME_BENCHMARK.md) · [上一轮单室记录](MAS_ROOM_STUDIO.md)

2026-12-27，本地分支 mas/e-library-priority。WIR-C2 是设计源，右手 ENU，米、弧度，水平视角用度。GLB 为 Y 向上的派生物。沿用本机 540 件共享资产和已授权的 DeepSeek。只有 Q 接收图像，E 依据 Q 的观察、尺寸、构件路径和视图命中结果做设计。没有给 E 扩展图像授权。

## 口径

每个完成的自然生成从应用提交原话，驱动只做确认、另存、重开、导出、选区复查与取证。布局试建基于重编整栋的构造单元和包络，逐稿同镜头对比。房间通过后整栋再实建。库存试装使用真实网格。各室任务串行更新同一建筑，不允许并写。保护布置和无可用构件的房间不硬造两稿，缺项仍记为未达。独立库件在应用预览与实物复核中计入，原建筑分层图会省略已分离的外部网格。

W1 使用原 [自然语言](.lab/assetlib/e-priority-107/w1.txt)。同镜头板从左到右为 C2.43、C2.80 和对应保存稿，四行分别是制作间斜视、入口、第一和第二工作台。核对原相机位置、视向、水平视角、分辨率和基线图片摘要。新题用实际房间的门内视角和分层俯视。证据缺项标为待验，分数仅供对照。以下评分按 P、F、I、L、D、V、T 人工复看，阈值 85 分且适用项至少 3，无硬失败。整场 F 判定与外观分开记录。调用以 roles.json 计，图片计输入次数，时间是本机秒数，部分运行并行，不能用来比较性能。

## 开发记录与中断

- C2.102 b8ef552 将按一栋楼分配一个主体改为逐室分配。W1 与旧书交流馆各四室、各六次库存试装，零采纳。试摆分别七稿和三稿，均未改动原布局。原 W1 能辨尺、柜、工具轮廓，仍难确认加工对象。交流馆一层只有一组靠墙书架，站位未证实。见 [旧书馆原话](.lab/assetlib/e-priority-102/unseen.txt)、[选书室](.lab/assetlib/e-priority-102/unseen/storeys/level1-room1.png)、[阅览室](.lab/assetlib/e-priority-102/unseen/storeys/level2-room1.png)。
- C2.103 430f342 增加外墙和转向动作，先测组内独立落地实体，再看整室。第一次 W1 通信超时，原题重试和旅店都在序列化落地判断时中断。没有保存候选，不计成功。见 [W1 中断](.lab/assetlib/e-priority-103/w1.log)、[旅店中断](.lab/assetlib/e-priority-103/unseen.log)。
- C2.104 8e6ada9 修正类型和复核协议，增加意图到动作的补交。W1 因补交字段与任务基线重名，多次重建后退回普通壳体，四个机位都看不到制作间，硬失败。旅店实装一柜且单件改光滑度后重开，仅改变独立实例的材质和几何记录。复看[纹理画面](.lab/assetlib/e-priority-104/preview/unseen-room/unseen/level2-room2.png)更像餐边柜，另一间[客房](.lab/assetlib/e-priority-104/unseen/storeys/level2-room1.png)双床无柜，未满足原话。
- C2.105 d0d745d 独立记录返工基底，允许不同轴与转向合并执行，冲突不自动取舍。W1 四室产生十二次可见试摆，含四次返工。接待室 [B 稿](.lab/assetlib/e-priority-105/w1/images/e335ffd3f07facc8c43c1196cff1ea4dcdd1433209c1a5a79e0dc9d24b252df7.png) 让出前景，Q 认可，F 认为接待台方向和通道未改善。画面确实能看见柜面，不能仅凭柜面确定操作侧。制作台近景有小工具，皮料未获证实。
- C2.106 8746933 解开组内独立落地实体，每室 E 依实际可选件自主查库。离线用 C2.100 旧 W1 和测试网格做 [两层各替一件](.lab/assetlib/e-priority-104/peers2.log)，检查零位移保留、双支承引用、WIR 还原、重开和 GLB。另一次替换因[新件无水平支承](.lab/assetlib/e-priority-104/peers.err)被拒。两者均为离线验证，未计入自然生成。
- C2.107 96f529c 给增补试放和提交都补上同层房门检查。事务所旧稿后加的[沙发](.lab/assetlib/e-priority-106/preview/unseen-room/unseen/level1-room1.png)遮住门口。实际回放得 X 范围 −4.35 至 −2.45 米，Y 范围 −2.198 至 −1.402 米，侵入门前保留区。原草稿不覆写。分室换装复核时另传当前实例及实际网格证据。没有增加新服务或变更用户图像权限。

## 末版实测

- [W1 原话](.lab/assetlib/e-priority-107/w1.txt)和[咨询中心新题](.lab/assetlib/e-priority-107/unseen.txt)从应用各生成一次。两题各四室，各室均由 E 提两种起始摆法。单件可行不保证组合可行。计数只含能重建且有图像差异的方案。W1 的制作间两项初案都遇到工作台和储物柜的操作空间冲突，原要求和家具没有删除。
- W1 二层休息室 [R2 俯视](.lab/assetlib/e-priority-107/w1/images/619d152249b093990556462c555082066b96927addb6372a5376c2dc138bf6cc.png)和[门内平视](.lab/assetlib/e-priority-107/w1/images/e009bff3fb44486776bff18f2a720a5426ca74a411effd1826c0026f7f76f610.png)均为左原右试。E 让沙发组北移 0.70 米，双人桌椅组东移 0.50 米，两组使用面朝东。Q 和 F 认可。房间内不再沿一面墙排满，桌椅仍位于进门前方，缺少拉椅和完整通路验证。
- 咨询中心等候室先试了[居中方案](.lab/assetlib/e-priority-107/unseen/images/8310e94f2153f2a9f9c55a0d4ee9c5974015566db16d99705a34ec40b91118a4.png)和另一稿。E 再从 A 返工，执行的是整组转向，未单移茶几。复见 [R1 平面](.lab/assetlib/e-priority-107/unseen/images/15fb341b2276565d527044561e9c7ff48a3b957286637488c28e32e522e0daea.png)和[同机位实物](.lab/assetlib/e-priority-107/unseen/images/b8f5085499210dc26f4748c31f4cce7185bd77bf28dcd7e41abde4db4567772c.png)，E 选择提交 R1，F 通过。原理由混淆了贴墙方向与朝向，按图和坐标应为西侧朝东。接待室[把柜台推远的试稿](.lab/assetlib/e-priority-107/unseen/images/da660d6014bad8a02bda4017b8bb531630dfd4de0fa119732d88b7c8e54b36a9.png)虽获 Q 认可，F 认为来访询问不便，仍保留原稿。

W1 四室中只有办公室两种初始摆法均可实建，其他三室的首轮动作未过组合检查。最终共七稿可见，其中五稿是 E 主动返工，休息室 R2 一稿留下。八个组合动作被拦截，包含重复同轴移动和越界。对照[原 W1 评分](../../../MAS_GAME_8H.md)的 C2.43 50.5 分，末版 46.5 分，降低 4 分。两张工作台、橱窗提包和接待功能可见，但[制作间入口](.lab/assetlib/e-priority-107/preview/w1/w1/entry.png)看不到原右侧层架，[近景](.lab/assetlib/e-priority-107/preview/w1/w1/workbench1.png)只见尺、刀状物与片材，无法确认在制皮具。陈设与活动从 3 计为 2。末版造型细节增加集中在楼上，首层没有因换装获得加分。

咨询中心 51.0 分，分室与动线给 3 分。四个房间都有实物，同位复看证实等候室侧向留空和门前增补拦截。新增沙发的建筑本地范围为 X −1.2332 至 0.5668 米、Y −1.8802 至 −1.0348 米，侵入房门保留区，实际没有提交到保存稿。二楼咨询室可见书桌与椅背，但木材未证实，终审也没有拿到该室的足够近景。没验证完整楼梯到座位路线。整场未通过。

两题共八个房间，十六个初案中九稿能重建并对照，返工产生另外八稿。两次布局采纳均来自返工。八室都发起库存检索，七次进入真实单件试装，两个主体入稿。两题各保留一份草稿，零份通过整场 F。本轮六个代码版本共十份完成的自然生成，另有三次中断。C2.105 首次检查发现文档尚未提交，启动器在发出模型请求前退出，清理工作区后才正式启动。

### 分室换装对照

| W1 休息室初稿 | 库件试装 |
|---|---|
| ![原方桌](.lab/assetlib/e-priority-107/w1/images/a0096cbed95e3b2b33545045f0a0e4b1e1c381e595e8875510aeae68181086a9.png) | ![新方桌](.lab/assetlib/e-priority-107/w1/images/fc2e1bf194392efce17409b8563fe2a1ead259c21b44f336b292aebfbc666351.png) |

- W1 休息室 E 提交的替换对象是双人桌椅组的方桌。原单柱台面变成四腿木桌，能辨认木纹、牙板与桌缘，其他同组件留在原建筑。它改善了单件细节，风格与周围块状座椅有差距。
- 咨询中心[原茶几](.lab/assetlib/e-priority-107/unseen/images/43ca2bb9c149df07766b4e4d6c9c94d1324c69e80affaf3645b3bfa752193a4a.png)第一次试装支承不足，后续[换件](.lab/assetlib/e-priority-107/unseen/images/5a4fa17e07dcfc03075d1c77ddbb9f6d9bfefe3a118988c1d2ea3d76ac09b604.png)留下书册。单件照片只用于判断形状和支承，摆放仍回到整室复核。

重新打开 WIR 检查，W1 两把椅子的六个部件坐标未变，咨询中心保留沙发八个部件，原书册仍有实际支承。两案都通过候选确认、保存重开和 GLB 核验。单件改表面使用独立副本，见 [W1 记录](.lab/assetlib/e-priority-107/edits/w1.log)、[咨询中心记录](.lab/assetlib/e-priority-107/edits/unseen.log)。

## 复核入口

| 保存项目 | 建筑与逐室镜头 | 源数据和过程 |
|---|---|---|
| W1 | [外观](.lab/assetlib/e-priority-107/w1/view.png) · [同机位](.lab/assetlib/e-priority-107/w1/fixed.png) · [楼下](.lab/assetlib/e-priority-107/w1/storeys/level1.png) · [楼上](.lab/assetlib/e-priority-107/w1/storeys/level2.png) · [休息室](.lab/assetlib/e-priority-107/preview/w1-room/w1/level2-room2.png) | [WIR 项目目录](.lab/assetlib/e-priority-107/w1/project/) · [角色](.lab/assetlib/e-priority-107/w1/roles.json) · [实物](.lab/assetlib/e-priority-107/w1/peers.json) · [镜头](.lab/assetlib/e-priority-107/w1/storeys/receipt.json) · [GLB](.lab/assetlib/e-priority-107/w1/scene.glb) |
| 咨询中心 | [外观](.lab/assetlib/e-priority-107/unseen/view.png) · [楼下](.lab/assetlib/e-priority-107/unseen/storeys/level1.png) · [楼上](.lab/assetlib/e-priority-107/unseen/storeys/level2.png) · [等候室](.lab/assetlib/e-priority-107/preview/unseen-room/unseen/level1-room2.png) · [咨询室](.lab/assetlib/e-priority-107/preview/unseen-room/unseen/level2-room1.png) | [WIR 项目目录](.lab/assetlib/e-priority-107/unseen/project/) · [角色](.lab/assetlib/e-priority-107/unseen/roles.json) · [实物](.lab/assetlib/e-priority-107/unseen/peers.json) · [镜头](.lab/assetlib/e-priority-107/unseen/storeys/receipt.json) · [GLB](.lab/assetlib/e-priority-107/unseen/scene.glb) |

C2.107 三组测试分别通过[资产与布局 396 项](.lab/assetlib/e-priority-107/release-tests.log)、[建筑与分室 105 项](.lab/assetlib/e-priority-107/building.log)、[核心 137 项](.lab/assetlib/e-priority-107/core-tests.log)。分组运行，未做全仓回归。[兼容复查](.lab/assetlib/e-priority-107/replay.json)使用六份历史 WIR，覆盖两份已做材质局改的副本，原选区外的对象和目标网格、变换、父物体保持不变。回放只证明读档、局改范围、几何校验和派生导出，未重投原题。取证存放在本机 .lab/assetlib/，版本库不跟踪大体积原件和生成目录。

## 自然生成与保存结果

| 版本 | 原话及证据 | 调用/带图/图片 | 秒 | 试摆/其中返工/采纳 | 主体试装/采纳 | 整场 F | 向量 | 分数 |
|---|---|---|---|---|---|---|---|---|
| C2.102 | [W1](.lab/assetlib/e-priority-102/w1.txt) [图](.lab/assetlib/e-priority-102/w1/fixed.png) [过程](.lab/assetlib/e-priority-102/w1/events.json) | 178/41/85 | 350 | 7/0/0 | 6/0 | 通过 | 2221222 | 46.5 |
| C2.102 | [旧书馆](.lab/assetlib/e-priority-102/unseen.txt) [图](.lab/assetlib/e-priority-102/unseen/view.png) [过程](.lab/assetlib/e-priority-102/unseen/events.json) | 191/40/82 | 448 | 3/0/0 | 6/0 | 拒收 | 2221222 | 46.5 |
| C2.104 | [W1](.lab/assetlib/e-priority-104/w1.txt) [图](.lab/assetlib/e-priority-104/w1/fixed.png) [过程](.lab/assetlib/e-priority-104/w1/events.json) | 222/33/96 | 312 | 无分室终稿 | 0/0 | 拒收 | 1101001 | 14 |
| C2.104 | [旅店](.lab/assetlib/e-priority-104/unseen.txt) [图](.lab/assetlib/e-priority-104/unseen/view.png) [过程](.lab/assetlib/e-priority-104/unseen/events.json) | 166/31/70 | 384 | 2/0/0 | 1/1 | 拒收 | 2221122 | 42.5 |
| C2.105 | [W1](.lab/assetlib/e-priority-105/w1.txt) [图](.lab/assetlib/e-priority-105/w1/fixed.png) [过程](.lab/assetlib/e-priority-105/w1/events.json) | 170/38/97 | 346 | 12/4/0 | 1/0 | 拒收 | 2221222 | 46.5 |
| C2.105 | [乡间住宅](.lab/assetlib/e-priority-105/unseen.txt) [图](.lab/assetlib/e-priority-105/unseen/view.png) [过程](.lab/assetlib/e-priority-105/unseen/events.json) | 211/49/114 | 530 | 9/3/0 | 3/1 | 拒收 | 2221222 | 46.5 |
| C2.106 | [W1](.lab/assetlib/e-priority-106/w1.txt) [图](.lab/assetlib/e-priority-106/w1/fixed.png) [过程](.lab/assetlib/e-priority-106/w1/events.json) | 197/49/114 | 436 | 9/3/0 | 5/1 | 拒收 | 2221222 | 46.5 |
| C2.106 | [事务所](.lab/assetlib/e-priority-106/unseen.txt) [图](.lab/assetlib/e-priority-106/unseen/view.png) [过程](.lab/assetlib/e-priority-106/unseen/events.json) | 193/49/104 | 459 | 7/0/3 | 4/2 | 拒收 | 1221222 | 42.5 |
| C2.107 | [W1](.lab/assetlib/e-priority-107/w1.txt) [图](.lab/assetlib/e-priority-107/w1/fixed.png) [过程](.lab/assetlib/e-priority-107/w1/events.json) | 194/38/85 | 354 | 7/5/1 | 2/1 | 拒收 | 2221222 | 46.5 |
| C2.107 | [咨询中心](.lab/assetlib/e-priority-107/unseen.txt) [图](.lab/assetlib/e-priority-107/unseen/view.png) [过程](.lab/assetlib/e-priority-107/unseen/events.json) | 205/53/117 | 434 | 10/3/1 | 5/1 | 拒收 | 2231222 | 51.0 |

主体试装只数进入 primary_trial 的真实网格。触及尺寸、支承或重复检查而没有得到可检查网格的调用不计入。摆放新增物另列。每题有一份最终候选，F 拒收时按应用提供的草稿保留，不能称已通过。C2.104 的 W1 在重建前有十八次内部试摆，对最终壳体没有贡献。C2.105 [住宅](.lab/assetlib/e-priority-105/unseen/storeys/level1-room2.png)能看到一桌四椅，终审把组合计为缺四把椅子。书房重复放了两张书桌。

## C2.106 观察、选择和实物复核

- W1 [制作台原件](.lab/assetlib/e-priority-106/w1/images/fbdd47d9fb40068e0f1ebc3dd0e65fea83280bd87ae6d1e8c0f0d5d179be1f1f.png)和[第二试稿](.lab/assetlib/e-priority-106/w1/images/dc4c564308b4145f5bf616886a13f0dffe02fe87e8a451ad110ff93be7fe3a1a.png)显示，备料和蓝箱被搬到了台面，木纹改善但台下整层消失，F 正确否决。二层办公桌[试稿](.lab/assetlib/e-priority-106/w1/images/cfbf9b594b7de31878b9dd65a4f29901de9d1cb4b04d5e3fe6055bb288c53411.png)能看到台灯、纸张、新桌面与抽屉。后续同类方案的 F 把旧台面和腿的移除理解成新桌不存在，导致误拒。展柜检索反复命中两条目录记录，E 没有进入有效对照。
- 事务所首层[洽谈室](.lab/assetlib/e-priority-106/unseen/images/d55a3d2e4b1f0a9af367d7da7fde24c6ba50aa247b265611174ace0bd3cc3e87.png)桌椅组西移 0.53 米、北移 1.20 米，门前空间更开阔。二层[办公组](.lab/assetlib/e-priority-106/unseen/images/05933cfb5f8020588b3f8780775118e24f697faab9ad01b358df3d49639516cb.png)东移 1.50 米、北移 2.345 米，入口让出但靠窗一端拥挤。[资料架](.lab/assetlib/e-priority-106/unseen/images/2b52508ca8410dec3b885c48f9fdf4fa7ee14b78207e2858eab512cca441f5b6.png)东移 0.66 米并朝南，书脊从门边清楚可见。图左是初稿，右是各次试摆，不能用这三张图证明整栋交付。
- 事务所 E 选中沙发前独立的茶几。第一稿书册底部支承不足，第二稿由 E 换候选。[原件](.lab/assetlib/e-priority-106/unseen/images/c4d959f14c67be8ced587657e2e97e37417b43c6e62d6d6cc503b4ced53be5f2.png)与[试装](.lab/assetlib/e-priority-106/unseen/images/dfaf9b75f659ba54e53fe5cd7e5802c71526cf7d42f67422a97d556851f8895a.png)可见书册保留、弯腿和雕花增加。青绿色偏跳，有风格割裂。办公椅由[简模](.lab/assetlib/e-priority-106/unseen/images/0cf20a98309f8b5a0e66562bf0110a0adce766163f5a41773ee3bcc432d481ac.png)换为[四腿靠背椅](.lab/assetlib/e-priority-106/unseen/images/9fc6c82427655c52d33aa9fc2347df6bdfbb620689d99f61f973982764e30163.png)。资料室两次查到的空架均未代替原来带书的架子。

[事务所两层实物核查](.lab/assetlib/e-priority-106/unseen/peers.json)确认，茶几替换保留沙发八个部件和书册一件，椅子替换保留书桌组七个部件，同组独立件三角形顶点坐标不变。后加沙发在主体获批后才挡住入口。二层[椅子](.lab/assetlib/e-priority-106/preview/unseen-room/unseen/level2-room1.png)贴近侧墙，不能证明可向后拉出或已对准桌面。[W1 二层](.lab/assetlib/e-priority-106/preview/w1-room/w1/level2-room2.png)只换了休息室的储物柜，中间仍空。

## 交付边界与后续重点

当前范围是开启图像和试摆的多层单栋新建任务。各室有独立任务，依次更新一栋建筑。固定内容、专用布局、已确认修改、连桥与多栋共享所有权不强行重排。一室本轮最多替换一个主体，查到多个同类不等于多件已交付。相连支承、开放架上多层散件、未知朝向、动作重复及门外跨层通行仍有缺口。

下一步优先解决制作面与工种辨识。让 E 对最初两稿的组合冲突拿到逐件可行的变更范围，先解决阻挡关系，再基于可用台面设计工序。让 Q 单独识别材料、工具与接触位置，交给 F 对照用户原句。对已具备的陈设优先保留并实测，避免后续重复补件。计量应分开家具组合、实际单件及使用人数。
