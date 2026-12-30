import { api, signIn, signOut } from "../client";
import {
  $,
  bind,
  modal,
  notice,
  esc,
  close,
  value,
  dialogActivity,
} from "../dom";
import { editStatus } from "../studio-access";
import { exampleList } from "./gallery";
import {
  capabilitySummary,
  settingsDialog,
  updateCapabilities,
} from "./settings";

export function loginDialog(ready) {
  modal(
    "登录 World Builder 工作室",
    [
      '<form class="studioLogin" id="studioLogin" method="post">',
      '<p class="muted">连接到 ' + esc(location.host) + "</p>",
      location.protocol === "http:" && !window.isSecureContext
        ? '<p class="studioWarning">此地址未启用加密，请向管理员获取 HTTPS 地址后再登录。</p>'
        : "",
      '<label for="studioUser">用户名</label>',
      '<input id="studioUser" name="username" autocomplete="username" maxlength="48" required autofocus>',
      '<label for="studioPassword">密码</label>',
      '<input id="studioPassword" name="password" autocomplete="current-password" type="password" maxlength="256" required>',
      '<button class="primary" type="submit">登录</button>',
      "</form>",
      "<small>向工作室管理员获取账号。再次登录会保留当前工作区，原会话将失效。</small>",
    ].join(""),
    true,
  );
  $("studioLogin").onsubmit = async (e) => {
    e.preventDefault();
    const username = value("studioUser"),
      password = $("studioPassword").value;
    if (!username || !password) return notice("请输入用户名和密码");
    $("studioPassword").value = "";
    try {
      await dialogActivity("正在登录…", () => signIn(username, password));
    } catch (err) {
      $("studioPassword").focus();
      return notice(err.message);
    }
    close();
    await ready();
  };
  $("studioUser").focus();
}

export function accessDialog(state, changeLease, running) {
  const { studio, candidate } = state;
  const blocked =
    running || !!candidate || (!studio.writable && !!studio.writer);
  modal(
    "工作室账号",
    "<p><b>" +
      esc(studio.username) +
      "</b>　" +
      esc(location.host) +
      "</p>" +
      '<div class="studioProject"><div><b>' +
      esc(state.name) +
      "</b><small>" +
      esc(editStatus(studio)) +
      "</small></div>" +
      '<button id="changeLease"' +
      (blocked ? " disabled" : "") +
      ">" +
      (studio.writable ? "释放编辑权" : "获取编辑权") +
      "</button></div>" +
      '<p class="muted">' +
      (running
        ? "任务进行中，结束后可以释放编辑权。"
        : candidate
          ? "请先保存或放弃当前候选，再释放编辑权。"
          : "项目对工作室成员可见。释放编辑权后，其他成员可以继续修改正式版本。") +
      "</p>" +
      "<small>关闭页面不会立即退出。连续 30 分钟未连接或登录满 12 小时，会话将失效。</small>" +
      '<div class="row"><button id="logout">退出登录</button></div>',
  );
  bind("changeLease", async () => {
    await dialogActivity("正在更新编辑权…", () =>
      changeLease(!studio.writable),
    );
    close();
  });
  bind("logout", () => {
    if (!candidate && !running) return signOut();
    modal(
      "确认退出工作室？",
      '<p>退出会停止正在运行的任务，放弃尚未接受的候选，并释放编辑权。正式版本不受影响。</p><div class="row"><button id="cancelLogout">返回工作台</button><button id="confirmLogout" class="primary">确认退出</button></div>',
    );
    bind("cancelLogout", close);
    bind("confirmLogout", signOut);
  });
}

export function updateAccess(state, locked) {
  const { studio } = state;
  $("access").hidden = !studio;
  $("reader").hidden = !studio || studio.writable;
  if (!studio) return;
  $("access").innerHTML =
    "<span>" +
    esc(studio.username) +
    "</span>" +
    (studio.writable ? "编辑中" : "只读");
  $("access").title =
    studio.username + " · " + editStatus(studio) + " · 查看账号和编辑权";
  $("access").setAttribute("aria-label", $("access").title);
  $("access").classList.toggle("editing", studio.writable);
  $("readerName").textContent = studio.writer
    ? studio.writer + " 正在编辑，当前显示已保存版本"
    : "正在查看已保存版本，可获取编辑权后修改";
  $("claim").disabled = locked || !!studio.writer;
  $("refreshRead").disabled = locked;
}

