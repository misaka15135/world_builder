import { $, esc, modal, pairs } from "../dom";

// Summarize the report before building any potentially very large JSON view.
export function showActivity(status) {
  const report = status.report;
  if (status.running || !report)
    return modal(
      "任务记录",
      status.running ? esc(status.stage) : "本次打开项目后还没有任务。",
    );
  const calls = report.calls || [];
  const roles = new Map();
  let total = 0,
    missing = 0,
    images = 0;
  for (const call of calls) {
    const usage = call.usage?.total_tokens;
    if (Number.isFinite(usage)) total += usage;
    else missing++;
    images += call.imageHashes?.length || 0;
    const role = call.role || "其他";
    const r = roles.get(role) || { count: 0, seconds: 0 };
    r.count++;
    if (Number.isFinite(call.seconds)) r.seconds += call.seconds;
    roles.set(role, r);
  }
  const result = report.cancelled
    ? "已停止"
    : {
        candidate: "已生成候选",
        unchanged: "保留原稿",
        failed: "任务失败",
      }[report.outcome?.state] || (status.error ? "任务未完成" : "任务结束");
  const rolesHtml = Array.from(
    roles,
    ([name, r]) =>
      '<tr><th scope="row">' +
      esc(name) +
      "</th><td>" +
      r.count +
      "</td><td>" +
      r.seconds.toFixed(2) +
      "</td></tr>",
  ).join("");
  const warnings = Array.from(
    new Set(
      [
        status.error,
        report.outcome?.message,
        ...(report.warnings || []),
      ].filter(Boolean),
    ),
  );
  modal(
    "最近一次任务",
    '<p class="requestQuote">' +
      esc(result) +
      "</p>" +
      pairs({
        模型: report.model || "未记录",
        请求: calls.length + " 次",
        图片输入: images + " 次",
        已知用量:
          total.toLocaleString() +
          " tokens" +
          (missing ? "，另有 " + missing + " 次未知" : ""),
      }) +
      warnings.map((w) => "<p>" + esc(w) + "</p>").join("") +
      (rolesHtml
        ? '<table class="roleTable"><thead><tr><th>代理</th><th>请求次数</th><th>累计请求时间 (s)</th></tr></thead><tbody>' +
          rolesHtml +
          "</tbody></table><small>并行请求的时间会重叠。计费以服务方账单为准。</small>"
        : "") +
      '<details id="rawLog"><summary>查看完整技术记录</summary></details>',
  );
  const detail = $("rawLog");
  detail.ontoggle = () => {
    if (!detail.open || detail.childElementCount > 1) return;
    const pre = document.createElement("pre");
    pre.textContent = JSON.stringify(status, null, 2);
    detail.append(pre);
  };
}
