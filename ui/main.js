import { PreviewAdapter, PreviewPort } from "./preview";
import { readScene } from "./preview-buffers";
import { api, connect, watchConnection } from "./client";
import {
  $,
  bind,
  buttons,
  refreshIcons,
  notice,
  value,
  close,
  modal,
  esc,
  names,
  pretty,
} from "./dom";
import { SceneIndex, displayChange, editable } from "./scene-index";
import { Drafts, observeJob, submitJob, transient } from "./interaction";
import { interiorOffer, interiorPrompt, newInterior } from "./interior";
import { inspect } from "./components/inspector";
import { markFloor } from "./components/interior";
import { monitorJob } from "./components/jobs";
import { projectDialog, exportDialog } from "./components/projects";
import { canWrite } from "./studio-access";
import {
  loginDialog,
  accessDialog,
  updateAccess,
  studioProjects,
} from "./components/studio";
import { knowledgeDialog, assetsDialog } from "./components/library";
import {
  settingsDialog,
  updateCapabilities,
  revokeCreation,
} from "./components/settings";
import { promptDialog } from "./components/gallery";
import { showActivity } from "./components/activity";
import { closeDrawer, installLayout, showTrail } from "./components/layout";

let state,
  adapter,
  selected,
  preview = true,
  mode = "generate",
  authorMode = "generate",
  pending = false,
  epoch = 0,
  applying = false,
  switching = false,
  activeId;
let examples = {},
  session;
const drafts = new Drafts();
const selections = new Map();
const shell = document.querySelectorAll(
  "body > header, body > main, body > footer",
);
for (const region of shell) region.inert = true;
let recentText = [];
installLayout(() => !state || pending || applying || switching);
const scene = new SceneIndex();
const { byId, branches, sceneGroups, folded, seenParts } = scene;
const current = () => byId.get(selected);
const projects = () =>
  session?.studio && !state?.candidate
    ? studioProjects(state, session, render)
    : projectDialog(state, examples, render);
