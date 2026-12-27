# 灯光与材质设计

## r006 · 2026-12-26 15:42 +08:00 · 待接线、待合并

- 起点 312ec77，独立工作树 4c5e，mas/lighting。已核对主目录虚拟环境导入本树 wb。
- 目标是让代理自选使用区、观察角度和局部光材变量，比较原稿与持久化候选，保留硬约束及原稿。先追溯 r004 原图与事件，再确定最小生产接口。
- 不改基准、共享材质、导出或其他板块。只在本树做专项验证，真实模型与合并整题待集成。

### 15:45 +08:00 · 证据定位与接线申请

- 只读 r004/w4/lit/room1.png 与 verification/new/lit/room2.png，原图均为隔离目标、840×504、78°、EV 1.5、Cycles CPU、AgX、12 样本、4 反弹。前者工作面与抽屉暗木邻近，已有 10 个 work_light。后者桌椅与地面暗部接近，茶室 pendant1/opal1 实为 opal，无 emissive。原图不证明照度或缺件原因。两份 events.json 有 fixture_scope、room_observation、geometry_check、scene_check，未见局部光材同机复测事件。
- scene.py 禁止建筑 partColors。使用 Architecture-1 overrides + Components-1 逐叶路径，调用 architecture.realize 后重绑。WIR-C2 的 emissive 是 [0,1] 线性 RGB，未见独立灯光对象或功率。诊断光照不写回。
- 申请集成在 wb/composition/flow.py 的 construct_one 内 architecture.design 后且 deliver 前，仅初建单实例室内建筑、非街区/原型/步廊，调用 wb.lighting_trials.review(run, scope, owner, text, result, flow.builder, locked=...) 并用返回值替换 result。若有禁改项，传入构件路径前缀，整栋禁改直接跳过。入口可用性、约束与实测详见规约，未接线。

### 15:59 +08:00 · 专项回放

- LightingTrial-1 的 E 入口、授权与失败语义见 [设计规约](spec/design/mas-lighting.md)。初建单实例，首层同室，一机位。原稿只读，逐案一叶，每案独立重建、核对全体构件三角面与法线。曾因 JSON 消去负零而误拒，逐件数值差均为零，已统一零值并保留非零变化拒绝测试。
- 证据根为本树 .lab/mas_design/r006/lighting/。room1、room2 的 PNG 和 JSON 是旧两栋建筑各自原机位转局部、缩至 420×252 的补充诊断。教室 workbench2/top1 中位亮度 57.45、panel1 为 50.07、灯罩 225.28。没有据此批量改灯。两例用户目标见原事件 fixture_scope，茶室缺少可辨壶形不能靠灯光补齐。
- comparison/mock.json 是模拟 E 回执、真实 Scheduler、Blender 和 Cycles。模拟选取 r004/verification/new 的 room2 原机位，固定 78°、1.5 EV，比较左前方 level1/room2/pair1/top1 和同组 chair2。目的仅为验证传递、差异和保存。未让用户模型选案，模拟选择不是质量结论。lighting_pixels 读回的三帧测量已用独立 PNG 解码交叉核对。
- 以下均为显示亮度码值 0 至 255。420×252 同组内使用面去边 1371 px，邻域 570 px，参照 1114 px，全图 105840 px。邻域为叶轮廓外 2 至 4 像素的混合背景。读数与逐像素差异在 comparison/surface.json。

| 相对同一原稿 | 灯罩中位 | 使用面中位 | 邻域中位 | 面减邻域 | 面减参照 | 全图平均绝对差 | 使用面平均绝对差 | 全图 / 使用面绝对差大于 5 的像素数 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| base | 124.11 | 20.97 | 24.47 | -3.50 | 1.49 | 0 | 0 | 0 / 0 |
| trial1，pendant1/opal1 从 opal 换为 work_light | 224.28 | 22.11 | 25.18 | -3.07 | 2.42 | 2.650 | 1.040 | 9173 / 0 |
| trial2，从原稿把 top1 的 walnut 调为 light_walnut | 124.11 | 36.96 | 24.75 | 12.21 | 17.48 | 0.330 | 19.219 | 1615 / 1371 |

