# C2.91 · E 直接试换主体实物

2026-12-26，北京时间。本机集成候选 mas/e-library-priority，产品代码 0990f4b，C2.90 主体交付代码 a5d80a0。基于 [C2.87](MAS_E_LIBRARY.md)，沿用用户已登记的 500 件本机库存及图像权限。WIR-C2 为源，右手 ENU，米、弧度，水平视角用度。GLB 为静态 Y 向上派生文件。此候选不附带共享资产库，引用的源资产仍受各自授权限制。

## 看实际成品

- [启动应用](Start.cmd)。可打开[试听室项目](../../assetlib/e-priority-90/music/project)查看 WIR。对照同一请求的[初稿](../../assetlib/e-priority-90/preview/music/music_before/sofa.png)、[保存重开](../../assetlib/e-priority-90/preview/music/music/sofa.png)和[入口](../../assetlib/e-priority-90/preview/music/music/entry.png)。三块球形靠垫变为带拉扣、弧形围背、木腿和包边的双人沙发。原家具位置未改，音箱仍夹在沙发两侧，茶几偏到左边且没有明显木纹。全局 F 放行与实物核查相冲突，按原话失败记录。
- [C2.90 皮具工作室原基准同机位](../../assetlib/e-priority-90/w1/fixed.png)按 C2.43、C2.80、本轮试换前、保存后四列查看。入口与两张工作台沿用原镜头。另看[剖面](../../assetlib/e-priority-90/w1/evidence/cut.png)、[入口实景](../../assetlib/e-priority-90/preview/w1/w1/entry.png)和[台面近景](../../assetlib/e-priority-90/preview/w1/w1/workbench1.png)。几何对照图不承担纹理评估，纹理以桌面 PreviewPort 重开画面为准。
- 直接向应用描述场景即可。对室内独立旧物，可选中后明确要求从本机库换模型并保留尺度和位置。普通改材仍走局改。无可信库、未授权观察、选区不适用或复验不充分时保留原设计。详见[机制与限制](spec/design/primary-assets.md)。

## 实现边界

底层 E 使用场景实测原型及实例地址规划替换，自己选类别、关键词、实物、旋转和镜头。Q 按匿名图观察原件、对照新旧剖视和周边，E 可另试或保留，F 独立验收。工具负责版本、几何和范围核对。主体试换先于附加摆件，后续按新稿量测支承。选中独立原型保留对象 ID。建筑内整组由独立可编辑子件接管，保留原组路径与旧版本关系。旧观察不证明新场景可达。未按题目、题词、房名或标准答案选物。

最多三处，一栋至多一组，每处最多两次试建。保守匹配原包络会继承布局错误，强制保持比例上限也会排除部分库存。尚不能保留同一组合内部的台上物再换掉桌架，不能保证按区域连续通行。无真实使用侧证据时保留不确定性。人工看图与 F 分列。

## 方法与口径

均用本机 deepseek-flash 经桌面应用自然语言入口。驱动提交封存的原话、响应确认并捕获证据。仅授权 Q 收图，E 依靠其描述和几何结果。模型生成失败、系统错误、证据不足和决定留原样均保留在分母。测试中确认保存可检查的草稿，不代表通过验收。

证据目录相对原工作区 .lab/assetlib/。每版都有 release-input.json、sealed.json、原话文本、角色请求及时间、候选、试稿和项目。单例目录含 requests、images、events.json、placement.json、candidate.json、project/scene.wir.json、scene.glb。trial-* 是试稿，before 是该次请求中原始建造。另见[跨版本记录](../../assetlib/e-priority-91/rollup.json)和[末版实物核对](../../assetlib/e-priority-91/audit.json)。不同版本为重新自然生成，存在布局和随机差异。仅同次请求的前后机位对比可归因于替换。

[原规约 1.15](MAS_GAME_BENCHMARK.md)按 P/F/I/L/D/V/T 顺序。单室不评建筑外观，按适用权重折算。评分是本次独立实看判断。局部改进不抵消用户硬要求失败。派工只计实际执行的主体负责人，试建只计已生成有效几何的 primary_trial。检索、原型提案、几何拒绝或附件不计主体试建成功。


## 调试版分母

