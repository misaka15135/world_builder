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
 ${write && state.studio ? '<label for="sourceFile">上传共享资料 · UTF-8，最多 4 MB、100 万字符</label><input id="sourceFile" type="file" accept=".txt,.md,text/plain,text/markdown"><small>工作室成员均可查看。更新同名文件、移除资料或调整技能会影响所有项目。</small>' : ""}
 <div class="row" ${write ? "" : "hidden"}><button id="import">导入或更新 TXT / MD</button><label><input type="checkbox" id="share">允许向模型引用此文件摘录</label></div>
 ${lib.sources.map((title, i) => `<div class="row">${esc(title)}<button id="remove${i}" ${write ? "" : "hidden"}>移除</button></div>`).join("")}
 <div ${write ? "" : "hidden"}><h4>黄铜环灯 · Blender 试做</h4><small>挂点为原点，长度单位为米。新组合须先补验。</small>
 ${ringInputs}${buttons({ study: "学习或验证参数" })}</div>
 ${Object.values(lib.skills)
   .map((s, i) =>
     detail(
       s.id + "　" + (s.enabled ? "已启用" : "已停用"),
       (write ? buttons({ ["toggle" + i]: s.enabled ? "停用" : "启用" }) : "") +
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
    $("results").innerHTML = pretty(
      await api("sources", { action: "search", query: value("query") }),
    );
  });
  if (!write) return;
  bind("import", async () => {
    const share = $("share").checked;
    if (state.studio) {
      const body = await sourcePayload($("sourceFile").files[0], share);
      await dialogActivity("正在上传项目资料…", () =>
        api("sources", { action: "upload", ...body }),
      );
    } else await api("sources", { action: "import", share });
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
    const snap = await api("assets", args);
    $("draft").hidden = false;

    const viewer = new PreviewAdapter(
      new PreviewPort($("sample")),
      () => {},
      notice,
    );
    await showAsset(viewer, snap);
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
      await api("assets", { action: "register", name: value("assetName") });
      await assetsDialog(state, selected, current);
    });
  Object.keys(library.assets).forEach((asset, i) =>
    bind("view" + i, () => draft({ action: "preview", asset })),
  );
}
