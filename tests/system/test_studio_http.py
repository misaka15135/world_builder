"""Studio-1. Real HTTP and local WIR files. No paid model requests."""

import io
import secrets
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from urllib.parse import urlsplit
from zipfile import ZipFile

import pytest

from tests.test_c2 import changed
from wb.app import ROOT
from wb.application.identity import Accounts
from wb.application.studio import Studio
from wb.common import canonical, decode
from wb.http.server import serve


class Browser:
    def __init__(self, url):
        self.host = urlsplit(url).netloc
        self.token = ""
        self.context = None

    def send(self, path, data=None, *, method=None, **headers):
        connection = HTTPConnection(self.host, timeout=30)
        try:
            opts = {"Content-Type": "application/json"}
            if self.token:
                opts["Authorization"] = "Bearer " + self.token
            if self.context:
                opts["X-WB-Context"] = self.context
            if isinstance(data, dict):
                data = canonical(data)
            connection.request(
                method or ("GET" if data is None else "POST"),
                path,
                data,
                {**opts, **headers},
            )
            res = connection.getresponse()
            raw = res.read()
            self.context = res.headers.get("X-WB-Context", self.context)
            if res.headers.get("content-type", "").startswith("application/json"):
                return res.status, decode(raw)
            return res.status, raw
        finally:
            connection.close()

    def call(self, path, body=None, **headers):
        code, data = self.send(path, body, **headers)
        assert code == 200, (path, code, str(data)[:240])
        return data["data"] if isinstance(data, dict) else data

    def login(self, name, password):
        self.token = self.call("/studio/login", dict(username=name, password=password))[
            "token"
        ]
        self.context = None
        self.call("/api/v1/session")
        assert self.context


@pytest.fixture
def members(tmp_path):
    store = Accounts(tmp_path)
    pw = secrets.token_urlsafe(24)
    store.provision("设计甲", pw)
    store.provision("设计乙", pw)
    service = Studio(tmp_path, ROOT / "examples")
    with serve(None, ROOT / "ui", studio=service) as url:
        a, b = Browser(url), Browser(url)
        a.login("设计甲", pw)
        b.login("设计乙", pw)
        yield a, b, service, pw


def test_anonymous_origin_rotation_and_revocation(members):
    a, b, service, pw = members
    anon = Browser("http://" + a.host)
    assert anon.call("/studio/info")["studio"]
    assert anon.send("/studio/projects")[0] == 401
    assert (
        anon.send(
            "/studio/login",
            dict(username="设计甲", password=pw),
            Origin="https://unrelated.example",
        )[0]
        == 403
    )
    assert (
        anon.send("/studio/login", dict(username="设计甲", password="wrong"))[0] == 401
    )
    a.call("/api/v1/projects", dict(name="试验"))
    anon.login("设计甲", pw)
    assert anon.call("/api/v1/session")["open"]
    assert a.send("/api/v1/session")[0] == 401
    assert b.send("/api/v1/settings/blender", {"path": "user-selected.exe"})[0] == 409
    assert b.send("/api/v1/settings/assets/attach", {})[0] in (404, 405)
    assert (
        b.send(
            "/api/v1/settings/model",
            dict(model="my-model", host="unknown.example", send=False),
        )[0]
        == 409
    )
    anon.call("/studio/logout", {})
    assert anon.send("/api/v1/session")[0] == 401
    assert b.call("/studio/projects")[0]["writer"] is None
    assert b.send("/api/v1/scene")[0] == 409


def test_one_writer_isolated_candidate_and_formal_refresh(members):
    a, b, service, _ = members
    a.call("/api/v1/projects/examples", dict(id="demo"))
    row = b.call("/studio/projects")[0]
    assert row["writer"] == "设计甲"
    assert b.send("/studio/open", dict(id=row["id"], write=True))[0] == 409
    b.call("/studio/open", dict(id=row["id"], write=False))
    assert not b.call("/api/v1/scene")["studio"]["writable"]
    assert b.send("/api/v1/jobs", dict(text="变更"))[0] == 409
    project = service.sessions.lookup(a.token).workspace.projects.project()
    before = project.base
    project.offer(before, changed(project), "desk_01")
    change = a.call("/api/v1/scene")["candidate"]["id"]
    assert b.call("/api/v1/scene")["candidate"] is None
    assert b.send("/api/v1/candidates/reject", dict(id=change))[0] == 409
    assert a.send("/studio/lease", dict(write=False))[0] == 409
    a.call("/api/v1/candidates/accept", dict(id=change, base=before))
    assert b.call("/api/v1/scene")["base"]["revision"] == before["revision"] + 1
    a.call("/studio/lease", dict(write=False))
    with ThreadPoolExecutor(max_workers=2) as pool:
        requests = [
            pool.submit(m.send, "/studio/lease", dict(write=True)) for m in (a, b)
        ]
        assert sorted(f.result()[0] for f in requests) == [200, 409]
    assert sum(m.call("/api/v1/session")["studio"]["writable"] for m in (a, b)) == 1


