# World Builder 工作室文档

**C2.121 现行入口**　[本版工程档案](../edition/README.md) · [工作室安装、交接与维护](operations.md) · [接口设计](../edition/interfaces.md) · [工作室 HTTP v2](openapi.json) · [桌面 HTTP v2](../openapi.json)

新版本按用户管理、项目管理、场景创作和资源管理四个子系统组织八项用例。浏览器和本机工作室通过十条资源路径、十六项 HTTP 操作通信。使用便携服务端时按安装手册第 1.2 节启动 `WorldBuilderStudio.exe`。使用源码时先按第 1.3 节安装依赖、构建前端，再运行 [启动脚本](../../tools/Start-Studio.ps1)。账号和资源由服务端维护。

## C2.120 历史工程档案

以下为 WB-Course 1.0 的历史记录，保留当时的用例、分层设计、接口数量和测试条件。请按当前入口部署和开发。第六册运行手册已随服务更新，需要原版时查阅 C2.120 发布档案。旧契约快照见 [工作室 v1](legacy/studio.json) 和 [桌面 v1](legacy/desktop.json)。

| 原册 | 可编辑来源 | 当时的范围 |
|---|---|---|
| 01 需求规约 | [需求](requirements.md)、[用例资料](scenarios.txt) | 20 项用例、16 项质量要求与接收条件 |
| 02 需求分析规约 | [领域分析](analysis.md)、[逐例模型](../../tools/course/behavior.py) | 领域关联、活动、协作顺序、状态和反例 |
| 03 概要设计规约 | [架构设计](architecture.md)、[内容与界面](client.md)、[接口设计](interfaces.txt) | 前端与六个后端子系统，合并统计 36 项操作 |
| 04 详细设计规约 | [协作组件](collaboration.md)、[核心算法](components.md)、[变更分组](design-map.txt) | 对象所有权、22 组变更问题及模块静态审查 |
| 05 开发过程与质量计划 | [过程记录](process.md)、[课程材料清单](course-sources.json) | 评审、测试计划、风险与变更表 |
| 06 部署与维护手册 | [现行运行手册](operations.md) | 安装、账号、证书、迁移与恢复步骤已更新至 C2.121 |
| 07 测试与验收报告 | [验证记录](verification.md)、[追踪与验收](trace.md)、[自动测试结果](tests.json)、[HTTPS 对照](https-check.json) | C2.120 已测结果、限制和待签收项 |

## 版本核对

在完整源码根目录使用已安装开发依赖的虚拟环境。第一条命令检查当前两份接口契约和浏览器路由，第二条单独检查历史档案。两条命令均不覆盖现有文件。

```powershell
& .\.venv\Scripts\python.exe -X utf8 -m tools.api_contract --check
& .\.venv\Scripts\python.exe -X utf8 -m tools.course.models --check
```

旧版排版工具 `tools.course.publish` 与 `tools.course.verify` 仍面向 `dist/WorldBuilder-C2.120-course`，不用于生成 C2.121 规约。更早的专题设计和实测归档见 [spec/process](../process/README.md)。
