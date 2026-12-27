# 房间协作与活动交接

## r013 · 19:14 取物与交接证据 · 待接线、待合并、待实测

19:25 交付实现、专项和规约 `9d7395b7d08d4d1f907aec7610ec925f2f09b493`。本线四个文件，Git 差异检查通过。后续仅本条交付记录，分支保持稳定待复核。

2026-12-26 北京时间。r009 分支锁定点与退回点 `eb5b025`，集成对照 `984ded8`。本批未触及共享入口，退回时省略本次增量和可选调用，保留原步行、取证和独立否决。

**生产入口与最小接线。** `wb.handoff_pickup.inspect(run, task, text, (c, asset, slots), walk, previous=review.get("existing"))`。集成在 `architecture` 保留稿 `components.attach` 后、`floor_evidence` 前沿用原 E、首层授权和预算检查。在原 `review` 上保留 `transfer=walk`，取一次同稿 LayoutTransfer-1 回执，非空取放结果增记 `review["pickup"]`。不可把旧 `existing` 重签为新资产。`creation → access.decision_input → F` 保留前两条活跃稿观察。精确权限、边界和示例见 `spec/design/mas-handoff.md`。不重复调用 `after_targeted` 或测距。

**代理与工具。** D 原文顺序或自拟约定随请求保留。原 E 自选完整实例与引文，也可直接拒绝或要求改物件。工具验证当稿源面、目标面、父子关系、根件接触、原副本与整件取放净空。Q 对可核样件匿名辨认并逐引文指认可见实物。原 E 收件、缺口和既有疑点，再决定拒绝、请求改物或无缺口时送审。F 独立验收。无新增派工、写权、自动选案或改稿。仅认登记的便携组合件，固定朝向静态包围盒仅核两端，不证明携带、抓握或活动达成。

**真实旧证据。** 已公布 r008/new 资产 `6cf2d509…`，事件 77 对工作桌组仍为 uncertain。还原 WIR 实物、网格和路径，后桌仅 `base1` 接触台面，固定背板上的表盘和把手同属 `workbench1`，没有独立便携实例。前室展示柜钟壳不在取用面。真实旧 F 否决保留。8.4 米是布局线对该稿的离线测量，见 `984ded8:MAS_TRACK_layout.md` 中宽 0.75 米的工作桌到接件柜台记录。

**隔离验证。** 本树 `.lab/mas_design/r013/handoff/`。`negative-final.log` 和 `receipts.json` 使用真实旧资产与事件 77，借用已公布站位、长度和两端占位折线，未重跑或复原完整路径。`984ded8` 的布局目录和选择校验通过。离线替身经 Scheduler 验证 E 和 F 收件，整桌、把手、邻柜钟壳强送均拒，表盘请求改物，另有 E 主动拒绝。五例仍保留步行记录和取物缺口。

`final.log` 内 `tests/test_mas_handoff_pickup.py` 和 `tests/test_mas_handoff_portable.py` 共 16 项通过。隔离实建两份副本，模拟 E 指第二份、Q 引可见件，核对所选三件、源件、取出和交接面落位均通过才送审。覆盖换稿、逆向、父组错误、缺特征、单附件、无效编号、挡取和无落位。`snapshot.log` 用 `984ded8` 的 geometry_bridge、sample_tools、portable、sample_review 内存替换依赖，复验其中 8 项通过，不重复计数。两个新文件 Ruff 检查和格式通过。未调用真实模型、未跑全量，真实 E 选择、Q 识别、F 裁决和共享接线待集成验证。

## r012 · 18:48 单室责任判定回执 · 待合并、待实测

本地代码、专项和规约提交 `7bd9d9a`，18:52 北京时间。相对 `264fac6` 只改本线五个文件，Git 差异校验通过。

2026-12-26 北京时间。独立工作树从 `264fac6` 追加，核对已公布 r008/new 事件 74–82、请求 bc90f6 与 e5b461 和冻结代码 `2dbad0c`。目标是用真实调度和模型适配器的离线传输替身复现字段冲突，限定修复 D 判定接口，保持严格字段、动作权限、跨室保护及真实验收边界。

**真实旧证据。** 主目录 `.lab/mas_design/r008/new/`，候选 C2.77 含本线 `90fd4b4`。事件 77 对 `level1/room1/workbench1` 结论为 uncertain，原承载叶是 `level1/room2/reception1/top1`，两段引文不重叠。D 的两次 propose 均被拒，78 记录“字段不匹配，要求 action arguments”，79 保留源稿 `6cf2d509…`。两份请求只有 rejected，没有原始回复。旧参数与外层保留键冲突可复现，无法断言真实模型回复的具体格式和意向。真实 F 否决仍有效。

**修复。** SupportTask-1，WIR-C2 建筑 ENU 米。SEPARATE 只收 `disposition quote reason`。D 依据用户全文、原叶、本次引文和匿名实物决定保留或另有独立落地要求。工具严格验证后沿用原 `decision.action` 事件。未改通用模型解析、重试、动作权限、现场验收或共享入口。旧式内层 `action` 不再是有效的 D 判定参数。

