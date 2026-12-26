# MAS 物件设计与主动返工

## r005 · 2026-12-26 15:26 +08:00 启动 · 待合并

- 从 9ca7ec1 建立独立分支 mas/content，初始工作树干净。已核对主目录虚拟环境导入本工作树 wb。
- 目标是让 E 自提结构特征、试建不同方案、根据 Q 证据对有效稿单因素修订和择优，保留其他需求。先核查主目录只读证据 .lab/mas_design/r004/verification/{new,diagnostic}。
- 本轮仅做专项测试和隔离小样，证据放本工作树 .lab/mas_design/r005/content/。真实题目、模型入口、整题回归与合并由集成负责，待验。

### 15:31 +08:00 · 进行中

- r004 原站位和俯视均为空桌。new/events.json 中 A、B 各有三对穿插，第二次原样提交。侧边理由否认了用户的就座要求。diagnostic/new 两稿换面后可建，A 的 3 号、B 的 4 号在站位与近景均为 0 像素。Q 仅辨认色块、凸起和竖条。未以旧题内容设置规则。
- ContentRevision-1 已接入 E 的诊断、草稿、单件试改与 D 选择。先行兼容检查 `python -m pytest -q tests/test_content_trials.py` 为 12 项通过，59.50 秒，见 compat.log。正在补充拒收、回退及旧例隔离复建。

### 15:38 +08:00 · 专项完成

- [设计与接口](spec/design/mas-content.md)沿用 ContentTrial-1，新增 ContentRevision-1。E 自提原话特征和两种构造，排除只加底座、同参和已测的换面选项。E 引用本稿 Q 观察单因素试改，按实物叶件、世界边界、截面和固定视角像素差复核。D 比较实稿，F 保留独立否决。失败后保留原场景并上交，携带完整原话、确认信息和正面状态。未修改 describe、record_geometry 或共享接线。
- 使用主目录虚拟环境在本工作树运行 `python -m pytest -q tests/test_content_trials.py tests/test_mas_content_revision.py`，25 项通过，79.44 秒。含原 12 项（两组 Blender 实建）和新增 13 项（隔离回执、合成边界及工具检查）。覆盖保留 A、选 R、拒绝重复和画面无变化、E 上交、D 退回、F 否决、圆柱改径。四个 Python 文件通过 `python -m ruff check` 和 `python -m ruff format --check`。专项结果见 [final-tests.log](.lab/mas_design/r005/content/final-tests.log)。
- 本地证据根目录为 `.lab/mas_design/r005/content/`。用 `python -X utf8 -c "import runpy; runpy.run_path('.lab/mas_design/r005/content/content_replay.py')" D:/TongJi_Bache/RIKA/world_builder/.lab/mas_design/r004/verification .lab/mas_design/r005/content/final` 独立复建。旧脚本首次用相对模块名启动失败，改为 runpy 并核对导入路径。本次未发模型请求。见 [事件与实测](.lab/mas_design/r005/content/final/replay.json)、[哈希与差异](.lab/mas_design/r005/content/final/replay.log)。
- 旧场景 bc93d239、承载面 `level1/room2/pair1/top1`、西侧站位和俯视镜头固定。回放诊断 E 选面和 Q 原回执，实建 A 3955ebfd、B f0dea101 的资产及双图与 r004 完全一致。模拟 E 选择 A 的 3-top，R 731916db 仅 module3 边界改变。3 号件从两图均为 0 增至[站位 215](.lab/mas_design/r005/content/final/content-t2-R-station.png)、[近景 432](.lab/mas_design/r005/content/final/content-t2-R-high.png) 像素。正面仍受阻，图上结构用途不清。R 未获真实 Q 辨认，模拟 D 选择 base，未调用 F，基底哈希不变。此例仅证实差异及回退。

### 15:38 +08:00 · 待合并

代码、测试和规约提交 `43785ea`。无新增接线请求。若集成扩展观察，保留各视图逐件像素、相机、哈希和按件号排列的实测截面，以及旧版匿名文字供引文核对。下一步由集成在合并候选中核对真实原题与异题，检查 E 特征及双稿、Q 失败后的自主修订、D/F 取舍、完整活动、最终 WIR 保存重开和单件局改。上述真实流程均待验，未运行全量回归、打包或推送。
