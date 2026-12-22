# C2.1 参数化场景实测

2026-12-19，使用 DeepSeek 官方 deepseek-flash，工作台和测试工具共用 CreationFlow、Scheduler 与 Project。测试用独立空项目，自动核对确认值，候选通过后自动接受。实际使用时由创作者确认和接受。没有读取旧场景或导入现成 GLB。可直接打开 [Explore.html](Explore.html) 离线浏览两个静态快照。

| 项目 | 阅览厅 | 运河城 |
|---|---:|---:|
| 范围（米） | 14 × 20 × 9.8 | 424 × 240 × 48 |
| 节点 / 网格 | 206 / 18 | 858 / 24 |
| 三角面 | 544,972 | 992,344 |
| 模型请求 / tokens | 9 / 8,339 | 9 / 16,568 |
| 从提交到导出读回 | 32.87 秒 | 25.26 秒 |
| 空间检查、F 复核 | 通过 | 通过 |
| glTF Validator 错误 / 警告 | 0 / 0 | 0 / 0 |

**阅览厅输入**　高精度双层阅览厅，14×20×9.8米，胡桃木和酒红色，24组书架、4张长桌、24把椅子、12盏阅读灯、6盏吊灯，保留地毯和浑仪。

[阅览厅 WIR](Aster/WIR/scene.wir.json) · [GLB](Aster/Aster.glb) · [大厅静帧](Aster/hall.png) · [角色回执](Aster/run.json) · [导出记录](Aster/report.json)

**城镇输入**　生成一座424×240米的大型滨水城镇，运河两岸有260栋商住楼、4座石桥、20艘船、钟楼、两座穹顶礼堂和24个摊位，蓝灰色屋顶。

[运河城 WIR](Porto/WIR/scene.wir.json) · [GLB](Porto/Porto.glb) · [鸟瞰](Porto/harbor.png) · [广场](Porto/square.png) · [角色回执](Porto/run.json) · [导出记录](Porto/report.json)

正式测次的 18 次角色请求及 2 次[连接检测](probe.json)均返回 HTTP 200，共 25,295 tokens。此前调试修正了场地回执多余字段、岸边长椅越界及桥梁净空判读。包含调试在内的四轮累计 55 次请求、68,753 tokens。耗时为单次实测，不是性能保证。

WIR-C2 及同目录 assets 组成正式源数据。单位为米和弧度，右手系 X 东、Y 北、Z 上。GLB 是 glTF 2.0 静态派生文件，单位为米，右手 Y 向上。静帧由 Blender 4.5 导入 GLB 后添加展示灯光和程序材质渲染。建筑为外观，没有导航、物理或动画。Unity 未实测。
