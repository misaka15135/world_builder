"""Studio-1 adds account, catalogue, lease and file transport to WB HTTP v1."""

from tempfile import SpooledTemporaryFile

from fastapi import FastAPI, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from pydantic import Field
from starlette.background import BackgroundTask

from ..common import require
from .api import result
from .contracts import Identified, Payload, Share


class Login(Payload):
    username: str = Field(min_length=1, max_length=48)
    password: str = Field(
        min_length=1, max_length=256, repr=False, json_schema_extra={"writeOnly": True}
    )


class Lease(Payload):
    write: bool


class OpenProject(Identified, Lease):
    pass


class SourceUpload(Share):
    title: str = Field(min_length=1, max_length=128)
    text: str = Field(min_length=1, max_length=4_000_000)


def mount(app: FastAPI, studio):
    @app.get("/studio/info", operation_id="studioInfo")
    def info():
        return result(studio.info())

    @app.post("/studio/login", operation_id="login")
    def login(request: Request, data: Login):
        peer = request.client.host if request.client else "local"
        return result(studio.sessions.login(data.username, data.password, peer))

    @app.post("/studio/logout", operation_id="logout")
    def logout(request: Request, data: Payload):
        studio.sessions.logout(request.state.token)
        return result({})

    @app.get("/studio/projects", operation_id="projectList")
    def projects(request: Request):
        return result(request.state.workspace.execute("projects", {}))

    @app.post("/studio/open", operation_id="openProject")
    def select(request: Request, data: OpenProject):
        request.state.workspace.execute("select", data.model_dump())
        return result({})

    @app.post("/studio/lease", operation_id="changeLease")
    def lease(request: Request, data: Lease):
        request.state.workspace.execute("lease", data.model_dump())
        return result({})

    @app.post("/studio/source", operation_id="uploadSource")
    def upload_source(request: Request, data: SourceUpload):
        return result(request.state.workspace.execute("source", data.model_dump()))

    app.add_api_route(
        "/studio/download/{key}",
        download,
        methods=["GET"],
        operation_id="downloadExport",
    )
    app.add_api_route("/studio/wir", upload, methods=["POST"], operation_id="uploadWIR")
    app.add_api_route("/studio/wir", wir, methods=["GET"], operation_id="downloadWIR")


def download(request: Request, key: str):
    raw = request.state.workspace.execute("download", dict(id=key))
    return Response(
        raw,
        media_type="application/octet-stream",
        headers={"Content-Disposition": "attachment"},
    )


async def upload(request: Request):
    size = int(request.headers["content-length"])
    with SpooledTemporaryFile(max_size=4 * 1024 * 1024) as stream:
        async for chunk in request.stream():
            size -= len(chunk)
            require(size >= 0, "上传超过声明的大小")
            await run_in_threadpool(stream.write, chunk)
        require(size == 0, "上传未完成")
        stream.seek(0)
        await run_in_threadpool(
            request.state.workspace.execute, "upload", dict(stream=stream)
        )
    return result({})


def wir(request: Request):
    stream = SpooledTemporaryFile(max_size=4 * 1024 * 1024)
    try:
        source = request.state.workspace.execute("wir", dict(stream=stream))
        stream.seek(0)
    except Exception:
        stream.close()
        raise
    return StreamingResponse(
        iter(lambda: stream.read(262144), b""),
        media_type="application/zip",
        background=BackgroundTask(stream.close),
        headers={
            "Content-Disposition": 'attachment; filename="WorldBuilder-WIR.zip"',
            "X-WB-Revision": str(source["revision"]),
            "X-WB-Content-Hash": source["contentHash"],
        },
    )


def describe_studio(schema):
    schema["components"]["securitySchemes"] = {
        "StudioSession": dict(
            type="http", scheme="bearer", description="工作室登录会话"
        )
    }
    schema["security"] = [{"StudioSession": []}]
    binary = dict(schema=dict(type="string", format="binary"))
    routes = schema["paths"]
    header = {"type": "string", "pattern": "^[a-f0-9]{32}$"}
    for route, operations in routes.items():
        if route in {"/studio/info", "/studio/login", "/studio/logout"}:
            continue
        for operation in operations.values():
            operation.setdefault("parameters", []).append(
                {
                    "in": "header",
                    "name": "X-WB-Context",
                    "schema": header,
                    "required": route != "/api/v1/session",
                    "description": "首次从 session 响应读取。项目切换或编辑权改变后使用新的响应值，旧值返回 409。",
                }
            )
            operation["responses"]["200"].setdefault("headers", {})["X-WB-Context"] = {
                "schema": header,
                "description": "执行此操作后的工作区标识。",
            }
    for url, verb in (("/studio/info", "get"), ("/studio/login", "post")):
        routes[url][verb]["security"] = []
    routes["/studio/wir"]["post"]["requestBody"] = dict(
        required=True, content={"application/zip": binary}
    )
    for url, kind in (
        ("/studio/wir", "application/zip"),
        ("/studio/download/{key}", "application/octet-stream"),
    ):
        routes[url]["get"]["responses"]["200"]["content"] = {kind: binary}
