# World Builder C2.121 工作室安装、交接与维护

**Windows x64 · Studio-1 · HTTP v2 · WIR-C2 · 2026-12-28**

一台主机运行工作室并保存数据，成员通过浏览器使用。所有成员都能查看正式项目和共享资源，每项目同时只允许一人编辑。先用两个测试账号完成本机试用，再配置受信任的 HTTPS 地址。登录、示例浏览、交班和静态交付均可离线验收。成员电脑无需安装 Python、Node.js 或 Blender，三维预览需要支持 WebGL 2 的浏览器。

## 1 选择安装方式

### 1.1 模式和目录

工作室与个人桌面程序分开启动。桌面 `Start.cmd --browser` 仅提供个人工作台。多人使用时选择下列一种工作室入口，并在相应程序目录打开 PowerShell。所有示例以同一 Windows 身份运行。不要把数据目录、证书私钥和个人凭据放进程序包。

省略 `--root` 或 `-DataRoot` 时，两种工作室入口均使用该身份的 `%LOCALAPPDATA%\WorldBuilderStudio`，不会自动导入个人桌面项目。下文使用独立试验目录。正式部署时另选受控目录并创建正式账号。每次重新打开终端都要重新指定正确的 `$Root`。

```powershell
$Root = Join-Path $env:LOCALAPPDATA 'WorldBuilderStudio-Trial'
```

### 1.2 便携服务端

使用 `WorldBuilder-C2.121-studio-win64.zip` 时，先比对发布方提供的 SHA-256，完整解压，保留 `_internal` 和 `spec`。在含 `WorldBuilderStudio.exe` 的目录运行以下命令。前两条仅在账号尚未创建时执行。

```powershell
.\WorldBuilderStudio.exe --root $Root add-user Lin
.\WorldBuilderStudio.exe --root $Root add-user Zhou
.\WorldBuilderStudio.exe --root $Root serve
```

便携包无需另装 Python 或 Node.js。`--root` 写在子命令前，网络和建模参数写在 `serve` 后。用 `.\WorldBuilderStudio.exe serve --help` 查看选项。启动后直接按第 2 节检查。

### 1.3 源码工作室

使用完整 C2.121 源码、Python 3.13 x64、Node.js 24 和 npm。在工程根目录逐条执行，出错时先处理失败步骤。首次安装需要可用的软件包来源。`requirements-dev.txt` 包含验收依赖，仅运行时可改为 `requirements.txt`。

```powershell
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -c constraints-windows.txt -r requirements-dev.txt
npm.cmd ci
npm.cmd run build
$Studio = (Resolve-Path -LiteralPath '.\tools\Start-Studio.ps1').Path
& $Studio -DataRoot $Root -Action add-user -Username Lin
& $Studio -DataRoot $Root -Action add-user -Username Zhou
& $Studio -DataRoot $Root
```

脚本使用 `.venv` 和 `ui\app.bundle.js`，前端更新后加 `-Build` 重新构建。若脚本无法执行，可将本册便携命令中的 `.\WorldBuilderStudio.exe` 替换成 `& .\.venv\Scripts\python.exe -X utf8 -m wb.studio_server`。启动脚本不会安装系统服务或修改防火墙与证书信任。

## 2 账号与本机试用

系统没有默认账号。首次启动前至少创建一名启用成员。用户名限 1 至 48 个字符，可用文字、数字、点、下划线和连字符，匹配时忽略大小写。按控制台提示输入两次密码，长度为 12 至 256 个字符。不要在命令参数、脚本或文档中写入密码。

保留启动窗口，核对输出的版本为 C2.121。在本机打开 `http://127.0.0.1:8443/`，应看到工作室登录页。回环 HTTP 仅用于本机试用，暂不填写真实模型密钥。端口冲突时用 `serve --port 18443` 或脚本参数 `-Port 18443`，访问时同步修改端口。在另一终端核对匿名服务信息。

```powershell
(Invoke-RestMethod -Uri 'http://127.0.0.1:8443/api/v2/session?info=true').data
```

预期 `studio` 为真，`hosts` 列出可用模型域名。登录后核对账号、示例和项目列表。按第 5 节在两个独立浏览器会话中试用。停机时在启动终端按 Ctrl+C 并等待进程退出。管理账号、切换监听地址或更换证书之前先停机。工作室独占数据目录，遇到占用提示应先查明运行中的实例，勿删除锁文件。

## 3 配置局域网

### 3.1 地址和证书

使用 `Get-NetIPAddress -AddressFamily IPv4` 核对服务器实际网卡地址。非回环地址必须同时配置证书和私钥。下列示例地址及路径都要换成现场值。

