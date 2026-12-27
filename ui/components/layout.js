import { $, bind, esc, modal, refreshIcons } from "../dom";

const compact = window.matchMedia("(max-width: 940px)");
const main = document.querySelector("main");
function drawer(id) {
  main.dataset.drawer = id || "";
  $("backdrop").hidden = !id;
  $("treePanel").setAttribute("aria-expanded", String(id === "left"));
  $("infoPanel").setAttribute("aria-expanded", String(id === "right"));
}
function wide(on) {
  drawer(null);
  main.classList.toggle("wide", on);
  const label = on ? "恢复侧栏" : "大画面";
  $("wide").setAttribute("aria-label", label);
  $("wide").title = label + " (V)";
  $("wide").setAttribute("aria-pressed", String(on));
  $("wide").innerHTML =
    '<i data-lucide="' + (on ? "minimize-2" : "maximize-2") + '"></i>';
  refreshIcons();
}
export function closeDrawer() {
  if (main.dataset.drawer) drawer(null);
}

export function showTrail(node, byId, pick) {
  const trail = $("trail");
  $("overview").hidden = !node;
  const ancestors = [];
  for (
    let item = byId.get(node?.parentId);
    item;
    item = byId.get(item.parentId)
  )
    ancestors.unshift(item);
  trail.hidden = !ancestors.length;
  trail.innerHTML = ancestors
    .map(
      (item) =>
        '<button title="' +
        esc(item.name) +
        '" data-parent="' +
        esc(item.id) +
        '">' +
        esc(item.name) +
        "</button>",
    )
    .join('<span aria-hidden="true">/</span>');
  trail.onclick = (e) => {
    const id = e.target.closest("button")?.dataset.parent;
    if (id) pick(id);
  };
}

export function installLayout(locked) {
  bind("wide", () => wide(!main.classList.contains("wide")));
  bind("treePanel", () => drawer("left"));
  bind("infoPanel", () => drawer("right"));
  bind("backdrop", closeDrawer);
  compact.addEventListener("change", () => wide(false));
  bind("keys", () =>
    modal(
      "快捷键与操作",
      '<div class="shortcuts"><dl>' +
        [
          ["搜索层级", "/"],
          ["聚焦选中对象", "F"],
          ["重置视角", "R"],
          ["切换大画面", "V"],
          ["提交要求", "Ctrl + Enter"],
          ["自由视角移动", "W A S D"],
          ["上升或下降", "空格 / Ctrl"],
          ...($("gameMap") ? [["路线暂停或继续", "空格"]] : []),
          ...($("gameMap") || $("sceneWalk")
            ? [
                ["步行移动与快走", "W A S D / Shift"],
                ["退出路线或步行", "Esc"],
              ]
            : []),
          ["退出自由视角或收起侧栏", "Esc"],
        ]
          .map(
            ([label, key]) =>
              "<dt>" + label + "</dt><dd><kbd>" + key + "</kbd></dd>",
          )
          .join("") +
        "</dl><p>左键拖动旋转，右键平移，滚轮缩放。双击层级中的物件可聚焦。再次点击画面中的同一物件，可逐级选择已绑定的构件。</p><p>自由视角下右键拖动环视，按住 Shift 加速。输入文字时不会触发单键操作。</p></div>",
    ),
  );
  document.addEventListener("keydown", (e) => {
    if (
      e.isComposing ||
      e.defaultPrevented ||
      e.repeat ||
      e.altKey ||
      e.ctrlKey ||
      e.metaKey ||
      $("modal").open ||
      locked()
    )
      return;
    if (e.key === "Escape" && main.dataset.drawer) {
      closeDrawer();
      return;
    }
    if (e.target.closest("input,select,textarea,[contenteditable]")) return;
    if (e.key === "/") {
      e.preventDefault();
      if (main.classList.contains("wide")) wide(false);
      if (compact.matches) drawer("left");
      $("find").focus();
      $("find").select();
      return;
    }
    const button = { f: "focus", r: "reset", v: "wide" }[e.key.toLowerCase()];
    if (button && !(button === "wide" && compact.matches)) {
      e.preventDefault();
      $(button).click();
    }
  });
}
