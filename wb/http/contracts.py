"""Closed HTTP request types. OpenAPI and the JavaScript client use these routes."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..model import DEFAULT_HOST

Identifier = Annotated[str, Field(min_length=1, max_length=1024)]


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Named(Payload):
    name: Identifier


class Identified(Payload):
    id: Identifier


class Revision(Payload):
    projectId: Identifier
    revision: int = Field(ge=0)
    contentHash: Identifier
    commitId: str | None


class Acceptance(Identified):
    base: Revision


class Start(Payload):
    text: str = Field("", max_length=4000)
    requestId: str | None = Field(None, pattern=r"^[A-Za-z0-9_-]{1,64}$")
    locate: bool = False
    target: Identifier | None = None
    component: Identifier | None = None
    source: Identifier | None = None
    study: dict | None = None

    @model_validator(mode="after")
    def check_intent(self):
        if self.locate and (self.target or self.component or self.study is not None):
            raise ValueError("按描述定位时请勿另传目标、构件或试样")
        if self.study is not None:
            if self.text or self.target or self.component or self.source:
                raise ValueError("试样请求必须独立提交")
        elif not self.text.strip() or (
            (self.component or self.source) and not (self.target or self.locate)
        ):
            raise ValueError("缺少创作描述或修改目标")
        return self


class Amendment(Payload):
    draft: dict
    instruction: str = Field("", max_length=4000)


class Confirmation(Identified):
    choiceId: Identifier
    choice: Identifier | None = None
    revision: Amendment | None = None


class Probe(Payload):
    model: Identifier
    host: str = Field(DEFAULT_HOST, max_length=253)
    key: str = Field(
        "", max_length=256, repr=False, json_schema_extra={"writeOnly": True}
    )
    send: bool
    vision: bool = False


class Blender(Payload):
    path: Identifier


class Authorization(Payload):
    value: bool


class Share(Payload):
    share: bool


class Source(Payload):
    title: Identifier


class Search(Payload):
    query: str = Field(min_length=1, max_length=4000)


class Draft(Payload):
    target: Identifier | None = None
    asset: Identifier | None = None
    skill: Identifier | None = None
    trial: Identifier | None = None
    tool: Identifier | None = None
    parameters: dict | None = None
    color: Identifier | None = None

    @model_validator(mode="after")
    def one_source(self):
        fields = self.model_fields_set
        if fields not in (
            {"target"},
            {"asset"},
            {"skill", "trial"},
            {"tool", "parameters", "color"},
        ):
            raise ValueError("请选择一种样件来源")
        if any(getattr(self, field) is None for field in fields):
            raise ValueError("样件字段不能为空")
        return self


class Export(Payload):
    format: Literal["glb", "obj", "unity_bundle", "minecraft"] = "glb"
    overwrite: bool = False


# Commands are internal operation IDs, never dynamically resolved attribute names.
POST = {
    "new": ("projects", Named),
    "open": ("projects/open", Payload),
    "example": ("projects/examples", Identified),
    "accept": ("candidates/accept", Acceptance),
    "reject": ("candidates/reject", Identified),
    "undoEdit": ("candidates/undo", Identified),
    "start": ("jobs", Start),
    "confirm": ("jobs/confirm", Confirmation),
    "stop": ("jobs/stop", Identified),
    "testModel": ("settings/model", Probe),
    "testBlender": ("settings/blender", Blender),
    "chooseAssetLibrary": ("settings/assets/attach", Payload),
    "detachAssetLibrary": ("settings/assets/detach", Payload),
    "web": ("settings/web", Authorization),
    "revoke": ("settings/revoke", Payload),
    "import": ("library/sources", Share),
    "remove": ("library/sources/remove", Source),
    "search": ("library/search", Search),
    "toggle": ("library/skills/toggle", Identified),
    "draft": ("assets/preview", Draft),
    "register": ("assets", Named),
    "export": ("exports", Export),
}
GET = {
    "session": "session",
    "state": "scene",
    "status": "jobs/current",
    "library": "library",
}
