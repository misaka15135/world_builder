# 构件编辑实测

C2.5 · Components-1 · WIR-C2 · 2026-12-19

打开工作台左上角项目菜单中的“构件编辑”。源文件为 [WIR](WIR/scene.wir.json)，长度单位为米，右手坐标系，X 东、Y 北、Z 上。[静态 GLB](Library.glb) 使用米和 Y 向上。导出仅含已接受的几何和材质，不包含编辑事务。

## 房间布局与细节

复现使用[丘陵大学城](../landscape/WIR/scene.wir.json)的独立副本，图书馆有与截图相同的二楼嵌套房间编号。没有使用或覆盖截图中的 test6 工程。输入原句为“只把2F · 藏书室（level2/room2/room1）改为图书架更整齐的排列，加一些各自的细节”。

[调用记录](edit.json)包含 DeepSeek Flash 的 A、E、F 三次成功请求。房间采用 rows 和 detail，包含 3 列 × 4 排书架，新增包边、标牌与书脊烫金。修改涉及 852 个新增、删除或变化的构造单元，路径全部属于该藏书室。仅图书馆实例变化，外壳、屋顶、一楼网格分层比对一致。

Blender 4.5.18 LTS 生成的图书馆含 1,988 个实体、95,728 个三角形和 2,091 个可选择节点。89 条净空探测无阻挡，实体检查无穿插。接受后重新打开正式 WIR 生成 GLB 并回读通过。

[藏书室](room.png) · [单个书架](rack.png) · [单个踏步](step.png)

## 跨子树联动

在上述正式版本的独立副本上选择书架 1，要求整组改为青绿色，同时把书架 2 改为黄铜色。A 提交两项，两个责任 E 各核对一次，F 复核。共 4 次成功请求。[联动记录](related.json)显示 124 个构造单元变化，外壳、屋顶与一层锁定。此操作仅生成候选，未写入本示例的正式 WIR。拒绝路径由离线回归单独验证。

## 复测

配置 DeepSeek 与 Blender 4.5 后，从仓库根目录执行以下命令，输出路径应为空或尚未创建。每次真实调用都会使用模型账户额度。自然语言结果可能随模型变化。

```powershell
.venv/Scripts/python.exe -m tools.live_components .lab/new-components
.venv/Scripts/python.exe -m tools.live_related .lab/new-related
```

[构件契约及能力边界](../../spec/design/10-components.md)
