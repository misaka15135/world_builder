"""Session information and settings for a desktop user or a studio member."""

from .. import VERSION
from ..common import require
from .operations import Operation
from .projects import EXAMPLES


class UserManagement:
    def __init__(
        self, settings, jobs, project, *, account=None, blender=None, warnings=()
    ):
        self.settings = settings
        self.jobs = jobs
        self.project = project
        self.account = account
        self.blender = blender
        self.warnings = tuple(warnings)

    def operations(self):
        return {
            "session": Operation(self.session, editor=False, interactive=True),
            "revoke": Operation(self.revoke, editor=False, interactive=True),
            "testModel": Operation(self.settings.probe_model, editor=False),
            "testBlender": Operation(self.probe_builder, editor=False),
        }

    def capabilities(self):
        return dict(
            username=self.account.name,
            warnings=list(self.warnings),
            **self.project.capabilities(),
        )

    def session(self):
        result = dict(
            version=VERSION,
            open=self.project.session.current is not None,
            examples={k: v[0] for k, v in EXAMPLES.items()},
            **self.jobs.session(),
        )
        if self.account:
            result["studio"] = self.capabilities()
        return result

    def present(self, info):
        """Omit host paths from a member's view of a managed project."""
        if self.account:
            entry = self.project.active
            info.update(path="工作室 / " + entry.name, name=entry.name)
            info["cfg"]["blender"] = "server" if self.blender else ""
            info["assetLibrary"].pop("path", None)
            info["studio"] = self.capabilities()
        return info

    def probe_builder(self, path):
        if self.account:
            require(
                path == "server" and self.blender,
                "请由管理员配置服务端 Blender",
            )
            path = str(self.blender)
        return self.settings.probe_builder(path)

    def revoke(self):
        self.jobs.stop()
        self.settings.revoke()