| 版本与题目 | 模型调用 / 秒 | 主体派工 / 试建 / 留稿 | 附加实物留稿 | 整场 F | 实看向量与分数 |
|---|---:|---:|---:|---|---|
| C2.88 · 5f95341 阅读角 | 104 / 157 | 2 / 1 / 0 | 0 | 通过 | 2 — 2 1 2 1 2 · 42.7 |
| C2.88 · W1 | 101 / 154 | 0 / 0 / 0 | 0 | 否 | 2 2 2 1 3 2 2 · 50.5 |
| C2.88 · 玄关 | 51 / 85 | 1 / 1 / 0 | 1 | 否 | 2 — 2 1 2 1 2 · 42.7 |
| C2.89 · 54a724e 阅读角 | 57 / 92 | 3 / 2 / 1 | 0 | 通过 | 2 — 2 2 2 1 2 · 47.0 |
| C2.89 · W1 | 105 / 187 | 1 / 2 / 0 | 0 | 否 | 2 2 2 1 3 2 2 · 50.5 |
| C2.89 · 客房 | 46 / 75 | 3 / 1 / 1 | 0 | 通过 | 1 — 2 1 2 1 2 · 37.8 |

- [首轮阅读角](../../assetlib/e-priority-88/preview/living/new/entry.png)出现把家具摆在自身上的分工矛盾。主体 F 被要求返回 reason，实际接口只接受 issues 和可选 suggestions，两次生成各有 6 次无效复核。原稿中层次单薄，玄关仅[植物](../../assetlib/e-priority-88/preview/foyer/foyer/entry.png)留下。建筑因分区条件跳过主体。见[首轮同机位](../../assetlib/e-priority-88/w1/fixed.png)。
- 改为 E 在前期核对 replace、add 或 defer，单栋分区室内允许试换，同稿提交即消费。C2.89 的[阅读角前](../../assetlib/e-priority-89/preview/living/new_before/near.png)和[后](../../assetlib/e-priority-89/preview/living/new/near.png)可见木框、软垫与缝线。柜体未换，读物落地，邻椅遮住边几试拍。[工作室两稿](../../assetlib/e-priority-89/w1/fixed.png)均丢原桌上的物件，Q 否决。[客房](../../assetlib/e-priority-89/preview/guest/guest/entry.png)复用同款黑色坐垫椅，朝窄墙边，不能证明布面。局改一例主动保留原稿，一例多槽同时提交报错 22 次，一例建筑局改导入错误。三项不计通过。
- C2.90 修正叶件编辑入口和多槽原子修订，增加试放状态、包络近景、周边视图和四向净距。已试建的同件同方向不重建。不能把旧版的成功直接累计到本版。


## 主体版本 C2.90 独立生成

| 题目与封存原话 | 模型调用 / 秒 | 主体派工 / 试建 / 留稿 | 附加实物留稿 | 整场 F | 实看向量与分数 |
|---|---:|---:|---:|---|---|
| [唱片店试听室，新题](../../assetlib/e-priority-90/music.txt) | 45 / 91 | 2 / 2 / 1 | 0 | 通过 | 1 — 2 2 1 2 2 · 40.2 |
| [W1 皮具工作室](../../assetlib/e-priority-90/w1.txt) | 115 / 190 | 1 / 1 / 0 | 1 | 否 | 2 2 2 1 3 2 2 · 50.5 |
| [旅馆客房](../../assetlib/e-priority-90/guest.txt) | 86 / 133 | 3 / 1 / 1 | 0 | 通过 | 2 — 2 1 1 1 2 · 37.8 |
| [阅读角](../../assetlib/e-priority-90/new.txt) | 55 / 87 | 3 / 3 / 1 | 0 | 通过 | 2 — 2 1 2 1 2 · 42.7 |

