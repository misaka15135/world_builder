"""Desktop controller. Only dispatch() is exposed to WebView2."""

import base64
import os
import shutil
import threading
from copy import deepcopy
from pathlib import Path

from . import VERSION
from .architecture import ADJUST, INTERIOR
from .common import Invalid, atomic, canonical, decode, digest, inside, require, uid
from .composition.plan import EXAMPLES as GENERAL
from .creation import EXAMPLE, SLOTS, CreationFlow, attach, empty_object
from .export import GlbExporter, signature
from .geometry import (
    PALETTE,
    Asset,
    BlenderBuilder,
    basic,
    check_input,
    detect,
    material,
)
from .library import Library, WebSearch, now
from .model import DEFAULT_MODEL, ModelClient, credential
from .parametric.kit import surface
from .parametric.plan import EXAMPLES
from .progressive import BuildStream
from .project import Project
from .scene import Scene, project, table
from .tongji_jiading import match_prompt as match_tongji_prompt

ROOT = Path(__file__).resolve().parents[1]


class Workbench:
    def __init__(self, home):
        self._home = Path(home)
        self._home.mkdir(parents=True, exist_ok=True)
        self._settings = self._home / "settings.json"
        self._cfg = (
            decode(self._settings.read_bytes())
            if self._settings.exists()
            else dict(model=DEFAULT_MODEL, blender=detect(), send=False)
        )
        self._model = ModelClient(
            self._cfg["model"], vision=self._cfg.get("vision", False)
        )
        self._builder = None
        self._job = None
        self._lock = threading.RLock()
        self._pending = None
        self._draft = None
        self._plan = None
        self._status = {}
        self._gate = threading.Event()
        self._answer = None
        self._window = None
        self._project = None
        self._lib = None

    def _open(self, path, create=False):
        p = Project(path, create)
        try:
            lib = Library(p)
            message = ""
        except Exception as e:
            lib = None
            message = "项目库停用，正式文件仍可用。" + str(e)
        self._project, self._lib = p, lib
        self._draft = self._pending = None
        self._status = {}
        return message

    def _choose(self, kind, **kwargs):
        import webview

        files = self._window.create_file_dialog(
            getattr(webview.FileDialog, kind), **kwargs
        )
        if files:
            return Path(files if isinstance(files, str) else files[0])
        return None

    def _state(self, candidate):
        p = self._project
        c = p.candidate
        current = c if c and candidate else None
        scene = current.value if current else p.value
        info = dict(
            formalCount=len(p.doc["scene"]["objects"]) if p.value else 0,
            path=str(p.file.root),
            name=p.file.root.name,
            base=p.base,
            cfg=self._cfg,
            ready=self._model.ready,
            blenderReady=bool(self._builder),
            web=bool(self._lib and self._lib.data["web"]),
            example=EXAMPLE,
            examples={**EXAMPLES, **GENERAL, "interior": INTERIOR, "adjust": ADJUST},
            view="candidate" if current else "formal",
            candidate=None,
            objects=[],
            snap=None,
            colors=list(PALETTE),
        )
        if c:
            info["candidate"] = dict(
                id=c.id,
                changes=c.changes,
                evidence=c.evidence,
                target=c.target,
                canUndo=bool(p.previous),
            )
            last = c.value.diff(p.previous.value.data)[0] if p.previous else c.target
            if last:
                info["candidate"]["lastTarget"] = last
                info["candidate"]["diff"] = [
                    dict(
                        parameters=s.assets[o["assetRef"]].parameters
                        if o["assetRef"]
                        else {},
                        componentMaterials=o["geometry"].get("partColors", {}),
                        position=o["transform"]["translationM"],
                        material=o["materialSlots"],
                        transform=o["transform"],
                        **(
                            {
                                "building": {
                                    k: o["geometry"]["architecture"].get(k)
                                    for k in (
                                        "plan",
                                        "strategy",
                                        "subdivision",
                                        "overrides",
                                    )
                                }
                            }
                            if o["geometry"].get("architecture")
                            else {}
                        ),
                    )
                    for s in (p.previous.value if p.previous else p.value, c.value)
                    for o in s.data["objects"]
                    if o["id"] == last
                ]
        if scene:
            info["objects"] = [
                dict(
                    o,
                    params=scene.assets[o["assetRef"]].parameters
                    if o["assetRef"]
                    else {},
                    recipe=table(scene.data["recipes"]).get(o["geometry"].get("ref")),
                    mount=next(
                        (
                            r
                            for r in scene.data["relations"]
                            if r["objectId"] == o["id"]
                        ),
                        None,
                    ),
                )
                for o in scene.data["objects"]
            ]
            info["settings"] = scene.data["settings"]
            try:
                info["snap"] = project(scene, p.doc, c.id if current else None)
            except Exception as e:
                info["diagnostic"] = str(e)
        return info

    def _confirm(self, plan):
        self._gate.clear()
        self._answer = None
        self._plan = dict(plan, choiceId=uid())
        while not self._gate.wait(0.2):
            self._job.run.check()
        self._job.run.check()
        return self._answer if plan.get("kind") == "recovery" else self._answer or True

    def _start(self, args):
        local_campus = (
            not args.get("target")
            and args.get("study") is None
            and match_tongji_prompt(args.get("text", ""))
        )
        require(
            local_campus or (self._model.ready and self._cfg["send"]),
            "请先在配置中允许发送并检测 DeepSeek",
        )
        require(
            self._lib
            and (
                not self._project.candidate
                or args.get("target")
                and args.get("source") == self._project.candidate.id
            ),
            "请选择当前候选中的对象或先处理候选",
        )
        flow = CreationFlow(
            self._project,
            self._lib,
            self._model,
            self._builder,
            self._confirm,
            self._lib.data["web"],
        )
        flow.run.frame = BuildStream(flow.run, self._project.doc)
        flow.run.choose = self._confirm
        self._job = flow
        self._status = {}
        self._plan = None

        def work():
            status = {}
            try:
                result = flow.execute(
                    args.get("text", ""),
                    args.get("target"),
                    args.get("study"),
                    args.get("source"),
                    args.get("component"),
                )
                status["result"] = result
                status["warnings"] = flow.run.warnings
            except Exception as e:
                status["error"] = str(e)
            finally:
                report = flow.run.report()
                try:
                    atomic(
                        inside(
                            flow.project.file.root, "tasks/" + flow.run.id + ".json"
                        ),
                        canonical(report),
                    )
                except Exception:
                    status["logError"] = "无法保存任务记录"
                with self._lock:
                    self._status = dict(status, report=report)
                    self._job = self._plan = None

        threading.Thread(target=work, daemon=True).start()
        return flow.run.id

    def _stop(self):
        if self._job:
            self._job.cancel()
            self._gate.set()

    def _draft_asset(self, a):
        p = self._project
        if a.get("trial"):
            trial = self._lib.data["skills"][a["skill"]]["verified"][a["trial"]]
            ref = trial["asset"]
            data = inside(self._lib.root, "samples/" + ref + ".json").read_bytes()
            require(digest(data) == ref, "样件证据损坏")
            asset = Asset(decode(data), "hanging_ring", trial["parameters"])
            kind = "hanging_lamp"
            slots = ["brass", "bronze"]
        elif a.get("target"):
            v = p.formal()[1]
            obj = table(v.data["objects"])[a["target"]]
            asset = v.assets[obj["assetRef"]]
            slots = obj["materialSlots"]
            kind = obj["kind"]
        elif a.get("asset"):
            item = self._lib.data["assets"][a["asset"]]
            asset = self._lib.load_asset(item)
            slots, kind = item["slots"], item["kind"]
        else:
            tool = a["tool"]
            params = a["parameters"]
            check_input(tool, params)
            kind = "hanging_lamp" if tool == "hanging_ring" else tool
            slots = [a["color"], *SLOTS.get(tool, [])]
            require(slots[0] in PALETTE, "材质未登记")
            asset = next(
                (
                    x
                    for x in (p.value.assets.values() if p.value else [])
                    if isinstance(x, Asset)
                    and x.tool == tool
                    and x.parameters == params
                ),
                None,
            )
            if not asset:
                hit = next(
                    (
                        v
                        for v in self._lib.data["assets"].values()
                        if v["tool"] == tool and v["parameters"] == params
                    ),
                    None,
                )
                if hit:
                    asset = self._lib.load_asset(hit)
                elif tool == "hanging_ring":
                    require(self._builder, "请先检测 Blender")
                    asset = self._builder.build(tool, params)[0]
                else:
                    asset = Asset(basic(tool, params), tool, params)
        obj = empty_object("sample", "样件", kind, None, [0, 0, 0])
        attach(obj, asset, slots, {})
        value = Scene(
            dict(
                rootId="sample",
                objects=[obj],
                materials=[
                    (
                        surface
                        if asset.tool.startswith(("showcase.", "compose."))
                        else material
                    )(i)
                    for i in set(slots)
                ],
            ),
            {asset.id: asset},
        )
        self._draft = None if a.get("trial") else (asset, slots, kind)
        return project(value, dict(projectId=uid(), revision=0), select=False)

    def dispatch(self, cmd, a=None):
        try:
            with self._lock:
                return {"data": self._dispatch(cmd, a or {})}
        except Exception as e:
            return {"error": str(e) or type(e).__name__}

    def _dispatch(self, cmd, a):
        p = self._project
        lib = self._lib
        if cmd == "status":
            if self._job:
                r = self._job.run
                return dict(
                    running=True,
                    stage=r.stage,
                    frames=r.frame.since(a.get("cursor", 0))
                    if a.get("stream") and r.frame
                    else [],
                    repairs=r.repairs,
                    count=len(r.calls),
                    plan=self._plan,
                    id=r.id,
                )
            return self._status
        if cmd == "confirm":
            require(
                self._job and self._job.run.id == a["id"] and self._plan, "确认已过期"
            )
            require(
                a.get(
                    "choiceId",
                    None if "draft" in self._plan else self._plan["choiceId"],
                )
                == self._plan["choiceId"],
                "确认已过期",
            )
            if self._plan.get("kind") == "recovery":
                require(
                    a.get("choice") in self._plan["options"]
                    and a.get("choiceId") == self._plan["choiceId"],
                    "修复选项无效",
                )
            if self._plan.get("error"):
                require("revision" in a, "请先修正草案")
            if "revision" in a:
                require(
                    isinstance(a["revision"], dict)
                    and isinstance(a["revision"].get("draft"), dict),
                    "草案无效",
                )
                require(
                    "draft" in self._plan and isinstance(a["revision"], dict),
                    "无法修改",
                )
                self._answer = a["revision"]
            else:
                self._answer = (
                    a.get("choice") if self._plan.get("kind") == "recovery" else True
                )
            self._plan = None
            self._gate.set()
            return
        if cmd == "stop":
            return self._stop()
        if cmd == "state":
            return self._state(a.get("candidate", True))
        if cmd == "web":
            require(lib and (not self._job or not a["value"]), "任务中不能扩大授权")
            lib.data["web"] = a["value"] is True
            lib.save()
            if self._job and not a["value"]:
                self._stop()
            return
        if cmd == "revoke":
            self._stop()
            self._cfg["send"] = False
            self._cfg["vision"] = False
            self._model.vision = False
            atomic(self._settings, canonical(self._cfg))
            return
        require(not self._job, "请等待当前任务完成或停止")
        if cmd in (
            "new",
            "open",
            "demo",
            "hallDemo",
            "townDemo",
            "insideDemo",
            "outsideDemo",
            "castleDemo",
            "landscapeDemo",
            "ridgeCityDemo",
            "denseDemo",
            "stackDemo",
            "slopeDemo",
            "valleyDemo",
            "ridgeDemo",
            "cityDemo",
            "villageDemo",
            "partsDemo",
            "shellDemo",
        ):
            require(not p or not p.candidate, "请先处理当前候选")
            if cmd in (
                "demo",
                "hallDemo",
                "townDemo",
                "insideDemo",
                "outsideDemo",
                "castleDemo",
                "landscapeDemo",
                "ridgeCityDemo",
                "denseDemo",
                "stackDemo",
                "slopeDemo",
                "valleyDemo",
                "ridgeDemo",
                "cityDemo",
                "villageDemo",
                "partsDemo",
                "shellDemo",
            ):
                title, source = {
                    "demo": ("研究室示例", "lab"),
                    "hallDemo": ("阅览厅示例", "parametric/Aster/WIR"),
                    "townDemo": ("运河城示例", "parametric/Porto/WIR"),
                    "insideDemo": ("机械展馆示例", "composed/inside/WIR"),
                    "partsDemo": ("构件编辑示例", "components/WIR"),
                    "landscapeDemo": ("丘陵大学城示例", "landscape/WIR"),
                    "ridgeCityDemo": ("山脊夜都示例", "density/山脊夜都/WIR"),
                    "denseDemo": ("双岸山城示例", "density/双岸山城/WIR"),
                    "stackDemo": ("立交山城示例", "highland/立交山城/WIR"),
                    "slopeDemo": ("沿山小镇示例", "highland/沿山小镇/WIR"),
                    "valleyDemo": ("河谷夜城示例", "terrain/河谷夜城/WIR"),
                    "ridgeDemo": ("山镇示例", "terrain/山镇/WIR"),
                    "cityDemo": ("霓虹街区示例", "urban/夜城/WIR"),
                    "villageDemo": ("南欧小镇示例", "urban/小镇/WIR"),
                    "shellDemo": ("城堡外观示例", "architecture/Exterior"),
                    "castleDemo": ("城堡群示例", "architecture/WIR"),
                    "outsideDemo": ("科研基地示例", "composed/outside/WIR"),
                }[cmd]
                folder = self._home / title
                if not folder.exists():
                    shutil.copytree(ROOT / "examples" / source, folder)
                return self._open(folder)
            if cmd == "new":
                folder = self._choose("FOLDER")
                if folder:
                    name = a["name"].strip()
                    require(
                        name
                        and name not in (".", "..")
                        and not any(c in name for c in '<>:"/\\|?*'),
                        "项目名称无效",
                    )
                    return self._open(inside(folder, name), True)
            else:
                file = self._choose("OPEN", file_types=("WIR 文件 (*.wir.json)",))
                if file:
                    require(file.name == "scene.wir.json", "请选择 scene.wir.json")
                    return self._open(file.parent)
            return None
        if cmd == "start":
            return self._start(a)
        if cmd == "accept":
            return p.accept(a["id"], a["base"])
        if cmd == "undoEdit":
            return p.undo_edit(a["id"])
        if cmd == "reject":
            return p.reject(a["id"])
        if cmd == "testModel":
            self._model.ready = False
            self._cfg.pop("probe", None)
            self._model = ModelClient(
                a["model"], vision=bool(a.get("vision") and a["send"])
            )
            if a["key"]:
                credential(value=a["key"])
            self._cfg.update(
                model=a["model"], send=bool(a["send"]), vision=self._model.vision
            )
            atomic(self._settings, canonical(self._cfg))
            result = self._model.probe()
            self._cfg["probe"] = dict(at=now(), model=self._model.model)
            atomic(self._settings, canonical(self._cfg))
            return result
        if cmd == "testBlender":
            self._builder = None
            self._cfg.pop("cube", None)
            builder = BlenderBuilder(a["path"])
            result = builder.build("cube", {})[1]
            self._cfg.update(blender=a["path"], cube=result)
            atomic(self._settings, canonical(self._cfg))
            self._builder = builder
            return result
        if cmd == "export":
            if a.get("overwrite"):
                require(self._pending, "覆盖决定已过期")
                path, sig, base = self._pending
                self._pending = None
                require(base == p.base, "版本已更新")
                return GlbExporter().write(p, path, sig)
            folder = self._choose("FOLDER")
            if not folder:
                return None
            path = folder / (p.file.root.name + "-r" + str(p.doc["revision"]) + ".glb")
            if path.exists():
                self._pending = (path, signature(path), p.base)
                return dict(existing=str(path))
            return GlbExporter().write(p, path)
        require(lib, "项目库不可用")
        if cmd == "library":
            skills = deepcopy(lib.data["skills"])
            for s in skills.values():
                for c in s["sources"].values():
                    c["available"] = c["id"] in lib.chunks if "url" not in c else None
            return dict(
                sources=list(lib.data["sources"]),
                assets=lib.data["assets"],
                skills=skills,
            )
        if cmd == "import":
            file = self._choose("OPEN", file_types=("文本 (*.txt;*.md)",))
            if file:
                require(
                    file.suffix.lower() in (".txt", ".md")
                    and file.stat().st_size <= 4000000,
                    "请选择不超过 4 MB 的文本",
                )
                lib.source(file.name, file.read_text(encoding="utf-8-sig"), a["share"])
            return
        if cmd == "remove":
            return lib.source(a["title"])
        if cmd == "search":
            return lib.search(a["query"], WebSearch(lambda: lib.data["web"]))
        if cmd == "toggle":
            item = deepcopy(lib.data["skills"][a["id"]])
            item["enabled"] = not item["enabled"]
            return lib.record("skills", item)
        if cmd == "draft":
            return self._draft_asset(a)
        if cmd == "register":
            require(self._draft, "请先制作并预览")
            result = lib.register(a["name"], *self._draft)
            self._draft = None
            return result
        raise Invalid("未知请求")


def html():
    ui = ROOT / "ui"
    template = (
        (ui / "index.html")
        .read_text(encoding="utf-8")
        .replace("/*CSS*/", (ui / "style.css").read_text(encoding="utf8"))
    )
    for weight in [400, 600]:
        data = base64.b64encode(
            (ui / "fonts" / f"sc{weight}.woff2").read_bytes()
        ).decode()
        template = template.replace(
            "/*FONTS*/",
            f'@font-face{{font-family:"Noto Sans SC";font-weight:{weight};src:url(data:font/woff2;base64,{data}) format("woff2")}}/*FONTS*/',
        )
    return template.replace(
        "/*JS*/",
        (ui / "app.bundle.js")
        .read_text(encoding="utf-8")
        .replace("</script", "<\\/script"),
    )


def main():
    import webview

    app = Workbench(Path(os.environ["LOCALAPPDATA"]) / "WorldBuilderC2")
    window = webview.create_window(
        f"World Builder · {VERSION}",
        html=html(),
        js_api=app,
        width=1440,
        height=920,
        min_size=(960, 650),
        background_color="#edf1f3",
    )
    app._window = window
    window.events.closing += app._stop
    webview.start(gui="edgechromium")
