"""Offline regression checks for the Windows connection probe."""

import json
from unittest.mock import Mock

import pytest

from wb.application.settings import Settings
from wb.common import Invalid
from wb.composition.recovery import recoverable
from wb.model import DEFAULT_MODEL, credential


@pytest.fixture
def vault(monkeypatch):
    backend = pytest.importorskip("win32cred")
    read = Mock()
    monkeypatch.setattr(backend, "CredRead", read)
    monkeypatch.setattr(backend, "CredWrite", Mock())
    return read


@pytest.mark.parametrize(
    "code, message",
    [(1168, "未设置"), (5, "错误码 5"), (None, "组件缺失")],
)
def test_vault_failures(vault, code, message):
    import pywintypes

    vault.side_effect = (
        ModuleNotFoundError("win32timezone")
        if code is None
        else pywintypes.error(code, "CredRead", "private detail")
    )
    with pytest.raises(Invalid, match=message) as error:
        credential("WorldBuilder.Test")
    assert "private detail" not in str(error.value)
    assert not recoverable(error.value)


def test_probe_uses_saved_value_for_both_requests(vault, tmp_path, monkeypatch):
    token = "local-test-value"
    vault.return_value = {"CredentialBlob": token.encode("utf-16-le")}
    connection = Mock()
    monkeypatch.setattr(
        "wb.model.http.client.HTTPSConnection", lambda *a, **k: connection
    )

    def respond(method, path, body, headers):
        assert headers["Authorization"] == "Bearer " + token
        context = json.loads(json.loads(body)["messages"][-1]["content"])
        if "task" in context:
            reply = dict(action="inspect_space", arguments={"object_id": "gauge"})
        else:
            reply = dict(action="propose", arguments=context)
        choice = dict(finish_reason="stop", message={"content": json.dumps(reply)})
        response = connection.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps(dict(choices=[choice])).encode()

    connection.request.side_effect = respond
    settings = Settings(tmp_path)
    settings.probe_model(DEFAULT_MODEL, token, True)
    assert settings.model.ready and connection.request.call_count == 2
    assert vault.call_count == 3
    assert token not in settings.path.read_text(encoding="utf-8")
