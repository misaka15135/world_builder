import { $, esc, modal, pairs } from "../dom";
import { viewTiming } from "../job-timing";

// Summarize the report before building any potentially very large JSON view.
export function showActivity(status) {
  const report = status.report;
  if (status.running || !report)
    return modal(
      "任务记录",
      status.running ? esc(status.stage) : "本次打开项目后还没有任务。",
    );
  const calls = report.calls || [];
  const timing = report.timing;
  const local = viewTiming(report.run_id);
  const seconds = (ms) => (ms / 1000).toFixed(3) + " s";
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
  const resilience = report.resilience;
  const resilienceHtml =
    resilience && resilience.version === "Resilience-1"
      ? "<h3>容错门禁与回溯摘要</h3>" +
        pairs({
          阶段门禁:
            resilience.gatesTotal +
            " 次检查 · " +
            resilience.gatesBlocked +
            " 次前置拦截",
          分级纠错:
            "L1 自愈 " +
            (resilience.escalations?.L1_RETRY || 0) +
            " · L2 归因回退 " +
            (resilience.escalations?.L2_BACKTRACK || 0) +
            " · L3 降级占位 " +
            (resilience.escalations?.L3_DEGRADE_PLACEHOLDER || 0),
          冲突占位: (resilience.placeholders?.length || 0) + " 个",
          阶段快照: (resilience.snapshots?.length || 0) + " 个",
          估算拦截无效调用: (resilience.savedLlmCallsEstimate || 0) + " 次",
        })
      : "";
  modal(
    "最近一次任务",
    '<p class="requestQuote">' +
      esc(result) +
      "</p>" +
      pairs({
        模型: report.model || "未记录",
        请求: calls.length + " 次",
        ...(local?.previews
          ? {
              本页阶段预览:
                local.previews + " 次 · " + local.previewMs.toFixed(1) + " ms",
            }
          : {}),
        ...(local?.resultMs !== undefined
          ? {
              本页结果绘制: local.resultMs.toFixed(1) + " ms",
            }
          : {}),
        图片输入: images + " 次",
        ...(timing?.version === "Timing-1"
          ? {
              总用时: seconds(timing.elapsedMs),
              人工等待: seconds(timing.humanWaitMs),
              扣除等待后: seconds(timing.activeMs),
              模型请求: seconds(timing.modelMs),
              几何制作: seconds(timing.geometryMs),
              资源读取: seconds(timing.resourceMs),
            }
          : {}),
        已知用量:
          total.toLocaleString() +
          " tokens" +
          (missing ? "，另有 " + missing + " 次未知" : ""),
      }) +
      resilienceHtml +
      (timing
        ? "<small>模型、建模工具和资源调用分别累计，并发时可能重叠，不能相加推算总用时。</small>"
        : "") +
      (local
        ? "<small>本页计时从收到场景数据后开始，覆盖本次观察到的界面和预览加载，不含网络等待。</small>"
        : "") +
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
