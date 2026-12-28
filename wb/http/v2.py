"""WB HTTP v2. One resource boundary for each kind of workbench state."""

from fastapi import FastAPI, Query, Request
from fastapi.routing import APIRoute

from . import commands as dto
from .api import CURRENT, library, result, state, status
from .contracts import Export, Payload
from .responses import describe_data
from .studio_routes import Login, download, upload, wir

USER = ["用户管理子系统"]
PROJECT = ["项目管理子系统"]
SCENE = ["场景创作子系统"]
RESOURCE = ["资源管理子系统"]


class ProjectTransfer(APIRoute):
    """Stream archives before FastAPI's normal JSON body reader allocates a copy."""

    def get_route_handler(self):
        submit = super().get_route_handler()

        async def choose_media(request: Request):
            if (
                request.headers.get("content-type", "").split(";")[0].strip()
                == "application/zip"
            ):
                return await upload(request)
            return await submit(request)

        return choose_media


def fields(data: Payload):
    return data.model_dump(exclude={"action"}, exclude_none=True)


def mount_current(app: FastAPI, studio):
    @app.get(CURRENT + "openapi.json", include_in_schema=False)
    def contract():
        return app.openapi()

    @app.get(
        CURRENT + "session",
        tags=USER,
        operation_id="session",
        summary="连接工作台或读取本人会话",
    )
    def session(request: Request, info: bool = False):
        if studio and (info or not hasattr(request.state, "workspace")):
            return result(studio.info())
        return result(request.state.workspace.execute("session", {}))

    @app.post(
        CURRENT + "settings",
        tags=USER,
        operation_id="settings",
        summary="设置个人模型、外发与检测",
    )
    def settings(
        request: Request, data: dto.StudioSettings if studio else dto.LocalSettings
    ):
        commands = {
            "model": "testModel",
            "blender": "testBlender",
            "web": "web",
            "revoke": "revoke",
            "attach": "chooseAssetLibrary",
            "detach": "detachAssetLibrary",
        }
        args = {"path": "server"} if isinstance(data, dto.CheckServer) else fields(data)
        return result(request.state.workspace.execute(commands[data.action], args))

    if studio:

        @app.post(
            CURRENT + "session", tags=USER, operation_id="login", summary="登录工作室"
        )
        def login(request: Request, data: Login):
            peer = request.client.host if request.client else "local"
            return result(studio.sessions.login(data.username, data.password, peer))

        @app.delete(
            CURRENT + "session", tags=USER, operation_id="logout", summary="退出工作室"
        )
        def logout(request: Request):
            studio.sessions.logout(request.state.token)
            return result({})

        @app.get(
            CURRENT + "projects",
            tags=PROJECT,
            operation_id="projects",
            summary="浏览共享项目",
        )
        def projects(request: Request):
            return result(request.state.workspace.execute("projects", {}))

        @app.get(
            CURRENT + "delivery",
            tags=PROJECT,
            operation_id="download",
            summary="下载 WIR 或已核验的派生文件",
        )
        def deliver(
            request: Request,
            key: str | None = Query(
                None,
                pattern=r"^[a-f0-9]{32}$",
                description="留空下载正式 WIR 包，派生文件填写导出回执中的标识",
            ),
        ):
            return wir(request) if key is None else download(request, key)

    def project(
        request: Request, data: dto.StudioProject if studio else dto.LocalProject
    ):
        action = "select" if isinstance(data, dto.OpenShared) else data.action
        return result(request.state.workspace.execute(action, fields(data)))

    app.router.add_api_route(
        CURRENT + "projects",
        project,
        methods=["POST"],
        tags=PROJECT,
        operation_id="project",
        summary="新建、打开、交接或导入项目" if studio else "新建或打开本机项目",
        route_class_override=ProjectTransfer if studio else None,
    )

    @app.post(
        CURRENT + "delivery",
        tags=PROJECT,
        operation_id="export",
        summary="从正式 WIR 导出静态文件",
    )
    def export(request: Request, data: dto.Delivery if studio else Export):
        report = request.state.workspace.execute("export", fields(data))
        if studio:
            report["download"] = CURRENT + "delivery?key=" + report.pop("downloadKey")
        return result(report)

    app.add_api_route(
        CURRENT + "scene",
        state,
        methods=["GET"],
        tags=SCENE,
        operation_id="scene",
        summary="读取正式稿、候选和预览",
    )
    app.add_api_route(
        CURRENT + "jobs",
        status,
        methods=["GET"],
        tags=SCENE,
        operation_id="status",
        summary="观察当前任务与阶段帧",
    )

    @app.post(
        CURRENT + "scene",
        tags=SCENE,
        operation_id="decision",
        summary="接受、放弃或撤回候选",
    )
    def decide(request: Request, data: dto.Decision):
        action = "undoEdit" if data.action == "undo" else data.action
        # First acceptance carries an explicit null commitId in the base.
        return result(
            request.state.workspace.execute(action, data.model_dump(exclude={"action"}))
        )

    @app.post(
        CURRENT + "jobs",
        tags=SCENE,
        operation_id="job",
        summary="生成、局改、答复或停止任务",
    )
    def job(request: Request, data: dto.Job):
        args = fields(data)
        if isinstance(data, dto.Locate):
            args["locate"] = True
        action = "start" if isinstance(data, dto.Author) else data.action
        return result(request.state.workspace.execute(action, args))

    app.add_api_route(
        CURRENT + "resources",
        library,
        methods=["GET"],
        tags=RESOURCE,
        operation_id="resources",
        summary="读取资料、技能与资产目录",
    )

    @app.post(
        CURRENT + "sources",
        tags=RESOURCE,
        operation_id="sources",
        summary="维护与检索资料",
    )
    def sources(
        request: Request, data: dto.StudioSource if studio else dto.LocalSource
    ):
        action = "source" if isinstance(data, dto.Upload) else data.action
        return result(request.state.workspace.execute(action, fields(data)))

    @app.post(
        CURRENT + "skills",
        tags=RESOURCE,
        operation_id="skills",
        summary="验证技能、查看试样或切换启用状态",
    )
    def skills(request: Request, data: dto.Skill):
        action = {"verify": "verifySkill", "toggle": "toggle", "preview": "draft"}[
            data.action
        ]
        return result(request.state.workspace.execute(action, fields(data)))

    @app.post(
        CURRENT + "assets",
        tags=RESOURCE,
        operation_id="assets",
        summary="制作、提取、预览或登记资产",
    )
    def assets(request: Request, data: dto.Asset):
        action = "register" if isinstance(data, dto.Register) else "draft"
        return result(request.state.workspace.execute(action, fields(data)))


