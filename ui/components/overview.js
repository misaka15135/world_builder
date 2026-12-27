import { section, pairs, detail } from "../dom";
import { mapDetails } from "../game-plan";
function triangleCount(s) {
  const counts = new Map(
    s.snap.meshes.map((m) => [m.meshId, m.indices.length / 3]),
  );
  return s.snap.objects.reduce((n, o) => n + counts.get(o.meshId), 0);
}
export function overview(p, s) {
  p.innerHTML += section(
    pairs({
      正式版本: s.base.revision,
      "场景 (m)": s.settings?.sizeM.join(" × ") || "空项目",
      对象: s.objects.length,
      独立网格: s.snap?.meshes.length || 0,
      坐标系: "右手 · Z 向上",
    }),
  );
  if (s.settings)
    p.innerHTML += section(
      "<b>场景布局</b>" +
        pairs({
          ...(s.settings.aisleM[0]
            ? {
                "通道 (m)": s.settings.aisleM
                  .map((x) => +x.toFixed(3))
                  .join(" × "),
              }
            : {}),
          ...(s.settings.parametric
            ? {
                生成器: s.settings.generator,
                三角面: s.snap ? triangleCount(s).toLocaleString() : "—",
              }
            : {}),
          边界: s.settings.shell,
        }),
    );
  const city = s.settings?.parametric;
  const map = s.snap?.gameMap || s.settings?.gameMap;
  if (map?.version === "GameMap-1")
    p.innerHTML += section(
      "<b>游戏地图</b>" + pairs(mapDetails(map, city?.plan)),
    );
  if (city?.handbook?.version === "Architecture-Guide-1") {
    const book = city.handbook;
    const guides = Object.values(book.guides);
    const bodies = guides
      .map(({ level, subject, guide }) => {
        const sources = guide.citations
          .map((id) => book.sources[id])
          .filter(Boolean);
        return detail(
          level + " · " + subject,
          pairs({
            建造要求: guide.rules.join("；"),
            避免: guide.avoid.join("、"),
            依据: sources.length
              ? sources
                  .map(
                    (c) =>
                      c.title +
                      (c.origin === "builtin"
                        ? "（内置建筑参考）"
                        : c.paragraph != null
                          ? " 第" + c.paragraph + "段"
                          : "") +
                      (c.url ? " · " + c.url : ""),
                  )
                  .join("、")
              : "设计推断，未引用资料",
          }),
        );
      })
      .join("");
    p.innerHTML += section(
      "<b>建造技能 · 生成时</b>" +
        pairs({
          分层规则: guides.length + " 组",
          ...(city.envelopes
            ? {
                独立翼楼方案:
                  city.envelopes.reduce((n, v) => n + v.length, 0) + " 个",
              }
            : {
                建筑原型:
                  guides.filter((g) => g.level === "建筑").length + " 类",
              }),
          分区规划: book.precise ? "各区独立规划" : "统一规划",
        }) +
        bodies,
    );
  }
  if (city?.version === "OpenLand-1") {
    const m = city.measurements;
    p.innerHTML += section(
      "<b>自然景观 · 生成时</b>" +
        pairs({
          地表高差: m.reliefM + " m",
          树木: (m.trees || 0) + " 株",
          岩石: (m.rocks || 0) + " 块",
          水面: (m.waterCells || 0) + " 片",
          地表区域: m.regions.map((r) => r.name).join("、"),
        }),
    );
  }
  if (city?.openEvidence?.length) {
    p.innerHTML += section(
      "<b>非建筑用地 · 生成时</b>" +
        city.openEvidence
          .map((r) =>
            pairs({
              区域: r.name,
              占地: r.areaM2 + " m²",
              地块: r.plots + " 块",
              ...(r.channelLengthM
                ? { 干支沟总长: r.channelLengthM + " m" }
                : {}),
              ...(r.pathSpanM ? { 园路纵深: r.pathSpanM + " m" } : {}),
              ...(r.trees ? { 树木: r.trees + " 株" } : {}),
            }),
          )
          .join(""),
    );
  }
  if (city?.version === "Urban-1" && city.visual) {
    const selectedRound = city.visual.rounds[city.visual.selected - 1];
    const measure = selectedRound.measurements;
    const quality = selectedRound.quality;
    p.innerHTML += section(
      "<b>城市规划 · 生成时</b>" +
        pairs({
          街坊: city.graph.blocks + " 个 · " + city.graph.junctions + " 个路口",
          建筑: measure.buildings + " 栋",
          ...(measure.densityTarget != null
            ? {
                投影覆盖与目标:
                  (measure.coverage * 100).toFixed(1) +
                  "% / " +
                  (measure.densityTarget * 100).toFixed(1) +
                  "%",
              }
            : {}),
          ...(measure.minVisibility != null
            ? {
                地标最低可见率: (measure.minVisibility * 100).toFixed(1) + "%",
              }
            : {}),
          ...(measure.bankGreen != null
            ? { 岸线绿地占比: (measure.bankGreen * 100).toFixed(1) + "%" }
            : {}),
          ...(city.settlement
            ? {
                街巷: city.settlement.roads.length + " 条",
                跨河桥: city.settlement.bridges.length + " 座",
                郊野:
                  city.settlement.countryside.trees +
                  " 棵树 · " +
                  city.settlement.countryside.fields +
                  " 块田",
                ...(city.settlement.enclosure
                  ? {
                      环墙半径: city.settlement.radiusM.toFixed(1) + " m",
                      防御塔: city.settlement.enclosure.towers + " 座",
                      门洞:
                        city.settlement.enclosure.landGates +
                        " 座陆门 · " +
                        city.settlement.enclosure.waterGates +
                        " 座水门",
                    }
                  : {}),
              }
            : {}),
          ...(city.relief
            ? {
                跨河线路: city.graph.riverCrossings + " 条",
                分层跨越:
                  city.graph.gradeSeparated +
                  " 处 · " +
                  city.graph.ramps +
                  " 条匝道",
                ...(city.relief.metrics
                  ? {
                      路网层数: city.graph.levels + " 层",
                      地形高差: city.relief.metrics.reliefM.toFixed(1) + " m",
                      坡地建筑:
                        city.relief.metrics.slopingLots +
                        " / " +
                        city.relief.metrics.terraces +
                        " 栋",
                      地基标高:
                        city.relief.metrics.baseRangeM
                          .map((v) => v.toFixed(1))
                          .join(" – ") + " m",
                      最大道路坡度:
                        (city.relief.metrics.maxRoadGrade * 100).toFixed(1) +
                        "%",
                      ...(city.graph.ramps
                        ? {
                            最大匝道坡度:
                              (city.relief.metrics.maxRampGrade * 100).toFixed(
                                1,
                              ) + "%",
                          }
                        : {}),
                    }
                  : { 坡地: city.relief.hills.length + " 片" }),
              }
            : {}),
          ...(quality?.mode === "vision"
            ? {
                空间合理性: quality.spatial + " / 100",
                画面美感: quality.beauty + " / 100",
              }
            : {}),
          ...(measure.densityTarget == null
            ? { 投影覆盖率: (measure.coverage * 100).toFixed(1) + "%" }
            : {}),
          渲染复查:
            city.visual.rounds.length +
            " 轮 · 采用第 " +
            city.visual.selected +
            " 轮",
        }) +
        detail(
          "分区与复查记录",
          pairs(
            Object.fromEntries([
              ...(quality?.mode === "vision"
                ? [
                    ["画面观察", quality.observations.join(" ")],
                    ["优先问题", quality.priority],
                    ["优化意见", quality.revision],
                  ]
                : quality
                  ? [["复查模式", "仅测量 · " + quality.reason]]
                  : []),
              ...(measure.sightlines || []).map((s, i) => [
                "地标 " + (i + 1),
                s.views
                  .map(
                    (v) =>
                      (v.view === "perspective" ? "东南" : "西南") +
                      "可见 " +
                      (100 * v.visible).toFixed(1) +
                      "%",
                  )
                  .join(" · "),
              ]),
              ...(measure.bankGreen != null
                ? [
                    [
                      "滨水用地",
                      "退距 " +
                        city.relief.parkM +
                        " m · " +
                        city.relief.metrics.parkM2.toFixed(0) +
                        " m² 绿地。占比按双岸绿带中线计算，包含桥头缺口。",
                    ],
                  ]
                : []),
              ...city.districts.map((d, i) => [
                "分区 " + (i + 1),
                d.name + " · " + d.heightM.join("–") + " m",
              ]),
              ...city.visual.rounds.map((r) => [
                "第 " + r.step + " 轮",
                (100 * r.measurements.coverage).toFixed(1) +
                  "% · " +
                  (r.quality?.mode === "vision"
                    ? `空间 ${r.quality.spatial} · 美感 ${r.quality.beauty} · `
                    : "") +
                  (r.measurements.minVisibility != null
                    ? "地标可见 " +
                      (100 * r.measurements.minVisibility).toFixed(1) +
                      "% · "
                    : "") +
                  (r.adjust.facadeTargets
                    ? "重设分区 " +
                      r.adjust.facadeTargets
                        .map((i) => city.districts[i].name)
                        .join("、") +
                      " · "
                    : "") +
                  (r.adjust.diagnosis || "初始方案") +
                  (r.comparison
                    ? "。对照评价　" +
                      r.comparison.evidence +
                      "　" +
                      (r.comparison.preferred
                        ? "偏好第 " + r.comparison.preferred + " 轮"
                        : "两案接近")
                    : "") +
                  (r.quality?.orders
                    ?.map((o) => "　" + o.agent + " · " + o.change)
                    .join("") || ""),
              ]),
            ]),
          ),
        ),
    );
  }
  p.innerHTML += section(
    s.settings?.parametric?.version === "Compose-1"
      ? "<b>任务分工</b>" +
          pairs(
            Object.fromEntries(
              s.settings.parametric.groups.map((g, i) => [
                i + 1 + " · " + g.name,
                g.ids
                  .map(
                    (k) =>
                      s.settings.parametric.plan.items.find((it) => it.id === k)
                        ?.name,
                  )
                  .join("、"),
              ]),
            ),
          )
      : "<small>单击画面或左侧列表中的对象，查看构造参数、位置和材质。</small>",
  );
}
