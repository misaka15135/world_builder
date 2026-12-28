# World Builder 验收记录

C2.120 的[工作室测试报告](spec/studio/verification.md)和[20 个验收场景](spec/studio/trace.md)区分自动检查与现场签收，异机与在线生成仍待现场核对。

C2.108 的[工程验证报告](spec/process/verification.md)、[创作者验收及签署表](spec/process/acceptance.md)和[测试编号对照](spec/process/evidence/tests.json)独立维护。工程测试通过，现场业务接收待签。

## 历史 C2 记录

以下环境、模型、实测和判定仅适用于其原始版本。

实验日期为 2026 年 12 月 19 日。测试使用 Windows 11 x64、Python 3.13.9、SQLite、pywebview 6.2.1、pythonnet 3.2.1、Node.js 24.18、Blender 4.5.18 LTS。Python 和 pythonnet 补丁版本与课程参考机略有差异。

## 结果

| 用例 | 实际验证与证据 | 结论 |
|---|---|---|
| T01 连接 | 合成无效凭据返回 HTTP 401。DeepSeek 官方 `deepseek-flash` 两次真实请求回传测量动作编号及随机边长 3532 mm，见[回执](examples/evidence/probe.json)。临时测试凭据已移除。 | 通过 |
| T02 正式项目 | 脱离模型和 Blender 重开 [WIR-C2](examples/lab/scene.wir.json)，按文件长度、资源摘要和场景摘要校验。替换灯具网格字节后，报出资产与受影响对象。 | 通过 |
| T03 选择 | 原生 WebView2 及打包后窗口选中同名第二盏灯，属性为 `lamp_02`。独立快照渲染、中心射线命中、过期事件和错误索引测试通过。见[工作台](examples/evidence/desktop.png)。 | 通过 |
| T04 提交 | 放弃、基准改变、模拟空间耗尽、替换失败、替换成功后丢失响应及重复确认均有自动化测试。 | 通过 |
| T05 检索 | 关闭授权时无公开请求。另一次真实联网试验从公开页面取回三个特征，见[引用定位](examples/evidence/web.json)。交付示例使用本地授权的设计说明，随库提供。 | 已验证限定索引 |
| T06 学习 | 独立注入错误试做半径 0.31 m，目标 0.30 m。真实 E、Blender 和 F 复验后登记，见[样件回执](examples/evidence/injected-sample.json)。非法工具在启动进程前被拒绝。 | 通过 |
| T07 整场 | [真实创作](examples/evidence/create.json)包含 A–F、研究室、照明、陈设、单灯及隔离试做。另一次[故障注入](examples/evidence/injected-clearance.json)从下垂 2.70 m 开始，最低点 2.30 m。收到 0.20 m 侵入诊断后，E 改为下垂 2.50 m，复测最低点 2.50 m，达到下限。取消、消息重放、旧布局与配额争用采用离线测试。 | 通过 |
| T08 单对象 | [真实修改](examples/evidence/edit.json)只改变 `lamp_01`。三灯外径从 0.68、0.68、0.68 m 变为 0.88、0.68、0.68 m。原共享网格仍由第二、三盏引用，三灯最低点均为 3.20 m。 | 通过 |
| T09 资产 | 独立提取、命名、按编号检索、共用几何、非法参数后原内容不变。WebView 前端与测试宿主验证预览和登记。 | 通过 |
| T10 文件 | 存在候选时 GLB 与正式第一版逐字节相同。第二版通过[独立读回](examples/evidence/export.json)、Khronos glTF Validator 2.0.0-dev.3.10 和 [Blender 导入](examples/evidence/blender-import.json)。验证器无错误、警告或提示。损坏索引与未确认覆盖均拒绝。 | 文件通过 |
| T10 平台 | 独立 Unity 6000.3.24f1 工程声明 URP 17.3.0、glTFast 6.20.0。两次启动均在许可检查阶段退出，返回 198。未执行导入、材质检查、保存或重开。 | **未验收** |

## 调用与性能

