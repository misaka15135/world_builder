# 星盘阅览厅与晴湾运河城

双击 [Explore.html](Explore.html) 即可离线查看。页面内嵌两份 GLB 快照和 Three.js r180，需要支持 WebGL 2 的浏览器。用上方按钮切换场景，用下方按钮切换视角。鼠标左键旋转、右键平移、滚轮缩放，WASD 水平移动。复位回到当前预设视角。预览相机可穿过几何表面。

| Showcase-1 | 范围（米） | 节点 | 共享网格 | 实例展开后的三角面 |
| --- | --- | ---: | ---: | ---: |
| [星盘阅览厅](Aster/Aster.glb) | 14 × 20 × 9.8 | 235 | 18 | 596,464 |
| [晴湾运河城](Porto/Porto.glb) | 320 × 240 × 48 | 701 | 24 | 824,964 |

- 阅览厅有双层回廊、24 组书架、6 张长桌、36 把椅子、18 盏阅读灯、9 盏吊灯、黄铜浑仪和时钟。可查看[中轴大厅](Aster/hall.png)和[阅读桌](Aster/desk.png)。
- 城镇面积 7.68 公顷，河宽 28 米。两岸 36 个街坊设有 208 栋商住楼、2 座穹顶礼堂、钟楼、集市和公园，3 座桥贯通南北。可查看[鸟瞰](Porto/harbor.png)、[钟楼广场](Porto/square.png)和[运河](Porto/canal.png)。

## 源数据和导出

在 World Builder C2 工作台打开 [Aster/WIR/scene.wir.json](Aster/WIR/scene.wir.json) 或 [Porto/WIR/scene.wir.json](Porto/WIR/scene.wir.json)。请保留同目录的 assets。WIR-C2 是源数据，使用米、弧度和右手坐标系，X 向东、Y 向北、Z 向上。Mesh-1 资产按内容寻址。相同网格可绑定不同材质。

GLB 由正式 WIR 修订导出，采用 glTF 2.0 右手 Y 向上坐标系，单位为米，映射为 (x, z, −y)。各场景的 report.json 记录源版本、文件摘要、节点和对象统计。预览与静帧是交付时的快照，编辑 WIR 后需重新导出和生成预览。

这两套固定布局由本地参数化脚本生成，不调用模型服务。C2.1 已将可调版本接入工作台，参见 [DeepSeek 实测](../examples/parametric/README.md)。建筑为风格化外观，未建内部房间。阅览厅着重几何细节，未做测绘或施工精度认证。空间检查覆盖 WIR 对象间的相交与指定净空，不保证组合网格内各零件无接缝或重合。无物理碰撞体、导航、动画或行为脚本。GLB 保存静态几何和基础 PBR 参数。Blender 4.5 Cycles 静帧另加了灯光、程序纹理和景深，浏览器使用实时照明。未在 Unity 中验证这两份场景。

## 从仓库复现

在仓库根目录安装项目的 Python 和 npm 依赖后执行以下命令。输出目录需要是新目录。每次新建项目会分配独立项目与提交编号。以下渲染命令假定 Blender 4.5 已加入 PATH。

```powershell
.venv/Scripts/python -m tools.showcase build/scenes
node tools/validate.cjs build/scenes/Aster/Aster.glb build/scenes/Porto/Porto.glb
node tools/showcase/viewer.cjs build/scenes
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python tools/showcase/render.py -- build/scenes/Aster final
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python tools/showcase/render.py -- build/scenes/Porto final
```

