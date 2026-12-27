# 地标建筑设施库

FixtureStock-1 随工程版和 Windows 版一同交付。包内含 27 件原创静态设施、1,193 个可单独识别的构件和 52,492 个三角面。所有数据可离线读取。

![27 件设施的网格预览及实测宽深高](image/fixture-stock-v1.png)

## 挂载与复用

选择只读库时，可指定程序目录中的 `spec/fixture-stock-v1`。桌面只登记一个共享库根目录。如果已经登记其他库，保留原登记即可。地标工作流可以在内存中并用配套库。共享库的索引、原件和配置都不会因合并而改写。只有调用侧实际启用并集的任务才能同时检索两库。

在工程中，`mount()` 返回独立的只读配套库，`mount(primary)` 接收已核准的 `ReadOnlyLibrary`。调用方将返回值传给 `Catalog`。项目已隔离的条目仍不可用。经目录决策复用的模型及贴图会复制到项目，可在断开库后继续编辑。

```python
from wb.assetlib_catalog import Catalog
from wb.fixture_stock import mount, select

catalog = Catalog(project, library=mount(primary))
matches = catalog.search("双面 商品货架")
fixtures = select(["garmentRail", "displayCase"])
for cell in fixtures["garmentRail"]["cells"]:
    block(*cell)
```

`select(kits)` 仅从随包固定清单读取指定设施，返回原件引用 `id`、中文名 `name`、外廓 `sizeM` 和可拆装副本 `cells`。未登记的键会省略。调用前会校验配套库清单、索引、来源记录及原件资源。此接口适于批量构造室内设施，不执行项目选用决策。需要遵守项目隔离或选择条件的调用方应先用项目目录筛选允许的原件引用，再核对返回的 `id`。

## 坐标与限制

- glTF 2.0 原件使用右手系，Y 轴向上。WIR-C2 和副本使用右手 ENU，X 向东、Y 向北、Z 向上。长度为米，模块主面朝局部负 Y。WIR 为项目源数据，平台导出文件从 WIR 派生。
- 每个构件按 `[部件名, 色名, 中心X, 中心Y, 底面Z, 宽, 深, 高]` 排列，底面 Z 从局部地面起算。整件设施平面居中。外廓不包括走道、拉椅余量、操作距离等净空。台球桌外廓为 2.82 × 1.55 米，排布时还需保留四边出杆区。
- 原件的每个节点有独立变换和倒角，各材质槽均绑定 1024 × 1024 像素的基础色、金属粗糙度和法线纹理。项目目录的 A 级只表示这些贴图的覆盖与尺寸。副本保留同源部件定位和色名，使用轴对齐实体，省略倒角和原件贴图。图中为固定照明下的基础色预览。
- 本版仅含静态陈设。屏幕、门柜、灯具和器械不执行动态功能。座椅、展柜等模块的几何检查不能证明运营容量、通行、安全或工程合规。

## 来源与复现

包内设施的几何和表面纹理均由本项目的程序原创生成，按 CC0-1.0 提供。来源记录使用保留域名 `world-builder.invalid` 标识本地生成器，地址无需联网解析。可复现来源为工程目录的 `tools/fixture_designs.py` 和 `tools/build_fixture_stock.py`。

在工程根目录使用项目 Python 环境执行以下命令。发布工具只接受全新的输出目录。它按 AssetSource-1 写入临时 glTF 来源，经 `Catalog.import_selection` 发布并逐件重读，最终保留内容寻址的 AssetLibrary 原件和索引。预览工具使用 Windows 系统字体。

```powershell
.venv\Scripts\python.exe -X utf8 -m tools.build_fixture_stock .lab/fixture-rebuild
.venv\Scripts\python.exe -X utf8 -m tools.fixture_stock_preview .lab/fixture-preview.png
.venv\Scripts\python.exe -X utf8 -m pytest -q tests/test_fixture_stock.py
```

本版 `fixtures.json` 的 SHA-256 为 `fd361deaf9dede8acab6312383f0a168cdda467539d7a5f5488c82264969da0b`。目录索引的 SHA-256 为 `da807813586b2727e658c4c34027abf0f7d5b2460a2c588a2d6bd2a49538c885`。测试会逐文件比较重建结果，并核对全部模型的尺寸、构件接触、相交、语义检索、原件完整性和挂载隔离。