def test_formal_package_and_scoped_downloads(members, tmp_path):
    a, b, _, _ = members
    a.call("/api/v1/projects/examples", dict(id="demo"))
    info = a.call("/api/v1/scene")
    assert str(tmp_path) not in str(info)
    for fmt in ("glb", "obj"):
        report = a.call("/api/v1/exports", dict(format=fmt))
        assert "path" not in report and a.call(report["download"])
        assert b.send(report["download"])[0] == 409
    package = a.call("/studio/wir")
    with ZipFile(io.BytesIO(package)) as z:
        assert "scene.wir.json" in z.namelist()
        assert all(
            s == "scene.wir.json" or s.startswith("assets/") for s in z.namelist()
        )
    b.call("/studio/wir", package, **{"Content-Type": "application/zip"})
    other = b.call("/api/v1/scene")
    assert info["base"] == other["base"]
    assert other["studio"]["projectId"] != info["studio"]["projectId"]
    assert len(a.call("/studio/projects")) == 2
    assert (
        b.send("/studio/wir", b"bad", **{"Content-Type": "application/zip"})[0] == 409
    )
    assert len(a.call("/studio/projects")) == 2


def test_shared_resources_and_user_credentials(members, monkeypatch):
    a, b, studio, _ = members
    a.call("/api/v1/projects", dict(name="第一组"))
    b.call("/api/v1/projects", dict(name="第二组"))
    a.call(
        "/studio/source",
        dict(title="建筑手记.md", text="入口设置双层骑楼。", share=False),
    )
    assert "建筑手记.md" in b.call("/api/v1/library")["sources"]
    a.call("/api/v1/settings/web", dict(value=True))
    assert not b.call("/api/v1/scene")["web"]
    saved = {}
    monkeypatch.setattr(
        "wb.application.settings.credential",
        lambda ref, value: saved.update({ref: value}),
    )
    monkeypatch.setattr("wb.model.ModelClient.probe", lambda self: {"checked": True})
    for browser in (a, b):
        for host in ("api.deepseek.com", "api.openai.com"):
            browser.call(
                "/api/v1/settings/model",
                dict(host=host, key=secrets.token_hex(), model="model-a", send=True),
            )
    assert len(saved) == 4
    assert not any(key in str(a.call("/api/v1/scene")["cfg"]) for key in saved.values())
    now = studio.sessions.clock()
    studio.sessions.clock = lambda: now + 1801
    studio.sessions.expire()
    assert b.send("/api/v1/session")[0] == 401
    assert not any(i["writer"] for i in studio.projects.list())


def test_stale_tab_and_inflight_request_cannot_follow_a_switch(members):
    from wb.application.identity import Unauthorized
    from wb.common import Invalid

    a, b, studio, pw = members
    a.call("/api/v1/projects/examples", dict(id="demo"))
    tab = Browser("http://" + a.host)
    tab.token, tab.context = a.token, a.context
    delayed = studio.bind(a.token, a.context)
    a.call("/api/v1/projects/examples", dict(id="demo"))
    assert a.context and tab.context != a.context
    with pytest.raises(Invalid, match="已改变"):
        delayed.execute("lease", dict(write=False))
    assert tab.send("/studio/lease", dict(write=False))[0] == 409
    assert tab.send("/studio/wir")[0] == 409
    assert a.call("/api/v1/session")["studio"]["writable"]
    rotated = studio.bind(a.token, a.context)
    a.login("设计甲", pw)
    with pytest.raises(Unauthorized):
        rotated.execute("lease", dict(write=False))