**离线验证。** 本树 `.lab/mas_design/r012/handoff/`。`Get-Content -Raw "$out/replay.py" | & $py - "$new" after` 重读 469 件原稿、网格及请求，核对原选择、77 的结论和 80 的承载包。以同一上下文经过真实 `Scheduler.ask` 和冻结适配器，替换凭据读取和网络传输。合成旧平铺回复连续两次重现报错，旧双层回复一次可读。新平铺和双层均一次收到 hold，见 `before.log`、`after.log`。`python -m pytest -q -rs tests/test_mas_handoff_protocol.py tests/test_mas_handoff_pending.py tests/test_mas_handoff_reference.py -x --tb=short` 75 通过，含两种格式的 hold 和 independent、越权、增漏字段、错引、同末名异室和过期保护，见 `suite.log`。Ruff 检查和格式均通过。

**相邻接口与下一步。** `fixture.log` 另载入 `2dbad0c:wb/fixture_review.py`，固定旧实物观察，D 保留后 E 的 sites、reusable 均空。双层 defer 正常交回 content，平铺 E 的 `action` 可独立重现相同外层冲突，仍保留原稿。这是离线反例，实跑在 D 即中止。本线可独立合入。E 参数改名与严格映射留给集成，最小位置见规约。未调用真实模型、未做全量，合并候选须另验真实 D 与 E 回执。

## r011 · 18:23 入口承载叶只读协商 · 待合并、待实测

本线代码、专项及规约提交 `f52d668`，18:32 北京时间。相对 `90fd4b4` 仅改本线六个文件，Git 差异校验通过。

2026-12-26 北京时间。锁定的 `90fd4b4` 保持不变。本次在独立工作树增量核查候选快照 `15bcd82` 的入口流线、家具、承载面与执行权。目标是复用既有派工进行只读申请、拒绝和退回，不增加入口写权，不接管匿名地址或共用入口。

**执行权核查。** r007/new 的原调度中 t2 持有建筑对象，t4 的 band1 负责首层布置，t5 的 arrival 与 t6 的 wayfinding 负责入口导向，t7 只做 assemblyRevision。候选 `15bcd82` 的 `design_review.owns` 检查活动父任务及未转授对象。`content_evidence.inventory` 不提供入口承载位，`assembly.sites` 排除入口，`component_edit.apply` 禁止入口整室增补。测出空区或选中某个已有子件都不构成新增授权。没有找到可执行该请求的获准入口。本次不新增执行者。

**实现。** EntryInquiry-1，WIR-C2 建筑 ENU 米。`handoff.review(early=True) → responsibility.decide` 沿用 D 原提案和重交上限，D 可在两室原话和实际清单上选叶、空区和所需净空并承诺保留原物，或停止。工具重核当前源稿、角色所属室、原叶、接触件和尺寸，记录 0.60 m 原稿站位抽查。合规申请 `no_executor`、不成立 `invalid`、未附申请 `reserved`，均在创建交接子任务前退回。入口为主区时不覆盖另一室检查结论。原写域失效不重启旧任务。

**隔离回放。** 证据在本工作树 `.lab/mas_design/r011/handoff/`。主目录仅用已公布的 r006/new、r007/new 和虚拟环境，本树 wb。`Get-Content -Raw "$out/replay.py" | & $py - "$new"` 重读 r007 原始资产 `3b5b6027…`、完整 321 件及事件 54–76。接待台原有底座、册页，7 个实测空区。固定回执选第 3 区，限宽深高 0.75 × 0.356 × 0.37 m，申请 0.34 × 0.18 × 0.24 m，原站位 [-1.7, -5.82] m。仅退回模拟建筑父任务，另一室原叶完整保留。旧案错房纠正后仍无授权，异室同末名、误用内室叶、尺寸超限、未承诺保留、过期引用全部拒绝，主动停止无申请。共 8 组均无新派工或实物改变，见 `replay-final.log`。`legacy.py` 复核 r006/new 5 份非入口分室快照，均未触发入口协商，见 `legacy.log`。

**专项。** `python -m pytest -q -rs tests/test_mas_handoff_entry.py tests/test_mas_handoff_reference.py tests/test_mas_handoff_portable.py tests/test_responsibility.py -x --tb=short` 54 通过，见 `suite.log`。修正待核记录所属侧后复跑前三个文件，34 通过，见 `entry-final.log`。四个 Python 文件 Ruff 检查和格式通过。

**真实生成与接线。** r007 实跑止于事件 76，本轮申请仅隔离验证，未启动模型、真实生成或全套回归。`floor_review.after_targeted` 和 `dispatch` 均沿用原返回值，集成可读 `handoff.entryInquiry` 或 `handoff_entry_return` 事件，`returnTo` 指向仍持有对象的建筑父任务，内容复核与入口流线保留分列。无新增共用接线或二次派工，真实触发由下一候选实测。站位抽查不证明双端搬运可达，未赋予入口台面新增权。

## r010 · 17:59 误绑与原物引文 · 待合并，真实生成待验

本地代码、专项与设计提交 `35dfd20`，18:11 北京时间。相对 `83b044e` 仅改本线七个文件，Git 差异校验通过。

2026-12-26 北京时间，从 `83b044e` 增量。只读查阅 r007 的 `check-1751.md` 与已公布 new 事件 69–76。核对交接时 D 能否按实物清单纠正同末名异室误绑或停止，Q 和 E 能否同时保留实物原话与后续位置引用。保持入口写域和 vision 分室地址校验边界，不运行模型和全量。

