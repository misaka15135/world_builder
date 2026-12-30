import { api } from "../client";
import { beginViewTiming } from "../job-timing";
import {
  elapsedText,
  observeJob,
  planType,
  delay as pause,
} from "../interaction";
import {
  $,
  bind,
  modal,
  notice,
  close,
  section,
  pairs,
  buttons,
  pretty,
  detail,
  esc,
} from "../dom";
import { editSummary, groupSummary, planFields } from "./plan";
import { showScale, hideScale } from "./scale";
import { revokeCreation } from "./settings";
import { PreviewPort, PreviewAdapter } from "../preview";

export async function monitorJob(id, args, workbench) {
  const {
    byId,
    pickNode,
    diagnostic,
    config,
    start,
    setMode,
    knowledge,
    render,
    submitted,
    priorWarnings,
  } = workbench;
  $("decision").hidden = true;
  $("busy").hidden = false;
  $("compose").hidden = true;
  let showing = null,
    cursor = 0,
    streamActive = workbench.preview;
  let observed = performance.now();
  const local = beginViewTiming(id);
  function bindRevoke() {
    bind("revokePlan", async () => {
      await revokeCreation();
      workbench.adapter?.port.pinChoices();
      close();
    });
  }
  const clock = setInterval(() => {
    $("elapsed").textContent = elapsedText(performance.now() - observed);
  }, 500);
  function interrupted(backoff) {
    if (backoff >= 1600) streamActive = false;
    $("stageText").textContent = "连接暂时中断，正在重新获取进度…";
    $("progressDetail").textContent =
      backoff >= 4000
        ? "每 4 秒重连一次，请检查网络与工作台服务"
        : "无需重复提交，已保留当前预览";
  }
  const partial = {
    meshes: [],
    objects: [],
    materials: new Map(),
    steps: [],
    layout: [],
    drafts: new Map(),
  };
  async function drawProgress(frames) {
    if (!frames?.length || !workbench.preview || !streamActive) return;
    const drawStart = performance.now();
    const latest = frames.at(-1);
    for (const f of frames) {
      if (f.step <= cursor) continue;
      if (f.layoutHints?.version === "LayoutHints-1")
        partial.layout = f.layoutHints.items;
      partial.meshes.push(...f.meshes);
      if (f.provisional) {
        for (const o of f.objects) partial.drafts.set(o.objectId, o);
      } else {
        for (const o of f.objects) partial.drafts.delete(o.objectId);
        partial.steps.push({ label: f.label, n: f.objects.length });
        partial.objects.push(...f.objects);
      }
      for (const m of f.materials) partial.materials.set(m.materialId, m);
      cursor = f.step;
    }
    try {
      if (!workbench.adapter)
        workbench.adapter = new PreviewAdapter(
          new PreviewPort($("viewport")),
          pickNode,
          diagnostic,
        );
      $("empty").hidden = true;
      const objects = [...partial.objects, ...partial.drafts.values()];
      const used = new Set(objects.map((o) => o.meshId));
      const ready = new Set(objects.map((o) => o.objectId));
      const pending = partial.layout.filter((h) => !ready.has(h.objectId));
      const drafts = partial.layout.filter((h) =>
        partial.drafts.has(h.objectId),
      );
      const snap = {
        ...latest,
        layoutHints: { version: "LayoutHints-1", items: pending },
        meshes: partial.meshes.filter((m) => used.has(m.meshId)),
        objects,
        materials: [...partial.materials.values()],
      };
      await workbench.adapter.load(snap);
      $("formal").disabled =
        $("candidate").disabled =
        $("find").disabled =
          true;
      $("formal").classList.remove("active");
      $("total").textContent = partial.objects.length;
      $("total").title = "已交付的预览实例";
      const counts = new Map();
      for (const h of pending)
        counts.set(h.name, (counts.get(h.name) || 0) + 1);
      $("tree").innerHTML =
        '<div class="buildList"><small>已构建</small>' +
        partial.steps
          .map(
            ({ label, n }) =>
              "<div><span>" + esc(label) + "</span><b>" + n + "</b></div>",
          )
          .join("") +
        (drafts.length
          ? "<small>试建中 · 等待复核</small>" +
            drafts
              .map((h) => "<div><span>" + esc(h.name) + "</span></div>")
              .join("")
          : "") +
        (pending.length
          ? "<small>待构建 · 仅示意占地与高度</small>" +
            [...counts]
              .map(
                ([name, n]) =>
                  "<div><span>" + esc(name) + "</span><b>" + n + "</b></div>",
              )
              .join("")
          : "") +
        "</div>";
      $("props").innerHTML = section(
        "<h2>构建预览</h2>" +
          pairs({
            已交付: partial.objects.length + " 件",
            可见网格: snap.meshes.length,
            阶段: partial.steps.length,
            ...(pending.length ? { 布局示意: pending.length + " 件" } : {}),
          }) +
          (drafts.length
            ? "<p>正在核对试建模型的室内布置和立面细节，最终外观可能调整。</p>"
            : "") +
          (pending.length
            ? "<p>半透明框表示计划位置和尺寸。建成后会逐件替换为实际模型。</p>"
            : "") +
          "<p>可旋转、缩放或开启自由视角。场景仍在构建，生成候选后可选择和修改物件。</p>",
      );
      $("liveStatus").hidden = false;
      $("liveStatus").textContent = drafts.length
        ? "试建预览 · 正在复核"
        : pending.length
          ? "布局示意 · 待构建 " + pending.length + " 件"
          : "构建预览 · " +
            latest.label +
            " · " +
            partial.objects.length +
            " 件";
    } catch (e) {
      notice("阶段预览已暂停，任务继续构建。" + e.message);
      streamActive = false;
    } finally {
      local.preview(performance.now() - drawStart);
    }
  }
  try {
    while (true) {
      const r = await observeJob(
        () =>
          api("status", {
            cursor,
            brief: true,
            stream: streamActive && workbench.preview,
          }),
        interrupted,
        pause,
      );
      if (r.running ? r.id !== id : r.report?.run_id && r.report.run_id !== id)
        throw Error("任务已切换，请刷新工作台");
      if (!r.running) {
        hideScale();
        if (showing && $("modal").open) close();
        $("stop").disabled = true;
        $("stageText").textContent = r.result
          ? "正在载入候选…"
          : "正在恢复场景…";
        $("progressDetail").textContent = "";
        const focus = (r.result && r.report?.outcome?.resolved) || args;
        const target = focus.component
          ? focus.target + "::" + focus.component
          : focus.target;
        await observeJob(
          () => render(true, false, target, local.result),
          interrupted,
          pause,
        );
        if (args.locate && !r.result) setMode("locate");
        if (r.error) {
          if (r.report?.cancelled || args.study) notice(r.error);
          else {
            modal(
              "构建未完成",
              pairs({
                阶段: r.report?.outcome?.stage || "提交前检查",
                问题: r.error,
              }) +
                (args.target || args.locate
                  ? "<p>原场景与已有候选已保留。可以修改要求或重试。</p>"
                  : "<p>原场景已保留。重新运行时，若有匹配的进度，可选择恢复提案或重新规划。</p>") +
                buttons({
                  reviseJob: "返回修改要求",
                  againJob: "重新运行",
                  fixConfig: "检查配置",
                }),
            );
            bind("reviseJob", () => {
              close();
              $("text").value = args.text;
              $("text").focus();
            });
            bind("againJob", () => {
              close();
              return start(args);
            });
            bind("fixConfig", () => {
              close();
              config();
            });
          }
        } else if (r.report?.outcome?.state === "unchanged") {
          $("text").value = args.text;
          $("text").focus();
          notice(
            r.report.outcome.message ||
              "已保留修改前的场景和原指令，未生成新候选。",
          );
        } else if (args.study) {
          await knowledge();
          notice("试样已验证");
        } else {
          submitted();
          notice(
            r.warnings?.length || priorWarnings()
              ? "候选包含待确认事项，请查看差异与检查"
              : "检查已通过，请对比候选",
          );
        }
        if (r.logError) notice(r.logError);
        return;
      }
      observed = performance.now() - r.elapsedMs;
      $("elapsed").textContent = elapsedText(r.elapsedMs);
      $("stop").disabled = !!r.stopping;
      $("stageText").textContent = r.stopping
        ? "正在停止，等待当前操作结束…"
        : r.plan
          ? "等待确认"
          : r.stage;
      $("stageText").title = r.stage;
      $("progressDetail").textContent = [
        r.count + " 次请求",
        r.plan || r.humanWaitMs
          ? "人工等待 " + elapsedText(r.humanWaitMs || 0)
          : "",
        r.inFlight ? r.inFlight + " 次等待响应" : "",
        r.repairs ? "已修正 " + r.repairs + " 次" : "",
        !streamActive && workbench.preview ? "已暂停阶段预览" : "",
      ]
        .filter(Boolean)
        .join(" · ");
      $("progressDetail").title = r.lastCorrection || "";
      if (r.frames?.length) hideScale();
      else if (r.dimensions && !cursor && !byId.size && workbench.preview)
        showScale(r.dimensions);
      await drawProgress(r.frames);
      if (showing && !r.plan) {
        workbench.adapter?.port.pinChoices();
        if ($("modal").open && ($("okPlan") || $("cancelPlan"))) close();
        showing = null;
      }
      if (r.plan && showing !== r.plan.choiceId) {
        showing = r.plan.choiceId;
        const p = r.plan;
        workbench.adapter?.port.pinChoices(p.matches);
        if (p.kind === "recovery") {
          modal(
            p.title,
            "<p>" +
              esc(p.reason) +
              "</p>" +
              (p.sizeM ? pairs({ "分配空间 (m)": p.sizeM.join(" × ") }) : "") +
              (p.options.resume || p.locating
                ? ""
                : "<p>已完成的工作会保留在当前任务中。请选择后续处理方式。</p>") +
              '<div class="repairOptions">' +
              Object.entries(p.options)
                .map(
                  ([id, v]) =>
                    '<button data-fix="' +
                    esc(id) +
                    '">' +
                    (p.matches?.[id]
                      ? '<b class="pinKey">' +
                        (Object.keys(p.matches).indexOf(id) + 1) +
                        "</b>"
                      : "") +
                    esc(v) +
                    "</button>",
                )
                .join("") +
              '</div><button id="cancelPlan">' +
              (p.locating ? "取消定位" : "停止本次构建") +
              '</button><button id="revokePlan">停止并关闭外发</button>',
            true,
          );
          $("modal").classList.toggle("locating", !!p.locating);
          bindRevoke();
          for (const b of document.querySelectorAll("[data-fix]")) {
            const match = p.matches?.[b.dataset.fix];
            if (match) {
              const target = match.component
                ? match.target + "::" + match.component
                : match.target;
              b.onmouseenter = b.onfocus = () => {
                for (const option of $("content").querySelectorAll(
                  "[data-fix]",
                ))
                  option.classList.toggle("pinActive", option === b);
                workbench.adapter?.highlight(target);
              };
              if (document.activeElement === b) b.onfocus();
            }
            b.onclick = async () => {
              const choices = document.querySelectorAll("[data-fix]");
              for (const item of choices) item.disabled = true;
              try {
                await api("job", {
                  action: "confirm",
                  id: r.id,
                  choiceId: p.choiceId,
                  choice: b.dataset.fix,
                });
                if (showing === p.choiceId) close();
              } catch (error) {
                for (const item of choices) item.disabled = false;
                notice(error.message);
              }
            };
          }
          bind("cancelPlan", async () => {
            await api("job", { action: "stop", id });
            close();
          });
          continue;
        }
        const summary = p.reviews
          ? pairs({
              选中构件: p.component,
              影响范围: p.affected + " 个构造单元",
              关联审核: p.reviews.length - 1 + " 项",
            }) +
            p.reviews
              .map((r) =>
                section(
                  "<b>" +
                    (r.external ? "联动 · " : "选中 · ") +
                    esc(byId.get(p.target + "::" + r.path)?.name || r.path) +
                    "</b><p>" +
                    esc(r.reason) +
                    "</p>",
                ),
              )
              .join("") +
            detail("操作与范围明细", pretty(p.after))
          : p.target
            ? p.groupName && p.members
              ? groupSummary(p, byId)
              : p.before === "静态外观网格" && p.sizeM
                ? pairs({
                    选中建筑: byId.get(p.target)?.name || p.target,
                    "实际宽 × 深 × 高 (m)": p.sizeM.join(" × "),
                    重建范围: p.scope,
                    设计要求: p.after,
                    提交方式:
                      "先生成候选，接受后只替换这栋建筑。其他实例保持不变。",
                  })
                : editSummary(p, byId)
            : p.kind
              ? pairs({
                  范围: "生成整场，接受后替换正式场景",
                  场景: p.name,
                  类型: planType(p.kind),
                  "场地 (m)": p.size.join(" × "),
                  ...p.description,
                })
              : pairs({
                  范围: "生成整场，接受后替换正式场景",
                  "房间 (m)": p.size.join(" × "),
                  "南门通道 (m)": p.aisle.join(" × "),
                  黄铜环灯: p.lampCount + " 盏",
                  陈设: p.furniture
                    .map((f) => f.name + " × " + f.count)
                    .join("、"),
                }) + pretty(p.ring);
        if (p.resolved) {
          const target = p.resolved.component
            ? p.resolved.target + "::" + p.resolved.component
            : p.resolved.target;
          workbench.adapter?.highlight(target);
        }
        modal(
          p.target
            ? "确认修改范围"
            : p.campusLayout
              ? "核对园区入口与步行路线"
              : "确认要求",
          (args.text
            ? '<p class="requestQuote">' + esc(args.text) + "</p>"
            : "") +
            (p.resolved
              ? pairs({
                  已定位: p.resolved.label,
                  ...(p.resolved.location
                    ? { "坐标 (m)": p.resolved.location }
                    : {}),
                })
              : "") +
            summary +
            (p.kind === "compose"
              ? detail(
                  "构件设计要求",
                  pairs(
                    Object.fromEntries(
                      p.items.map((it, i) => [
                        i + 1 + " · " + it.name,
                        it.detail +
                          " · " +
                          Object.entries(it.features)
                            .map(([key, n]) => key + " ≥ " + n)
                            .join(" / "),
                      ]),
                    ),
                  ),
                )
              : "") +
            (p.draft
              ? `<details id="editPlan" ${p.error ? "open" : ""}><summary>编辑方案或请 A 重拟</summary>
<div id="planFields"></div><details><summary>高级编辑 JSON（手动输入后以此为准）</summary>
<textarea id="draftPlan" rows="12" style="width:100%">${esc(JSON.stringify(p.draft, null, 2))}</textarea></details>
<textarea id="instructionPlan" style="width:100%" placeholder="可选，例如把教堂移到北侧">${esc(p.instruction || "")}</textarea>
<div role="alert">${esc(p.error || "")}</div>
${buttons({ revisePlan: "提交修改并复核" })}</details>`
              : "") +
            '<div class="confirmActions">' +
            buttons({
              revokePlan: "停止并关闭外发",
              cancelPlan: "取消",
              okPlan: p.target
                ? "确认修改"
                : p.grounds && !p.campusLayout
                  ? "确认规模并规划布局"
                  : "确认并构建",
            }) +
            "</div>",
          true,
        );
        bindRevoke();
        if (p.draft) {
          const dirty = () => {
            $("okPlan").disabled = true;
          };
          if (p.error) dirty();
          planFields(structuredClone(p.draft), dirty);
          $("instructionPlan").oninput = dirty;
          $("draftPlan").oninput = () => {
            dirty();
            $("planFields").hidden = true;
          };
          bind("revisePlan", async () => {
            const draft = JSON.parse($("draftPlan").value);
            if (!draft || Array.isArray(draft) || typeof draft !== "object")
              throw Error("方案必须是 JSON 对象");
            await api("job", {
              action: "confirm",
              id: r.id,
              choiceId: p.choiceId,
              revision: { draft, instruction: $("instructionPlan").value },
            });
            close();
          });
        }
        bind("okPlan", async () => {
          await api("job", {
            action: "confirm",
            id: r.id,
            choiceId: p.choiceId,
          });
          close();
        });
        bind("cancelPlan", async () => {
          await api("job", { action: "stop", id });
          close();
        });
      }
      await pause(r.plan ? 500 : r.count < 2 ? 200 : 400);
    }
  } finally {
    workbench.adapter?.port.pinChoices();
    hideScale();
    clearInterval(clock);
  }
}
