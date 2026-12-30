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
     <div class="row projectActions"><button id="open">打开 WIR 文件夹</button>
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

export function exportDialog(state, render) {
  const studio = state.studio;
  modal(
    "导出正式场景",
    `<p>项目 · ${esc(state.name)}</p><p id="exportBase">打开窗口时的正式版本 ${state.base.revision}，共 ${state.formalCount} 个节点。${studio && !studio.writable ? "下载以服务端最新正式版本为准。" : ""}${state.candidate ? "不包含待确认的变更。" : ""}请保留 WIR-C2 源项目。</p>
    <label>目标格式 <select id="format"><option value="glb">GLB 2.0</option><option value="unity_bundle">Unity 语义装配包 (ZIP)</option><option value="minecraft">Minecraft Java (.schem)</option><option value="obj">Wavefront OBJ</option></select></label>
    <p id="scopeNote"></p>${buttons(studio ? { choose: "导出并下载", downloadWIR: "下载 WIR 源项目（ZIP）" } : { choose: "选择输出目录" })}
    <section id="deliveryReceipt" aria-live="polite"></section>`,
  );
  if (
    state.resourcesAvailable === false ||
    state.assetLibrary?.state === "unavailable"
  ) {
    $("exportBase").textContent +=
      "资源库暂不可用，无法检索新原件。正式稿内已复制的几何和贴图仍可独立交付。";
  }
  const descriptions = {
    glb: "静态网格、层级和基础材质，米制，右手 Y 向上。无脚本、物理行为或烘焙灯光。",
    unity_bundle:
      "Unity 语义装配包 (.zip)：含 GLB 2.0、scene.semantics.json（房间/碰撞/导航/地标/冲突占位与稳定 objectId）及一键自动挂碰撞与增量同步脚本 WorldBuilderAutoSetup.cs。",
    minecraft:
      "Minecraft Java Sponge v3 (.schem)：默认 1 米 = 1 方块，含方块调色板映射、体素化净空检测与按 objectId 反查的损失报告。",
    obj: "仅三角网格和对象分组，米制，右手 Z 向上。展开实例，省略材质、贴图和层级。",
  };
  $("format").onchange = () => {
    $("scopeNote").textContent = descriptions[value("format")];
  };
  $("format").onchange();
  if (!state.formalCount) {
    $("format").disabled = $("choose").disabled = true;
    $("scopeNote").textContent =
      "尚无可导出的正式场景。可以下载可编辑的 WIR-C2 工程包。";
  }
  async function download(result) {
    const { filename } = result;
    const receipt = $("deliveryReceipt");
    receipt.replaceChildren();
    await dialogActivity("正在下载正式文件…", async () => {
      let saved;
      try {
        saved = await saveDownload(result.download, filename);
      } catch (err) {
        if (result.download && transient(err)) {
          receipt.innerHTML = buttons({
            retryDelivery: "重新下载本次导出文件",
          });
          bind("retryDelivery", () => download(result));
        }
        throw err;
      }
      const source = result.source || saved.source;
      if (!source) throw Error("未收到修订信息，请核对源包内的清单。");
      const differs =
        source.revision !== state.base.revision ||
        source.contentHash !== state.base.contentHash;
      const scope =
        result.scope ||
        "WIR-C2 源包 · 米、弧度、右手 X 东 Y 北 Z 上。仅含正式清单与引用资产。";
      const status = result.download
        ? result.verified
          ? "读回核验通过"
          : "请复核文件"
        : "源包清单及引用已核对";
      const summary = { ...result, source, bytes: saved.bytes };
      delete summary.download;
      receipt.innerHTML =
        "<h3>" +
        esc(status) +
        " · 实际交付 r" +
        esc(source.revision) +
        "</h3>" +
        (differs
          ? "<p>打开窗口时为 r" +
            esc(state.base.revision) +
            "，本次下载以实际交付修订为准。</p>"
          : "") +
        "<p>" +
        esc(filename) +
        " · " +
        saved.bytes +
        " 字节</p><p>" +
        esc(scope) +
        "</p><p>源内容摘要 " +
        esc(source.contentHash) +
        "</p>" +
        (result.sha256
          ? "<p>文件 SHA-256 " +
            esc(result.sha256) +
            " · 转换 " +
            esc(result.conversionMs) +
            " ms</p>"
          : "") +
        detail("交付回执与校验详情", pretty(summary));
      if (differs) {
        try {
          await render(state.view !== "formal", state.view === "previous");
        } catch {
          notice("文件已下载，画面刷新失败，请重新读取正式稿。");
        }
      }
    });
  }
  async function save(format, overwrite) {
    if (studio) $("deliveryReceipt").replaceChildren();
    const result = await dialogActivity(
      "正在导出并读回核对 " + format.toUpperCase() + "…",
      () => api("export", studio ? { format } : { format, overwrite }),
    );
    if (!result) return;
    if (studio) {
      if (!result.download || !result.filename)
        throw Error("导出已结束，未收到文件下载信息");
      return download(result);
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
    bind("downloadWIR", () => download({ filename: state.name + "-WIR.zip" }));
}
