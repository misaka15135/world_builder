"""Desktop and browser composition roots for the same loopback application."""

import argparse
import os
from pathlib import Path

from . import VERSION
from .application.projects import EXAMPLES
from .application.workbench import Workspace
from .http.server import serve
from .pickers import BrowserPicker, DesktopPicker

ROOT = Path(__file__).resolve().parents[1]


class Workbench(Workspace):
    """Compatibility adapter for existing in-process tests and replay drivers."""

    def __init__(self, home, picker=None):
        super().__init__(Path(home), ROOT / "examples", picker or DesktopPicker())

    def dispatch(self, cmd, a=None):
        try:
            if cmd in EXAMPLES:
                return {"data": self.execute("example", {"id": cmd})}
            if cmd == "chooseAssetLibrary":
                return {"data": self.execute(cmd, {})}
            return {"data": self.execute(cmd, a or {})}
        except Exception as exc:
            return {"error": str(exc) or type(exc).__name__}

    def _open(self, path, create=False):
        return self.projects.open(path, create)

    def _stop(self):
        self.execute("stop", {})

    def _creation_flow(self):
        return self.jobs.create_flow(self.projects, self.settings)

    def attach_library(self):
        if hasattr(self, "_choose"):
            self.settings.pin.attach(self._choose("FOLDER"))
            return self.settings.pin.status.copy()
        return super().attach_library()

    _asset_pin = property(lambda self: self.settings.pin)
    _project = property(lambda self: self.projects.current)
    _cfg = property(lambda self: self.settings.data)
    _builder = property(
        lambda self: self.settings.builder,
        lambda self, value: setattr(self.settings, "builder", value),
    )
    _model = property(
        lambda self: self.settings.model,
        lambda self, value: setattr(self.settings, "model", value),
    )
    _job = property(
        lambda self: self.jobs.flow,
        lambda self, value: setattr(self.jobs, "flow", value),
    )
    _plan = property(
        lambda self: self.jobs.plan,
        lambda self, value: setattr(self.jobs, "plan", value),
    )
    _answer = property(lambda self: self.jobs.answer)


def main():
    parser = argparse.ArgumentParser(description="World Builder " + VERSION)
    parser.add_argument(
        "--browser", action="store_true", help="在默认浏览器中打开，Ctrl+C 结束服务"
    )
    parser.add_argument("--home", type=Path, help="本机配置及示例副本目录")
    args = parser.parse_args()
    home = args.home or Path(os.environ["LOCALAPPDATA"]) / "WorldBuilderC2"
    picker = BrowserPicker() if args.browser else DesktopPicker()
    workspace = Workspace(home, ROOT / "examples", picker)
    with serve(workspace, ROOT / "ui") as url:
        if args.browser:
            import threading
            import webbrowser

            if not webbrowser.open(url):
                print("请在本机浏览器打开", url)
            print("World Builder 已启动，按 Ctrl+C 结束本机会话")
            try:
                threading.Event().wait()
            except KeyboardInterrupt:
                return
        else:
            import webview

            picker.window = webview.create_window(
                f"World Builder · {VERSION}",
                url=url,
                width=1440,
                height=920,
                min_size=(960, 650),
                background_color="#edf1f3",
            )
            picker.window.events.closing += lambda: workspace.execute("stop", {})
            webview.start(gui="edgechromium")
