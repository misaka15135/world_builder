# 几何与可编辑装配

## r005 · 待合并，真实生成待验

2026-12-26 15:26 +08:00，基线 9ca7ec1，独立工作树 c2d3，分支 mas/geometry。已核对主目录虚拟环境导入本工作树的 wb。

目标为复盘 r004/verification/diagnostic/new 两件样件，扩展通用装配能力，验证实际接触、穿插、编辑与 WIR 重开。保留 expand 与旧行语义。题材设计、模型调用、全量与合并验证不在本线。专项证据写入本树 .lab/mas_design/r005/geometry/。

15:35 +08:00。已读旧例两机位、events.json 和 summary.json。A、B 原稿各有三对顶面穿插，换面后通过几何检查，但两个视角均完全看不到 A 第三件和 B 第四件。盲辨只确认了块状特征。已实现 Bridge-1，用两根等尺寸方杆和一根独立横梁留孔，仍占三件。回放两案的冲突、装配、单元、网格与图像均一致。异形例实测净跨 0.0928 m、孔深 0.116 m。首轮 42 项专项测试通过，旧调用回归进行中。

### 验证与交接

2026-12-26 15:39 +08:00。代码、测试和规约提交 `520e7ec`。接口见 [mas-geometry.md](spec/design/mas-geometry.md)。E 可在原 mounts 中选用 6 项 bridge 行，分隔方向、靠位、杆截面、梁厚和材料均由 E 决定。保持 3 至 5 行、每行一件及 SampleTools-1 的 expand 返回值。无强制接线，无平台格式变动。

所有命令在本独立树执行。下列 python 为主目录虚拟环境的 Scripts/python.exe，Blender 为本地 4.5.18 LTS。证据根为 `.lab/mas_design/r005/geometry/`。

| 验证 | 结果与证据 |
|---|---|
| `python -m pytest tests/test_mas_geometry_bridge.py -q --tb=short` | 43 通过，含双端脱开、错位、堵孔和穿插反例，见 bridge.txt。 |
| `python -m pytest tests/test_responsibility.py tests/test_content_trials.py tests/test_portable.py tests/test_cross_review.py -q --tb=short` | 57 通过，见 compat.txt。补充复跑原直径、换根、尺寸共 5 项通过，不重复计数。 |
| `python -m ruff check` 与 `python -m ruff format --check` 指定本轮三个 Python 文件；`git diff --check 9ca7ec1..HEAD` | 均通过。 |
| 原诊断重放 | 只读 r004/verification/diagnostic/new。用 summary 中的 original、applied 复核冲突与装配，从 realized 配方恢复并实建。两案 cellsHash、assetHash、两机位视图哈希和逐件像素与原记录一致。见 replay.json、A/B 的 station 和 high 图。 |
| 同场地异形例 | 去除样件后先核对原场景摘要，再试建自拟五件通用结构。穿插为零，原 station 逐件可见像素为 [1147,238,281,110,186]，high 为 [2585,553,660,240,577]。见 replay.json、open-station.png、open-high.png。 |
| 单件重开与副本 | 在双房间夹具重跑实建。朝南主件与两个朝东副本保留相同孔隙，逐三角面检查梁两端倒角后平面接触。修改第一副本 module4 为 wine 后再次实建、保存并重开，仅该路径变化。见 verification.json、copy/WIR 与 edited/WIR。 |

本轮仅支持同一方体面上的等尺寸方杆。WIR-C2 保存展开后的各件及单父关系，后续直接改形需要复测第二端与孔隙。几何通过和像素可见不代表盲辨成立。未调用用户模型、未跑全量、未合并或推送。下一步由集成在合并候选的自然语言新题与原基准中核查 E 是否选用、观察后是否返工、F 是否保留。未触发则仍待验。
