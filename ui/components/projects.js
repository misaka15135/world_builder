import {
  $,
  bind,
  buttons,
  close,
  detail,
  dialogActivity,
  esc,
  modal,
  notice,
  pretty,
  value,
} from "../dom";
import { api, saveDownload } from "../client";
import { transient } from "../interaction";
import { exampleList } from "./gallery";

export function projectDialog(state, examples, render) {
  if (state?.candidate) {
    modal(
      "切换项目",
      "<p>当前项目有尚未保存的候选。请先返回工作台，选择接受并保存或放弃候选。</p>" +
        buttons({ returnToCandidate: "返回处理候选" }),
    );
    bind("returnToCandidate", async () => {
      close();
      if (state.view !== "candidate") await render();
      $("accept").focus();
    });
    return;
  }
  modal(
    "项目",
    `<small class="outputPath">${esc(state?.path)}</small>
     <div class="row projectActions"><button id="open">打开 WIR</button>
     <input id="newName" aria-label="新项目名称" placeholder="新项目名称">
     <button id="new" class="primary">选择父目录并创建</button></div>
     ${exampleList(examples)}`,
  );
  async function switchProject(action, payload) {
    const warning = await dialogActivity(
      action === "new" ? "正在创建 WIR 项目…" : "正在打开项目并核对场景资源…",
      async () => {
        let response;
        try {
          response = await api("project", { action, ...payload });
        } catch (error) {
          if (!transient(error)) throw error;
          // The picker can have completed even when the reply was lost.
          // Synchronize before permitting another write, never repeat creation.
          await render();
          throw Error(error.message + "。已重新读取当前项目。");
        }
        if (response !== null) await render();
        return response;
      },
    );
    if (warning === null) return;
    close();
    if (warning) notice(warning);
  }
  bind("new", () => switchProject("new", { name: value("newName") }));
  bind("open", () => switchProject("open"));
  for (const id of Object.keys(examples))
    bind(id, () => switchProject("example", { id }));
}

export function exportDialog(state) {
  const studio = state.studio;
  modal(
    "导出正式场景",
    `<p>${studio && !studio.writable ? "当前查看" : ""}正式版本 ${state.base.revision}，共 ${state.formalCount} 个节点。${studio && !studio.writable ? "下载以服务端最新正式版本为准。" : ""}${state.candidate ? "不包含待确认的变更。" : ""}请保留 WIR-C2 源项目。</p>
    <label>目标格式 <select id="format"><option value="glb">GLB 2.0</option><option value="obj">Wavefront OBJ</option></select></label>
    <p id="scopeNote"></p>${buttons(studio ? { choose: "导出并下载", downloadWIR: "下载 WIR 源项目（ZIP）" } : { choose: "选择输出目录" })}`,
  );
  const descriptions = {
    glb: "静态网格、层级和基础材质，米制，右手 Y 向上。无脚本、物理行为或烘焙灯光。",
    obj: "仅三角网格和对象分组，米制，右手 Z 向上。展开实例，省略材质、贴图和层级。",
  };
  $("format").onchange = () => {
    $("scopeNote").textContent = descriptions[value("format")];
  };
  $("format").onchange();
  async function save(format, overwrite) {
    const result = await dialogActivity(
      "正在导出并读回核对 " + format.toUpperCase() + "…",
      () => api("export", studio ? { format } : { format, overwrite }),
    );
    if (!result) return;
    if (studio) {
      if (!result.download || !result.filename)
        throw Error("导出已结束，未收到文件下载信息");
      await dialogActivity("正在下载正式场景…", () =>
        saveDownload(result.download, result.filename),
      );
      return notice("已发起下载 · " + result.filename);
    }
    if (result.existing) {
      modal(
        "替换现有文件？",
        esc(result.existing) + buttons({ overwrite: "确认覆盖" }),
      );
      bind("overwrite", () => save(format, true));
    } else
      modal(
        "文件读回通过",
        "<p>已从 WIR-C2 修订 " +
          esc(result.source.revision) +
          " 导出 " +
          format.toUpperCase() +
          '。</p><p class="outputPath">' +
          esc(result.path) +
          "</p><p>" +
          esc(result.scope) +
          "</p>" +
          detail("校验摘要与来源", pretty(result)),
      );
  }
  bind("choose", () => save(value("format"), false));
  if (studio)
    bind("downloadWIR", async () => {
      const filename = state.name + "-WIR.zip";
      await dialogActivity("正在打包正式版 WIR 与项目资源…", () =>
        saveDownload(undefined, filename),
      );
      notice("已发起下载 · " + filename);
    });
}