| 访问方式 | 证书使用者可选名称 | 监听和访问规则 |
|---|---|---|
| 直接访问固定 IPv4 | 包含实际 IP 地址 | 指定本机 IPv4，省略公开域名 |
| 使用工作室域名 | 包含成员实际输入的 DNS 名 | 指定本机 IPv4 和公开域名，确保客户端能解析到该地址 |
| 监听全部网卡 | 覆盖公开域名 | `0.0.0.0` 必须配合公开域名，通常优先使用具体网卡 |

没有证书时先使用本机试用地址。按组织流程申请服务器证书，获取 PEM 格式的证书链和匹配的私钥。若需自行生成签名请求，可用支持 `-addext` 的 OpenSSL 在受控新目录执行以下命令。只交出 `studio.csr` 申请签发，私钥仅允许授权管理员与服务运行身份读取。当前启动参数不提供私钥口令选项。

```powershell
$Name = 'studio.example.org'
$Tls = Join-Path $env:LOCALAPPDATA ('WB-Request-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $Tls -ErrorAction Stop
$Config = Join-Path $Tls 'request.cnf'
$Key = Join-Path $Tls 'studio.key'
$Request = Join-Path $Tls 'studio.csr'
Set-Content -LiteralPath $Config -Value @('[req]', 'distinguished_name=dn', '[dn]') -Encoding ASCII
& openssl req -new -config $Config -newkey rsa:2048 -nodes -keyout $Key -out $Request -subj "/CN=$Name" -addext "subjectAltName=DNS:$Name"
```

申请文件不能直接用作证书。取得包含叶证书和必要中间证书的 `chain.pem` 后核对名称、有效期和客户端信任。若采用 IP 证书，请按实际地址申请 IP 类型的可选名称。浏览器报告证书错误时暂停登录，先处理证书、时钟与信任链。

### 3.2 前台启动

沿用第 1 节的 `$Root`。以下两种启动命令只选一条。`--public-name` 或 `-PublicName` 只填域名，直接使用 IP 地址时去掉该参数及其值。

```powershell
$Bind = '192.168.1.50'
$Name = 'studio.example.org'
$Chain = 'D:\WB-TLS\chain.pem'
$Key = 'D:\WB-TLS\studio.key'
```

便携服务端使用以下命令。

```powershell
.\WorldBuilderStudio.exe --root $Root serve --host $Bind --port 8443 --public-name $Name --cert $Chain --key $Key
```

源码工作室使用以下命令。

```powershell
& $Studio -DataRoot $Root -BindAddress $Bind -Port 8443 -PublicName $Name -Cert $Chain -Key $Key
```

请网络管理员按预期网段开放指定 TCP 端口。第二台 Windows 设备可用 `Test-NetConnection -ComputerName studio.example.org -Port 8443` 检查连通性，再打开服务端打印的完整地址，如 `https://studio.example.org:8443/`。服务检查主机名、协议和端口，不根据代理转发头推断访问地址。勿混用 IP、别名与公开域名。

## 4 主机资源和成员配置

| 主机可选项 | 便携服务端参数 | 源码脚本参数 | 核对方法 |
|---|---|---|---|
| Blender | `--blender` | `-Blender` | 指定可信的 Blender 4.5 可执行文件。省略时自动检测，打开项目后在配置中检测 1 m 标尺 |
| 外部只读资产库 | `--assets` | `-Assets` | 指向包含 `library\assetlib-v1\catalog.json` 的可信根目录。复用时复制到项目 |
| 兼容模型域名 | `--allow-model` | `-AllowModel` | 原生命令可重复指定，脚本接受逗号分隔的字符串数组 |

将参数加在第 3 节对应的启动命令末尾。Blender 和只读库由管理员在服务器接入，成员无需选择本机路径。未挂外部库时仍可浏览完整工程并使用工作室已登记的资源。资产检索、比较和试放可能增加模型调用。

默认可选域为 `api.deepseek.com` 和 `api.openai.com`。额外服务只登记 HTTPS 域名，省略协议、端口、路径和密钥，需支持兼容的对话补全和结构化输出。模型请求从服务器发出，须核对服务器自身的网络连接。

成员打开项目后在“配置”选择服务域和模型名，填写本人密钥，核对文字、工具结果和图像的外发授权，再点“保存并检测连接”。检测会发送两次合成请求，可能计费。密钥由服务进程的 Windows 身份按成员内部标识及域名保存在凭据管理器中，留空时沿用相应凭据。服务器重启后重新检测。换机、切换运行身份或变更域名时按需重新填写。“关闭创作外发”会请求停止任务，不能撤回已发请求或删除已保存的凭据。

## 5 协作、交付与验收

