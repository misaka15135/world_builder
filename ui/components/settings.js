import { api, studioHosts } from "../client";
import { canWrite } from "../studio-access";
import {
  $,
  bind,
  buttons,
  modal,
  notice,
  pretty,
  value,
  esc,
  dialogActivity,
} from "../dom";

function modelStatus({ cfg, ready }) {
  const provider = cfg.host === "api.deepseek.com" ? "DeepSeek" : "兼容模型";
  return provider + (ready ? " 已连接" : " 待检测");
}

function authorization({ cfg }) {
  return cfg.send
    ? cfg.vision
      ? "文字与图像已授权"
      : "文字已授权"
    : "外发已关闭";
}

function builderStatus({ cfg, blenderReady }) {
  if (blenderReady) return "Blender 已验证";
  return cfg.blender ? "Blender 已配置，待检测" : "Blender 未配置";
}

export function capabilitySummary(state) {
  return [modelStatus(state), authorization(state), builderStatus(state)].join(
    " · ",
  );
}

export function updateCapabilities(state) {
  const dot = (on) => `<i class="dot ${on ? "on" : ""}"></i>`;
  $("connection").innerHTML =
    dot(state.ready) +
    "<span>" +
    modelStatus(state) +
    "</span> · " +
    authorization(state);
  $("build").innerHTML = dot(state.blenderReady) + builderStatus(state);
  if ($("settingsStatus"))
    $("settingsStatus").textContent = capabilitySummary(state);
}

export async function revokeCreation() {
  await api("settings", { action: "revoke" });
  notice("已关闭创作文字及图像外发。正在运行的任务会停止，正式稿保留。");
}

