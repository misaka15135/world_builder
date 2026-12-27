"""Real loopback requests, real temporary files, no API provider traffic."""

from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from types import SimpleNamespace
from urllib.parse import urlsplit

import pytest

from tests.test_mas_assetlib_mount import shared
from wb.app import ROOT, Workbench, serve
from wb.common import canonical, decode

stock = shared


class Client:
    def __init__(self, url):
        location = urlsplit(url)
        self.authority = location.netloc
        self.auth = "Bearer " + location.fragment

    def send(self, path, body=None, **headers):
        conn = HTTPConnection(self.authority, timeout=45)
        try:
            data = canonical(body) if isinstance(body, dict) else body
            conn.request(
                "GET" if data is None else "POST",
                "/api/v1/" + path,
                data,
                {
                    "Content-Type": "application/json",
                    "Authorization": self.auth,
                    **headers,
                },
            )
            response = conn.getresponse()
            return response.status, decode(response.read())
        finally:
            conn.close()

    def call(self, path, body=None):
        code, data = self.send(path, body)
        assert code == 200, (path, code, data)
        return data["data"]


@pytest.fixture
def session(tmp_path):
    picker = SimpleNamespace(
        folder=lambda: tmp_path, document=lambda source: tmp_path / "book.md"
    )
    app = Workbench(tmp_path / "home", picker)
    with serve(app, ROOT / "ui") as url:
        yield Client(url), app


def test_http_boundary(session):
    client, app = session
    assert client.send("session", Authorization="")[0] == 401
    assert client.send("session", Origin="https://other.example")[0] == 403
    assert client.send("session", Host="example.org")[0] == 403
    assert client.send("projects", b'{"name":"x","name":"y"}')[0] == 400
    assert client.send("projects", b'{"name":NaN}')[0] == 400
    assert client.send("projects", {}, **{"Content-Type": "text/plain"})[0] == 415
    assert client.send("jobs/current?cursor=-1")[0] == 422
    assert client.send("settings/web", dict(value=1))[0] == 422
    assert client.send("projects/open", dict(path="private"))[0] == 422
    status, result = client.send("settings/model", dict(key="sensitive-test", model=[]))
    assert status == 422 and "sensitive-test" not in str(result)
    assert client.send("internal", {})[0] == 404
    assert not app.session()["open"]
    assert client.send("scene")[0] == 409
    assert client.call("session")["examples"]["demo"] == "研究室示例"


def test_selective_preview_buffers_preserve_topology_and_isolate_requests(session):
    client, _ = session
    client.call("projects/examples", dict(id="demo"))
    full = client.call("scene")["snap"]
    original = full["meshes"][0]
    key = original["meshId"]
    partial = client.call("scene?known=" + key)["snap"]
    assert full["format"] == "Preview-1" and partial["format"] == "PreviewDelta-1"
    assert (
        full["objects"] == partial["objects"]
        and full["materials"] == partial["materials"]
    )
    borrowed = partial["meshes"][0]
    assert borrowed.pop("reuse") == key
    assert borrowed == {
        k: v
        for k, v in original.items()
        if k not in ("positions", "normals", "indices", "uv0")
    }
    assert partial["meshes"][1:] == full["meshes"][1:]
    assert client.call("scene?known=" + "a" * 64)["snap"]["meshes"] == full["meshes"]
    assert client.call("scene")["snap"]["meshes"] == full["meshes"]
    for invalid in ("junk", key + "%2C", "%2C".join([key] * 49)):
        assert client.send("scene?known=" + invalid)[0] == 422


def test_projects_knowledge_and_draft(session, tmp_path):
    client, app = session
    client.call("projects", {"name": "初稿"})
    assert (tmp_path / "初稿/scene.wir.json").is_file()
    assert client.call("scene")["base"]["revision"] == 0
    (tmp_path / "book.md").write_text("黄铜环形吊灯", encoding="utf8")
    client.call("library/sources", dict(share=False))
    assert client.call("library/search", dict(query="黄铜环形吊灯"))["hits"]
    assert not app.projects.catalog().search("黄铜环形吊灯", shared=True)["hits"]
    client.call("library/sources/remove", dict(title="book.md"))
    assert not client.call("library")["sources"]
    params = dict(tool="box", parameters=dict(size=[1, 2, 3]), color="oak")
    assert not client.call("assets/preview", params)["objects"][0]["selectable"]
    client.call("assets", dict(name="展示台"))
    assert len(client.call("library")["assets"]) == 1
    assert client.send("assets", dict(name="过期"))[0] == 409
    client.call("assets/preview", params)
    client.call("projects", {"name": "第二份"})
    assert client.send("assets", dict(name="不得串项目"))[0] == 409
    assert client.send("exports", {})[0] == 409


