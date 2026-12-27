import { $, esc, pairs, section } from "../dom";

// A common orthographic scale, with one envelope per type. No invented positions.
export function scaleDiagram(items) {
  const rows = items.slice(0, 12);
  const count = rows.length;
  if (!count) return "";
  const span = Math.max(...rows.map(({ size: [w, d] }) => 0.866 * (w + d)));
  const height = Math.max(
    ...rows.map(({ size: [w, d, h] }) => h + 0.33 * (w + d)),
  );
  const cell = Math.min(240, 702 / count);
  const scale = Math.min((cell - 12) / span, 174 / height);
  const body = rows
    .map(({ size: [w, d, h], name, count }, i) => {
      const a = 0.866 * w * scale,
        b = 0.866 * d * scale;
      const y = 0.33 * w * scale,
        z = 0.33 * d * scale,
        t = h * scale;
      const x = 390 + cell * (i - (rows.length - 1) / 2);
      return `<g transform="translate(${x} 210)">
      <title>${esc(name)} × ${count}　${[w, d, h].join(" × ")} m</title>
      <g transform="translate(${(b - a) / 2} 0)" stroke="#24796f" stroke-linejoin="round" stroke-width=".95">
        <path fill="#c1e5dd" d="M0,0 l${a},${-y} v${-t} l${-a},${y}Z"/>
        <path fill="#85c4bb" d="M0,0 l${-b},${-z} v${-t} l${b},${z}Z"/>
        <path fill="#e3f4ef" d="M0,${-t} l${a},${-y} l${-b},${-z} l${-a},${y}Z"/>
      </g>
      <text y="29" text-anchor="middle" fill="#27464b" font-size="15">${i + 1}</text>
      <text y="51" text-anchor="middle" fill="#46676c" font-size="14">${h} m</text>
    </g>`;
    })
    .join("");
  return `<svg viewBox="0 0 780 275" aria-label="按统一比例展示每类物件的外廓和高度" role="img">
    <path d="M30,219H750" stroke="#8aa5ab" stroke-dasharray="3 4"/>
    ${body}</svg>`;
}

export function showScale(plan) {
  if (!$("scale").hidden) return;
  const { name, size, items } = plan;
  const total = items.reduce((sum, row) => sum + row.count, 0);
  $("scale").innerHTML =
    "<h2>" +
    esc(name) +
    "</h2><p>已确认 " +
    total +
    " 件 · 正在规划位置</p>" +
    scaleDiagram(items) +
    "<p>尺寸示意 · " +
    (items.length > 12 ? "前 12 类" : "每类一件") +
    "，下方标注高度。位置与外形将在构建时显示。</p>";
  $("scale").hidden = false;
  $("total").textContent = total;
  $("total").title = "计划物件数量";
  $("tree").innerHTML =
    '<div class="buildList"><small>已确认 · 等待布局</small>' +
    items
      .map(
        ({ name, count }, i) =>
          "<div><span>" +
          (i + 1) +
          " · " +
          esc(name) +
          "</span><b>" +
          count +
          "</b></div>",
      )
      .join("") +
    "</div>";
  $("props").innerHTML = section(
    "<h2>计划尺寸</h2>" +
      pairs({ "场地 (m)": size.join(" × ") }) +
      "<h3>宽 × 深 × 高 (m)</h3>" +
      pairs(
        Object.fromEntries(
          items.map(({ name, size }, i) => [
            i + 1 + " · " + name,
            size.join(" × "),
          ]),
        ),
      ),
  );
}

export function hideScale() {
  $("scale").hidden = true;
  $("scale").replaceChildren();
}
