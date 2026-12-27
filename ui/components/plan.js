import { $, pairs, names, section, esc, detail, pretty } from "../dom";

const changes = {
  color: "主材质",
  secondary: "其他材质",
  position: "局部位置 (m)",
  moveM: "平移 (m)",
  turnDeg: "旋转 (°)",
  resize: "等比缩放",
  scale: "缩放倍数",
  parameters: "尺寸参数",
  ring_radius_m: "环半径 (m)",
  tube_radius_m: "管半径 (m)",
  drop_m: "下垂 (m)",
  rib_count: "装饰肋",
  size: "尺寸 (m)",
  remodel: "重建设计",
  layout: "布置",
  detail: "细节",
  use: "用途",
  fixture: "陈设",
  name: "名称",
  add: "增设",
  count: "数量",
  facing: "朝向",
  level: "楼层",
  levels: "层数",
  floor: "地面",
  wall: "外墙",
};
const formatValue = (value) => {
  if (Array.isArray(value)) return value.map(formatValue).join(" / ");
  if (typeof value === "boolean") return value ? "是" : "否";
  if (value && typeof value === "object")
    return Object.entries(value)
      .map(([key, v]) => (changes[key] || key) + " " + formatValue(v))
      .join("，");
  if (typeof value === "string") {
    const key = value.replace(/^boards_/, "");
    if (Object.hasOwn(names, key)) return names[key];
    const tone = key.match(/^(light|dark)_(.+)$/);
    if (tone && Object.hasOwn(names, tone[2]))
      return (tone[1] === "light" ? "浅色" : "深色") + names[tone[2]];
  }
  return String(value ?? "—");
};
export function editSummary(plan, byId) {
  const before = plan.before,
    after = plan.after;
  const entries = {};
  if (after && typeof after === "object" && !Array.isArray(after)) {
    for (const [key, v] of Object.entries(after)) {
      if (
        JSON.stringify(before?.[key]) === JSON.stringify(v) ||
        (key === "problem" && !v)
      )
        continue;
      const change =
        before?.[key] === undefined
          ? formatValue(v)
          : formatValue(before[key]) + " → " + formatValue(v);
      entries[changes[key] || key] = change;
    }
  } else if (after !== undefined) {
    entries.修改 = formatValue(before) + " → " + formatValue(after);
  }
  const title = plan.name || byId.get(plan.target)?.name || plan.target;
  if (plan.relation) {
    const { reference, side, gapM } = plan.relation;
    const direction = {
      north: "北侧",
      south: "南侧",
      east: "东侧",
      west: "西侧",
    }[side];
    entries.相对位置 =
      reference + " " + direction + "，边缘相距 " + gapM + " m";
  }
  const short =
    Object.values(entries).join("").length < 520 &&
    Object.keys(entries).length > 0;
  return (
    pairs({
      选中对象: title,
      ...(plan.scope ? { 修改范围: plan.scope } : {}),
      ...(short ? entries : {}),
    }) + (short ? detail("操作与范围明细", pretty(plan)) : pretty(plan))
  );
}
export function groupSummary(p, byId) {
  const labels = {
    main: "主材质或墙面",
    roof: "屋面材质",
    shape: "屋顶形状",
    trim: "饰线",
    window: "窗户",
    heightFactor: "高度倍数",
    detail: "立面构造",
    bays: "开间数",
  };
  const terms = {
    ...names,
    cream: "奶油色",
    brick: "砖色",
    slate: "板岩",
    hip: "四坡顶",
    gable: "双坡顶",
    flat: "露台",
    dome: "穹顶",
    spire: "尖顶",
    windcatcher: "通风塔",
    timber: "木构",
    arcade: "拱廊",
    bands: "横带",
    plain: "简洁",
  };
  const types = { item_tower: "普通楼房", item_landmark: "地标" };
  const member = (id) => byId.get(id)?.name || id;
  return (
    pairs({
      选中对象: p.groupName,
      修改范围: p.scope,
      实际变化: p.affected + " 个实例",
    }) +
    p.after
      .map((row) => {
        const fields = Object.entries(row.patch).map(([key, value]) => [
          labels[key] || key,
          terms[value] || value,
        ]);
        return section(
          "<b>" +
            esc(types[row.kind] || row.kind) +
            " · " +
            esc(row.changed) +
            " / " +
            esc(row.count) +
            " 个变化，" +
            esc(row.rebuilt) +
            " 个重建</b>" +
            pairs(Object.fromEntries(fields)),
        );
      })
      .join("") +
    detail(
      "查看受影响成员",
      pretty(p.members.map((id) => member(id) + " · " + id)),
    )
  );
}
export function planFields(draft, changed) {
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
