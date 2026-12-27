"""WB HTTP v1. Only packaged UI assets and declared, authenticated operations."""

import secrets
from pathlib import Path

import orjson
from fastapi import FastAPI, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.utils import get_openapi
from fastapi.responses import FileResponse, JSONResponse

from .. import VERSION
from ..application.workbench import Workspace
from ..common import Invalid, decode
from .contracts import GET, POST

PREFIX = "/api/v1/"
MAX_BYTES = 2_000_000
PUBLIC = {
    "/": "index.html",
    "/app.bundle.js": "app.bundle.js",
    "/style.css": "style.css",
    "/fonts/sc400.woff2": "fonts/sc400.woff2",
    "/fonts/sc600.woff2": "fonts/sc600.woff2",
    **{
        f"/gallery/{name}.jpg": f"gallery/{name}.jpg"
        for name in (
            "cafe",
            "bedroom",
            "park",
            "studio",
            "living",
            "shop",
            "gameNeon",
            "gameHarbor",
            "gameFrontier",
            "gamePolar",
            "gameAbbey",
        )
    },
}
CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "font-src 'self'; img-src 'self' data: blob:; connect-src 'self'; "
    "base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
)


def problem(status, message):
    return JSONResponse({"error": message}, status_code=status)


def result(data):
    # Keep large Preview-1 arrays out of the recursive Pydantic response encoder.
    if isinstance(data, dict) and data.get("snap"):
        return Response(orjson.dumps({"data": data}), media_type="application/json")
    return JSONResponse({"data": data})


def post_endpoint(workspace, operation, schema):
    def submit(payload: schema):
        args = payload.model_dump(exclude_none=True)
        if operation == "accept":  # revision zero has an explicit null commitId.
            args["base"] = payload.base.model_dump()
        return result(workspace.execute(operation, args))

    return submit


def describe(app):
    """Document the transport checks and actual response envelopes."""
    schema = get_openapi(title=app.title, version=app.version, routes=app.routes)
    schema["components"]["securitySchemes"] = {
        "LocalSession": {
            "type": "http",
            "scheme": "bearer",
            "description": "本机启动会话",
        }
    }
    schema["security"] = [{"LocalSession": []}]
    components = schema["components"]
    components["schemas"]["Problem"] = {
        "type": "object",
        "required": ["error"],
        "properties": {"error": {"type": "string"}},
    }
    components["responses"] = {
        "Status" + code: {
            "description": message,
            "content": {
                "application/json": {"schema": {"$ref": "#/components/schemas/Problem"}}
            },
        }
        for code, message in {
            "400": "JSON 格式错误",
            "401": "会话无效",
            "403": "来源不匹配",
            "409": "业务条件不满足",
            "413": "长度缺失或超限",
            "415": "内容类型不符",
            "422": "参数不符合契约",
            "500": "操作失败",
            "503": "本机资源不可用",
        }.items()
    }
    for path in schema["paths"].values():
        for operation in path.values():
            replies = operation["responses"]
            replies["200"]["content"]["application/json"]["schema"] = {
                "type": "object",
                "required": ["data"],
                "properties": {"data": {}},
            }
            for ref in components["responses"]:
                replies[ref.removeprefix("Status")] = {
                    "$ref": "#/components/responses/" + ref
                }
    return schema


def create_api(workspace: Workspace, ui: Path, authority: str, token: str):
    app = FastAPI(
        title="World Builder",
        version=VERSION,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        redirect_slashes=False,
    )

    @app.middleware("http")
    async def guard(request: Request, call_next):
        headers = request.headers
        if headers.get("host") != authority:
            return problem(403, "仅允许本机工作台")
        origin = headers.get("origin")
        if origin and origin != "http://" + authority:
            return problem(403, "来源不匹配")
        if request.url.path not in PUBLIC:
            if not secrets.compare_digest(
                headers.get("authorization", "").encode(), ("Bearer " + token).encode()
            ):
                return problem(401, "会话已过期，请从启动器重新打开")
            if request.method == "POST":
                if (
                    headers.get("content-type", "").split(";")[0].strip()
                    != "application/json"
                ):
                    return problem(415, "需要 JSON 请求")
                length = headers.get("content-length", "")
                if not length.isdecimal() or len(length) > 8 or int(length) > MAX_BYTES:
                    return problem(413, "缺少长度或请求过大")
                try:
                    body = await request.body()
                    if len(body) != int(length):
                        return problem(413, "请求长度不符")
                    decode(body)
                except (ValueError, RecursionError, OverflowError):
                    return problem(400, "无效 JSON、重复字段或非有限数值")
        response = await call_next(request)
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "Referrer-Policy": "no-referrer",
                "Content-Security-Policy": CSP,
                "X-Content-Type-Options": "nosniff",
            }
        )
        return response

    @app.exception_handler(RequestValidationError)
    async def malformed(request, exc):
        return problem(422, "参数缺失、类型错误或含未声明字段")

    @app.exception_handler(Invalid)
    async def conflict(request, exc):
        return problem(409, str(exc))

    @app.exception_handler(KeyError)
    async def missing(request, exc):
        return problem(409, "引用的数据不存在或项目结构不完整")

    @app.exception_handler(OSError)
    async def unavailable(request, exc):
        return problem(503, "文件或本机服务不可用，请检查路径、权限和磁盘空间")

    @app.exception_handler(Exception)
    async def failed(request, exc):
        return problem(500, "操作失败，请检查本机环境和项目完整性")

    async def static(request: Request):
        return FileResponse(ui / PUBLIC[request.url.path])

    for path in PUBLIC:
        app.add_api_route(path, static, methods=["GET"], include_in_schema=False)

    @app.get(PREFIX + GET["session"], operation_id="session")
    def session():
        return result(workspace.execute("session", {}))

    @app.get(PREFIX + GET["state"], operation_id="state")
    def state(
        candidate: bool = True,
        previous: bool = False,
        known: str = Query(
            "",
            max_length=3119,
            pattern=r"^(?:[a-f0-9]{64}(?:,[a-f0-9]{64})*)?$",
            description="可选。当前 Preview-1 已持有的最多 48 个资源摘要，以逗号分隔。命中时返回 PreviewDelta-1，按 reuse 补齐网格数组或贴图。",
        ),
    ):
        return result(
            workspace.execute(
                "state", dict(candidate=candidate, previous=previous, known=known)
            )
        )

    @app.get(PREFIX + GET["status"], operation_id="status")
    def status(cursor: int = 0, stream: bool = False, brief: bool = False):
        if cursor < 0:
            return problem(422, "游标不能为负")
        return result(
            workspace.execute("status", dict(cursor=cursor, stream=stream, brief=brief))
        )

    @app.get(PREFIX + GET["library"], operation_id="library")
    def library():
        return result(workspace.execute("library", {}))

    for operation, (route, schema) in POST.items():
        app.add_api_route(
            PREFIX + route,
            post_endpoint(workspace, operation, schema),
            methods=["POST"],
            operation_id=operation,
        )

    @app.get(PREFIX + "openapi.json", include_in_schema=False)
    def contract():
        return app.openapi()

    # Bind the exported and served schema to the same complete set of routes.
    schema = describe(app)
    app.openapi = lambda: schema
    return app
