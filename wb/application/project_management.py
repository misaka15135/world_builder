"""Project selection, exclusive editing and delivery of formal WIR revisions."""

from ..common import require, uid
from .delivery import ExportService, StudioDelivery
from .operations import Operation
from .projects import EXAMPLES, ProjectSession
from .studio_projects import StudioProjects, WirTransfer


class ProjectManagement:
    def __init__(
        self,
        session: ProjectSession,
        changed,
        *,
        catalogue: StudioProjects | None = None,
        owner=None,
    ):
        require((catalogue is None) == (owner is None), "工作室项目需要有效成员")
        self.session = session
        self._changed = changed
        self._catalogue = catalogue
        self._owner = owner
        self.active = None
        self.context = uid() if catalogue is not None else None
        self.delivery = (
            StudioDelivery(session) if catalogue is not None else ExportService(session)
        )

    def operations(self):
        result = {
            "new": Operation(self.create, editor=False),
            "example": Operation(self.example, editor=False),
            "export": Operation(self.delivery.export, editor=False, refresh=True),
        }
        if self._catalogue is None:
            result["open"] = Operation(self.open, editor=False)
        else:
            result.update(
                projects=Operation(
                    self._catalogue.list, editor=False, interactive=True
                ),
                select=Operation(self.select, editor=False),
                lease=Operation(self.lease, editor=False),
                upload=Operation(self.upload, editor=False),
                wir=Operation(self.pack, editor=False, refresh=True),
                download=Operation(
                    self.delivery.download, editor=False, interactive=True
                ),
            )
        return result

    def capabilities(self):
        entry = self.active
        writer = entry.writer if entry else None
        return dict(
            projectId=entry.key if entry else None,
            writer=writer.account.name if writer else None,
            writable=bool(writer and writer is self._owner),
        )

    def prepare(self, operation: Operation):
        if self._catalogue is None:
            return
        entry = self.active
        if operation.editor:
            require(entry and entry.writer is self._owner, "只读项目，请先取得编辑权")
        if operation.refresh and entry and entry.writer is not self._owner:
            if self.session.project().base["revision"] != entry.revision:
                self._load(entry)

    def _reset(self):
        self.delivery.reset()
        self._changed()

    def _desktop(self, action, name=""):
        warning = self.session.switch(action, name)
        if warning is not None:
            self._reset()
        return warning

    def open(self):
        return self._desktop("open")

    def create(self, name):
        if self._catalogue is None:
            return self._desktop("new", name)
        return self._create(name)

    def example(self, id):
        require(id in EXAMPLES, "未知示例")
        if self._catalogue is None:
            return self._desktop(id)
        title, folder = EXAMPLES[id]
        return self._create(title, example=self.session.examples / folder)

    def upload(self, stream):
        return self._create("导入工程", archive=stream)

    def _create(self, name, **source):
        self.session.ensure_switchable()
        key = self._catalogue.create(name, writer=self._owner, **source)
        return self.select(key, True)

    def _load(self, entry):
        warning = self.session.open(entry.path)
        self._reset()
        return (
            "共享资源暂不可用，创作、检索与登记已停用。正式场景仍可查看和导出，请联系管理员。"
            if warning
            else ""
        )

    def select(self, id, write):
        self.session.ensure_switchable()
        new = self._catalogue.entry(id)
        previous = self.active
        retained = previous is new and new.writer is self._owner
        if write:
            self._catalogue.claim(new, self._owner)
        try:
            warning = self._load(new)
        except Exception:
            if write and not retained:
                self._catalogue.release(new, self._owner)
            raise
        self.active = new
        self.context = uid()
        if previous is not new or not write:
            self._catalogue.release(previous, self._owner)
        return warning

    def lease(self, write):
        require(self.active, "请先打开共享项目")
        return self.select(self.active.key, write)

    def accept(self, id, base):
        result = self.session.project().accept(id, base)
        if self._catalogue is not None:
            self._catalogue.committed(self.active, self._owner, result["revision"])
        return result

    def pack(self, stream):
        return WirTransfer.pack(self.session.project(), stream)

    def close(self):
        self.session.close()
        if self._catalogue is not None:
            self._catalogue.release(self.active, self._owner)
        self.delivery.close()
