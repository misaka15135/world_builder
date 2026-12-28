"""Studio-1. Identity lifecycle, transport and archive invariants."""

from io import BytesIO
from zipfile import ZipFile

import pytest

from wb.application.identity import Accounts, Unauthorized
from wb.application.studio_projects import StudioProjects
from wb.common import Invalid
from wb.studio_server import origin


def test_server_only_accepts_named_secure_lan():
    assert origin("127.0.0.1", 80, None, None, None) == ("http", "127.0.0.1")
    assert origin("192.168.1.2", 443, None, True, True) == ("https", "192.168.1.2")
    for args in [
        ("192.168.1.2", 8443, None, None, None),
        ("0.0.0.0", 443, None, True, True),
        ("127.0.0.1", 443, None, True, None),
    ]:
        with pytest.raises(Invalid):
            origin(*args)


def test_account_maintenance_and_canonical_name(tmp_path):
    accounts = Accounts(tmp_path)
    accounts.provision("Alice", "first test password")
    key = accounts.authenticate("alice", "first test password").key
    with pytest.raises(Invalid):
        accounts.provision("ALICE", "another test password")
    accounts.disable("alice")
    with pytest.raises(Unauthorized):
        Accounts(tmp_path).authenticate("Alice", "first test password")
    accounts.provision("Alice", "replaced test password", reset=True)
    assert Accounts(tmp_path).authenticate("ALICE", "replaced test password").key == key
    with pytest.raises(Unauthorized):
        accounts.authenticate("alice", "first test password")
    assert "test password" not in accounts.path.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "name",
    [
        "other.json",
        "private/accounts.json",
        "assets/not-an-id.png",
        "../outside.txt",
        "assets/" + "a" * 64 + ".json",
    ],
)
def test_failed_import_is_invisible(tmp_path, name):
    store = StudioProjects(tmp_path)
    key = store.create("现有")
    before = store.list()
    with BytesIO() as archive:
        with ZipFile(archive, "w") as z:
            z.write(store.entry(key).path / "scene.wir.json", "scene.wir.json")
            z.writestr(name, b"unreferenced")
        with pytest.raises(Invalid):
            store.create("新项目", archive=archive)
    assert StudioProjects(tmp_path).list() == before
    assert not list(tmp_path.rglob("outside.txt"))
