# vision 板块记录

## r005 · 2026-12-26 15:27 +08:00 · 开发中

- 基线 9ca7ec1，独立工作树 b3d4，分支 mas/vision。主目录虚拟环境已核验加载本树 wb。
- 目标为匿名双视角逐实例、逐部件观察，给 E 提供可核查的返工依据。先回看 r004/w4 和 verification/diagnostic/new 的图片与事件，再以遮挡、错物、正例做专项实建。
- 只改 vision 边界。模型、全量回归、合并实测交集成。证据留在本树 .lab/mas_design/r005/vision/。

### 15:29 +08:00 · 旧例定位

- r004/w4/content.png 和 content_trial measured/observed/diagnosis 显示同桌五个直接接触叶件，旧事件两图 partPx 为空，诊断依据缺少件号。当前 9ca7ec1 已在 record_geometry 补录 contactPaths，仍按逐图总和判可见。
- r004/verification/diagnostic/new 的 A 站位/近景是 [1286,294,0,290] / [3132,635,0,609]，B 是 [140,768,341,0,148] / [342,1698,867,0,317]。第 3、4 件分别双图不可见，实物存在，不能判缺件。
- 拟保留 station、原近景及 guard 对照，用当前实例重新取证，Q 仅接收匿名编号、几何和图像。接入点限定 content_trials.record_geometry、describe 和保留前复核。

### 15:34 +08:00 · 回放和初测

- 旧网格复拍六张控制图哈希与支承像素一致。按现有同组直接接触顺序补得 w4 站位 [111,663,427,37,13533]、近景 [351,7014,1732,343,21158]。模拟选择 ccw，原 A 第 3 件、B 第 4 件从双图 0 恢复为站位 0、补看 339 和 254。仅证实曝光和件号。
- 首次专项 5 通过、1 失败，见 initial.log。背面贴片在反向近景中表面可见，却没有形成外轮廓。增加独立 surface 类型，同点 outline 保持不确定，继续验证。

### 15:39 +08:00 · 待接线、待合并

- 代码、专项与规约提交 `6ecd1a6`，VisionContent-1。全场景一次栅格同时提供原图和部件编号。固定双图用于复拍，实建后按弱件生成最多三个机位，Q 可自行选一个近景。匿名特征核对件号、点位、双图像素、实测轮廓、贴面和承托。只输出改稿依据与附加否决，不替 D、E、F 判断用途。read_blind 和 frames 原调用及返回结构保留。
- 使用主目录虚拟环境，命令均在 b3d4 执行。证据目录 `.lab/mas_design/r005/vision/`。首次贴片反例修正后 19 项通过，见 targeted.log。补充无效镜头、旧格式、站位偏移验证后，`python -m pytest -q tests/test_mas_vision_content.py tests/test_content_trials.py tests/test_responsibility.py::test_blind_negation_does_not_get_a_second_opinion --tb=short` 22 项通过，58.65 秒，见 final.log。含 Blender 隔离实建与模拟 Q。四个改动 Python 文件 Ruff check、format --check 及 git diff --cached --check 通过。
- 设置 PYTHONPATH 为本工作树，`python .lab/mas_design/r005/vision/replay.py D:/TongJi_Bache/RIKA/world_builder/.lab/mas_design/r004` 逐案复核资产、控制图哈希、承托与逐件像素，见 replay.log、base.json、A.json、B.json 和同名前缀 PNG。六张原图复拍一致，补图 A-ccw.png、B-ccw.png 中受遮挡件暴露，站位仍不可见。脚本按覆盖量模拟选择与件内点命中，不计语义或自然生成通过。
- `python .lab/mas_design/r005/vision/hook.py` 在进程内临时接入 record_geometry 和 describe，以旧双字段模拟回复完成一次基底、两稿和单件修订实建及 guard，见 hook.log。未修改 content_trials。后续站位校验和补看无效回退由最终专项与回放覆盖。
- 集成申请见 [规约](spec/design/mas-vision.md) 的接线段。替换 record_geometry 函数体、转用 ANGLE 与 BLIND、在 describe 展开增量、原状和新稿送 F 前调用 eligible。无视角增益不追加 Q 调用。旧双字段仅能证明直接接触件的共同曝光，须 F 独立复验。间隙仅核对两件间可见承托面和指定贴合处，不能判断内腔、承重或用途。
- 待验为真实 Q 的补看选择和结构化判断、E 主动改稿、D/F 否决或保留、合并后的自然语言新题和原基准、保存重开与局改。本树未调用用户模型、启动全量、推送、打包或变更调度。交审阅及集成。