### 5.1 交接规则

新建项目、从示例开始或导入 WIR 都会创建新条目并取得编辑权。继续已有工程时，在共享列表中按项目选择“查看”或“编辑”。查看者可以浏览、检索和下载正式稿。修改场景、上传资料、验证技能、登记资产或开启联网检索需要编辑权。成员可以同时编辑不同项目。需要隔离项目或资源的团队应分别部署工作室。

上传 TXT 或 MD 使用 UTF-8，文件名不含路径，最多 128 个字符。正文不超过 400 万字节，去除首尾空白后不超过 100 万字符。“允许向模型引用”控制摘录外发，其他成员仍可内部检索。更新同名资料、启停技能和登记资产会影响整个工作室。联网检索按项目会话单独开启。

交班前先结束任务，接受并保存或放弃候选，再在账号窗口点“释放编辑权”。切换到其他项目也会释放原项目。主动退出会停止任务并放弃未决候选，后台清理结束后归还编辑权。关页不会立即退出。页面每分钟维持连接，连续 30 分钟没有有效请求或登录满 12 小时会失效。同一成员再次登录时接管仍有效的工作区，旧票据失效。

### 5.2 验收清单

先在本机用两个独立浏览器会话操作，再由两台设备使用正式地址复测。记录版本、浏览器、项目修订和失败步骤。以下流程不需要真实模型。

| 操作 | 预期结果 |
|---|---|
| Lin 新建项目，再打开“研究室示例” | 目录出现两个独立项目，Lin 正在编辑研究室 |
| Zhou 查看研究室并选中第二盏环灯 | 可见属性和正式版本，无法修改或登记资产 |
| Lin 释放编辑权，Zhou 刷新并获取编辑权 | Zhou 可以编辑，Lin 刷新后处于只读状态 |
| Zhou 上传测试资料，Lin 在另一项目检索 | 资料可在内部查到，外发许可与联网开关分别核对 |
| Zhou 在其他浏览器重新登录 | 新会话接回工作区，原页面下次请求回到登录页 |
| 下载 WIR、GLB 和 OBJ，再导入 WIR | 导入新建条目，源修订及摘要保留，原正式项目未被覆盖 |

需验证实际创作时，由成员确认费用与外发范围后分别用本人模型试改。核对候选仅对编辑者可见，接受后查看者刷新能看到新正式稿。未执行步骤应记为待验。

### 5.3 源码自动验收与接口

在完整源码和开发依赖环境执行。浏览器验收需要 Chrome，HTTPS 验收需要 OpenSSL。工具使用临时数据与测试账号，不访问日常工作室。

```powershell
npm.cmd run build
& .\.venv\Scripts\python.exe -X utf8 -m tools.api_contract --check
& .\.venv\Scripts\python.exe -X utf8 -m tools.ui_studio
& .\.venv\Scripts\python.exe -X utf8 -m tools.studio_check
```

其中 HTTPS 检查默认使用同机回环和临时证书。实际网段、防火墙、浏览器信任及双设备交班仍需现场验证。维护者构建便携服务端时依次运行 Python 模块 `tools.package_studio`、`tools.studio_host_check`、`tools.package_studio --archive`，分别用于构建、实测与封包。

工作室 [HTTP v2 契约](openapi.json) 覆盖用户、项目、场景创作和资源管理四个子系统，共十条路径、十六项操作。自建客户端登录后用 Bearer 票据读取 `GET /api/v2/session`，从响应头取得 `X-WB-Context`。后续项目操作及文件传输都要带上最新标识，切换项目或交接编辑权后更新。收到 409 先核对当前项目和正式版本，避免重复提交。浏览器工作台会自动维护这些标识。

## 6 停机维护、备份与升级

### 6.1 管理账号

先通知成员处理任务、保存正式稿并退出，停服后按需选择一项。两种入口使用相同的数据目录。停用会保留账号记录，重置密码会保留内部标识并重新启用账号。至少保留一名启用成员。

| 操作 | 便携服务端 | 源码工作室 |
|---|---|---|
| 添加 | `.\WorldBuilderStudio.exe --root $Root add-user Chen` | `& $Studio -DataRoot $Root -Action add-user -Username Chen` |
| 停用 | `.\WorldBuilderStudio.exe --root $Root disable-user Chen` | `& $Studio -DataRoot $Root -Action disable-user -Username Chen` |
| 重置密码 | `.\WorldBuilderStudio.exe --root $Root reset-password Chen` | `& $Studio -DataRoot $Root -Action reset-password -Username Chen` |

### 6.2 备份与恢复演练

