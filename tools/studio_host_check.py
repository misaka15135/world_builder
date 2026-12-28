"""Verify a packaged Studio-1 host with temporary members, Chrome and HTTPS.
WIR-C2 / metres, radians, RH ENU. Same machine only. No external models.
"""

import argparse
import ipaddress
import secrets
import socket
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from wb.application.identity import Accounts

from .package_studio import EXE, HOST
from .studio_check import exercise as tls_exercise
from .studio_check import test_certificate
from .ui_studio import exercise as ui_exercise


@contextmanager
def running(exe, root, host, extra):
    with socket.socket() as sock:
        sock.bind((host, 0))
        port = sock.getsockname()[1]
    command = [
        str(exe),
        "--root",
        str(root),
        "serve",
        "--host",
        host,
        "--port",
        str(port),
        *extra,
    ]
    with subprocess.Popen(
        command, cwd=root, creationflags=subprocess.CREATE_NO_WINDOW
    ) as proc:
        try:
            deadline = time.monotonic() + 35
            while proc.poll() is None and time.monotonic() < deadline:
                try:
                    with socket.create_connection((host, port), timeout=0.3):
                        break
                except OSError:
                    time.sleep(0.12)
            else:
                raise RuntimeError("Packaged host did not start")
            yield port
        finally:
            if proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=15)


def check(folder, host):
    exe = folder.resolve(strict=True) / (EXE + ".exe")
    address = ipaddress.IPv4Address(host)
    assert (
        address.is_private and not address.is_unspecified and not address.is_multicast
    )
    password = secrets.token_urlsafe(22)
    users = dict(Lin=password, Zhou=password)
    for browser in (True, False):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            accounts = Accounts(root)
            for name, value in users.items():
                accounts.provision(name, value)
            if browser:
                with (
                    running(exe, root, "127.0.0.1", []) as port,
                    sync_playwright() as pw,
                ):
                    instance = pw.chromium.launch(
                        channel="chrome", args=["--enable-unsafe-swiftshader"]
                    )
                    try:
                        ui_exercise(
                            instance, f"http://127.0.0.1:{port}/", password, root, None
                        )
                    finally:
                        instance.close()
            else:
                cert, key = test_certificate(root, host)
                with running(
                    exe, root, host, ["--cert", str(cert), "--key", str(key)]
                ) as port:
                    tls_exercise(host, port, cert, users, [])
                    print(
                        "Packaged HTTPS: login, project, read-only, handoff and logout OK"
                    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--folder", type=Path, default=HOST)
    args = parser.parse_args()
    check(args.folder, args.host)
