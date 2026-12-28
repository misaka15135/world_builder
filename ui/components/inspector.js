import {
  $,
  esc,
  section,
  pairs,
  bind,
  pretty,
  names,
  detail,
  refreshIcons,
} from "../dom";
import { displayMaterials, editable } from "../scene-index";
import { canWrite } from "../studio-access";
import {
  dimensions,
  instanceMetrics,
  instanceScale,
  landmarkMetrics,
  placedKits,
  roomMetrics,
} from "../instance-metrics";
import { overview } from "./overview";
import {
  interiorPanel,
  prepareInterior,
  previewInterior,
  markFloor,
} from "./interior";
import { interiorOffer, measuredSeats, roomSeats } from "../interior";

function finishList(s, o) {
  const ids = s.snap
    ? displayMaterials(s.snap, o.owner || o.id, o.component)
    : o.materialSlots || [];
  if (!ids.length) return "";
  const palette = new Map(
    (s.snap?.materials || []).map((m) => [m.materialId, m]),
  );
  const channel = (x) =>
    Math.round(
      255 * (x <= 0.0031308 ? 12.92 * x : 1.055 * Math.pow(x, 1 / 2.4) - 0.055),
    );
  const swatches = ids
    .map((id) => {
      const m = palette.get(id);
      const rgb =
        m?.baseColor?.slice(0, 3).map(channel).join(",") || "150,150,150";
      const label = s.finishLabels?.[id] || names[id] || id;
      const texture = m?.baseColorTextureId ? " · 贴图" : "";
      return `<div title="${esc(id)}"><span class="swatch" style="background:rgb(${rgb})"></span>${esc(label + texture)}</div>`;
    })
    .join("");
  const block = '<div class="finishList">' + swatches + "</div>";
  return section(
    ids.length > 8
      ? detail("当前材质 · " + ids.length + " 种", block)
      : "<b>当前材质</b>" + block,
  );
}

function roomButtons(level, items, structure) {
  return items
    .map((r) => {
      const label = level + "F · " + r.name;
      const seats = roomSeats(structure, r);
      return (
        '<button data-room="' +
        esc(r.id) +
        '" data-level="' +
        esc(level) +
        '" data-room-name="' +
        esc(label) +
        '">' +
        esc(label) +
        (seats !== undefined ? " · " + seats + " 席" : "") +
        "</button>"
      );
    })
    .join("");
}