交付场景的成功生成使用 12 次请求、10,247 tokens。单灯修改使用 5 次、4,128 tokens。两项分属不同请求。此前测试还包括格式错误、重复字段、净高误判、检索、连接及故障注入。持久化实验回执合计 101 次、72,873 tokens，另有单独探测未纳入，不作为账单金额。敏感数据不包含在交付回执中。

独立预览负载的[测量原始数据](examples/evidence/benchmark.json)来自 Chrome、ANGLE、RTX 4070 Laptop GPU，固定 1920 × 1080，1 个共享环形网格，100 个可选实例，共 200,000 个三角面。连续漫游 30.015 s，绘制 1,801 帧，平均 60.0 FPS。预热后切换 50 个不同编号，从注入拾取事件至两次动画帧回调后核实高亮和编号，第 48 个耗时 33.7 ms。该试验使用独立属性输出。

[完整工作台测试](examples/evidence/workbench.json)使用 Chrome 宿主、实际控制器与临时 WIR 项目。1920 × 1080 绘制缓冲、4 个网格、100 个可选对象加地面，共 200,580 个三角面。预热后注入 50 次不同的对象树点击，第 48 个属性可读时间为 6.5 ms，高亮重绘并核实 GPU 完成的时间为 34.0 ms。原生隐藏窗口的计时试验超时，因此这组数字只代表 Chrome 宿主，不含物理显示器呈现延迟。

## 复测

