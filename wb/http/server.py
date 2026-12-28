"""An ephemeral loopback listener owned by one window or browser session."""

import secrets
import socket
import threading
import time
from contextlib import contextmanager

import uvicorn

from .api import create_api


@contextmanager
def serve(workspace, ui, *, studio=None):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        host, port = listener.getsockname()
        authority = f"{host}:{port}"
        token = secrets.token_urlsafe(32)
        api = create_api(workspace, ui, authority, token, studio=studio)
        config = uvicorn.Config(
            api,
            host=host,
            port=port,
            http="h11",
            ws="none",
            loop="asyncio",
            lifespan="off",
            log_config=None,
            access_log=False,
            proxy_headers=False,
            timeout_graceful_shutdown=3,
        )
        server = uvicorn.Server(config)
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [listener]}, daemon=True
        )
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started:
                if not thread.is_alive() or time.monotonic() >= deadline:
                    raise RuntimeError("本机工作台服务启动失败")
                time.sleep(0.01)
            # Fragments never enter the HTTP request line or server logs.
            yield f"http://{authority}/" + ("" if studio else "#" + token)
        finally:
            server.should_exit = True
            thread.join(timeout=5)
            (studio or workspace).close()