**真实旧证据。** r007/new 的代码冻结为 `597d3ba`，含本线 `55cacb4`。`@492f3d7` 选入口接待台的 top 与 folio，`@fa156b6` 否决，事件 62 再否。`@cdf91e9` 将样品室后段原话指向 `level1/entry/lab1`。事件 70、72、73 正确保护 `level1/room1/lab1/top1` 并退还原稿。74 的 pending 包有全文，局部三条引文均在后段，前 59 字仍在引文外。75 清单确认两室。76 卡在分室匿名取证，未调本轮 D，未产生交接试稿。最终 F 否决仍有效。

**变更与能力。** HandoffReference-1，WIR-C2 ENU 米。原 D 只见房间和可用面，不知道原叶属于哪侧。现在 `handoff.review` 从当前交付核实原叶，D 可对照真实清单、同稿否决、误选和引文外全文，自选改案或停止。工具核验关联的两处原话、原叶所在室，既有结构重交预算不变。Q 只从主区原物要求提取实物与主区承载，E 仍自主选已有整件、设计或拒绝。原任务若位于辅区，验证实际取用层副本双根，保留原接触与 F 否决。应用无法凭文本结构保证所有特征已被正确理解。

**隔离证据。** 本工作树 `.lab/mas_design/r010/handoff/`。`$new` 指主目录已公布 r007/new，`$out` 指本树本轮证据，`$py` 指主环境 Python，本树 wb。`Get-Content -Raw "$out/replay.py" | & $py - "$new"` 读取原始 recipe、mesh 和事件，还原 321 个构件、原叶 6 个接触件和三个可选表面。见 `final-replay.log`。用固定回执从未到达的派工接口续测，不调用 vision。错房后纠正仍受入口写域拦截，先错后停止、直接停止、重复只引后段均无新授权，原哈希 `3b5b6027…` 和全部 cells 保留。另测 Q 由后段“一副”修正为前段原物、两支竖直样管和连接提手，保留后段位置与活动。原册页不能直接充任单件。

**专项。** `python -m pytest -q -rs tests/test_mas_handoff_reference.py tests/test_mas_handoff_portable.py tests/test_mas_handoff_pending.py tests/test_mas_handoff_draft.py tests/test_responsibility.py -x --tb=short` 初检 109 项通过，见 `suite.log`。补充主区支承误引和旧否决原件反例后，引用、双根及首稿 39 项通过，以上五个测试文件末次复验 109 项通过，见 `final.log` 和 `suite-final.log`。`Get-Content -Raw "$out/snapshot.py" | & $py -` 仅将 `597d3ba` 的 geometry_bridge、sample_tools、portable 和 sample_review 载入内存配本线交接，8 项双根责任链通过，见 `snapshot.log`，不累加。Ruff 指定五个 Python 文件检查与格式通过。

**跨线与下一步。** `floor_review.after_targeted` 已带 `study.supportQuestion.delivery`，本次无需新增公共调用。vision 处理匿名地址。本轮保留入口预留区的试建禁令，纠正房名不等于获得入口写域。新建层板不能直接替换未在原稿测得的叶。入口既有台面如需试建，由集成另核限定叶授权、通道保留和可用视角。新造双根和首稿校正仍沿 r009 接线说明，实际能力待合并后由集成验证。

## r009 · 17:32 双根样件责任契约核查 · 待合并，首稿待接线

本地代码、专项与设计提交 `f8979ab`，17:42 北京时间。相对 `d08ec08` 仅改本线六个文件，`git diff --cached --check` 通过。

北京时间 2026-12-26。独立工作树从已交 `d08ec08` 追加。核查几何 `8eb3bbb` 在候选快照 `8ce1f41` 的 Portable-2 来源、双端支承、接收和否决。异向副本和三角面接触采用几何板块已提交记录，不另建场景。仅做责任链反例与隔离契约核查，不改共享入口。

**定位与修复。** 证据在本树 `.lab/mas_design/r009/handoff/`。`before.log` 与 `after.log` 对比了同一组 6 件超限、E 重交 3 件的回执。有效原行的双端引用为 `[3,2,1]`，从登记后的九字段行读取为 `None`。现将校正后的原始行单独返回为 `submittedMounts`，不改历史稿。辅区协商原先仅有来源列表，缺版本和双端关系。现对双根样件保留完整有序来源、原承载叶、版本和双端编号，随协商、联合检查、回签、F 和送审记录传递。`baseline.log` 六例失败对应上述两个缺口。开启原有返工后，`revision-before.log` 又显示辅区未收到来源及逐项缺证，现随原否决一并回传。

**职责。** WIR-C2 建筑 ENU 米，局部 XYZ 为向右、向远、向上，靠位为比例。主区 E 在 `sample_review.choose` 选择真实整组，辅区 E 自选接收、反提或拒绝。工具只传递证据、比较约定叶和验证整组。匿名 Q 分室核对原话，主区回签与 F 各自有效。校正不能覆盖 `sampleScope`，不保证每项已经做出。缺证不因 F 给通过而免检。未增加重试、决策或几何操作。

**隔离专项。** 本树 wb，主目录虚拟环境，禁用 pytest 插件自动加载。测试使用固定代理回执，替代现场探测、试建和几何验收，调用实际调度、协商、支承比较、逐项取证与退回。两脚均送入原叶检查。拒收不问 F，横梁两侧缺证、主区拒签和 F 否决在辅区选择停止后均交回两份相同原哈希，正例交回同一候选哈希。所有分支保留主件。

