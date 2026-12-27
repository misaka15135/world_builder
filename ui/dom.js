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
  Images,
  Keyboard,
  Maximize2,
  Minimize2,
  Undo2,
  FoldVertical,
  ScanSearch,
  History,
  X,
} from "lucide";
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
  Images,
  Keyboard,
  Maximize2,
  Minimize2,
  Undo2,
  FoldVertical,
  ScanSearch,
  History,
  X,
};
const $ = (id) => document.getElementById(id);
function refreshIcons() {
  createIcons({ icons });
  // Lucide copies the attribute to the SVG. Rebuilding every tree icon on
  // every selection would make a property update depend on scene size.
  for (const icon of document.querySelectorAll("svg[data-lucide]"))
    icon.removeAttribute("data-lucide");
}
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
    .map(([k, v]) => `<button id="${esc(k)}">${v}</button>`)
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
  navy: "深蓝色",
  steel: "钢",
  ivory: "米白",
  mist: "浅灰",
  pine: "墨绿",
  marble: "大理石",
  black_marble: "黑色大理石",
  ash: "白蜡木",
  birch: "桦木",
  cherry: "樱桃木",
  mahogany: "桃花心木",
  ebony: "乌木",
  copper: "紫铜",
  limestone: "石灰岩",
  water: "水蓝色",
  brick: "砖红色",
  maple: "枫木",
  cream: "奶油色",
  black: "黑色",
  glass: "玻璃",
  display_glass: "橱窗玻璃",
  daylight_glass: "窗玻璃",
  slate: "板岩",
  iron: "铁",
  green_glass: "绿玻璃",
  paper: "纸色",
  opal: "乳白色",
  light_oak: "浅橡木",
  dark_walnut: "深胡桃木",
  bark: "树皮",
  burr: "树瘤木",
  cobalt: "钴蓝",
  foam: "泡沫白",
  grass: "草绿",
  honey: "蜂蜜色",
  indigo: "靛青",
  jade: "玉绿",
  leaf: "叶绿",
  lime: "青柠绿",
  moss: "苔绿",
  night: "夜蓝",
  ochre: "赭黄",
  olive: "橄榄绿",
  paving: "铺装",
  red: "红色",
  road: "路面",
  rose: "玫瑰色",
  rust: "铁锈红",
  sky: "天蓝",
  sun: "日光",
  tile: "瓦片",
  turf: "草坪",
  warm_window: "暖光窗",
  willow: "柳绿",
  wine: "酒红",
  work_light: "工作灯",
};
const value = (id) => $(id).value.trim();
let timer, assetViewer;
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
function modal(title, content, locked = false) {
  $("modal").classList.remove("locating");
  assetViewer?.dispose();
  assetViewer = null;
  $("modal").querySelector("h2").textContent = title;
  $("content").innerHTML =
    content + '<p id="feedback" role="alert" hidden></p>';
  $("close").hidden = locked;
  $("modal").oncancel = (e) => {
    if (locked || $("modal").hasAttribute("aria-busy")) e.preventDefault();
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
export async function showAsset(viewer, snap) {
  assetViewer?.dispose();
  assetViewer = viewer;
  await viewer.load(snap);
}

// Keep the command and its target stable while a native picker, a connection
// check or a large WIR read is in progress. Restore the exact prior controls.
export async function dialogActivity(message, operation) {
  const dialog = $("modal");
  if (dialog.hasAttribute("aria-busy")) throw Error("请等待当前操作完成");
  const controls = dialog.querySelectorAll(
    "button:enabled,input:enabled,textarea:enabled,select:enabled",
  );
  const status = document.createElement("div");
  status.className = "dialogActivity row";
  status.setAttribute("role", "status");
  status.innerHTML =
    '<span class="working" aria-hidden="true"></span>' +
    esc(message) +
    '<time aria-hidden="true"></time>';
  const clock = status.querySelector("time");
  const start = performance.now();
  const timer = setInterval(() => {
    clock.textContent = Math.floor((performance.now() - start) / 1000) + " s";
  }, 1000);
  dialog.setAttribute("aria-busy", "true");
  for (const control of controls) control.disabled = true;
  $("content").before(status);
  try {
    return await operation();
  } finally {
    clearInterval(timer);
    status.remove();
    dialog.removeAttribute("aria-busy");
    for (const control of controls) control.disabled = false;
  }
}
export {
  $,
  value,
  refreshIcons,
  esc,
  section,
  pretty,
  pairs,
  buttons,
  detail,
  names,
  bind,
  notice,
  modal,
  close,
};
