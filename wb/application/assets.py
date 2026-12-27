"""Resolve one sample at a time. Registration consumes the last eligible preview."""

from dataclasses import dataclass

from ..common import decode, digest, inside, require, uid
from ..creation import SLOTS, attach, empty_object
from ..geometry import PALETTE, Asset, basic, check_input, material
from ..parametric.kit import surface
from ..scene import Scene, project, table
from .projects import ProjectSession
from .settings import Settings


@dataclass(frozen=True)
class Sample:
    asset: Asset
    slots: list[str]
    kind: str
    registrable: bool = True

    def preview(self):
        obj = empty_object("sample", "样件", self.kind, None, [0, 0, 0])
        attach(obj, self.asset, self.slots, {})
        palette = (
            surface
            if self.asset.tool.startswith(("showcase.", "compose."))
            else material
        )
        scene = Scene(
            dict(
                rootId="sample",
                objects=[obj],
                materials=[palette(key) for key in dict.fromkeys(self.slots)],
            ),
            {self.asset.id: self.asset},
        )
        return project(scene, dict(projectId=uid(), revision=0), select=False)


class AssetService:
    def __init__(self, projects: ProjectSession, settings: Settings):
        self.projects = projects
        self.settings = settings
        self.pending: Sample | None = None

    def register(self, name):
        sample = self.pending
        require(sample, "请先制作并预览")
        result = self.projects.catalog().register(
            name, sample.asset, sample.slots, sample.kind
        )
        self.pending = None
        return result

    def draft(self, **request):
        self.pending = None
        sample = self._resolve(**request)
        snapshot = sample.preview()
        if sample.registrable:
            self.pending = sample
        return snapshot

    def _resolve(
        self,
        *,
        trial=None,
        skill=None,
        target=None,
        asset=None,
        tool=None,
        parameters=None,
        color=None,
    ) -> Sample:
        lib = self.projects.catalog()
        if trial:
            evidence = lib.data["skills"][skill]["verified"][trial]
            ref = evidence["asset"]
            data = inside(lib.root, "samples/" + ref + ".json").read_bytes()
            require(digest(data) == ref, "样件证据损坏")
            mesh = Asset(decode(data), "hanging_ring", evidence["parameters"])
            return Sample(mesh, ["brass", "bronze"], "hanging_lamp", registrable=False)
        if target:
            _, scene = self.projects.project().formal()
            obj = table(scene.data["objects"])[target]
            return Sample(
                scene.assets[obj["assetRef"]], obj["materialSlots"], obj["kind"]
            )
        if asset:
            item = lib.data["assets"][asset]
            return Sample(lib.load_asset(item), item["slots"], item["kind"])
        check_input(tool, parameters)
        require(color in PALETTE, "材质未登记")
        kind = "hanging_lamp" if tool == "hanging_ring" else tool
        return Sample(
            self._geometry(tool, parameters), [color, *SLOTS.get(tool, [])], kind
        )

    def _geometry(self, tool, params) -> Asset:
        scene = self.projects.project().value
        if scene:
            for asset in scene.assets.values():
                if (
                    isinstance(asset, Asset)
                    and asset.tool == tool
                    and asset.parameters == params
                ):
                    return asset
        lib = self.projects.catalog()
        for item in lib.data["assets"].values():
            if item["tool"] == tool and item["parameters"] == params:
                return lib.load_asset(item)
        if tool == "hanging_ring":
            require(self.settings.builder, "请先检测 Blender")
            return self.settings.builder.build(tool, params)[0]
        return Asset(basic(tool, params), tool, params)
