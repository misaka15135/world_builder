"""Protect overwrite decisions across formats, project switches and revisions."""

from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Protocol

from ..common import require, uid
from ..export import GlbExporter, signature
from ..minecraft import MinecraftExporter
from ..obj import ObjExporter
from ..project import Project
from ..unity_bundle import UnityBundleExporter
from .projects import ProjectSession


class Exporter(Protocol):
    suffix: str

    def write(self, project: Project, path: Path, expected=None) -> dict: ...


@dataclass(frozen=True)
class PendingExport:
    path: Path
    signature: tuple
    base: dict
    format: str


class ExportService:
    def __init__(
        self, projects: ProjectSession, formats: dict[str, Exporter] | None = None
    ):
        self.projects = projects
        self.formats = formats or {
            "glb": GlbExporter(),
            "obj": ObjExporter(),
            "unity_bundle": UnityBundleExporter(),
            "minecraft": MinecraftExporter(),
        }
        self.pending: PendingExport | None = None

    def reset(self):
        self.pending = None

    def close(self):
        self.reset()

    def export(self, format="glb", overwrite=False):
        project = self.projects.project()
        require(format in self.formats, "未知导出格式")
        adapter = self.formats[format]
        pending, self.pending = self.pending, None
        if overwrite:
            require(
                pending and pending.format == format and pending.base == project.base,
                "覆盖决定已过期",
            )
            return adapter.write(project, pending.path, pending.signature)
        folder = self.projects.picker.folder()
        if not folder:
            return None
        path = (
            folder
            / f"{project.file.root.name}-r{project.doc['revision']}{adapter.suffix}"
        )
        require(not path.is_symlink(), "拒绝链接路径")
        if path.exists():
            self.pending = PendingExport(path, signature(path), project.base, format)
            return dict(existing=str(path))
        return adapter.write(project, path)


class StudioDelivery(ExportService):
    """Export into this member's temporary directory and return an opaque key."""

    def __init__(self, projects, formats=None):
        super().__init__(projects, formats)
        self._files = TemporaryDirectory(dir=projects.home)
        self._outputs: dict[str, Path] = {}

    def _discard(self, key):
        path = self._outputs.pop(key)
        try:
            path.unlink(missing_ok=True)
        except OSError:
            # The key is already invalid. Retry file removal at session cleanup.
            pass

    def reset(self):
        super().reset()
        for key in tuple(self._outputs):
            self._discard(key)

    def export(self, format="glb", overwrite=False):
        require(not overwrite, "工作室按次生成独立的下载文件")
        require(format in self.formats, "未知导出格式")
        project = self.projects.project()
        adapter = self.formats[format]
        key = uid()
        path = Path(self._files.name) / (key + adapter.suffix)
        report = adapter.write(project, path)
        self._outputs[key] = path
        while len(self._outputs) > 5:
            self._discard(next(iter(self._outputs)))
        report.pop("path", None)
        return dict(
            report,
            downloadKey=key,
            filename=f"WorldBuilder-r{project.doc['revision']}{adapter.suffix}",
        )

    def download(self, id):
        path = self._outputs.get(id)
        require(path and path.is_file(), "下载记录已过期，请重新导出")
        return path.read_bytes()

    def close(self):
        self._outputs.clear()
        self._files.cleanup()
