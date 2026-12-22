"""C2.11 end-to-end trial, not a mock. Use an unused output path."""

import argparse
from pathlib import Path

from wb.common import canonical, require
from wb.creation import CreationFlow
from wb.export import GlbExporter
from wb.geometry import BlenderBuilder, detect
from wb.library import Library
from wb.model import ModelClient
from wb.progressive import BuildStream
from wb.project import Project

PROMPTS = {
    "dense": "生成一座高密度山地城市街区，560×430米，场高125米，白天。东西向河道宽22米，蜿蜒穿过南北两坡。两岸连续绿带和林荫步道不能被住宅占用，沿坡商街与梯田住宅交错，覆盖率目标38%左右。北部一座18×21×86米的铜色尖顶地标塔，突出塔身和山脊，石材裙楼和玻璃塔楼高低错落。布置南北跨河高架和上层沿河快速路，构成三层复杂立交，匝道衔接两岸和上下层，保留平桥。",
    "stack": "规划一座沿山脊生长的未来山城，640×480米，最高130米，黄昏夜景。西北和东北连续起伏山地，南北向河道蜿蜒穿过谷底，宽26米。建筑沿坡分层，滨水留出公园和林荫路。街道顺着山势弯曲，设置地面道路、东西跨河高架、上层纵向快速路组成的三层复杂立交，匝道连接两岸及上下层。东部有一座宽22深20高88米的蓝色地标塔，住宅区温暖，商业区青紫灯光克制，避免拥挤和重复。",
    "slope": "设计 460×360 米、最高78米的白天沿山小镇，西北和东北是连续起伏的青山，向南逐渐降低。两侧住宅沿等高线错落排列，红瓦暖白墙与小片树林相间，南北向河道弯曲穿过山谷，宽18米，有多座跨河平桥和沿坡道路，不要高架。北部一座宽12深14高36米的浅色钟楼作为地标，避免高楼挡住山脊。",
    "valley": "设计一座 540×400 米、最高 108 米的未来滨河城市夜景。南北向河流蜿蜒穿过城市中心，河宽约30米，西北和东北有绿色山坡。沿河修多条曲线道路和不规则街区，东西向跨河高架桥从城市中部穿越，设有立交匝道连接两岸地面路网，另有平桥。东部有一座宽22深18高92米的青蓝色地标塔，滨水商业和住宅分区，夜间灯带克制，突出水岸天际线。",
    "ridge": "建造 430×360 米的山谷小镇，最高60米，白天，红色瓦顶的浅色建筑、钟楼、行道树，东西向河道弯曲穿过镇子，河宽18米，西北与东南山坡形成绿色背景。沿山势布置弯曲街道、不规则街坊，多条跨河平桥连接南北两侧，不要高架。",
    "oldtown": "生成一座南欧海滨风格的山城脚下的平地小镇，白天，260×190米。温暖陶瓦与米白色石灰墙为主，有窄巷、沿街店铺和行道树，建筑以二到四层为主。北面市政钟塔宽14深12高32米，镇中心有一座长16宽5高5米的市集廊架，路网按街区自行规划。",
    "school": "设计一所约120×90米的实验中学，暖白石材和青铜色屋顶，北面一栋三层教学楼，长48米宽14米高16米，坡顶和古典壁柱，真实门窗、楼梯和内部，二层设阅览室和教师办公室。西侧一栋两层实验楼只做外观，校园里有一座四面钟楼、六棵树、四盏路灯和两张长椅，校园中心留出宽阔广场。",
    "cyber": "生成一块赛博朋克市中心街区，场地约420×240米。北侧一栋36×36×120米的地标塔楼，只设计外观，蓝色墙体和发光灯带。两侧各两座办公楼，高64米。中央设置一座长18米宽4米高4米的步行廊架，带成排立柱、横梁和护栏。另有四组霓虹招牌和八盏铜灯。保留一条贯通场地的东西向道路。",
    "room": "创建一间华丽的古典书房，12米宽，10米深，4米高。北侧两座胡桃木书柜，房间中央一张带绿色灯罩阅读灯的写字台，一张酒红色软包扶手椅，东侧一座落地地球仪，黄铜小饰件，天花垂下两盏八棱铜灯。每件物品都要精致。",
}


def exercise(root, key):
    root.mkdir(parents=True, exist_ok=False)
    p = Project(root / "WIR", True)
    model = ModelClient(vision=key in ("valley", "ridge", "stack", "slope", "dense"))
    model.probe()
    flow = CreationFlow(
        p, Library(p), model, BlenderBuilder(detect()), lambda plan: True
    )
    run = flow.run
    run.frame = BuildStream(run, p.doc)

    def capture(step, frames):
        for key, frame in frames.items():
            (root / f"round-{step}-{key}.png").write_bytes(frame)
        q = run.events[-1].get("quality", {})
        print(
            "review",
            step,
            run.events[-1].get("loss"),
            q.get("spatial"),
            q.get("beauty"),
            run.events[-1].get("terrainMetrics", {}),
            flush=True,
        )

    run.capture = capture
    run.comparison = lambda step, frames: [
        (root / f"compare-{step}-{key}.png").write_bytes(v) for key, v in frames.items()
    ]
    try:
        cid = flow.execute(PROMPTS[key])
        require(
            not run.warnings
            and not [e for e in run.events if e["event"] == "preview_error"],
            "预览或降级问题",
        )
        if key in ("valley", "ridge", "stack", "slope", "dense"):
            reviews = [e for e in run.events if e["event"] == "visual_review"]
            require(
                len(reviews) >= 2
                and all(e["quality"]["mode"] == "vision" for e in reviews),
                "没有完成多轮直接看图",
            )
        require(len(run.frame.frames) >= 2, "缺少进度帧")
        print(
            "candidate",
            key,
            len(run.calls),
            run.repairs,
            len(run.frame.frames),
            flush=True,
        )
        p.accept(cid, p.base)
        result = GlbExporter().write(Project(root / "WIR"), root / "scene.glb")
        print("verified", result["verified"], flush=True)
    finally:
        (root / "report.json").write_bytes(
            canonical(
                dict(
                    run.report(),
                    intent=PROMPTS[key],
                    frames=[
                        dict(step=f["step"], name=f["label"], objects=len(f["objects"]))
                        for f in run.frame.frames
                    ],
                )
            )
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key", choices=PROMPTS)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    exercise(args.destination, args.key)
