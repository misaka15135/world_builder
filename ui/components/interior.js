import { $, esc, section, refreshIcons, notice } from "../dom";
import { dimensions } from "../instance-metrics";
import {
  interiorOffer,
  interiorFloors,
  interiorPrompt,
  windowAudit,
} from "../interior";
import { closeDrawer } from "./layout";

const retrofitPrompt = "补窗，保留房间和家具";

function windowReport(object, active, allow) {
  const result = windowAudit(object, active);
  if (!result) return "";
  if (result.legacy) {
    if (allow && !active)
      return '<button id="interiorDraft">填写补窗要求</button><small>旧版建筑未记录透景检查。可保留房间和家具，补建外窗。</small>';
    return (
      "<small>旧版建筑未记录透景检查。选中完整建筑，可填写“" +
      retrofitPrompt +
      "”。</small>"
    );
  }
  const { windows, clear, areaM2, originalBays, rays } = result;
  const scope = active ? "本层" : "全楼";
  if (!windows) return "<small>" + scope + "未记录实建外窗。</small>";
  if (!Number.isInteger(clear))
    return (
      "<small>" + scope + "共 " + windows + " 扇窗，暂无透景抽检记录。</small>"
    );
  const text = scope + "透景抽检 · " + clear + " / " + windows + " 扇通过";
  const details = [
    Number.isFinite(areaM2) ? "窗洞 " + areaM2.toFixed(1) + " m²" : "",
    Number.isInteger(originalBays) ? "沿用原窗带 " + originalBays + " 扇" : "",
  ]
    .filter(Boolean)
    .join(" · ");
  return (
    '<details class="measuredBox" data-window-check><summary>' +
    esc(text) +
    "</summary><span>" +
    esc(details) +
    "</span><small>" +
    esc(
      "每扇抽测 " +
        rays +
        " 条视线，至少一条穿过本栋外墙即通过。仅检查窗洞通透性，不评估采光达标情况。",
    ) +
    "</small></details>"
  );
}

function floorList(floors, active, court) {
  const rows = floors
    .map(({ level, label, count, area, seats }) => {
      const usage = label + (count ? " · " + count + " 区" : "");
      const line = [
        area > 0 ? Math.round(area) + " m²" : "",
        seats !== undefined ? seats + " 席" : "",
      ]
        .filter(Boolean)
        .join(" · ");
      return (
        '<button data-floor="' +
        level +
        '" aria-pressed="' +
        (active === level) +
        '" title="' +
        esc(level + "F · " + usage + " " + line) +
        '"><strong>' +
        level +
        "F</strong><span>" +
        esc(usage) +
        "</span><small>" +
        line +
        "</small></button>"
      );
    })
    .join("");
  return (
    '<div class="floorChoices">' +
    '<button data-floor="all">完整建筑</button>' +
    (court
      ? '<button data-floor="court">进入中庭</button><button data-floor="overlook">俯看中庭</button>'
      : "") +
    rows +
    "</div>"
  );
}

function choices(offer) {
  if (!offer.levels.length) return "";
  if (offer.levels.length === 1)
    return (
      '<div class="buildLevels">可建层数<span>' +
      offer.levels[0] +
      " 层</span></div>"
    );
  const auto = offer.recommended
    ? "自动 · 建议 " + offer.recommended + " 层"
    : "自动安排";
  return (
    '<label class="buildLevels">可建层数<select id="interiorLevels">' +
    '<option value="">' +
    auto +
    "</option>" +
    offer.levels
      .map((n) => '<option value="' + n + '">' + n + " 层</option>")
      .join("") +
    "</select></label>"
  );
}