| 命令 | 结果 |
| --- | --- |
| `Get-Content -Raw "$out/packet.py" \| & $py -` | 对照实际展开工具与交接协商，修复后绑定顺序完整。`$out` 为上方证据目录。 |
| `python -m pytest -q -rs tests/test_mas_handoff_portable.py tests/test_mas_handoff_draft.py --tb=short -x` | 26 通过，见 `checked.log`。 |
| `Get-Content -Raw "$out/candidate.py" \| & $py -` | 取 `8ce1f41` 的 geometry_bridge、sample_tools、portable 和 sample_review 入内存，配合本线代码重跑上述 6 项新例，6 通过，见 `candidate-checked.log`。不重复计数。 |
| `python -m ruff check` 与 `python -m ruff format --check` 指定本次四个 Python 文件 | 均通过。 |

**既有几何与真实生成。** 仅引用 `8eb3bbb:MAS_TRACK_geometry.md` 的 r008 记录，几何专项 83 项及末次 8 项、原件与两副本异向实建和 WIR 重开，详见几何树 `.lab/mas_design/r008/geometry/copies/`。本线未复跑几何、模型服务或全量。`8ce1f41` 支持已有整组复用。新造双根及 HandoffDraft-1 未接入 `wb/sample_review.py::design`。若启用，集成与几何线须按规约核对空区、有效提交行和各稿绑定。下一步由集成在合并候选实测真实代理是否选择完整来源、能否据缺证返工或退回，现标待验。

## r008 · 17:08 首稿输入纠正 · 待接线、待合并

本地代码、专项与设计提交 `7f10843`，17:17 北京时间。相对 `55cacb4` 只追加本线四个文件，Git 差异校验通过。

2026-12-26 北京时间。从已交 `55cacb4` 追加，r007 候选保留指定提交。只读核对 r006/new 事件 118–123 和 `exchange-t6-main-oblique.png`。E 选定真实台面与空区后，初稿六行在 `sample_tools.expand` 抛出件数错误，尚未进入 `Drafts.record`。既有尺寸单项修正、已成稿的碰撞与轮廓编辑、匿名取证和内容否决全部保留。目标仅在首稿工具输入不合法时提供一次由原 E 更正或停止的机会。共享 `sample_review.design` 接线交集成，不改共享文件，不调真实服务。

**职责与限制。** `HandoffDraft-1` 只包住 E 的首次构造输入解析、展开和首次登记，工具不代造、代删或选参数。同一 E 读取完整旧输入、工具原始报错、原话、必要特征、主辅分工、支承路径及空区限制，决定重交完整方案或主动停止。尺寸专用更正和本次初稿重交不得叠加。已登记的冲突稿仍走原操作菜单。Q 的否定观察和 F 的内容否决不属于初稿输入，绝不向 E 或审阅者重问。校正后的实物可辨性和特征完整性仍待独立复核。WIR-C2 建筑 ENU 米，样件局部 X 向右、Y 远离使用者、Z 向上，靠位为比例。

**专项与证据。** 工作树内 `.lab/mas_design/r008/handoff/` 为下列 out。使用主目录虚拟环境的 Python，已核对导入本工作树 wb。设置 `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`，`& $py -m pytest -q -rs tests/test_mas_handoff_draft.py tests/test_responsibility.py` 共 40 项通过，无跳过，见 `final.log`。其中含新增的 20 项。Ruff 格式与静态检查通过。

- `Get-Content -Raw "$out/replay.py" | & $py - $new $out` 在内存中试接 `c548a7d` 的样件入口和工具，new 为只读 r006/new。用保留稿 `d1548c66…` 对齐第 121 条的选址与第 122 条完整请求，空区上限为 0.75 × 0.246 × 0.37 米。首次六件原回执复现第 123 条错误，接着分别模拟 E 停止及原样重交。二者各只新增一次询问，均保留首次错误、完整六行与原稿，未建档、未进入实建。模拟 E 直接拒绝没有第二问。见 `stop.json`、`unchanged.json`、`reject.json`。
- r006/new 第 19 条否定盲辨通过原解析器原样返回。将 r004/w4 第 83、96 条真实 F 拒绝回执作为非构造输入反例，均未发起校正。两者为边界检查，未重新进行 F 验收。第 119 条换叶问题仍归 r007 保护，本次单独回放第 122 条，不能推论原题已通过前面的支承核验。
- 独立教学样件使用已有 `tests/test_portable.py` 的三件输入，先模拟重复提交六行，再由脚本 E 明确重交三行。实际小规模 Blender 实建从 `f64eaa78…` 到 `deda6441…`，正面及斜侧均见主块、侧件、顶件，编号 1、2、3 均有可见像素。E 选送审并触发 `sample_submitted`，保留原稿。见 `confirmed.log`、`positive.json`、`isolated-0.png`、`isolated-1.png`。角色均为脚本代答，未调用真实服务，无整题通过结论。

**给集成。** 见 `spec/design/mas-handoff.md` 顶部。仅将 `sample_review.design` 首次请求和日志之后的 203–222 行换为 `handoff_draft.seed`，第 238 行原登记语句移入尺寸修正分支，避免重复登记。若接入新版几何工具，两个展开调用须沿用相同的 limit 和规则。共享入口、真实自然语言及独立验收均待集成。没有改动 r007 冻结点。

## r005 · 待合并，真实模型待验

2026-12-26 15:26 北京时间，独立工作树 790c，mas/handoff，基线 9ca7ec1。起始工作区干净，已核对主目录虚拟环境导入本工作树 wb。

