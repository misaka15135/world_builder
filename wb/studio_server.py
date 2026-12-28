"""WB Studio-1. One trusted server process for all members of a workshop."""

import argparse
import getpass
import ipaddress
import os
import threading
from contextlib import contextmanager
from pathlib import Path

import uvicorn
from filelock import FileLock, Timeout

from . import VERSION
from .application.identity import Accounts
from .common import Invalid, require
from .geometry import detect
from .model import ModelClient

ROOT = Path(__file__).resolve().parents[1]


def origin(host, port, public, cert, key):
    address = ipaddress.IPv4Address(host)
    require(1 <= port <= 65535, "端口超出范围")
    require(bool(cert) == bool(key), "请同时提供证书与私钥")
    require(not address.is_multicast, "不支持多播地址")
    require(address.is_loopback or bool(cert), "局域网监听需要 TLS 证书与私钥")
    if public:
        ModelClient(host=public)
        require(not address.is_loopback or bool(cert), "外部访问需要 HTTPS")
    require(not address.is_unspecified or public, "监听全部网卡时需指定公开域名")
    scheme = "https" if cert else "http"
    suffix = "" if port == (443 if cert else 80) else f":{port}"
    return scheme, (public or host).lower() + suffix


@contextmanager
def lifecycle(service):
    stop = threading.Event()

    def reap():
        while not stop.wait(60):
            service.sessions.expire()

    thread = threading.Thread(target=reap, name="studio-sessions", daemon=True)
    thread.start()
    try:
        yield service
    finally:
        stop.set()
        thread.join()
        service.close()


def run(args):
    from .application.studio import DEFAULT_HOSTS, Studio
    from .http.api import create_api

    scheme, authority = origin(
        args.host, args.port, args.public_name, args.cert, args.key
    )
    for file in (args.cert, args.key, args.blender):
        if file:
            require(file.is_file(), "指定的服务端文件不存在")
    require(
        any(row["enabled"] for row in Accounts(args.root).rows.values()),
        "请先用 add-user 创建工作室账号",
    )
    hosts = (*DEFAULT_HOSTS, *(ModelClient(host=h).host for h in args.allow_model))
    service = Studio(
        args.root,
        ROOT / "examples",
        asset_root=args.assets,
        blender=args.blender or detect(),
        hosts=hosts,
    )
    with lifecycle(service):
        app = create_api(
            None, ROOT / "ui", authority, "", studio=service, scheme=scheme
        )
        print(f"World Builder {VERSION}    {scheme}://{authority}/", flush=True)
        uvicorn.run(
            app,
            host=args.host,
            port=args.port,
            ssl_certfile=str(args.cert) if args.cert else None,
            ssl_keyfile=str(args.key) if args.key else None,
            http="h11",
            ws="none",
            loop="asyncio",
            lifespan="off",
            access_log=False,
            proxy_headers=False,
            workers=1,
            timeout_graceful_shutdown=15,
        )


def main(argv=None):
    parser = argparse.ArgumentParser(description=f"World Builder Studio {VERSION}")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(os.getenv("LOCALAPPDATA", Path.home())) / "WorldBuilderStudio",
    )
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("add-user", "reset-password", "disable-user"):
        commands.add_parser(name).add_argument("username")
    serve = commands.add_parser("serve")
    serve.add_argument(
        "--host", default="127.0.0.1", help="本机 IPv4，局域网使用具体网卡地址"
    )
    serve.add_argument("--port", type=int, default=8443)
    serve.add_argument("--public-name", help="浏览器使用的 DNS 名称，不带协议和端口")
    serve.add_argument(
        "--allow-model", action="append", default=[], help="允许的附加模型域名，可重复"
    )
    for option in ("cert", "key", "assets", "blender"):
        serve.add_argument("--" + option, type=Path)
    args = parser.parse_args(argv)
    args.root = args.root.resolve()
    args.root.mkdir(parents=True, exist_ok=True)
    try:
        with FileLock(str(args.root / ".studio.lock"), timeout=0):
            if args.action == "serve":
                return run(args)
            accounts = Accounts(args.root)
            if args.action == "disable-user":
                accounts.disable(args.username)
            else:
                password = getpass.getpass("账号密码（至少12个字符） ")
                require(password == getpass.getpass("重复密码 "), "两次密码不同")
                accounts.provision(
                    args.username, password, reset=args.action == "reset-password"
                )
            print("工作室账号已更新")
    except Timeout:
        parser.error("数据目录正在使用，请在服务停止后管理账号")
    except (ValueError, Invalid, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
