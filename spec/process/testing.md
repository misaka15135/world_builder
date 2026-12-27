# 测试计划、用例设计与复现

WB-TEST　C2.108　2026-12-27

## 目标与分层

本轮以 C2.107 为对照。完整需求和质量门槛见[需求规约](../requirement_spec.md)。测试分为程序单元、构件协作、完整系统和创作者接收。原测试集保留，新增目录按隔离层次组织。执行结果和缺陷单见[验证报告](verification.md)。

| 层次 | 对象与替身 | 判定方法 |
|---|---|---|
| 静态检查 | Python、JS、路由、依赖、追踪表 | Ruff、ESLint、AST、OpenAPI 和前端路由差异均为零 |
| 单元 | 请求模型、确认守卫、模型客户端、文件端口、前端树和传输 | 通过输入等价类、边界值、状态迁移和假传输核对输出、异常与未改变的状态 |
| 集成 | WIR、资产、技能、布局、调度器、候选和导出 | 真实临时项目与网格，受控模型回复。校验写集、证据、摘要和提交顺序 |
| 系统 | 真实回环 HTTP、Chrome、WebView2、Blender | 检查消息、对象选择、任务恢复、渲染和独立导入。UI 用例按需注入模型或工具替身 |
| 验收 | 创作者的端到端目标和现场软件 | 自动脚本验证部分可观测步骤。授权、实时生成、主观评价和签字按 AT01 至 AT12 完成 |

### 进入与退出

进入条件为可重开的固定示例、明确版本、隔离工作目录、已构建的界面和已登记的契约。禁止使用个人项目或真实付费凭据运行普通回归。真实服务与人工验收单列。所有旧用例须保留，新版完整回归无失败，正式源、预览和 GLB 在回放样本中不变。已知平台警告必须可追查。

## 代表性测试用例

编号用于标识验证意图。具体函数名由[矩阵](trace.md)和测试源文件提供。以下包括自动化断言和现场补测条件，未逐值执行的边界不视为已通过。

| 编号 | 技术与输入 | 预期 | 检查位置 |
|---|---|---|---|
| UT01 | text 为空、全空白、4,000 或 4,001 字符 | 仅 4,000 的有效字符串进入业务检查。缺目标时不能附 component 或 source | tests/unit/test_services.py 与 HTTP 边界 |
| UT02 | 仅试样或同时传试样和文本。样件来源为零、一、二种或空值 | 试样独立，样件只接受一种合法字段集合 | Start、Draft 模型 |
| UT03 | 正确、过期、重复、错误任务号、错误恢复选项 | 合法决定只释放一次等待。无效消息不能唤醒任务 | test_confirmation_is_single_use |
| UT04 | 默认域名、兼容域名、路径、端口、凭据样式主机 | 只对有效域名发起仿真请求。默认和兼容凭据目标不同 | test_hostname_only、test_provider_credential_isolation |
| UT05 | 两次重建对象树、替换构件、未知操作和错误回应 | 选区按编号更新。令牌不进请求路径。错误对用户可读 | tests/frontend/workbench.test.mjs |
| IT01 | 重放同一回执、同号改文、超限委派、过期简报 | 同号同文幂等，越界或不同内容拒绝 | tests/test_c2.py 及专门任务测试 |
| IT02 | 写前基准变化、写入失败、成功但未收到应答 | 拒绝覆盖，或重试返回同一正式提交 | test_atomic、test_ambiguous_success |
| IT03 | 共享库固定后修改索引、复制原件、断开来源 | 不自动换库，原件无写入，项目副本可读 | tests/test_mas_assetlib_mount.py |
| IT04 | 上层修复、入口保护、裁决否决和格式纠正 | 仅改授权范围。否决保留原稿，业务拒绝不当作格式错误重试 | tests/test_storey_studio.py |
| ST01 | 非法来源、缺令牌、重复键、NaN、额外字段、2,000,001 字节 | 403、401、400、400、422、413，正式项目不变 | tests/system/test_http.py |
| ST02 | 并发查询和切换 A、B 项目 | 每条响应属于一个完整项目，不得混合字段 | test_concurrent_switches_expose_whole_snapshots |
| ST03 | 预览生成抛错后查询属性并导出 | 给出 diagnostic，属性保留，正式 GLB 可验证 | test_catalog_preview_and_stale_sources |
| ST04 | 读取相同旧项目，去掉随机 snapshotId，规范化预览并生成 GLB | 正式内容摘要、预览摘要、平台文件摘要逐项相同 | tools.replay_release |
| ST05 | 研究室两种文件导入 Blender，按全局包围盒逐件配对 | 12 个网格，坐标误差 ≤ 0.01 m。GLB 每件有材料，OBJ 不要求材料 | tools.platform_check |
| AT-A | 真实 HTTP 单灯修改、错误确认、接受两次、重开和覆盖冲突 | 仅 lamp_02 改变。只加一个修订。外部改动保留 | tests/acceptance/test_creator.py |
| AT-B | 计划等待中撤销 | 任务取消，不生成正式变化，下一次启动受限 | test_revoke_waiting_job |

