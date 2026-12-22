"""Opt-in, billable end-to-end acceptance through the production DeepSeek adapter."""

import argparse
from pathlib import Path
from time import monotonic

from wb.common import canonical, require
from wb.creation import CreationFlow
from wb.export import GlbExporter
from wb.library import Library
from wb.model import SERVICE, ModelClient
from wb.parametric.plan import EXAMPLES, normalize, quantities
from wb.project import Project
from wb.scene import project

EXPECTED = {
    "hall": dict(
        kind="hall", desks=4, seats=24, lamps=12, pendants=6, finish="burgundy"
    ),
    "town": dict(
        kind="town",
        size=[424, 240, 48],
        houses=260,
        bridges=4,
        boats=20,
        finish="slate",
    ),
}


def exercise(root, kind, model):
    prompt = EXAMPLES[kind]
    wanted = normalize(EXPECTED[kind])
    folder = root / ("Aster" if kind == "hall" else "Porto")
    folder.mkdir()
    p = Project(folder / "WIR", create=True)
    start = monotonic()

    def confirm(plan):
        print(kind, plan, flush=True)
        require(
            all(plan[k] == v for k, v in wanted.items() if k not in ("name", "finish"))
            and plan["finish"] in ("auto", wanted["finish"]),
            "模型计划不符合测试意图",
        )
        return True

    flow = CreationFlow(p, Library(p), model, None, confirm)
    try:
        cid = flow.execute(prompt)
        require(p.doc["revision"] == 0 and p.candidate.id == cid, "候选越权")
        data = p.candidate.value.data
        cfg = data["settings"]
        require(cfg["parametric"]["finish"] == wanted["finish"], "风格失配")
        for k, n in quantities(wanted).items():
            require(sum(o["kind"] == k for o in data["objects"]) == n, "数量不符 " + k)
        require(
            {r["role"] for r in flow.run.calls} == set("ABCDEF")
            and all(r.get("http") == 200 for r in flow.run.calls),
            "角色或服务回执不完整",
        )
        collision = p.candidate.evidence["collision"]
        p.accept(cid, p.base)
        p = Project(folder / "WIR")
        snap = project(p.value, p.doc)
        out = folder / (folder.name + ".glb")
        report = GlbExporter().write(p, out)
        report.update(
            path=out.name,
            title=data["objects"][0]["name"],
            sizeM=cfg["sizeM"],
            counts=cfg["counts"],
            version=cfg["generator"],
            nodes=len(report["nodes"]),
            assets=len(snap["meshes"]),
            seconds=round(monotonic() - start, 2),
            model=model.model,
            requests=len(flow.run.calls),
            tokens=sum(
                (r.get("usage") or {}).get("total_tokens", 0) for r in flow.run.calls
            ),
            triangles=sum(
                len(p.value.assets[o["assetRef"]].mesh["indices"]) // 3
                for o in data["objects"]
                if o["assetRef"]
            ),
            collision=collision,
        )
        (folder / "report.json").write_bytes(canonical(report))
        print(report, flush=True)
    finally:
        (folder / "run.json").write_bytes(
            canonical(dict(flow.run.report(), input=prompt))
        )
        print(
            [(r["role"], r.get("http"), r.get("response")) for r in flow.run.calls],
            flush=True,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--ref", default=SERVICE)
    parser.add_argument("--only", choices=EXAMPLES)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    model = ModelClient(ref=args.ref)
    (args.out / "probe.json").write_bytes(canonical(model.probe()))
    for kind in [args.only] if args.only else EXAMPLES:
        exercise(args.out, kind, model)


if __name__ == "__main__":
    main()