- 反例为 trial1，灯罩明显发亮而桌面与背景差值只变化 0.43，不能证明可读性改善。模拟返工试同材浅色并选 trial2 验证持久化。左前桌沿和桌面局部有分离，全图仍暗，右侧桌椅未改，未证明整个使用区达标。代理可因不协调、证据弱或硬约束保留原稿，工具不按亮度差选赢家。
- 原 WIR e0d7f7f1，经 Project.offer、accept、ProjectFile.read 保存并重开 comparison/WIR，源摘要 71e499b8，资产 43bc4389。comparison/saved.json 记录完整摘要。SceneCheck 和逐件重绑通过，只有指定叶变化，材质槽包含 light_walnut，原稿覆盖为空。重新运行 tools.arrival_views.capture 与 tools.lit_views.capture，比较原 room2 和 comparison/lit/room2.png，除源摘要外该镜头与渲染设置相同，详见 check.log。840×504 原图与重开稿使用面 5913 px，中位 19.97→35.89，邻域 1104 px，中位 23.76→24.01。面减邻域 -3.79→11.88，面减邻椅 0.28→16.20。平均绝对差全图 0.317、使用面 18.976、邻域 0.425。绝对差大于 5 的像素全图 6377/423360、使用面 5913/5913、邻域 0/1104。两种分辨率分别比较。

### 16:00 +08:00 · 待接线、待合并

- 最终版同一旧例再跑，paired/mock.json 为模拟回执与真实逐帧观测、成对差异，三张同名 PNG 与 comparison 对照。两案的使用面、参照和全图、邻域差异均与独立读回相同，选取的资产与重开稿一致。
- 主目录虚拟环境在本树运行 python -m pytest -q tests/test_mas_lighting_trials.py --tb=short，22 通过，见 pytest.txt。含隔离的小规模 Blender 单叶重建与 WIR 保存重开，另含模拟决策、保留、越界、禁改、过期、曝光变化、不可见、无变化反例。python -m ruff check wb/lighting*.py tests/test_mas_lighting_trials.py 通过。
- 待集成按规约接线并验证真实 E 选区、提案、复测、返工或保留，核对最终 WIR 与 F。模型自主性、真实应用预览、基准、新题与平台一致性待验。未调用户模型、未改共享代码、未全量回归、未打包推送。
- r006 代码、规约与专项测试提交 caebb78，基线 312ec77，分支 mas/lighting。接线申请见上，等待审阅。

## r007 · 2026-12-26 16:19 +08:00 · 待合并、待实测

- 以 r006 冻结提交 c42c2e9 追加，保留历史和接线边界。目标是让 E 依据使用面、窗边与室内、邻组之间的实测关系判断局部变化是否值得保留，增加暗部和高光损失反馈。只复查 r005/new 旧稿并做专项，禁用真实模型，曝光和光照固定。

### 16:27 +08:00 · 离线反例、重开与待验项

- 旧证据取自主目录 .lab/mas_design/r005/new 的 events.json、project、lit/room2.png 与 arrival/room2.png。fixture_scope 指向入口、工作桌和独立库的共享物件。固定 room2 是库内诊断机位，不能代替入口视角。WIR 742375b5 的两排柜内有 book 叶件，调亮侧面不能证明布卷外形存在。没有按题材或路径写生成分支。
- 基于现有 review 追加 LightingRelations-1，详见 [规约](spec/design/mas-lighting.md)。E 可选同室只读邻组、窗边实体、可验证的窗洞与使用面背景。测量包含暗部和高光进出、区域内部细节、同组其余叶及未选邻组变化。程序不评分或选案。共享接线由集成沿用 r006 入口。
- 本树证据 .lab/mas_design/r007/lighting/。source.json 为 840×504 原稿测量。mock.json 为模拟 E 的选区、提案、反提、保留与真实 Scheduler、Blender 网格、Cycles 观测。base.png、trial1.png、trial2.png 为 420×252 固定诊断图。使用旧机位转局部 ENU 米，水平视角 78°，EV 1.5、AgX、12 样本、4 反弹。选 level1/room2/archive1/case2 为焦点，@surround 为主参照，只读 archive2 与北面 window1。真实模型自主触发待验。
- 两案均由原稿独立试建。trial1 仅将左柜侧板 walnut 调为 light_walnut，trial2 反提将 pendant1/opal1 从 opal 换为 work_light。以下为同一 420×252 机位，显示亮度范围 0 至 255。

| 指标 | 原稿 | trial1 | trial2 |
| --- | ---: | ---: | ---: |
| 左侧板中位亮度 | 2.78 | 9.56 | 6.70 |
| 左侧板减紧邻背景中位差 | -9.21 | -2.03 | -8.37 |
| 左侧板暗部像素 / 1054 | 1054 | 1046 | 1054 |
| 同组其余去边叶面暗部像素 / 73 | 66 | 66 | 66 |
| 右柜暗部像素 / 1676 | 1481 | 1481 | 1455 |
| 右柜内部相邻亮度差 90 分位 | 8.49 | 8.49 | 8.91 |
| 窗边实体中位亮度 | 32.75 | 32.97 | 38.54 |
| 窗洞天空中位亮度 | 213.94 | 214.02 | 214.02 |
| 全图暗部像素 / 105840 | 33910 | 33753 | 14659 |

