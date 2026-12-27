"""Generate the v1 browser route map and OpenAPI description without user data."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from wb.app import ROOT
from wb.application.workbench import Workspace
from wb.http.api import PREFIX, create_api
from wb.http.contracts import GET, POST
from wb.pickers import DesktopPicker


def documents():
    routes = {k: ["GET", PREFIX + v] for k, v in GET.items()}
    routes.update({k: ["POST", PREFIX + v] for k, (v, _) in POST.items()})
    with TemporaryDirectory() as home:
        workspace = Workspace(Path(home), ROOT / "examples", DesktopPicker())
        assert set(routes) == workspace.idle.keys() | workspace.interactive.keys()
        api = create_api(workspace, ROOT / "ui", "127.0.0.1", "unused")
        schema = api.openapi()
    return {"ui/routes.json": routes, "spec/openapi.json": schema}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, doc in documents().items():
        path = ROOT / name
        if args.check:
            if json.loads(path.read_text("utf8")) != doc:
                raise SystemExit(f"陈旧的接口契约 {name}")
        else:
            path.write_text(
                json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
            )
        print(name)


if __name__ == "__main__":
    main()
