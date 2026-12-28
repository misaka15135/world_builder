"""HTTP v2 HTTPS acceptance. Disposable accounts, WIR-C2 metres/radians/ENU.
Run on an assigned IPv4 address. This checks a local interface, not a second device.
"""

import argparse
import hashlib
import io
import ipaddress
import json
import secrets
import socket
import ssl
import subprocess
import threading
import time
import zipfile
from http.client import HTTPSConnection
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn

from wb import VERSION
from wb.app import ROOT
from wb.application.identity import Accounts
from wb.application.studio import Studio
from wb.common import canonical, digest
from wb.http.api import create_api
from wb.studio_server import lifecycle


class Station:
    def __init__(self, host, port, ca):
        self.host, self.port = host, port
        self.context = ssl.create_default_context(cafile=str(ca))
        self.token = ""
        self.selection = None

    def request(self, path, data=None, expected=200, *, method=None):
        conn = HTTPSConnection(self.host, self.port, context=self.context, timeout=180)
        headers = {"Authorization": "Bearer " + self.token} if self.token else {}
        if self.selection:
            headers["X-WB-Context"] = self.selection
        if isinstance(data, dict):
            headers["Content-Type"] = "application/json"
            data = canonical(data)
        elif data is not None:
            headers["Content-Type"] = "application/zip"
        try:
            conn.request(
                method or ("POST" if data is not None else "GET"),
                path,
                body=data,
                headers=headers,
            )
            r = conn.getresponse()
            body = r.read()
            assert r.status == expected, (path, r.status, body[:128])
            if expected == 200:
                self.selection = r.headers.get("X-WB-Context", self.selection)
                return (
                    json.loads(body)["data"]
                    if r.headers["Content-Type"].startswith("application/json")
                    else body
                )
        finally:
            conn.close()


def exercise(host, port, cert, users, projects):
    editor, reader = [Station(host, port, cert) for _ in users]
    editor.request("/api/v2/projects", expected=401)
    for station, (name, password) in zip((editor, reader), users.items()):
        station.token = station.request(
            "/api/v2/session", dict(username=name, password=password)
        )["token"]
        station.request("/api/v2/session")
    editor.request("/api/v2/projects", dict(action="example", id="demo"))
    row = reader.request("/api/v2/projects")[0]
    reader.request(
        "/api/v2/projects", dict(action="open", id=row["id"], write=True), 409
    )
    reader.request("/api/v2/projects", dict(action="open", id=row["id"], write=False))
    reader.request("/api/v2/jobs", dict(action="generate", text="未取得写入权"), 409)
    editor.request("/api/v2/projects", dict(action="lease", write=False))
    reader.request("/api/v2/projects", dict(action="lease", write=True))
    editor.request("/api/v2/settings", dict(action="web", value=True), 409)
    reader.request("/api/v2/session", method="DELETE")
    reader.request("/api/v2/projects", expected=401)
    assert editor.request("/api/v2/projects")[0]["writer"] is None
    result = []
    for path in projects:
        start = time.perf_counter()
        doc = json.loads((path / "scene.wir.json").read_bytes())
        package = io.BytesIO()
        with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(path / "scene.wir.json", "scene.wir.json")
            for asset in doc["assets"]:
                z.write(path / asset["path"], asset["path"])
        editor.request("/api/v2/projects", package.getvalue())
        state = editor.request("/api/v2/scene")
        assert state["base"]["contentHash"] == doc["contentHash"]
        assert len(state["objects"]) == len(doc["scene"]["objects"])
        report = editor.request("/api/v2/delivery", dict(format="glb"))
        binary = editor.request(report["download"])
        before = (path.parent / "World.glb").read_bytes()
        assert report["verified"] and digest(binary) == report["sha256"]
        assert binary == before, "GLB 需逐字节核对后再评定回归"
        result.append(
            dict(
                case=path.parent.name,
                objects=len(state["objects"]),
                contentHash=doc["contentHash"],
                glbBytes=len(binary),
                sha256=hashlib.sha256(binary).hexdigest(),
                equal=True,
                durationS=round(time.perf_counter() - start, 3),
            )
        )
    return result


def test_certificate(home, host):
    cert, key = home / "test.crt", home / "test.key"
    config = home / "openssl.cnf"
    config.write_text("[req]\ndistinguished_name=dn\n[dn]\n", encoding="ascii")
    subprocess.run(
        [
            "openssl",
            "req",
            "-config",
            str(config),
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-days",
            "1",
            "-keyout",
            str(key),
            "-out",
            str(cert),
            "-subj",
            "/CN=WorldBuilderTest",
            "-addext",
            "subjectAltName=IP:" + host,
        ],
        check=True,
    )
    return cert, key


def check(address, projects):
    host = str(ipaddress.IPv4Address(address))
    assert (
        ipaddress.ip_address(host).is_private
        and not ipaddress.ip_address(host).is_unspecified
    )
    with TemporaryDirectory() as tmp, socket.socket() as listener:
        home = Path(tmp)
        cert, key = test_certificate(home, host)
        users = {name: secrets.token_urlsafe(22) for name in ("alpha", "beta")}
        accounts = Accounts(home)
        for name, password in users.items():
            accounts.provision(name, password)
        listener.bind((host, 0))
        port = listener.getsockname()[1]
        with lifecycle(Studio(home, ROOT / "examples")) as studio:
            app = create_api(
                None, ROOT / "ui", f"{host}:{port}", "", studio=studio, scheme="https"
            )
            server = uvicorn.Server(
                uvicorn.Config(
                    app,
                    host=host,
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
                for _ in range(200):
                    if server.started:
                        break
                    time.sleep(0.05)
                assert server.started
                data = exercise(host, port, cert, users, projects)
            finally:
                server.should_exit = True
                thread.join(20)
                assert not thread.is_alive()
    return dict(
        version=VERSION,
        axes="RH ENU",
        units="m,rad,s",
        host="loopback" if host.startswith("127.") else "private IPv4",
        limitations="同机两 HTTPS 客户端，独立临时账户，测试证书仅当前客户端信任，未使用第二台设备。",
        login=True,
        leaseHandoff=True,
        logout=True,
        comparisons=data,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--host", default="127.0.0.1")
    cli.add_argument("--wir", action="append", type=Path, default=[])
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    report = json.dumps(check(args.host, args.wir), ensure_ascii=False, indent=2)
    if args.out:
        args.out.write_text(report + "\n", encoding="utf-8")
    print(report)