export function settingsDialog(state, render, backToProjects) {
  const cfg = state.cfg;
  const studio = state.studio;
  const host = studio
    ? '<select id="provider">' +
      studioHosts
        .map(
          (h) =>
            "<option " +
            (cfg.host === h ? "selected" : "") +
            ">" +
            esc(h) +
            "</option>",
        )
        .join("") +
      "</select>"
    : '<input id="provider" value="' + esc(cfg.host) + '" autocomplete="off">';
  const unavailable = studio && !studioHosts.includes(cfg.host);
  const libraryLabel = (lib) =>
    lib?.state === "ready"
      ? `已接入 ${lib.count} 件静态资产，建模代理优先查库`
      : lib?.state === "unavailable"
        ? "共享库不可用或索引已变，" + (studio ? "请联系管理员" : "请重新选择")
        : "未接入共享库";
  modal(
    studio ? "个人配置 · " + studio.username : "本机配置",
    `${backToProjects ? buttons({ backToProjects: "返回项目列表" }) : ""}
  <p id="settingsStatus" role="status">${esc(capabilitySummary(state))}</p>
  <h4>模型服务</h4>
  <div class="row"><label for="provider">HTTPS 域名</label>${host}</div>
  <small>${studio ? "可选服务由管理员登记。模型与密钥仅供你的账号使用。" : "默认 api.deepseek.com。其他可信域名须支持 /v1/chat/completions 和 JSON 输出。"}密钥按域名隔离。检测会向所选服务发送两次合成请求，按实际用量计费。</small>
  ${studio && location.protocol === "http:" ? '<p class="studioWarning">当前工作台使用 HTTP，客户端到工作室的连接未加密。建议使用 HTTPS 访问再填写密钥。</p>' : ""}
  <div class="row"><input id="model" aria-label="模型名称" maxlength="128" value="${esc(cfg.model)}"><input type="password" aria-label="模型 API 密钥" autocomplete="off" id="key" placeholder="${studio ? "留空沿用本人密钥" : "留空沿用 Windows 凭据"}"></div>
  <label><input type="checkbox" id="send" ${cfg.send && !unavailable ? "checked" : ""}>创作时发送任务文字、场景摘要、工具结果与授权摘录</label>
  <label><input type="checkbox" id="vision" ${cfg.vision && !unavailable ? "checked" : ""}>允许质量代理向所选服务发送场景、资产预览和对比图（按量计费）</label><small>地形城镇每轮 3 张，最多 4 轮。资产检索、试放和复核可能另发多轮图片。失败重试可能增加费用。关闭时只做本地测量与文字复查。不会截取桌面。</small>
  ${buttons({ testModel: "保存并检测连接", revoke: "关闭创作外发" })}
  <div id="testResult" role="status"></div>
  <h4>${studio ? "工作室" : "本机"}共享资产库</h4><div id="libraryState">${esc(libraryLabel(state.assetLibrary))}</div>
  <small>${studio ? "共享库及 Blender 由工作室管理员维护。" : "选择含 library/assetlib-v1 的可信库根目录。"}原件只读，复用时复制到项目。检索、比较和试放会增加模型调用。断开后保留项目内已复制的资产。</small>
  ${studio ? "" : buttons({ chooseAssetLibrary: "选择只读库", detachAssetLibrary: "断开共享库" })}
  <h4>Blender 后台建模</h4><div class="row">${studio ? (cfg.blender ? "服务端已指定程序" : "服务端未配置，请联系管理员") : '<input id="exe" value="' + esc(cfg.blender) + '" placeholder="blender.exe 完整路径">'}<button id="cube">检测 1 m 标尺</button></div>
  <div id="cubeResult" role="status">${cfg.cube ? pretty(cfg.cube) : ""}</div>
  ${
    backToProjects
      ? ""
      : `<h4>项目检索</h4><label><input type="checkbox" id="web" ${state.web ? "checked" : ""} ${canWrite(state) ? "" : "disabled"}>本地依据不足时，允许从公开百科索引检索并引用段落</label>
  <small>单次最多读取三页。合成 DNS 环境下会向 Google 公共 DNS 查询百科域名。</small>`
  }`,
    !!backToProjects,
  );
  if (backToProjects) bind("backToProjects", backToProjects);
  if (!studio)
    for (const cmd of ["chooseAssetLibrary", "detachAssetLibrary"])
      bind(cmd, async () => {
        const result = await dialogActivity("正在更新共享库连接…", () =>
          api("settings", {
            action: cmd === "chooseAssetLibrary" ? "attach" : "detach",
          }),
        );
        $("libraryState").textContent = libraryLabel(result);
        await render();
      });
  function syncVision() {
    $("vision").disabled = !$("send").checked;
    if ($("vision").disabled) $("vision").checked = false;
  }
  syncVision();
  $("send").onchange = syncVision;
  $("provider").oninput = () => {
    $("key").value = "";
    $("send").checked = false;
    syncVision();
  };
  bind("testModel", async () => {
    const args = {
      host: value("provider"),
      key: value("key"),
      model: value("model"),
      send: $("send").checked,
      vision: $("vision").checked,
    };
    $("key").value = "";
    if (!args.model || !args.host) return notice("请先填写服务域名和模型名称");
    $("testResult").textContent = "";
    try {
      $("testResult").innerHTML = pretty(
        await dialogActivity("正在检测模型连接…", () =>
          api("settings", { action: "model", ...args }),
        ),
      );
    } catch (error) {
      $("testResult").textContent = error.message;
      throw error;
    } finally {
      await render();
    }
  });
  bind("cube", async () => {
    if (!studio && !value("exe"))
      return notice("请先填写 Blender 可执行文件路径");
    $("cubeResult").textContent = "";
    try {
      $("cubeResult").innerHTML = pretty(
        await dialogActivity("正在验证 Blender 与 1 m 标尺…", () =>
          api(
            "settings",
            studio
              ? { action: "blender" }
              : { action: "blender", path: value("exe") },
          ),
        ),
      );
    } catch (error) {
      $("cubeResult").textContent = error.message;
      throw error;
    } finally {
      await render();
    }
  });
  bind("revoke", async () => {
    await revokeCreation();
    $("send").checked = false;
    syncVision();
    await render();
  });
  if (backToProjects) return;
  $("web").onchange = async () => {
    try {
      await api("settings", { action: "web", value: $("web").checked });
      await render();
    } catch (e) {
      $("web").checked = state.web;
      notice(e.message);
    }
  };
}
