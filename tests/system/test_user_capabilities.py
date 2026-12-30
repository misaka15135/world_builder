"""UC01, HTTP v2. Temporary studio, simulated providers and a one-metre gauge."""

import secrets
from unittest.mock import Mock

import pytest

from tests.system.test_studio_http import Browser
from wb.app import ROOT
from wb.application.identity import Accounts
from wb.application.settings import Settings
from wb.application.studio import Studio
from wb.common import Invalid
from wb.http.server import serve

SESSION = "/api/v2/session"
SETTINGS = "/api/v2/settings"


def test_member_probes_before_opening_project_and_no_stale_receipts(
    tmp_path, monkeypatch
):
    password = secrets.token_urlsafe(20)
    Accounts(tmp_path).provision("Lin", password)
    placeholder = tmp_path / "host-private" / "blender.exe"
    build = Mock(return_value=(None, {"lengthM": 1}))
    monkeypatch.setattr("wb.application.settings.BlenderBuilder.build", build)

    def probe(client):
        client.ready = True
        return {"model": client.model}

    monkeypatch.setattr("wb.model.ModelClient.probe", probe)
    service = Studio(tmp_path, ROOT / "examples", blender=placeholder)
    with serve(None, ROOT / "ui", studio=service) as url:
        user = Browser(url)
        user.login("Lin", password)
        session = user.call(SESSION)
        assert not session["open"] and not session["ready"]
        assert session["cfg"]["blender"] == "server" and not session["blenderReady"]
        assert "host-private" not in str(session)
        build.assert_not_called()
        user.call(SETTINGS, dict(action="model", model="offline", send=False))
        user.call(SETTINGS, dict(action="blender"))
        build.assert_called_once_with("cube", {})
        checked = user.call(SESSION)
        assert not checked["open"] and checked["blenderReady"] and checked["ready"]
        assert checked["cfg"]["cube"] == {"lengthM": 1}
        assert not checked["cfg"]["send"]
        user.call("/api/v2/projects", dict(action="example", id="demo"))
        scene = user.call("/api/v2/scene")
        assert scene["blenderReady"] and "host-private" not in str(scene)
        user.call(SESSION, method="DELETE")
        user.login("Lin", password)
        fresh = user.call(SESSION)
        assert not fresh["blenderReady"] and not fresh["ready"]
        assert "cube" not in fresh["cfg"] and "probe" not in fresh["cfg"]
        user.call(SETTINGS, dict(action="blender"))
        build.side_effect = OSError(str(placeholder))
        code, body = user.send(SETTINGS, dict(action="blender"))
        assert code == 409 and "联系管理员" in body["error"]
        assert "host-private" not in str(body)
        user.call("/api/v2/projects", dict(action="example", id="demo"))
        scene = user.call("/api/v2/scene")
        assert not scene["blenderReady"] and "cube" not in scene["cfg"]
        assert scene["formalCount"] and scene["snap"]


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        (400, "模型名称"),
        (401, "API 密钥"),
        (402, "余额"),
        (403, "访问权限"),
        (429, "请求频率"),
        (503, "服务状态"),
        (TimeoutError(), "网络"),
        (b'{"choices":[]}', "JSON"),
        (b"invalid reply", "JSON"),
        (b'{"choices":[{"finish_reason":"stop","message":{"content":"{}"}}]}', "JSON"),
    ],
)
def test_probe_explains_recovery_and_clears_failed_readiness(
    tmp_path, monkeypatch, response, expected
):
    conn = Mock()
    if isinstance(response, BaseException):
        conn.request.side_effect = response
    elif isinstance(response, bytes):
        conn.getresponse.return_value.status = 200
        conn.getresponse.return_value.read.return_value = response
    else:
        conn.getresponse.return_value.status = response
    monkeypatch.setattr("wb.model.http.client.HTTPSConnection", lambda *a, **k: conn)
    monkeypatch.setattr("wb.model.credential", lambda ref: "offline-token")
    settings = Settings(tmp_path)
    settings.model.ready = True
    settings.data["probe"] = {"at": "old"}
    with pytest.raises(Invalid) as error:
        settings.probe_model("offline", "", True)
    assert "请" in str(error.value) and expected in str(error.value)
    assert "offline-token" not in str(error.value)
    assert "probe" not in settings.data and not settings.model.ready
    assert conn.request.call_count == 1
