# World Builder 课程版构建与测试工具清单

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