- 试听室 t5 自选三件匿名观察，试用一件。选中软包沙发，2728 三角面，3 张贴图。Q 判断使用侧向南，实测至地面边界 3.6485 米。t6 的矮桌转 90 度后出现灰色颗粒桌面，未证明木纹。原话要求沙发面对音箱，实物关系未成立。该限制不能用 F 通过消除。
- W1 的 E 首选制作间工作台。双柜桌试放后失去台上物，Q 否决，E 留原稿。附属物分支留下一套[两把螺丝刀](../../assetlib/e-priority-90/preview/detail/w1/near.png)，一件资产，3548 三角面，3 张贴图。两台可辨，色块和刀尺仍过于简略，制作间墙边材料收纳证据不足。与[原 C2.80](../../assetlib/e-priority-90/preview/w1/prior_prior_mas_design_r011_w1/workbench1.png)和[C2.87](../../assetlib/e-priority-90/preview/w1/prior_e-priority-87_w1/workbench1.png)同机位对照，50.5 分持平。
- 客房 t7 选了另一把[浅灰织物椅](../../assetlib/e-priority-90/preview/guest/guest/chair.png)，5625 三角面，3 张贴图。对照[原型](../../assetlib/e-priority-90/preview/guest/guest_before/chair.png)能辨出包边和木雕。Q 把使用侧标为 any，未证明所有方向可坐。两次换床均因整物凸包超出地面被拒。床外框至 Y=4.60，饰面止于 4.5985，保守检测未区分床脚与上方外挑。[床品](../../assetlib/e-priority-90/preview/guest/guest/bed.png)仍像层叠箱体，未达到蓬松被褥的硬要求。附属任务均未保留。
- 阅读角两次换椅的皮质证据不足，主体未通过。圆边几 t6 由 E 选用，4254 三角面，3 张贴图。对照[旧圆筒形](../../assetlib/e-priority-90/preview/table/new_before/wood.png)与[新圆桌](../../assetlib/e-priority-90/preview/table/new/wood.png)可见木纹、围板和细腿。[入口](../../assetlib/e-priority-90/preview/living/new/entry.png)仍被原椅遮挡，柜体简略，书在地上，缺乏明确窗边证据。不能将 C2.89 的椅子和本版边几拼成一次成果。


## 旧稿替换与局部编辑

这些是真实应用选区指令，均在隔离副本中运行，与整场自然生成分开计数。

1. C2.90 选中 C2.87 玄关未加植物的室内初稿。原话为“只把选中的边柜换成资产库中做工精细的木纹边柜，可以更换风格和颜色。保持原件大小与位置，不要改变其他物品。”应用 11 次模型调用，底层 E 选择、试放并通过复核。[旧柜](../../assetlib/e-priority-90/preview/foyer/prior_e-priority-87_foyer_before/entry.png)和[替换后](../../assetlib/e-priority-90/preview/foyer/edits_swap/entry.png)同机位可见原来的平门变为木纹抽屉、拉手与网门。[项目](../../assetlib/e-priority-90/edits/swap/project)只改变 item_sideboard_0001。此处明确允许换颜色，不能用来证明原题的浅木色和绿植。
2. C2.90 在 C2.89 的 W1 上重放柜体改色请求，3 次模型调用，仅 level1/room1/locker1/case1 发生变化。见[选区比对](../../assetlib/e-priority-90/selected-check.json)。[双槽实测](../../assetlib/e-priority-90/material.log)在 C2.89 客房副本重放同一条工具输入，验证两槽生效与重开导出，仅为离线诊断。另见[独立物和建筑组几何诊断](../../assetlib/primary89-diagnostics/check.log)，工具能替换并导出，不能计为 E 主动留稿。
3. 四份 C2.90 保存稿都提出“只把选中的这一件物品表面调整得更光滑一些，保留原纹理，尺寸、位置、造型和其他物品都保持不变。”仅工作室所选手工具完成。三件主体都因复核把库原件的尺寸或坐标当作修改前基准而失败，保留原稿。C2.91 仅修正已置入实例局改，比较保存稿与试稿的世界几何、材质和纹理，主体的原约定尺寸在撤销分支也锁定。
4. C2.91 在上述三份 C2.90 失败原项目的副本中重新走相同选区和原话，三次均完成修改。沙发、圆边几、客房椅分别从 24、34、32 次调用减至各 6 次。三个修改稿都只改选中对象，世界顶点最大单轴差 0 米，三角索引、UV 和贴图相同。粗糙度乘数分别从 1 降至 0.55、0.55、0.35。详见[逐物比对](../../assetlib/e-priority-91/selected-results.json)和沙发[原粗糙度](../../assetlib/e-priority-91/preview/music/prior_e-priority-90_music/sofa.png)、[调低后](../../assetlib/e-priority-91/preview/music/edits_music/sofa.png)。高光明显加强。此步骤只比较选区修改，不计作新生成三场。

