"""Single-process studio. Browser sessions share committed projects and resources."""

from pathlib import Path

from ..common import Invalid, require
from ..geometry import BlenderBuilder
from ..model import DEFAULT_HOST
from .identity import Accounts, Sessions, Unauthorized
from .projects import ProjectSession
from .settings import Settings
from .studio_projects import StudioProjects
from .studio_resources import StudioResources
from .workbench import Workspace

DEFAULT_HOSTS = (DEFAULT_HOST, "api.openai.com")


class ServerFiles:
    """No browser operation may open a system dialog or select a host path."""

    def folder(self):
        raise Invalid("工作室文件由服务端托管")

    def document(self, *, source):
        raise Invalid("请通过工作室上传资料或选择共享项目")


class Studio:
    def __init__(
        self, root, examples, *, asset_root=None, blender=None, hosts=DEFAULT_HOSTS
    ):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.examples = examples
        self.blender = blender
        self.hosts = frozenset(s.lower() for s in hosts)
        self.projects = StudioProjects(self.root)
        self.resources = StudioResources(self.root, asset_root)
        self.sessions = Sessions(
            Accounts(self.root), lambda account: Member(self, account)
        )

    def info(self):
        return dict(studio=True, hosts=sorted(self.hosts))

    def bind(self, token, context):
        return MemberRequest(self.sessions, token, context)

    def close(self):
        self.sessions.expire(all_sessions=True)
        self.resources.close()


class MemberRequest:
    """Validate the live session and the selected project together at dispatch."""

    def __init__(self, sessions, token, context):
        self.sessions = sessions
        self.token = token
        self.expected = context
        self.member = sessions.lookup(token)
        self.context = None

    def execute(self, op, args):
        with self.member.lock:
            # Uploads and queued requests may outlive login rotation or a switch.
            if self.sessions.lookup(self.token) is not self.member:
                raise Unauthorized("请重新登录")
            require(
                (op == "session" and not self.expected)
                or self.expected == self.member.context,
                "当前工作区已改变，请刷新页面并核对项目后重试",
            )
            result = self.member.execute(op, args)
            self.context = self.member.context
            return result


class Member:
    """Own the authenticated workspace for the lifetime of a studio session."""

    def __init__(self, studio, account):
        self.account = account
        self.closed = False
        home = studio.root / "members" / account.key
        home.mkdir(parents=True, exist_ok=True)
        picker = ServerFiles()
        settings = Settings(
            home, owner=account.key, pin=studio.resources.pin, hosts=studio.hosts
        )
        settings.data["blender"] = str(studio.blender or "")
        if studio.blender:
            settings.builder = BlenderBuilder(str(studio.blender))
        warnings = []
        if studio.projects.warnings:
            warnings.append(
                f"{len(studio.projects.warnings)} 个项目未能载入，请联系管理员核对清单。"
            )
        if studio.resources.warning:
            warnings.append(studio.resources.warning)
        self.workspace = Workspace(
            home,
            studio.examples,
            picker,
            settings=settings,
            projects=ProjectSession(
                home, studio.examples, picker, library_factory=studio.resources.open
            ),
            catalogue=studio.projects,
            owner=self,
            server_blender=studio.blender,
            warnings=warnings,
        )
        self.lock = self.workspace.lock

    @property
    def context(self):
        return self.workspace.project.context

    @property
    def active(self):
        return self.workspace.project.active

    def capabilities(self):
        return self.workspace.user.capabilities()

    def execute(self, op, args):
        with self.lock:
            if self.closed:
                raise Unauthorized("当前会话已结束")
            return self.workspace.execute(op, args)

    def close(self):
        with self.lock:
            if self.closed:
                return
            self.closed = True
        self.workspace.close()