- trial1 侧板变亮，和背景的分离反而缩小，右柜无任何像素亮度变化超过 5。trial2 全图有 88368 个像素变化超过 5，左侧板却仍全部落在暗部。右柜近黑像素从 173 降至 0，有局部变化，仍不足以说明货架内容可辨。两案都没有解决柜内物件辨识问题，模拟回执选择 base。高光端点损失在此旧例未出现，另用合成相反方向的像素交换及邻组高光损失测试，不冒充实景。
- 另将未采用的 trial1 独立写入 rejected-trial1-WIR，Project.offer、accept、ProjectFile.read、SceneCheck、逐叶几何和重绑通过。reopened.json 记录新摘要 9974d0c0、资产 b2d6da97，只有指定叶差异。tools.arrival_views.capture 和 tools.lit_views.capture 重拍该机位，除源摘要外与原稿相同，见 replay.log、lit/room2.png、paired840.json。840×504 同条件左柜侧板暗部 4553→4541 / 4553，背景差 -5.48→+0.58，右柜暗部 6369→6370 / 7133，右柜亮度变化超过 5 的像素为 0。窗洞中位均为 213.94，亮部均为 0。两种分辨率的固定像素环取样范围不同，试案背景差变号，均显示绝对分离减小。
- 专项命令 python -m pytest -q tests/test_mas_lighting_relations.py tests/test_mas_lighting_trials.py --tb=short，39 通过，见 pytest.txt。新增覆盖窗洞遮挡、参照不足、跨室、越权、暗亮损失抵消、单叶可见与只读邻组。旧例回放后补充窗组中心、lighting_context 日志与灯具组参照保护，专项测试含模拟调度，未重跑整题。未调用真实模型、未修改共享文件、未全量回归、未推送打包。待集成试合后验证真实 E 的关系选取、保留或反提及最终 WIR。
- r007 代码、规约和专项测试提交 32092e6，父提交 c42c2e9。待审阅与集成。

## r008 · 2026-12-26 16:43 +08:00 · 待接线、待合并

- 从 r007 精确提交 e2d024b 追加，核对集成 c548a7d 的生产回退与 r006/new 旧实案，W4 空引文作为拒收对照。目标为同叶、邻件、几何、机位的局部复验及必须失效的影像、用途断言清单。旧验收不迁移，未重验不得采纳。只读旧证据，不调模型。

### 16:55 +08:00 · 真实旧稿的局部复验

- 核对 c548a7d。wb/architecture.py:1740 首层检查早于 :1899–1908 绑定和发布 floor_evidence。composition/flow.py:1024 的光材试改在其后发生。design_review.py:100–110 保留旧验收绑定的原稿。creation.py:284 只取当前资产的验收证据。禁止删除回退条件或替换旧摘要来采纳试稿。
- 新增 LightingRecheck-1。local 比较被选两稿的真实网格和受信事件。before_floor 把未绑定构造转入同一 E 入口，返回未绑定的待复核试稿及局部记录。新稿只用本次实建报告，不复制旧验收。接线申请和失效清单见 [规约](spec/design/mas-lighting.md)。集成将合格单实例的试改移至 art_review 后、floor_review.inspect 前，避免二次调用。若首层用途、内容、交接或后续 F 未重新验证，不得采纳。局部记录不授权发布。
- 只读 r006/new 的正式 WIR 824f5484、原图及 events.json。按数组零基编号，129 的 floor_evidence 绑定 aad2a479，接待台展示及库房取送均 uncertain。131 的 survey 引用原话，132–139 的 E 选择 trial1，140 退回原稿。138 的理由提到望远镜，但实图与对应柜台叶件不能证明该实物存在，需重新盲辨、验证入口视线、活动和跨室取送。保留稿未改变。
- 本树 .lab/mas_design/r008/lighting/local.json 记录直接以原 WIR 重建试稿的实测。与 c548a7d 原试案的绑定摘要 46571da7 完全匹配。level1/room1/reception1/top1 由 walnut 改为 light_walnut，局部 ENU 米包围盒 [-6.09,-2.18,1.12] 到 [-4.23,-1.32,1.20]。343 叶三角形坐标和法线一致。同组 10 个邻件几何、材质及投影位置不变。原诊断相机 [-3.2,-2.6,1.5] 指向 [-5.08,-1.62,0.98]，水平 70°，EV 1.5，Cycles CPU、AgX、12 样本、4 反弹，420×252。目标掩码同为 7589 px。台面中位亮度 20.18→38.33，暗部 5750→0，背景差 -37.40→-19.50。邻面 panel1 为 62.90→63.04，纸页 folio1 为 78.40→79.96。邻件本身未改，不意味着原图可继续用。该机位在柜前，不能代替进门镜头。
- replay.json 为回放真实旧 E 回执和本地 Blender、Cycles 实建。未绑定网格 d1548c66→6efcde24，重绑 aad2a479→46571da7。没有发布 floor_evidence。base、trial1、trial2 的资产、诊断参数、逐叶读数与旧稿相同。pixels.json 独立解码对照三组 PNG，BGRA8 逐像素一致。PNG 文件摘要不同，含日期和渲染耗时等不同元数据。之后补充新帧 RGB 摘要、同任务或同资产后置拒收和回执一致性核对。最终版 local 已用原事件再验证，原回执无 rgbHash。新入口最终版用真实小网格、模拟图像专项复验。
- W4 原事件 84 同时含 quotes=[] 与 4 个观察组。原版本的空列表可通过 all，不能把当时退回归因于空引文。本次独立拒绝空引文，保留单组的对照仍拒收，见 w4-rejection.json。E 可自行保留原稿，不自动填引文。
- 在本树调用主目录 .venv/Scripts/python.exe，已核对导入本树 wb。python -m pytest -q tests/test_mas_lighting_recheck.py tests/test_mas_lighting_relations.py tests/test_mas_lighting_trials.py --tb=short，54 通过，见 pytest.txt。覆盖双边改曝光、移动相机、伪造选择、陈旧帧、改槽、改网格、额外覆盖、越权和已有验收拒收。没有调用真实模型、运行整题、改共享文件或写主目录。生产接线、新用途复验和整题采纳待集成。
- r008 代码与规约提交 6aee054，父提交 e2d024b。待审阅、接线与真实复验。