目标为核查 r004/w4 两次拒收时的连续路径、实物和约定证据，改善负责人返工并保留 F 否决。先查看旧图和事件，再做专项测试、离线回放与隔离实建。证据放在本工作树 `.lab/mas_design/r005/handoff/`。不调用模型，不改共享入口，不跑全量。原题和新题待集成实测。

15:36 已对照主目录只读证据 `.lab/mas_design/r004/w4/`。两次单件图 `cross-t8-{initial,revised}-level.png` 是同垛最底件，`exchange-t8-{use,revised}-standing.png` 可见整摞。events.json 零起始序号 80、93 为试案，83、96 为 F 否决。请求 1a647、0b451 中均有 16.9 m 连续折线、两室前缘、源件和柜层，但主区 receiveView 为空，主区回签拼接了不同空区的宽深。84–86 仅把原列后退 0.02 m。

离线脚本 `replay.py` 从两份已保存的 realized 和 mesh 重建并核对全部叶件与连续路线，输出 `replay-80.json` 和 `replay-93.json`。按原朝向、固定抽查高度，第一层顶件无落点，第二层经过门框时受阻，第三和第四层均有可用静态路径。仅作诊断，未重跑 F。四组兼容专项首轮 62 项通过，见 `compat.log`。后续改选与否决结果见交付验证。

### 15:45 · 协议 1.1 自主性核对

- 生产链为 `architecture.design → floor_review.inspect → dispatch → handoff.review(early=True) → responsibility.decide → handoff.exchange → handoff_transfer.evidence / reassign`。沿用原来的单体首层、分室实物检查及模型能力开关。D 判定哪两个活动需要交接，已有充分证据或没有关联可跳过。Q 用原话绑定范围。主区 E 发出 offer，选样件、接收面及宽度。辅区 E 接受、反提或拒绝，选位置、排布、层位与取用顺序。Q 自选实物补测角度并独立盲辨，主区回签，F 独立检验。
- 用户原话与明确物件或支承引文为要求来源。旧例中用户要模型制作区、独立材料库和台面工序，跨区流转哪种样件、在哪张台面交接均为代理拟定。未要求增设专用交接设施。不得以自拟协议或路径通行替代每组工作台的使用证据。
- 返工时程序提供同一资产上的无碰撞候选及诊断，主区 E 决定是否换接收面或样件，辅区 E 指定候选中的实际取用点，可在该面上反提另一已约定样件。两方都可拒绝。改选仅一次，重新取证并要求回签、Q 与 F 通过。旧稿与否决记录保留，不把换绑定算成改网格。
- 固定工具负责第一列顶件、直接支承、主区参照对照机位、连续路径、空区和扫掠抽查、版本和编号校验。固定机位或最近空区仅用于测量。程序不评分选案，不依据题材选物、不代签。单件分支不再默认执行层距微调。组合件继续使用原有外形与层位复验。
- 对照图和 F 请求已保存在本工作树 `.lab/mas_design/r005/handoff/final-mini/`，`offline.json` 保存两次模拟请求、实参、角色回复和资产标识。改选前后为同一 Blender 实建网格。实建和脚本回复无法验证线上模型自主性。须由集成在合并候选中保存真实调用链和最终保留结果。

### 15:48 · 交付验证

代码提交 `c3a07bd`。接口 StockTransfer-1 作为可选证据扩展 RoomHandoff-1。仅单件交接启用，无共享接线请求。版本、单位、坐标、门限及兼容说明见 `spec/design/mas-handoff.md`。

本地证据目录 `.lab/mas_design/r005/handoff/`。以下命令在本工作树使用主目录虚拟环境，变量 `$py` 为其 Python 可执行文件，`$out` 为本地证据目录，`$old` 为主目录只读 r004 路径。环境设置 `PYTHONUTF8=1`、`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`。未读取用户配置。

- `& $py -m pytest -q -rs tests/test_handoff.py tests/test_cross_review.py tests/test_responsibility.py tests/test_portable.py` 通过 62 项。随后连同改选测试跑 70 项通过，见 `final.log`。该次启动于辅区反提扩展前。扩展后 `tests/test_mas_handoff_transfer.py -k "counterproposal or owner or True-True"` 通过 4 项，见 `counter.log`。多次运行不重复计数。
- 首次改选实建发现日志重复传入 version，见 `new.log`。将条件数据放在事件 request 内后，正例与后续专项通过。改选机位使用独立文件名，避免覆盖第一案。
- `Get-Content -Raw "$out/final-replay.py" | & $py - "$old/w4" $out` 复用旧网格，结果 `final-replay-80.json`、`final-replay-93.json`。两案各有 17 种通过静态预查的组合，未自动采用。旧例拒收结论保持。
- `Get-Content -Raw "$out/final-mini.py" | & $py - $out` 隔离实建双工位与储物架。初选件沿 20.9 m 步行路线在门框处受阻。主区改选另一工位及样件，辅区选择第三层顶件，20.6 m 路线扫掠通过，物件落下中心为建筑 ENU [-2.158, 0.527, 1.12] m。模拟回签、Q 和 F 通过后保留试案。正例于新增反提选项前取证。
- `Get-Content -Raw "$out/counter.py" | & $py - $out` 实建含另一层候选的场景，主区选 6 号，辅区反提 5 号，F 模拟通过，主区拒绝回签，原稿保留。详见 `counter/offline.json`。`Get-Content -Raw "$out/verify.py" | & $py -` 核对两组请求的资产、物件路径、连续折线、图像与掩膜哈希，拒签后的保留资产等于原稿，见 `verify.log`。
- `& $py -m ruff check` 与 `& $py -m ruff format --check` 仅对改动的 4 个 Python 文件执行，均通过。`git diff --cached --check` 通过。