function component(
  p,
  s,
  o,
  id,
  { byId, branches, pickNode, adapter, setMode, preview },
) {
  const parent = byId.get(o.parentId);
  const root = byId.get(o.owner);
  const floor = /^level(\d+)(?:\/|$)/.exec(o.component)?.[1];
  const structure = root.geometry.architecture;
  const seats = o.room
    ? roomSeats(structure, o.room)
    : floor && o.component === "level" + floor
      ? measuredSeats(structure?.evidence?.interiorLevels?.[o.component])
      : undefined;
  const allow =
    canWrite(s) && editable(o) && (!s.candidate || s.view === "candidate");
  p.innerHTML = section(
    "<small>" +
      esc(root.name) +
      "</small><h2>" +
      esc(o.name) +
      '</h2><small class="partPath">' +
      esc(o.component) +
      "</small>",
  );
  p.innerHTML += section(
    '<div class="levels partNav"><button id="upPart">上一级</button><button id="wholePart">完整对象</button><button id="focusPart">聚焦</button></div>' +
      pairs({
        所属: parent?.name,
        ...(o.landRegion
          ? {
              修改能力:
                o.component === "water"
                  ? "主水面色调"
                  : "分区用途、种植与田间设施，边界固定",
            }
          : {}),
        ...(o.readOnly
          ? { 修改能力: "只读部件，可返回完整对象" }
          : o.appearanceOnly
            ? { 修改能力: "独立材质" }
            : {}),
        选择范围: o.leaf
          ? "单个部件"
          : (branches.get(id)?.length || 0) + " 个直接子项",
        ...(seats !== undefined
          ? { [o.room ? "本区座位" : "本层座位"]: seats + " 席" }
          : {}),
        ...(o.room
          ? roomMetrics(
              o.room,
              instanceScale(
                s.snap?.objects.find((v) => v.objectId === o.owner),
              ) || [1, 1, 1],
            )
          : {}),
      }),
  );
  if (floor && root.geometry.architecture?.plan.rooms.length) {
    p.innerHTML += interiorPanel(
      s,
      root,
      instanceMetrics(s.snap, root.id),
      false,
      floor,
      preview,
    );
    const rooms = root.geometry.architecture.subdivision?.["level" + floor];
    if (
      (allow || !canWrite(s)) &&
      rooms?.length &&
      o.component === "level" + floor
    )
      p.innerHTML += section(
        "<b>本层房间</b>" +
          '<div class="levels roomList">' +
          roomButtons(floor, rooms, structure) +
          "</div>",
      );
  } else if (
    canWrite(s) &&
    interiorOffer(root)?.available &&
    !root.geometry.architecture?.plan.rooms.length &&
    (!s.candidate || s.view === "candidate")
  )
    p.innerHTML += section(
      '<button id="interiorDraft">为整栋建筑填写室内要求</button>',
    );
  p.innerHTML += finishList(s, o);
  if (o.windows?.length)
    p.innerHTML += section(
      '<b>关联外窗</b><div class="levels">' +
        o.windows
          .map(
            (k, i) =>
              '<button data-window="' +
              esc(k) +
              '">窗户 ' +
              (i + 1) +
              "</button>",
          )
          .join("") +
        "</div>",
    );
  if (allow)
    p.innerHTML += section(
      '<button id="edit">文字修改</button><p>可修改' +
        (o.leaf ? "当前部件" : "当前节点及下属部件") +
        (o.appearanceOnly
          ? "的材质，其他实例不变。</p>"
          : "。提交后可在候选中检查关联变化。</p>"),
    );
  bind("upPart", () => pickNode(o.parentId));
  bind("wholePart", () => {
    pickNode(o.owner);
    adapter?.port.focus(o.owner);
  });
  bind("focusPart", () => adapter?.port.focus(id));
  if (allow)
    bind("edit", () => {
      setMode("edit");
      $("text").focus();
    });
  for (const b of p.querySelectorAll("[data-window]"))
    b.onclick = () => pickNode(o.owner + "::" + b.dataset.window);
}
function object(p, s, o, { setMode, preview }) {
  const a = o.params;
  const metrics = instanceMetrics(s.snap, o.id);
  const allow =
    canWrite(s) && editable(o) && (!s.candidate || s.view === "candidate");
  const inside = interiorPanel(s, o, metrics, allow, "", preview);
  if (inside) p.innerHTML += inside;
  const vals = {
    ...(metrics
      ? {
          ...(!inside ? { "实测外廓 (m)": dimensions(metrics.sizeM) } : {}),
          ...(o.transform.scale.some((v) => Math.abs(v - 1) > 1e-6)
            ? { 局部缩放: dimensions(o.transform.scale) }
            : {}),
        }
      : {}),
    ...(a.ring_radius_m
      ? {
          中心线半径: a.ring_radius_m.toFixed(2) + " m",
          灯环外径: (2 * (a.ring_radius_m + a.tube_radius_m)).toFixed(2) + " m",
          管半径: a.tube_radius_m + " m",
          下垂: a.drop_m + " m",
          装饰肋: a.rib_count + " 根",
        }
      : {}),
  };
  if (!inside || Object.keys(vals).length)
    p.innerHTML += section(
      "<b>构件参数</b>" +
        pairs(vals) +
        (metrics
          ? "<small>沿构件自身方向量取宽 × 深 × 高，已计入父组缩放。</small>"
          : "<small>当前预览缺少网格，无法量取外廓。</small>"),
    );
  p.innerHTML += section(
    "<b>局部位置 · m</b>" +
      pairs(
        Object.fromEntries(
          o.transform.translationM.map((x, i) => ["XYZ"[i], x.toFixed(3)]),
        ),
      ),
  );
  p.innerHTML += finishList(s, o);
  const refs = s.objects.filter((x) => x.assetRef === o.assetRef).length;
  p.innerHTML += section(
    pairs({
      资产: o.assetRef.slice(0, 12),
      场景引用: refs + " 次",
      ...(o.mount ? { 挂点: o.mount.anchor } : {}),
      ...(o.recipe ? { 技能: o.recipe.skillRef } : {}),
    }) + detail("构造记录", pretty(o.recipe || o.geometry)),
  );
  const spec = s.settings?.parametric;
  const structure = o.geometry.architecture;
  const program = structure?.landmark || spec?.landmarkPrograms?.[o.id];
  const landmark =
    program?.version === "Landmark-1"
      ? landmarkMetrics(program, structure)
      : null;
  if (landmark) {
    p.innerHTML += section(
      "<b>地标建筑</b>" +
        pairs(landmark.info) +
        (structure?.landmarkMassing
          ? "<small>各层外廓已扣除退台与上层中庭洞口。分区面积不含公共通道。</small>"
          : "<small>总楼面按各层外廓估算，分区面积不含公共通道。</small>"),
    );
  }
  if (structure) {
    const { plan, evidence } = structure;
    p.innerHTML += section(
      "<b>Blender 建筑</b>" +
        pairs({
          楼层:
            plan.levels + " 层 · " + (plan.rooms.length ? "含内部" : "仅外观"),
          分室: evidence.counts.rooms || 0,
          立面标志:
            {
              book: "书卷",
              gear: "齿轮",
              cross: "医疗",
              crown: "王冠",
              shield: "盾徽",
              scales: "秤",
            }[structure.strategy?.facade] || "常规",
          窗洞:
            structure.retained?.infill?.windowCheck?.windows ??
            structure.retained?.infill?.windowsM?.length ??
            evidence.counts.window ??
            (structure.infill ? "无记录" : 0),
          梯段: evidence.counts.flights || 0,
          遮挡探测: evidence.probes + " 条 · " + evidence.blocked + " 阻挡",
          实体检查: evidence.cells + " 件 · " + evidence.overlaps + " 穿插",
        }),
    );
  }
  if (
    !structure &&
    spec?.version === "Compose-1" &&
    o.kind.startsWith("item_")
  ) {
    const id = o.kind.slice(5);
    const ops = o.geometry.program || spec.programs?.[id];
    if (Array.isArray(ops)) {
      const item = spec.plan.items.find((it) => it.id === id);
      p.innerHTML += section(
        "<b>组合建模</b>" +
          pairs({
            设计: item?.detail,
            工具: [...new Set(ops.map((op) => op[0]))].join(" · "),
            指令: ops.length + " 条",
          }) +
          detail("查看初始配方", pretty(ops)),
      );
    }
  }
  if (structure?.interiorStudy) {
    const { decision, sources, venue } = structure.interiorStudy;
    const positions = {
      any: "",
      entrance: "入口旁",
      east: "东墙",
      west: "西墙",
      north: "北墙",
      south: "南墙",
    };
    const requests = (structure.evidence?.furnitureChecks || []).map((r) =>
      esc(
        (r.passed ? "已核对" : "需复查") +
          " · " +
          r.quote +
          " · " +
          r.level +
          "F " +
          r.room +
          (positions[r.anchor] || "") +
          " · 符合 " +
          r.matched.length +
          "/" +
          r.count +
          " 组 · 全栋同类 " +
          r.total +
          " 组" +
          (r.excess ? " · 超出 " + r.excess + " 组" : ""),
      ),
    );
    const checks = structure.evidence?.relationChecks || [];
    for (const r of structure.evidence?.capacityChecks || []) {
      requests.push(
        esc(
          (r.passed ? "容量已核对" : "容量不足") +
            " · " +
            r.quote +
            " · " +
            r.level +
            "F " +
            r.room +
            " · " +
            r.actual +
            "/" +
            r.amount +
            (r.unit === "people" ? " 人" : " 组"),
        ),
      );
    }
    for (const r of checks) {
      if (r.quote)
        requests.push(
          esc(
            (r.passed ? "已核对" : "需复查") +
              " · " +
              r.quote +
              (r.gapM != null ? " · 实物净距 " + r.gapM + " m" : " · 缺少实物"),
          ),
        );
    }
    for (const item of structure.interiorStudy.unsupported || []) {
      if (checks.some((r) => r.quote === item && r.passed)) continue;
      requests.push(esc("未能核对 · " + item));
    }
    const floorNotes = Object.entries(
      structure.evidence?.interiorLevels || {},
    ).flatMap(([level, record]) =>
      (record.spaces || []).map((room) => {
        const missing = Object.values(room.missing || {}).reduce(
          (a, b) => a + b,
          0,
        );
        const count = Object.values(room.placed || {}).reduce(
          (a, b) => a + b,
          0,
        );
        const seats = measuredSeats(room);
        return esc(
          level.slice(5) +
            "F · " +
            room.room +
            " · " +
            room.areaM2 +
            " m² · " +
            (seats !== undefined ? seats + " 席 · " : "") +
            count +
            " 组 · " +
            placedKits(room.placed || {}) +
            (missing ? " · 未放入 " + missing + " 组" : ""),
        );
      }),
    );
    p.innerHTML += section(
      "<b>室内空间分配</b>" +
        pairs({
          ...(venue ? { 建筑用途参考: venue.use, 动线参考: venue.flow } : {}),
          生成时的设计依据: decision,
          参考: sources.map((r) => r.title).join("、") || "自行推断",
        }) +
        detail("查看房间面积与成套家具", floorNotes.join("<br>")) +
        (requests.length
          ? detail("原始陈设要求与实测位置", requests.join("<br>"))
          : "") +
        (sources.length
          ? detail(
              "案例来源与空间做法",
              sources
                .map((r) =>
                  pairs({ 案例: r.title, 做法: r.principle, 来源: r.url }),
                )
                .join(""),
            )
          : ""),
    );
  }
  if ((allow || !canWrite(s)) && structure?.subdivision) {
    const rooms = Object.entries(structure.subdivision)
      .map(([level, items]) => roomButtons(level.slice(5), items, structure))
      .join("");
    if (rooms)
      p.innerHTML += section(
        "<b>" +
          (allow ? "选择房间修改" : "查看房间") +
          '</b><div class="levels roomList">' +
          rooms +
          "</div>",
      );
  }
  if (allow) {
    p.innerHTML += section(
      '<button id="edit"><i data-lucide="pen-line"></i>文字修改</button>',
    );
    bind("edit", () => {
      setMode("edit");
      $("text").focus();
    });
    refreshIcons();
  }
}
function group(p, s, o, { sceneGroups, setMode }) {
  p.innerHTML = section(
    "<h2>" +
      esc(o.name) +
      "</h2>" +
      pairs({
        成员: sceneGroups.get(o.id).length + " 个实例",
        修改能力: o.id.startsWith("group_district")
          ? "按类别调整外墙和普通楼高，有翼楼配方时可改屋顶和立面"
          : "整组变换或按类别修改静态实例主材质",
        局部位置: "保持不变",
      }),
  );
  if (canWrite(s) && (!s.candidate || s.view === "candidate")) {
    p.innerHTML += section('<button id="edit">文字修改</button>');
    bind("edit", () => {
      setMode("edit");
      $("text").focus();
    });
  }
}
export function inspect(id, o, s, actions) {
  const { pickNode, byId, setMode, fill } = actions;
  const root = o?.component ? byId.get(o.owner) : o;
  const allow =
    canWrite(s) && editable(root) && (!s.candidate || s.view === "candidate");
  const p = $("props");
  const choose = (floor, returning = false) => {
    const key = root.id + "::level" + floor;
    if (returning && !o.component && byId.has(key)) {
      actions.adapter?.port.floor(root.id, null, "level" + floor);
      markFloor(floor);
      return;
    }
    if (byId.has(key)) return pickNode(key);
    if (o.component) pickNode(root.id);
    actions.adapter?.port.floor(root.id, floor, null, {
      structure: root.geometry.architecture,
    });
    markFloor(floor);
  };
  p.onclick = (event) => {
    if (event.target.closest("#interiorDraft") && allow) {
      if (o.component) pickNode(root.id);
      prepareInterior(root, setMode, fill);
      return;
    }
    const room = event.target.closest("[data-room]");
    if (room) {
      const key = root.id + "::" + room.dataset.room;
      if (byId.has(key)) pickNode(key);
      if (!allow) return;
      setMode("edit");
      if (!byId.has(key) && !$("text").value)
        $("text").value =
          "只把" + room.dataset.roomName + "（" + room.dataset.room + "）改为";
      $("text").focus();
      if (!byId.has(key))
        actions.adapter?.port.floor(root.id, room.dataset.level);
      return;
    }
    const floor = event.target.closest("[data-floor]")?.dataset.floor;
    if (floor) choose(floor);
  };
  p.innerHTML = section(
    `<h2>${esc(o?.name || s.objects[0]?.name || s.name)}</h2><small>${esc(o?.id || "场景概览")}</small>`,
  );

  if (o?.component) component(p, s, o, id, actions);
  else if (o?.assetRef) object(p, s, o, actions);
  else if (o?.editableGroup) group(p, s, o, actions);
  else overview(p, s);
  previewInterior(root, s.snap, allow, choose, (owner, level) =>
    actions.adapter?.port.game?.enterInterior(owner, level),
  );
  const active = /^level(\d+)(?:\/|$)/.exec(o?.component)?.[1];
  if (active && $("interiorFloor")) $("interiorFloor").value = active;
}