export function interiorPanel(
  s,
  o,
  metrics,
  allow,
  active = "",
  preview = true,
) {
  const offer = interiorOffer(o);
  if (!offer) return "";
  const structure = o.geometry.architecture;
  const floors = interiorFloors(o, metrics?.scale);
  const totalSeats =
    floors.length && floors.every((r) => r.seats !== undefined)
      ? " · " + floors.reduce((n, r) => n + r.seats, 0) + " 席"
      : "";
  const core =
    offer.coreM ||
    (metrics &&
      structure?.retained?.coreM?.map((v, i) => v * metrics.scale[i]));
  const candidate = s.view === "candidate" && s.candidate?.lastTarget === o.id;
  let body =
    '<div class="interiorHead"><b>建筑内部</b><span>' +
    (candidate ? "候选 · " : "") +
    (offer.built
      ? floors.length + " 层" + totalSeats
      : offer.available
        ? (structure?.plan.levels ? structure.plan.levels + " 层 · " : "") +
          "仅外观"
        : "暂不可建") +
    "</span></div>";
  if (!active) {
    if (offer.use) body += '<p class="interiorUse">' + esc(offer.use) + "</p>";
    if (metrics)
      body +=
        '<div class="measuredBox" title="沿建筑自身方向量取宽 × 深 × 高，已计入父组缩放">实测外廓 · m<span>' +
        dimensions(metrics.sizeM) +
        "</span></div>";
    if (core)
      body +=
        '<div class="measuredBox" title="室内建造范围，宽 × 深 × 高。实际房间还需扣除墙体和交通空间。">室内建造范围 · m<span>' +
        dimensions(core) +
        "</span></div>";
  }
  if (offer.built) {
    body += windowReport(o, active, allow);
    body +=
      s.snap && preview
        ? floorList(floors, active, structure.landmarkMassing?.courtM)
        : "<small>请开启预览后再分层查看。</small>";
    body +=
      "<small>" +
      (offer.entrance ? "外墙入口已贯通。" : "通过分层剖视查看室内。") +
      (structure.infill ? "灰蓝色为外墙剖面。" : "") +
      (floors.some((r) => r.area > 0) ? "面积为分区合计。" : "") +
      (floors.some((r) => r.seats !== undefined)
        ? "席位按实建家具统计。"
        : "") +
      "</small>";
  } else if (offer.available && allow) {
    body +=
      choices(offer) +
      '<button id="interiorDraft"><i data-lucide="layers"></i>填写室内要求</button>' +
      "<small>" +
      (offer.entrance ? "可规划贯通外墙的入口。" : "建成后可分层查看。") +
      (core ? "可改写后提交。" : "提交后核验可建空间。") +
      "</small>";
  } else if (!offer.available) {
    body +=
      "<small>" +
      esc(offer.reason || "当前建筑暂不支持生成内部。") +
      "</small>";
  }
  return section('<div class="interiorPanel">' + body + "</div>");
}

export function markFloor(value) {
  if ($("interiorFloor")) $("interiorFloor").value = value;
  const button = $("enterInterior");
  if (button) {
    delete button.dataset.level;
    button.textContent = "进入室内";
    button.title = "从当前楼层步行探索，完整建筑视角从首层出发";
  }
  $("props")
    .querySelectorAll("[data-floor]")
    .forEach((b) =>
      b.setAttribute("aria-pressed", String(b.dataset.floor === value)),
    );
}

export function prepareInterior(o, setMode, fill) {
  const retrofit = windowAudit(o)?.legacy;
  const words = retrofit
    ? retrofitPrompt
    : interiorPrompt(o, $("interiorLevels")?.value);
  if (!words) return;
  setMode("edit");
  closeDrawer();
  const input = $("text");
  // Preserve the user's unsent text. Only replace an untouched template
  // when a different floor count is chosen.
  const current = input.value;
  const template =
    !current.trim() ||
    ["", ...interiorOffer(o).levels].some(
      (n) => current === interiorPrompt(o, n),
    );
  if (template) fill(words);
  else {
    input.focus();
    notice("已保留这栋建筑的输入草稿，可继续补充室内要求。");
  }
}

// Keep the same floor navigation accessible when the sidebar is hidden.
export function previewInterior(o, snap, allow, choose, enter) {
  const tools = $("roomTools");
  $("interiorTools")?.remove();
  const offer = interiorOffer(o);
  if (!snap || !offer || !(offer.built || (offer.available && allow))) return;
  const box = document.createElement("div");
  box.id = "interiorTools";
  if (offer.built) {
    box.innerHTML =
      '<i data-lucide="layers"></i><select id="interiorFloor" aria-label="切换建筑楼层"></select>';
    const select = box.querySelector("select");
    select.add(new Option("完整建筑", "all"));
    for (const floor of interiorFloors(o)) {
      const line =
        floor.level +
        "F · " +
        floor.label +
        (floor.seats !== undefined ? " · " + floor.seats + " 席" : "");
      select.add(new Option(line, floor.level));
    }
    if (o.geometry.architecture.landmarkMassing?.courtM) {
      select.add(new Option("进入中庭", "court"));
      select.add(new Option("俯看中庭", "overlook"));
    }
    select.onchange = () => choose(select.value);
    if (o.geometry.architecture.infill === true && snap.gameMap) {
      const button = document.createElement("button");
      button.type = "button";
      button.id = "enterInterior";
      button.textContent = "进入室内";
      button.title = "从当前楼层步行探索，完整建筑视角从首层出发";
      button.onclick = () => {
        if (button.dataset.level) {
          choose(button.dataset.level, true);
          return;
        }
        const level = Number(select.value) || 1;
        if (!enter(o.id, level)) {
          notice("当前楼层没有足够的站立净空，请换一层或使用分层剖视。");
          return;
        }
        button.dataset.level = String(level);
        button.textContent = "返回剖视";
        button.title = "返回第 " + level + " 层的剖视图";
        select.value = String(level);
        closeDrawer();
      };
      box.append(button);
    }
  } else {
    box.innerHTML =
      '<button id="designInside"><i data-lucide="layers"></i>设计内部</button>';
    box.querySelector("button").onclick = () => $("interiorDraft")?.click();
  }
  tools.prepend(box);
  refreshIcons();
}