固定姿态、首列顶件、单一落点及最多 48 个预查组合可能漏掉其他可行搬法。实建结果只证明调用链和静态几何，Q、E、F 回复均为模拟。无真实模型调用、全量回归、发布、推送或应用真机操作。原基准与新用途题均待集成实测，需区分未触发、拒收回退、采纳及整题结果，并核对保存重开与局改。

15:49 最终代码专项 `& $py -m pytest -q -rs tests/test_mas_handoff_transfer.py` 通过 9 项，无跳过，见 `transfer.log`。本分支待审阅与合并，未合入主分支。

## r005/new · 冻结候选责任追踪（只读）

2026-12-26 15:55 北京时间。证据在主目录 `.lab/mas_design/r005/new/`。按 `source.json` 核对 C2.74 候选 `1f11118`，使用 `git show 1f11118:wb/…` 查代码。该候选仅含 layout、content、geometry、vision 四线，未含 handoff 的 `c3a07bd` 或 `3c1fac5`。本支在该题未覆盖，不能记为本支实测失败或通过。仅追踪已存证据，无新生成。

**结论**　原文一直保留到最终 F。丢失的是桌面叶件的执行约束和同款布卷的独立处理责任。首层分派把多项并列要求交给一个房间的一组实物，落地装配无法兑现台面要求。没有启动主辅负责人协商。合入本支的单件交接改动本身不能修复入口绕行。

### t2 → t5 事实链

下列编号为 `events.json` 从 0 开始的数组下标，短码为 `requests/` 文件名前缀。几何为 WIR-C2 建筑局部 ENU 米。

| 环节 | 证据与范围变化 |
|---|---|
| t2 室内与内容 | 8–12、111 中工作桌和布卷分别记为 workbench、archive，布料库独立，机具要求进入 unsupported。实建 4 桌、主区 1 架、库内 2 架。16–22 选中 `level1/room1/workbench1/top1`，台面顶高 1.11，接触件为空。请求 `c74e70` 已给两种台上构造，但 4 条 features 均非用户连续原文，在 `content_revision.plan` 的逐字校验处停止，未建成两案。|
| t2 上交 | 23、24、42 中 `content_trials.rehearse` 第 485 行把 support 截到 group，保留原话、确认详情、问题、站位状态和单点限制。桌上语义仍在，但没有可执行的承载叶路径、约束引文与源资产绑定。此次上交确实抵达首层，未被布局问题覆盖。|
| 活动收缩 | 43–49、`d1ad67`、`99c02c` 把入口看桌、每桌有机具、桌间可走、独立库与两处同款布卷合为一项 entry。入口起点原文只直接修饰看桌，不能据此要求进门看见库内所有物件。首次选 core 包含组类 workbench，而 `b15125` 库存的叶类只有 case、handle、leg、panel、top，`activity.bind` 拒绝。补图后 Q 同时报缺机具与两侧布卷，`activity.choose` 返回空 request 和 room1。|
| 单室提前返回 | 50–55、`7e5aa3`、`b363bf` 中 t2 仅派 t5 的 assemblyRevision。`fixture_review.targeted` 第 452 行起只建 room1 的 check 与 floorParts，bound 为空。`review` 在该室选一组，Q 聚焦每桌机具，单组 verdict 覆盖原 check 的复合缺口原因。E 选 add。该分支返回 verified=None，`floor_review.inspect` 第 359–364 行直接返回，未进入第 392–426 行的全室盲辨与 dispatch。无 responsibility 或 handoff 事件。|
| 工具错位与回退 | 56–58、`2fff53`、`e33048` 的 gap.quote 仅指机具，activity、criteria 仍含同款布卷。existing.paths 里能看到 top1，但 `fixture_review.review` 第 333、426 行只提供 `assembly.sites` 的四处沿墙地面，`assembly.attempt` 根件父号 0 表示地面。E 选北墙，地面 Z=0.16。81、107 两次 Q/F 拒收，108 回滚到 `35f39329…`。可对照 `content-t2-base-station.png`、`fixture-t5-1-face.png`、`sight-t5-2-after-doorway.png` 和 `inspect-t5-2-oblique.png`。|
| 最终结果 | 112 中 query 为 unbound，reason 仍含两项缺失，assessment 仅剩 room1 的一条机具诊断。最终 F 请求 `1f57c9` 仍分别否决台面机具、两侧同款布卷、入口视线和桌间通行。库房和架体存在不能证明布卷存在。|

### 给集成的最小接线建议（未实施）

