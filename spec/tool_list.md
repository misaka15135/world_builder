# World Builder 课程版构建与测试工具清单

## C2.108 集成版实测环境

2026-12-27，Windows 11 x64。读取[版本记录](process/evidence/environment.json)和[交付步骤](process/delivery.md)复现实验。历史工具清单包含建议环境和早期结果，与本次实测分开使用。

| 环节 | 本机实测 | 复核入口 |
|---|---|---|
| 应用 | CPython 3.13.9、SQLite 3.51.0、FastAPI 0.168.5、Uvicorn 0.58.0、Pydantic 2.14.4 | HTTP v1 · [契约](openapi.json) · tools.api_contract |
| 工作台 | Node 24.18、npm 11.16、esbuild 0.25.11、Three.js 0.180、pywebview 6.2.1、Chrome 159.0.8154.113 | npm.cmd ci、npm.cmd run build、tools.window_check |
| 测试 | pytest 9.2、pytest-xdist 3.9、pytest-cov 7.1、Playwright Python 1.66.1、Ruff 0.17.8、ESLint 9.39 | tools/quality.ps1、[测试设计](process/testing.md) |
| 派生与建模 | Blender 4.5.18 LTS、glTF Validator 2.0.0-dev.3.10 | tools.platform_check 与 tools/validate.cjs。GLB 2.0 为 m、右手 Y 上。OBJ-1 为 m、右手 ENU 的纯几何 |
| 文档与交付 | Markdown 源、PlantUML 与 SVG、Chromium 排版、PyInstaller 6.22.3 | spec/tools/docs、tools/package.ps1、tools/deliver.ps1 |

## 早期课程版和专项环境

本清单沿用项目已有的 Windows 11 x64 实验版本。课程版开发与验收范围见[需求规约](./requirement_spec.md)和[需求分析规约](./requirement_analysis_spec.md)。下列检查可分别验证工具环境。完整演示还需课程版工作台和测试场景。

## 1 开发环境