const config = () => settingsDialog(state, render);
const knowledge = () => knowledgeDialog(state, start);
bind("projects", projects);
bind("access", () => accessDialog(state, changeLease, pending));
$("claim").onclick = () => changeLease(true).catch((e) => notice(e.message));
bind("refreshRead", () => switchView(false));
bind("config", config);
bind("connection", config);
bind("assets", () => assetsDialog(state, selected, current));
bind("knowledge", knowledge);
bind("export", () => exportDialog(state, render));
let lastRead;
function connectionChanged(online) {
  if (!state?.studio) return;
  if (online) {
    if (!$("staleView").hidden && !$("modal").open)
      refreshScene().catch((e) => notice(e.message));
    return;
  }
  $("staleMessage").textContent =
    "连接中断，当前画面可能已过期 · 上次读取 " + lastRead;
  $("staleView").hidden = false;
}
function refreshScene() {
  return switchView(state.view !== "formal", state.view === "previous");
}
watchConnection(connectionChanged);
window.addEventListener("offline", () => connectionChanged(false));
window.addEventListener("online", () => connectionChanged(true));
bind("retryRead", refreshScene);
function reveal(id) {
  let node = byId.get(id);
  while (node?.parentId) {
    folded.delete(node.parentId);
    node = byId.get(node.parentId);
  }
  tree();
}
function tree() {
  const q = value("find").toLowerCase();
  $("clearFind").hidden = !$("find").value;
  $("searchKey").hidden = !!$("find").value;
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
    output.join("") ||
    '<div class="block muted">' +
      (q ? "没有匹配的对象" : "生成后可在这里逐层选择和修改物件。") +
      "</div>";
  if (q && output.length === 250)
    $("tree").insertAdjacentHTML(
      "beforeend",
      '<div class="block muted">最多显示 250 项，请补充名称或编号。</div>',
    );
  refreshIcons();
}
$("find").oninput = tree;
bind("clearFind", () => {
  $("find").value = "";
  if (selected) reveal(selected);
  else tree();
  $("find").focus();
});
$("find").onkeydown = (e) => {
  if (e.isComposing) return;
  if (e.key === "Escape" && $("find").value) {
    e.preventDefault();
    $("clearFind").click();
  } else if (e.key === "Enter") {
    const first = $("tree").querySelector("[data-id]");
    if (first) pickNode(first.dataset.id);
  }
};
bind("fold", () => {
  $("find").value = "";
  for (const key of branches.keys())
    if (byId.get(key)?.parentId) folded.add(key);
  for (const root of branches.get(null) || []) folded.delete(root.id);
  tree();
  $("tree").scrollTop = 0;
});
bind("overview", () => pickNode(null));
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
  if (pending || applying || switching) return;
  if (id) {
    $("find").value = "";
    reveal(id);
  }
  select(id);
}
function select(id, refresh = false) {
  if (pending && !refresh) return;
  if (!refresh) closeDrawer();
  if (id !== selected) $("props").scrollTop = 0;
  selected = id;
  if (!refresh) adapter?.highlight(id);
  refreshViewTools();
  const o = current(),
    s = state;
  const root = $("tree");
  root.querySelector(".active")?.classList.remove("active");
  const active = id && root.querySelector(`[data-id="${CSS.escape(id)}"]`);
  if (active) {
    active.classList.add("active");
    active.scrollIntoView({ block: "nearest" });
  }

  showTrail(o, byId, pickNode);
  inspect(id, o, s, {
    byId,
    preview,
    branches,
    sceneGroups,
    setMode,
    fill,
    get adapter() {
      return adapter;
    },
    pickNode,
  });
  selections.set(s.view, id);
  $("mode").options[0].disabled = !!s.candidate;
  $("mode").options[1].disabled = !editable(o);
  $("mode").options[2].disabled = !s.objects.length;
  // Automatic focus shows the result without silently restricting the next
  // description to that object. A deliberate pick still locks the edit scope.
  const follow = refresh && authorMode === "locate" && s.objects.length;
  setMode(
    follow
      ? "locate"
      : editable(o)
        ? "edit"
        : s.candidate
          ? "locate"
          : "generate",
  );
  syncControls();
}
function remember(words) {
  if (!words?.trim()) return;
  recentText = [words, ...recentText.filter((x) => x !== words)].slice(0, 20);
  $("recall").hidden = false;
}
function fill(words) {
  remember($("text").value);
  $("text").value = words;
  $("text").focus();
}
bind("recall", () => {
  modal(
    "最近输入",
    '<p class="muted">仅保留当前页面中这个项目最近的 20 条输入。点选可填入当前范围。</p><div class="historyList">' +
      recentText
        .map(
          (text, i) =>
            '<button data-recall="' + i + '">' + esc(text) + "</button>",
        )
        .join("") +
      '</div><button id="clearRecall">清空记录</button>',
  );
  for (const b of document.querySelectorAll("[data-recall]"))
    b.onclick = () => {
      close();
      fill(recentText[Number(b.dataset.recall)]);
    };
  bind("clearRecall", () => {
    recentText = [];
    $("recall").hidden = true;
    close();
  });
});
bind("templates", () => promptDialog(state, fill));
bind("locateNow", () => {
  setMode("locate");
  $("text").focus();
});
function setMode(m) {
  $("templates").hidden = m !== "generate";
  $("example").hidden = m === "generate";
  $("locateNow").hidden = m === "locate" || !state.objects.length;
  const readOnly = state.candidate && state.view !== "candidate";
  if (!readOnly) authorMode = m;
  drafts.switchTo(
    readOnly ? null : m === "edit" ? selected : "$" + m,
    $("text"),
  );
  mode = m;
  $("mode").value = m;
  if (m === "locate") {
    $("scope").title = "在当前场景中定位，确认范围后再修改";
    $("scope").textContent = "自动定位 · 修改前确认";
    $("text").placeholder =
      "说出物件名称、位置和希望调整的内容，或直接点选场景中的物件…";
    return;
  }
  $("scope").title = selected || "";
  $("scope").textContent =
    m === "edit"
      ? (state.candidate ? "候选 · " : "") + current().name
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
              : /^level\d+$/.test(current().component)
                ? "描述本层的房间布局，或选中具体房间调整陈设…"
                : "描述所选构件的材质、尺寸或位置…"
        : current()?.editableGroup
          ? "描述要修改的成员类别和外观，或整组平移、旋转…"
          : current()?.interiorOffer?.available &&
              !current()?.geometry?.architecture
            ? "描述内部用途、楼层与陈设，或调整选中的建筑…"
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
  remember($("text").value);
  $("text").focus();
  if (mode === "locate") {
    const sample = state.objects.find(
      (o) =>
        o.assetRef &&
        (o.kind.startsWith("item_") ||
          !["floor", "wall", "ceiling"].includes(o.kind)),
    );
    $("text").value = sample?.geometry.architecture
      ? "只把" + sample.name + "的外墙换成米白色，保留门窗和内部。"
      : "把" + (sample?.name || "地板") + "改成浅橡木，保留其他物件。";
    $("text").focus();
    return;
  }
  if (
    mode === "edit" &&
    interiorOffer(current())?.available &&
    !current().geometry?.architecture?.plan.rooms.length
  ) {
    $("text").value = interiorPrompt(current(), $("interiorLevels")?.value);
    return;
  }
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
              : "把这一组向东平移 0.3 米，保持各件相对位置"
            : current().geometry?.architecture
              ? current().geometry.architecture.plan.rooms.length
                ? current().geometry.architecture.plan.rooms[2] === "council"
                  ? state.examples.adjust
                  : "只把第一层改为图书室，其他楼层、外观与其他建筑不变"
                : current().geometry.architecture.plan.levels === 4
                  ? state.examples.interior
                  : "只给选中的建筑生成内部，按现有层数添加楼板、楼梯和陈设，其他建筑和外观不变"
              : current().params?.ring_radius_m
                ? "把中心线半径改为 " +
                  (current().params.ring_radius_m === 0.4 ? ".30" : ".40") +
                  " 米，其他不变"
                : "把主材质改为胡桃木";
});
function diagnostic(message) {
  $("empty").hidden = false;
  $("empty").textContent = message;
}
async function render(
  candidate = true,
  previous = false,
  preferred = null,
  onPaint = null,
) {
  const revision = ++epoch;
  const timer = setTimeout(() => {
    if (revision !== epoch || pending || applying) return;
    $("buffer").textContent = "正在读取场景…";
    $("buffer").hidden = false;
  }, 180);
  try {
    await drawState(revision, candidate, previous, preferred, onPaint);
  } finally {
    clearTimeout(timer);
    if (revision === epoch && !applying) $("buffer").hidden = true;
  }
}

