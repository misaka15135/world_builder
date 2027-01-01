# World Builder

**[C2.122](wb/__init__.py)** · World Builder 是一款多智能体三维场景工作台。用自然语言描述场景，确认布局后即可查看生成的建筑、楼层和构件。你可以选中对象继续修改，再从同一份 WIR 源工程导出 GLB、OBJ、Unity 语义装配包或 Minecraft Java `.schem`。

[快速启动](#快速启动) · [使用指南](#使用指南) · [工作室部署](#工作室部署) · [工程与导出](#工程与导出) · [验收与限制](#验收与限制) · [开发与测试](#开发与测试) · [四册规约](spec/edition/README.md)

## 系统介绍

工作台通过 HTTP v2 调用用户管理、项目管理、场景创作和资源管理四个子系统。[个人版接口](spec/openapi.json)和[工作室接口](spec/studio/openapi.json)共用场景创作流程，工作室另提供成员登录、项目交接和文件传输。

![学校生成实测全景，南侧校门通过步道连接教学区和运动场](spec/reviews/C2.121-UC04/school-overview.png)

> **“帮我设计一所学校。”** 在这次[真实模型验收](spec/reviews/C2.121-UC04/results.json)中，用户先确认规模，再确认布局。系统在 193 × 144 m 的场地上建成 7 栋建筑、2 处运动场地和 9 条步道。[查看校门近景](spec/reviews/C2.121-UC04/school-entry.png)

## 快速启动

| 使用场景 | 启动方式 | 数据位置 |
| --- | --- | --- |
| 个人桌面 | 双击 [Start.cmd](Start.cmd) | 本机配置和示例默认保存在 `%LOCALAPPDATA%\WorldBuilderC2` |
| 个人浏览器 | 在仓库根目录运行 `.\Start.cmd --browser` | 与个人桌面共用数据，仅限本机访问 |
| 团队协作 | 管理员[启动工作室](#工作室部署)，成员用支持 WebGL 2 的浏览器登录 | 主机统一保存项目和资源，默认目录为 `%LOCALAPPDATA%\WorldBuilderStudio` |

**从源码启动个人版**　使用 Windows 11 x64、Python 3.13 x64、Node.js 24 和 npm。桌面窗口还需 WebView2 Evergreen 和 .NET Framework 4.8.1。首次启动需联网安装依赖。`Start.cmd` 会按需创建 `.venv`、安装依赖，每次启动前重新构建前端。个人浏览器模式下，在启动终端按 `Ctrl+C` 停止服务。

**使用便携版**　完整解压桌面包，保留同目录的 `_internal`，运行 `WorldBuilder-C2.121.exe`，重复构建的文件名可能带时间戳。便携包无需另装 Python 或 Node.js。工作室服务端使用独立的 [Studio-1 安装包](spec/studio/operations.md)。

### 先离线试用

内置 [33 个示例](wb/application/projects.py)。**浏览示例和导出已有正式稿都无需模型密钥或 Blender。**

打开左上角项目菜单，选择“研究室示例”。在左侧“场景层级”中搜索“黄铜环灯”，选中一盏灯，按 `F` 聚焦，查看右侧的尺寸和材质。按 `R` 回到全景，再从右上角导出 GLB。

![研究室工作台，左侧选中黄铜环灯，右侧显示构件参数和当前材质](spec/edition/screens/editor.png)

想看多层空间，可以打开“旧厂 · 设计学院”或“海岸 · 临海宿舍”，从“传送到地标”进入“已建室内”，再切换楼层。底部的“场景示例”只会填入提示词，方便改写后提交。

## 使用指南

### 配置模型和资源

1. 在“配置”中填写服务域名、模型名和自己的 API 密钥。默认使用 DeepSeek。其他服务需支持 HTTPS、`/v1/chat/completions` 和结构化 JSON 输出。域名只填主机名，例如 `api.deepseek.com`。
2. 核对外发范围，再点“保存并检测连接”。**每次检测会发送两次合成请求，可能计费。** 通过检测后，授权发送创作所需的文字和工具结果。图像复查、资料摘录和公开网页检索分别控制。重启服务后需重新检测。
3. 精细建筑、新规格环灯和样件试做还需 Blender 4.5。个人版选择 `blender.exe` 并通过 1 m 标尺检测，工作室由管理员在主机配置。
4. 需要参考资料时，在“知识与技能”中导入 UTF-8 编码的 TXT 或 Markdown，按需勾选“允许向模型引用”。可先试做样件验证技能，再在“资产库”登记可复用资产。外接只读库时选择含 `library/assetlib-v1/catalog.json` 的根目录，采用的资产会复制到项目中。

### 从一句话到正式稿

1. **确认方案。** 新建项目，选择“生成整场”，输入“帮我设计一所学校”。智能体 A 会整理需求。核对地块尺寸、校门方位和建筑数量，有偏差就修改方案或请 A 重拟，再确认布局。
2. **查看建造过程。** 打开“任务记录”查看进度、失败原因和用量。B、C、D 分别处理场地、设计规则和空间规划，E 按区域或对象建造，F 根据证据复核。启用视觉复查的流程还会由 Q 比较画面。具体分工随任务变化。
3. **尝试局部修改。** 在场景树中选择教学楼，用“修改选中对象”提出“只把屋顶改成深蓝色，保留入口雨篷的原色”。也可以用“按描述修改”定位对象。遇到多个匹配项时，根据画面标记确认目标。
4. **核对后保存。** 切换“正式”和“候选”，在“差异与检查”中核对目标和相邻构件。可以继续修改、撤回上次修改，或放弃整个候选。只有“接受并保存”会更新正式稿。保存后重开项目，再[导出交付文件](#工程与导出)。

任务中断时，先查“任务记录”、候选和正式版本。若出现恢复提示，可复用已通过检查的提案。恢复后仍需核对方案并手动保存。更多操作见[桌面手册](spec/process/delivery.md)。

## 工作室部署

工作室在一台 Windows 主机上运行。成员通过浏览器访问，共享项目、资料、技能和资产。模型请求由主机发出，密钥保存在服务运行身份的 Windows 凭据管理器中，按成员和服务域名隔离。工作室不会自动读取个人版项目。

### 本机试用

先在仓库根目录完成[源码环境准备](#源码环境准备)。在 PowerShell 中指定独立的试用目录。首次运行时，在服务停止的状态下创建账号，按提示输入两次密码，长度为 12 至 256 个字符。

```powershell
$Root = Join-Path $env:LOCALAPPDATA 'WorldBuilderStudio-Trial'
.\tools\Start-Studio.ps1 -DataRoot $Root -Action add-user -Username Lin
.\tools\Start-Studio.ps1 -DataRoot $Root -Action add-user -Username Zhou
.\tools\Start-Studio.ps1 -DataRoot $Root
```

打开 <http://127.0.0.1:8443/> 登录。再次启动只需指定相同的 `$Root` 并运行最后一行。使用便携服务端时，将账号命令换为 `.\WorldBuilderStudio.exe --root $Root add-user Lin`，启动命令为 `.\WorldBuilderStudio.exe --root $Root serve`。

### 局域网访问

先按 `Ctrl+C` 停止本机试用服务。将示例 IP 和路径换成主机的实际值，证书须与访问地址匹配且受客户端信任，主机需提供 PEM 证书链和对应私钥。非回环地址必须启用 HTTPS。

```powershell
.\tools\Start-Studio.ps1 -DataRoot $Root -BindAddress 192.168.1.50 -Cert D:\WB-TLS\chain.pem -Key D:\WB-TLS\studio.key
```

按上例，成员访问 `https://192.168.1.50:8443/`。使用域名时增加 `-PublicName` 并按证书上的域名访问。主机可用 `-Blender` 指定建模程序，用 `-Assets` 指定只读库。默认允许 `api.deepseek.com` 和 `api.openai.com`，其他兼容域名通过 `-AllowModel` 添加。

**编辑交接**　同一项目同时只允许一人编辑。其他成员可查看和下载正式稿，或编辑其他项目。交接前结束任务，保存或放弃候选，在账号窗口点“释放编辑权”。直接关页不会立即释放编辑权，主动退出会停止任务并放弃未保存的候选。

**备份与迁移**　停服后复制完整数据根目录，另行保管证书和启动配置。系统凭据不会随目录迁移。换机后核对服务身份、模型连接和资源路径，再验证原工程能否重开、编辑和导出。详见[工作室安装、交接与维护](spec/studio/operations.md)。

## 工程与导出

**WIR-C2 是可继续编辑的源工程。** GLB 和 OBJ 都由正式稿导出。要交付当前候选，先“接受并保存”。

| 格式 | 单位与右手坐标系 | 保留的内容与用途 |
| --- | --- | --- |
| WIR-C2 | 米、弧度，X 东、Y 北、Z 上 | 场景层级、构件信息和引用资产，用于重开、修改和再次导出 |
| GLB 2.0 | 米，Y 上、−Z 北 | 静态网格、层级、PBR 材质和受支持的贴图，适合用 Unity glTFast 或 Blender 导入 |
| Unity 语义装配包 (`.zip`) | 米，Y 上、−Z 北 | 包含 `scene.glb`、`scene.semantics.json`（房间/碰撞/导航/地标/冲突占位与稳定 `objectId`）及 `Editor/WorldBuilderAutoSetup.cs`（一键挂碰撞与按 `objectId` 非破坏性增量同步） |
| Minecraft Sponge v3 (`.schem`) | 默认 1 m = 1 方块，Y 上、+Z 南 | 标准 Gzipped NBT 建筑文件，含方块调色板映射、体素化净空检测与按 `objectId` 反查的损失报告 |
| OBJ-1 | 米，X 东、Y 北、Z 上 | 顶点已变换到世界坐标，只含三角几何，无材质、图片和层级 |

- **个人版**　在“导出”中选择 GLB 或 OBJ，点击“选择输出目录”。交接源工程时复制整个项目目录，保留 `scene.wir.json`、`assets/` 和按需生成的 `library/`、`tasks/`。交接前检查资料和任务记录的共享范围。
- **工作室**　平台文件使用“导出并下载”。要继续编辑，选择“下载 WIR 源项目（ZIP）”。在项目列表点“导入 WIR 包”会创建新条目，上传上限 256 MiB，解压后上限 512 MiB。
- **个人版迁入工作室**　将 `scene.wir.json` 放在 ZIP 根目录，按原相对路径放入清单引用的 `assets/` 文件。导入时会检查文件集合，多余的历史资产、任务记录或外层项目文件夹都会导致校验失败。请另行保留完整源目录。

## 验收与限制

| C2.121 / C2.122 实测 | 结果与边界 |
| --- | --- |
| [C2.122 容错状态机故障注入 PoC](spec/reviews/C2.122-resilience-poc.json) | 4 组典型级联故障（占地溢出、水陆错位、振荡死循环、不可解局部冲突）对比显示：场景可用率由 0% 提升至 100%，无效模型调用由 40 次降至 3 次（−92.5%），对象保留率达 92.86%，且降级白模占位通过 `Manifold3D SceneCheck` 校验。 |
| [C2.122 双下游导出验证 PoC](spec/reviews/C2.122-downstream-poc.json) | 4 个内置 WIR 场景（研究室、景观、建筑、星港）全部通过 GLB / OBJ / Unity 语义包 / Minecraft `.schem` 读回校验，并精准反查出方块化后侵入通道的 `objectId` 与方块坐标。本机未安装 Minecraft/Unity 客户端，引擎实机导入以结构与脚本校验为界。 |
| [场景生成与 Unity 导入](spec/reviews/C2.121-修正与回归复核.md) | 学校和咖啡馆的 WIR 迁入后，重新导出的 GLB 与原文件逐字节一致。页首学校在 Unity 中导入、保存和重开后，145 个节点及 134 个网格实例的检查通过。入口步道已核对，穿门和室内通行仍需人工确认。 |
| [工作室迁移与局部修改](spec/reviews/C2.121-工作室迁移与浏览器实录.md) | Windows 主机与 VMware 浏览器客户端完成了停机恢复、继续编辑和重启读回。验收使用同一台物理主机上的虚拟网络，跨物理服务器部署仍需现场验证。另一次校园修改中，屋顶改色也影响了入口雨篷，智能体 F 在复核时驳回了该次修改。 |

当前面向静态空间，未模拟交通、水流或人物行为。可修改的范围取决于构件与网格的绑定。遇到库中缺少的专用设施，建议补充资料和资产，逐项检查用途、尺寸和实际落位。

## 开发与测试

### 源码环境准备

在仓库根目录打开 PowerShell，使用 Python 3.13 x64、Node.js 24 和 npm。以下命令同时准备运行、测试和打包依赖。

```powershell
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -c constraints-windows.txt -r requirements-dev.txt
npm.cmd ci
npm.cmd run build
```

单独启动个人版可运行 `& .\.venv\Scripts\python.exe -X utf8 -m wb`。拉取更新后按依赖变化重新安装，前端有改动时重新运行 `npm.cmd run build`。工作室也可以在启动时加 `-Build`。

### 检查与打包

| 目的 | 在仓库根目录运行 |
| --- | --- |
| 静态检查、接口与规约追踪、前端测试和 Python 快速回归 | `.\tools\quality.ps1 -Quick` |
| 完整自动化测试、界面与 Blender 检查，需 Chrome 和 Blender | `.\tools\quality.ps1 -Workers 8 -UI -Blender` |
| Unity 批处理导入、保存和重开，默认使用 Unity 6000.3.24f1 | `.\tools\unity.ps1 -Wir .\examples\experience\cafe\WIR` |
| 桌面打包与交付 | 先运行 `.\tools\package.ps1`，再按本轮输出目录运行 `.\tools\deliver.ps1 -Folder .\dist\WorldBuilder-C2.121` |
| 工作室打包与验收，需 Chrome 和 OpenSSL | 用 `& .\.venv\Scripts\python.exe -m` 依次运行 `tools.package_studio`、`tools.studio_host_check`、`tools.package_studio --archive` |

检查报告写入 `.lab/quality-*/`。发布四册文档时，按[规约生成说明](spec/edition/README.md)准备模板、Word 和 PlantUML，再给检查脚本加 `-Docs`。真实模型验收会产生外发请求，应事先确认数据范围和费用。

### 代码与文档

- **实现**　[工作台](ui/) · [工作室入口](wb/studio_server.py) · [HTTP 接口](wb/http/) · [四个应用服务](wb/application/) · [任务调度](wb/tasks.py) · [容错状态机](wb/resilience.py) · [WIR 项目](wb/project.py) · [GLB 导出](wb/export.py) · [Unity 语义包](wb/unity_bundle.py) · [Minecraft 导出](wb/minecraft.py) · [OBJ 导出](wb/obj.py)
- **期末交付**　[Assignment 3 最终提交包（Team 20）](docs/assignment3/Assignment3_Team20_Final_Submission.md) · [容错 PoC 脚本](tools/resilience_poc.py) · [双下游 PoC 脚本](tools/downstream_poc.py)
- **现行规约**　[需求规约](spec/edition/req.md) · [需求分析规约](spec/edition/analysis.md) · [概要设计规约](spec/edition/arch.md) · [详细设计规约](spec/edition/detail.md) · [迭代与验收追踪](spec/edition/plan.md)
- **维护**　[项目约定](AGENTS.md) · [自动化测试](tests/) · [维护手册](spec/process/maintenance.md) · [历史版本与复测提示](HISTORY.md)

本分支的合并目标为 `simplification4class`。修改 HTTP 契约后运行 `& .\.venv\Scripts\python.exe -m tools.api_contract`，核对路由和两份接口定义。提交前检查差异，排除个人项目、密钥、本机配置、日志和构建产物。