function projectRow(project, index, studio) {
  const current = project.id === studio.projectId;
  const write = project.writer === studio.username;
  const busy = project.writer && !write;
  return (
    '<div class="studioProject"><div><b>' +
    esc(project.name) +
    "</b><small>" +
    (current ? "当前项目 · " : "") +
    "修订 " +
    esc(project.revision) +
    " · " +
    esc(editStatus({ writable: write, writer: project.writer })) +
    "</small></div>" +
    '<button data-open="' +
    index +
    '">' +
    (current && write ? "返回" : "查看") +
    "</button>" +
    (busy || (current && write)
      ? ""
      : '<button data-write="' + index + '" class="primary">编辑</button>') +
    "</div>"
  );
}

export async function studioProjects(state, session, render) {
  const studio = state?.studio || session.studio;
  modal(
    "工作室项目",
    '<div class="row"><b>' +
      esc(studio.username) +
      '</b><span class="spacer"></span><button id="personalSettings">个人配置</button><button id="listRefresh">刷新项目</button><button id="logout">退出登录</button></div>' +
      '<p class="muted">' +
      esc(capabilitySummary(state || session)) +
      "</p>" +
      (studio.warnings || [])
        .map((message) => '<p role="alert">' + esc(message) + "</p>")
        .join("") +
      '<div class="row projectActions"><input id="newName" aria-label="新项目名称" placeholder="新项目名称"><button class="primary" id="new">新建项目</button>' +
      '<button id="importWIR" title="上传 WIR-C2 项目 ZIP，最大 256 MiB">导入 WIR 包</button><input type="file" accept=".zip,application/zip" id="wirFile" hidden></div>' +
      "<small>工作室成员共享项目与资源。一次只允许一人修改同一项目。切换项目将释放当前编辑权。</small>" +
      '<div id="studioList" class="studioList" aria-live="polite"></div>' +
      "<details><summary>从示例创建项目</summary>" +
      exampleList(session.examples) +
      "</details>",
    !state,
  );
  bind("personalSettings", () => {
    if (state) return settingsDialog(state, render);
    settingsDialog(
      session,
      async () => {
        Object.assign(session, await api("session"));
        updateCapabilities(session);
      },
      () => studioProjects(null, session, render),
    );
  });
  bind("logout", signOut);
  const list = $("studioList");
  let projects = [];
  async function refresh() {
    list.textContent = "正在读取项目…";
    try {
      projects = await api("projects");
      list.innerHTML =
        projects.map((p, i) => projectRow(p, i, studio)).join("") ||
        '<p class="muted">还没有项目。可以新建、导入 WIR 包或从下方示例开始。</p>';
    } catch (error) {
      list.textContent = "未能读取项目，请刷新重试。";
      notice(error.message);
    }
  }
  async function switchTo(params) {
    try {
      await dialogActivity(
        params instanceof Blob
          ? "正在上传并校验 WIR 包…"
          : "正在载入工作室项目…",
        async () => {
          await api("project", params);
          await render();
        },
      );
      close();
    } catch (err) {
      // A write may have reached the server even if the reply was lost.
      // Reopen the session before allowing any further work on the old scene.
      if (err.status === 0 || err.status >= 500) return location.reload();
      await refresh();
      notice(err.message);
    }
  }
  list.onclick = (e) => {
    const b = e.target.closest("button");
    if (!b || b.disabled) return;
    const write = b.hasAttribute("data-write");
    const row = projects[Number(b.dataset.write ?? b.dataset.open)];
    if (!row) return;
    if (row.id === studio.projectId && !write && studio.writable)
      return close();
    return switchTo({ action: "open", id: row.id, write });
  };
  bind("listRefresh", refresh);
  bind("new", () => {
    const name = value("newName");
    if (!name) return notice("请先填写项目名称");
    return switchTo({ action: "new", name });
  });
  $("newName").onkeydown = (e) => {
    if (e.key === "Enter" && !e.isComposing) $("new").click();
  };
  bind("importWIR", () => $("wirFile").click());
  $("wirFile").onchange = async () => {
    const file = $("wirFile").files[0];
    $("wirFile").value = "";
    if (!file) return;
    if (!file.size || !file.name.toLowerCase().endsWith(".zip"))
      return notice("请选择包含 scene.wir.json 与资产的 ZIP 包");
    if (file.size > 256 * 1024 * 1024)
      return notice("请上传不超过 256 MiB 的 WIR ZIP 包");
    await switchTo(file);
  };
  for (const id of Object.keys(session.examples))
    bind(id, () => switchTo({ action: "example", id }));
  await refresh();
}