async function drawState(revision, candidate, previous, preferred, onPaint) {
  const s = await readScene(api, { candidate, previous }, state?.snap);
  if (revision !== epoch) return;
  // Start only after response decoding and buffer reuse have finished.
  const drawStart = performance.now();
  lastRead = new Date().toLocaleTimeString();
  $("staleView").hidden = true;
  const changed =
    s.openId !== state?.openId ||
    s.base.projectId !== state?.base.projectId ||
    s.studio?.projectId !== state?.studio?.projectId;
  if (changed) {
    recentText = [];
    $("recall").hidden = true;
    closeDrawer();
    selected = null;
    authorMode = "generate";
    selections.clear();
    folded.clear();
    seenParts.clear();
    $("find").value = "";
    drafts.clear($("text"));
  } else if (s.candidate && !state?.candidate && !s.candidate.lastTarget) {
    selected = null;
    $("find").value = "";
  } else if (!s.candidate && state?.candidate) {
    selections.delete("candidate");
    selections.delete("previous");
  } else if (s.candidate && s.view !== state?.view) {
    if (s.view === "candidate" && selections.has("candidate"))
      selected = selections.get("candidate");
  }
  state = s;
  for (const region of shell) region.inert = false;
  scene.rebuild(s);
  $("name").textContent = s.name;
  $("name").title = s.studio ? s.name : s.path;
  $("total").textContent = byId.size;
  $("total").title =
    `${s.objects.length} 个对象，${byId.size - s.objects.length} 个构件`;
  $("version").textContent = "正式版本 " + s.base.revision;
  $("export").disabled = !s.studio && !s.base.revision;
  $("formal").textContent = "正式 · " + s.base.revision;
  $("previous").hidden = !s.candidate?.canUndo;
  for (const k of ["formal", "previous", "candidate"]) {
    $(k).classList.toggle("active", s.view === k);
    $(k).setAttribute("aria-pressed", String(s.view === k));
  }
  updateCapabilities(s);
  $("undoEdit").hidden = !s.candidate?.canUndo;
  $("undoEdit").title = "可连续撤回 " + (s.candidate?.undoDepth || 0) + " 次";
  const interior = newInterior(s);
  if (s.candidate) {
    const c = s.candidate;
    const id = c.component ? c.lastTarget + "::" + c.component : c.lastTarget;
    if (s.view === "candidate" && (preferred || !selected)) {
      selected = interior || c.summary?.focus || preferred || id || null;
      if (selected && preferred && selected !== preferred) $("find").value = "";
      if (selected && !byId.has(selected)) $("find").value = "";
    }
    const label = byId.get(id)?.name || byId.get(c.lastTarget)?.name;
    const warnings = c.evidence.warnings?.length || c.previousWarnings?.length;
    $("changes").classList.toggle("warning", !!warnings);
    $("changes").textContent =
      (s.view !== "candidate"
        ? "只读对比 · 返回候选继续修改"
        : interior
          ? ((label?.length > 18 ? label.split(" · ")[0] : label) ||
              "所选建筑") +
            " · 室内候选 · " +
            c.diff[1].building.plan.rooms.length +
            " 层"
          : c.summary?.lines.length === 1
            ? displayChange(c.summary.lines[0], names)
            : label
              ? label + " · 本次 " + c.latestChanges.length + " 项变化"
              : "整场 · 可直接描述修改") + (warnings ? " · 含待确认项" : "");
    $("changes").title = [
      ...(c.summary?.lines || []).map((line) => displayChange(line, names)),
      "相对正式稿累计 " + c.changes.length + " 项变化",
    ].join("\n");
  }
  $("empty").hidden = true;
  if (!current())
    selected = byId.has(selected?.split("::")[0])
      ? selected.split("::")[0]
      : byId.has(s.candidate?.target)
        ? s.candidate.target
        : null;
  if (selected && !value("find")) reveal(selected);
  else tree();
  select(selected, true);
  $("street").textContent = s.settings?.parametric?.campusSite
    ? "园区入口"
    : s.settings?.parametric?.plan?.publicSpace
      ? "步道视角"
      : "街道视角";
  $("street").hidden = !(
    s.snap &&
    preview &&
    (s.settings?.parametric?.version === "Urban-1" || s.snap.streetCamera)
  );
  if (!s.snap || !preview) {
    adapter?.dispose();
    adapter = null;
    diagnostic(
      !preview
        ? "预览已关闭，可继续使用对象树"
        : s.diagnostic ||
            (canWrite(s)
              ? "输入场景描述，创建第一个候选"
              : "此项目还没有已保存的场景"),
    );
    onPaint?.(performance.now() - drawStart);
    return;
  }
  try {
    if (!adapter)
      adapter = new PreviewAdapter(
        new PreviewPort($("viewport")),
        pickNode,
        diagnostic,
      );
    adapter.port.onFly = (on, route, walking) => {
      $("fly").setAttribute("aria-pressed", String(on && !walking));
      $("navHelp").textContent = route
        ? "右键环视　空格暂停或继续　Esc 退出路线"
        : walking
          ? "右键环视　WASD 步行　Shift 快走　Esc 退出步行"
          : on
            ? "右键环视　WASD 移动　空格上升 Ctrl 下降　Shift 加速　Esc 退出"
            : "左键旋转　右键平移　滚轮缩放";
    };
    adapter.port.visitInterior = (id) => {
      if (pending || applying || switching || !byId.has(id)) return;
      pickNode(id);
      $("enterInterior")?.click();
    };
    adapter.port.groups = sceneGroups;
    adapter.port.records = byId;
    adapter.port.walkSite = s.settings;
    await adapter.load(s.snap);
    if (revision === epoch) {
      adapter.highlight(selected);
      if (
        preferred === interior &&
        interior &&
        selected === interior &&
        byId.has(interior + "::level1")
      ) {
        // Preview the new interior while keeping subsequent edits scoped to
        // the whole selected building. A floor click explicitly narrows it.
        adapter.port.floor(interior, null, "level1");
        markFloor("1");
        $("props").scrollTop = 0;
      }
      refreshViewTools();
    }
  } catch (e) {
    diagnostic(e.message);
  }
  if (revision === epoch) onPaint?.(performance.now() - drawStart);
}
function refreshViewTools() {
  const port = adapter?.port;
  $("roofToggle").hidden = !(
    preview &&
    port?.snapshot?.presentation === "room" &&
    !current()?.component
  );
  $("roofToggle").textContent = port?.openTop ? "显示顶棚" : "俯看室内";
  $("context").hidden = !(preview && current()?.component && port?.snapshot);
  $("context").textContent =
    port?.isolated && !port.inContext ? "查看周围" : "单独查看";
  $("roomTools").hidden =
    pending ||
    !preview ||
    !state?.snap ||
    ($("roofToggle").hidden && $("context").hidden && !$("interiorTools"));
}
bind("roofToggle", () => {
  adapter?.port.showTop(!adapter.port.openTop);
  refreshViewTools();
});
bind("context", () => {
  const p = adapter?.port;
  if (!p?.snapshot || !selected) return;
  if (p.isolated && !p.inContext) {
    p.floor(current().owner, null, current().component, {
      context: true,
      nearby: true,
    });
  } else p.floor(current().owner, null, current().component);
  refreshViewTools();
});
bind("fly", () => {
  const port = adapter?.port;
  if (port) port.fly(!port.flying || !!port.walker?.walking);
});
bind("undoEdit", () => decide("undoEdit"));
bind("street", () => adapter?.port.street(state.settings?.parametric));
bind("reset", () => {
  adapter?.port.reset();
  if ($("interiorFloor")) markFloor("all");
  if (adapter?.active && selected && !pending)
    adapter.port.highlight(adapter.active.snapshotId, selected, true);
  refreshViewTools();
});
bind("focus", () => adapter?.port.focus(selected));
bind("power", async () => {
  preview = !(preview && adapter?.active);
  adapter?.dispose();
  adapter = null;
  await render(state.view !== "formal", state.view === "previous");
});
// Preserve the displayed revision until the next view is ready. Never
// submit an edit or a decision against a view that is being replaced.
async function switchView(candidate, previous = false) {
  if (!state || switching || applying || pending) return;
  switching = true;
  syncControls();
  try {
    await render(candidate, previous);
  } finally {
    switching = false;
    syncControls();
  }
}
async function changeLease(write) {
  if (pending || applying || switching || state.candidate) return;
  switching = true;
  syncControls();
  try {
    await api("project", { action: "lease", write });
    await render();
    notice(write ? "已获取编辑权" : "已释放编辑权，当前为只读模式");
  } catch (err) {
    // The owner may have changed during the request. Never switch local
    // permissions until the server has returned the current workspace.
    try {
      await render();
    } catch {
      location.reload();
    }
    throw err;
  } finally {
    switching = false;
    syncControls();
  }
}
bind("formal", () => switchView(false));
bind("previous", () => switchView(true, true));
bind("candidate", () => switchView(true));
bind("resumeCandidate", () => switchView(true));
bind("evidence", () =>
  modal(
    "候选差异与检查",
    (state.candidate.summary ? changeLines(state.candidate.summary) : "") +
      "<p>相对正式稿共 " +
      state.candidate.changes.length +
      " 项变化" +
      (state.candidate.canUndo
        ? "，上次修改涉及 " + state.candidate.latestChanges.length + " 项"
        : "") +
      "。</p>" +
      (state.candidate.evidence.warnings || [])
        .map((w) => "<p>" + esc(w) + "</p>")
        .join("") +
      (state.candidate.evidence.suggestions || [])
        .map((s) => "<p>可选建议 · " + esc(s) + "</p>")
        .join("") +
      (state.candidate.previousWarnings?.length
        ? "<h4>此前待确认的事项</h4><p>局部修改未重新验收整场，请对照当前实物检查。</p>" +
          state.candidate.previousWarnings
            .map((s) => "<p>" + esc(s) + "</p>")
            .join("")
        : "") +
      "<details><summary>对象与技术记录</summary>" +
      pretty(state.candidate) +
      "</details>",
  ),
);
function changeLines(summary) {
  const lines = summary.lines
    .map((x) => "<li>" + esc(displayChange(x, names)) + "</li>")
    .join("");
  return (
    "<h3>本次调整 · " +
    summary.affected +
    " 个对象</h3>" +
    (lines ? "<ul>" + lines + "</ul>" : "") +
    (summary.otherTypes
      ? "<p>另有 " + summary.otherTypes + " 类变化，详见技术记录。</p>"
      : "") +
    (summary.refreshes
      ? "<p>同步更新 " +
        summary.refreshes +
        " 个附着物的承载引用，位置与外观保持不变。</p>"
      : "")
  );
}
bind("accept", () => decide("accept"));
bind("reject", () => {
  const candidate = state.candidate;
  if (!candidate || state.view !== "candidate") return;
  modal(
    "放弃整个候选？",
    "<p>本轮所有未保存的修改都会丢失，无法恢复。正式版本 " +
      esc(state.base.revision) +
      " 保持不变。</p>" +
      (candidate.canUndo
        ? "<p>可撤回的 " +
          esc(candidate.undoDepth) +
          " 步历史也将清除。只想取消最近一步，请返回并选择“撤回上次修改”。</p>"
        : "") +
      buttons({ keepCandidate: "保留候选", confirmReject: "确认放弃全部修改" }),
  );
  bind("keepCandidate", close);
  bind("confirmReject", async () => {
    close();
    if (state.candidate?.id !== candidate.id)
      throw Error("候选已变更，请重新核对");
    await decide("reject");
  });
  $("keepCandidate").focus();
});
async function decide(k) {
  if (
    !canWrite(state) ||
    pending ||
    applying ||
    switching ||
    !state.candidate ||
    state.view !== "candidate"
  )
    return;
  applying = true;
  syncControls();
  $("buffer").textContent = {
    accept: "正在验证并保存 WIR…",
    reject: "正在放弃候选…",
    undoEdit: "正在恢复修改前的候选…",
  }[k];
  $("buffer").hidden = false;
  try {
    const { id, previousId } = state.candidate;
    const base = state.base;
    const interrupted = () => {
      $("buffer").textContent = "正在重新核对工程状态，请勿重复操作…";
    };
    let lost = false;
    try {
      await api("decision", {
        action: k === "undoEdit" ? "undo" : k,
        id,
        ...(k === "accept" ? { base } : {}),
      });
    } catch (error) {
      if (!transient(error)) throw error;
      lost = true;
      interrupted();
    }
    await observeJob(() => render(), interrupted);
    if (lost) {
      const same = state.base.projectId === base.projectId;
      const matched =
        k === "accept"
          ? state.base.commitId === id
          : state.base.contentHash === base.contentHash &&
            (k === "reject"
              ? !state.candidate
              : state.candidate?.id === previousId);
      if (!same || !matched)
        throw Error("未能确认本次操作，已显示最新工程状态。");
    }
    notice(
      k === "accept"
        ? "已保存正式版本 " + state.base.revision
        : k === "undoEdit"
          ? "已恢复上一个候选"
          : "已放弃候选",
    );
  } finally {
    applying = false;
    $("buffer").hidden = true;
    syncControls();
  }
}
function syncControls() {
  const locked = pending || applying || switching;
  const readonly = !canWrite(state);
  updateAccess(state, locked);
  $("access").disabled = applying || switching;
  const comparing = !!state.candidate && state.view !== "candidate";
  for (const id of [
    "projects",
    "assets",
    "knowledge",
    "export",
    "formal",
    "previous",
    "candidate",
    "find",
    "submit",
    "power",
    "config",
    "connection",
    "log",
    "fold",
    "clearFind",
    "overview",
    "resumeCandidate",
    "keys",
    "evidence",
  ])
    $(id).disabled = locked;
  $("export").disabled ||= !state.studio && !state.base.revision;
  $("retryRead").disabled = locked;
  $("submit").disabled ||= readonly;
  const missingResources = state.resourcesAvailable === false;
  for (const id of ["submit", "knowledge", "assets"]) {
    const button = $(id);
    button.dataset.originalTitle ??= button.title;
    button.disabled ||= missingResources;
    button.title = missingResources
      ? "资源库不可用，创作、检索与登记已停用。正式稿仍可查看和导出。"
      : button.dataset.originalTitle;
  }
  $("candidate").disabled ||= !state.candidate;
  $("resumeCandidate").hidden = !comparing;
  $("decision").classList.toggle("comparing", comparing);
  $("wide").disabled = applying;
  $("focus").disabled = locked || !selected || !preview;
  $("mode").disabled = locked;
  $("compose").inert = locked || readonly;
  $("trail").inert = locked;
  for (const id of ["accept", "reject", "undoEdit"])
    $(id).disabled = locked || comparing || readonly;
  $("decision").hidden = !state.candidate || pending || readonly;
  $("compose").hidden = pending || comparing || readonly;
  $("tree").inert = locked;
  $("props").inert = locked;
  refreshViewTools();
}
function finishJob() {
  pending = false;
  $("busy").hidden = true;
  $("liveStatus").hidden = true;
  syncControls();
}

