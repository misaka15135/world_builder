"""DeepSeek acceptance for open-ended Compose-1 planning. Uses billed requests."""

import argparse
from pathlib import Path
from time import monotonic

from wb.common import canonical, require
from wb.composition.plan import EXAMPLES, VERSION
from wb.creation import CreationFlow
from wb.export import GlbExporter
from wb.library import Library
from wb.model import SERVICE, ModelClient
from wb.project import Project
from wb.scene import project


def trial(root, key, model):
    text = EXAMPLES[key]
    folder = root / key
    p = Project(folder / "WIR", True)
    start = monotonic()

    def confirm(plan):
        require(plan.get("kind") == "compose", "未选择通用组合方案")
        print(key, plan["description"], flush=True)
        return True

    flow = CreationFlow(p, Library(p), model, None, confirm)
    try:
        cid = flow.execute(text)
        c = p.candidate
        require(c.id == cid and not p.doc["revision"], "候选越权")
        cfg = c.value.data["settings"]
        require(
            cfg["generator"] == VERSION
            and all(r.get("http") == 200 for r in flow.run.calls)
            and {r["role"] for r in flow.run.calls} == set("ABCDEF"),
            "模型回执缺失",
        )
        require(c.evidence["collision"] == "pass", "空间冲突")
        p.accept(cid, p.base)
        p = Project(folder / "WIR")
        snap = project(p.value, p.doc)
        out = folder / (key + ".glb")
        report = GlbExporter().write(p, out)
        report.update(
            path=out.name,
            version=VERSION,
            model=model.model,
            title=p.doc["scene"]["objects"][0]["name"],
            sizeM=cfg["sizeM"],
            counts=cfg["counts"],
            nodes=len(report["nodes"]),
            assets=len(snap["meshes"]),
            camera=snap["camera"],
            triangles=sum(
                len(p.value.assets[o["assetRef"]].mesh["indices"]) // 3
                for o in p.value.data["objects"]
                if o["assetRef"]
            ),
            requests=len(flow.run.calls),
            tokens=sum(
                (r.get("usage") or {}).get("total_tokens", 0) for r in flow.run.calls
            ),
            seconds=round(monotonic() - start, 2),
            collision=c.evidence["collision"],
            tools=sorted(
                {op[0] for ops in cfg["parametric"]["programs"].values() for op in ops}
            ),
        )
        (folder / "report.json").write_bytes(canonical(report))
        print(report, flush=True)
    finally:
        (folder / "run.json").write_bytes(
            canonical(dict(flow.run.report(), input=text))
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--ref", default=SERVICE)
    scenes = ("inside", "outside")
    parser.add_argument("--only", choices=scenes)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    model = ModelClient(ref=args.ref)
    (args.out / "probe.json").write_bytes(canonical(model.probe()))
    failures = []
    for key in [args.only] if args.only else scenes:
        try:
            trial(args.out, key, model)
        except Exception as exc:
            print(key, type(exc).__name__, str(exc)[:400], flush=True)
            failures.append(key)
    require(not failures, "未通过 " + str(failures))


if __name__ == "__main__":
    main()
