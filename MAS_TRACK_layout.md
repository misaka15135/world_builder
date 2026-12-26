# 空间布局与方案比较

## r005 · 待合并，应用实测待验

2026-12-26 15:26 +08:00，933b 独立工作树，mas/layout 从 9ca7ec1 建立。已核对 wb 导入路径。目标为 D 自选体验指标、同对构件的原稿与多案实测、矛盾复核和原稿保护。先只读复核 r004/w4，再做专项测试与本地隔离试建。证据目录为本树 .lab/mas_design/r005/layout/。模型、全量回归、合并及真机验证由集成负责。

### 15:34 +08:00 · 开发记录

只读核对 r004/w4/trials.png、events.json 和 layout-geometry-*.json。三份配方各自重建的 858 个构件与旧哈希一致。原决定误把前两排变窄说成变宽。试排引入 LayoutPair-1，试建前绑定目标与测量对象，按候选独立比对原稿，补交保留组合动作。首次隔离验证通过旧专项 54 项和新增专项 10 项。模拟角色选择与 Blender 4.5.18 两桌实建已完成，继续核查无证据、回退和兼容边界。

### 15:39 +08:00 · 证据与限制

接口为 [LayoutTrials-4 / LayoutPair-1](spec/design/mas-layout.md)。沿用 architecture 入口、UseRoutes-1 和既有回退流程，无跨线接线请求。源数据仍为 WIR-C2 与对应资产，以下均为派生诊断，建筑局部右手 ENU，米，水平视角度。

证据位于本工作树 `.lab/mas_design/r005/layout/`，不随代码提交。

- `replay.json` 使用主树 r004/w4 三份存档配方，逐一核对构件哈希，按相同组和 top1 路径重测。1→3、2→4、5→7、6→8 四对南北净距均从 1.60 米变成 A 的 0.90 米和 B 的 0.40 米。1→3 的室内站位间步行距离则从 9.00 米降至 8.30 和 7.80 米，另一叶件的包络可见率从 57.84% 降至 55.39% 和 51.86%。旧自由文本选稿缺实测字段，模拟以增加前两排净距为目标时，B 即使按实测填写也无收益。另以 3→9 为模拟目标时净距从 2.40 米增至 3.10 和 3.60 米，B 可接受增加 1.20 米步行距离的代价。旧 D 当时未预选这些指标，本回放只检验判定逻辑。
- `context.json` 记录用旧请求和试建报告重组的决策上下文长度 12,212 字符。预选目标与原稿 Q 占位为模拟输入，未调用模型。
- `fixture.json` 与 `layout-test-*.png` 来自 tests.test_mas_layout_metrics.session()，使用脚本 D/E/Q、真实构件试排和投影。首次平行排补交为第二案相向操作，三稿分别观察，模拟 D 首次报错数值后改选 A，正式复测和后续保留复核通过。
- `blender.json` 和 `isolated-{base,A,B}.json` 记录三份独立网格、构件路径及哈希。按夹具事件 apply 从同一原稿重建，调用 architecture.realize 与 BlenderBuilder 4.5.18，逐稿以 access.geometry、use_routes.examine、layout_metrics.measure 复测。每稿 11,652 三角形。desk2/top1 → desk1/top1 的站位步行距离依次为 7.10、4.50、6.30 米，局部净距为 6.81、3.14、7.21 米。选 A 缩短步行要接受缩窄的代价，选 B 可改善净距。侧重增加连通时三稿均已连通，测试保留原稿。
- `compat-failure.log` 保留首次扩充专项的失败。旧调用在提前转交时无 model 属性，初版协议检查直接读属性导致 1 项失败。改为可选读取，旧转交和应用模型漏填字段两项定向重测均通过。

本轮仅覆盖同室同种构件、静态网格及包络遮挡。实物辨识、多人操作、整题评分和保存重开均不由本地夹具证明。下一步交集成在合并候选中用原基准和异题检查真实 D 立题、E 返工、Q 原稿与候选观察、选稿矛盾处置、正式复测和 WIR 保留结果，未触发项待验。

### 15:41 +08:00 · 待合并

代码与规约提交 `9514238`，基线 `9ca7ec1`。仅改 layout 授权的 7 个文件。项目解释器使用主目录 .venv，wb 来自 933b 工作树，TEMP 和 TMP 指向本树证据目录。

```powershell
$py = 'D:/TongJi_Bache/RIKA/world_builder/.venv/Scripts/python.exe'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:TEMP = (Resolve-Path .lab/mas_design/r005/layout).Path
$env:TMP = $env:TEMP
& $py -m pytest -q -p no:cacheprovider tests/test_mas_layout_metrics.py tests/test_layout_trials.py tests/test_use_routes.py tests/test_layout_followup.py tests/test_content_trials.py
```

修复后 68 项通过，119.88 秒，见 `suite.log`。包括新增 14 项和既有 54 项，不与早先批次重复累计。对本次五个 Python 文件执行 ruff check、ruff format --check 均通过。git diff --cached --check 通过。未调用用户模型，未跑全量回归，未推送或打包。待审阅与集成复核。