async function start(args, reconnect = null) {
  if (pending || applying || switching) return;
  if (!canWrite(state)) return notice("获取编辑权后才能提交修改");
  if (!reconnect && !args.study && !args.text?.trim()) {
    $("text").focus();
    notice("请先写下场景描述或修改要求");
    return;
  }
  if (!reconnect && (!state.ready || !state.cfg.send)) {
    config();
    notice("请允许创作外发并完成模型连接检测");
    return;
  }
  pending = true;
  closeDrawer();
  if (!args.study) remember(args.text);
  const submitted = drafts.key;
  $("notice").hidden = true;
  $("stageText").textContent = reconnect ? "正在恢复任务…" : "正在提交要求…";
  $("elapsed").textContent = "0:00";
  $("progressDetail").textContent = "";
  $("busy").hidden = false;
  $("stop").disabled = true;
  syncControls();
  try {
    activeId =
      reconnect ||
      (await submitJob(api, args, () => {
        $("stageText").textContent = "正在核对任务是否已提交…";
        $("progressDetail").textContent = "无需重复提交";
      }));
    $("stop").disabled = false;
    close();
    await monitorJob(activeId, args, {
      byId,
      pickNode,
      diagnostic,
      config,
      start,
      setMode,
      knowledge,
      render,
      submitted: () => drafts.submitted(submitted, $("text")),
      priorWarnings: () => !!state.candidate?.previousWarnings?.length,
      get preview() {
        return preview;
      },
      get adapter() {
        return adapter;
      },
      set adapter(next) {
        adapter = next;
      },
    });
  } finally {
    activeId = null;
    finishJob();
  }
}
bind("submit", () =>
  start({
    text: value("text"),
    target: mode === "edit" ? current()?.owner || selected : null,
    ...(mode === "locate" ? { locate: true } : {}),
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
bind("revokeRunning", async () => {
  if (pending) await revokeCreation();
});
bind("stop", async () => {
  if (!activeId || !pending) return;
  $("stageText").textContent = "正在停止，保留修改前的场景…";
  await api("job", { action: "stop", id: activeId });
});
bind("log", async () => showActivity(await api("status")));

refreshIcons();
async function init() {
  try {
    session = await api("session");
    $("release").textContent = session.version;
    document.title = "World Builder " + session.version;
    examples = session.examples;
    if (!session.open && session.studio) return await projects();
    const warning = session.open
      ? null
      : await api("project", { action: "example", id: "demo" });
    await render();
    if (warning) notice(warning);
    if (session.activeJob) {
      const { args, id } = session.activeJob;
      if (args.locate) setMode("locate");
      else if (args.target)
        pickNode(
          args.component ? args.target + "::" + args.component : args.target,
        );
      if (args.text) $("text").value = args.text;
      await start(args, id);
    } else if (session.running) {
      const status = await api("status");
      if (status.running) await start({}, status.id);
      else await render();
    }
  } catch (e) {
    if (!session) return connectionError(e);
    if (!state && session?.studio) await projects();
    else if (!state) projects();
    notice(e.message);
  }
}
function connectionError(e) {
  modal(
    "工作台暂时无法连接",
    "<p>" +
      esc(e.message) +
      '</p><button id="retryConnect" class="primary">重新连接</button>',
    true,
  );
  bind("retryConnect", () => location.reload());
}
async function launch() {
  try {
    if ((await connect()) === "login") return loginDialog(init);
    await init();
  } catch (e) {
    connectionError(e);
  }
}
launch();
