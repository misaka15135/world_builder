"""WB HTTP v2. Each write resource has its own closed set of typed requests."""

from typing import Annotated, Literal

from fastapi import Body
from pydantic import Field, model_validator

from .contracts import (
    Acceptance,
    Authorization,
    Blender,
    Confirmation,
    Identified,
    Identifier,
    Named,
    Payload,
    Probe,
    Search,
    Share,
    Source,
)


# User settings. Only desktop clients can select host paths.
class SetModel(Probe):
    action: Literal["model"]


class CheckServer(Payload):
    action: Literal["blender"]


class CheckLocal(Blender):
    action: Literal["blender"]


class WebPermission(Authorization):
    action: Literal["web"]


class Revoke(Payload):
    action: Literal["revoke"]


class LibraryConnection(Payload):
    action: Literal["attach", "detach"]


StudioSettings = Annotated[
    SetModel | CheckServer | WebPermission | Revoke, Body(discriminator="action")
]
LocalSettings = Annotated[
    SetModel | CheckLocal | WebPermission | Revoke | LibraryConnection,
    Body(discriminator="action"),
]


# Selection and editing rights.
class NewProject(Named):
    action: Literal["new"]


class Example(Identified):
    action: Literal["example"]


class OpenLocal(Payload):
    action: Literal["open"]


class OpenShared(Identified):
    action: Literal["open"]
    write: bool


class EditLease(Payload):
    action: Literal["lease"]
    write: bool


StudioProject = Annotated[
    NewProject | Example | OpenShared | EditLease, Body(discriminator="action")
]
LocalProject = Annotated[NewProject | Example | OpenLocal, Body(discriminator="action")]


class Delivery(Payload):
    format: Literal["glb", "obj", "unity_bundle", "minecraft"] = "glb"


# Author a scene, then decide a specific candidate against its formal base.
class Accept(Acceptance):
    action: Literal["accept"]


class Previous(Identified):
    action: Literal["reject", "undo"]


Decision = Annotated[Accept | Previous, Body(discriminator="action")]


class Submission(Payload):
    requestId: str | None = Field(None, pattern=r"^[A-Za-z0-9_-]{1,64}$")


class Author(Submission):
    text: str = Field(max_length=4000, pattern=r"\S")


class Generate(Author):
    action: Literal["generate"]


class Edit(Author):
    action: Literal["edit"]
    target: Identifier
    component: Identifier | None = None
    source: Identifier | None = None


class Locate(Author):
    action: Literal["locate"]
    source: Identifier | None = None


class Confirm(Confirmation):
    action: Literal["confirm"]


class Stop(Identified):
    action: Literal["stop"]


Job = Annotated[Generate | Edit | Locate | Confirm | Stop, Body(discriminator="action")]


# Sources, verified trials and reusable assets have different write boundaries.
class Upload(Share):
    action: Literal["upload"]
    title: str = Field(min_length=1, max_length=128)
    text: str = Field(min_length=1, max_length=4_000_000)


class ImportLocal(Share):
    action: Literal["import"]


class Remove(Source):
    action: Literal["remove"]


class Find(Search):
    action: Literal["search"]


StudioSource = Annotated[Upload | Remove | Find, Body(discriminator="action")]
LocalSource = Annotated[ImportLocal | Remove | Find, Body(discriminator="action")]


class Ring(Payload):
    ring_radius_m: float
    tube_radius_m: float
    drop_m: float
    rib_count: int


class Verify(Submission):
    action: Literal["verify"]
    study: Ring


class Trial(Payload):
    action: Literal["preview"]
    skill: Identifier
    trial: Identifier


class Toggle(Identified):
    action: Literal["toggle"]


Skill = Annotated[Verify | Trial | Toggle, Body(discriminator="action")]


class Size(Payload):
    size: list[float] = Field(min_length=3, max_length=3)


class Make(Payload):
    action: Literal["make"]
    tool: Literal["box", "cylinder", "shelf", "desk", "chair", "hanging_ring"]
    parameters: Ring | Size
    color: Identifier

    @model_validator(mode="after")
    def match_parameters(self):
        if (self.tool == "hanging_ring") != isinstance(self.parameters, Ring):
            raise ValueError("工具与样件参数不匹配")
        return self


class Extract(Payload):
    action: Literal["extract"]
    target: Identifier


class Preview(Payload):
    action: Literal["preview"]
    asset: Identifier


class Register(Named):
    action: Literal["register"]


Asset = Annotated[Make | Extract | Preview | Register, Body(discriminator="action")]