def document(schema, studio):
    """Describe authenticated workspace binding and the two binary media types."""
    describe_data(schema, studio)
    schema["info"]["title"] = "World Builder · HTTP v2"
    schema["tags"] = [{"name": group[0]} for group in (USER, PROJECT, SCENE, RESOURCE)]
    if not studio:
        return
    schema["components"]["securitySchemes"] = {
        "StudioSession": dict(
            type="http", scheme="bearer", description="本人的工作室会话"
        )
    }
    schema["security"] = [{"StudioSession": []}]
    routes = schema["paths"]
    header = {"type": "string", "pattern": "^[a-f0-9]{32}$"}
    session = routes[CURRENT + "session"]
    session["post"]["security"] = []
    session["get"]["security"] = [{}, {"StudioSession": []}]
    session["get"]["description"] = (
        "匿名请求或 info=true 时仅返回工作室模式和服务域名。已登录者不带 info 时获取当前工作区和标识。"
    )
    for path in routes.values():
        for op in path.values():
            if op["operationId"] in ("login", "logout"):
                continue
            op.setdefault("parameters", []).append(
                {
                    "in": "header",
                    "name": "X-WB-Context",
                    "schema": header,
                    "required": op["operationId"] != "session",
                    "description": "首次读取本人会话取得标识。打开项目或切换编辑权后使用新值，过期返回 409。",
                }
            )
            op["responses"]["200"]["headers"] = {
                "X-WB-Context": {
                    "schema": header,
                    "description": "本次操作后的工作区标识。匿名查询及 info=true 时省略。",
                }
            }
    binary = {"schema": {"type": "string", "format": "binary"}}
    request = routes[CURRENT + "projects"]["post"]["requestBody"]
    request["content"]["application/zip"] = binary
    request["description"] = (
        "JSON 管理项目，WIR ZIP 原始字节导入新项目。压缩包最大 256 MiB。"
    )
    routes[CURRENT + "delivery"]["get"]["responses"]["200"]["content"] = {
        "application/zip": binary,
        "application/octet-stream": binary,
    }
