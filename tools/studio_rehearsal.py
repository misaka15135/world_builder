"""C2.121 handoff and cold restore over HTTPS on loopback only.

Run python -m tools.studio_rehearsal [--out new-report.json] with OpenSSL on
PATH. Two independent Python clients trust only a disposable test certificate.
The model is synthetic. All workspaces, credentials and backups are temporary.
"""

import argparse
import io
import json
import secrets
import shutil
import socket
import threading
import time
from contextlib import contextmanager
from copy import copy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

import uvicorn

from tools.studio_check import Station, test_certificate
from wb import VERSION
from wb.app import ROOT
from wb.application.identity import Accounts
from wb.application.studio import Studio
from wb.application.studio_projects import WirTransfer
from wb.common import AXES, UNITS, decode, digest
from wb.export import GlbExporter
from wb.http.api import create_api
from wb.model import ModelClient
from wb.obj import ObjExporter
from wb.project import Project, content_hash, identity
from wb.studio_server import lifecycle

HOST = "127.0.0.1"
API = "/api/v2/"
SESSION = API + "session"
PROJECTS = API + "projects"
SCENE = API + "scene"
JOBS = API + "jobs"
DELIVERY = API + "delivery"
SOURCES = API + "sources"
NOTE = "桌面材质.md"
QUERY = dict(action="search", query="黄铜吊灯")


def offline_reply(self, role, action, guide, context, receipt):
    """Exercise the real settings probe, scheduler and geometry checks offline."""
    if role == "连接检测":
        if action == "inspect_space":
            return {"object_id": "gauge"}
        assert action == "propose"
        return context
    if (role, action) == ("A", "propose"):
        color = {"desk_01": "walnut", "desk_02": "teal"}[context["target"]]
        return dict(context["current"], color=color)
    if (role, action) == ("E", "build"):
        after = context["after"]
        return dict(
            object_id=context["target"],
            tool=after["tool"],
            parameters=after["parameters"],
        )
    if (role, action) == ("F", "check"):
        return {"pass": True, "issues": []}
    raise AssertionError((role, action))


@contextmanager
def temporary_studio(root, certificate, users):
    cert, key = certificate
    with (
        socket.socket() as listener,
        lifecycle(Studio(root, ROOT / "examples")) as studio,
    ):
        listener.bind((HOST, 0))
        port = listener.getsockname()[1]
        app = create_api(
            None, ROOT / "ui", f"{HOST}:{port}", "", studio=studio, scheme="https"
        )
        server = uvicorn.Server(
            uvicorn.Config(
                app,
                host=HOST,
                port=port,
                access_log=False,
                http="h11",
                ws="none",
                lifespan="off",
                proxy_headers=False,
                log_level="error",
                ssl_certfile=str(cert),
                ssl_keyfile=str(key),
            )
        )
        thread = threading.Thread(
            target=server.run, kwargs=dict(sockets=[listener]), daemon=True
        )
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started:
                if not thread.is_alive() or time.monotonic() >= deadline:
                    raise RuntimeError("临时 HTTPS 工作室启动失败")
                time.sleep(0.05)
            clients = []
            for name, password in users.items():
                client = Station(HOST, port, cert)
                client.token = client.request(
                    SESSION, dict(username=name, password=password)
                )["token"]
                state = client.request(SESSION)
                assert state["studio"]["username"] == name
                assert not state["open"] and not state["running"]
                clients.append(client)
            yield clients
            for client in clients:
                client.request(SESSION, method="DELETE")
                client.request(SESSION, expected=401)
        finally:
            server.should_exit = True
            thread.join(20)
            assert not thread.is_alive()


def color(scene, target):
    return next(o["materialSlots"][0] for o in scene["objects"] if o["id"] == target)