1. **保住承载关系。** 在 `content_trials.rehearse` 的上交记录保留可选 support、quote、源 assetHash 和测量状态，经 `architecture.design` 传给首层，避免与布局问题互斥。允许 E 对不合规引文做一次原文重选，禁止代改。到 `fixture_review.review` 的 add 之前，由负责人按原文区分台上、旁置、架上与独立落地，并在当前资产重绑叶件、净空及接触。台上缺件交内容负责人，无法执行则明确待验，不能以落地 sites 补位。不要将“桌旁”改成“桌上”。
2. **保住跨室任务。** 在 `floor_review.inspect` 的 targeted 提前返回点，保留单室结果及未决原文，按当前保留稿复用 parts 分支的全室 inventory、recognize 与逐室 checks，再交 D 判断是否有独立的共享物件任务或 skip。只对剩余跨室任务调用 `handoff.review(early=True)`。不要把单室 summary 直接传入，缺盲辨会跳过，缺辅区 check 会在 `handoff.py:1199` 查找失败。也不要无条件再次 dispatch，skip 后会重复走单室装配。按资产与原文去重，串行执行，变更后重测；跨室结果只更新对应义务，不覆盖每桌、入口或通行的未决项。
3. **限制与验收。** `portable.realize_source` 每室仅允许一份 portableKit，桌上机具和跨室样件可能冲突。该题 archive 要求 room 为空，`handoff.inventory` 会保护已有柜组，不能绕过保护去改架。当前交接面与单件长方体能力也不能自行证明桌旁位置或卷状轮廓。无合法支承或无法独立辨认时允许反提、拒绝或保留缺口，不能复制四桌、假定同款或用单点通过替代逐桌核验。建议合并候选分别记录各要求的引文、负责人、源和候选资产、实物路径及最终状态，验证单室拒收后跨室仍可独立处理，跨室通过后其余缺口仍交 F。

## r007 · PendingHandoff-1 · 待接线、待合并

### 16:42 复核增量 · SupportTask-1

2026-12-26 16:56 北京时间，本地代码及专项提交 `aec7657`，相对 `24fedf8` 只涉及本线六个文件。状态为待接线、待合并。下列两次专项有重叠，均禁用 pytest 插件自动加载，使用本工作树导入和主目录虚拟环境。

- 阶段回归 `& $py -m pytest -q -rs tests/test_mas_handoff_pending.py tests/test_responsibility.py tests/test_handoff.py tests/test_mas_handoff_transfer.py` 通过 94 项，无跳过，见 `.lab/mas_design/r007/handoff/r006/first.log`。启动于末次补充原单点重复新增和错组责任反例之前。
- 最终专项 `& $py -m pytest -q -rs tests/test_mas_handoff_pending.py` 通过 50 项，无跳过，见同目录 `final.log`。末次复跑存档及隔离入口见 `confirmed.log`，通过。Ruff 格式、静态检查和 Git 差异检查通过。未启动真实模型或全量回归。

从已交 `24fedf8` 向前追加，未切换或修改 `c548a7d`、`bd91f81`。检查 r006/new 的事件 13、29、38、56、60、81、104 和站位、侧柜、落地图片。原叶与另室同名叶都存在，选中另室后同一引文错误失去支承保护。目标是在单室行动时保住任务，区分独立落地需求，给支承重选设独立复核。共享接线由集成在现有 after_targeted 内完成。

**16:55 追踪与追加。** `c548a7d` 的 `fixture_review.review` 第 341–345 行按目标房间清空保护，第 370 行开始的引文检查失效。事件 13、29 和 38 锚定 `level1/room1/altar1/displayCounter1`，56 指向 `level1/room2/altar1`，同一句原文、两室同末名叶均存在。59 只证明另室侧柜缺件，60 仍获 add，81 三个根件直接落在高 0.16 米的地面，原叶顶高 1.08 米。104 回滚至 `d1548c66…`。图片见只读 r006/new 的 `content-t2-base-station.png`、`fixture-t5-1-face.png`、`inspect-t5-1-oblique.png`。106 已重新绑定原叶，119 再次改选同室 `reception1/top1`，123 实际因初稿件数不合规回滚。

**代理与工具。** 引文交叠不随房间、同末名或补查消失。单室检查后守住原叶，未经证实的 use 和地面 add 都退回。引文分离时由 D 明确选择独立落地或保留，程序不从房名决定。跨室沿用既有 E 选点、Q 观察、主区回签、F 验收。自有 `handoff.exchange` 给 E 原责任与当前实测，只有来源匹配的 pending 包可另提同类承载叶。工具测原叶、候选叶、根件和旧接触。重选需理由、两处实测对照和 F 明确核对两条完整路径。F 的一般通过无法替代换位签认。相同种类不证明用途相同，语义、位置与观察仍由代理复核。指代或同义异句尤其需要 D/Q 把关。

**隔离证据。** 本工作树 `.lab/mas_design/r007/handoff/r006/`，WIR-C2 建筑局部 ENU 米。用 `git show bd91f81:wb/content_delivery.py` 的只读快照在证据目录内执行 begin、bind、measure、check_source，依据事件 13、17、29 重建可选交付。运行 `Get-Content -Raw "$out/replay.py" | & $py - $new $out`，其中 new 为主目录只读 r006/new，out 为上述本线目录。恢复 343 单元原稿和 348 单元拒收稿，核对构件、路径、源哈希、站位 [-4.4, -0.22] 米与路长 10.24 米。旧上交、旧绑定及新包均保护同一叶，换稿请求重测。重送存档 Q/E 回答至实际 exchange，在 claim 前拦下 119 的异类改选。仅在内存中试接 `c548a7d` 单室入口，使用事件 62 的检查记录、60 的 add 和模拟 use，二者均未进入地面装配，保留原稿和 uncertain。见 `confirmed.log`、`checks.json`、`seam-add.json`、`seam-use.json`。这些是本地回放和隔离接线试验，不是模型新答或已合并实测。生产代码及仓库测试未导入未合并分支。

