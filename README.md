# World Builder

World Builder 是面向 Windows 的多代理三维场景工作台。用户用自然语言说明要建造的空间，工作台生成可检查、可继续修改的场景。当前课程分支为 `simplification4class`，应用版本 **C2.15**。

[快速启动](#快速启动) · [使用指南](#使用指南) · [文件树](#文件树) · [版本更新手册](#版本更新手册) · [待解决问题](#待解决问题) · [历史版本与使用示例](HISTORY.md)

## 系统介绍

A 整理需求并提交方案供用户确认。B、C、D 负责场地、设计规则与空间规划，E 按区域或对象执行建造。支持视觉复查的流程由 Q 比较画面，F 根据证据复核交付。各生成流程启用的角色和工具有所不同。

项目源文件为 **WIR-C2**。坐标采用右手系，X 东、Y 北、Z 上，长度用米，角度用弧度。GLB 2.0 是导出适配器生成的静态派生文件，采用米制、右手 Y 向上。编辑和重开请保留 WIR 项目。当前主要生成静态空间、网格、材质和部分可编辑室内，不提供交通、水流或人物行为模拟。

## 快速启动

使用 Windows 11 x64，安装 WebView2 Evergreen 和 .NET Framework 4.8.1。

- **便携版**　完整解压发布包，保留同目录的 `_internal`，运行 `WorldBuilder-C2.15.exe`。重复打包时文件名可能带时间戳。便携版不含 Blender 和个人密钥。
- **源码版**　安装 Python 3.13 x64、Node.js 24 和 npm。首次联网双击 [Start.cmd](Start.cmd)，或在项目根目录用 PowerShell 执行以下命令。开发者按下列方式安装测试与打包依赖。

```powershell
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
npm.cmd ci
npm.cmd run build
& .\.venv\Scripts\python.exe .\launcher.py
```

已有环境可直接执行最后一行。切换分支或拉取更新后重新安装变更的依赖，前端变更后务必运行 `npm.cmd run build`。检查窗口标题与 [版本常量](wb/__init__.py) 一致。初次启动会复制研究室示例到本机应用数据目录。

## 使用指南

以下截图来自同一次研究室项目操作。

1. **打开或新建项目**　单击左上角项目名。可先离线打开 [研究室](examples/lab/scene.wir.json)，或浏览 [离线 3D 展示](showcases/Explore.html)。测试时使用项目副本。复制、归档和交接请保留整个目录，尤其是 `scene.wir.json`、`assets` 和 `library`。

   ![项目菜单中的打开 WIR、研究室离线示例和新建项目入口](examples/evidence/guide/01-project.png)

2. **配置创作环境**　在“配置”中填写 DeepSeek 模型与密钥，确认允许发送后保存并检测。密钥存于 Windows 凭据管理器。重启后重新检测。精细建筑需另装 Blender 4.5，选择 `blender.exe` 并检测 1 m 标尺。模型调用可能计费，视觉复查可能发送场景图。只授权可外发的内容，按需启用资料引用与公开检索。

   ![本机配置中的 DeepSeek 连接和 Blender 标尺检测入口](examples/evidence/guide/02-config.png)

3. **生成整场**　在底部输入需求，也可以点击“研究室”填入示例。核对 A 提交的尺寸、数量、方位和建造范围。可以直接修改或用自然语言要求重拟，复核后确认。若提示工具无法容纳尺寸，先核对对象用途与工具，再确定是否调整方案。

   ![生成研究室之前的确认要求窗口](examples/evidence/guide/03-generate.png)

4. **检查与保存**　在“任务记录”查看阶段、失败原因和用量。对比“正式”和“候选”，检查地形、道路、建筑、遮挡与缺件。只有“接受并保存”才更新正式项目。中断时先检查现有候选，按界面提供的选项局部重试或放弃。

   ![研究室候选预览及接受并保存按钮](examples/evidence/guide/04-review.png)

5. **局部修改**　在对象树或画面选择对象，切换到“修改选中对象”。例如选择黄铜环灯后输入“只把环形吊灯的中心线半径改为 0.34 米”。核对涉及的对象再接受。可修改范围取决于原型和构件绑定，普通网格不一定支持逐层编辑。

   ![选中黄铜环灯并输入半径修改指令](examples/evidence/guide/05-edit.png)

6. **导出与验收**　保存后重开项目，再导出 GLB。检查导出报告、单位、朝向和材质。平台文件不包含完整代理任务与编辑信息。参见 [验收记录](ACCEPTANCE.md)。

   ![GLB 导出后的文件读回通过报告](examples/evidence/guide/06-export.png)


## 文件树

```text
world_builder/
├── launcher.py / Start.cmd    桌面入口与首次启动
├── wb/                        Python 后端
│   ├── app.py / tasks.py      工作台接口、任务调度和报告
│   ├── creation.py            生成入口与方案核对
│   ├── composition/           组合场景、布局、任务恢复
│   ├── urban/ / parametric/   城镇与参数化建造
│   ├── architecture.py        建筑外廓、层高和开间
│   ├── components.py          构件树与网格绑定
│   └── project.py / export.py WIR 项目和平台导出
├── ui/                        工作台界面与三维预览
├── tests/                     自动回归测试
├── examples/ / showcases/     验收场景、项目资产和离线展示
├── spec/                      需求规约、分析、设计与文档生成工具
├── tools/                     窗口检查与便携版打包
└── dist/                      本机构建输出，不提交 Git
```

## 版本更新手册

1. **确定范围**　从远端课程分支 `origin/simplification4class` 新建工作分支。先读 [工程约定](AGENTS.md) 和 [设计索引](spec/design/README.md)。记录复现条件、预期、实测和不支持的边界，避免以提示词匹配替代能力修复。

   以下以 `codex/improve-export` 为例。请换成能说明自己任务的分支名。

   ```powershell
   git fetch origin
   git switch -c codex/improve-export origin/simplification4class
   ```
2. **统一版本**　应用版本只在 [wb/__init__.py](wb/__init__.py) 的 `VERSION` 定义。下一次增量从 C2.16 开始。窗口标题、任务报告和打包脚本共用该值。同步更新本页当前版本、启动文件名、设计索引和四份规约修订表，历史记录保留原号。只有数据契约变化才调整 WIR、工具或适配器版本并补迁移测试。
3. **验证代码**　更新依赖并构建前端。执行下列检查，核对失败用例。对生成逻辑另用已配置的 DeepSeek 实测至少一个历史失败案例和一个未见题材，记录原文、工具路线、失败阶段、实际渲染与重开结果。把“生成成功”和“题材达标”分开记录。

```powershell
& .\.venv\Scripts\ruff.exe check wb tests
& .\.venv\Scripts\python.exe -m pytest -q
npm.cmd run build
```

4. **发布文档**　先编辑两份 [需求规约](spec/requirement_spec.md) 与 [需求分析](spec/requirement_analysis_spec.md)，以及 [概要设计](spec/design/outline_design_spec.md) 与 [详细设计](spec/design/detailed_design_spec.md)。同步受影响的专题设计和 [工具清单](spec/tool_list.md)。安装文档依赖，按本机 Chrome 位置调整路径。确认四份 HTML 和 PDF 更新，输出的 overflows 为空。

```powershell
& .\.venv\Scripts\python.exe -m pip install markdown-it-py Pillow
npm.cmd install --no-save --package-lock=false playwright-core
$env:CHROME = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
& .\.venv\Scripts\python.exe spec/tools/docs/publish.py
node spec/tools/docs/print.cjs
```

5. **打包并复测**　执行下列命令。脚本生成可运行目录并启动窗口冒烟检查。查看该目录的 `smoke.log`，从完整目录生成 ZIP，解压到空目录再次启动，检查离线示例、版本、保存重开与导出。需要随包分发文档和外部示例时，在压缩前补入副本。记录 ZIP 的 SHA256。

```powershell
& .\tools\package.ps1
# 将下面的目录名替换为本次实际构建名，重复打包时包括时间戳
$name = 'WorldBuilder-C2.15'
Compress-Archive -LiteralPath ".\dist\$name" -DestinationPath ".\dist\$name-win64.zip"
Get-FileHash ".\dist\$name-win64.zip" -Algorithm SHA256
```

6. **推送、提 PR 与交接**　用 `git status --short` 和 `git diff --cached --stat` 核对提交范围。提交源码、测试、必要示例和文档。密钥、本机配置、个人项目、临时日志和便携包留在仓库外。提交后首次推送工作分支。

   ```powershell
   git push -u origin codex/improve-export
   ```

   在 GitHub 原仓库选择 **Pull requests → New pull request**，按下表选择分支。

   | 选项 | 怎么选 |
   |---|---|
   | `base`（合并目标） | 原仓库的 `simplification4class`。提交前检查 GitHub 的默认选择。 |
   | `compare`（改动来源） | 自己推送的工作分支，例如 `codex/improve-export`。 |

   如果只有原仓库的读权限，先 Fork 并克隆自己的 Fork。将原仓库添加为 `upstream`，用 `git fetch upstream` 获取最新分支，从 `upstream/simplification4class` 创建工作分支，再推送到自己的 Fork（`origin`）。创建 PR 时选择 **compare across forks**，`base` 仍选原仓库的 `simplification4class`，`compare` 选自己 Fork 的工作分支。

   在 PR 中写明版本、改动范围、验收结果、已知问题和便携包位置（如有）。评审后继续向同一工作分支推送，GitHub 会更新原 PR。

## 待解决问题

当前没有自动续做任务。C2.13 的 20 条首测中，9 条可保存重开，2 条在最终复核被拒收，9 条中途失败。该结果用于定位问题，不代表当前版本通过率。C2.14–C2.15 处理局部参数可行性与早期校验。以下问题留给团队排期。

| 优先级 | 方向 | 验收建议 |
|---|---|---|
| P0 | 语义分流 | 同义改写、混合尺度和无类别词输入能选中合适流程，避免相同指令落入无关预设城镇。 |
| P0 | 建筑与独立构筑物 | 按跨度、支撑、接口和用途建造桥、城门、引水渠等，验证跨区连接与净空。 |
| P0 | 场地和道路 | 根据交通及产业需求决定是否铺路。验证无路场景、浮动平台和连续坡地，比较不同题材的布局重复度。 |
| P1 | 分层知识落地 | 追踪检索来源、分区技能、建筑规则到实际几何的对应关系，验证缺资料和离线情况。 |
| P1 | 自主建模 | 扩展代理可用几何与组合方式，比较陌生建筑的轮廓、结构、材质和连接关系。 |
| P1 | 跨阶段视觉纠错 | 允许画面复核退回地形、道路或责任区，保留成功分支，展示同视角修订前后差异。 |
| P1 | 语义验收 | 分别核对时代、产业、空间关系、显式要求和排除项。区分用户要求和代理自拟细节，防止误拒收。 |

另需跟进不可行方案的跨阶段重排与跨进程断点恢复。目前仅支持运行中的有限重试及部分替代方案。详见 [通用建造记录](MAS_GENERAL.md) 和 [前六项记录](MAS_TASKS.md)。记录中的 `.lab` 路径为原开发机证据，不随仓库分发。