def edit(client, target, text, *, expired=None):
    """Confirm an actual scoped edit, retaining its question for the stale check."""
    before = client.request(SCENE)
    job = client.request(JOBS, dict(action="edit", target=target, text=text))
    question = None
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        progress = client.request(JOBS)
        if not progress.get("running"):
            assert not progress.get("error"), progress.get("error")
            break
        assert progress["id"] == job
        if progress["plan"]:
            assert question is None, progress["plan"].get("kind")
            if expired:
                client.request(JOBS, expired, 409)
                client.request(JOBS, dict(expired, id=job), 409)
            question = dict(
                action="confirm", id=job, choiceId=progress["plan"]["choiceId"]
            )
            client.request(JOBS, question)
        time.sleep(0.03)
    else:
        raise TimeoutError("未能在规定时间内获得候选")
    after = client.request(SCENE)
    assert question and after["candidate"] and after["view"] == "candidate"
    assert before["base"] == after["base"]
    assert color(before, target) != color(after, target)
    assert client.request(SCENE + "?candidate=false")["objects"] == before["objects"]
    for obj, changed in zip(before["objects"], after["objects"], strict=True):
        if obj["id"] != target:
            assert obj == changed, obj["id"]
    return question, dict(
        action="accept", id=after["candidate"]["id"], base=after["base"]
    )


def export(client, fmt, base):
    report = client.request(DELIVERY, dict(format=fmt))
    assert report["verified"] and report["source"] == base
    payload = client.request(report["download"])
    assert digest(payload) == report["sha256"]
    return report["download"], dict(
        bytes=len(payload), sha256=report["sha256"], scope=report["scope"]
    )


def source(client, expected):
    package = client.request(DELIVERY)
    with ZipFile(io.BytesIO(package)) as archive:
        doc = decode(archive.read("scene.wir.json"))
        assert (
            identity(doc) == expected and content_hash(doc) == expected["contentHash"]
        )
        assert doc["units"] == UNITS and doc["axes"] == AXES
        paths = {a["path"] for a in doc["assets"]}
        assert set(archive.namelist()) == {"scene.wir.json", *paths}
        for asset in doc["assets"]:
            assert digest(archive.read(asset["path"])) == asset["id"]
    return package, doc


def handoff(a, b):
    for name, client in zip(("alpha", "beta"), (a, b), strict=True):
        client.request(API + "settings", dict(action="model", model=name, send=True))
    a.request(PROJECTS, dict(action="example", id="demo"))
    a.request(
        SOURCES,
        dict(action="upload", title=NOTE, text="黄铜吊灯配木质桌面。", share=False),
    )
    start = a.request(SCENE)
    directory = start["studio"]["projectId"]
    b.request(PROJECTS, dict(action="open", id=directory, write=False))
    view = b.request(SCENE)
    assert start["studio"]["writable"] and not view["studio"]["writable"]
    assert view["base"] == start["base"] and view["objects"] == start["objects"]
    assert b.request(SOURCES, QUERY)["hits"]
    question, decision = edit(a, "desk_01", "把一号桌面改为胡桃木")
    view = b.request(SCENE)
    assert view["base"] == start["base"] and not view["candidate"]
    assert color(view, "desk_01") == "oak"
    early_key, early = export(b, "glb", start["base"])
    b.request(PROJECTS, dict(action="lease", write=True), 409)
    a.request(PROJECTS, dict(action="lease", write=False), 409)
    first = a.request(SCENE, decision)
    assert first["revision"] == start["base"]["revision"] + 1
    assert a.request(SCENE, decision) == first
    latest = b.request(SCENE)
    assert latest["base"] == first and color(latest, "desk_01") == "walnut"
    old_page = copy(a)
    a.request(PROJECTS, dict(action="lease", write=False))
    b.request(PROJECTS, dict(action="lease", write=True))
    b.request(early_key, expected=409)
    _, second = edit(b, "desk_02", "把二号桌面改为孔雀绿", expired=question)
    old_page.request(SCENE, decision, 409)
    a.request(SCENE, decision, 409)
    final = b.request(SCENE, second)
    assert final["revision"] == first["revision"] + 1
    assert a.request(SCENE)["base"] == final
    package, doc = source(a, final)
    platforms = {fmt: export(b, fmt, final)[1] for fmt in ("glb", "obj")}
    assert platforms["glb"] != early
    a.request(PROJECTS, package)
    imported = a.request(SCENE)
    assert imported["studio"]["projectId"] != directory
    assert (
        imported["base"] == final and imported["objects"] == b.request(SCENE)["objects"]
    )
    assert (
        color(imported, "desk_01") == "walnut" and color(imported, "desk_02") == "teal"
    )
    assert len(a.request(PROJECTS)) == 2
    assert source(a, final)[1] == doc
    return (
        directory,
        package,
        doc,
        platforms,
        [start["base"]["revision"], first["revision"], final["revision"]],
    )


