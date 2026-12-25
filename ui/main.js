import {
  createIcons,
  Activity,
  Boxes,
  Box,
  BookOpen,
  ChevronDown,
  ChevronRight,
  Download,
  FolderOpen,
  Focus,
  Layers,
  Search,
  SlidersHorizontal,
  Settings2,
  ArrowUp,
  Monitor,
  RotateCcw,
  LampCeiling,
  Armchair,
  LibraryBig,
  Table2,
  Layers2,
  Folder,
  PenLine,
} from "lucide";
import { PreviewAdapter, PreviewPort } from "./preview";
const icons = {
  Activity,
  Boxes,
  Box,
  BookOpen,
  ChevronDown,
  ChevronRight,
  Download,
  FolderOpen,
  Focus,
  Layers,
  Search,
  SlidersHorizontal,
  Settings2,
  ArrowUp,
  Monitor,
  RotateCcw,
  LampCeiling,
  Armchair,
  LibraryBig,
  Table2,
  Layers2,
  Folder,
  PenLine,
};
const $ = (id) => document.getElementById(id);
const refreshIcons = () => createIcons({ icons });
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";");
const section = (html) => `<div class="block">${html}</div>`;
const pretty = (o) => `<pre>${esc(JSON.stringify(o, null, 2))}</pre>`;
const pairs = (o) =>
  "<dl>" +
  Object.entries(o)
    .map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`)
    .join("") +
  "</dl>";
const buttons = (o) =>
  '<div class="row">' +
  Object.entries(o)
    .map(([k, v]) => `<button id="${k}">${v}</button>`)
    .join("") +
  "</div>";
const detail = (label, body) =>
  `<details><summary>${esc(label)}</summary>${body}</details>`;
const names = {
  oak: "橡木",
  brass: "黄铜",
  linen: "亚麻白",
  teal: "孔雀绿",
  bronze: "青铜",
  walnut: "胡桃木",
  stone: "石灰",
  sage: "鼠尾草绿",
  clay: "赤陶",
  ink: "墨黑",
  white: "白色",
  blue: "蓝色",
};
function groupSummary(p) {
  const labels = {
    main: "主材质或墙面", roof: "屋面材质", shape: "屋顶形状",
    trim: "饰线", window: "窗户", heightFactor: "高度倍数",
    detail: "立面构造", bays: "开间数",
  };
  const terms = {
    ...names, cream: "奶油色", brick: "砖色", slate: "板岩",
    hip: "四坡顶", gable: "双坡顶", flat: "露台", dome: "穹顶",
    spire: "尖顶", windcatcher: "通风塔", timber: "木构",
    arcade: "拱廊", bands: "横带", plain: "简洁",
  };
  const types = { item_tower: "普通楼房", item_landmark: "地标" };
  const member = (id) => byId.get(id)?.name || id;
  return (
    pairs({ 选中对象: p.groupName, 修改范围: p.scope, 实际变化: p.affected + " 个实例" }) +
    p.after.map((row) => {
      const fields = Object.entries(row.patch).map(([key, value]) => [
        labels[key] || key, terms[value] || value,
      ]);
      return section(
        "<b>" + esc(types[row.kind] || row.kind) + " · " +
        esc(row.changed) + " / " + esc(row.count) + " 个变化，" +
        esc(row.rebuilt) + " 个重建</b>" + pairs(Object.fromEntries(fields)),
      );
    }).join("") +
    detail("查看受影响成员", pretty(p.members.map((id) => member(id) + " · " + id)))
  );
}
let state,
  adapter,
  selected,
  preview = true,
  assetViewer,
  timer,
  mode = "generate",
  pending = false,
  epoch = 0,
  folded = new Set();
const byId = new Map(),
  branches = new Map(),
  sceneGroups = new Map(),
  seenParts = new Set();
const current = () => byId.get(selected);
const editable = (o) =>
  !!(
    o?.component ||
    o?.editableGroup ||
    (o?.assetRef && !["floor", "wall"].includes(o.kind))
  );
function indexScene(s) {
  byId.clear();
  branches.clear();
  sceneGroups.clear();
  const register = (o) => {
    byId.set(o.id, o);
    if (!branches.has(o.parentId)) branches.set(o.parentId, []);
    branches.get(o.parentId).push(o);
  };
  const trees = new Map(
    s.snap?.meshes
      .filter((m) => m.components)
      .map((m) => [m.meshId, m.components]) || [],
  );
  const meshMap = new Map(
    s.snap?.objects.map((o) => [o.objectId, o.meshId]) || [],
  );
  for (const o of s.objects) register(o);
  for (const o of s.objects) {
    if (!o.assetRef) continue;
    let parent = o.parentId;
    while (parent) {
      if (!sceneGroups.has(parent)) sceneGroups.set(parent, []);
      sceneGroups.get(parent).push(o.id);
      parent = byId.get(parent)?.parentId;
    }
    const model = trees.get(meshMap.get(o.id));
    if (!model) continue;
    const prefix = o.id + "::";
    const first = !seenParts.has(o.id);
    if (first) {
      seenParts.add(o.id);
      folded.add(o.id);
    }
    for (const part of model.nodes) {
      const key = prefix + part.id;
      const room = o.geometry.architecture?.subdivision?.[
        part.id.split("/")[0]
      ]?.find((r) => r.id === part.id);
      const node = {
        id: key,
        parentId: part.parentId ? prefix + part.parentId : o.id,
        component: part.id,
        owner: o.id,
        landRegion: part.kind === "landRegion",
        appearanceOnly: !o.geometry?.architecture && part.kind !== "landRegion",
        name: part.name,
        kind: part.kind,
        room,
        windows: part.windows,
        leaf: !!model.spans[part.id],
        params: {},
      };
      if (first && !node.leaf) folded.add(key);
      register(node);
    }
  }
  for (const [key, ids] of sceneGroups) {
    const group = byId.get(key);
    if (group)
      group.editableGroup =
        group.id.startsWith("group_") &&
        ids.every((i) => byId.get(i)?.kind.startsWith("item_"));
  }
}
function reveal(id) {
  let node = byId.get(id);
  while (node?.parentId) {
    folded.delete(node.parentId);
    node = byId.get(node.parentId);
  }
  tree();
}
const value = (id) => $(id).value.trim();
async function api(command, params = {}) {
  const result = await window.pywebview.api.dispatch(command, params);
  if (result.error) throw Error(result.error);
  return result.data;
}
function notice(text) {
  clearTimeout(timer);
  const el = $("modal").open ? $("feedback") : $("notice");
  el.hidden = false;
  el.textContent = text;
  timer = setTimeout(() => (el.hidden = true), 6500);
}
function bind(id, fn) {
  $(id).onclick = async (e) => {
    const b = e.currentTarget;
    b.disabled = true;
    try {
      await fn(e);
    } catch (err) {
      notice(err.message);
    } finally {
      if (document.contains(b)) b.disabled = false;
    }
  };
}
function planFields(draft, changed) {
  const labels = {
    name: "名称",
    style: "风格",
    size: "宽、深、高 (m)",
    count: "数量",
    zone: "方位",
    region: "区域",
    finish: "饰面",
    night: "夜景",
    civic: "聚落特征",
    preindustrial: "传统步行街巷",
    roundWall: "圆形城墙",
    dense: "密集住宅",
    river: "贯穿河道",
    coverage: "覆盖率",
    refine: "精细复查（逐类设计并多轮调整，会增加耗时和模型请求）",
    use: "建筑结构",
    nearby: "周边配套",
    lotM: "面宽 (m)",
    landmarks: "地标",
    items: "构件",
    furniture: "家具",
    aisle: "通道 (m)",
    lampCount: "灯数",
    detail: "设计要求",
    fixedSite: "固定尺寸",
    carpet: "地毯",
    desks: "桌数",
    seats: "座位",
  };
  const directions = {
    free: "自由",
    north: "北侧",
    south: "南侧",
    east: "东侧",
    west: "西侧",
    center: "中央",
    flanks: "两侧",
  };
  const root = $("planFields");
  function draw() {
    root.replaceChildren();
    function add(parent, tag, text) {
      const el = document.createElement(tag);
      el.textContent = text;
      parent.append(el);
      return el;
    }
    function fields(parent, obj) {
      for (const [key, value] of Object.entries(obj)) {
        if (["kind", "problem", "lampAsset"].includes(key) || value == null)
          continue;
        if (typeof value === "object") {
          const group = add(parent, "fieldset", "");
          add(group, "legend", labels[key] || key);
          if (
            Array.isArray(value) &&
            ["items", "landmarks", "furniture"].includes(key)
          ) {
            value.forEach((row, i) => {
              const box = add(group, "fieldset", "");
              add(box, "legend", String(i + 1));
              fields(box, row);
              for (const action of ["复制新增", "删除"]) {
                const btn = add(box, "button", action);
                btn.type = "button";
                btn.onclick = () => {
                  if (action === "删除") value.splice(i, 1);
                  else value.splice(i + 1, 0, structuredClone(row));
                  sync();
                  draw();
                };
              }
            });
            if (!value.length)
              add(group, "p", "请在下方说明要新增的内容，由 A 补全字段。");
          } else fields(group, value);
          continue;
        }
        const line = add(parent, "label", (labels[key] || key) + " ");
        line.style.display = "block";
        const zone =
          ["region", "zone"].includes(key) && Object.hasOwn(directions, value);
        const input = add(line, zone ? "select" : "input", "");
        if (zone)
          for (const [id, title] of Object.entries(directions))
            add(input, "option", title).value = id;
        if (typeof value === "boolean") {
          input.type = "checkbox";
          input.checked = value;
        } else {
          if (typeof value === "number") {
            input.type = "number";
            input.step = "any";
          }
          input.value = value;
        }
        input.oninput = () => {
          obj[key] =
            typeof value === "boolean"
              ? input.checked
              : typeof value === "number"
                ? input.valueAsNumber
                : input.value;
          sync();
        };
      }
    }
    fields(root, draft);
  }
  function sync() {
    $("draftPlan").value = JSON.stringify(draft, null, 2);
    changed();
  }
  draw();
}

function modal(title, content, locked = false) {
  assetViewer?.dispose();
  assetViewer = null;
  $("modal").querySelector("h2").textContent = title;
  $("content").innerHTML =
    content + '<p id="feedback" role="alert" hidden></p>';
  $("close").hidden = locked;
  $("modal").oncancel = (e) => {
    if (locked) e.preventDefault();
  };
  if (!$("modal").open) $("modal").showModal();
}
function close() {
  $("modal").close();
}
$("modal").onclose = () => {
  if (!$("modal").open) {
    assetViewer?.dispose();
    assetViewer = null;
  }
};
bind("close", close);
function tree() {
  const q = value("find").toLowerCase();
  const output = [];
  function visit(parent, depth) {
    for (const o of branches.get(parent) || []) {
      const has = branches.has(o.id);
      const icon = has
        ? folded.has(o.id)
          ? "chevron-right"
          : "chevron-down"
        : {
            hanging_lamp: "lamp-ceiling",
            chair: "armchair",
            desk: "table-2",
            shelf: "library-big",
            floor: "layers-2",
            ceiling: "layers-2",
          }[o.kind] || "box";
      if (q && output.length >= 250) return;
      if (!q || (o.name + o.id).toLowerCase().includes(q)) {
        const num = o.id.match(/_(\d+)$/)?.[1] || "";
        output.push(
          `<button data-id="${esc(o.id)}" title="${esc(o.name + " · " + o.id)}" ${has ? `aria-expanded="${!folded.has(o.id)}"` : ""} style="padding-left:${7 + (q ? 0 : Math.min(depth, 9) * 11)}px" class="${selected === o.id ? "active" : ""}"><i data-lucide="${icon}"></i><span>${esc(o.name)}</span><small>${num}</small></button>`,
        );
      }
      if (!q && !folded.has(o.id) && o.windows?.length) {
        o.windows.forEach((path, i) => {
          const key = o.owner + "::" + path;
          if (byId.has(key))
            output.push(
              `<button data-link="${esc(key)}" title="定位到外立面 · ${esc(path)}" style="padding-left:${7 + Math.min(depth + 1, 9) * 11}px"><i data-lucide="link"></i><span>外窗 ${i + 1}</span><small>关联</small></button>`,
            );
        });
      }
      if (q || !folded.has(o.id)) visit(o.id, depth + 1);
    }
  }
  visit(null, 0);
  $("tree").innerHTML =
    output.join("") || '<div class="block">没有匹配的对象</div>';
  refreshIcons();
}
$("find").oninput = tree;
$("tree").onclick = (e) => {
  const button = e.target.closest("button");
  if (button?.dataset.link) return pickNode(button.dataset.link);
  const id = button?.dataset.id;
  if (!id) return;
  if (branches.has(id) && e.target.closest("svg")) {
    if (folded.has(id)) folded.delete(id);
    else folded.add(id);
    tree();
    return;
  }
  if (branches.has(id)) {
    folded.delete(id);
    tree();
  }
  select(id);
};
$("tree").ondblclick = () => adapter?.port.focus(selected);
function pickNode(id) {
  if (id) {
    $("find").value = "";
    reveal(id);
  }
  select(id);
}
function select(id) {
  if (selected !== id && mode === "edit") $("text").value = "";
  selected = id;
  adapter?.highlight(id);
  const o = current(),
    s = state;
  for (const b of $("tree").querySelectorAll("button"))
    b.classList.toggle("active", b.dataset.id === id);
  $("tree").querySelector(".active")?.scrollIntoView({ block: "nearest" });
  const p = $("props");
  p.onclick = (event) => {
    const room = event.target.closest("[data-room]");
    if (room) {
      const key = id + "::" + room.dataset.room;
      if (byId.has(key)) pickNode(key);
      setMode("edit");
      $("text").value = byId.has(key)
        ? ""
        : "只把" + room.textContent + "（" + room.dataset.room + "）改为";
      $("text").focus();
      if (!byId.has(key)) adapter?.port.floor(id, room.dataset.level);
      return;
    }
    const floor = event.target.closest("[data-floor]")?.dataset.floor;
    if (floor) {
      adapter?.port.floor(id, floor);
      p.querySelectorAll("[data-floor]").forEach((b) =>
        b.classList.toggle("primary", b.dataset.floor === floor),
      );
    }
  };
  p.innerHTML = section(
    `<h2>${esc(o?.name || s.objects[0]?.name || s.name)}</h2><small>${esc(o?.id || "场景概览")}</small>`,
  );
  if (o?.component) {
    const parent = byId.get(o.parentId);
    const root = byId.get(o.owner);
    const allow = !s.candidate || s.view === "candidate";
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
      '<div class="levels"><button id="upPart">上一级</button><button id="wholePart">完整对象</button><button id="focusPart">聚焦</button></div>' +
        pairs({
          所属: parent?.name,
          ...(o.landRegion ? { 修改能力: o.component === "water" ? "主水面色调" : "分区用途、种植与田间设施，边界固定" } : {}),
          ...(o.appearanceOnly ? { 修改能力: "独立材质" } : {}),
          选择范围: o.leaf
            ? "单个部件"
            : (branches.get(id)?.length || 0) + " 个直接子项",
          ...(o.room
            ? {
                平面尺寸:
                  (o.room.boundsM[2] - o.room.boundsM[0]).toFixed(2) +
                  " × " +
                  (o.room.boundsM[3] - o.room.boundsM[1]).toFixed(2) +
                  " m",
                材质: o.room.color,
                陈设: {
                  archive: "书架",
                  bed: "床",
                  desk: "书桌椅",
                  altar: "展台",
                  empty: "空房",
                  fireplace: "壁炉",
                }[o.room.fixture],
              }
            : {}),
        }),
    );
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
            : "，关联变更由责任 E 审核。</p>"),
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
  } else if (o?.assetRef) {
    const a = o.params,
      vals = a.size
        ? { "尺寸 (m)": a.size.join(" × ") }
        : a.ring_radius_m
          ? {
              中心线半径: a.ring_radius_m.toFixed(2) + " m",
              灯环外径:
                (2 * (a.ring_radius_m + a.tube_radius_m)).toFixed(2) + " m",
              管半径: a.tube_radius_m + " m",
              下垂: a.drop_m + " m",
              装饰肋: a.rib_count + " 根",
            }
          : {};
    p.innerHTML += section("<b>构件参数</b>" + pairs(vals));
    p.innerHTML += section(
      "<b>局部位置 · m</b>" +
        pairs(
          Object.fromEntries(
            o.transform.translationM.map((x, i) => ["XYZ"[i], x.toFixed(3)]),
          ),
        ),
    );
    const colors = o.materialSlots
      .map((id) => {
        const rgb = s.snap?.materials.find(
          (m) => m.materialId === id,
        )?.baseColor;
        const color = rgb
          ? rgb
              .slice(0, 3)
              .map((x) => Math.round(255 * Math.pow(x, 1 / 2.2)))
              .join(",")
          : "150,150,150";
        return `<div style="margin:6px 0"><span class="swatch" style="background:rgb(${color})"></span>${esc(names[id] || id)}</div>`;
      })
      .join("");
    p.innerHTML += section("<b>材质</b>" + colors);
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
    if (structure) {
      const { plan, evidence } = structure;
      const uses = {
        library: "图书室",
        banquet: "宴会厅",
        council: "议事厅",
        bedroom: "卧室",
        hall: "大厅",
        empty: "空房",
      };
      p.innerHTML += section(
        "<b>Blender 建筑</b>" +
          pairs({
            楼层:
              plan.levels +
              " 层 · " +
              (plan.rooms.length ? "含内部" : "仅外观"),
            分室: evidence.counts.rooms || 0,
            立面:
              {
                book: "书卷",
                gear: "齿轮",
                cross: "医疗",
                crown: "王冠",
                shield: "盾徽",
                scales: "秤",
              }[structure.strategy?.facade] || "常规",
            窗洞: evidence.counts.window || 0,
            梯段: evidence.counts.flights || 0,
            遮挡探测: evidence.probes + " 条 · " + evidence.blocked + " 阻挡",
            实体检查: evidence.cells + " 件 · " + evidence.overlaps + " 穿插",
          }) +
          (plan.rooms.length
            ? '<div class="levels"><button data-floor="all">完整建筑</button>' +
              plan.rooms
                .map(
                  (r, i) =>
                    '<button data-floor="' +
                    (i + 1) +
                    '">' +
                    (i + 1) +
                    "F · " +
                    esc(uses[r] || r) +
                    "</button>",
                )
                .join("") +
              "</div><small>分层查看只影响预览</small>"
            : "<small>可用文字为这栋建筑生成内部</small>"),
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
      const { decision, sources } = structure.interiorStudy;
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
              " · " + r.quote + " · " + r.level + "F " + r.room +
              " · " + r.actual + "/" + r.amount +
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
                (r.gapM != null
                  ? " · 实物净距 " + r.gapM + " m"
                  : " · 缺少实物"),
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
          const missing = Object.values(room.missing).reduce(
            (a, b) => a + b,
            0,
          );
          const count = Object.values(room.placed).reduce((a, b) => a + b, 0);
          return esc(
            level.slice(5) +
              "F · " +
              room.room +
              " · " +
              room.areaM2 +
              " m² · " +
              count +
              " 组" +
              (missing ? " · 未放入 " + missing + " 组" : ""),
          );
        }),
      );
      p.innerHTML += section(
        "<b>室内空间分配</b>" +
          pairs({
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
    if (editable(o) && (!s.candidate || s.view === "candidate")) {
      if (structure?.subdivision) {
        const rooms = Object.entries(structure.subdivision)
          .map(([level, items]) =>
            items
              .map(
                (r) =>
                  '<button data-room="' +
                  esc(r.id) +
                  '" data-level="' +
                  esc(level.slice(5)) +
                  '">' +
                  esc(level.slice(5) + "F · " + r.name) +
                  "</button>",
              )
              .join(""),
          )
          .join("");
        if (rooms)
          p.innerHTML += section(
            '<b>选择房间修改</b><div class="levels">' + rooms + "</div>",
          );
      }
      p.innerHTML += section(
        '<button id="edit"><i data-lucide="pen-line"></i>文字修改</button>',
      );
      bind("edit", () => {
        setMode("edit");
        $("text").focus();
      });
      refreshIcons();
    }
  } else if (o?.editableGroup) {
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
    if (!s.candidate || s.view === "candidate") {
      p.innerHTML += section('<button id="edit">文字修改</button>');
      bind("edit", () => {
        setMode("edit");
        $("text").focus();
      });
    }
  } else {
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
            街坊:
              city.graph.blocks + " 个 · " + city.graph.junctions + " 个路口",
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
                  地标最低可见率:
                    (measure.minVisibility * 100).toFixed(1) + "%",
                }
              : {}),
            ...(measure.bankGreen != null
              ? { 岸线绿地占比: (measure.bankGreen * 100).toFixed(1) + "%" }
              : {}),
            ...(city.settlement
              ? {
                  街巷: city.settlement.roads.length + " 条",
                  跨河桥: city.settlement.bridges.length + " 座",
                  郊野: city.settlement.countryside.trees + " 棵树 · " +
                    city.settlement.countryside.fields + " 块田",
                  ...(city.settlement.enclosure
                    ? {
                        环墙半径: city.settlement.radiusM.toFixed(1) + " m",
                        防御塔: city.settlement.enclosure.towers + " 座",
                        门洞: city.settlement.enclosure.landGates + " 座陆门 · " +
                          city.settlement.enclosure.waterGates + " 座水门",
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
                                (
                                  city.relief.metrics.maxRampGrade * 100
                                ).toFixed(1) + "%",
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
                        s.settings.parametric.plan.items.find(
                          (it) => it.id === k,
                        )?.name,
                    )
                    .join("、"),
                ]),
              ),
            )
        : "<small>单击画面或左侧列表中的对象，查看构造参数、位置和材质。</small>",
    );
  }
  $("compose").hidden =
    pending || (!!s.candidate && (s.view !== "candidate" || !editable(o)));
  $("mode").options[0].disabled = !!s.candidate;
  $("mode").options[1].disabled = !editable(o);
  setMode(editable(o) ? "edit" : "generate");
}
function triangleCount(s) {
  const counts = new Map(
    s.snap.meshes.map((m) => [m.meshId, m.indices.length / 3]),
  );
  return s.snap.objects.reduce((n, o) => n + counts.get(o.meshId), 0);
}
for (const k of [
  "hall",
  "town",
  "inside",
  "outside",
  "fortress",
  "landscape",
  "urban",
])
  bind(k, () => {
    $("text").value = state.examples[k];
    $("text").focus();
  });
function setMode(m) {
  $("urban").hidden =
    $("landscape").hidden =
    $("fortress").hidden =
    $("inside").hidden =
    $("outside").hidden =
    $("hall").hidden =
    $("town").hidden =
      m !== "generate";
  $("example").textContent = m === "generate" ? "研究室" : "填入示例";
  if (mode !== m) $("text").value = "";
  mode = m;
  $("mode").value = m;
  $("scope").title = selected || "";
  $("scope").textContent =
    m === "edit"
      ? (state.candidate ? "候选 · " : "") +
        current().name +
        (current().component ? "" : " · " + selected)
      : state.base.revision
        ? "替换当前场景"
        : "新场景";
  $("text").placeholder =
    m === "edit"
      ? current()?.component
        ? current().appearanceOnly
          ? "描述所选部件的新材质…"
          : current().landRegion
            ? current().component === "water"
              ? "描述主水面的新色调…"
              : "描述本区的树种、密度、种植行数或田间步道…"
            : current().room
              ? "描述房间布局、陈设和精细程度…"
              : "描述所选构件的材质、尺寸或位置…"
        : current()?.editableGroup
          ? "描述要修改的成员类别和外观，或整组平移、旋转…"
          : current()?.geometry?.architecture
            ? "描述内部楼层、楼梯位置或立面调整…"
            : state.settings?.generator
              ? ["road", "bridge", "river", "hillside", "ceiling"].includes(
                  current().kind,
                )
                ? "描述主材质或其他材质的调整…"
                : "描述材质、位移、旋转、缩放或重新设计构件…"
              : "描述想修改的尺寸、材质或位置…"
      : "描述任意室内外场景的用途、尺寸、布局和细节…";
}
$("mode").onchange = () => setMode(value("mode"));
bind("example", () => {
  $("text").value =
    mode === "generate"
      ? state.example
      : current().room?.fixture === "archive"
        ? "把书架排列得更整齐，增加各自的细节"
        : current().component
          ? "将选中部分改为胡桃木，保留其他部分"
          : current().editableGroup
            ? current().id.startsWith("group_district")
              ? "将这个街区普通楼房的外墙改为米白色，保留地标和其他街区"
              : "把这组建筑向东平移 1 米"
            : current().geometry?.architecture
              ? current().geometry.architecture.plan.rooms.length
                ? current().geometry.architecture.plan.rooms[2] === "council"
                  ? state.examples.adjust
                  : "只把第一层改为图书室，其他楼层、外观与其他建筑不变"
                : current().geometry.architecture.plan.levels === 4
                  ? state.examples.interior
                  : "只给选中的建筑生成内部，按现有层数添加楼板、楼梯和陈设，其他建筑和外观不变"
              : current().params.ring_radius_m
                ? "把中心线半径改为 " +
                  (current().params.ring_radius_m === 0.4 ? ".30" : ".40") +
                  " 米，其他不变"
                : "把主材质改为胡桃木";
});
function diagnostic(message) {
  $("empty").hidden = false;
  $("empty").textContent = message;
}
async function render(candidate = true) {
  const revision = ++epoch;
  const s = await api("state", { candidate });
  if (revision !== epoch) return;
  const changed = s.base.projectId !== state?.base.projectId;
  if (changed) {
    selected = null;
    folded.clear();
    seenParts.clear();
    $("find").value = "";
    $("text").value = "";
  }
  state = s;
  indexScene(s);
  $("name").textContent = s.name;
  $("name").title = s.path;
  $("total").textContent = byId.size;
  $("total").title =
    `${s.objects.length} 个对象，${byId.size - s.objects.length} 个构件`;
  $("version").textContent = "正式版本 " + s.base.revision;
  $("export").disabled = !s.base.revision;
  $("formal").textContent = "正式 · " + s.base.revision;
  $("candidate").disabled = !s.candidate;
  for (const k of ["formal", "candidate"])
    $(k).classList.toggle("active", s.view === k);
  const status = (b) => `<i class="dot ${b ? "on" : ""}"></i>`;
  $("connection").innerHTML =
    status(s.ready && s.cfg.send) +
    "DeepSeek " +
    (s.ready && s.cfg.send ? "已连接" : "待配置");
  $("build").innerHTML =
    status(s.blenderReady) +
    "Blender " +
    (s.blenderReady ? "已验证" : "待检测");
  $("decision").hidden = !s.candidate || pending;
  $("undoEdit").hidden = !s.candidate?.canUndo;
  $("compose").hidden = !!s.candidate || pending;
  if (s.candidate)
    $("changes").textContent =
      (s.candidate.lastTarget || "整场") +
      " · " +
      s.candidate.changes.length +
      " 项累计变化" +
      (s.candidate.evidence.warnings?.length ? " · 含待确认项" : "") +
      (!editable(current()) && s.view === "candidate"
        ? " · 选中对象继续修改"
        : "");
  $("empty").hidden = true;
  if (!current())
    selected = byId.has(selected?.split("::")[0])
      ? selected.split("::")[0]
      : s.candidate?.target || null;
  tree();
  select(selected);
  $("street").hidden = !(
    s.snap &&
    preview &&
    s.settings?.parametric?.version === "Urban-1"
  );
  if (!s.snap || !preview) {
    adapter?.dispose();
    adapter = null;
    diagnostic(
      !preview
        ? "预览已关闭，可继续使用对象树"
        : s.diagnostic || "输入场景描述，创建第一个候选",
    );
    return;
  }
  try {
    if (!adapter)
      adapter = new PreviewAdapter(
        new PreviewPort($("viewport")),
        pickNode,
        diagnostic,
      );
    adapter.port.onFly = (on) => {
      $("fly").setAttribute("aria-pressed", String(on));
      $("navHelp").textContent = on
        ? "右键环视　WASD 移动　空格上升 Ctrl 下降　Shift 加速　Esc 退出"
        : "左键旋转　右键平移　滚轮缩放";
    };
    adapter.port.groups = sceneGroups;
    await adapter.load(s.snap);
    if (revision === epoch) adapter.highlight(selected);
  } catch (e) {
    diagnostic(e.message);
  }
}
bind("fly", () => adapter?.port.fly(!adapter.port.flying));
bind("undoEdit", async () => {
  await api("undoEdit", { id: state.candidate.id });
  await render();
  notice("已恢复上一个候选");
});
bind("street", () => adapter?.port.street(state.settings?.parametric));
bind("reset", () => adapter?.port.reset());
bind("focus", () => adapter?.port.focus(selected));
bind("power", async () => {
  preview = !(preview && adapter?.active);
  adapter?.dispose();
  adapter = null;
  await render(state.view === "candidate");
});
bind("formal", () => render(false));
bind("candidate", () => render());
bind("evidence", () =>
  modal(
    "候选差异与检查",
    (state.candidate.evidence.warnings || [])
      .map((w) => "<p>" + esc(w) + "</p>")
      .join("") +
      (state.candidate.evidence.suggestions || [])
        .map((s) => "<p>可选建议 · " + esc(s) + "</p>")
        .join("") +
      pretty(state.candidate),
  ),
);
for (const k of ["accept", "reject"])
  bind(k, async () => {
    await api(k, { id: state.candidate.id, base: state.base });
    await render();
    notice(
      k === "accept" ? "已保存正式版本 " + state.base.revision : "已放弃候选",
    );
  });
function projects() {
  modal(
    "项目",
    `<small>${esc(state?.path)}</small>${buttons({ open: "打开 WIR" })}<h4>离线示例</h4>${buttons({ ridgeCityDemo: "山脊夜都", denseDemo: "双岸山城", stackDemo: "立交山城", slopeDemo: "沿山小镇", valleyDemo: "河谷夜城", ridgeDemo: "山镇", cityDemo: "霓虹街区", villageDemo: "南欧小镇", partsDemo: "构件编辑", landscapeDemo: "丘陵大学城", shellDemo: "城堡群外观", castleDemo: "城堡群内部", insideDemo: "机械展馆", outsideDemo: "科研基地", demo: "研究室", hallDemo: "双层阅览厅", townDemo: "滨水运河城" })}<h4>新建项目</h4><div class="row"><input id="newName" placeholder="项目名称"><button id="new" class="primary">选择父目录并创建</button></div>`,
  );
  for (const k of [
    "new",
    "open",
    "demo",
    "hallDemo",
    "townDemo",
    "insideDemo",
    "outsideDemo",
    "ridgeCityDemo",
    "denseDemo",
    "stackDemo",
    "slopeDemo",
    "valleyDemo",
    "ridgeDemo",
    "cityDemo",
    "villageDemo",
    "castleDemo",
    "partsDemo",
    "landscapeDemo",
    "shellDemo",
  ])
    bind(k, async () => {
      const warning = await api(k, { name: value("newName") });
      if (warning === null) return;
      close();
      await render();
      if (warning) notice(warning);
    });
}
bind("projects", projects);
function config() {
  const cfg = state.cfg;
  modal(
    "本机配置",
    `<h4>DeepSeek 官方连接</h4><small>api.deepseek.com　检测会发送两次合成请求，按实际用量计费。</small>
  <div class="row"><input id="model" value="${esc(cfg.model)}"><input type="password" autocomplete="off" id="key" placeholder="留空沿用 Windows 凭据"></div>
  <label><input type="checkbox" id="send" ${cfg.send ? "checked" : ""}>创作时发送任务文字、场景摘要、工具结果与授权摘录</label>
  <label><input type="checkbox" id="vision" ${cfg.vision ? "checked" : ""}>允许质量代理向 DeepSeek 发送城镇渲染图和对比图（按量计费）</label><small>每轮 3 张，地形城镇最多 4 轮，后续每轮另发 3 张同视角对比图。失败重试可能增加费用。保存后对后续城镇生成生效。关闭时只做本地像素测量与文字复查。不会截取桌面。</small>
  ${buttons({ testModel: "保存并检测连接", revoke: "关闭创作外发" })}
  <h4>Blender 后台建模</h4><div class="row"><input id="exe" value="${esc(cfg.blender)}" placeholder="blender.exe 完整路径"><button id="cube">检测 1 m 标尺</button></div>
  <h4>项目检索</h4><label><input type="checkbox" id="web" ${state.web ? "checked" : ""}>本地依据不足时，允许从公开百科索引检索并引用段落</label>
  <small>单次最多读取三页。合成 DNS 环境下会向 Google 公共 DNS 查询百科域名。</small><div id="testResult"></div>`,
  );
  bind("testModel", async () => {
    const args = {
      key: value("key"),
      model: value("model"),
      send: $("send").checked,
      vision: $("vision").checked,
    };
    $("key").value = "";
    try {
      $("testResult").innerHTML = pretty(await api("testModel", args));
    } finally {
      await render();
    }
  });
  bind("cube", async () => {
    try {
      $("testResult").innerHTML = pretty(
        await api("testBlender", { path: value("exe") }),
      );
    } finally {
      await render();
    }
  });
  bind("revoke", async () => {
    await api("revoke");
    $("send").checked = false;
    $("vision").checked = false;
    await render();
  });
  $("web").onchange = async () => {
    try {
      await api("web", { value: $("web").checked });
      await render();
    } catch (e) {
      $("web").checked = state.web;
      notice(e.message);
    }
  };
}
bind("config", config);
bind("connection", config);
function finishJob() {
  pending = false;
  $("busy").hidden = true;
  $("liveStatus").hidden = true;
  $("formal").disabled = $("find").disabled = false;
  $("candidate").disabled = !state.candidate;
  $("decision").hidden = !state.candidate;
  $("compose").hidden =
    !!state.candidate && (state.view !== "candidate" || !editable(current()));
}
async function start(args) {
  if (!state.ready || !state.cfg.send) {
    config();
    notice("请允许创作外发并完成官方连接检测");
    return;
  }
  await api("start", args);
  close();
  pending = true;
  $("decision").hidden = true;
  $("busy").hidden = false;
  $("compose").hidden = true;
  let showing = null,
    cursor = 0,
    streamActive = preview;
  const partial = { meshes: [], objects: [], materials: new Map(), steps: [] };
  async function drawProgress(frames) {
    if (!frames?.length || !preview || !streamActive) return;
    const latest = frames.at(-1);
    for (const f of frames) {
      if (f.step <= cursor) continue;
      partial.steps.push({ label: f.label, n: f.objects.length });
      partial.meshes.push(...f.meshes);
      partial.objects.push(...f.objects);
      for (const m of f.materials) partial.materials.set(m.materialId, m);
      cursor = f.step;
    }
    try {
      if (!adapter)
        adapter = new PreviewAdapter(
          new PreviewPort($("viewport")),
          pickNode,
          diagnostic,
        );
      $("empty").hidden = true;
      const snap = {
        ...latest,
        meshes: partial.meshes,
        objects: partial.objects,
        materials: [...partial.materials.values()],
      };
      await adapter.load(snap);
      $("formal").disabled =
        $("candidate").disabled =
        $("find").disabled =
          true;
      $("formal").classList.remove("active");
      $("total").textContent = partial.objects.length;
      $("total").title = "已交付的预览实例";
      $("tree").innerHTML =
        '<div class="buildList"><small>已构建</small>' +
        partial.steps
          .map(
            ({ label, n }) =>
              "<div><span>" + esc(label) + "</span><b>" + n + "</b></div>",
          )
          .join("") +
        "</div>";
      $("props").innerHTML = section(
        "<h2>构建预览</h2>" +
          pairs({
            已交付: partial.objects.length + " 件",
            独立网格: partial.meshes.length,
            阶段: partial.steps.length,
          }) +
          "<p>可旋转、缩放或开启自由视角。场景仍在构建，生成候选后可选择和修改物件。</p>",
      );
      $("liveStatus").hidden = false;
      $("liveStatus").textContent =
        "构建预览 · " + latest.label + " · " + partial.objects.length + " 件";
    } catch (e) {
      notice("阶段预览已暂停，任务继续构建。" + e.message);
      streamActive = false;
    }
  }
  try {
    while (true) {
      const r = await api("status", {
        cursor,
        stream: streamActive && preview,
      });
      if (!r.running) {
        finishJob();
        if (showing) close();
        await render();
        if (r.error) {
          if (r.report?.cancelled || args.study) notice(r.error);
          else {
            modal(
              "构建未完成",
              pairs({
                阶段: r.report?.outcome?.stage || "提交前检查",
                问题: r.error,
              }) +
                (args.target
                  ? "<p>原场景与已有候选已保留。可以修改要求或重试。</p>"
                  : "<p>原场景已保留。重新运行时，若有匹配的本机进度，可选择恢复提案或重新规划。</p>") +
                buttons({
                  reviseJob: "返回修改要求",
                  againJob: "重新运行",
                  fixConfig: "检查配置",
                }),
            );
            bind("reviseJob", () => {
              close();
              $("text").value = args.text;
              $("text").focus();
            });
            bind("againJob", () => {
              close();
              return start(args);
            });
            bind("fixConfig", () => {
              close();
              config();
            });
          }
        } else if (r.report?.outcome?.state === "unchanged") {
          $("text").value = args.text;
          $("text").focus();
          notice("已保留修改前的场景和原指令，未生成新候选。");
        } else if (args.study) {
          await knowledge();
          notice("试样已验证");
        } else {
          $("text").value = "";
          notice(
            r.warnings?.length
              ? "候选包含待确认事项，请查看差异与检查"
              : "检查已通过，请对比候选",
          );
        }
        if (r.logError) notice(r.logError);
        return;
      }
      $("stageText").textContent =
        r.stage +
        "　已调用 " +
        r.count +
        " 次" +
        (r.repairs ? " · 修正 " + r.repairs + " 次" : "");
      await drawProgress(r.frames);
      if (r.plan && showing !== r.plan.choiceId) {
        showing = r.plan.choiceId;
        const p = r.plan;
        if (p.kind === "recovery") {
          modal(
            p.title,
            "<p>" +
              esc(p.reason) +
              "</p>" +
              (p.sizeM ? pairs({ "分配空间 (m)": p.sizeM.join(" × ") }) : "") +
                (p.options.resume ? "" : "<p>已完成的工作会保留在当前任务中。请选择后续处理方式。</p>") +
                '<div class="repairOptions">' +
              Object.entries(p.options)
                .map(
                  ([id, v]) =>
                    '<button data-fix="' +
                    esc(id) +
                    '">' +
                    esc(v) +
                    "</button>",
                )
                .join("") +
              '</div><button id="cancelPlan">停止本次构建</button>',
            true,
          );
          for (const b of document.querySelectorAll("[data-fix]"))
            b.onclick = async () => {
              await api("confirm", {
                id: r.id,
                choiceId: p.choiceId,
                choice: b.dataset.fix,
              });
              close();
            };
          bind("cancelPlan", async () => {
            await api("stop");
            close();
          });
          continue;
        }
        const summary = p.reviews
          ? pairs({
              选中构件: p.component,
              影响范围: p.affected + " 个构造单元",
              关联审核: p.reviews.length - 1 + " 项",
            }) +
            p.reviews
              .map((r) =>
                section(
                  "<b>" +
                    (r.external ? "联动 · " : "选中 · ") +
                    esc(byId.get(p.target + "::" + r.path)?.name || r.path) +
                    "</b><p>" +
                    esc(r.reason) +
                    "</p>",
                ),
              )
              .join("") +
            detail("操作与范围明细", pretty(p.after))
          : p.target
            ? p.groupName && p.members
              ? groupSummary(p)
              : p.before === "静态外观网格" && p.sizeM
              ? pairs({
                  选中建筑: byId.get(p.target)?.name || p.target,
                  "实际宽 × 深 × 高 (m)": p.sizeM.join(" × "),
                  重建范围: p.scope,
                  设计要求: p.after,
                  提交方式:
                    "先生成候选，接受后只替换这栋建筑。其他实例保持不变。",
                })
              : pretty(p)
            : p.kind
              ? pairs({
                  范围: "生成整场，接受后替换正式场景",
                  场景: p.name,
                  类型:
                    p.kind === "habitat"
                      ? "密封舱群 · 静态外观"
                      : p.kind === "urban"
                      ? "城市分区与渲染复查"
                      : p.kind === "compose"
                        ? "自主组合建模"
                        : p.kind === "town"
                          ? "运河城 · 静态外观"
                          : "双层阅览厅",
                  "场地 (m)": p.size.join(" × "),
                  ...p.description,
                })
              : pairs({
                  范围: "生成整场，接受后替换正式场景",
                  "房间 (m)": p.size.join(" × "),
                  "南门通道 (m)": p.aisle.join(" × "),
                  黄铜环灯: p.lampCount + " 盏",
                  陈设: p.furniture
                    .map((f) => f.name + " × " + f.count)
                    .join("、"),
                }) + pretty(p.ring);
        modal(
          "确认要求",
          summary +
            (p.kind === "compose"
              ? detail(
                  "构件设计要求",
                  pairs(
                    Object.fromEntries(
                      p.items.map((it, i) => [
                        i + 1 + " · " + it.name,
                        it.detail +
                          " · " +
                          Object.entries(it.features)
                            .map(([key, n]) => key + " ≥ " + n)
                            .join(" / "),
                      ]),
                    ),
                  ),
                )
              : "") +
            (p.draft
              ? `<details id="editPlan" ${p.error ? "open" : ""}><summary>编辑方案或请 A 重拟</summary>
