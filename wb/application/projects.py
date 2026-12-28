"""Projects and example catalog. The client cannot supply a filesystem path."""

import shutil
from pathlib import Path
from typing import Protocol

from ..common import inside, require
from ..library import Library
from ..project import Project


class FilePicker(Protocol):
    def folder(self) -> Path | None: ...
    def document(self, *, source: bool) -> Path | None: ...


EXAMPLES = {
    "demo": ("研究室示例", "lab"),
    "cafeDemo": ("街角咖啡馆示例", "experience/cafe/WIR"),
    "bedroomDemo": ("温馨主卧示例", "experience/bedroom/WIR"),
    "parkDemo": ("河畔广场示例", "experience/park/WIR"),
    "infillRiverDemo": ("河口 · 双层商店", "experience/infillRiver/WIR"),
    "infillAtelierDemo": ("旧厂 · 设计学院", "experience/infillAtelier/WIR"),
    "infillCoastDemo": ("海岸 · 临海宿舍", "experience/infillCoast/WIR"),
    "infillTowerDemo": ("夜塔 · 三层室内", "experience/infillTower/WIR"),
    "infillStationDemo": ("山城 · 车站与书店", "experience/infillStation/WIR"),
    "gameHarborDemo": ("沿海港城地图", "experience/gameHarbor/WIR"),
    "gameNeonDemo": ("未来都市地图", "experience/gameNeon/WIR"),
    "gameFrontierDemo": ("红岩山谷地图", "experience/gameFrontier/WIR"),
    "gamePolarDemo": ("极地科考站地图", "experience/gamePolar/WIR"),
    "gameAbbeyDemo": ("隐修山谷地图", "experience/gameAbbey/WIR"),
    "studioDemo": ("窗边画室示例", "experience/studio/WIR"),
    "livingDemo": ("北欧客厅示例", "experience/living/WIR"),
    "shopDemo": ("两层书店示例", "experience/shop/WIR"),
    "hallDemo": ("阅览厅示例", "parametric/Aster/WIR"),
    "townDemo": ("运河城示例", "parametric/Porto/WIR"),
    "insideDemo": ("机械展馆示例", "composed/inside/WIR"),
    "partsDemo": ("构件编辑示例", "components/WIR"),
    "landscapeDemo": ("丘陵大学城示例", "landscape/WIR"),
    "ridgeCityDemo": ("山脊夜都示例", "density/山脊夜都/WIR"),
    "denseDemo": ("双岸山城示例", "density/双岸山城/WIR"),
    "stackDemo": ("立交山城示例", "highland/立交山城/WIR"),
    "slopeDemo": ("沿山小镇示例", "highland/沿山小镇/WIR"),
    "valleyDemo": ("河谷夜城示例", "terrain/河谷夜城/WIR"),
    "ridgeDemo": ("山镇示例", "terrain/山镇/WIR"),
    "cityDemo": ("霓虹街区示例", "urban/夜城/WIR"),
    "villageDemo": ("南欧小镇示例", "urban/小镇/WIR"),
    "shellDemo": ("城堡外观示例", "architecture/Exterior"),
    "castleDemo": ("城堡群示例", "architecture/WIR"),
    "outsideDemo": ("科研基地示例", "composed/outside/WIR"),
}


class ProjectSession:
    def __init__(
        self, home: Path, examples: Path, picker: FilePicker, *, library_factory=None
    ):
        self.home = home
        self.examples = examples
        self.picker = picker
        self.library_factory = library_factory
        self.current: Project | None = None
        self.library: Library | None = None

    def project(self) -> Project:
        require(self.current, "请先打开项目")
        return self.current

    def catalog(self) -> Library:
        require(self.library, "项目库不可用")
        return self.library

    def ensure_switchable(self):
        require(not self.current or not self.current.candidate, "请先处理当前候选")

    def open(self, path: Path, create=False):
        self.ensure_switchable()
        project = Project(path, create)
        warning = ""
        try:
            library = (self.library_factory or Library)(project)
        except Exception as exc:
            library = None
            warning = "项目库停用，正式文件仍可用。" + str(exc)
        self.close()
        self.current, self.library = project, library
        return warning

    def close(self):
        if self.library:
            self.library.close()
            self.library = None

    def switch(self, action: str, name=""):
        self.ensure_switchable()
        if action in EXAMPLES:
            title, source = EXAMPLES[action]
            folder = inside(self.home, title)
            if not folder.exists():
                shutil.copytree(self.examples / source, folder)
            return self.open(folder)
        if action == "new":
            name = name.strip()
            require(
                name
                and name not in (".", "..")
                and not any(c in name for c in '<>:"/\\|?*'),
                "项目名称无效",
            )
            folder = self.picker.folder()
            return self.open(inside(folder, name), True) if folder else None
        require(action == "open", "未知项目操作")
        file = self.picker.document(source=False)
        if file:
            require(file.name == "scene.wir.json", "请选择 scene.wir.json")
            return self.open(file.parent)
        return None
