"""Resolve one sample at a time. Registration consumes the last eligible preview."""

from copy import deepcopy
from dataclasses import dataclass, field

import numpy as np

from ..common import require, uid
from ..creation import SLOTS, attach, empty_object
from ..geometry import PALETTE, Asset, basic, check_input, material
from ..library import check_trial
from ..parametric.kit import surface
from ..scene import Scene, material_images, project, table, world
from .projects import ProjectSession
from .settings import Settings


@dataclass(frozen=True)
class Sample:
    asset: Asset
    slots: list[str]
    kind: str
    registrable: bool = True
    materials: list[dict] = field(default_factory=list)
    textures: dict = field(default_factory=dict)

    @classmethod
    def extract(cls, scene, target):
        """Freeze an instance as an independent Mesh-1 in metres, Z up."""
        obj = table(scene.data["objects"])[target]
        require(
            obj["assetRef"] and not obj["geometry"].get("external"),
            "请选择单个内部实体。只读库原件请通过原件库复用",
        )
        asset = scene.assets[obj["assetRef"]]
        mesh = deepcopy(asset.mesh)
        params = deepcopy(asset.parameters)
        static = asset.tool.startswith(("showcase.", "compose.", "game."))
        require(
            static
            or asset.tool
            in ("hanging_ring", "box", "cylinder", "chair", "desk", "shelf"),
            "该对象不支持独立命名复用，请选择可单独放置的实体",
        )
        basis = world(scene.data)[target][:3, :3]
        scale = np.linalg.norm(basis, axis=0)
        if static:
            require(
                not mesh.get("thin")
                and obj["kind"] not in ("wall", "floor", "group", "hanging_lamp")
                and np.allclose(
                    (basis / scale).T @ (basis / scale), np.eye(3), atol=1e-7
                ),
                "仅支持可独立放置的实体，不支持薄面、墙地面或剪切变换",
            )
            xyz = np.reshape(mesh["positions"], (-1, 3)) * scale
            low, high = xyz.min(axis=0), xyz.max(axis=0)
            size = high - low
            require(
                np.all((size >= 1e-6) & (size <= 120)),
                "实体单轴尺寸须大于零且不超过 120 米",
            )
            center = (high + low) / 2
            center[2] = low[2]
            mesh["positions"] = (xyz - center).ravel().tolist()
            if not np.allclose(scale, 1.0):
                normals = np.reshape(mesh["normals"], (-1, 3)) / scale
                normals /= np.linalg.norm(normals, axis=1, keepdims=True)
                mesh["normals"] = normals.ravel().tolist()
            params["size"] = size.round(8).tolist()
        else:
            require(
                np.allclose(scale, 1.0), "该参数化物件经过缩放，无法按原参数独立复用"
            )
        slots = list(obj["materialSlots"])
        overrides = obj["geometry"].get("partColors", {})
        for part in mesh["parts"]:
            color = overrides.get(str(part["first"]))
            if color:
                if color not in slots:
                    slots.append(color)
                part["slot"] = slots.index(color)
        palette = table(scene.data["materials"])
        materials = [
            dict(palette[key], id=key.removeprefix("stock_"))
            for key in dict.fromkeys(slots)
        ]
        slots = [key.removeprefix("stock_") for key in slots]
        textures = {
            key: scene.assets[key] for row in materials for key in material_images(row)
        }
        require(
            all(t.record()["version"] == "SurfaceMap-1" for t in textures.values()),
            "仅支持内部静态底色贴图，请改用原件库复用",
        )
        return cls(
            Asset(mesh, asset.tool, params, asset.version),
            slots,
            obj["kind"],
            materials=materials,
            textures=textures,
        )

    def preview(self):
        obj = empty_object("sample", "样件", self.kind, None, [0, 0, 0])
        attach(obj, self.asset, self.slots, {})
        palette = (
            surface
            if self.asset.tool.startswith(("showcase.", "compose.", "game."))
            else material
        )
        scene = Scene(
            dict(
                rootId="sample",
                objects=[obj],
                materials=self.materials
                or [palette(key) for key in dict.fromkeys(self.slots)],
            ),
            {self.asset.id: self.asset, **self.textures},
        )
        snap = project(scene, dict(projectId=uid(), revision=0), select=False)
        snap["origin"] = "挂点" if self.kind == "hanging_lamp" else "底面中心"
        snap["sizeM"] = (
            np.ptp(np.reshape(self.asset.mesh["positions"], (-1, 3)), axis=0)
            .round(6)
            .tolist()
        )
        return snap


class AssetService:
    def __init__(self, projects: ProjectSession, settings: Settings):
        self.projects = projects
        self.settings = settings
        self.pending: Sample | None = None

    def reset(self):
        self.pending = None

    def register(self, name):
        sample = self.pending
        require(sample, "请先制作并预览")
        result = self.projects.catalog().register(
            name,
            sample.asset,
            sample.slots,
            sample.kind,
            materials=sample.materials,
            textures=sample.textures,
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
            mesh = check_trial(lib, trial, evidence)
            return Sample(mesh, ["brass", "bronze"], "hanging_lamp", registrable=False)
        if target:
            _, scene = self.projects.project().formal()
            return Sample.extract(scene, target)
        if asset:
            item = lib.data["assets"][asset]
            return Sample(
                lib.load_asset(item),
                item["slots"],
                item["kind"],
                materials=item.get("materials", []),
                textures=lib.load_textures(item),
            )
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
            if (
                item["tool"] == tool
                and item["parameters"] == params
                and not item.get("materials")
            ):
                return lib.load_asset(item)
        if tool == "hanging_ring":
            require(self.settings.builder, "请先检测 Blender")
            return self.settings.builder.build(tool, params)[0]
        return Asset(basic(tool, params), tool, params)