## r009 · 2026-12-26 17:08 +08:00 · 专项完成，待集成复核

- 基线 ebf08d2（供集成试合），本次按板块顺序单独追加。仅核查旧 WIR 和历史调查，不另跑整题。
- 只读 r006/w4 的 WIR a85b3056、events.json、lit 与 arrival 原图和参数。事件按零基计。38 的 layout_trial.focus 为 refer，room 为空。r006/views.py 未取到有效房间，按面积选了材料库 room1（59.86 m²）。制作区 room2（32.704 m²）有四组工作台，材料库也有一组。62 的旧责任声明提到主区 room2，只用作历史线索。84 的 E 调查另选了材料库四组、quotes 为空，85 笼统拒收。二者为独立路径，改调查不改变正式取证脚本。
- 本树 .lab/mas_design/r009/lighting/coverage.json 保存来源、局部 ENU 米机位、水平视角度、三角形遮挡及去边一像素后的样本统计。旧 lit/room1 和 lit/portal 为 840×504、78°、EV 1.5。room1 的材料库台面有 12674 px，制作区四面全为 0。portal 从外侧仅见局部，制作区按台号依次 175、0、175、0 px。E 首答的独立机位按 420×252、70° 投影，材料库 16956 px，制作区仍全为 0，未渲染。按 arrival/room2 原机位投影至 840 宽，制作区四台分别为 916、9079、2236、9800 px。普通投影不能提供制作区的同曝光亮度。请集成根据代理确认的使用目标补对应正式机位，无法确定则注明缺证，避免按面积推定主区。
- 入口、事件和失效条件见 [规约](spec/design/mas-lighting.md)。在首次测量前可向 E 返回两项具体问题，并允许一次完整重交或停止。重交前检查权限与源绑定，重交后按原规则检查。plan、compare 同时收到所选房间和各组可见叶数。local 复核重交原因和时序。无共享文件改动，无增曝、自动截组、填词或选案。
- survey.json 用本树 Scheduler、原资产和旧回执，只核对到投影，主动中止测量，不生成新亮度或发布结果。W4 复用真实首答，模拟重选 room2/workbench2、只读 workbench4 时 top1 有 2118 px，另测主动停止及重复无效，均保留原稿。r006/new 原 E 有效三组选区一次通过，接待台 top1 为 7589 px。隔离样本 r006/lighting/paired 的旧模拟回执和 r004/verification/new 原 WIR 一次通过，pair1/top1 为 1371 px。两例均与旧记录一致。
- 已核对主目录 .venv/Scripts/python.exe 导入本树 wb。python -m pytest -q tests/test_mas_lighting_trials.py tests/test_mas_lighting_relations.py tests/test_mas_lighting_recheck.py --tb=short，69 通过，见 pytest.txt。覆盖双拒因、切换房间、原稿不动、同曝与跨室限制、重交记录缺陷及旧验收失效。四个改动 Python 文件 ruff check 通过。未调用真实服务、未重跑 Cycles 或全量。真实 E 是否改选、制作区同曝效果和整体验收均待验。
- r009 代码与规约提交 5413c3e，父提交 ebf08d2。保留冻结历史，待审阅与候选接入。

## r010 · 2026-12-26 17:33 +08:00 · 接口核查

- 基线 45633e7。只读集成候选和 r006/new 已有三稿，检查旧首层验收绑定、写入前后、回滚和源文件重开。保持共享入口不变，不渲染、不调模型。

