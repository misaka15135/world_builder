import { api } from "../client";
import { PreviewAdapter, PreviewPort } from "../preview";
import { editable } from "../scene-index";
import { canWrite, sourcePayload } from "../studio-access";
import {
  $,
  bind,
  buttons,
  modal,
  notice,
  pretty,
  value,
  esc,
  showAsset,
  detail,
  names,
  dialogActivity,
} from "../dom";
const ringInputs = `<div class="row">环半径<input type="number" id="radius" step=".01" value=".3">管半径<input type="number" id="tube" step=".01" value=".04">下垂<input type="number" id="drop" step=".1" value="1.8">肋数<input type="number" id="ribs" value="6"></div>`;
const ring = () => ({
  ring_radius_m: +value("radius"),
  tube_radius_m: +value("tube"),
  drop_m: +value("drop"),
  rib_count: +value("ribs"),
});
export async function knowledgeDialog(state, start) {
  const lib = await api("resources");
  const write = canWrite(state);
  modal(
    "知识与技能",
    `<div class="row"><input id="query" value="黄铜环形吊灯"><button id="lookup">检索</button></div>
 <small>${!write ? "只读模式下可检索共享资料和查看样件。获取编辑权后可管理资料和技能。" : state.web ? "公开检索已启用" : "仅本地检索，可在配置中开启公开检索"}</small><div id="results"></div>
 ${write && state.studio ? '<label for="sourceFile">上传共享资料 · UTF-8，最多 4 MB、100 万字符</label><input id="sourceFile" type="file" accept=".txt,.md,text/plain,text/markdown"><small>工作室成员均可查看。更新同名文件、移除资料或调整技能会影响所有项目。</small><div id="sourceReview" hidden><b id="sourceTitle"></b><textarea id="sourceText" readonly rows="7" aria-label="待上传正文" style="width:100%"></textarea></div>' : ""}
 <div class="row" ${write ? "" : "hidden"}><button id="import">导入或更新 TXT / MD</button><label><input type="checkbox" id="share">允许向模型引用此文件摘录</label></div>
 ${lib.sources.map((title, i) => `<div class="row">${esc(title)}<button id="remove${i}" ${write ? "" : "hidden"}>移除</button></div>`).join("")}
 <div ${write ? "" : "hidden"}><h4>黄铜环灯 · Blender 试做</h4><small>挂点为原点，长度单位为米。新组合须先补验。</small>
 ${ringInputs}${buttons({ study: "学习或验证参数" })}</div>
 ${Object.values(lib.skills)
   .map((s, i) =>
     detail(
       s.id +
         "　" +
         (!s.enabled
           ? "已停用"
           : s.available
             ? "已启用"
             : "依据或样件失效，暂停复用"),
       (write ? buttons({ ["toggle" + i]: s.enabled ? "停用" : "启用" }) : "") +
         Object.entries(s.verified)
           .map(
             ([key, t]) =>
               (t.unavailableReason
                 ? "<small>历史记录 · " + esc(t.unavailableReason) + "</small>"
                 : "") +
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
        const snap = await api("skills", { action: "preview", skill, trial });

        const el = $("trialView" + i);
        el.hidden = false;
        el.style.height = "250px";
        const viewer = new PreviewAdapter(
          new PreviewPort(el),
          () => {},
          notice,
        );
        await showAsset(viewer, snap);
      });
    }),
  );
  bind("lookup", async () => {
    const { hits, missing } = await api("sources", {
      action: "search",
      query: value("query"),
    });
    $("results").innerHTML =
      "<p>" +
      (hits.length ? "匹配 " + hits.length + " 段" : "未找到匹配资料") +
      (missing.length ? " · 仍需核实 " + esc(missing.join("、")) : "") +
      "</p>" +
      hits
        .map((hit) =>
          detail(
            hit.title +
              " · 第 " +
              hit.paragraph +
              " 段 · " +
              (hit.url ? "网页来源" : hit.share ? "允许引用" : "仅供查阅"),
            "<p>" +
              esc(hit.text) +
              "</p>" +
              "<small>" +
              esc(hit.url || "版本 " + hit.version) +
              " · " +
              esc(hit.features.join("、")) +
              "</small>",
          ),
        )
        .join("");
    const first = $("results").querySelector("details");
    if (first) first.open = true;
  });
  if (!write) return;
  let pending;
  if (state.studio) {
    const picker = $("sourceFile");
    $("import").disabled = true;
    picker.onchange = async () => {
      const file = picker.files[0];
      pending = null;
      $("import").disabled = true;
      $("sourceReview").hidden = true;
      $("share").checked = false;
      if (!file) return;
      try {
        const payload = await sourcePayload(file, false);
        if (!picker.isConnected || picker.files[0] !== file) return;
        pending = payload;
        $("sourceTitle").textContent =
          file.name +
          (lib.sources.includes(file.name)
            ? " · 将替换同名资料及原有许可"
            : "");
        $("sourceText").value = payload.text;
        $("sourceReview").hidden = false;
        $("import").disabled = false;
      } catch (err) {
        if (picker.isConnected && picker.files[0] === file) notice(err.message);
      }
    };
  }
  bind("import", async () => {
    const share = $("share").checked;
    if (state.studio) {
      if (!pending) throw Error("请选择文件并核对正文");
      await dialogActivity("正在上传项目资料…", () =>
        api("sources", { action: "upload", ...pending, share }),
      );
    } else
      await dialogActivity("请在系统窗口核对资料和外发许可…", () =>
        api("sources", { action: "import", share }),
      );
    await knowledgeDialog(state, start);
  });
  bind("study", () => start({ study: ring() }));
  lib.sources.forEach((title, i) =>
    bind("remove" + i, async () => {
      await api("sources", { action: "remove", title });
      await knowledgeDialog(state, start);
    }),
  );
  Object.keys(lib.skills).forEach((id, i) =>
    bind("toggle" + i, async () => {
      await api("skills", { action: "toggle", id });
      await knowledgeDialog(state, start);
    }),
  );
}
export async function assetsDialog(state, selected, current) {
  const library = await api("resources");
  modal(
    state.studio ? "工作室资产库" : "项目资产库",
    `<div class="row"><select id="tool"><option value="box">盒体</option><option value="cylinder">圆柱</option><option value="shelf">书架</option><option value="desk">书桌</option><option value="chair">椅子</option><option value="hanging_ring">环灯</option></select>
 <select id="color">${state.colors.map((c) => `<option value="${esc(c)}">${esc(names[c] || c)}</option>`).join("")}</select></div>
 <div id="size" class="row">宽 / 深 / 高 (m) ${["w", "d", "h"].map((id) => `<input id="${id}" type="number" step=".1" value="1">`).join("")}</div><div id="ring" hidden>单位 m ${ringInputs}</div>
 ${buttons({ make: "制作预览", ...(state.view === "formal" && current()?.assetRef && editable(current()) ? { extract: "提取 " + esc(selected) } : {}) })}
 <div id="draft" hidden><div id="sample"></div><p id="anchorInfo"></p><div class="row"><input id="assetName" placeholder="资产名称" maxlength="99"><button id="register">登记资产</button></div></div>
 <h4>命名资产</h4><input id="assetFilter" type="search" placeholder="按资产名称检索" aria-label="按资产名称检索"><small id="assetEmpty" hidden>未找到匹配的命名资产</small>${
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
  $("assetFilter").oninput = () => {
    const word = value("assetFilter").trim().toLowerCase();
    let found = false;
    Object.values(library.assets).forEach((item, i) => {
      const show = item.name.toLowerCase().includes(word);
      $("view" + i).closest("details").hidden = !show;
      found ||= show;
    });
    $("assetEmpty").hidden = found || !word;
  };
  $("tool").onchange = () => {
    const lamp = value("tool") === "hanging_ring";
    $("ring").hidden = !lamp;
    $("size").hidden = lamp;
    if (lamp) $("color").value = "brass";
  };
  async function draft(args) {
    $("draft").hidden = true;
    $("assetName").value = "";
    await dialogActivity("正在核对样件…", async () => {
      const snap = await api("assets", args);
      $("anchorInfo").textContent =
        "局部原点 · " +
        snap.origin +
        " (0, 0, 0) · Z 向上 · 外廓 " +
        snap.sizeM.join(" × ") +
        " m" +
        " · 材质 " +
        snap.materials
          .map((m) => names[m.materialId] || m.materialId)
          .join("、");
      $("draft").hidden = false;
      const viewer = new PreviewAdapter(
        new PreviewPort($("sample")),
        () => {},
        notice,
      );
      try {
        await showAsset(viewer, snap);
      } catch (err) {
        $("draft").hidden = true;
        throw err;
      }
    });
  }
  bind("make", () =>
    draft({
      action: "make",
      tool: value("tool"),
      parameters:
        value("tool") === "hanging_ring"
          ? ring()
          : { size: ["w", "d", "h"].map((k) => +value(k)) },
      color: value("color"),
    }),
  );
  if ($("extract"))
    bind("extract", () => draft({ action: "extract", target: selected }));
  if (!canWrite(state)) $("register").parentElement.hidden = true;
  else
    bind("register", async () => {
      await dialogActivity("正在登记样件…", () =>
        api("assets", { action: "register", name: value("assetName") }),
      );
      await assetsDialog(state, selected, current);
    });
  Object.keys(library.assets).forEach((asset, i) =>
    bind("view" + i, () => draft({ action: "preview", asset })),
  );
}
