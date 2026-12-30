"""Session information and settings for a desktop user or a studio member."""

from .. import VERSION
from ..common import Invalid, require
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
            result.update(self.settings.status())
        return result

    def present(self, info):
        """Omit host paths from a member's view of a managed project."""
        if self.account:
            entry = self.project.active
            info.update(path="工作室 / " + entry.name, name=entry.name)
            info["studio"] = self.capabilities()
        return info

    def probe_builder(self, path):
        if self.account:
            require(
                path == "server" and self.blender,
                "服务器未配置 Blender，请联系管理员。仍可查看和导出正式稿。",
            )
            path = str(self.blender)
        try:
            return self.settings.probe_builder(path)
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            action = (
                "请联系管理员检查服务端 Blender 的安装和运行权限"
                if self.account
                else "请核对 Blender 可执行文件路径和运行权限后重新检测"
            )
            raise Invalid(
                f"Blender 1 m 标尺试建或读回失败，{action}。仍可查看和导出正式稿。"
            ) from None

    def revoke(self):
        self.jobs.stop()
        self.settings.revoke()