### 真实旧稿与回滚重开

- 本树证据 `.lab/mas_design/r010/lighting/reopen.json`。只读 r006/new，事件编号从零计。129 绑定原资产，两室均 uncertain。139 的 E 选 trial1，140 仍留原稿。144 做场景检查，145 因接待台和库内的望远镜及跨室取送缺证，F 未通过，选择 draft。没有历史首层成功结论可继承。
- 按 realized 缓存的路径、构件、覆盖和材质槽，把三份 Mesh-1 重新附上构件索引，逐一与 lighting_observed 的资产和旧 PNG 摘要核对。原稿 d1548c66 → aad2a479 为 walnut，trial1 6efcde24 → 46571da7 为 light_walnut，trial2 7dd8e4c7 → 3df6666f 为 dark_walnut。343 叶几何和法线一致，试稿均只改 level1/room1/reception1/top1。诊断机位与 r008 相同，EV 1.5，台面均 7589 px。原记录暗部依次为 5750、0、6111 px。未重新测光。
- 通过 ProjectFile.read 两次读取 WIR-C2，正式内容摘要 824f5484 和文件字节摘要均未变，SceneCheck 通过。对象引用 aad2a479，overrides 为空，槽顺序与逐叶实际用色等于原稿，整栋逐叶颜色摘要前缀 ed2ffe64。两试稿均未进入资产清单或场景引用。回滚没有串色。重开通过不改变原有 F 失败。

### 隔离接口验证

- `interface.json` 取 Git 快照 8ce1f41 的 design_review 与 ebf08d2、45633e7 的 lighting_trials、lighting_recheck 分别在本树进程内核对，底层模块来自本工作树。每版 16 个对照，结果一致。后置入口模拟两稿各遇原 uncertain、模拟旧 keep、无记录。前两者退回原稿，无记录时会返回试稿。before_floor 遇同任务或同原资产已有验收、试改中追加验收均拒绝。干净输入复用 r008 待验稿事件，只返回 pending_floor_review，没有创建首层验收。local 可独立核对真实历史两稿，替换候选、错绑原图、变更曝光均被拒收。
- `draft.json` 对照开发中的集成工作树，不计入 8ce1f41。只读加载 design_review.py 文件摘要 cca39d52。复用 r008 实际待验记录和 r006/new 三份裸网格，模拟 before_floor 返回及首层回调。8 个用例。旧 uncertain、错稿和新增告警均按 6efcde24 → d1548c66 顺序检查试稿再检查原稿，过期试稿直接检查原稿。完整模拟两室 keep 可留下候选。但缺检查、只报一室或返回带旧标记的模拟 keep 也能留下候选。具体范围及最小修正位置见 [规约](spec/design/mas-lighting.md)。这是共享检查接口的反例，未发现光材模块复用旧首层通过的生产缺陷。
- 仅更新 Markdown。未改共享入口、生产代码或冻结历史。未调用真实模型、重新渲染、重跑 F 或全量。新接线整改及自然语言真机结果待集成验证。

## r011 · r007 已公布旧稿的调查纠错和灯位覆盖

- 基线 88193c2。只读 check-1751.md、w5 与 new 的已公布响应和源证据。离线比较组选区、照明实物和实际使用面，不调用新题、模型或全量。

### 真实首答与隔离回放

- r007 冻结 597d3ba 的光材模块沿用 ebf08d2。W5 请求 4f331cf，事件 56–57，原文有效，选 4 组、1 窗，展开共 76 叶。new 请求 845815f，事件 48–49，3 组、2 参照，跨 level1/entry 和 level1/room1，东侧 window1 只关联入口，pendant1 在另一室。两次都没有重问或换色。原调查绑定是验收前 _draft 摘要，不能直接与带验收字段的 WIR 配方摘要比较。用保存的实物重建调查输入，核对资产、原话、房间、范围与锁定项一致。
- 本树 .lab/mas_design/r011/lighting/survey.json 保存真实首答、现有 88193c2 的拒因和本次 Scheduler 纠错输入。88193c2 可重问 W5，跨室时尚未产生可更正拒因。本次增加实际同室清单、展开叶数、配额与各室请求归属，首答原样保留。在 E 的一次更正中可以自主换组、换室或停止，不自动把参照挪到另一室。
- 两题各用模拟回执验证停止、重复原错误、重新选区。W5 模拟重选首台与一灯，邻台和窗仅观察。new 模拟只选入口两组和一窗。保持各自原调查机位，420×252 目标去边投影分别为 2450 和 1263 px。原禁改路径不变。到投影为止主动停下，未渲染、未试换、无新采纳。前置复核按源清单重算拒因。

### W5 已有发光实物与成像限制