在根目录运行。Python 可使用 3.13 x64，前端自动化依赖已安装的 Chrome。离线测试使用临时项目，不发送模型请求。

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements-dev.txt
npm.cmd ci
npm.cmd run build
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/ruff.exe check wb tests tools launcher.py
.venv/Scripts/python.exe spec/design/fixtures/check_preview.py
.venv/Scripts/python.exe -X utf8 -m tools.window_check
.venv/Scripts/python.exe -X utf8 -m tools.ui_check
.venv/Scripts/python.exe -X utf8 -m tools.preview_check --benchmark
.venv/Scripts/python.exe -X utf8 -m tools.workbench_bench
node tools/validate.cjs examples/export/lab-r2.glb
./tools/package.ps1
```

当前离线回归 27 项通过。工作台自动化使用真实界面与 Python 控制器，编辑阶段注入合成模型，完成正式与候选切换和接受。原生窗口检查独立运行。打包脚本生成目录并用隐藏窗口验证。已有同名目录时，新构建添加时间后缀。

以下命令仅用于显式联网联调。先在工作台保存 Windows 凭据，保证 Blender 可用。每次运行创建新目录，模型服务按实际用量计费。脚本只对合成试验项目自动确认。第一条可去掉 `--web` 改用本地测试资料。第二条有意让首轮试做偏离目标，用来验证诊断和纠错。

```powershell
.venv/Scripts/python.exe -X utf8 -m tools.live (Join-Path .lab ([guid]::NewGuid().ToString("N"))) --web
.venv/Scripts/python.exe -X utf8 -m tools.correction (Join-Path .lab ([guid]::NewGuid().ToString("N")))
```

以下命令分别启动 Blender 读回和独立 Unity 验收。后者需要有效的 Unity Editor 许可和包源，创建独立临时工程，先导入并保存，再另启进程重开。标尺使用独立 WIR-C2 生成，包含 1 m 立方体、非对称三轴构件及带旋转的父节点。编辑器路径可通过 `-Editor` 传入。Unity 验收脚本仍待在授权环境中实测。

```powershell
& 'D:/WB-Lab/tools/blender-4.5.18-windows-x64/blender.exe' --background --factory-startup --disable-autoexec --python-exit-code 1 --python tools/read_glb.py -- examples/export/lab-r2.glb
./tools/unity.ps1
```

## C2.1 参数化回归

2026-12-19，新增 T07-H、T07-T、T07-X 和 T08-M。46 项离线测试通过。正式在线测次使用 DeepSeek 官方 deepseek-flash，单场 9 次角色调用。室内展开 544,972 个三角面，运河城展开 992,344 个三角面。两者均通过候选检查、接受、离线重开、导出读回、glTF Validator 及 Blender 4.5 导入渲染。Unity 未验证。

调试时分别拦截了 B 的多余字段、424 米岸线上一张越界长椅和 F 对桥下高度的错误判读。修复后整场复测通过。见[输入、用量和回执](examples/parametric/README.md)。

Playwright 配合合成回执检查两类文本、确认、候选预览、选取和放弃。Windows 便携包 WebView2 实测打开研究室、阅览厅、运河城三个项目并选取 lamp_02、seat_0001、house_0001。真实联网测试通过 Python 生产创作流程执行，未在便携包内重复计费。

## C2.2 自主建模回归

2026-12-19，T07-C1 与 T07-C2 使用 DeepSeek 官方 deepseek-flash。按[真实测试记录](examples/composed/README.md)分别核对实例、方位、关键工具和空间证据。两个项目均通过离线重开、GLB 读回、独立校验与 Blender 4.5 导入渲染。Unity 未验证。

101 项离线测试通过，涵盖 40 种工具、矩形框开口、全量统计、视线避让、非法指令、越权和失败保存。陶艺工坊使用合成回复。Playwright 验证工作台三种生成流程和离线 3D 预览切换。便携包内 WebView2 打开五个项目并选取对象。在线调用使用生产 CreationFlow，桌面包测试未再次请求模型。最后一项正面避让修正采用本地复算。

## C2.3 建筑分层回归

2026-12-19，T07-B1、T08-B2、T08-B3 使用真实 DeepSeek 与 Blender 4.5.18 LTS，分别生成建筑群外观、主堡四层内部、只修改主堡第三层。独立对比三个正式修订后，其他六栋以及主堡外部相同，最后一轮仅第三层网格变化。三份 GLB 独立校验均为零错误、零警告。Unity 未测。详见[回执与三套项目](examples/architecture/README.md)。

116 项测试通过。T08-B4 使用合成角色建议与实际 Blender，检查两个实例共用原型时局部写入的隔离。T07-B5 包含布置、遮挡、非法与重复工具检查。首轮便携包测试把同名目标当作新项目就绪信号，改为等待项目名和目标编号同时匹配。最终 Windows 便携包 WebView2 验证七个示例的选择及主堡二层切换。

## C2.4　递归设计、地形与候选续改

- 全量离线回归 123 项通过。新增用例覆盖递归作用域、子设计装配、改动回退、过期编号、共享实例隔离、两轴水道和高架桥组合。
- Playwright 实际加载工作台，验证候选文字提交、一步撤回、画布升降、环视、退出及房间定位。Windows 便携版通过 WebView2 八个项目和楼层切换检查。
- [丘陵大学城](examples/landscape/README.md)通过 DeepSeek 和 Blender 实测。两次正式修订只改变图书馆实例。保留 WIR、派生 GLB、原始调用及预览。平台导入未测。
- 四份 Markdown 规约同步发布 HTML 与 PDF，打印检查无横向溢出。

## C2.5　构件级修改和自由视角

- [实测项目与回执](examples/components/README.md)保存正式 WIR-C2、GLB、截图与两组 DeepSeek Flash 记录。单位为米，源坐标 X 东、Y 北、Z 上。原句回归使用丘陵大学城的相同房间路径。图书馆有 2,091 个节点，二楼藏书室 12 组书架。外壳、屋顶和一层网格相同。Blender 4.5.18 LTS 复测，GLB 回读通过。
- 关联修改首次实测中，主责任 E 无法看到另一项拟议变化，判定方案遗漏。补充完整联动计划后，规划、两次独立审核和最终复核均成功。124 个变化单元全部属于两组书架。联动只生成候选。
- 自动回归 127 项通过。新增离线用例覆盖错误索引、旧编号恢复、房间越界、责任 E 拒绝、批准、分区材质及原型组变换。更新联动上下文后另跑构件专项 3 项通过。
- 浏览器界面脚本 tools.ui_parametric 验证空格、Ctrl、E、Q 的画面移动、退出、房间自动绑定、树中选取踏步与书架、聚焦和跳转关联外窗。未开展本版本的 Unity 编辑器导入测试。
- Windows 11 x64 的 C2.5 便携包使用 WebView2 原生窗口运行 --smoke，10 项检查通过，包括打开构件编辑示例。

## C2.6　2026 年 12 月 20 日

### 旧项目诊断

只读统计 10 个项目的 38 份旧运行记录。6 个项目正式修订为 0，4 个为 1。8 份记录进入 F，4 份有明确通过回执。调用级别有 10 次动作外层字段错误、2 次截断。旧记录仅保留输入摘要和部分过程信息，不能据此还原所有提示或把未提交等同于进程崩溃。新日志增加阶段、拒绝原因和最终状态。私人项目、原日志和修改副本未随便携包分发。

### 真实模型与 Blender

- [三份完整样例](examples/recovery/README.md)采用新编写的同类需求，从空场景开始。保存的运行合计 49 次 deepseek-flash 调用，HTTP 均为 200，F 均通过，未选用替代件或带警告候选。测试程序自动确认清单，接受后重开 WIR 并导出，三份 GLB 回读均通过。结果是针对具体输入的证据，无法保证任意提示都成功。
- 书房有 7 批预览、两次上级建议。学校有 7 批预览，窗口遮挡后内退 0.30 米复测。街区有 6 批预览，120 米塔楼减少重复开间，两次调整后通过实体预算。前期调试曾发生构建失败，另一次街区的道路方向错误仍获 F 通过。增加方向检查后重新实测，贯通道路沿 X 轴。场景远景偏空，白天材质预览对灯带效果表现有限。
- 两个原项目仅在副本上操作。二层藏书室按截图中的要求整理后有 12 组书架，其余锁定层保持一致，重开及 GLB 校验通过。单栋静态建筑升级为三层图书馆的候选有 47 个窗洞和两段楼梯，只改目标实例，未提交该候选。

### 故障模拟与界面

- 构建故障时保留已完成的物件，连续无效回执后允许替代或重试。B、D、跨区 E 分别耗尽重提次数，选择已预检的替代方案后，南北向河道、东西向高架桥通过全场碰撞检查。
- tools.ui_recovery 通过真实浏览器和模拟回执验证预览、E 替代、F 异议、警告与拒绝。tools.ui_parametric 验证三种整场构建、飞行升降、构件层级、房间加灯的关联审核及取消后跳转。
- Windows 11 x64 便携包执行 --smoke，WebView2 启动与 10 项标记均通过。未测试本版 Unity 编辑器导入。

- 完整 pytest 回归 139 项全部通过，用时 154.01 秒。Ruff 检查与格式、Prettier 检查和 git diff --check 通过。

## C2.7　2026 年 12 月 20 日

- [真实场景及逐轮记录](examples/urban/README.md)包含夜景城市、日景小镇、两份 WIR、GLB 与工作台截图。使用真实 deepseek-flash，各 14 次调用均返回 HTTP 200，各 7 批预览。测试脚本自动确认规划并接受，均通过 F 复核及重开。两个场景以 Urban-1 构建外观，不涉及 Blender 内部重建。
- 重用 C2.6 夜城提示，同尺度、同投影比较建筑像素占比。5 栋楼提升到 80 栋，3.65% 提升到 45.65%。三轮损失为 0.08480、0.03350、0.03880，采用第二轮。日景小镇 56 栋楼，采用第三轮。早期测试曾出现漏项、路网退回及 F 拒绝，保存结果不表示稳定成功率。
- pytest 全部 147 项通过。覆盖路网可达性、间距和方位、重复地标组合、像素深度、回退较优轮、重开后画面摘要及发光材质导出。Ruff、Prettier 及 git diff --check 通过。
- tools.ui_urban 从实际菜单打开两个离线示例，检验楼栋统计、示例输入、街道视角的非空画面、自由飞行和重置。Windows x64 C2.7 便携包通过 WebView2 --smoke。glTF Validator 2.0.0-dev.3.10 对两个场景均报告零错误、零警告。未进行本版 Unity 编辑器导入测试。

## 2026-12-20　C2.8 地形城镇与画面迭代

- 全量离线回归 152 项通过。补充端点反序与岸带退让回归后重跑城市和地形两组，共 10 项通过。Ruff 检查、前端构建及 Git 差异空白检查通过。
- DeepSeek 实测两个新项目，19 和 23 次请求均 HTTP 200。每场三轮，每轮一组俯视、斜视和透视 PNG。模型输入哈希与 WIR 复查记录一致。两场 F 均通过，无降级警告。山镇改线后采用第三轮，夜城保留第一轮。两次交付运行的数据不含此前调试和失败试跑。
- 通过实际工作台打开两份 WIR，查看概览、近景和街道，验证进入自由飞行和重置。远景地面采用对数深度缓冲，复查道路条纹消失。两份 GLB 读回通过，Khronos Validator 2.0.0-dev.3.10 均零错误、零警告、零提示。
- 更新四份 Markdown、HTML、PDF，需求、分析、概要、详细分别 31、57、39、33 页。打印检查无溢出。Windows x64 便携版隐藏 WebView2 冒烟与打包 GEOS 限定三角剖分通过。
- [交付项目及六轮看图记录](examples/terrain/README.md) · [适用边界与评分规则](spec/design/13-terrain-quality.md)。不承诺美感分提升或交通工程可行性。

## 2026-12-21　C2.9 依山场景和三层互通

- 156 项离线测试通过。Ruff、前端构建和格式检查通过。Windows x64 便携版通过隐藏 WebView2 启动及 GEOS 三角剖分测试。
- 两次 DeepSeek 交付运行共 74 次 HTTP 200，F 均通过。四轮山城采用第 4 轮，合理性 68 保持不变，美感从 62 到 64。四轮小镇采用第 2 轮，合理性从 66 到 68，美感从 62 到 64。已核对 24 张单图及 18 张对比图的摘要。仍有遮挡、岸带连续性和覆盖率问题。
- 工作台重开两份 WIR，检查概览、近景、街道与重置。两份 GLB 通过 Khronos Validator 2.0.0-dev.3.10，均零错误、零警告、零提示。
- 需求规约、需求分析、概要设计和详细设计同步生成 HTML 和 PDF，分别 32、58、40、34 页，无打印溢出。
- [实测与逐轮图片](examples/highland/README.md) · [设计和能力边界](spec/design/14-highland.md)

## 2026-12-21　C2.11 高密度山城

- 169 项离线测试通过，含 7 项新增覆盖、坡地宅地、匝道、双视角遮挡、指令、选优与缓存回归。Ruff、前端构建和格式检查通过。
- 两批 DeepSeek 试验共四个场景。第一批复现成对偏好压过可见率与单轮评分的问题，增加退步检查后重新生成。第二批正式交付使用同一夜景提示词和方向不同的日景提示词。两批独立生成，不能视为固定种子的消融实验。
- 夜景选第 4 轮，301 栋，覆盖 38.46%，美感从 77 到 82，合理性从 82 到 87。日景选第 3 轮，346 栋，覆盖 36.64%，美感从 80 到 85，合理性从 86 到 88。两份 WIR 均达到三层路网，逐一核对了共 11 条匝道的接入点和坡度。
- 离线对照页经过 1360 和 390 像素宽度下的切换、滑动及键盘检查。四份 Markdown 同步更新 HTML 与 PDF。需求、分析、概要、详细分别 34、60、42、36 页，打印无溢出。
- [交互对照](examples/density/compare.html) · [逐轮实测](examples/density/README.md) · [选优修订前的记录](examples/density/selection/README.md) · [设计与边界](spec/design/16-density.md)。仍有桥头绿带中断、部分视角高架叠压及近邻遮挡。

交付运行使用 deepseek-flash，两场分别 39 和 44 次请求，全部 HTTP 200，F 均通过，无降级警告。另有第一批 74 次调试请求。24 张原图与 18 张对比图逐一匹配 WIR 和请求摘要。工作台重开、街道视角、复位及便携版 WebView2 与 GEOS 冒烟均通过。Khronos Validator 2.0.0-dev.3.10 对两份 GLB 均报告零错误、零警告、零提示。两场各约 160 万个三角面，在本机并行测试时首次重开至完成预览耗时数分钟。