## C2.91 冻结回归

- 冻结产品代码 0990f4b。C2.91 的生产改动只在已有外部实例的编辑与送审，不改变新场景生成策略。用同一入口再独立生成原基准和未参与调试的新题。候选验收与评分仍按保存稿计算。见[末版独立核对](../../assetlib/e-priority-91/audit.json)。
- [私人书房原话](../../assetlib/e-priority-91/office.txt)。56 次调用，约 97 秒。主体派工 3，试建 1，留稿 0。双柜桌有抽屉，Q 认可形态，F 因灰色石纹台面与木质要求冲突而拒收。未发现兼符滚轮和造型的替代椅。整场 F 通过，实看失败，1 — 1 1 1 1 2，27.4 分。[入口](../../assetlib/e-priority-91/preview/office/office/entry.png)只见大书架背板，[背向核对](../../assetlib/e-priority-91/preview/opposite/office/case.png)显示敞开侧朝墙。[椅侧](../../assetlib/e-priority-91/preview/opposite/office/high.png)可见滚轮共线，椅子与台面没有正对。三项不能靠更换另一张桌子自行解除。
- [W1 原话](../../assetlib/e-priority-91/w1.txt)。120 次调用，约 211 秒。主体派工 1，试建 2，留稿 0。空板条桌和双柜桌均会丢原件，Q 两次指出桌面内容消失，E 保留初稿。未留附件。整场 F 拒绝，2 2 2 1 3 2 2，50.5 分，与 C2.80 持平。见[原基准同机位](../../assetlib/e-priority-91/w1/fixed.png)、[街面](../../assetlib/e-priority-91/w1/evidence/street.png)、[剖视](../../assetlib/e-priority-91/w1/evidence/cut.png)、[第一台](../../assetlib/e-priority-91/preview/w1/w1/workbench1.png)和[第二台](../../assetlib/e-priority-91/preview/w1/w1/workbench2.png)。刀尺、备料和墙架可见，缺少有说服力的工序细节。两次新生成的初稿与最终稿内容哈希分别一致。另在副本修改书房写字台材质、工作室[单一柜体部件](../../assetlib/e-priority-91/edits/w1/audit.json)，均仅改选区且未更改原项目。
- 跨四版共 12 次独立整场生成，含固定题复测，941 次模型调用，不含连接探测与另起的编辑。共 23 个执行主体任务，17 次有效几何试建，5 个主体留稿，分布于 5 个场景。另有 2 个附属物留稿。这些数字含同题多次测试，不代表当前版本采纳率。C2.91 当轮两次生成均保留原稿。

## 交付与余项

- C2.91 [25 个专项文件](../../assetlib/e-priority-91/release-tests-files.txt)共 [348 项通过](../../assetlib/e-priority-91/release-tests.log)，另有 [10 个核心文件](../../assetlib/e-priority-91/core-tests-files.txt)共 [137 项通过](../../assetlib/e-priority-91/core-tests.log)。两组文件互不重叠，共 485 项。未运行全仓测试。候选启动解释器已验证 C2.91、500 件登记状态、图像依赖和桌面选库入口。保留原课程版与旧对照，无新模型服务、凭据打包、推送或后台调度。
- 实物复用已经覆盖沙发、椅、圆边几、边柜和工具。设备主体、复合家具上的原附件迁移、朝向不合时的重新排布仍缺稳定交付。高等级贴图对单件近景的收益可以直接看见。全景里大量材质和边界仍来自原型，光照、布局与台面内容没有同步升档。
- 下一步优先让 E 在确定位置前查看实物尺度、使用侧和成组关系，并在同一稿内自行比较不同朝向和位置。把原件拆成承托骨架和需保留的独立附属物，局部重绑定、复测支承、站位及通行。对任一无法替换的核心原型，也要检查最终使用侧并回交布局负责人。整场 F 需要对照同一份成品中的关系证据和原话，尤其要看初稿本身的问题。