- content-w5.json 对应 WIR 2e07cad8、资产 5ce73619。按事件 36 的实际目标 level1/room1/workbench1/top1 与其余五台逐一核对。六个非零发光叶为 work_light，WIR 线性 RGB [1, 0.887923, 0.701102]，旧 lit_job 对发光材质使用强度 1。每个发光叶中心竖线分别命中对应台面一处，局部 ENU 米。发光体下缘 2.708，台面 1.110，净间隔 1.598，竖线中间未检出遮挡。此结果不能说明照度、工序可辨或缺少其他灯具。
- 核对旧 lit/views.json 的 WIR 摘要、实例和相机。原 PNG 为 Cycles CPU、AgX、12 样本、4 反弹、840×504、78°、EV 1.5。用实际实例变换转局部重投影，逐叶去边。room1 只见第三台 81 px、第六台 84 px，首台 0 px。portal 仅见前三台，分别 126、27、13 px，第一灯 12 px。首台中位显示亮度 39.81，邻域差 -39.97，单位为 0 至 255 码值。两帧是不同机位，未当作前后改善。旧图不足以判定六台照明效果。
- [规约](spec/design/mas-lighting.md) 给出 content 只读接口 lighting_overhead.measure(built, [support])。工具不猜目标、不排序、不写源。共享入口未接，真实 E 如何改选、是否主动补证及 content 消费结果均待集成验证。

### 专项验证

- 本树 wb，主目录 .venv/Scripts/python.exe。首次专项 76 通过、1 失败，旧 test_real_single_leaf_rebuild_and_wir_reopen 触发几何或法线差异拒收，保留 pytest-first.txt。未放宽保护。单独复跑通过，见 pytest-rebuild.txt。未定位首次差异的原因。
- 加入重交拒因的局部复验后，python -m pytest -q tests/test_mas_lighting_overhead.py tests/test_mas_lighting_trials.py tests/test_mas_lighting_relations.py tests/test_mas_lighting_recheck.py --tb=short，78 通过，见 pytest.txt。覆盖跨室及超额、只读窗归属、停止、错误重交、无发光与侧偏、遮挡、错槽与资产漂移。七个改动 Python 文件 ruff check 通过。无真实模型、整题或全量。

## r012 · 2026-12-26 18:22 +08:00 · 改色实建差异专项

- 固定基线 acee7fe，只查 r011 首跑的单叶实建差异。预先固定原稿 A、独立未改对照 B、同一原稿的两份独立单叶浅色试稿 C 和 D。各执行一次，失败保留。核对实物和隔离 WIR，不改验收，不触发重试。

### 原失败证据边界

- r011/lighting/pytest-first.txt 只有 test_real_single_leaf_rebuild_and_wir_reopen 在 mat.rebuild 内的逐叶哈希拒收，早于 WIR 写入，未进入曝光或像素判定。BlenderBuilder._invoke 的临时目录随调用释放，首跑两稿未保存。不能从之后的通过反推先前差异是顺序误报，也不能断言曾有真实形变。

### 固定四次实建

- 本树 `.lab/mas_design/r012/lighting/` 的 A、B、C、D 各保存 job.json、prototypes.json、input.json、绑定网格原始浮点、Mesh-1 规范字节和独立 WIR。沿用原测试 recipe 与 Blender 4.5.18 LTS，目标 level1/room1/reading1/top1 从 oak 改 light_oak。无模型、渲染、曝光调整、共享入口改动或全量回归。A 完成后记录脚本索引了原配方中可缺省的 overrides，已按空覆盖处理，从已存 A 原始网格和 WIR 恢复后继续 B、C、D，没有重建 A。
- builds.json 和 exact.json 包含六种成对比较。A/B 输入摘要 99fe6646，C/D 为 e14b4036，仅目标叶颜色字段不同。4 份 Blender 输出摘要均为 ebe6bddd，32 个原型的顶点与面序、实例索引和射线结果一致。每份 126 叶、12264 顶点、5608 三角形。未改两稿绑定摘要同为 62809c5d，改色两稿同为 b5361471。
- 改色后材质重新分批，25 叶的全局偏移变化。目标台面 96 顶点、44 个三角，索引区间由 [11676,132] 变为 [14844,132]（起点、数量）。顶点序、相对三角索引、绕序、逐角位置与法线全部相同，最大位置差 0 米，法线差 0。四稿逐叶几何摘要一致，台面摘要 8732bb35。每稿写入、重开后网格与规范字节、绑定、槽、覆盖一致。原稿两份 WIR 内容摘要 8bbd790d，改色两份 afc5077b。未复现旧拒收。

### 拒收定位与隔离