<div id="planFields"></div><details><summary>高级编辑 JSON（手动输入后以此为准）</summary>
<textarea id="draftPlan" rows="12" style="width:100%">${esc(JSON.stringify(p.draft, null, 2))}</textarea></details>
<textarea id="instructionPlan" style="width:100%" placeholder="可选，例如把教堂移到北侧">${esc(p.instruction || "")}</textarea>
<div role="alert">${esc(p.error || "")}</div>
${buttons({ revisePlan: "提交修改并复核" })}</details>`
              : "") +
            buttons({ cancelPlan: "取消", okPlan: "确认并构建" }),
          true,
        );
        if (p.draft) {
          const dirty = () => {
            $("okPlan").disabled = true;
          };
          if (p.error) dirty();
          planFields(structuredClone(p.draft), dirty);
          $("instructionPlan").oninput = dirty;
          $("draftPlan").oninput = () => {
            dirty();
            $("planFields").hidden = true;
          };
          bind("revisePlan", async () => {
            const draft = JSON.parse($("draftPlan").value);
            if (!draft || Array.isArray(draft) || typeof draft !== "object")
              throw Error("方案必须是 JSON 对象");
            await api("confirm", {
              id: r.id,
              choiceId: p.choiceId,
              revision: { draft, instruction: $("instructionPlan").value },
            });
            close();
          });
        }
        bind("okPlan", async () => {
          await api("confirm", { id: r.id, choiceId: p.choiceId });
          close();
        });
        bind("cancelPlan", async () => {
          await api("stop");
          close();
        });
      }
      await new Promise((resolve) => setTimeout(resolve, 350));
    }
  } finally {
    finishJob();
  }
}
bind("submit", () =>
  start({
    text: value("text"),
    target: mode === "edit" ? current()?.owner || selected : null,
    component: mode === "edit" ? current()?.component || null : null,
    source: state.view === "candidate" ? state.candidate.id : null,
  }),
);
$("text").onkeydown = (e) => {
  if (
    e.key === "Enter" &&
    (e.ctrlKey || e.metaKey) &&
    !e.isComposing &&
    !pending
  ) {
    e.preventDefault();
    $("submit").click();
  }
};
bind("stop", () => api("stop"));
bind("log", async () => {
  const s = await api("status");
  const calls = s.report?.calls || [];
  const total = calls.reduce((n, r) => n + (r.usage?.total_tokens || 0), 0);
  modal(
    "任务记录",
    s.running
      ? esc(s.stage)
      : s.report
        ? `${calls.length} 次请求，已知 ${total} tokens，${calls.filter((r) => !r.usage).length} 次用量未知` +
          pretty(s)
        : "本次打开项目后还没有任务。",
  );
});
bind("export", () => {
  modal(
    "导出 Unity 静态 GLB",
    `<p>正式版本 ${state.base.revision}，共 ${state.formalCount} 个节点。${state.candidate ? "不包含待确认的变更。" : ""}包含静态网格、层级和基础材质，无脚本、物理行为或烘焙灯光。</p>${buttons({ choose: "选择输出目录" })}`,
  );
  async function save(overwrite) {
    const r = await api("export", { overwrite });
    if (!r) return;
    if (r.existing) {
      modal(
        "替换现有文件？",
        esc(r.existing) + buttons({ overwrite: "确认覆盖" }),
      );
      bind("overwrite", () => save(true));
    } else modal("文件读回通过", esc(r.path) + pretty(r));
  }
  bind("choose", () => save(false));
});

const ringInputs = `<div class="row">环半径<input type="number" id="radius" step=".01" value=".3">管半径<input type="number" id="tube" step=".01" value=".04">下垂<input type="number" id="drop" step=".1" value="1.8">肋数<input type="number" id="ribs" value="6"></div>`;
const ring = () => ({
  ring_radius_m: +value("radius"),
  tube_radius_m: +value("tube"),
  drop_m: +value("drop"),
  rib_count: +value("ribs"),
});
async function knowledge() {
  const lib = await api("library");
  modal(
    "知识与技能",
    `<div class="row"><input id="query" value="黄铜环形吊灯"><button id="lookup">检索</button></div>
 <small>${state.web ? "公开检索已启用" : "仅本地检索，可在配置中开启公开检索"}</small><div id="results"></div>
 <div class="row"><button id="import">导入或更新 TXT / MD</button><label><input type="checkbox" id="share">允许向模型引用此文件摘录</label></div>
 ${lib.sources.map((title, i) => `<div class="row">${esc(title)}<button id="remove${i}">移除</button></div>`).join("")}
 <h4>黄铜环灯 · Blender 试做</h4><small>挂点为原点，长度单位为米。新组合须先补验。</small>
 ${ringInputs}${buttons({ study: "学习或验证参数" })}
 ${Object.values(lib.skills)
   .map((s, i) =>
     detail(
       s.id + "　" + (s.enabled ? "已启用" : "已停用"),
       buttons({ ["toggle" + i]: s.enabled ? "停用" : "启用" }) +
         Object.entries(s.verified)
           .map(([key, t]) =>
             buttons({
               ["trial" + key]:
                 "查看样件 · 半径 " + t.parameters.ring_radius_m + " m",
             }),
           )
           .join("") +
         '<div hidden id="trialView' +
         i +
         '"></div>' +
         pretty(s),
     ),
   )
   .join("")}`,
  );
  Object.entries(lib.skills).forEach(([skill, s], i) =>
    Object.keys(s.verified).forEach((trial) => {
      bind("trial" + trial, async () => {
        const snap = await api("draft", { skill, trial });
        assetViewer?.dispose();
        const el = $("trialView" + i);
        el.hidden = false;
        el.style.height = "250px";
        assetViewer = new PreviewAdapter(new PreviewPort(el), () => {}, notice);
        await assetViewer.load(snap);
      });
    }),
  );
  bind("lookup", async () => {
    $("results").innerHTML = pretty(
      await api("search", { query: value("query") }),
    );
  });
  bind("import", async () => {
    await api("import", { share: $("share").checked });
    await knowledge();
  });
  bind("study", () => start({ study: ring() }));
  lib.sources.forEach((title, i) =>
    bind("remove" + i, async () => {
      await api("remove", { title });
      await knowledge();
    }),
  );
  Object.keys(lib.skills).forEach((id, i) =>
    bind("toggle" + i, async () => {
      await api("toggle", { id });
      await knowledge();
    }),
  );
}
bind("knowledge", knowledge);
async function assets() {
  const library = await api("library");
  modal(
    "项目资产库",
    `<div class="row"><select id="tool"><option value="box">盒体</option><option value="cylinder">圆柱</option><option value="shelf">书架</option><option value="desk">书桌</option><option value="chair">椅子</option><option value="hanging_ring">环灯</option></select>
 <select id="color">${state.colors.map((c) => `<option value="${c}">${names[c]}</option>`).join("")}</select></div>
 <div id="size" class="row">宽 / 深 / 高 (m) ${["w", "d", "h"].map((id) => `<input id="${id}" type="number" step=".1" value="1">`).join("")}</div><div id="ring" hidden>单位 m ${ringInputs}</div>
 ${buttons({ make: "制作预览", ...(state.view === "formal" && current()?.assetRef && editable(current()) ? { extract: "提取 " + esc(selected) } : {}) })}
 <div id="draft" hidden><div id="sample"></div><div class="row"><input id="assetName" placeholder="资产名称"><button id="register">登记资产</button></div></div>
 <h4>命名资产</h4>${
   Object.values(library.assets)
     .map((a, i) =>
       detail(
         a.name +
           "　" +
           state.objects.filter((o) => o.assetRef === a.assetRef).length +
           " 次引用",
         buttons({ ["view" + i]: "查看预览" }) + pretty(a),
       ),
     )
     .join("") || "<small>登记后可在场景描述中按名称引用。</small>"
 }`,
  );
  $("tool").onchange = () => {
    const lamp = value("tool") === "hanging_ring";
    $("ring").hidden = !lamp;
    $("size").hidden = lamp;
    if (lamp) $("color").value = "brass";
  };
  async function draft(args) {
    const snap = await api("draft", args);
    $("draft").hidden = false;
    assetViewer?.dispose();
    assetViewer = new PreviewAdapter(
      new PreviewPort($("sample")),
      () => {},
      notice,
    );
    await assetViewer.load(snap);
  }
  bind("make", () =>
    draft({
      tool: value("tool"),
      parameters:
        value("tool") === "hanging_ring"
          ? ring()
          : { size: ["w", "d", "h"].map((k) => +value(k)) },
      color: value("color"),
    }),
  );
  if ($("extract")) bind("extract", () => draft({ target: selected }));
  bind("register", async () => {
    await api("register", { name: value("assetName") });
    await assets();
  });
  Object.keys(library.assets).forEach((asset, i) =>
    bind("view" + i, () => draft({ asset })),
  );
}
bind("assets", assets);
refreshIcons();
async function init() {
  try {
    const warning = await api("demo");
    await render();
    if (warning) notice(warning);
  } catch (e) {
    projects();
    notice(e.message);
  }
}
if (window.pywebview?.api) init();
else window.addEventListener("pywebviewready", init, { once: true });
