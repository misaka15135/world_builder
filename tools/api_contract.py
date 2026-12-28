"""Generate both current HTTP v2 contracts and their shared browser route map."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from wb.app import ROOT
from wb.application.workbench import Workspace
from wb.http.api import CURRENT, create_api
from wb.pickers import DesktopPicker


def browser_routes(schema):
    routes = {}
    for path, operations in schema["paths"].items():
        assert path.startswith(CURRENT)
        for verb, operation in operations.items():
            name = operation["operationId"]
            assert name not in routes
            routes[name] = [verb.upper(), path]
    return routes


def documents():
    with TemporaryDirectory() as home:
        workspace = Workspace(Path(home), ROOT / "examples", DesktopPicker())
        api = create_api(workspace, ROOT / "ui", "127.0.0.1", "unused")
        schema = api.openapi()
    shared = create_api(None, ROOT / "ui", "localhost", "", studio=True, scheme="https")
    routes = browser_routes(shared.openapi())
    assert all(routes[name] == pair for name, pair in browser_routes(schema).items())
    return {
        "ui/routes.json": routes,
        "spec/openapi.json": schema,
        "spec/studio/openapi.json": shared.openapi(),
    }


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
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
            )
        print(name)


if __name__ == "__main__":
    main()