- 保持严格摘要门槛，仅在拒收时记录 LightingMismatch-1。实建和局部复验共用检查，最小接线为保留原事件中的 geometryMismatch 字段，见 [规约](spec/design/mas-lighting.md)。集成应隔离报错的试稿及其衍生证据，保留原稿，未证实整批改色有系统性偏差。禁止把重新排序、放宽容差或循环重建作为采纳办法。
- negative.json 是用已存 C 的内存副本注入的顺序、翻面、法线和坐标四种反例，均拒收。全局材质分批变化仍通过。新增专项也覆盖缺叶、角点数量、循环换起点和只拒收一次。pytest.txt 为 45 项非实建用例。pytest-replay.txt 为两份光材测试文件共 65 项，通过输入规范字节严格匹配已捕获 A/C 的 Blender 输出进行回放，未再次启动 Blender。两组有重叠。四个变动 Python 文件 ruff check 通过。

## r013 · r008/new 空方案与约束证据

- 起点 5513e3c，只读 2dbad0c 及已公布的 r008/new 原话、实物、回执和原帧。核对操作权限与选项来源，区分使用面测量与实物辨认。仅做本树专项。

### 真实首跑

- WIR-C2 d5889c3d、裸网格 6cf2d509、绑定资产 739a9cab。用户指定物件、外观、位置与交还过程，未指定柜台组的材质、明暗或灯光。C 请求 f5ef707 的基础色为 walnut，E 请求 d22ca04 在接件柜台房间选择 walnut 和 reception。2dbad0c 的 interiors.py 第 1177、1247–1261、1303–1309 行将房间颜色用于 top1 和 backrest1。构件配方另给 leg1、leg2 固定 walnut，panel1 为 steel，binding1 和 base1 为 brass，seat1 为 ink，folio1 为 paper，stem1 为 bronze，shade1 为 opal。不能把配方默认值逐项归为代理主动选色。
- 事件 28 选择 level1/room2/reception1/top1。35 的观察见台灯和浅色薄板，未核实该叶上有指定台钟。49 转交同一承载叶及父组，50 未保留内容试案，51 跳过布局。architecture.py 第 1719–1728 行把 content_audit.handoff 转为 supportQuestion，保护整个父组，design_review.floor 将其传给 before_floor。调查 cd25141 的 locked 正是此组。没有误封依据，不能绕过保护试改。
- 62–66 的调查和计划请求为 cd25141、694aa44。三组 40 叶中 15 个达到样本下限。柜台 11 叶均被父组锁定，10 叶可见，binding1 为 0 px。seat1 和 folio1 另受无同材深浅选项限制。相邻组可选的四叶为 altar1/case1、altar1/displayCounter1、fittings/frieze1、fittings/skirting1。fittings/partition1 为 cream，无同材深浅选项。
- 旧原帧 420×252，建筑局部 ENU 米，眼点 [-2.2,-4.6,1.5] 指向 [-3.77,-2.14,1]，水平 70°，EV 1.5。top1 中位显示亮度 21.97，暗部 1984/2337 px，紧邻背景差 -43.27，folio1 中位 84.45。图中台面偏暗，不能据此推断台钟已放置、表盘或指针因暗而不可辨。旧 E 交 plans=[]，误把保护视为用户指定，66 按策略数量错误退回。未试换、未转交光材请求。

### 离线核验与增量

- 本树 `.lab/mas_design/r013/lighting/replay.json` 核对 WIR 内容、原稿配方绑定、原资产、PNG 与解码 RGB8 摘要。回放复用旧 PNG 和两条真实首答，Scheduler 调用 before_floor，重新投影后实际 15 叶读数、choices、coverage 和关系与原记录相同。与 2dbad0c 的 469 叶材质选项及 40 叶授权清单对照一致。无改色规则变化。
- 增加限制来源与经核验的空方案结果。真实回执离线重放得到 selected=base、outcome=no_trial、组内可写 0、组外可写 4、objectPresence=unverified。未自动生成转交。另用模拟回执请求 content 查验承载物，结果仅为 requested。两例都未实建、未新渲染、未转移验收。共享入口如何消费请求见 [规约](spec/design/mas-lighting.md)。
- 四份 test_mas_lighting 专项共 100 通过，见 pytest.txt。实建依赖按输入摘要匹配 r012 已保存的 A/C 原型回放，无新 Blender 进程。覆盖全组锁、用户词项、无同材选项、仍有合法邻件时放弃、过期来源、伪造授权、错误转交及混合改写。三个变动 Python 文件 ruff check 通过。未调用真实模型或全量。新提示是否促使真实 E 主动澄清、接收方是否核实，均待集成。

## r014 · 已有工作面实建对照

- 从 c0eccf0 独立增量。核对本线历史 WIR、E 获准的实际操作和工作面读数。固定机位与曝光，不解锁 r008/new，不查新题或集成工作树，不调用模型。

### 原授权与离线实建

