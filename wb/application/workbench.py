"""Coordinate one local editing session, independently of its transports."""

import threading
from pathlib import Path

from .. import VERSION
from ..common import require
from .assets import AssetService
from .delivery import ExportService
from .jobs import JobController
from .knowledge import KnowledgeService
from .projects import EXAMPLES, FilePicker, ProjectSession
from .settings import Settings
from .view import workbench_state


class Workspace:
    def __init__(self, home: Path, examples: Path, picker: FilePicker):
        home.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.settings = Settings(home)
        self.projects = ProjectSession(home, examples, picker)
        self.jobs = JobController(home, self.lock)
        self.assets = AssetService(self.projects, self.settings)
        self.knowledge = KnowledgeService(self.projects)
        self.delivery = ExportService(self.projects)
        self.interactive = {
            "status": self.jobs.status,
            "confirm": self.jobs.confirm,
            "stop": self.jobs.stop,
            "state": self.state,
            "web": self.web,
            "revoke": self.revoke,
            "session": self.session,
        }
        self.idle = {
            "start": self.start,
            "accept": self.accept,
            "reject": self.reject,
            "undoEdit": self.undo,
            "testModel": self.settings.probe_model,
            "testBlender": self.settings.probe_builder,
            "export": self.delivery.export,
            "library": self.knowledge.list_items,
            "import": self.knowledge.import_text,
            "remove": self.knowledge.remove,
            "search": self.knowledge.search,
            "toggle": self.knowledge.toggle,
            "draft": self.assets.draft,
            "register": self.assets.register,
            "example": self.example,
            "new": self.create,
            "open": self.open,
            "chooseAssetLibrary": self.attach_library,
            "detachAssetLibrary": self.detach_library,
        }

    def execute(self, command: str, args: dict):
        with self.lock:
            if command in self.interactive:
                return self.interactive[command](**args)
            require(not self.jobs.flow, "请等待当前任务完成或停止")
            require(command in self.idle, "未知请求")
            return self.idle[command](**args)

    def state(self, candidate=True, previous=False, known=""):
        project = self.projects.project()
        with project.guard:
            require(
                not previous or (candidate and project.previous),
                "没有可对比的上一步候选",
            )
            return workbench_state(
                project,
                self.settings,
                self.projects.library,
                candidate,
                previous,
                set(known.split(",")) if known else frozenset(),
            )

    def session(self):
        return dict(
            version=VERSION,
            open=self.projects.current is not None,
            running=bool(self.jobs.flow),
            activeJob=(
                dict(id=self.jobs.flow.run.id, args=self.jobs.request)
                if self.jobs.flow and self.jobs.request is not None
                else None
            ),
            examples={k: v[0] for k, v in EXAMPLES.items()},
        )

    def _switch(self, action, name=""):
        warning = self.projects.switch(action, name)
        if warning is not None:
            self.assets.pending = self.delivery.pending = None
            self.jobs.completed = {}
        return warning

    def example(self, id):
        require(id in EXAMPLES, "未知示例")
        return self._switch(id)

    def create(self, name):
        return self._switch("new", name)

    def open(self):
        return self._switch("open")

    def attach_library(self):
        folder = self.projects.picker.folder()
        if folder:
            self.settings.pin.attach(folder)
        return self.settings.pin.status.copy()

    def detach_library(self):
        self.settings.pin.detach()
        return self.settings.pin.status.copy()

    def start(self, **args):
        return self.jobs.start(self.projects, self.settings, args)

    def accept(self, id, base):
        return self.projects.project().accept(id, base)

    def reject(self, id):
        self.projects.project().reject(id)

    def undo(self, id):
        self.projects.project().undo_edit(id)

    def web(self, value):
        require(not self.jobs.flow or not value, "任务中不能扩大授权")
        if not value:
            self.jobs.stop()
        self.knowledge.allow_web(value)

    def revoke(self):
        self.jobs.stop()
        self.settings.revoke()

    def close(self):
        with self.lock:
            self.jobs.stop()
            worker = self.jobs.thread
        if worker and worker.is_alive():
            worker.join(timeout=3)
        if not worker or not worker.is_alive():
            self.projects.close()