## 性能与回归方法

`tools.workbench_bench` 在研究室基础上构造 4 个网格、101 个实例，共 200,580 个三角形，画布 1920 × 1080。按不同对象编号点击树节点，读取属性和当前选区。预热 5 次，记录 50 次，排序取第 48 个样本。属性上限 500 ms，重绘上限 200 ms。重绘包含两次动画帧等待和 WebGL 同步检查，不能直接解释为纯 GPU 耗时。

`--fly` 启动自由视角，每 0.5 秒交替横移。统计 30 秒内发生索引绘制的动画帧，最后等待 GPU 完成。平均值门槛为 24 FPS。该测量代表当前浏览器负载，不等于显示器实际呈现帧率或大城市最坏值。

## 复现命令

在安装完[开发依赖](delivery.md)后，从仓库根目录执行。每轮质量检查产生独立临时目录和 JUnit XML。若设备资源有限，使用 -Workers 1 进行顺序执行。

```powershell
& ./tools/quality.ps1 -Quick
& ./tools/quality.ps1 -Workers 8 -UI -Blender -Docs
```

覆盖率只统计新应用层、HTTP 和 OBJ。使用独立路径避免默认临时目录冲突。

```powershell
$work = ".lab/coverage-" + [guid]::NewGuid()
New-Item -ItemType Directory -Path $work
$env:COVERAGE_FILE = "$work/.coverage"
.venv/Scripts/python -X utf8 -m pytest -q tests/unit tests/system tests/acceptance --basetemp=$work/tmp --cov=wb.application --cov=wb.http --cov=wb.obj --cov-report=term-missing
```

回放时给每个项目唯一的 ASCII 标签，输出目录须为新的空目录。先在基线运行相同回放程序，下一轮追加 `--compare 对照目录/replay.json`。比较列表和标签必须完全相同。历史大场景不随便携包分发，可用内置场景复现子集。

```powershell
$batch = ".lab/replay-" + [guid]::NewGuid()
.venv/Scripts/python -X utf8 -m tools.replay_release --output $batch lab=examples/lab hall=examples/parametric/Aster/WIR
node tools/validate.cjs "$batch/lab.glb" "$batch/hall.glb"
```

对内置的全部 17 份示例，可在工程包根目录运行下列命令。将 examples 换为便携包的 _internal/examples 目录即可检查实际交付的资源。

```powershell
.venv/Scripts/python -X utf8 -m tools.replay_release --examples examples --compare spec/process/evidence/bundled.json
```

若遇到失败，保留测试名、基准、实际值、日志及重现命令。先复现，再修复并重跑直接用例和全量集合。外部服务测试记录型号、时间、输入授权、用量、视觉条件和未达项，不记录凭据。
