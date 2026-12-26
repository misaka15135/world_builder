# 匿名内容观察与实物证据

VisionContent-1，r005，2026-12-26。源为 WIR-C2 的实建方案及其绑定网格。建筑局部坐标 X 东、Y 北、Z 上，长度米，相机水平视场角为度。像素原点在左上，向右、向下递增，从 0 起。装配局部坐标沿用 Portable-1，X 右、Y 后、Z 上。输出为观察记录，不修改 WIR 或平台派生文件。

## 范围和数据流

1. 一次只处理一个实建方案及指定承托面。核验 assetHash、cellsHash、站位、接触清单与源路径。试建件从该室 portableKit 还原路径顺序，复算实测挂面、轮廓与尺寸。原状只编号同组直接接触承托面的叶件，不能把它们推定为同一组合。各稿从 1 重新编号。
2. 主图 station 和试建前 Q 选定的近景由调用者跨稿冻结。保留两图的原始 views、图片哈希和后续 guard，不用补看替换。全景深度遮挡后，同一栅格产生无标注 RGB 和独立编号掩码。掩码中 0 为所选承托面，-1 为背景或其他物。
3. 固定近景有件不足 13 像素时，绕同一目标中心旋转镜头水平偏移 +90°、180°、−90°，保留高度和视场角，剔除眼点进入实物包围盒的候选。仅当补看能令弱件达到 13 像素且承托面可见至少 13 像素，才请 Q 在原近景和这些机位中选择一次。Q 只收到本稿站位图和实测像素表。无增益、选择无效或格式无法解析则保留原近景。通信与权限错误不吞掉。补看不证明人员能到达该处。
4. 独立盲辨请求只传站位图和选定近景、图幅、承托面像素、逐件双图像素及件内参考点。参考点为距掩码质心最近的实际像素，完全不可见时为 null。没有题名、要求、部件名、意图、上一稿判断、选角理由或任务简报。禁止带 approved_changes 进入本入口。运行器照常记录图像哈希。格式修复仅整理本次描述。
5. 依据逐项点位与几何核查返回给 E。E 仍负责判别用途和提出实际修订，D 比选，F 独立复核。可见性不证明功能、使用过程、受力、无障碍或整体验收。

## 字段和失败语义

保留 ContentTrial-1 的 measured、observed、proof.views 和 blind.observed / unknown。新增 proof.vision 和 proof.visionSelection。observed 用 key、assetHash、cellsHash、support、paths 绑定方案、网格与叶件。visionSelection.candidates 保存补看相机、哈希与逐件像素，choice 是实际选择，unavailable 是无效选择原因。仅额外保存选中的补图。未产生补看时允许空对象。

- vision.pair 按站位、实际盲辨近景排序。partPx 每行对应一个件号，值为该件双图可见像素。controlCommon 为固定双图共同可测件，pairCommon 为盲辨双图共同可测件。weakAtStation 标出站位不足 13 像素的件，direct 为直接承托接触件。阈值沿用 SampleReview-2 的大于 12 像素，不能等同可辨认。
- features 每条含 kind、ids、view（1 或 2）、partPx、claim、reason、state、basis。定位有效时附 xy 与 hit。claim、reason 是 Q 原述，state、basis 给出经核查的结论。示例中第 3 件的 partPx 为 [[0,339]]，view 为 2 时可以报告补图所见，view 为 1 时只能是 unclear。
- 最多核实 8 条，越界件号、重复编号或非法结构计入 discarded。不能定位、像素不足、命中错件、缺少实测佐证均降为 unclear。缺少目标的原状可返回空表。实测与绑定冲突拒绝整次取证。试建在固定视图完全丢失样件或支承时沿用原硬拒绝。

| kind | seen 的依据 | missing 的范围 |
|---|---|---|
| surface | 采样点命中该件 | 不从遮挡推断缺件 |
| outline | 命中且该件存在与非目标相邻的外缘 | 不以无像素推断轮廓缺失 |
| round | 命中、有外缘且实测为椭圆柱 | 命中且实测为 block，仅指无圆柱轮廓 |
| gap | 同一试建实例两件包围盒分离，在所指行或列之间连续露出承托面，separationM 为最大轴向分离量 | 两实测父子件贴装处无缝，仅限接合处，点须命中首件 |
| support | 命中、底面与支承面实测接触且投影相邻 | 命中且不直接接触指定支承面，可能经其他件承托 |

四邻域轮廓和露底扫描只支持投影判断。接触采用既有包围盒容差，不能判断实际接触面积或内部孔洞。不同基底接触件之间不推断组装间隙。参考点命中不能验证自然语言描述的语义。

## 集成接线申请

基线 9ca7ec1 的 wb/content_trials.py 由集成修改，vision 分支不写该文件。原位置及参数如下。

1. 导入 vision_content，若无其他使用可移除 sample_review 导入。将 ANGLE 和 BLIND 常量分别指向 vision_content.ANGLE、vision_content.BLIND，沿用 rehearse 首次选择近景的调用。record_geometry 函数保留签名，替换函数体。

```python
return vision_content.record_geometry(
    run, task, key, built, proof, shots, paths, log=log
)
```

2. 在 describe(proof) 返回的 dict 内增加 `**vision_content.describe(proof)`，让原状诊断、改稿、选稿与 F 读取简表。原状和试建的调用位置、材料和挂面顺序、原 guard 均不变。
3. 在 attempt 的 existing 分支送 F 前增加 `require(vision_content.eligible(proof), "原状缺少同件可见轮廓依据")`，在选定 chosen 后、送 F 前增加 `require(vision_content.eligible(chosen["proof"]), "保留稿缺少同件可见轮廓依据")`。若内容分支改了选稿流程，在对应保留点执行。不要在 E 看到返工证据前丢弃弱稿。

eligible 仅为附加否决。两组双图必须有相同可测件且支承面可测。结构化回复还须有该件经核验的 outline 或 round 为 seen。仅有 observed、unknown 的旧格式标记 legacy，要求共同可测的直接承托件，未核实逐项特征，仍须 F 复核。格式错误的 features 不能降级走旧格式。无 vision 字段的历史 proof 不启用新否决。read_blind 与 frames 的签名和返回形式不变。

## 验证

专项使用 tests/test_mas_vision_content.py、tests/test_content_trials.py 以及 tests/test_responsibility.py 中的盲辨否定保留测试。旧网格、实建、模拟 Q 与真实模型结果必须分列。实际运行、证据位置和接线状态见 MAS_TRACK_vision.md。