停机后将数据根目录完整复制到受控位置，至少核对 `accounts.json`、`projects`、`resources` 和已有的 `members`。备份包含账号校验信息和成员设置，应限制访问。另行保存软件版本、启动参数、只读原件库版本和证书续期信息。复制目录无法恢复系统凭据、运行中的任务、浏览器输入或未接受的候选。

下例假定 `E:\WB-Backups` 已存在并位于工作室目录之外。每次使用新目录，避免覆盖已有备份。

```powershell
$Snapshot = Join-Path 'E:\WB-Backups' ('C2.121-' + [guid]::NewGuid())
Copy-Item -LiteralPath $Root -Destination $Snapshot -Recurse -Force -ErrorAction Stop
Get-ChildItem -LiteralPath $Snapshot -Force
$Restore = Join-Path $env:LOCALAPPDATA ('WB-Restore-' + [guid]::NewGuid())
Copy-Item -LiteralPath $Snapshot -Destination $Restore -Recurse -Force -ErrorAction Stop
```

使用同版程序启动恢复副本。便携版执行 `.\WorldBuilderStudio.exe --root $Restore serve --port 18443`，源码版执行 `& $Studio -DataRoot $Restore -Port 18443`。访问 `http://127.0.0.1:18443/` 检查账号、项目列表、修订、内容摘要、资产、资料检索与下载。恢复副本保留成员标识，演练时勿更改模型凭据。核验后停掉演练实例并保留原目录。

### 6.3 升级与换机

升级前备份，在独立目录安装新版本。源码版重新创建虚拟环境并构建前端，用备份副本完成验收后切换服务。浏览器刷新加载同版本页面。换机时复核证书、DNS、防火墙、Windows 运行身份及服务器资源路径。始终只保留一套可写的正式服务。需要回退时先保全新增正式工作，再让旧版运行升级前的备份，避免直接合并不同版本目录。

## 7 项目迁移和故障处理

### 7.1 跨工作室或桌面迁移

在“导出”选择“下载 WIR 源项目（ZIP）”。目标工作室通过“导入 WIR 包”创建独立项目。回到桌面时将源包解到新目录，保留相对结构，通过“打开 WIR”选择 `scene.wir.json`。

桌面转入工作室时，使用已关闭的完整 WIR 目录。以下打包命令在源码根执行，只包含正式清单和引用资产。按实际位置修改源路径，命令成功后再上传。

```powershell
$Source = 'D:\Projects\Library\WIR'
$Archive = Join-Path $env:TEMP ('WB-' + [guid]::NewGuid().ToString() + '.zip')
@'
import sys
from pathlib import Path
from wb.application.studio_projects import WirTransfer
from wb.project import Project

source = Project(Path(sys.argv[1]))
with Path(sys.argv[2]).open("xb") as output:
    WirTransfer.pack(source, output)
print(sys.argv[2], source.doc["revision"], source.doc["contentHash"])
'@ | & .\.venv\Scripts\python.exe -X utf8 - $Source $Archive
```

ZIP 根目录必须包含 `scene.wir.json`，引用文件保留 `assets/` 相对路径。上传上限 256 MiB，展开上限 512 MiB、4096 个文件。不接受加密、重复条目、链接、外层目录或清单外资源。重开后核对修订与内容摘要。账号、私有任务和共享资料不会随源包迁移。

WIR-C2 是可编辑源工程，单位为米和弧度，右手坐标 X 东、Y 北、Z 上。GLB 2.0 使用米制右手 Y 向上，保留静态网格、层级和受支持材质。OBJ-1 使用米制右手 Z 向上，展开实例并省略层级、材质和贴图。两种静态文件都只从正式稿导出。每名成员临时保留最近五份派生文件，切换工作区后旧下载地址失效，应及时保存下载结果。

### 7.2 故障排查

| 现象 | 处置顺序 |
|---|---|
| 无法启动 | 从终端核对版本、账号状态、数据目录锁、端口及文件权限 |
| 连接或来源错误 | 核对实际监听地址、协议、域名、端口、证书与 DNS，再从第二台设备复测 |
| 登录有效但模型不可用 | 检查所选域名、模型标识、服务器网络及成员凭据，避免连续计费检测 |
| 工作区已改变或无法接班 | 先保存未提交的输入，刷新并核对项目、修订和编辑者。原持有者先处理候选及任务 |
| 个别项目缺失 | 按服务日志定位目录键，停服保全故障目录，再从同一备份点恢复标题、WIR 和资产 |
| 共享资源不可用 | 核对库告警、只读索引与资源目录，不用空库覆盖故障数据。完整正式项目仍可查看、导出 |

当前版本只支持单进程服务，账号管理和完整备份均需停机。尚无多节点协调、自动故障转移或同一项目的多人合并编辑。
