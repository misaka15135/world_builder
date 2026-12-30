"""Sources, skill verification and reusable assets in the selected project."""

from ..common import require
from .assets import AssetService
from .knowledge import KnowledgeService
from .operations import Operation


class ResourceManagement:
    def __init__(self, projects, settings, jobs, *, shared, attach):
        self.projects = projects
        self.settings = settings
        self.jobs = jobs
        self.shared = shared
        self.assets = AssetService(projects, settings)
        self.knowledge = KnowledgeService(projects)
        self._attach = attach

    def operations(self):
        result = {
            "library": Operation(self.knowledge.list_items, editor=False),
            "search": Operation(self.knowledge.search, editor=False),
            "remove": Operation(self.knowledge.remove),
            "web": Operation(self.web, interactive=True),
            "verifySkill": Operation(self.verify_skill),
            "toggle": Operation(self.knowledge.toggle),
            "draft": Operation(self.assets.draft, editor=False, refresh=True),
            "discardDraft": Operation(
                self.assets.reset, editor=False, interactive=True
            ),
            "register": Operation(self.assets.register),
        }
        if self.shared:
            result["source"] = Operation(self.knowledge.import_utf8)
        else:
            result["import"] = Operation(self.knowledge.import_text)
            result["chooseAssetLibrary"] = Operation(self._attach)
            result["detachAssetLibrary"] = Operation(self.detach_library)
        return result

    def reset(self):
        self.assets.reset()

    def verify_skill(self, **args):
        require(
            isinstance(args.get("study"), dict)
            and not any(
                args.get(k) for k in ("text", "target", "source", "component", "locate")
            ),
            "试样请求必须独立提交",
        )
        return self.jobs.start(self.projects, self.settings, args)

    def web(self, value):
        require(not self.jobs.running or not value, "任务中不能扩大授权")
        if not value:
            self.jobs.stop()
        self.knowledge.allow_web(value)

    def attach_library(self):
        folder = self.projects.picker.folder()
        if folder:
            self.settings.pin.attach(folder)
        return self.settings.pin.status.copy()

    def detach_library(self):
        self.settings.pin.detach()
        return self.settings.pin.status.copy()