**接线更正。** 按 `spec/design/mas-handoff.md` 顶部申请，集成透传原包、取消按室清空、用 `fixture_guard` 复核每次取证并在沿用前检查 `mayUse`。保留唯一 `after_targeted` 和原有 `room_checks → handoff.review → exchange`，不另调 `after_local`。下文基于 `c5e5a4b` 的旧接线建议不应用于 `c548a7d`。单室共享文件未改，真实自主反提与换位验收待集成。

本线实现、规约与专项提交 `20a94ad`。2026-12-26 16:34 北京时间完成本地提交。仅本板块五个文件，`git diff --cached --check`、Ruff 格式和静态检查通过。r006 仍取 `c5e5a4b`，本次追加由 r007 候选独立接入。真实模型待验。

2026-12-26 16:18 北京时间。独立分支 mas/handoff 从本线已交的 c5e5a4b 向前追加，不改 r006 冻结提交。工作树起始干净，已核对主目录虚拟环境导入本地 wb。目标是在单室检查后，由 D 对当前实物、已有责任和未决原话做独立分派、反提或拒绝，保留叶级支承与原稿。只开发本线接口、反例测试、规约及日志。共享入口待集成接线，使用 r005/new 存档和无关联对照做离线回放，不调用真实模型，不重生成原题。

### 自主决策与固定工具

16:33 北京时间。`wb.handoff_pending.after_local` 在单室已查的前提下只用当前稿重建两室实物和支承清单。Q 对 `pendingQuote` 的约束在 `wb/responsibility.py` 内按可选字段启用。D 依据完整原文、未决范围、单室记录和已领引文选跳过、拒绝、向原负责人反提或独立派工。主区 E 决定参照物和使用面，辅区 E 决定接收方式，双方可拒收。两室如何连接是代理提案，只有原文明确的部分可作硬约束。F 保留独立否决。程序仅复测、检查权限和原文交叠、执行所选分派、保留或回滚。不代选方案，不因房名或题词推断需求。

对照 content 的 `97b5d22` 定义实现 `ContentDelivery-1` 接收，无跨分支导入。缺包允许独立判断，过期保留未决范围并请求重测。处于 `current` 的单点证据也不能证明其他位置。首次开发核对时发现正面可能阻塞而侧面可达，已分开复测正面、所选方向、站位与长度。新增内容须受原叶直接支承，原接触件不可丢失。整组名、邻面、悬出和地面均不能替代。对于已有或已保留的单点不再授权新增。跨室成功时也保留单室 `assessment` 和 `localScope`，换稿标注 `recheckLocal`。

### 回放与验证

证据在本工作树 `.lab/mas_design/r007/handoff/`。使用主目录 `.venv/Scripts/python.exe`，下称 `$py`。只读 `r005/new` 的事件与实建网格，WIR-C2 建筑局部 ENU 米。`Get-Content -Raw "$out/replay.py" | & $py - $new $out` 以该旧案目录为 `$new`，本线证据目录为 `$out`。核对恢复的构件、路径和资产哈希，保留稿 `35f39329…` 对应 392 个构件单元。按事件 17、21、23、112 重组交付包，D/Q/E 脚本代答，真实调度与几何工具运行。旧案当时没有新包和新交接。以下是离线验证，本轮没有新增真实角色决策或新场景。

- `assigned.json` 和 `legacy.json` 分别带包、缺包。保留 t5 的机具原文，另取涉及两处布卷的引文，t2 只派一对模拟任务 t6/t7。Q 绑定布卷，主区 E 因台面无法证明桌旁而拒绝，旧稿保留，不能把同款材料算作完成。重复调用不再派工。
- `counter.json` 反提交给 t5，`duplicate.json` 拦下重领，`stale.json` 换源哈希后直接请求重测。`unrelated.json` 在相同网格改用两室独立阅读与陈设要求，D 选 skip，无子任务。`attachment.json` 在事件 76、98 的实际拒收稿上核验指定工作桌 `top1` 顶高 1.11，两稿根件底高均为 0.16，均未直接贴合。汇总见 `replay.log`。
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`。阶段回归 `& $py -m pytest -q -rs tests/test_mas_handoff_pending.py tests/test_responsibility.py tests/test_handoff.py` 共 67 项通过，见 `round2.log`。对齐正式测量字段并补齐反例后，最终专项 `& $py -m pytest -q -rs tests/test_mas_handoff_pending.py tests/test_responsibility.py` 共 55 项通过，见 `confirmed.log`。两组有重叠。`ruff check` 通过。专项含本地小规模实建、脚本回执与模拟采纳，不能证明模型能独立提出好方案。

### 接线与待验

详见 `spec/design/mas-handoff.md` 的 r007 接线申请。请集成在 `architecture.design` 并存布局问题与交付包，在 `fixture_review.review` 选择行动前保护原承载关系，在内容回签前核验全部新增根件。`floor_review.inspect` 的 `targeted` 提前返回点交 `after_local`，不重入单室。反提返回原负责人和依据，实际回送由集成处理。未接线时无法阻止旧单室路径先落地。交接仅支持一次明确共享物件及两个实际房间，重叠引文保守拦截，同义异句仍靠 D/Q 复核。实题新旧对照、完整 F 验收和保存重开待集成合并后验证。