def restore(a, b, directory, doc, platforms):
    projects = a.request(PROJECTS)
    assert len(projects) == 2 and all(p["writer"] is None for p in projects)
    assert {p["revision"] for p in projects} == {doc["revision"]}
    for name, client in (("alpha", a), ("beta", b)):
        client.request(PROJECTS, dict(action="open", id=directory, write=client is a))
        state = client.request(SCENE)
        assert state["cfg"]["model"] == name and not state["ready"]
        assert not state["candidate"] and state["base"] == identity(doc)
        assert [NOTE] == client.request(API + "resources")["sources"]
        assert client.request(SOURCES, QUERY)["hits"]
        assert source(client, identity(doc))[1] == doc
    for fmt, expected in platforms.items():
        assert export(b, fmt, identity(doc))[1] == expected


def inventory(root):
    return {
        entry.relative_to(root): digest(entry.read_bytes())
        for entry in root.rglob("*")
        if entry.is_file()
    }


def rehearse():
    if not __debug__:
        raise RuntimeError("演练依赖断言，请关闭 Python 优化模式后重试")
    if not shutil.which("openssl"):
        raise RuntimeError("需要 OpenSSL 1.1.1 或更高版本，请将 openssl 加入 PATH")
    with (
        TemporaryDirectory() as tmp,
        patch.object(ModelClient, "request", offline_reply),
    ):
        home = Path(tmp)
        certificate = test_certificate(home, HOST)
        root = home / "original"
        root.mkdir()
        users = {name: secrets.token_urlsafe(20) for name in ("alpha", "beta")}
        accounts = Accounts(root)
        for name, password in users.items():
            accounts.provision(name, password)
        with temporary_studio(root, certificate, users) as clients:
            directory, package, doc, platforms, revisions = handoff(*clients)
        assert all(
            (root / key).exists()
            for key in ("accounts.json", "members", "resources", "projects")
        )
        snapshot = shutil.copytree(root, home / "backup")
        restored = shutil.copytree(snapshot, home / "restored")
        before = inventory(root)
        assert before == inventory(snapshot) == inventory(restored)
        with temporary_studio(restored, certificate, users) as clients:
            restore(*clients, directory, doc, platforms)
        assert before == inventory(root) == inventory(snapshot)
        # Unpack the formal WIR into a new directory with no studio resource store.
        isolated = home / "independent"
        isolated.mkdir()
        WirTransfer.unpack(io.BytesIO(package), isolated)
        project = Project(isolated)
        assert project.doc == doc and not (isolated / "library").exists()
        for fmt, adapter in (("glb", GlbExporter()), ("obj", ObjExporter())):
            receipt = adapter.write(project, home / f"independent.{fmt}")
            assert receipt["verified"] and receipt["sha256"] == platforms[fmt]["sha256"]
        return dict(
            version=VERSION,
            transport="HTTPS loopback",
            clients=2,
            externalModelCalls=0,
            format=doc["format"],
            units=UNITS,
            axes=AXES,
            revisions=revisions,
            source=identity(doc),
            objects=len(doc["scene"]["objects"]),
            assets=len(doc["assets"]),
            rejected=[
                "concurrent lease",
                "pending handoff",
                "stale page",
                "read-only accept",
                "expired question",
                "old download",
            ],
            independentImport=True,
            backupFiles=len(before),
            coldRestore=True,
            platforms=platforms,
            limits="同机隔离目录和测试证书。模型回复离线模拟。未覆盖异机网络、操作系统凭据迁移或目标引擎。",
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Write a new UTF-8 JSON file")
    args = parser.parse_args()
    report = json.dumps(rehearse(), ensure_ascii=False, indent=2)
    if args.out:
        with args.out.open("x", encoding="utf-8") as stream:
            stream.write(report + "\n")
    print(report)
