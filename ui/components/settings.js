import { api } from "../client";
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
export function settingsDialog(state, render) {
  const cfg = state.cfg;
  const libraryLabel = (lib) =>
    lib?.state === "ready"
      ? `已接入 ${lib.count} 件静态资产，建模代理优先查库`
      : lib?.state === "unavailable"
        ? "共享库不可用或索引已变，请重新选择"
        : "未接入共享库";
  modal(
    "本机配置",
    `<h4>模型服务</h4>
  <div class="row"><label for="provider">HTTPS 域名</label><input id="provider" value="${esc(cfg.host)}" autocomplete="off"></div>
  <small>默认 api.deepseek.com。其他可信域名须支持 /v1/chat/completions 和 JSON 输出。密钥按域名隔离。检测会向所填服务发送两次合成请求，按实际用量计费。</small>
  <div class="row"><input id="model" value="${esc(cfg.model)}"><input type="password" autocomplete="off" id="key" placeholder="留空沿用 Windows 凭据"></div>
  <label><input type="checkbox" id="send" ${cfg.send ? "checked" : ""}>创作时发送任务文字、场景摘要、工具结果与授权摘录</label>
  <label><input type="checkbox" id="vision" ${cfg.vision ? "checked" : ""}>允许质量代理向所选服务发送场景、资产预览和对比图（按量计费）</label><small>地形城镇每轮 3 张，最多 4 轮。资产检索、试放和复核可能另发多轮图片。失败重试可能增加费用。关闭时只做本地测量与文字复查。不会截取桌面。</small>
  ${buttons({ testModel: "保存并检测连接", revoke: "关闭创作外发" })}
  <h4>本机共享资产库</h4><div id="libraryState">${esc(libraryLabel(state.assetLibrary))}</div>
  <small>选择含 library/assetlib-v1 的可信库根目录。原件只读，复用时复制到项目。检索、比较和试放会增加模型调用。断开后保留项目内已复制的资产。</small>
  ${buttons({ chooseAssetLibrary: "选择只读库", detachAssetLibrary: "断开共享库" })}
  <h4>Blender 后台建模</h4><div class="row"><input id="exe" value="${esc(cfg.blender)}" placeholder="blender.exe 完整路径"><button id="cube">检测 1 m 标尺</button></div>
  <h4>项目检索</h4><label><input type="checkbox" id="web" ${state.web ? "checked" : ""}>本地依据不足时，允许从公开百科索引检索并引用段落</label>
  <small>单次最多读取三页。合成 DNS 环境下会向 Google 公共 DNS 查询百科域名。</small><div id="testResult"></div>`,
  );
  for (const cmd of ["chooseAssetLibrary", "detachAssetLibrary"])
    bind(cmd, async () => {
      const result = await dialogActivity("正在更新共享库连接…", () =>
        api(cmd),
      );
      $("libraryState").textContent = libraryLabel(result);
      await render();
    });
  $("provider").oninput = () => {
    $("key").value = "";
    $("send").checked = false;
    $("vision").checked = false;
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
    try {
      $("testResult").innerHTML = pretty(
        await dialogActivity("正在检测模型连接…", () => api("testModel", args)),
      );
    } finally {
      await render();
    }
  });
  bind("cube", async () => {
    try {
      $("testResult").innerHTML = pretty(
        await dialogActivity("正在验证 Blender 与 1 m 标尺…", () =>
          api("testBlender", { path: value("exe") }),
        ),
      );
    } finally {
      await render();
    }
  });
  bind("revoke", async () => {
    await api("revoke");
    $("send").checked = false;
    $("vision").checked = false;
    await render();
  });
  $("web").onchange = async () => {
    try {
      await api("web", { value: $("web").checked });
      await render();
    } catch (e) {
      $("web").checked = state.web;
      notice(e.message);
    }
  };
}
