"""Compose the four application boundaries and enforce their operation policies."""

import threading
from pathlib import Path
from types import MappingProxyType

from ..common import require
from .jobs import JobController
from .project_management import ProjectManagement
from .projects import FilePicker, ProjectSession
from .resource_management import ResourceManagement
from .scene_creation import SceneCreation
from .settings import Settings
from .user_management import UserManagement


class Workspace:
    def __init__(
        self,
        home: Path,
        examples: Path,
        picker: FilePicker,
        *,
        settings=None,
        projects=None,
        catalogue=None,
        owner=None,
        server_blender=None,
        warnings=(),
    ):
        home.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self._closed = False
        self.settings = settings if settings is not None else Settings(home)
        self.projects = (
            projects if projects is not None else ProjectSession(home, examples, picker)
        )
        self.jobs = JobController(home, self.lock)
        self.project = ProjectManagement(
            self.projects, self._project_changed, catalogue=catalogue, owner=owner
        )
        self.user = UserManagement(
            self.settings,
            self.jobs,
            self.project,
            account=owner.account if owner is not None else None,
            blender=server_blender,
            warnings=warnings,
        )
        self.scene = SceneCreation(
            self.project, self.settings, self.jobs, self.user.present
        )
        self.resources = ResourceManagement(
            self.projects,
            self.settings,
            self.jobs,
            shared=catalogue is not None,
            attach=self.attach_library,
        )
        operations = {}
        for service in (self.user, self.project, self.scene, self.resources):
            commands = service.operations()
            require(not operations.keys() & commands.keys(), "工作区操作名重复")
            operations.update(commands)
        self.operations = MappingProxyType(operations)

    def _project_changed(self):
        self.resources.reset()
        self.jobs.reset()

    def execute(self, command: str, args: dict):
        with self.lock:
            require(not self._closed, "当前工作区已关闭")
            # Desktop and v1 historically shared one start command for both kinds.
            if command == "start" and args.get("study") is not None:
                command = "verifySkill"
            operation = self.operations.get(command)
            require(operation, "未知请求")
            if command == "draft":
                # A failed refresh or busy workspace must also retire the old sample.
                self.resources.reset()
            require(
                operation.interactive or not self.jobs.running,
                "请等待当前任务完成或停止",
            )
            self.project.prepare(operation)
            return operation.handler(**args)

    def close(self):
        with self.lock:
            if self._closed:
                return
            self._closed = True
        self.jobs.shutdown(self.project.close)

    # Existing embedded callers use the service aliases and local picker hook.
    assets = property(lambda self: self.resources.assets)
    knowledge = property(lambda self: self.resources.knowledge)
    delivery = property(lambda self: self.project.delivery)

    def attach_library(self):
        return self.resources.attach_library()

    def detach_library(self):
        return self.execute("detachAssetLibrary", {})

    def session(self):
        return self.execute("session", {})

    def state(self, candidate=True, previous=False, known=""):
        return self.execute(
            "state", dict(candidate=candidate, previous=previous, known=known)
        )

    def create(self, name):
        return self.execute("new", dict(name=name))

    def open(self):
        return self.execute("open", {})

    def example(self, id):
        return self.execute("example", dict(id=id))

    def start(self, **args):
        return self.execute("start", args)

    def accept(self, id, base):
        return self.execute("accept", dict(id=id, base=base))

    def reject(self, id):
        return self.execute("reject", dict(id=id))

    def undo(self, id):
        return self.execute("undoEdit", dict(id=id))

    def web(self, value):
        return self.execute("web", dict(value=value))

    def revoke(self):
        return self.execute("revoke", {})
