"""Generate or edit candidates, guide a running task and inspect the result."""

from ..common import require
from .operations import Operation
from .view import workbench_state


class SceneCreation:
    def __init__(self, project, settings, jobs, present):
        self.project = project
        self.settings = settings
        self.jobs = jobs
        self._present = present

    def operations(self):
        return {
            "state": Operation(
                self.state, editor=False, interactive=True, refresh=True
            ),
            "start": Operation(self.start),
            "status": Operation(self.jobs.status, editor=False, interactive=True),
            "confirm": Operation(self.jobs.confirm, interactive=True),
            "stop": Operation(self.jobs.stop, interactive=True),
            "accept": Operation(self.project.accept),
            "reject": Operation(self.reject),
            "undoEdit": Operation(self.undo),
        }

    def state(self, candidate=True, previous=False, known=""):
        session = self.project.session
        project = session.project()
        with project.guard:
            require(
                not previous or (candidate and project.previous),
                "没有可对比的上一步候选",
            )
            info = workbench_state(
                project,
                self.settings,
                session.library,
                candidate,
                previous,
                set(known.split(",")) if known else frozenset(),
            )
            if self.project.context is None:
                info["openId"] = session.open_id
            info["resourcesAvailable"] = session.library is not None
            return self._present(info)

    def start(self, **args):
        return self.jobs.start(self.project.session, self.settings, args)

    def reject(self, id):
        self.project.session.project().reject(id)

    def undo(self, id):
        self.project.session.project().undo_edit(id)
