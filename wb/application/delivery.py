"""Protect overwrite decisions across formats, project switches and revisions."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from ..common import require
from ..export import GlbExporter, signature
from ..obj import ObjExporter
from ..project import Project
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
        self.formats = formats or {"glb": GlbExporter(), "obj": ObjExporter()}
        self.pending: PendingExport | None = None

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
