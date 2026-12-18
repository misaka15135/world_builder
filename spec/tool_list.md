# World Builder 构建与测试工具清单

**清单版本 1.0 · 2026-12-16 · Windows 11 x64**  
适用范围为[需求规约第 2.3、4、6 章](./requirement_spec.md)和设计草案 0.2。本文给出开发机的安装顺序、版本组合及验证方法。版本号用于复现实验，更新前应另建环境复测。

**从零开始**　先按[第 1 节](#base)准备开发机，再复制[第 2 节](#start)的 PowerShell 命令。快速检查只需 Python、测试依赖和仓库内的源码包。全套回归还需要 Git 和仓库历史。模型、建模与游戏平台可以独立配置。

当前工作区以规约、设计和旧版归档为主。实际可执行的入口来自 [0.1.0 源码压缩包](../previous/03-prototype/source-0.1.0.zip)。下面的检查程序只在新目录解压该版本，验证开发环境与已知样例。新版还没有独立的应用源码、构建清单和安装器工程。0.1.0 的结果不能作为新版的功能验收结果。

| 要完成的工作 | 在基础环境上增加 | 可以开始的测试 |
|---|---|---|
| [WIR、Agent、文件导出](#start) | Python 测试依赖，完整回归另需 Git 历史 | 58 项快速测试或 246 项全套测试、合成响应、世界包和双目标文件 |
| [桌面工作台及便携版](#desktop) | WebView2、.NET Framework、pywebview、PyInstaller | 工作台窗口、交互、打包、退出后进程回收 |
| [高细节建模](#blender) | Blender 4.5.18 LTS | 后台调用、Python 建模、GLB 写出 |
| [真实模型联调](#model) | DeepSeek 官方 API 凭据及可用额度 | 服务鉴权、模型列表、结构化响应和实际计费 |
| [Unity 导入](#unity) | Unity Hub、Editor、URP、glTFast | 静态 GLB、层级、材质与尺度 |
| [Minecraft 导入](#minecraft) | Java 版游戏、Java 21、Fabric Loader、WorldEdit | Sponge v3 文件读取、粘贴与人工走查 |
| [新版模块开发](#next) | 按负责的模块选择前端、资料解析、资源监测和安装包工具 | 新模块技术验证、安装版制作与兼容测试 |

<a id="base"></a>

## 1. 开发机与基础软件

| 工具或平台 | 版本与来源 | 配置要点 |
|---|---|---|
| 操作系统 | Windows 11 x64，记录实际版本及内部版本号 | 使用 64 位终端。基准机为 8 核 CPU、16 GB 内存、6 GB 显存独显、SSD。性能测试使用 1920 × 1080，目标 24 FPS |
| 显卡驱动 | 对应显卡的 Windows 11 厂商驱动 | 记录型号和驱动版本。确认使用实际独显，避免将远程桌面、软件渲染或节能模式下的结果直接与基准对比 |
| 终端 | Windows PowerShell 5.1 或 PowerShell 7.x | 命令在同一终端、仓库根目录执行。全程直接调用虚拟环境解释器，无需修改脚本执行策略 |
| [CPython](https://www.python.org/downloads/release/python-31317/) | **3.13.17**，[Windows installer (64-bit)](https://www.python.org/ftp/python/3.13.17/python-3.13.17-amd64.exe) | 选择标准构建，保留 pip、venv 和 Python 启动器。固定此版本用于开发基线，发行前另行评估后续安全更新 |
| [Git for Windows](https://git-scm.com/install/windows) | 参考 2.56.1 x64 | 用于版本控制及取回全量回归所需的 3 个历史文件。仅复制项目文件夹时可能缺少历史对象 |
| Python 单元测试 | [pytest 8.4.2](https://pypi.org/project/pytest/8.4.2/)、[jsonschema 4.26.0](https://pypi.org/project/jsonschema/4.26.0/) | 与归档内 requirements-dev.txt 一致。用后文命令在虚拟环境安装 |
| 本地数据库 | 随 CPython 提供的 SQLite 3.x | 通过 sqlite3 模块访问，检查脚本输出实际版本，无需单独部署数据库服务 |
| 编辑器 | [VS Code 1.x](https://code.visualstudio.com/download) 或现有 IDE，可选 | Python 解释器指向下文的 venv。维护 UML 图可用 [diagrams.net](https://app.diagrams.net/) 打开 [draw.io 源文件](./image/usecase/source/) |

**网络与存储**　首次安装需访问 Python 软件源及所选平台下载站。离线验证不需要模型密钥。将虚拟环境、构建输出、Unity 测试工程和游戏存档放在本地可写目录，使用独立的短路径，避免同步盘冲突。根据安装器所列空间、测试资产及备份大小预留 SSD 空间。

<a id="start"></a>

## 2. 从干净环境开始运行

### 2.1 准备 Python 与测试依赖

在资源管理器中进入包含 `spec` 和 `previous` 的项目根目录，在此处打开 PowerShell。以下命令每次创建独立实验目录，不改动项目源码和已有虚拟环境。记下输出的 `$Lab` 路径，便于下次复用。若未安装 Python 启动器，将两处 `py -3.13` 换成 `& "实际安装目录\python.exe"`。

```powershell
$Repo = (Get-Location).Path
if (-not (Test-Path .\spec\tools\verify_setup.py)) { throw 'Run from world_builder root' }
$Lab = Join-Path $env:LOCALAPPDATA ("WB-Lab\" + [guid]::NewGuid().ToString('N').Substring(0,8))
New-Item -ItemType Directory -Path $Lab -ErrorAction Stop | Out-Null
$Lab
py -3.13 -c "import sys,struct; print(sys.version); assert sys.version_info[:3] == (3,13,17) and struct.calcsize('P') == 8"
if ($LASTEXITCODE -ne 0) { throw 'Check CPython version and architecture' }
py -3.13 -m venv "$Lab\venv"
if ($LASTEXITCODE -ne 0) { throw 'Virtual environment setup failed' }
$Py = Join-Path $Lab 'venv\Scripts\python.exe'
$Deps = Join-Path $Repo 'spec\tools\requirements-win.txt'
$Check = Join-Path $Repo 'spec\tools\verify_setup.py'
& $Py -m pip install -c $Deps pytest==8.4.2 jsonschema==4.26.0
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
& $Py -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency check failed' }
```

[版本清单](./tools/requirements-win.txt)根据归档内的开发与桌面构建依赖合并，另固定测试工具的间接依赖，共 25 项。上方 `-c` 只约束测试所需的包，桌面开发使用第 3 节的 `-r` 安装全部。该清单仅针对 Windows x64 的开发基线，不是新版发行包的依赖锁。

### 2.2 执行一套离线检查

优先运行快速检查。需要完整回归时可直接选择全量命令，或在快速检查后另开全量目录。

```powershell
$Run = Join-Path $Lab 'quick'
& $Py $Check $Run
if ($LASTEXITCODE -ne 0) { throw 'Quick check failed' }
$Src = Join-Path $Run 'prototype'
Get-Content "$Run\scene\result.json" -Raw -Encoding UTF8 | ConvertFrom-Json
```

[检查程序](./tools/verify_setup.py)先校验归档 SHA-256，再解压至空目录，运行四组测试、合成模型响应生成和桌面服务回放。它不会安装软件、启动图形界面、提交模型请求或修改 Git 工作树。输出目录已存在时拒绝覆盖，复测请换一个新名称。

| 检查项 | 成功标志 |
|---|---|
| WIR、Agent、Unity 样例、Minecraft 样例 | 快速检查显示 `58 passed`，进程最终返回 0 |
| A–F 离线生成 | `scene\result.json` 中 `mode = synthetic_fixture`、`network_calls = 0`、`source_geometry_validation = pass` |
| 源世界及派生文件 | `scene\scene.worldpkg`、`scene\unity\scene.glb`、`scene\minecraft\agent_0_-1.schem` 均非空 |
| 桌面服务自检 | `desktop-test\self-test.json` 中 `status = pass`，两次运行的世界包校验值一致 |

`target_load` 和 `walkthrough` 显示 `not_run` 符合离线测试预期。上述结果不能证明模型推理质量、GUI 可用性或游戏内效果。

### 2.3 完整回归与缺失样例

```powershell
git --version
git cat-file -t ac06cf906440def92b06e395d3f01923d2e36160
if ($LASTEXITCODE -ne 0) { throw 'Missing archive history; use quick check instead' }
$Full = Join-Path $Lab 'full'
& $Py $Check --full $Full
if ($LASTEXITCODE -ne 0) { throw 'Full regression failed' }
$Run = $Full
$Src = Join-Path $Run 'prototype'
```

完整回归的预期为 **246 passed**。源码 ZIP 未携带下列三份数据。脚本用 `git cat-file` 从上述本地提交按原始字节读取，放入新的 `prototype` 副本，不切换分支。解压后直接执行全套 pytest 会因缺少这些数据出现 8 项失败、5 项错误。

- `artifacts/benchmark-city-v1/city-first.worldpkg`
- `artifacts/benchmark-city-v2/city-first.worldpkg`
- `artifacts/scene-arcane-open-space-current/wir.json`

若只有 ZIP 或浅克隆且本地没有该提交，可以先执行快速检查。完整回归需要包含该提交和文件内容的仓库副本。后文的 `$Run` 和 `$Src` 始终指向刚完成检查的那一份副本。

### 2.4 重新打开终端时复用环境

在仓库根目录重新打开 PowerShell，将第一行换成上次输出的完整路径。若上次做的是完整回归，将 `quick` 换成 `full`。再次运行检查程序时仍需指定新输出目录。

```powershell
$Lab = '替换为已创建的实验目录'
$Run = Join-Path $Lab 'quick'
$Src = Join-Path $Run 'prototype'
$Py = Join-Path $Lab 'venv\Scripts\python.exe'
$Deps = (Resolve-Path .\spec\tools\requirements-win.txt).Path
$Check = (Resolve-Path .\spec\tools\verify_setup.py).Path
& $Py -m pip check
Get-Item "$Src\tools\run_desktop.py", "$Run\scene\result.json"
```

<a id="desktop"></a>

## 3. Windows 桌面开发与打包

| 组件 | 基准版本 | 用途 |
|---|---|---|
| [Microsoft Edge WebView2 Runtime](https://developer.microsoft.com/en-us/microsoft-edge/webview2/) | Evergreen x64，记录实际运行时版本 | 桌面窗口渲染。若未安装，使用 Evergreen Standalone Installer x64 |
| [.NET Framework](https://dotnet.microsoft.com/en-us/download/dotnet-framework/net481) | Windows 11 建议 4.8.1，归档要求至少 4.6.2 | Windows 桌面桥接。系统已有兼容版本时无需重复安装 |
| [pywebview](https://pywebview.flowrl.com/guide/installation.html) / pythonnet | 6.2.1 / 3.2.0 | 归档原型使用 Edge Chromium 后端，窗口关闭时结束所属本地服务 |
| [PyInstaller](https://pyinstaller.org/en/stable/usage.html) / hooks-contrib | 6.22.3 / 2026.7 | 在 Windows x64 上构建包含解释器及资源的目录式便携版 |

```powershell
& $Py -m pip install -r $Deps
if ($LASTEXITCODE -ne 0) { throw 'Desktop dependencies failed' }
& $Py -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency check failed' }
& $Py -c "import webview, clr, PyInstaller; print(PyInstaller.__version__)"
& $Py "$Src\tools\run_desktop.py" --data-dir "$Lab\window-data"
```

窗口打开后选用离线样例，检查输入、预览及结果页，关闭后检查所属进程是否退出。仅调试 Web 页面可改用 `& $Py "$Src\tools\run_workbench.py" --open`，默认监听本机回环地址的 8765 端口，结束后按 Ctrl+C。旧版 Web 目录为静态资源，不需要 npm 安装步骤。

**生成便携版并检查打包资源**　关闭测试窗口后执行以下命令。构建程序拒绝覆盖已有的 `dist\WorldBuilder`。

```powershell
& $Py "$Src\tools\build_desktop.py"
if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
$Exe = Join-Path $Src 'dist\WorldBuilder\WorldBuilder.exe'
$Proc = Start-Process -FilePath $Exe -ArgumentList '--self-test --data-dir packaged-test' -WorkingDirectory $Lab -PassThru -Wait
if ($Proc.ExitCode -ne 0) { throw 'Packaged self-test failed' }
Get-Content "$Lab\packaged-test\self-test.json" -Encoding UTF8 -Raw | ConvertFrom-Json
```

应同时得到 `dist\WorldBuilder-0.1.0-win-x64.zip` 和 `dist\build-info.json`。分发测试须复制整个目录或 ZIP，不能只复制 EXE。自检走服务回放路径，仍需在独立 Windows 用户环境实际打开窗口。安装版封装属于第 8 节的新工作。

<a id="blender"></a>

## 4. Blender 程序化建模

**建议版本**　[Blender 4.5.18 LTS，Windows x64](https://download.blender.org/release/Blender4.5/)，安装包 `blender-4.5.18-windows-x64.msi` 或同版本 ZIP。按[官方 SHA-256 清单](https://download.blender.org/release/Blender4.5/blender-4.5.18.sha256)核对文件。应用使用单独的 Blender 进程，其内置 Python 与工作台的虚拟环境分别管理，无需在工作台安装 bpy。

安装后按实际位置设置下列变量。此检查清空的只是本次新启动进程中的出厂场景，创建边长 1 m 的立方体并写出 GLB。重复运行会改写同一实验目录的测试文件。

```powershell
$Blender = Join-Path $env:ProgramFiles 'Blender Foundation\Blender 4.5\blender.exe'
& $Blender --version
$env:WB_CUBE = Join-Path $Lab 'cube-1m.glb'
$Code = "import bpy,os,sys; print(sys.version); bpy.ops.wm.read_factory_settings(use_empty=True); bpy.context.scene.unit_settings.system='METRIC'; bpy.ops.mesh.primitive_cube_add(size=1); r=bpy.ops.export_scene.gltf(filepath=os.environ['WB_CUBE'],export_format='GLB'); assert 'FINISHED' in r"
& $Blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python-expr $Code
if ($LASTEXITCODE -ne 0) { throw 'Blender export failed' }
& $Py -c "from pathlib import Path; import sys,struct; b=Path(sys.argv[1]).read_bytes(); assert struct.unpack_from('<4sII',b)==(b'glTF',2,len(b)); print('GLB header OK')" $env:WB_CUBE
```

成功标准为进程正常退出、输出内置 Python 版本、生成文件且 GLB 头校验通过。可在第 6 节使用同一立方体检查尺度。以上参数只用于可信测试代码，不能替代自动生成程序所需的文件、网络、权限及资源隔离。未安装 Blender 时仍可运行第 2 节。

<a id="model"></a>

## 5. DeepSeek 官方 API

仅在真实模型测试时使用。先在[开放平台](https://platform.deepseek.com/)创建测试密钥，检查可用额度，核对[官方模型与价格](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/)。接口及价格可能变更，每轮保存测试日期、实际模型标识和用量，不在仓库固定密钥或历史价格。

| 配置 | 建议值 |
|---|---|
| [服务地址与模型](https://api-docs.deepseek.com/zh-cn/) | OpenAI 兼容根地址 `https://api.deepseek.com`。初次实验建议选择 `deepseek-flash`，实际以账户可用模型为准 |
| [模型列表](https://api-docs.deepseek.com/zh-cn/api/list-models/) | `GET /models`，只用于验证服务和鉴权。列表可读不代表推理、图像或工具调用已通过 |
| [对话请求](https://api-docs.deepseek.com/zh-cn/api/create-chat-completion/) | 归档配置需完整地址 `https://api.deepseek.com/chat/completions`，协议 `chat_completions`、回复 `json_object`、输出限制字段 `max_tokens` |
| 凭据边界 | 新版按规约使用 Windows 凭据管理器。归档命令行读取进程环境变量 `WORLD_BUILDER_API_KEY`，不能将密钥写入项目、日志或配置示例 |

**可选的鉴权检查**　以下命令只访问官方模型列表，不上传场景、不调用生成接口。密钥通过隐藏输入读取，不写入终端命令历史。只在本人可信终端运行。

```powershell
& $Py -c "import getpass,json,urllib.request as u; k=getpass.getpass('API key: '); req=u.Request('https://api.deepseek.com/models',headers={'Authorization':'Bearer '+k}); print([m['id'] for m in json.load(u.urlopen(req,timeout=20))['data']])"
```

**后续联调**　先用无项目内容的短请求核对模型与用量，再测一次工具失败、修正及复验。接入归档时复制 `$Src\config\agents.example.json` 至实验目录，替换 endpoint、model、stage_models 中 A–F 的全部占位值，并按上表修改 token_parameter。显式限制调用次数、并发和重试后再进行付费实验。0.1.0 只接受单条文本 JSON 回复，不处理模型原生工具请求。完整的工具往返、视觉能力、自动价格更新与预算限制应由新版分别验收，详见 [Agent 配置设计](./design/04-agent-config.md)。

<a id="unity"></a>

## 6. Unity 静态模型导入

| 工具 | 测试基线 | 设置 |
|---|---|---|
| [Unity Hub](https://unity.com/download) | 使用支持下列 Editor 的正式版，记录实际 Hub 版本 | 登录并激活适用的编辑器许可，创建独立空白测试工程 |
| [Unity Editor](https://unity.com/releases/editor/whats-new/6000.3.24f1) | **6000.3.24f1** | 从版本归档安装，选择 Universal 3D 模板。仅在编辑器内导入时不要求安装移动端、IL2CPP 或外部 C# IDE |
| [Universal Render Pipeline](https://docs.unity3d.com/Packages/com.unity.render-pipelines.universal@17.3/manual/index.html) | `com.unity.render-pipelines.universal` 17.3.0 | 核对项目实际图形管线和包版本 |
| [Unity glTFast](https://docs.unity3d.com/Packages/com.unity.cloud.gltfast@6.20/manual/installation.html) | `com.unity.cloud.gltfast` **6.20.0** | 在 Package Manager 按包名和版本安装，避免其他插件争用 .glb 导入器 |

1. 建立测试工程，确认包解析成功且 Console 没有编译错误，保存 `Packages/manifest.json` 和 `Packages/packages-lock.json` 中的实际版本。
2. 按[编辑器导入说明](https://docs.unity3d.com/Packages/com.unity.cloud.gltfast@6.20/manual/ImportEditor.html)将 `$Run\scene\unity\scene.glb` 或仓库的[街屋 GLB](../previous/04-evidence/street-house/street_house.glb)复制到工程的 `Assets/WBTest`，把导入的模型拖入空场景。
3. 检查层级、方向、模型边界、材质及纹理。若做过 Blender 测试，额外导入立方体，保持根缩放为 1，检查三轴尺寸各约 1 个 Unity 单位。保存场景并重新打开。
4. 记录源文件、Editor 与导入器版本、Console 提示、截图和重开结果。旧街屋 GLB 含 143 个节点和 143 个网格。旧验证中的碰撞体由独立脚本补充，不能据此要求单独导入 GLB 后自动获得碰撞或行走能力。

Editor 和包版本沿用历史复现实验组合。可比对[旧验证记录](../previous/04-evidence/street-house/unity-build-validation.json)和提交 `ac06cf9` 内的 `adapters/unity/sample_project/Packages/manifest.json`。旧 ZIP 未提供可直接打开的完整 Unity 工程。

<a id="minecraft"></a>

## 7. Minecraft Java 版与 WorldEdit

建立独立安装配置并指定新游戏目录，仅对空白测试世界操作。首期导出格式为 [Sponge Schematic v3](https://github.com/SpongePowered/Schematic-Specification/blob/master/versions/schematic-3.md)，文件扩展名为 `.schem`。本地单人测试无需额外部署服务端。

| 组件 | 测试版本 | 用途和放置位置 |
|---|---|---|
| [Minecraft Launcher](https://www.minecraft.net/en-us/download) 与 [Java Edition](https://www.minecraft.net/en-us/article/minecraft-java-edition-1-21-11) | 游戏固定 **1.21.11**，启动器记录实装版本 | 使用拥有 Java 版访问权限的账户，先启动一次相同版本的原版客户端 |
| [Java 运行环境](https://docs.fabricmc.net/1.21.11/players/installing-java/windows) | Java **21** x64 | 优先使用启动器为该版本选择的运行时。自定义路径可选 Temurin 21 x64。用游戏 F3 或日志核对实际 Java，系统的 java 命令可能指向另一版本 |
| [Fabric Installer](https://fabricmc.net/use/installer/) | 参考 1.1.2 | 在客户端模式下选择 Minecraft 1.21.11 和对应的 Fabric Loader |
| [Fabric Loader](https://meta.fabricmc.net/v2/versions/loader/1.21.11/0.19.5) | **0.19.5** | 与仓库[街屋测试记录](../previous/04-evidence/street-house/minecraft-target-validation.json)一致。此处为历史复现版本，若安装器隐藏旧版本需展开全部版本 |
| [WorldEdit](https://modrinth.com/plugin/worldedit/version/SDczInMa) | **7.3.19**，`worldedit-mod-7.3.19.jar` | 选适配 1.21.11 的 Fabric 模组文件，放入该实例的 `mods` 目录。不要使用 Bukkit 插件包 |
| [Fabric API](https://modrinth.com/mod/fabric-api/version/aBAd8A8F) | 可选 0.141.7+1.21.11 | 按[WorldEdit 7.3 安装说明](https://worldedit.enginehub.org/en/7.3.19/install/)，此版本组合测试 WorldEdit 本身无需额外安装。其他模组明确要求时再添加 |

1. 选择新建的 Fabric 配置启动，检查实例目录的 `logs/latest.log`，确认游戏、加载器及 WorldEdit 的版本。新建允许命令的单人超平坦测试世界。
2. 复制[街屋样例](../previous/04-evidence/street-house/street_house.schem)至该实例的 `config/worldedit/schematics/street_house.schem`。若目录不存在则创建。也可使用离线脚本导出的文件，但须对应修改命令中的文件名。
3. 按[剪贴板说明](https://worldedit.enginehub.org/en/7.3.19/usage/clipboard/)执行以下命令。先确认站位和空白区域，最后一条命令会写入当前测试世界。

```text
//schem list
//schem load street_house
//paste
```

4. 检查入口、台阶、朝向、方块材质并保存重开。旧街屋样例的尺寸为 20 × 12 × 18 格（宽 × 高 × 长），DataVersion 为 4671，历史记录中有 1,571 个非空气方块。实际变更数量受粘贴前地形影响。此数值不适用于 `agent_0_-1.schem`。
5. 若找不到文件，先核对当前实例的游戏目录。若命令不存在，核对 Fabric 配置、模组加载日志及世界权限。禁止使用个人存档作为粘贴测试场。

<a id="next"></a>

## 8. 新版开发工具与选择边界

下表是设计草案 0.2 的候选工具，尚未成为新版工程依赖。只在开始对应模块时引入并锁定实际版本。当前归档可以独立运行，开发机无需同时安装全部候选组件。

| 模块 | 候选工具与版本 | 接入前应验证 |
|---|---|---|
| Web 工作台及三维预览 | [Node.js 24.24.0 LTS](https://nodejs.org/en/download)、随附 npm、[Vite 8.4.4](https://www.npmjs.com/package/vite/v/8.4.4)、[Three.js 0.187.0](https://www.npmjs.com/package/three/v/0.187.0) | 采用前端构建流程时再装。在新前端工程固定依赖及锁文件，测试 WebView2 下加载本地 GLB、选择和漫游。当前根目录没有 package.json |
| 知识库与检索 | SQLite 3.x、[pypdf 7.4.0](https://pypi.org/project/pypdf/7.4.0/)、[python-docx 1.2.0](https://pypi.org/project/python-docx/1.2.0/)、[Pillow 13.0.0](https://pypi.org/project/pillow/13.0.0/) | 测试中文资料与图片、检查 SQLite 是否支持 FTS5。扫描件识别和图像理解需单独评估。项目联网搜索还需明确可用来源与授权，首期本地检索不要求独立向量库 |
| 凭据和资源管理 | Windows 凭据管理器、[keyring 25.7.0](https://pypi.org/project/keyring/25.7.0/)、[psutil 7.2.2](https://pypi.org/project/psutil/7.2.2/) | 验证实际使用 Windows 安全后端、日志脱敏和进程回收。GPU 指标另测对应驱动接口 |
| 安装版和便携版 | PyInstaller 6.22.3、[Inno Setup 7.1.1](https://jrsoftware.org/isdl.php) 作为安装器候选 | 新增安装配置后，分别测试安装、卸载保留项目及便携版无 Python 环境启动。归档只包含便携版构建脚本 |
| 自动化与发布前检查 | pytest 8.4.2、JSON Schema Draft 2020-12、Git 2.x | 覆盖任务取消、资源不足、输入权限、模型超时、WIR 恢复及格式回归。新版本需建立自己的测试样例与发布清单 |

本地几何工具、MAS 调度、外部检索、程序隔离、MCP 接口及 WIR 适配器属于项目实现工作。安装软件本身不能提供这些能力。预编译依赖可用时无需额外安装 C++ 构建工具。若必须编译本地扩展，按实际包要求补充 MSVC 工具集和 Windows SDK。

## 9. 环境验收与排错

**本次核验记录（2026-12-16）**

| 项目 | 结果与适用范围 |
|---|---|
| macOS arm64，CPython 3.13.17，SQLite 3.53.1 | 0.1.0 归档的快速检查通过 58 项，全套回归通过 246 项，快速检查包含在全套用例中。两次均完成离线生成、双平台文件检查和桌面服务回放 |
| Windows x64，CPython 3.13.17 | 已按目标平台解析 25 项依赖。仍需在 Windows 上安装、打开实际窗口、构建便携版并验证打包后的程序 |
| 独立工具与外部服务 | Blender 建模、Unity 导入、Minecraft 粘贴和 DeepSeek 真实请求未在本次核验中执行。分别按第 4 至 7 节留存结果 |

| 现象 | 优先核对 |
|---|---|
| Python 版本不符或找不到包 | `py -0p`、`& $Py -m pip --version`、`& $Py -m pip check`，确认正在使用同一虚拟环境 |
| 安装时提示 proxy-tools 没有 wheel | 归档依赖 proxy-tools 0.1.0，可由 pip 从源发行包构建。检查企业镜像和仅允许二进制包的策略，使用获准来源 |
| 桌面自检通过但窗口打不开 | 检查 WebView2、.NET Framework、pythonnet 和 `$Lab\window-data\desktop.log`，服务自检不会创建窗口 |
| 测试报缺少 city-first.worldpkg 或 wir.json | 回到第 2.3 节，从指定 Git 提交补齐测试数据，勿用空文件替代 |
| 旧版检查成功，但没有新版功能 | 检查运行的目录和版本。归档验证的是 0.1.0，后续实现依据 [设计总览](./design/README.md) 和现行需求 |

**建议保存的实验记录**　测试日期、源码提交、清单版本、操作系统、CPU、内存、GPU 与驱动、Python 和 SQLite 实际版本、依赖清单、模型或离线模式、Blender 版本、Unity 工程包版本、游戏实例版本、输入文件校验值、运行结果及未测项。禁止记录密钥。可在安装完成后执行以下命令保存本机依赖快照。

```powershell
& $Py -m pip freeze | Set-Content -Encoding UTF8 "$Lab\installed-packages.txt"
Get-FileHash "$Run\scene\scene.worldpkg" -Algorithm SHA256
Get-FileHash "$Run\scene\unity\scene.glb" -Algorithm SHA256
Get-FileHash "$Run\scene\minecraft\agent_0_-1.schem" -Algorithm SHA256
```

**判定范围**　WIR 是世界源数据。新版约定采用米、弧度和右手坐标系，X 向东、Y 向北、Z 向上。平台坐标与尺度以各自转换清单为准。规约规定的文件自动验证仅限格式、结构和可解析性。实际平台导入、重开及通行另记人工结果，不与文件生成状态合并。