def test_concurrent_switches_expose_whole_snapshots(session):
    client, _ = session
    client.call("projects", dict(name="A"))
    with ThreadPoolExecutor(max_workers=4) as pool:
        calls = [pool.submit(client.call, "scene") for _ in range(3)]
        client.call("projects", dict(name="B"))
        snapshots = [task.result() for task in calls] + [client.call("scene")]
    assert snapshots[-1]["name"] == "B"
    for item in snapshots:
        assert item["name"] in ("A", "B") and item["path"].endswith(item["name"])
        assert item["snap"] is None and item["candidate"] is None


def test_probe_authorization_and_projection(session, monkeypatch, tmp_path):
    client, app = session
    from wb.application import settings

    stored = {}

    def fake_probe(model):
        model.ready = True
        return {"model": model.model}

    def fake_build(tool, params):
        assert tool == "cube" and not params
        return None, {"lengthM": 1}

    monkeypatch.setattr(settings.ModelClient, "probe", fake_probe)
    monkeypatch.setattr(
        settings, "credential", lambda ref, value: stored.update({ref: value})
    )
    monkeypatch.setattr(
        settings, "BlenderBuilder", lambda path: SimpleNamespace(build=fake_build)
    )
    client.call("projects", dict(name="测试"))
    secret = "test-local-placeholder"
    client.call(
        "settings/model",
        dict(
            host="api.example.org", model="chat-1", send=True, vision=True, key=secret
        ),
    )
    assert stored == {"WorldBuilder.C2.Compatible.api.example.org": secret}
    assert client.call("settings/blender", dict(path="test.exe")) == {"lengthM": 1}
    client.call("settings/web", dict(value=True))
    state = client.call("scene")
    assert state["web"] and state["ready"] and state["blenderReady"]
    assert state["cfg"]["vision"] and secret not in str(state)
    for path in tmp_path.rglob("*.json"):
        assert secret.encode() not in path.read_bytes()
    client.call("settings/web", dict(value=False))
    client.call("settings/revoke", {})
    assert not client.call("scene")["web"] and not app.settings.data["send"]


def test_catalog_preview_and_stale_sources(session, monkeypatch):
    client, app = session
    client.call("projects/examples", dict(id="demo"))
    sample = client.call("assets/preview", dict(target="chair_01"))
    assert sample["objects"]
    client.call("assets", dict(name="座椅"))
    ref = next(iter(client.call("library")["assets"]))
    assert client.call("assets/preview", dict(asset=ref))["objects"]
    assert client.send("assets/preview", dict(asset="missing"))[0] == 409
    assert client.send("assets", dict(name="上一个样件"))[0] == 409

    def fail(*args, **kwargs):
        raise ValueError("显示不可用")

    monkeypatch.setattr("wb.application.view.project", fail)
    view = client.call("scene")
    assert view["diagnostic"] and not view["snap"] and view["objects"]
    assert client.call("exports", {"format": "glb"})["verified"]


def test_request_size_and_validation(session):
    client, _ = session
    assert client.send("projects/open", b"{}" + b" " * 1_999_999)[0] == 413
    assert client.send("jobs", dict(text="x" * 4001))[0] == 422
    assert client.send("jobs", dict(text="x" * 4000))[0] == 409
    assert client.send("assets/preview", dict(asset=None))[0] == 422
    code, contract = client.send("openapi.json")
    assert code == 200 and contract["security"] == [{"LocalSession": []}]
    assert contract["components"]["schemas"]["Probe"]["properties"]["key"]["writeOnly"]


def test_no_eligible_entry_group():
    from wb.handoff_entry import survey

    context = SimpleNamespace(
        subdivision={"level1": [{"id": "entry", "entrySlots": [1]}]}
    )
    inventory = [
        dict(id="entry", groups=[]),
        dict(id="other", groups=[{"path": "other/desk"}]),
    ]
    assert survey((context, None), inventory) is None


def test_pinned_read_only_library(session, stock):
    client, app = session
    origin, writer, _ = stock
    client.call("projects/examples", dict(id="demo"))
    app.projects.picker.folder = lambda: origin.file.root
    assert client.call("settings/assets/attach", {}) == {"state": "ready", "count": 2}
    assert str(origin.file.root) not in str(client.call("scene"))
    index = writer.root / "catalog.json"
    index.write_bytes(index.read_bytes() + b" ")
    assert app.settings.pin.refresh() is None
    assert client.call("scene")["assetLibrary"]["state"] == "unavailable"
    assert client.call("settings/assets/detach", {})["state"] == "off"