| 环节 | 版本组合 | 配置与验证 |
|---|---|---|
| 开发机 | Windows 11 x64，PowerShell 5.1 或 7.x，Git for Windows 2.56.1 | 参考设备为 8 核 CPU、16 GB 内存、6 GB 独显和 SSD。记录系统、驱动版本及实际分辨率。 |
| Python 与知识库 | [CPython 3.13.17 x64](https://www.python.org/downloads/release/python-31317/)，自带 SQLite 3.x | 保留 Python 启动器、venv 和 pip。知识库存放在本机可写目录。 |
| 桌面窗口 | WebView2 Evergreen x64、.NET Framework 4.8.1、pywebview 6.2.1、pythonnet 3.2.0 | 记录实际运行时版本。验证窗口可打开、选中对象、显示三维视图并正常退出。 |
| 高细节建模 | [Blender 4.5.18 LTS x64](https://download.blender.org/release/Blender4.5/) | 使用独立进程及其内置 Python。工作台虚拟环境无需安装 bpy。 |
| 目标平台 | Unity Hub、[Unity Editor 6000.3.24f1](https://unity.com/releases/editor/whats-new/6000.3.24f1)、URP 17.3.0、glTFast 6.20.0 | 使用独立 Universal 3D 工程，保存实际包版本和锁文件。 |

## 2 基础检查与旧版回归

在仓库根目录打开 PowerShell。各段命令在同一终端执行。每次建立新的本地实验目录，便于区分输出。

```powershell
$Lab = Join-Path $env:LOCALAPPDATA ("WB-Lab\" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $Lab -ErrorAction Stop | Out-Null
$Lab
py -3.13 -m venv "$Lab\venv"
if ($LASTEXITCODE -ne 0) { throw 'venv failed' }
$Py = Join-Path $Lab 'venv\Scripts\python.exe'
@'
import sqlite3, struct, sys
assert sys.version_info[:3] == (3, 13, 17) and struct.calcsize('P') == 8
print(sys.version, sqlite3.sqlite_version)
'@ | & $Py -
if ($LASTEXITCODE -ne 0) { throw 'Check Python version and architecture' }
```

可选运行[旧版检查程序](./tools/verify_setup.py)。[依赖约束](./tools/requirements-win.txt)仅用于复现归档原型 0.1.0。首次安装需访问软件源，之后的快速回归使用合成响应，无需模型密钥。

```powershell
& $Py -m pip install -c .\spec\tools\requirements-win.txt pytest==8.4.2 jsonschema==4.26.0
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
& $Py -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency check failed' }
& $Py .\spec\tools\verify_setup.py "$Lab\quick"
if ($LASTEXITCODE -ne 0) { throw 'Archive regression failed' }
```

预期快速回归显示 `58 passed`，程序返回 0。旧版样例、窗口自检和导出文件均不计入课程版验收。

## 3 模型、检索与技能

- **模型连接**　在工作台配置一个 DeepSeek 官方连接，根地址为 `https://api.deepseek.com`。使用[开放平台](https://platform.deepseek.com/)的测试密钥及账户可用模型。各角色共用连接。先用不含项目内容的短任务验证结构化回复，再检查一次真实工具调用及回执。记录模型标识和用量，凭据不得进入项目、日志或导出文件。
- **知识检索**　先用本地资料验证关键词命中及出处定位。再以资料库未覆盖的风格测试自动检索。工作台通过内置能力查询公开网页，用户无需另配搜索密钥。核对实际网址、获取时间及引用片段。断网时应指出资料缺口，保留已有项目和本地检索能力。
- **规则试做**　将检索到的特征整理为造型、比例和材质规则，使用受控工具试做样件。分别验证合格和不合格样件，失败记录应能定位原因。网页内容不得直接作为脚本执行。

## 4 Blender 独立验证

按安装位置调整路径。命令在新进程中建立边长 1 m 的立方体，导出二进制 glTF 2.0 文件并检查文件头及长度。

```powershell
$Blender = Join-Path $env:ProgramFiles 'Blender Foundation\Blender 4.5\blender.exe'
& $Blender --version
$env:WB_CUBE = Join-Path $Lab 'cube-1m.glb'
$Code = @'
import bpy, os, struct
from pathlib import Path
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system = 'METRIC'
bpy.ops.mesh.primitive_cube_add(size=1)
path = Path(os.environ['WB_CUBE'])
result = bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB')
assert 'FINISHED' in result
data = path.read_bytes()
assert struct.unpack_from('<4sII', data) == (b'glTF', 2, len(data))
print(path)
'@
& $Blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python-expr $Code
if ($LASTEXITCODE -ne 0) { throw 'Blender export failed' }
```

## 5 Unity 导入与课程验收

1. 在 Unity Package Manager 核对 `com.unity.render-pipelines.universal` 17.3.0，按包名安装 `com.unity.cloud.gltfast` 6.20.0。确认 Console 无编译错误。
2. 将 `cube-1m.glb` 复制到工程的 `Assets/WBTest`，拖入空场景。根缩放保持 1，三轴边长应各约 1 个 Unity 单位。
3. 在课程版工作台用文字生成场景，选中单个对象并用文字修改。对照修改前后对象编号、尺寸和位置，核实非目标对象未改变。接受并保存 WIR，离线重开后导出静态 GLB。
4. WIR 使用右手坐标系，X 向东、Y 向北、Z 向上，长度为米，角度为弧度。选取具有明确正面的非对称对象，按导出记录核对 Unity 中的朝向、尺度、层级和材质。保存场景并重开，记录 WIR 版本、文件校验值、导入器版本、截图及错误信息。

GLB 文件可解析、Unity 可导入和场景可重开分别记录结果。静态模型交付不承诺自动生成碰撞体、脚本或可运行游戏工程。

## 6 图形学项目独立联调

设计基准为 [Preview-1](design/05-preview.md)。独立调试只需要能读取 UTF-8 JSON 的宿主和自行选择的图形环境。工作台的 WebView2 仅服务桌面界面，不限定图形学模块的语言与绘制方式。

用 Python 3.12 或 3.13 的标准库可在仓库根目录运行数值检查。

```powershell
py -3.13 spec/design/fixtures/check_preview.py
```

脚本读取[正式场景样例](design/fixtures/preview-formal.json)与[候选场景样例](design/fixtures/preview-candidate.json)。每份均为 2,316 个实例展开后的三角形，默认相机中心射线首次命中 lamp_01。期望距离分别约为 8.218 m 和 8.122 m。只改变该灯的网格引用，外径从 0.68 m 增至 0.88 m。脚本验证样例数据和射线计算，实际绘制与性能须由图形项目独立测试。

## 7 建模图与规约重建

[图形目录](image/analysis/index.md)提供可编辑源文件。用例、活动、泳道、类、对象、状态、时序及结构图使用 PlantUML，界面线框图使用其 Salt 模块。本次建图采用 OpenJDK 21、PlantUML 1.2025.4，关系图由内置 Smetana 布局。每个 SVG 从同名 puml 导出，不需要远程渲染服务。

以下命令以仓库根目录为工作目录，在 PowerShell 中把环境变量 PLANTUML_JAR 指向本地对应版本的 jar 文件。未安装苹方时须选择可用的等宽度中文字体替换图源中的 PingFang SC，并复查标签及连线。

```powershell
$Sources = Get-ChildItem -File -Path spec/image/analysis/plantuml -Filter '*.puml'
java '-Djava.awt.headless=true' -jar $env:PLANTUML_JAR -charset UTF-8 -failfast2 -nometadata -tsvg -o .. $Sources.FullName
if ($LASTEXITCODE -ne 0) { throw 'PlantUML render failed' }
```

四份规约的内容源为 Markdown。先运行[排版脚本](tools/docs/publish.py)，再用[打印脚本](tools/docs/print.cjs)将相同的本地 HTML 输出为 PDF。排版环境与产品运行环境分开。本次构建使用 Python 3.12、markdown-it-py 4.4.0、Pillow 13.0.0、Node.js 24、playwright-core 1.66.1 和本地 Chrome。macOS 使用华文宋体、楷体与 Times New Roman，其他环境的字体度量可能改变分页。

```powershell
py -3.13 -m venv .venv-docs
.venv-docs/Scripts/python.exe -m pip install markdown-it-py==4.4.0 Pillow==13.0.0
npm install --prefix .venv-docs --no-save playwright-core@1.66.1
$env:NODE_PATH = (Resolve-Path .venv-docs/node_modules).Path
$env:CHROME = Join-Path $env:ProgramFiles 'Google/Chrome/Application/chrome.exe'
.venv-docs/Scripts/python.exe spec/tools/docs/publish.py
node spec/tools/docs/print.cjs
```

上述命令会更新同名 HTML 和 PDF。两个脚本均可追加 req、analysis、outline 或 detailed，仅构建指定文档。用 `<!-- page -->` 分隔打印页组，图片上方的 `<!-- fig:120 -->` 指定最大图高为 120 mm。跨平台重建后应检查修订表、标题、图题、分页和图中文字。

## 8　C2.1 参数化回归

使用项目开发环境，从仓库根目录运行。第一次运行先安装 requirements-dev.txt 和 npm 依赖。两个界面测试分别使用模拟结构化回执和正式 WIR，均无需在线模型。

```powershell
npm.cmd run build
.venv/Scripts/python -m pytest -q
.venv/Scripts/python -m tools.ui_parametric
.venv/Scripts/python -m tools.window_check
```

以下第一条命令调用 DeepSeek 官方服务并产生费用。需先在工作台配置凭据，指定未使用的输出目录。用例先检测连接，再使用内置测试描述自动核对确认值、接受、重开和导出。不会改动个人工作项目。其余命令在本地完成。

```powershell
.venv/Scripts/python -m tools.live_parametric build/mas-check
node tools/validate.cjs build/mas-check/Aster/Aster.glb build/mas-check/Porto/Porto.glb
node tools/showcase/viewer.cjs build/mas-check
```

输入及能力范围见[参数化场景设计](design/06-parametric.md)，结果见[实测记录](../examples/parametric/README.md)。

## 9　C2.2 自主建模回归

在项目根目录使用 PowerShell。live_composition 读取已配置的 Windows 凭据，调用 DeepSeek 并产生费用，要求新输出目录。可追加 --only inside 或 --only outside。使用临时项目自动确认计划、接受、重开并导出。

```powershell
.venv/Scripts/python -m pytest -q
.venv/Scripts/python -m tools.ui_parametric
.venv/Scripts/python -m tools.live_composition .lab/live-new
node tools/validate.cjs .lab/live-new/inside/inside.glb .lab/live-new/outside/outside.glb
node tools/showcase/viewer.cjs examples/composed
./tools/package.ps1
```

[设计](design/07-composition.md) · [实际用量与输出](../examples/composed/README.md)

## 10　C2.3 建筑回归

安装 Blender 4.5，完成凭据配置。以下第一条命令会向 DeepSeek 发送真实请求并计费。使用空目录启动，若运行中断，重新指定该目录会从已接受修订继续。第二条只读已交付样例并生成 comparison.json，不发起模型请求。

```powershell
.venv/Scripts/python -m tools.live_architecture .lab/new-fort --blender 'D:/WB-Lab/tools/blender-4.5.18-windows-x64/blender.exe'
.venv/Scripts/python -m tools.check_architecture
node tools/validate.cjs examples/architecture/castle-1.glb examples/architecture/castle-2.glb examples/architecture/castle-3.glb
.venv/Scripts/python -m pytest -q
./tools/package.ps1
```

受控脚本与工作台同包，Blender 需另行安装。参见[建筑回归](../examples/architecture/README.md)。

## C2.4　递归 E 与地形验收

使用项目开发环境，在根目录运行。在线测试读取已配置的 DeepSeek 凭据，向服务发送测试提示和相关设计数据，另需 Blender 4.5。首次使用新的输出目录。第二条命令在该测试项目上进行单室修改。

```powershell
.venv/Scripts/python -X utf8 -m tools.live_landscape .lab/landscape-test
.venv/Scripts/python -X utf8 -m tools.live_landscape .lab/landscape-test --edit
.venv/Scripts/python -X utf8 -m pytest tests/test_nested.py -q
.venv/Scripts/python -X utf8 -m tools.ui_parametric
```

[设计边界](design/09-recursion.md)及[实测样例](../examples/landscape/README.md)。

## C2.5 构件级建模与审核

| 入口 | 工作产品和能力限制 |
|---|---|
| wb.components | Components-1 语义节点和 Mesh-1 索引段。旧网格须能按原配方匹配 |
| wb.component_edit | 建筑局部米制右手 Z 向上。材质、倒角、三轴缩放、位移、分室和陈设细化。同建筑最多四个邻接联动项 |
| wb.object_edit | 原型组平面刚体变换，普通实例分区材质覆盖。共享资源保持不变 |
| tools.live_components | 旧大学城副本上的房间修改，输出 WIR-C2、GLB 和调用记录 |
| tools.live_related | 构件示例副本上的两个责任范围审核，只生成候选和记录 |
| tools.ui_parametric | 实际浏览器界面验证，包括自由升降、踏步、房间、书架与外窗跳转 |

详见[构件设计](design/10-components.md)和[实测记录](../examples/components/README.md)。

## C2.6　恢复、预览和模型实测

| 工具或模块 | 用途和约束 |
|---|---|
| wb.composition.recovery、salvage | 在 Shape-1 局部框内修整阵列，编译替代件。保留原型范围，替换内容需人工确认 |
| wb.composition.fine | Detail-1 的铜灯、阅读灯、软包椅、柱廊和钟楼组件，随原型外廓缩放 |
| wb.furnishing | Placement-1 的房间空位搜索，单位米，右手 Z 向上，支持 7 种新增陈设 |
| wb.progressive | Preview-1 内存增量，按场地或原型更新。构建中无正式修订 |
| tools.ui_recovery | Chromium 实际界面与模拟故障回执，检查局部替代、预览、F 异议和拒绝回滚 |
| tools.live_recovery | 真实 DeepSeek、建筑使用 Blender。输出 WIR-C2、GLB 2.0 和 report.json，校验重开和导出，至少两批预览 |

在仓库根目录使用以下命令。后面三条会使用已配置的模型凭据并产生平台调用费用，自动确认初始方案并接受测试候选，仅允许使用不存在的新目录。三份现有结果可在[实测目录](../examples/recovery/README.md)离线查看。

```powershell
.venv/Scripts/python -m pytest tests/test_recovery.py -q
.venv/Scripts/python -m tools.ui_recovery
.venv/Scripts/python -m tools.ui_parametric
.venv/Scripts/python -X utf8 -m tools.live_recovery room .lab/live-room
.venv/Scripts/python -X utf8 -m tools.live_recovery school .lab/live-school
.venv/Scripts/python -X utf8 -m tools.live_recovery cyber .lab/live-cyber
```

## C2.7　城市实测及渲染验证

Urban-1、Render-1、Preview-1 共用 WIR-C2 米制右手坐标，X 东、Y 北、Z 上。城市工作流包含片区与道路规划、重点楼和背景建筑的外观组合、街道设施、两视角渲染和自动择优。详见[城市专题](design/12-urban.md)。当前仅支持正交路网和静态外观。

```powershell
.venv/Scripts/python -m pytest tests/test_urban.py -q
.venv/Scripts/python -m tools.ui_urban
node tools/validate.cjs examples/urban/夜城/scene.glb examples/urban/小镇/scene.glb
.venv/Scripts/python -X utf8 -m tools.live_recovery cyber .lab/new-city
.venv/Scripts/python -X utf8 -m tools.live_recovery oldtown .lab/new-village
```

前两项使用离线模拟和实际工作台界面。第三项独立验证 GLB。最后两项调用已配置的 DeepSeek，产生调用费用，使用不存在的新目录。脚本自动确认初始规划并接受实测候选，保留各轮俯视图、斜视图、报告、WIR 与 GLB。离线示例位于 [examples/urban](../examples/urban/README.md)。

## C2.8　Relief-1、Render-2 和 Quality-1

- 地形求解依赖 Shapely 2.1 以上的 2.x 版本，使用 GEOS 限定三角剖分、曲线求交、偏移和定向包围矩形。坐标为右手 X 东 Y 北 Z 上，米制，弧度。单谷线、最多一条高架，不提供工程验算。
- 离线运行 `.venv/Scripts/python -m pytest tests/test_relief.py tests/test_urban.py -q` 检查跨层连通性、指定物、图像授权与排序。工作台回归使用 `.venv/Scripts/python -m tools.ui_urban`。
- 联网实测需配置 Windows 凭据。运行 `.venv/Scripts/python -X utf8 -m tools.live_recovery valley .lab/valley-live` 或 `.venv/Scripts/python -X utf8 -m tools.live_recovery ridge .lab/ridge-live`，选择未使用的输出目录。两个专项命令会直接启用 DeepSeek 图片发送并计费，要求至少两轮直接看图。写入 WIR-C2、派生 GLB 2.0、PNG 和 JSON 回执。详见[地形与质量](design/13-terrain-quality.md)。

## C2.9 山地实测

在仓库根目录使用未占用的输出目录。下列联网工具使用已配置的模型，主动启用图片外发，发送需求、场景数据和本轮模型渲染图，可能产生费用。离线复查请打开[已有证据](../examples/highland/README.md)。

```powershell
.venv/Scripts/python -X utf8 -m tools.live_recovery stack .lab/live-stack
.venv/Scripts/python -X utf8 -m tools.live_recovery slope .lab/live-slope
node tools/validate.cjs .lab/live-stack/scene.glb .lab/live-slope/scene.glb
```

交付物为 WIR-C2 及静态 GLB、逐轮图像和报告。WIR 以米、右手 X 东 Y 北 Z 上表达。GLB 校验只覆盖文件规范，地形与比较规则见[设计说明](design/14-highland.md)。

## Interior-1 自主室内实测

在仓库根目录运行。首个参数为含目标建筑的 WIR-C2 目录，第二个参数为未占用的输出目录，第三个参数为目标实例 ID。工具复制场景及引用资产，自动确认只含用途与完整楼层表的修改，使用本机 DeepSeek 凭据产生实际费用，不发送渲染图。源项目保持不变。

```powershell
.venv/Scripts/python -X utf8 -m tools.live_interiors .lab/Tower-16F .lab/interior-run item_mega_tower_0001
.venv/Scripts/python -m pytest -q tests/test_interiors.py
```

输出为 WIR-C2 和 report.json。逐层信息采用局部右手坐标 X 东、Y 北、Z 上，长度为米。能力限制见[室内设计](design/15-interiors.md)。

## C2.11 高密山城

两条生成命令使用未占用目录并启用外发授权，向已配置的在线模型发送需求和渲染图，按服务商规则计费。第三条命令仅在本地检查现有交付样例，核对每组三张图片与调用记录、评分合计、优选轮次和 WIR 布局摘要。

```powershell
.venv/Scripts/python -X utf8 -m tools.live_recovery stack .lab/night211
.venv/Scripts/python -X utf8 -m tools.live_recovery dense .lab/day211
.venv/Scripts/python -X utf8 -m tools.audit_density examples/density/山脊夜都 examples/density/双岸山城
```

District-1 采用 WIR-C2 的米制右手坐标，X 东、Y 北、Z 上。Render-4 固定三个视角，无法代表任意位置的观察效果。见[设计与限制](design/16-density.md)。

## C2.12 静态建筑测量与验证

- `wb.static_building` 负责建筑识别、整栋意图判断、父链测量及八角点偏差复核。适用范围见[设计文档](design/17-static-building.md)。
- `tools.live_static` 在新目录验证指定 WIR-C2 实例。使用已授权的 DeepSeek 与本机 Blender，连接检测和设计调用均可能计费。仅在副本接受候选。度量使用右手坐标，X 东、Y 北、Z 上，米、弧度。

## 城市建筑技能与分区委派（C2.13）

在支持 Architecture-Guide-1 的城市生成中，用户确认后，C 提取检索词并选择已登记的建筑百科主题。只读取允许分享的项目段落。资料不足且已获项目联网授权时，最多读取三页英文百科，只向百科请求索引内的固定条目。未获授权、未命中或读取失败时允许设计推断，不得虚构依据。场景信息面板分层显示规则、禁用项和引用。引用编号必须与本轮证据一致。项目库只缓存已引用、几何和 F 复核通过且没有警告的规则。匹配需求、风格、层级、上级规则和资料版本才复用。

场景技能指导材料和轮廓，分区技能指导用途和空间关系，建筑类型技能指导各区常规建筑及地标。高精度时，各区分别回交高度区间和地块倍率，D 再协调公共路网。各区外观、各区建筑组合及单体地标采用独立任务范围。Q 在启用视觉时核对场景规则，F 获取技能摘要和实测数据。规则只提供设计指导，不能执行脚本。

Envelope-1 以包围盒百分比描述翼楼中心、宽深、高度与屋面。系统对各轴归一化后按地块米制尺寸建模，采用右手 X 东 Y 北 Z 上。支持双坡、四坡、露台、穹顶、尖顶及木构、拱廊、横带等立面细节。每区至多三种组合，每种最多八翼，区内按地块变化使用。适合现代高层时可沿用原有外观工具。城市建筑为静态外观，不含可通行室内。WIR-C2 保存 handbook、envelopes、实际网格及布局摘要，平台文件由适配器派生。

## 组合建筑分区与复查（C2.13）

含 building 原型的组合场景接入 Architecture-Guide-1。确认后，C 根据项目可分享资料及授权检索结果生成场景、分区与各类建筑规则，提取用户指定的共用墙面、屋顶和线脚颜色。未统一指定的材料由各建筑 E 自主设计。高精度下，每个方位分区独立回交布局，D 协调跨区占地、净空与通道。每个建筑原型独立设计，重复实例共享该原型。分支失败时仅重试该分支，局部布局可退回矩阵提案，仍须通过全局校验。WIR-C2 的 handbook 记录分区提案和共用色板，建筑配方 guidanceRef 指向规则内容摘要。坐标为右手 X 东 Y 北 Z 上，落点以米计，布局中心和跨度采用场地百分比。

城市 Envelope-1 支持四面开口的通风塔。启用视觉复查时，Q 可要求指定区 E 重做实际翼楼组合，其他区与地标保持独立。背景建筑按地块数分配合计约 220 万三角面的细节预算，单栋超出份额时减少立面重复构件，仍保留主要体量与屋面。整场展开超过 300 万三角面时拒绝交付。静态外观不模拟气流。仅几何校验和 F 复核通过且没有警告的引用规则可进入项目缓存。

## C2.12 单栋外观继承 Retained-1

wb.inherited.carve 以米测量并切出主楼内接空间。join 合并内装和原外观，carry 在后续编辑时保留外层。仅适用无贴图的实心主楼，按楼层查看，不保证内外通行。

## C2.13 家具表面追加物品 Surface-1

wb.tabletop.place 在建筑局部米制坐标中搜索家具表面净空并构造 book、lamp 或 tray。verify 在变换后复核承托边界与贴合，不模拟重力。

## C2.13 组与街区的分级修改 GroupEdit-1

wb.group_edit 负责直属成员授权、按类别委派、外观配方复用和候选回执。wb.urban.observer 按实例分区饰面渲染，避免共享网格缓存掩盖局部换色。Mesh-1 保存实际几何，平台模型由 WIR-C2 派生。

## C2.13 传统聚落与跨区设施 Settlement-1

wb.urban.civic 提供确认约束、步行路网预留、地标选址、桥梁、城防和郊野建模。wb.urban.envelope 支持翼楼外观和可选几何徽记。使用 WIR-C2 右手 X 东、Y 北、Z 上，米与弧度。仅生成静态外观。tests/test_civic.py 覆盖有河、无河、环墙、开放聚落、海岸及场景检查。

## C2.16 空间规划与中断恢复

整场生成新增一次 A 的空间分析，沿用 propose 接口。scene_intent 记录流程和联系建议，route_policy 记录为何跳过跨区道路，landmark_clearance 记录地标空间不足时采用的路网调整。只调整自动规划的路网，保留外围通达和原有主跨，再验证布局。提案恢复只读写本机工作台数据。WIR、建模工具与导出接口不变。

## C2.17 跨区设施与单栋重规划

Urban 的传统城镇规划可选 aqueduct 联系、plaza 空地和 arena 单体地标。aqueduct_route 记录两端、各支撑距起点的里程、总高和跨街数。仅支持一条直线静态渠道。arena 接受 1 至 4 层环廊，每层拱数可取 24、32、40 或 48。组合精细建筑的平屋面顶板使用 roofColor。所有尺寸沿用 WIR-C2 东北上坐标及米制单位。

## C2.18 聚落形态与浮台

Urban-1 增加内院、木铺、矿架、围场兽舍、压榨坊、葡萄架、柱廊、塔楼、穹顶浴场和礼拜厅等外观结构。浮台阵列使用米制宽度与间距，仅为静态外观。builtEvidence 记录院落、街巷、地标位置或浮台检查结果。sight_correction 与 platform_revision 分别记录遮挡修正和平台参数变化。

## C2.19 舱间连接与聚落细节

Habitat-1（wb/composition/habitat.py）生成生活、科研、农业舱和太阳能、着陆、采矿、储罐、通信配套设施。仅支持 2 至 36 件的固定规格平地外观，使用米制东、北、上坐标。输出 WIR-C2 实例、密封段引用和接口检查结果。Urban-1 增加层叠天守、城外水壕和畜养地标细节。

## C2.20 标准生成与复查

Urban-1 的方案可选精细复查。标准模式复用相同规格的建筑设计，Envelope-1 支持单个主体。活动说明使用原文摘录。传统建筑可选附近配套。F 仍以 pass 与 issues 给出结论，新增可选 suggestions 字符串数组。沿用 WIR-C2，单位米，东、北、上坐标。

## C2.21 分组建造与清单复核

标准模式的 E.build 对多项设计返回 results 对象，按目标编号映射到原单项协议。每批至多四项。未通过校验的条目退回单项工具。精细模式和专用结构保留单项调用。Envelope-1 在归一化前移除六字段完全相同的翼楼，仍检查原始行数、类型、范围和冲突。

## C2.22 规划校验与水域复核

组合方案的 flanks 至少需要两件。城镇确认稿 refine 由输入预选，用户可改。F 的 water 证据区分河宽（米）、岸外面积（平方米）及地面水材质三角面数。三角面数不表示面积。

静态建筑的单实例编辑新增 fitInterior 提议，值为用户原文片段。该提议不直接写入 WIR。

## C2.23 重点建筑设计与轮廓复查

城镇地标参照 Architecture-Reference-1。单翼可选主体 rect、round、octagon、portico 或 terrace，支持 vault 桶拱与 shell 扇形曲面。各翼沿用整栋外廓百分数，世界场景采用米制、东向 X、北向 Y、上向 Z。旧版本不保证能重算新形制。

## C2.24 以建筑案例指导室内分配

Interior-2 使用本地案例和 Shapely 平面连通检查。运行 .venv\Scripts\python.exe -m pytest tests/test_interior_design.py tests/test_interiors.py，核对来源、开口、尺寸、家具分组、逐层恢复与旧项目重算。真实项目另查 WIR 中的楼层实测和剖视结果。

## C2.25 陈设位置、局部修改与街道时代

室内位置和街景在应用层通过本地构件、Shapely 和场景对象核对。运行 `.venv\Scripts\python.exe -m pytest tests/test_furniture_brief.py tests/test_components.py tests/test_urban.py`。WIR-C2 建筑局部位置使用米，角度使用弧度。参见[验收方法](design/27-furniture-and-mobility.md)。

## C2.26 室内关系与非建筑用地

OpenLand-1 接收地貌、静态水系、用地、种子和地形参数，生成 WIR 地表。Urban-1 增加 item_land 和 openEvidence。Interior-2 增加 workbench 和可选同室关系。距离用米，方向按局部坐标和四分之一转。无跨楼层关系求解、树种鉴定和水文计算。参见[算法和验收边界](design/28-room-relations-and-open-land.md)。

## C2.27 人数、陈设位置和露天作业区

Interior-2 增加 pair、可选容量与实测记录。Placement-1 追加家具可标记 wall。编辑材质增加二十类浅色与深色选项。Urban-1 支持独立作业区 yard。WIR-C2 采用米和右手系，X 东、Y 北、Z 上。能力限于静态几何，不验证消防、作业工艺或真实载荷。参见[设计和限制](design/29-occupancy-and-finishes.md)。

## C2.28 滨水设施、村落与狭浅室内

Waterfront-1 生成桩基栈台、敞船、帆船和舱船，核对水位、实物投影、靠泊间隙及数量。仅支持静态近岸模型。WIR-C2 使用米、弧度，右手系 X 东、Y 北、Z 上。参见[设计和限制](design/30-waterfront-and-settlements.md)。

## C2.29 重点建筑剖面、共同选址与室内作业区

Section-1 生成可组合的主跨、屋面与柜台，SitePair-1 仅在步行聚落为单栋地标成对选址。Interior-2 支持作业区布置和静态台面附具。WIR-C2 使用米、弧度，右手系 X 东、Y 北、Z 上。详见[设计与限制](design/31-sections-and-activity.md)。

## C2.30 地表分区、跨河设施与室内分室

FieldSurface-1 处理坡地田面、种植行、灌渠与田埂。LandRegions-1 支持新建纯景观按区重建、核对非目标签名和主水面调色。WIR-C2，局部 ENU 米制，角度为弧度。地块边界固定，无水流或交通仿真。详见[专题 32](design/32-land-regions.md)。

## C2.31 分室、步道与聚落地形

LandRegions-2 记录步道长度、最大坡度和浅池数。Section-1 增加可选工业构造依据。WIR-C2 使用局部右手 ENU 米制坐标和弧度。仅生成静态网格，不做水文或通行仿真。详见[专题 33](design/33-rooms-trails-and-villages.md)。

## C2.32 有顶作业空间、露天场地与聚落

LandFittings-1 建造静态围护、入口缺口、浅池及近地植被。DistrictLand-1 保存单一场地的实际设计与测量。WIR-C2 使用局部右手 ENU 米制坐标、平方米和弧度。暂不支持成组多地块拆分、动态门扇或水文模拟。详见[专题 34](design/34-covered-work-and-land.md)。

## C2.33 种植形态与室内成排布置

Planting-1 基于平地或梯田表面布置作物与支撑。Placement-1 可一次追加 1 至 32 件房间陈设，每间累计至多 32 件。桌面单次上限仍为 8 件。WIR-C2 局部右手 ENU，米、平方米和弧度。静态几何不模拟植物生长或人员运动。详见[专题 35](design/35-planting-and-indoor-rows.md)。

## C2.34 建筑外露机构、室内工位和露天作业场

Apparatus-1 支持风力帆架、水轮和提升架。Interior-2 新增可逐台分配的齿轮表盘与卷扬设备，Components-1 按构件恢复。OpenLand-1 的 yard 可选 heap 散料堆。WIR-C2 为源数据，右手局部 ENU，米、平方米和弧度。仅静态外形，不模拟传动和水力。详见[专题 36](design/36-functional-assemblies.md)。

## C2.35 围合聚落、生产设施与多房间修改

Common-1 接受单组 3–18 户的共享中心，输出朝内的住宅地块、支路及公共地面。Millrace-1 输出水轮槽到实际水域的退水路径与连通状态，未模拟水动力。Section-1 增加 furnace 和 kiln。GroupEdit-1 可为水轮叶斗或风帆分离 blade 材质槽。室内新增 nightstand 及同层逐室追加。版本与范围见[详细说明](design/37-process-sites.md)。

## C2.36 临水用地、室内前后分区与按范围修改

ShoreLand-1 计算水域、候选地块与沿岸长度。FloorLoad-1 调用家具摆放器试算底层两区。房间增设支持 nearEach 参照路径数组与 each 逐处数量。测量采用 WIR-C2 本地 ENU 米制坐标，限静态几何。参见[设计与限制](design/38-banks-and-depth.md)。

## C2.37 梯级农地、架空仓室与入口布置

ContourFarm-1 在连片用地内建分层田面、田埂、供水沟和石阶。Section-1 新增 vented 主跨。Retained-1 可标明 raisedBaseM。FloorLoad-1 支持入口预留。WIR-C2 本地 ENU 以米计，限静态几何。参见[设计与限制](design/39-contours-and-entries.md)。

## C2.38 工作台工序、实物核查与固定视图

BenchProcess-1 提供裁切、装配与手绘的静态在制件和工具。GameViews-1 从已提交的 WIR-C2 派生建筑与构件局部视图。右手 ENU，米、弧度，不模拟受力或实时照明。参见[设计与限制](design/40-work-surfaces.md)。

## C2.39 沿街首层、顶部采光与分室容量

Frontage-1 生成沿街开间与静态展品。Roofline-1 支持连续女儿墙及架高采光顶。FloorLoad-2 估算分室容量。GameViews-2 从 WIR-C2 派生首层分离图。建筑局部右手 ENU，米、弧度。窗格为开放洞口，视线抽查无法证明可行走。参见[设计与限制](design/41-frontage.md)。

## C2.40 沿街地块、逐户建造与街道取景

StreetBlock-1 支持单条主街及相交道路、后巷、前院与路侧种植。StreetViews-1 从 Compose-1 的 WIR-C2 派生总平和人视 PNG，右手 ENU，米、弧度，视场角以度记。局部地面采样不能证明通行。参见[设计与限制](design/42-street-block.md)。

## C2.41 街区内的分室建筑与楼间步廊

DistrictProgram-1 核对建筑归属。Gallery-1 生成同地块双楼与步廊候厅，不提供垂直交通。DistrictViews-1 从 Urban-1 的 WIR-C2 派生总平、街面、重点建筑及桥面 PNG。右手 ENU，米、弧度，水平视场角以度记。参见[设计与限制](design/43-district-program.md)。

## C2.42 分栋建筑的楼间步廊与入口前场

Skywalk-1 生成平地分栋侧墙端口和楼间架空步廊。Forecourt-1 按楼设置入口前场。LinkViews-1 从 Compose-1 的 WIR-C2 派生总平、桥面、端口、入口及桥下 PNG。右手 ENU，米、弧度，水平视场角以度记。仅测局部净区与端口，不提供通行模拟。参见[设计与限制](design/44-skywalk.md)。

## C2.43 工位试排、台面工序与分室修改

Stations-1 试排与调整现有工位。Workroom-1 按层组织工序和材料，BenchProcess-2 增加刨削与制图，UseFace-1 检查柜凳前方净空。StationViews-1 从 WIR-C2 生成门内和台前 PNG。右手 ENU，米、弧度，水平视场角用度。未模拟实际操作、灯光或人员疏散。见[设计与限制](design/45-stations.md)。

## C2.44 乡建地标、坡地宅基与两岸渡运

Farmstead-1 分用途设计和调整开间，Ferry-1 分配并复核两岸静态渡运，Hillside-1 约束山乡宅基标高。FarmViews-1 从 WIR-C2 生成局部 PNG，右手 ENU，米、弧度，视场角用度。未模拟交通、装卸或船舶动力。见[设计与限制](design/46-farmsteads.md)。

## C2.45 内河渡运、溪谷分区和林下步道

Passage-1 核查静态渡运，BankWalk-1 记录岸路。Watershed-2、Reach-2 分配溪谷地格与步道。ValleyViews-1 输出 PNG 和相机清单。源 WIR-C2，右手 ENU，米、弧度，视场角用度。未验证全程通行和水流。见[工具参数](design/47-passage-and-watershed.md)。

## C2.46 沿街营业厅、后巷作业与共岸容量

StreetLife-2 设计并实测开放营业厅设备，RearLane-1 按后院用途增加静态设施，Reach-3 联合分配溪谷地格。LotViews-1 只读输出 PNG 和相机清单。源 WIR-C2，右手 ENU，米、弧度，视场角用度。未模拟机械、照明与全程通行。见[设计及限制](design/48-street-life.md)。

## C2.47 沿街工序、斜向街面与同机位光照

TradeFloor-2 组合手工工位，StreetPath-2 联动斜街、铺装与空地。LightViews-1 读取同源透视机位并派生固定光照图。WIR-C2，右手 ENU，米、弧度，镜头视角为度。当前仅支持纯色材质，灯具不保证发光。 见[设计与限制](design/49-trade-and-street-path.md)。

## C2.48 开放店铺复案、分室恢复与独栋前场

ShopProgram-1、TradeFloor-3 支持组合工位与分层样品。FloorLoad-3、Washroom-1 和 EntryCourt-1 覆盖分室容量、组合设施与入口前场。WIR-C2，右手 ENU，米、弧度。样品层输入为整数毫米。仅生成静态几何。见[设计与限制](design/50-shop-program.md)。

## C2.49 坡街、门前设施与店内实物

StreetBrief-1、StreetGrade-1、Doorstep-1、StreetEdge-1、ShopProgram-2 提供街道分户复核、纵坡、门前设施、坡旁台地和营业工位。展品层用整数毫米。WIR-C2，右手 ENU，米、弧度。仅支持静态几何。见[设计与限制](design/51-graded-streets.md)。

## C2.50 街道方位、商品造型与多排步廊

StreetBearings-1、ShopProgram-2、Exhibit-2 与 Skywalk-1 支持街区方位复核、精密工位、靠板展品及平行直排架空连接。WIR-C2，右手 ENU，米、弧度，商品尺寸另用毫米。静态几何的能力边界见[设计说明](design/52-bearings-and-exhibits.md)。

## C2.51 自主工位布局与在制件装配

Studio-1 和 BenchPiece-1 负责工位与在制件。tools.studio_report 只读核对构件绑定与装配件数。tools.station_views 支持用 --bench 追加工位近景。WIR-C2，右手 ENU，米、弧度，台面装配用毫米。静态几何的限制见[设计说明](design/53-studio.md)。

## C2.52 地形采样、群落设计与连廊落位

模型通过结构化字段选择生境中心和连廊地块。tools.stand_views 在内存中关闭群落和并田，使用 tools.valley_views 的同源相机。tools.lit_views 支持山谷透视机位。tools.district_views 另存已兑现候廊的穿行与外望。WIR-C2，右手 ENU，米、弧度。能力限制见[设计说明](design/54-stands.md)。

## C2.53 公共建筑的主入口、等候与导向

tools.arrival_views 按目标建筑获取街景、门槛及室内透视。--without-arrival 仅在内存中重建同方案的普通入口。tools.lit_views 支持原始 ArrivalViews-1 相机，诊断图不写回 WIR。WIR-C2，右手 ENU，米、弧度。能力限制见[设计说明](design/55-arrival.md)。

## C2.54 首层实物抽查与局部返工

FloorReview-1 的 parts 返回首层逐室实建零件。dimensions 量取室内实物组包围盒，doorway 加测门外可见像素。Sight-1 的 scan、forward、threshold 按稳定实物组查询投影、可见像素及主要遮挡者。Projection-1 与 StreetViews-1 共用透视和深度规则。WIR-C2，右手 ENU，米、弧度，水平视角为度。能力限制见[设计说明](design/56-floor-review.md)。

## C2.55 按活动试装新设施

Assembly-1 支持首层单室一次新增一组 3 至 24 件的静态长方体。结构由 E 决定，工具按支承关系分栏。可见像素只用于排除缺证视角。WIR-C2，右手 ENU，米、弧度，水平视角为度。能力限制见[设计说明](design/57-assembly.md)。

## C2.56 支承面定位、实测修订与工程内复用

AssemblyLayout-2 接收支承序号、相对靠位和米制三轴尺寸。返回中心、顶面、越界、重叠与可选无碰撞布局。仅 E 能选择修订。Assembly-1 仍为重开格式。WIR-C2，右手 ENU，米、弧度，水平视角为度。能力限制见[设计说明](design/58-assembly.md)。

## C2.57 活动依据与入口视线复验

Activity-1 输入原话、首层清单及局部实建网格，输出实物绑定、观察工具选择和缺证原因。Sight-1 对选定路径进行 420 像素宽的不透明深度采样。ActivitySpace-1 从重开的建筑测量门套与使用面，仅记录双排间的规划预留，不作全程通行判定。WIR-C2，右手 ENU，米、弧度，水平视角为度。能力限制见[设计说明](design/59-activity.md)。

## C2.58 入口到使用面的通行复验

Access-1 提供 approach 和 shared。输入为叶件路径、工具名、抽查宽度和理由，输出 status、pathM、standingM、crossingsM、bottleneck、neighbors 或未达原因。shared 另列邻组抽样站位。仅测单一南门和连续首层楼板上的平面通行。WIR-C2，右手 ENU，米、弧度，水平视角为度。能力限制见[设计说明](design/60-access.md)。

## C2.59 局部位移查询与试建预检

Movement-1 仅面向首层 E。movement_bases 记录网格、组件和通行依据，movement_request 与 movement_result 按任务、稿号和请求序号配对。range 与 preview 只读。build、layout 经原有几何试建与复核后才能写入新建成果。WIR-C2，右手 ENU，米、弧度，水平视角为度。能力限制见[设计说明](design/61-movement.md)。

## C2.60 首层分区协商与指定路线复核

Journey-1 使用首层 WIR 分室边界与 Access-1 的同一条实测路径。journey_proposal、journey_reservation、journey_bindings、journey_layout、journey_revision、journey_resolution 与 journey_final 分别记录提议、预留、绑定、边界测量、改案、处置和最终复核。WIR-C2，右手 ENU，米、弧度，水平视角为度。能力限制见[设计说明](design/62-journey.md)。

## C2.61 多面装配与实物接触复核

AssemblyLayout-3 可选六面与两轴，freeUV 是其他支件不变时的单轴终点区间。blockedFaces 表示该面法向厚度不足。Assembly-2 保留零件编号、接触与网格边界证据。WIR-C2，右手 ENU，米、弧度，水平视角为度。能力限制见[设计说明](design/63-faces.md)。

## C2.62 既有实物取证与增补复验

FixtureReview-1 只读首层实际物件。geometry 读取匿名尺寸和材料，face 取一个方向，pair 加斜侧。每项最多两次取证。Access-1 可记录到达站位的使用面像素。AssemblyLayout-3 的 lockedPairs 是当前父面、尺寸下的约束事实，不输出改案。WIR-C2，右手 ENU，米、弧度，水平视角为度。能力限制见[设计说明](design/64-fixtures.md)。

## C2.63 装配草稿与分步试建

AssemblyDraft-1 在任务内接受 inspect、edit、attach、resize、append、array、build、stop。试装前每稿 3 至 24 个实心长方体，初稿 3 至 5 个。可用操作取决于有效性、已有实物和剩余预算。日志与快照不是 WIR 资产。WIR-C2，右手 ENU，米、弧度，水平视角为度。能力限制见[设计说明](design/65-drafts.md)。

## C2.64 装配预览与同机位返工

DraftObservation-1 提供设计者选镜头、匿名单图代察、构件定位和同机位差异。图像通道仍仅授权 Q.assess。AssemblyDraft-1 加入 slide 单支定位，按本稿 freeUV 的实测区间执行，不能代选区间或搜索布局。仅有效试件可进入正式实建审核。WIR-C2，右手 ENU，米、弧度，水平视角为度。能力限制见[设计说明](design/66-observation.md)。

## C2.65 装配冲突与局部决策

DraftConflict-1 以装配局部米制返回改量和相对间距。动作由 E 选择。MountConflict-1 以工作台编号逐一绑定已有附具代号，保持数量、其他家具和房间边界不变。两项均不修改存档格式和图像权限。WIR-C2，右手 ENU，米、弧度，水平视角为度。能力限制见[设计说明](design/67-conflict.md)。

## C2.66 跨室活动与实物交接

RoomHandoff-1 由 D、两名 E、Q 和 F 校验跨室取用。ShelfStock-1 使用实测源件尺寸与材料，E 指定位置、层号、横排、叠放及靠位。单柜四个有效层位，最多 64 件。通行按静态方形包络抽查。WIR-C2，右手 ENU，米、弧度，水平视角为度。能力限制见[设计说明](design/68-handoff.md)。

## C2.67 跨室组合样件

Portable-1 和 SampleReview-1 支持实测台面空区、构件贴面、椭圆柱端面、匿名视角、分层复用和局部改色。ShelfStock-2 单柜最多 64 个零件，一次最多 16 套，禁止堆叠。仅抽查静态实物和路径。WIR-C2，右手 ENU，米、弧度，水平视角为度。能力限制见[设计说明](design/69-portable.md)。

## C2.68 跨室任务分派与复验

Responsibility-1 支持交接前的实物分派。SampleReview-2 复用同实例观察，SampleTools-1 提供尺寸反馈与可选支承变更。BenchPiece-2 在制件输入为整数毫米，最多 12 台、合计 108 件。WIR-C2，右手 ENU，米、弧度，水平视角为度。能力限制见[设计说明](design/70-responsibility.md)。

## C2.69 同一试案的多视角复验

CrossReview-1 记录镜头选择、实景可见掩膜、支承、遮挡与同机位差异。ShelfLayout-1 在原层板内调整横向净间距、靠位和后退量，保留件数和地址。侧面镜头不代表可站立。WIR-C2，右手 ENU，米、弧度，水平视角为度。能力限制见[设计说明](design/71-cross-review.md)。

## C2.70 正式建模前的整室试排

LayoutTrials-1 测量单组原位转向和沿轴平移自由度，执行 E 提交的坐标、反射或同向分组动作。按构件外包盒投影，检查门前、指定站位及邻组可达性。最多三次提交，工具不选择胜案，不代表真实照明或动态操作。WIR-C2，右手 ENU，米、弧度，水平视角为度。能力限制见[设计说明](design/72-layout-trials.md)。

## C2.71 混合陈设与使用面通行

LayoutTrials-2 更新混合房间的试排与实测位移回执。UseRoutes-1 只读使用面和站位，以 0.6 米宽、1.8 米高包络和 0.1 米步长复查入口路径与室内连通。无法证明人体动作、完整绕行或法规合规。工具不选择活动、方案或胜案。WIR-C2，右手 ENU，米、弧度，水平视角为度。能力限制见[设计说明](design/73-use-routes.md)。

## C2.72 试排观察与保留稿复核

LayoutTrials-3 记录实建对照、独立意见、实测位移、逐件站位变化、正式网格检查点和后续处理。复用 UseRoutes-1、Stations-1 和 Access-1。有限采样不保证有解。工具只试建和测量，取舍由代理负责。WIR-C2，右手 ENU，米、弧度，水平视角为度。能力限制见[设计说明](design/74-layout-followup.md)。

## C2.73 使用实物与承载面试建

ContentTrial-1 在单层布局前检查一处水平承载面。复用 Portable-1、Assembly-2 和 UseRoutes-1，提供空区、相机、逐件接触与像素测量。不能从站位推断实际操作或整室通过。WIR-C2，右手 ENU，米、弧度，水平视角为度。能力限制见[设计说明](design/75-content-trials.md)。

## C2.74 并行集成

LayoutTrials-4 / LayoutPair-1 对同组对象记录选定指标、候选差异和正式复测。ContentRevision-1 以原文特征和匿名观察绑定实物返工。Bridge-1 将可选六项桥接行展开成可编辑装配。VisionContent-1 复核同一实例的原双图与补看。量测不能证明用途或整室活动。WIR-C2，右手 ENU，米、弧度，水平视角为度，见[接口及限制](design/76-mas-integration.md)。

## C2.75 同稿复核

[ReviewLink-1](design/77-review-link.md) 串行衔接 ContentSources-1、匿名补看、独立交接、临街试建、ArtReview-1、LightingTrial-1 与 NatureTrials-1。坐标 ENU，米、弧度，水平视角为度。局部试验、代理选取和正式交付分别核对。未获授权、实物版本不匹配、旧证据失效或无可靠依据时不能发布改稿。

## C2.76 跨室责任与实物重验

外部支承仅限传入实际可用尺寸与支承记录的样件。位置接触、匿名观察、路径量测和光材试验均无权单独判定活动通过。右手 ENU，米、弧度，水平视场角为度。 见 [ReviewLink-2](design/77-review-link.md)。

## C2.77 原位复议与证据回报

ContentExisting-1 可查证同稿实物或自主回选。HandoffDraft-1 更正一次未建档输入。LightingOverhead-1 以竖向交点核发光叶。TrailAccess-1 路心段与点测分列。量测不生成或选取答案。 见 [ReviewLink-3](design/77-review-link.md)。

## C2.78 当稿实物归属与缺证核查

WIR-C2 与资源为源，局部右手 ENU、米、弧度、视角为度。TrailProbe-1 报铺装和净空点测。VisionRooms-3 匿名构件计数不提供活动结论。单室处置不能覆盖入口或另行决定支承。详见[设计与边界](design/77-review-link.md)。

## C2.79 原承载任务回交与跨室复验

SupportReview-1 复用当前内容工具与原始取证。AssemblyContact-1 只解释预览冲突。VisionRelations-1 对当稿匿名件号和可选图点测量。LayoutTransferTrial-1 只允许试改可写组。HandOff 取放观察不授权写入。TrailStudy-1 的试测不写铺装。局部右手 ENU，米、弧度，水平视角为度。详见[设计与边界](design/77-review-link.md)。

## C2.80 光材试稿撤回后的原稿复核

复用 Scheduler.release。branch_return 只记录本次虚拟子任务清退，不能批准写入或增加重试额度。WIR-C2 仍使用右手 ENU，米、弧度，水平视角为度。详见[设计与边界](design/77-review-link.md)。

## C2.81 底层 E 优先复用实物

LibraryPin-1 只登记显式授权的本地源。LocalPlacement-3 按同一写域交接。surfaces 支持 z_range_m，fit 按当前版本、面和 yaw_rad 量测 XY 范围，place 仍须显式提交坐标。WIR-C2 右手 ENU，米、弧度，水平视角用度。详见[资产复用与边界](design/asset-priority.md)。

## C2.82 适配候选与成组观察

LocalPlacement-4 支持 scaledOptions 独立编号、场景组路径掩膜与密集障碍的中心区间。ENU，米、弧度，水平视角为度。详见[资产复用边界](design/asset-priority.md)。

## C2.83 支承交接与实景试放

LocalPlacement-5 的分派允许 on 指向承托原型。fit 返回当前版本的平面区域编号。place_in 接收最近一次有效区域 region、E 指定的 uv 两轴比例与 reason，按原朝向换算世界包络中心，沿用 place 的完整验证。place 仍接收世界 XY 米与弧度。右手 ENU，水平视场角为度。该工具不推断语义、挑选区域或保证通过。

## C2.84 单件承托、摆姿与近景

SupportPlan-1 用 item、on 及 quote 在确认前声明单件支承。AssetPose-1 为 fit、place 增加可选 up_axis。右手 ENU，先将原件的 +X、-X、+Y、-Y、+Z 或 -Z 转至世界正 Z，再按 yaw_rad 水平旋转。place_in 继承本次 fit 姿态。look_trial 按 view 取 iso、front、side 或 top，在原授权内请求 Q 观察真实试放前后同位近景。米、弧度，水平视场角为度。不能证明重心或承载。

## C2.85 支承面与实物净空联查

LocalPlacement-7 在新建任务的 surfaces 页增加 clear 和 openRegions。原朝向 +Z，水平转角零。支承范围采用右手 ENU 世界中心坐标，米。place_in 使用当前页区域编号和自选比例。改向须重新 fit。页测量不落盘实物，真实试放按原准则复核。

## C2.86 使用位置与实景证据

LocalPlacement-8 新增 view_from。anchor 为现有参考实例，eye_z_m 为世界眼高米，hfov_deg 为 15 至 110 度水平视场角。右手 ENU。目标为当次外部试稿，aim 为其世界包络中心。返回几何可见量、相机、目标、试稿摘要与授权范围内的匿名观察。look_trial 按同一试稿与机位复用回执。两者都不改场景。

单件修订后可用 place_original，只需 reason。执行器重查原支承，使用原 XY、水平转角与朝上轴重新试放，仍须送审。修订及撤销后只读观察，返回生效参数。原值重交不产生新版本。

## C2.87 实物比例与支承复测

LocalPlacement-9 在 surfaces 的过大面及 fit 无区间时报告 uniformCapM。按当前姿态限制原件 X、Y、Z 的等比跨度，单位米，六位小数。仅为包络外框与面积上限，须留余量、复查区间和试放。修订沿用最近查询，返回 openRegions 或 regions，与本次实例版本绑定。

## C2.88 主体实物替换

Primary-1 提供 search、look、trial、submit、keep。trial 接受实物编号、世界竖轴角度 0、90、180 或 270 度及取景，返回支承间隙、外框、冲突和场景版本。WIR-C2 右手 ENU，米和弧度。[主体实物替换](design/primary-assets.md)说明限制。

## C2.89 主体派工与交付

Primary-2 按 replace、add、defer 记录提案分工，F 沿用 check 的 pass、issues、suggestions 协议。WIR-C2 的 external.primary 仍用 Primary-1 存储绑定，坐标 ENU，米、弧度。

## C2.90 实景复核与选区编辑

Primary-3 传递四向净距和匿名使用侧。ENU，单位米，坐标角度弧度。revise.material 支持单项或最多 24 项数组，重复槽和选区外槽拒绝。place_original 复测后才可 submit，keep 保留修改前实物。

## C2.91 已放置实例对照

SelectedChange-1 实测目标 WIR 对象的前后世界外框、中心、顶点差值、索引、UV 及贴图槽。右手 ENU，米。仅作用于所选外部实例。

## C2.92 整室试摆与主体换装

LocalPlacement-10 采用 RoomPose-1 的 look、trial、submit、keep。moves 给 id、绝对 xyM 和相对 turn 度。Primary-4 的 search 支持 want、avoid 受控特征短词数组。trial 的 angle 是相对库原件的世界角度，offsetsM 是原台面组 XY 位移，stacks 各给从下到上 ids 和相对台面中心 xyM。世界 ENU 米，存储弧度。仅限可证实的静态支承，不能证明可交互性。

## C2.93 逐项修订与移交

RoomPose-1 的 revise 用 moves 仅指定变更项、undo 撤回指定动作，turn 始终相对初稿。Carry-1 的 stack 由 E 选 ids、region 和 uv 或明确 xyM。可选 wideFirst，按占地面积降序叠放。shift 指定 offsetsM 更新平面占用。ENU 米，区间不是接触证明。

## C2.94 组合朝向与分层移交

PairPose-1 的 measure 测量两件相对关系，place 采用 E 指定的 region 与 uv。Carry-1 的 layer 采用 E 指定的支承层和二维分数。右手 ENU 米，操作转角为逆时针度，WIR 为弧度。仅在未确认的新建试稿验证，实际交付须经全场复核。

## C2.95 位置决策与移交取证

PairPose-2 将 measure 与 place 分步开放，revise 返回关系选择，submitTrial 明确申请 F 裁决。RoomPose-1 补充 blockedBy 和 xyRangesM。试摆中心均为 ENU 米，转角操作为度，WIR 按弧度保存。

## C2.96 关系复验与附着物保护

PairPose-3 使用 facing 指定彼此朝向。可用中心范围按 ENU 米测量。房间构件纯改色只允许在原几何上更新材质并刷新直接附着实物的宿主引用。静态 WIR-C2，回执仅存在于本次候选验证期间。

## C2.97 至 C2.100 整室工具

- LocalPlacement-11 在自由建场中先做 RoomPose-2 清点。RoomStudio-4 使用同一份换装后 WIR-C2 快照。坐标右手 ENU，长度米，WIR 角度弧度，布局 turn 为相对原稿绕世界 Z 轴逆时针 0、90、180 或 270 度，水平视场角用度。
- E 指定 focus 的 base、peer、facing，设计两稿，各自选择相对方位、间距、横偏和中心，或直接提交多件 moves。PairPose-5 允许指定 between 和 insertTurn 将第三件放在两外沿之间，使用真实转后尺寸，无自动缩放。不可覆盖的薄件可单独平移或转向。
- 落点使用 E 指定的 target 或一个区域与二维分数 uv。冲突预检返回当前单件可行区域的几何投影临时编号。E 选编号执行或停止。试摆后可用 edit 继承某稿，undo 撤销指定动作，redesign 另起草稿，submit 选稿或 keep。无默认胜者。
- RoomEvidence-1 以同机位俯视、东南斜视、留空区平视取证。无唯一边缘留空时使用反向斜视，起点可达性保持未知。仅 Q 在授权下读取图片。E、F 获取代察和测量。0.60 米等宽平面通行证明限室内，不含门外、开门扫掠、人体动画或轮椅转弯。
- C2.99 增加随动声明 follow、逐件三视角核向、四轴可协商区域和与当前候选绑定的可行转角 viableTrials。room_negotiate 记录可用区域及 E 选择，room_preflight 与 room_correction 记录实测冲突及 E 执行差异，room_trial、room_review、room_retained 分别记录试稿、局部裁决与最终实物。
- C2.100 增加四侧照片与斜视参考，Q 逐面描述，E 按任务选择镜头或保留未知。dock 由 E 给出 id、side 和 gapM，指定组合内某一件、目标房间边界与间距，只换算该轴坐标。多级 follow 随同一主件刚性转动，不允许成环。返工时 E 可在一份已测方案上选多个原动作编号，使用 slide 给出共同 XY 增量，单位米，保留转角与相对间隔。相同编号不可重复编辑、同时撤销或跨稿使用。

## C2.101 使用关系核对

RoomStudio-5 的 room_intent 先记录 base、peer、facing、按实例编号索引的 features 和来源 basis。request 要求原文 quote，design 需要设计理由。无法绑定写入 room_unresolved。独立的 moves 可作为其他配套件的随动主件。重新绑定已摆放的库件时，按当前 WIR 支承偏航弧度与初装角度的差值修正使用面，不能直接沿用初装方向。超出直角转向能力时拒绝复用该轴。

## C2.107 多层室内工具

- StoreyStudio-4 适用于支持 Interior-2 的多层新建单栋建筑。试排坐标原点在房间西南角，X 向东、Y 向北，单位米，操作侧按东南西北记录。E 可选按实测预检的动作键，或提交 free 指令，指定种类、同类序号、向东和向北的位移与使用侧。单动作可行不保证组合可行。
- revise_稿号 继承试稿，所选件动作相对同一初稿，redesign 从零重排，submit_稿号 送审，keep 保留。记录 storey_observe、storey_trial、storey_blocked、storey_decision、storey_execution、storey_review、storey_choice、storey_realized 或 storey_rollback。构造体剖视基于实际单元包络，门内镜头水平视场 92 度。试建分辨率宽 512，非最终光照。
- StoreyAssets-4 按房间交给 E 现有查库、看图、试装、附件迁移和送审工具。storey_stock、storey_stock_review、storey_retained 记录目标、整室对照和最终指定实物。整室比对用宽 440 俯视和 500 门内视图，终稿局部三视图宽 432。原 WIR-C2 按右手 ENU 米与弧度保存，GLB 为 Y 向上派生物。
- 每室至多一个主体替换任务，该分支最多预留 12 个独立地址，未使用的地址不创建对象。受保护布局、无图像许可、无可信库或不兼容的外部模型不承诺试建或换装。

同件可同时指定一次东西位移、一次南北位移和一次朝向。动作标识在本室当前稿有效。同轴冲突须由 E 决定。parentSteps 仅表示返工起点。组内独立件的编号使用本次任务引用，WIR 持久地址由所属房间、陈设组路径、保留路径与独立实例构成。

增补 place、place_in 与提交复核共用 check_entry，适用于多层建筑的 slab 支承面。冲突反馈的建筑本地框为 [西,南,东,北]，单位米。它不改变位置或选择替代物。