- 只读 r006/new 的 WIR 824f5484，资产 aad2a479。旧 E 的调查 c32c2d4 和计划输入 d048e1a 确认 locked 为空，level1/room1/reception1 的 top1 允许 light_walnut、dark_walnut，shade1 允许 work_light。原话未指定材质或灯光。r008/new 属于另一资产，保护不变。
- 本树 .lab/mas_design/r014/lighting/input.json、measured.json、events.json。重建不带任何既有首层验收的原始输入。沿用真实旧调查，模拟 E 以台面为目标、纸页为参照，分别试台面反射变化和台上灯罩发光材质变化。新两案和选择均为模拟决策，未调用用户模型。原稿与两试稿以真实 Blender 4.5.18 LTS、Cycles CPU、AgX、12 样本、4 反弹、EV 1.5、420×252 完成测量。局部 ENU 米，眼点 [-3.2,-2.6,1.5]，指向 [-5.08,-1.62,0.98]，水平视角 70°。三图为 base.png、trial1.png、trial2.png。
- 原稿、试稿一、试稿二依次对应下表。显示亮度 0 至 255，暗部 ≤24，亮部 ≥231。局部高程 1.20 m 的水平台面去边后为 3941 px，整个台板含边沿为 7589 px，全图 105840 px。

| 实测量 | 原稿 | top1 浅胡桃木 | shade1 发光材质 |
| --- | ---: | ---: | ---: |
| 水平台面中位值 | 20.76 | 35.12 | 47.18 |
| 水平台面暗部 px | 3123 | 0 | 0 |
| 整片台板中位值 | 20.18 | 38.33 | 40.96 |
| 整片台板暗部 px | 5750 | 0 | 2305 |
| 纸页中位值 | 78.40 | 79.96 | 109.23 |
| 灯座中位值 | 51.99 | 52.13 | 86.75 |
| 立板中位值 | 62.90 | 63.04 | 63.29 |
| 灯罩中位值 | 106.64 | 106.97 | 224.42 |
| 全图相对原稿绝对变化大于 5 的 px | 0 | 8582 | 31241 |

- 第一案整叶暗部更少，但灯座与整片台板的中位差从 31.81 缩至 13.80，纸页差缩至 41.63。第二案改变范围更广，灯罩偏亮，整片台板仍有暗部。但水平上表面 3832 px 的亮度变化超过 5，灯座差 45.79，纸页差 68.27，保留原胡桃木。模拟选择第二案继续复核，见 decision.json、pending.json。两案均未产生亮部像素。work_light 采用线性 RGB [1,0.887923,0.701102] 发光，旧诊断器强度 1，同时粗糙度由 0.16 变为 0.68、金属度由 0.08 变为 0。不能将全部变化归因于发光。

### 持久化、回放与边界

- WIR/base、WIR/trial1、WIR/trial2 为本树隔离工程。两案各自只写一个 overrides，343 叶几何法线一致。三稿用 Project 写入并重开，核对配方、槽、材质、实例变换与 SceneCheck。试稿一 WIR ae718dd8、资产 46571da7，试稿二 WIR be78244d、资产 d39f7013。未取得新的逐室及 F 结论，试稿二仅 pending_floor_review。在隔离的原稿工程中另行提出试稿二并撤回，重开仍为 824f5484、aad2a479，无试稿引用，见 reopen.json。原稿历史验收缺口未消除。
- 首次实建后人工复核三图，发现整片台板混入侧面。upper.json 为独立投影读数。将水平面分项纳入 E 原 compare 后，使用同一批实建帧和重开网格回放最终代码，见 compare-replay.json、verified.json。核对 PNG 与 RGB8 摘要、三稿逐叶重投影、水平面掩码及读数，返回相同待验资产。没有新渲染或真实 E 的自主采纳。专项新增遮挡、仅侧面增亮、斜面缺项、小样本和邻件变化互抵反例。pytest-relations.txt 为 20 项，含在四文件 pytest.txt 的 103 项通过中。后者的实建依赖按输入字节复用 r012 固定原型。四个改动 Python 文件 ruff check 通过。

### r014 里程碑交接 · 2026-12-26 19:22 +08:00

- 功能与规约 SHA e44f3671e4a86d300af7820582082421e523009c，独立父提交及回退点 c0eccf01da0700774be997f213cbc6c3061fd18a。仅需取功能提交，随后为本条登记。保留 r009 已锁版本。
- 生产入口 lighting_recheck.before_floor → lighting_trials.review → E.propose 的 plan、compare。最小接线沿用原调用和授权，完整传递 trials 的 neighbors 与 relations.@upper，保留原首层复核、F 和撤回路径。没有新增服务或必填参数。
- 已验两案同曝光真实实建、三稿 WIR 重开与原稿撤回、103 项专项和最终回执回放。未验真实新 E 选案、逐室和 F、平台显示与整轮合并。若试合有回归，退本次增量，不能放宽重建或迁移旧验收。分支交审后保持稳定。
