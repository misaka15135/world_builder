"""Shared transport checks for the v2 workbench and v1 compatibility routes."""

import secrets
from pathlib import Path

import orjson
from fastapi import FastAPI, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.utils import get_openapi
from fastapi.responses import FileResponse, JSONResponse
from starlette.concurrency import run_in_threadpool

from .. import VERSION
from ..application.identity import Unauthorized
from ..application.studio_projects import UPLOAD_LIMIT
from ..application.workbench import Workspace
from ..common import Invalid, decode
from .contracts import GET, POST

PREFIX = "/api/v1/"
CURRENT = "/api/v2/"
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


async def input_problem(request, status, message, body=None):
    """Retire an old preview even if a replacement never reached AssetService."""
    route = request.url.path
    action = body.get("action") if isinstance(body, dict) else None
    if request.method == "POST" and (
        route == PREFIX + "assets/preview"
        or route == CURRENT + "assets"
        and action != "register"
        or route == CURRENT + "skills"
        and action == "preview"
    ):
        try:
            await run_in_threadpool(request.state.workspace.execute, "discardDraft", {})
        except Invalid:
            # A stale tab must never change the next workspace's preview.
            pass
    return problem(status, message)


def result(data):
    # Keep large Preview-1 arrays out of the recursive Pydantic response encoder.
    if isinstance(data, dict) and data.get("snap"):
        return Response(orjson.dumps({"data": data}), media_type="application/json")
    return JSONResponse({"data": data})


def post_endpoint(operation, schema):
    def submit(request: Request, payload: schema):
        args = payload.model_dump(exclude_none=True)
        if operation == "accept":  # revision zero has an explicit null commitId.
            args["base"] = payload.base.model_dump()
        data = request.state.workspace.execute(operation, args)
        if operation == "export" and data and "downloadKey" in data:
            data["download"] = "/studio/download/" + data.pop("downloadKey")
        return result(data)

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


def state(
    request: Request,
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
        request.state.workspace.execute(
            "state", dict(candidate=candidate, previous=previous, known=known)
        )
    )


def status(
    request: Request, cursor: int = 0, stream: bool = False, brief: bool = False
):
    if cursor < 0:
        return problem(422, "游标不能为负")
    return result(
        request.state.workspace.execute(
            "status", dict(cursor=cursor, stream=stream, brief=brief)
        )
    )


def library(request: Request):
    return result(request.state.workspace.execute("library", {}))


def create_api(
    workspace: Workspace | None,
    ui: Path,
    authority: str,
    token: str,
    *,
    studio=None,
    scheme="http",
):
    if studio is None and (workspace is None or not token):
        raise ValueError("桌面模式需要工作区与会话令牌")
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
            return problem(403, "工作室地址不匹配" if studio else "仅允许本机工作台")
        origin = headers.get("origin")
        if origin and origin != scheme + "://" + authority:
            return problem(403, "来源不匹配")
        if request.url.path not in PUBLIC:
            path = request.url.path
            auth = headers.get("authorization", "")
            if studio is None:
                if not secrets.compare_digest(
                    auth.encode(), ("Bearer " + token).encode()
                ):
                    return problem(401, "会话已过期，请从启动器重新打开")
                request.state.workspace = workspace
            elif not (
                request.method == "POST"
                and path in ("/studio/login", CURRENT + "session")
                or request.method == "GET"
                and not auth
                and path in ("/studio/info", CURRENT + "session")
            ):
                try:
                    request.state.token = auth[7:] if auth.startswith("Bearer ") else ""
                    request.state.workspace = studio.bind(
                        request.state.token, headers.get("x-wb-context")
                    )
                except Unauthorized as exc:
                    return problem(401, str(exc))
            media = headers.get("content-type", "").split(";")[0].strip()
            if request.method == "DELETE" and (
                headers.get("content-length", "0") != "0"
                or "transfer-encoding" in headers
            ):
                return problem(400, "退出操作不接收请求正文")
            if (
                request.method == "POST"
                and studio
                and (
                    path == "/studio/wir"
                    or path == CURRENT + "projects"
                    and media == "application/zip"
                )
            ):
                if (
                    headers.get("content-type", "").split(";")[0].strip()
                    != "application/zip"
                ):
                    return problem(415, "请选择 WIR ZIP 包")
                length = headers.get("content-length", "")
                if (
                    not length.isdecimal()
                    or len(length) > 9
                    or not 0 < int(length) <= UPLOAD_LIMIT
                ):
                    return problem(413, "缺少长度或 ZIP 超过 256 MiB")
            elif request.method == "POST":
                if (
                    headers.get("content-type", "").split(";")[0].strip()
                    != "application/json"
                ):
                    return await input_problem(request, 415, "需要 JSON 请求")
                length = headers.get("content-length", "")
                limit = (
                    24_001_024
                    if studio and path in ("/studio/source", CURRENT + "sources")
                    else MAX_BYTES
                )
                if not length.isdecimal() or len(length) > 8 or int(length) > limit:
                    return await input_problem(request, 413, "缺少长度或请求过大")
                try:
                    body = await request.body()
                    if len(body) != int(length):
                        return await input_problem(request, 413, "请求长度不符")
                    payload = decode(body)
                    if (
                        path == CURRENT + "sources"
                        and len(body) > MAX_BYTES
                        and (
                            not isinstance(payload, dict)
                            or payload.get("action") != "upload"
                        )
                    ):
                        return problem(413, "请求过大")
                except (ValueError, RecursionError, OverflowError):
                    return await input_problem(
                        request, 400, "无效 JSON、重复字段或非有限数值"
                    )
        response = await call_next(request)
        if studio and getattr(
            getattr(request.state, "workspace", None), "context", None
        ):
            response.headers["X-WB-Context"] = request.state.workspace.context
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
        return await input_problem(
            request, 422, "参数缺失、类型错误或含未声明字段", exc.body
        )

    @app.exception_handler(Invalid)
    async def conflict(request, exc):
        if isinstance(exc, Unauthorized):
            return problem(401, str(exc))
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
    def session(request: Request):
        return result(request.state.workspace.execute("session", {}))

    for key, endpoint in (("state", state), ("status", status), ("library", library)):
        app.add_api_route(
            PREFIX + GET[key], endpoint, methods=["GET"], operation_id=key
        )

    for operation, (route, schema) in POST.items():
        if studio and operation in (
            "open",
            "chooseAssetLibrary",
            "detachAssetLibrary",
            "import",
        ):
            continue
        app.add_api_route(
            PREFIX + route,
            post_endpoint(operation, schema),
            methods=["POST"],
            operation_id=operation,
        )

    @app.get(PREFIX + "openapi.json", include_in_schema=False)
    def contract():
        return legacy

    # Existing browser bundles can continue to call v1. Keep the entire legacy
    # contract separate so generated v2 clients never see a deprecated path.
    if studio:
        from .studio_routes import mount

        mount(app, studio)
    legacy = describe(app)
    if studio:
        from .studio_routes import describe_studio

        describe_studio(legacy)
    for route in app.routes:
        route.include_in_schema = False
    from .v2 import document, mount_current

    mount_current(app, studio)
    schema = describe(app)
    document(schema, studio)
    app.openapi = lambda: schema
    return app
