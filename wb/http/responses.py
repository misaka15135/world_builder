"""Stable v2 response fields. Do not re-encode large preview arrays to describe them."""

from typing import Literal

from pydantic import BaseModel, Field, TypeAdapter

from .contracts import Revision


class PublicInfo(BaseModel):
    studio: Literal[True]
    hosts: list[str]


class LoginResult(BaseModel):
    token: str
    username: str


class Access(BaseModel):
    username: str
    projectId: str | None
    writable: bool
    writer: str | None
    warnings: list[str]


class Session(BaseModel):
    version: str
    open: bool
    running: bool
    activeJob: dict | None
    examples: dict[str, str]


class MemberSession(Session):
    studio: Access


class ProjectRow(BaseModel):
    id: str
    name: str
    revision: int
    writer: str | None


class PreviewFrame(BaseModel):
    format: Literal["Preview-1", "PreviewDelta-1"]
    snapshotId: str
    objects: list[dict]
    meshes: list[dict]
    textures: list[dict]
    materials: list[dict]


class Candidate(BaseModel):
    id: str
    changes: list[str]
    previousId: str | None
    canUndo: bool
    evidence: dict


class Scene(BaseModel):
    name: str
    base: Revision
    view: Literal["formal", "candidate", "previous"]
    formalCount: int
    candidate: Candidate | None
    objects: list[dict]
    snap: PreviewFrame | None
    cfg: dict
    ready: bool
    blenderReady: bool
    web: bool


class SharedScene(Scene):
    studio: Access


class Progress(BaseModel):
    running: bool = False
    id: str | None = None
    requestId: str | None = None
    stage: str | None = None
    plan: dict | None = None
    elapsedMs: int | None = None
    frames: list[dict] = Field(default_factory=list)
    report: dict | None = None
    error: str | None = None


class Receipt(BaseModel):
    source: Revision
    scope: str
    verified: bool
    sha256: str


class LocalFile(Receipt):
    path: str


class ExistingFile(BaseModel):
    existing: str


class Downloadable(Receipt):
    filename: str
    download: str


class Catalogue(BaseModel):
    sources: list[str]
    assets: dict[str, dict]
    skills: dict[str, dict]


class Matches(BaseModel):
    hits: list[dict]
    missing: list[str]


class RegisteredAsset(BaseModel):
    id: str
    assetRef: str
    name: str
    slots: list[str]
    tool: str


def describe_data(schema, studio):
    types = {
        "session": PublicInfo | MemberSession if studio else Session,
        "login": LoginResult,
        "logout": dict,
        "settings": dict | None,
        "projects": list[ProjectRow],
        "project": str | dict if studio else str | None,
        "export": Downloadable if studio else LocalFile | ExistingFile | None,
        "scene": SharedScene if studio else Scene,
        "decision": Revision | None,
        "job": str | None,
        "status": Progress,
        "resources": Catalogue,
        "sources": Matches | None,
        "skills": PreviewFrame | str | None,
        "assets": PreviewFrame | RegisteredAsset,
    }
    for verbs in schema["paths"].values():
        for op in verbs.values():
            name = op["operationId"]
            if name == "download":
                continue
            data = TypeAdapter(types[name]).json_schema(
                ref_template="#/components/schemas/{model}"
            )
            schema["components"]["schemas"].update(data.pop("$defs", {}))
            content = op["responses"]["200"]["content"]["application/json"]
            content["schema"]["properties"]["data"] = data
