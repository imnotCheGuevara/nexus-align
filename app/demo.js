"use strict";
const $ = (id) => document.getElementById(id);
const escapeHTML = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const e = escapeHTML;
const icon = (name) =>
  `<img src="/assets/${name}.svg" alt="" width="22" height="22">`;
const ROLE_NAMES = {
  "role.orbit-lead": "Orbit 项目负责人",
  "role.lantern-risk-owner": "Lantern 风险负责人",
  "role.design-resource-owner": "设计资源负责人",
  "role.portfolio-director": "项目组合负责人",
};
const DUTIES = {
  INFORMATION_HOLDER: "提供相关事实",
  AFFECTED_PARTY: "确认调整影响",
  RISK_OWNER: "核对风险约束",
  RESOURCE_OWNER: "确认资源容量",
  DECISION_AUTHORITY: "在授权范围内决策并审核建议",
};
const LABELS = {
  OPEN: "待处理",
  ANSWERED: "已回复",
  NO_RESPONSE: "未回复",
  REQUESTED: "待补充",
  RESOLVED: "已解决",
  CONFIRMED: "已确认",
  UNCERTAIN: "待确认",
  UNCLEAR: "权责不清",
  NONE: "无决策批准权",
  OVERRIDDEN: "已覆盖",
  ACTIVE: "正在处理",
  FAILED: "处理失败",
  WAITING_FOR_INPUT: "等待回复",
  AWAITING_HUMAN: "等待人工确认",
  COMPLETED: "已完成",
  HUMAN_REVIEW_REQUIRED: "需要人工复核",
  VERIFIED_FACT: "已验证事实",
  ASSUMPTION: "假设",
  TO_CONFIRM: "待确认",
  FACT: "事实",
  MEANING: "语义",
  PREFERENCE: "偏好",
  RESOURCE: "资源",
  AUTHORITY: "权责",
  RISK: "风险",
  NO_MEETING: "建议异步处理",
  MEETING: "建议定向讨论",
  HUMAN_REVIEW: "需要人工复核",
  NOT_EVALUATED: "尚未生成建议",
  READY: "准备就绪",
  NOT_READY: "仍有未决事项",
  MISSING_EVIDENCE: "关键证据或回复缺失",
  HIGH_RISK: "风险较高",
  LOW_CONFIDENCE: "判断把握不足",
  AUTHORITY_UNCLEAR: "权责不清",
  REQUIRED_ROLE_UNCERTAIN: "必要角色尚未确认",
  UNRESOLVED_CONFLICT: "仍有阻塞冲突",
  PROCESSING_FAILURE: "处理失败",
  HUMAN_OVERRIDE: "真人已覆盖建议",
  INTAKE: "整理议题",
  EVIDENCE: "核对证据",
  ROLES: "确认角色",
  ASYNC: "定向澄清",
  CONFLICTS: "核对冲突",
  READINESS: "评估准备度",
  GATE: "形成建议",
  HUMAN_REVIEW_STAGE: "人工审核",
  COMPLETE: "完成",
  QUEUED: "等待处理",
  RUNNING: "正在处理",
  SUCCEEDED: "已完成",
  NEEDS_INPUT: "等待输入",
};
// Presentation-only translations. The source text and the Decision Object remain intact.
const TEXT = {
  "Low readiness confidence requires human review.":
    "准备度判断把握不足，需要人工复核。",
  "Processing failed before a safe recommendation.":
    "处理在形成安全建议前失败，需要人工处理。",
  "Readiness has not been assessed.": "尚未评估准备度。",
  "The Agent workflow has not reached the Gate.":
    "尚未完成形成会议建议所需的分析。",
  "Were Orbit final assets approved by 17 September?":
    "Orbit 最终资产是否已在 9 月 17 日前获批？",
  "Which allocation should resolve the remaining resource shortfall?":
    "应如何分配资源，解决剩余的容量缺口？",
  "Safety conditions require direct human review.":
    "安全条件要求直接交由人工复核。",
  "A blocking resource trade-off remains.": "仍有阻塞性的资源取舍需要处理。",
  "The blocking resource conflict was resolved asynchronously.":
    "阻塞性的资源冲突已通过异步澄清解决。",
  "The run is not ready for a safe meeting recommendation.":
    "当前准备尚不足，无法安全提出会议建议。",
  "Blocking items, unanswered requests or role uncertainty remain.":
    "仍有阻塞项、未回复问题或角色不确定性。",
  "Required evidence, roles and blocking conflicts are resolved.":
    "必要证据、角色及阻塞冲突均已核对解决。",
  "Resolve the remaining shared-capacity allocation.":
    "讨论剩余共享资源的分配取舍。",
  "Orbit calls a customer-visible launch P0 while policy classifies it as P1 by default.":
    "Orbit 将面向客户的发布称为 P0，而政策默认将其归为 P1。",
  "Human override selected asynchronous completion.": "真人覆盖为异步处理。",
  "Human override selected a focused decision meeting.":
    "真人覆盖为定向决策讨论。",
  "A human selected an outcome while safety conditions remained.":
    "真人选择了结果，但安全条件仍需人工复核。",
  "Human override deferred or rejected the proposed process.":
    "真人暂缓或否决了建议流程。",
  "Resolve the decision with the required roles.":
    "由必要角色共同处理待决事项。",
  "Role receives its own source and questions tied to its responsibility.":
    "按角色职责提供相关材料和定向问题。",
  "Project Orbit requests 24 hours of shared design capacity during 21-25 September 2026.":
    "Orbit 项目申请在 2026 年 9 月 21—25 日使用 24 小时共享设计资源。",
  "The launch is scheduled for 28 September 2026; moving it would trigger a synthetic campaign rebooking cost of MOP 30,000.":
    "发布计划为 2026 年 9 月 28 日；改期将产生模拟的推广重订费用 30,000 澳门元。",
  "The project sponsor calls this launch P0 because it is customer-visible.":
    "项目发起人因本次发布面向客户而将其称为 P0。",
  "Eight of the requested hours can move to 18 September if final assets are approved by 17 September.":
    "若最终资产在 9 月 17 日前获批，所需资源中的 8 小时可提前至 9 月 18 日。",
  "Project Lantern requests 20 hours of the same shared design capacity during 21-25 September 2026.":
    "Lantern 项目申请在 2026 年 9 月 21—25 日使用同一资源池的 20 小时。",
  "The regulatory submission is due on 25 September 2026 and cannot be moved by the project team.":
    "监管提交截止日期为 2026 年 9 月 25 日，项目团队无权变更。",
  "The risk owner classifies the regulatory submission as P0.":
    "风险负责人将监管提交事项归为 P0。",
  "At least 16 hours must be completed before 24 September; the remaining four hours may be completed on 25 September.":
    "至少 16 小时必须在 9 月 24 日前完成；其余 4 小时可于 9 月 25 日完成。",
  "The shared design team has 36 allocatable hours during 21-25 September 2026.":
    "共享设计团队在 2026 年 9 月 21—25 日有 36 小时可分配容量。",
  "Orbit and Lantern request 44 hours in that window, exceeding confirmed capacity by eight hours.":
    "Orbit 与 Lantern 在同一窗口共申请 44 小时，超出已确认容量 8 小时。",
  "An additional eight-hour block is available on 18 September and is not allocated to another project.":
    "9 月 18 日另有 8 小时空档，尚未分配给其他项目。",
  "The resource owner may confirm capacity but may not choose between competing business priorities.":
    "资源负责人可确认容量，但无权在业务优先级之间作取舍。",
  "P0 is reserved for a legal or regulatory deadline or a production outage unless the portfolio director records an exception.":
    "P0 适用于法律或监管期限及生产故障；其他情形需由项目组合负责人记录例外。",
  "A customer-visible campaign is P1 by default; visibility alone does not make it P0.":
    "面向客户的推广活动默认为 P1；仅凭客户可见性不能将其归为 P0。",
  "The portfolio director owns the final priority trade-off when confirmed demand exceeds shared capacity.":
    "已确认需求超过共享容量时，由项目组合负责人作最终优先级取舍。",
  "Each role should receive only the evidence and question required for its responsibility.":
    "每个角色仅应收到履行职责所需的证据和问题。",
};
function tr(value) {
  if (!value) return "";
  if (TEXT[value]) return TEXT[value];
  if (LABELS[value]) return LABELS[value];
  if (
    value ===
    "Explicit reply satisfies verified dates, approval and capacity arithmetic."
  )
    return "明确回复已满足所核对的日期、审批条件和容量计算。";
  const resource = String(value).match(
    /^Demand ([\d.]+)h; capacity ([\d.]+)h; gap ([\d.]+)h\.$/,
  );
  if (resource)
    return `原始需求 ${resource[1]} 小时，窗口容量 ${resource[2]} 小时，原始缺口 ${resource[3]} 小时。`;
  let m = String(value).match(
    /^Confirmed demand \(([^)]+) hours\) exceeds shared design capacity \(([^)]+) hours\) by ([\w.]+) hours\.$/,
  );
  if (m)
    return `已确认需求 ${m[1]} 小时，超过共享设计容量 ${m[2]} 小时，缺口为 ${m[3]} 小时。`;
  m = String(value).match(
    /^Move ([\w.]+) Orbit hours to the confirmed early slot after timely explicit asset approval\.$/,
  );
  if (m)
    return `资产明确按时获批后，将 Orbit 的 ${m[1]} 小时移至已确认的提前时段。`;
  return value;
}
const roleName = (id) =>
  organization()?.nodes.find(n => n.role_id === id)?.name || ROLE_NAMES[id] ||
  state.current?.decision.roles.find((r) => r.role_id === id)?.name ||
  id;
const sourceName = (id) =>
  ({
    "src.project-orbit-brief": "Orbit 项目说明",
    "src.project-lantern-brief": "Lantern 项目说明",
    "src.shared-design-capacity": "共享设计容量计划",
    "src.portfolio-priority-policy": "项目优先级政策",
  })[id] || id;
const state = {
  page: ["entry","cases","tasks","result","overview"].includes(location.hash.slice(1)) ? location.hash.slice(1) : "entry",
  role: "role.orbit-lead",
  request: null,
  current: null,
  context: null,
  authRequired: false,
  draftRestored: false,
  resetPending: false,
  materials: null,
  busy: false,
  actionKind: null,
  job: null,
  receipt: null,
  error: "",
  drafts: {},
  mode: "DETERMINISTIC",
  confirmRoles: false,
  accessCode: "",
  reviewReason: "",
  correctionReason: "",
  additionalFacts: "",
  outcome: "",
};
const lastArtifact = (type) =>
  state.current?.artifacts.filter((a) => a.artifact_type === type).at(-1)
    ?.content;
const requests = () => state.current?.decision.requests || [];
const openRequests = () => requests().filter((q) => q.status !== "ANSWERED");
const badge = (text, warn = false) =>
  `<span class="badge${warn ? " warn" : ""}">${e(text)}</span>`;
function announce(text) {
  $("announcer").textContent = text;
}
function notice(title, body, kind = "") {
  return `<div class="notice ${kind}">${icon(kind ? "warning" : "check-circle")}<div><strong>${e(title)}</strong><p>${e(body)}</p></div></div>`;
}
function evidenceButton(label = "查看依据") {
  return `<button type="button" class="text-button" data-action="evidence">${icon("file-text")}${e(label)}</button>`;
}
function getSavedAnswers() {
  const answers = {};
  for (const a of state.current?.artifacts || [])
    if (a.artifact_type === "HUMAN_INPUT")
      Object.assign(answers, a.content.answers || {});
  if (
    state.receipt &&
    (state.receipt.run_id === state.current?.run_record.run_id ||
      state.actionKind === "amend")
  )
    Object.assign(answers, state.receipt.answers);
  return answers;
}
function statusText() {
  if (state.busy)
    return state.job?.status === "QUEUED" ? "等待处理" : "正在处理";
  const r = state.current?.run_record;
  if (!r) return "准备就绪";
  if (r.status === "WAITING_FOR_INPUT")
    return openRequests().some((q) => q.to_role_id === state.role)
      ? "等待我回复"
      : "等待别人回复";
  return tr(r.status);
}
function currentRequest() {
  const mine = requests().filter((q) => q.to_role_id === state.role);
  return (
    mine.find((q) => q.request_id === state.request) ||
    mine.find((q) => q.status !== "ANSWERED") ||
    mine.at(-1)
  );
}
function flowProgress() {
  const r = state.current?.run_record;
  const current = !r
    ? state.busy && state.actionKind === "start" ? 1 : 0
    : r.status === "WAITING_FOR_INPUT" ? 2
    : r.status === "AWAITING_HUMAN" ? 4
    : r.status === "COMPLETED" ? 5
    : 3;
  const steps = ["准备材料", "确认人物", "收集回复", "重新分析", "负责人定案"];
  return `<ol class="flow-steps" aria-label="本轮流程">${steps.map((label,i) => `<li class="${i < current ? "done" : i === current ? "current" : "pending"}" ${i === current ? 'aria-current="step"' : ""}><span>${i + 1}</span><strong>${label}</strong><small>${i < current ? "已完成" : i === current ? "当前步骤" : "未开始"}</small></li>`).join("")}</ol>`;
}
function coordinationSummary() {
  const d = state.current.decision, all = requests(), open = openRequests();
  const waitingRoles = [...new Set(open.map(q => q.to_role_id))];
  const title = open.length
    ? `正在等待 ${waitingRoles.length} 位相关人员完成 ${open.length} 项回复`
    : state.current.run_record.status === "COMPLETED"
      ? "本轮已经完成"
      : "关键回复已收齐，等待负责人定案";
  return `<section class="coordination-summary" aria-labelledby="coordination-title"><div class="row wrap"><div><small>本轮协调中心</small><h1 id="coordination-title">${e(title)}</h1><p>${open.length ? "所有待回复问题完成后，系统会自动重新分析；没有问题的人无需填写。" : "系统已经完成重新分析；最终结果仍须由已确认的决策负责人保存。"}</p></div>${badge(`${all.length - open.length}/${all.length || 0} 项已回复`, open.length > 0)}</div>
  ${open.length ? `<div class="coordination-list">${open.map(q => `<article><div><strong>${e(roleName(q.to_role_id))}</strong>${badge("等待回复",true)}<p>${e(tr(q.question))}</p><small>${e(questionReason(q))}</small></div><button class="secondary" data-role="${e(q.to_role_id)}">以此身份回答</button></article>`).join("")}</div>` : '<p class="resolved-note">没有仍在等待的定向问题。</p>'}
  <details class="role-status"><summary>查看全部人物状态</summary>${d.roles.map(role => { const related=all.filter(q=>q.to_role_id===role.role_id), pending=related.filter(q=>q.status!=="ANSWERED").length; return `<div class="list-row"><strong>${e(roleName(role.role_id))}</strong>${badge(pending ? `${pending} 项待回复` : related.length ? "已完成回复" : "当前无需回复", pending > 0)}<p>${e(role.responsibilities.map(x=>DUTIES[x]||x).join("、"))}</p></div>`; }).join("")}</details></section>`;
}
function runtimeNotice() {
  if (state.error)
    return (
      notice("操作未完成", state.error, "error") +
      `<button class="secondary" data-action="refresh">重新核对状态</button>`
    );
  if (
    state.busy &&
    state.actionKind !== "answer" &&
    state.actionKind !== "amend"
  )
    return notice(
      "正在处理",
      "系统正在处理本次操作；完成后会更新状态，请勿重复提交。",
    );
  if (state.busy)
    return notice(
      state.receipt ? "回复已保存" : "正在提交与处理",
      state.receipt
        ? "正在重新核对；完成后会自动显示仍需谁回复，或进入负责人定案。你提交的内容已经写入运行记录。"
        : "收到保存回执前，不会将本次回复标记为已保存。请保留此页面。",
    );
  return "";
}
function render() {
  const availableRoles = roleNames();
  if (!availableRoles[state.role]) state.role=Object.keys(availableRoles)[0] || '';
  const nav = [
    ["entry", "house", "材料与议题"],
    ["cases", "file-text", "推荐材料"],
    ["tasks", "clipboard-text", "本轮协作"],
    ["result", "chart-bar", "负责人定案"],
    ["overview", "arrows-split", "人物与职责"],
  ];
  $("nav").innerHTML =
    nav
      .map(
        ([id, i, t]) =>
          `<a class="nav-link" href="#${id}" ${state.page === id ? 'aria-current="page"' : ""}>${icon(i)}${t}</a>`,
      )
      .join("") +
    '<div class="nav-note">让重要的决策<br>有充分的准备<br><br>Nexus Align</div>';
  $("role").innerHTML = Object.entries(roleNames())
    .map(
      ([id, n]) =>
        `<option value="${id}" ${id === state.role ? "selected" : ""}>${n}</option>`,
    )
    .join("");
  $("org-tree").innerHTML = organizationChart();
  $("org-current").textContent = (state.role ? roleName(state.role) : "尚未识别人物") + " · 演示身份";
  $("mode-label").textContent =
    (state.current?.mode || state.mode) === "MODEL"
      ? (state.current ? "真实模型运行" : "真实模型模式")
      : "离线演示";
  const withQueue = state.page !== "entry" && Boolean(state.current);
  document.querySelector(".shell").classList.toggle("with-queue", withQueue);
  $("queue").hidden = !withQueue;
  if (withQueue) renderQueue();
  $("main").className = state.page;
  $("main").innerHTML =
    runtimeNotice() +
    flowProgress() +
    (
      {
        entry: renderEntry,
        cases: renderCases,
        tasks: renderTasks,
        result: renderResult,
        overview: renderOverview,
      }[state.page] || renderEntry
    )();
  if (state.busy)
    $("main")
      .querySelectorAll("button[data-mutation],form button[type=submit]")
      .forEach((b) => (b.disabled = true));
}
function renderQueue() {
  if (state.page === "tasks") {
    const mine = requests().filter((q) => q.to_role_id === state.role),
      others = openRequests().filter((q) => q.to_role_id !== state.role),
      selected = currentRequest();
    $("queue").innerHTML =
      "<h2>本次协作</h2><h3>当前身份</h3>" +
      (mine
        .map(
          (q) =>
            `<button class="queue-item ${selected === q ? "active" : ""}" data-request="${e(q.request_id)}"><span class="title">${e(tr(q.question))}</span><small>${e(state.current?.decision.meta.title)}</small><small>${e(q.status === "ANSWERED" ? "已回复" : state.busy ? "正在处理" : "等待我回复")}</small></button>`,
        )
        .join("") ||
        '<p class="muted queue-empty">当前没有需要你回复的问题。</p>') +
      "<h3>相关进展</h3>" +
      (others
        .map(
          (q) =>
            `<button class="queue-item" data-role="${e(q.to_role_id)}"><span class="title">${e(tr(q.question))}</span><small>等待 ${e(roleName(q.to_role_id))}</small><small>以此演示身份查看</small></button>`,
        )
        .join("") || '<p class="muted queue-empty">没有其他待回复问题。</p>');
  } else
    $("queue").innerHTML =
      `<h2>${state.page === "result" ? "决策结果" : "演示总览"}</h2><div class="queue-item active"><strong>${e(state.current?.decision.meta.title)}</strong><small>${e(statusText())}</small></div><button class="queue-item" data-action="evidence">${icon("file-text")} 查看依据</button><button class="queue-item" data-action="correction">补充事实或纠正</button>`;
  $("queue").insertAdjacentHTML(
    "afterbegin",
    '<button type="button" class="text-button queue-toggle" data-action="queue">返回详情</button>',
  );
}
function saveWorkspaceDraft() {
  try {
    sessionStorage.setItem(
      "nexus-workspace-draft-v1",
      JSON.stringify({
        materials: state.materials,
        role: state.role,
        mode: state.mode,
        draftRun: state.current?.run_record.run_id || null,
        drafts: state.drafts,
        reviewReason: state.reviewReason,
        correctionReason: state.correctionReason,
        additionalFacts: state.additionalFacts,
      }),
    );
    sessionStorage.setItem("nexus-access-code", state.accessCode || "");
  } catch {
    announce("浏览器无法保存草稿，请在离开前备份材料。");
  }
}
function localDateValue(iso) {
  const date = new Date(iso);
  if (!Number.isFinite(date.getTime())) return "";
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16);
}
function finalReasons(d) {
  const blockers = d.conflicts.filter(
    (c) => c.blocking && c.status !== "RESOLVED",
  ).length;
  const unanswered = d.requests.filter((q) => q.status !== "ANSWERED").length;
  return `<p>准备度：${e(tr(d.readiness.status))}${typeof d.readiness.score === "number" ? ` · ${d.readiness.score.toFixed(2)}` : " · 尚未评分"}。${d.issue.risk_level === "HIGH" ? "风险较高，必须人工复核。" : "最终由决策负责人审核。"}</p><p>${blockers ? `仍有 ${blockers} 项阻塞冲突。` : "当前没有未解决的阻塞冲突。"}${unanswered ? `仍有 ${unanswered} 个问题等待明确回复。` : "当前没有未回复的定向问题。"}</p>`;
}
function materialEditor() {
  const m = state.materials;
  if (!m) return '<p>正在加载材料…</p>';
  return `<section class="section"><div class="row wrap"><h2>1. 提交材料</h2><a href="#cases">直接使用推荐案例</a></div>
    <label class="upload-zone" id="upload-zone"><strong>选择或拖入文档</strong><span>PDF · Word · Excel · TXT / MD</span><small>每批最多12份、合计5 MB；正文合计18000 UTF-8字节。扫描件请先OCR。</small><input id="documents-upload" type="file" multiple accept=".pdf,.docx,.xlsx,.txt,.md"></label>
    <p class="muted">${m.case_id ? `已加载推荐案例 · ${e(m.version)} · 组织架构直接读取数据库` : m.draft_id ? '文档已解析，正文保留来源位置。' : '当前为原始共享设计资源演示。'}</p>
    ${state.documentBusy ? '<p role="status">正在处理文档，请稍候…</p>' : ''}
    ${m.draft_id && !m.organization ? '<button type="button" class="primary" data-action="recognize">识别议题与人物</button><p class="muted">将本次材料发送给 DeepSeek，产生一次模型调用；推荐案例无需此步骤。</p>' : ''}
    <div class="material-list">${m.sources.map((source,i)=>`<details class="material-card"><summary>${e(source.filename || source.title)} · ${source.text.length} 字</summary><div class="actions"><button type="button" class="secondary" data-remove-source="${e(source.source_id)}">移除此文档</button><label>替换此文档 <input type="file" accept=".pdf,.docx,.xlsx,.txt,.md" data-replace-source="${e(source.source_id)}"></label></div>${(source.warnings||[]).map(w=>`<p role="alert">${e(w)}</p>`).join('')}<p class="muted">${e(source.description||'提取正文与引用位置')}</p>${(source.excerpts||[{quote_span:'正文',text:source.text}]).map(x=>`<div class="source-ref">${e(source.source_id)} # ${e(x.quote_span)}</div><p class="document-text">${e(x.text)}</p>`).join('')}</details>`).join('')}</div>
    ${organizationEditor()}<h3>2. 核对议题</h3><form id="materials-form">
    <label class="field"><span>议题名称</span><input name="title" maxlength="150" required value="${e(m.title)}"></label>
    <label class="field"><span>背景摘要</span><textarea name="summary" maxlength="1500" required>${e(m.summary)}</textarea></label>
    <label class="field"><span>需要决定或推进的任务</span><textarea name="decision_needed" maxlength="1000" required>${e(m.decision_needed)}</textarea></label>
    <label class="field"><span>期望完成时间</span><input type="datetime-local" name="desired_by" required value="${e(localDateValue(m.desired_by))}"></label>
    <label class="field"><span>风险等级</span><select name="risk_level">${Object.entries({UNKNOWN:'待确认',LOW:'低',MEDIUM:'中',HIGH:'高'}).map(([v,n])=>`<option value="${v}" ${m.risk_level===v?'selected':''}>${n}</option>`).join('')}</select></label></form>
    <p class="muted">${state.context?.model_ready ? '开始分析将把本次材料发送给 DeepSeek，最终建议由人确认。' : '模型未配置；推荐材料、组织架构和原案例离线演示仍可查看。'}</p>
    <p class="muted">草稿保存在当前标签页。上传原始文件用于解析，提取正文保存在本机运行目录。</p></section>`;
}
function renderEntry() {
  return `<div class="intro"><h1>会前，先把决策准备好</h1><p class="subtitle">整理材料后，系统会按证据和职责向相关人物提问，不会要求所有人重复填写。最终仍由人决定。</p></div>${state.authRequired ? `<form id="access-form" class="section"><h2>恢复本轮记录</h2><label class="field"><span>演示访问码</span><input type="password" name="accessCode" required autocomplete="off"></label><button class="primary" type="submit">验证并恢复</button></form>` : ""}${materialEditor()}<section class="section"><h3>本次人物与职责</h3><p class="muted">组织关系帮助系统找到相关人物；提问依据是职责与证据，不是职级高低。</p>${Object.entries(roleNames()).map(([id,n])=>`<div class="role-row"><strong>${e(n)}</strong><span>${e((organization()?.nodes.find(x=>x.role_id===id)?.responsibilities||[]).map(x=>DUTIES[x]||x).join('、'))}</span></div>`).join('')}</section><form id="start-form"><details class="mode-setting"><summary>演示设置 · ${state.mode === "MODEL" ? "真实模型，会产生调用费用" : "离线规则，不作为真实模型验收"}</summary><label class="check"><input name="confirmRoles" type="checkbox" ${state.confirmRoles ? "checked" : ""}><span>演示快捷操作：将所有人物标记为已确认参与<br><small>这不是正式身份验证或批量授权；未勾选时会保留人工确认路径。</small></span></label><label class="field"><span>运行方式</span><select name="mode"><option value="DETERMINISTIC" ${state.mode === "DETERMINISTIC" ? "selected" : ""}>离线规则演示</option><option value="MODEL" ${state.mode === "MODEL" ? "selected" : ""}>真实模型 · DeepSeek / 12 Agents</option></select></label><label class="field"><span>演示访问码（外网操作需要）</span><input name="accessCode" type="password" autocomplete="off" value="${e(state.accessCode)}"></label><small>每次开始创建独立运行；已有运行不会切换模式。</small></details><div class="actions"><button class="primary" type="submit">开始分析并生成定向问题</button><small>完成后会自动进入“本轮协作”，显示正在等待谁。不会自动安排会议或分配资源。</small>${state.current ? '<a href="#tasks">返回本轮协作</a>' : ""}</div></form>`;
}
function factStrip() {
  const facts = lastArtifact("ISSUE_GRAPH")?.resource_facts;
  if (!facts) return "";
  return `<div class="facts"><div class="fact"><small>已提取 · 需求</small><strong>${e(facts.demand ?? "待核对")} 小时</strong><small>Orbit / Lantern</small></div><div class="fact"><small>已提取 · 窗口容量</small><strong>${e(facts.capacity ?? "待核对")} 小时</strong><small>详见来源和适用日期</small></div><div class="fact"><small>需结合审批核对</small><strong>${e(facts.early_capacity ?? "待核对")} 小时</strong><small>提前资源不等于已获批准</small></div></div>`;
}
function renderTasks() {
  if (!state.current)
    return `<div class="empty"><h1>先开始一次决策准备</h1><p>系统会根据材料向相关角色提出问题。</p><a href="#entry" class="secondary">前往决策入口</a></div>`;
  const ownOpen = openRequests().find(q => q.to_role_id === state.role);
  const q = ownOpen || (state.request ? currentRequest() : null),
    r = state.current.run_record;
  const saved = q && getSavedAnswers()[q.request_id];
  const packet = lastArtifact("ROLE_PACKET")?.packets.find(
    (p) => p.role_id === state.role,
  );
  const next = openRequests()[0];
  return `<button class="text-button queue-toggle" data-action="queue">查看协作列表</button><div class="breadcrumb">本轮协作 / ${e(state.current.decision.meta.title)}</div>${coordinationSummary()}<section class="personal-task"><div class="heading"><div><small>当前演示身份 · ${e(roleName(state.role))}</small><h2>${q ? `现在需要 ${e(roleName(q.to_role_id))} 回答` : "当前身份无需操作"}</h2>${q ? `<p class="task-question">${e(tr(q.question))}</p>` : `<p>${openRequests().length ? `本轮仍在等待其他相关人员；无需用 ${e(roleName(state.role))} 的身份重复填写。` : "所有定向问题已经处理，可以进入负责人定案。"}</p>`}</div>${badge(q ? statusText() : "无需回复", Boolean(q))}</div>${q ? `<div class="task-reason"><strong>为什么需要这项回复</strong><p>${e(questionReason(q))}</p><small>缺少信息或无法确认时，请明确说明；沉默不会被视为同意。</small></div>` : `<div class="actions">${next ? `<button class="primary" data-role="${e(next.to_role_id)}">以 ${e(roleName(next.to_role_id))} 的身份继续</button>` : '<a class="primary" href="#result">前往负责人定案</a>'}</div>`}${factStrip()}${q ? `${saved ? `<section class="section"><div class="row"><h3>${state.busy && state.actionKind === "amend" && !state.receipt ? "上一条已保存回复" : "已保存回复"}</h3>${badge("已写入记录")}</div><div class="reply"><p>${e(saved.response)}</p></div>${q.status !== "ANSWERED" ? '<p class="muted">内容已保存；问题仍待补充或重新核对，不代表已经解决。</p>' : ""}</section>` : ""}${!state.busy && q.status !== "ANSWERED" && r.status === "WAITING_FOR_INPUT" ? replyForm(q) : q.status === "ANSWERED" && !state.busy ? '<details class="technical"><summary>更正这条回复并重新分析</summary>' + replyForm(q) + "</details>" : ""}` : ""}</section>${
    packet
      ? `<section class="section"><h3>与你有关的背景</h3>${packet.explanation ? `<p>${e(tr(packet.explanation))}</p>` : ""}${packet.impact ? `<p>${e(tr(packet.impact))}</p>` : ""}${(
          packet.facts || []
        )
          .slice(0, 4)
          .map((f) => `<div class="list-row"><p>${e(tr(f.text))}</p></div>`)
          .join("")}${evidenceButton()}</section>`
      : evidenceButton()
  }${r.status === "FAILED" ? failurePanel() : ""}${impactPanel()}`;
}
function questionReason(q) {
  if (q.request_id === "request.orbit.asset-approval")
    return "提前安排取决于资产是否按时获批。你的回复将用于核对提前时段能否使用，并重新评估资源缺口。";
  if (q.request_id === "request.conflict.allocation")
    return "系统发现资源取舍仍需核对。请说明分配方案及依据；尚不能作决定时可选择无法确认，保留人工处理路径。";
  return (
    lastArtifact("ROUTING_PLAN")?.routes.find((r) => r.role_id === q.to_role_id)
      ?.reason || "此问题被定向发送给你，以补齐与你职责相关的事实或判断。"
  );
}
function replyForm(q) {
  const saved = getSavedAnswers()[q.request_id];
  const draft = state.drafts[q.request_id] || {
    response: saved?.response || "",
    stance: saved?.response_data?.status || "",
    approvedOn: saved?.response_data?.approved_on || "",
  };
  const approval = q.request_id === "request.orbit.asset-approval";
  return `<form id="reply-form" data-request-id="${e(q.request_id)}"><fieldset><legend>${approval ? "资产审批状态" : "你的回复"}</legend>${(approval
    ? [
        [
          "CONFIRMED",
          "已获批准",
          "填写真实审批日期和依据；是否满足提前条件由系统核对。",
        ],
        ["REJECTED", "明确未获批准", "明确不满足审批条件。"],
        ["UNKNOWN", "无法确认", "缺少信息时保留待确认状态。"],
      ]
    : [
        ...(q.request_id !== "request.conflict.allocation" ? [["CONFIRMED", "明确确认", "写明已确认事实及依据。"], ["REJECTED", "明确否认", "说明不成立的条件及依据。"]] : []),
        ["UNKNOWN", "无法确认或尚待取舍", "说明缺少什么或下一步需要谁判断。"],
        ["PROPOSED", "提出方案供核对", "文字提案不会自动被视为已验证可行。"],
      ]
  )
    .map(
      ([v, t, h]) =>
        `<label class="choice"><input type="radio" name="stance" value="${v}" ${draft.stance === v ? "checked" : ""} required><span><strong>${t}</strong><small>${h}</small></span></label>`,
    )
    .join(
      "",
    )}</fieldset>${approval ? `<label class="field" id="approval-date-field" ${draft.stance === "CONFIRMED" ? "" : "hidden"}><span>实际审批日期</span><input type="date" name="approvedOn" value="${e(draft.approvedOn)}" ${draft.stance === "CONFIRMED" ? "required" : ""}><small>请选择材料依据中的完整实际日期。</small></label>` : ""}<label class="field"><span>${approval ? "审批依据或补充说明" : "回复、依据或无法确认的原因"}</span><textarea name="response" required maxlength="4000" placeholder="请写下你已确认的事实及依据；不知道时明确说明。">${e(draft.response)}</textarea></label><small>仅记录你的明确回复，不会将无法确认或沉默视为同意。</small><div class="actions"><button class="primary" type="submit">提交回复</button>${evidenceButton()}<small>保存后重新核对；最终建议由人确认。</small></div></form>`;
}
function failurePanel() {
  const hasSaved = Object.keys(getSavedAnswers()).length > 0;
  const failure = [...(state.current?.run_record.calls || [])]
    .reverse()
    .find((c) => c.error)?.error;
  const reason =
    {
      "agent.model-budget": "预算或单次输入上限已达到，请检查预算或缩短材料。",
      "agent.model-auth": "DeepSeek 密钥权限无效，请在后端更新配置。",
      "agent.model-credit": "DeepSeek 账户额度不足，请检查账户余额。",
      "agent.model-rate-limit": "DeepSeek 请求频率受限，请稍后重试。",
      "agent.model-unavailable": "DeepSeek 生成服务繁忙（503），请稍后重新尝试。",
      "agent.routing-disclosure": "模型分发的信息超出角色范围，已停止采用该结果。请重试分析或交由人工处理。",
      "agent.model-transport": "模型网络或服务暂不可用，请检查连接后重试。",
    }[failure?.code] ||
    (failure?.category === "MODEL_TIMEOUT"
      ? "模型调用超时，请稍后恢复分析。"
      : "模型输出未通过校验，未采用该结果。");
  return (
    notice(
      "本轮分析中断：" + reason,
      hasSaved
        ? "已保存的回复仍在记录中，尚未生成新的有效建议。可尝试恢复分析；如恢复失败，请交由人工处理。"
        : "本轮尚未形成有效建议。已提交的材料和失败记录仍保留，可用相同材料重新尝试。",
      "error",
    ) +
    `<div class="actions"><button class="primary" data-action="recover" data-mutation>${hasSaved ? "从已保存回复恢复分析" : "用已保存材料重新尝试"}</button><button class="secondary" data-action="evidence">查看已保存记录</button><a href="#entry">开始新运行</a></div>`
  );
}
const REVIEW_CHOICES = {
  NO_MEETING: "无需开会，异步处理",
  MEETING: "召集必要角色讨论",
  DEFER: "暂缓决定，转人工复核",
};
function reviewForm() {
  return `<form id="review-form"><label class="field"><span>我的最终决定（必选）</span><select name="outcome" required><option value="">请选择你要保存的决定</option>${Object.entries(REVIEW_CHOICES).map(([value, label]) => `<option value="${value}" ${state.outcome === value ? "selected" : ""}>${e(label)}</option>`).join("")}</select></label><label class="field"><span>决定理由（必填）</span><textarea name="reason" required maxlength="4000" placeholder="说明为什么选择上面的决定。新事实请通过“补充事实”重新分析。">${e(state.reviewReason)}</textarea></label><p id="review-preview" aria-live="polite">${state.outcome && REVIEW_CHOICES[state.outcome] ? `将保存：${e(REVIEW_CHOICES[state.outcome])}` : "请选择最终决定；填写理由不会自动改变选择。"}</p><small>这一步记录处理决定，不会自动安排会议或分配资源。</small><div class="actions"><button class="primary" type="submit">保存所选决定</button><button class="text-button" type="button" data-action="correction">补充事实并重新分析</button></div></form>`;
}
function renderResult() {
  if (!state.current) return '<div class="empty"><h1>尚未生成建议</h1><a href="#entry">前往决策入口</a></div>';
  const d = state.current.decision, r = state.current.run_record, g = d.meeting_gate;
  const failed = r.status === "FAILED", complete = r.status === "COMPLETED";
  const waiting = r.status === "WAITING_FOR_INPUT";
  const evaluated = !failed && !state.busy && g.recommendation !== "NOT_EVALUATED";
  const actor = d.roles.find(x => x.role_id === state.role);
  const canReview = r.status === "AWAITING_HUMAN" && actor?.responsibilities.includes("DECISION_AUTHORITY") && actor.participation === "CONFIRMED" && actor.authority === "CONFIRMED";
  const reviewers = d.roles.filter(x => x.responsibilities.includes("DECISION_AUTHORITY"));
  const reviewer = reviewers.find(x => x.participation === "CONFIRMED" && x.authority === "CONFIRMED");
  const conflicts = d.conflicts.filter(c => c.blocking && c.status !== "RESOLVED");
  const gaps = d.evidence_gaps.filter(x => x.blocking && !["RESOLVED", "WAIVED_BY_HUMAN"].includes(x.status));
  const finalOutcome = d.human_review.action?.selected_outcome || g.recommendation;
  const title = failed ? "分析未完成，当前不用审批" : complete ? (["HUMAN_REVIEW", "DEFER", "REJECT_PROCESS"].includes(finalOutcome) ? "已确认转人工处理" : "最终决定已保存") : waiting ? "当前还不能形成结果" : evaluated ? ({NO_MEETING:"建议无需开会，异步处理", MEETING:"建议召集必要角色讨论", HUMAN_REVIEW:"需要负责人进一步判断"}[g.recommendation]) : "正在分析，暂不需要确认";
  const subtitle = failed ? "已保存的材料与回复仍在。恢复分析后，才会生成可确认的建议。" : complete ? "这轮审核已结束；补充新事实可建立新一轮分析。" : waiting ? `仍在等待 ${openRequests().length} 项定向回复；全部完成后系统会自动重新分析。` : evaluated ? "请先核对下方依据，再决定接受建议或选择其他处理方式。" : "分析完成后，会列出建议、阻塞事项和下一步。";
  const history = d.conflicts.map(c => `<div class="list-row"><strong>${e(tr(c.type))} · ${e(tr(c.status))}</strong><p>${e(tr(c.summary))}</p><small>${c.blocking && c.status !== "RESOLVED" ? "必须先处理" : "已解决或不阻塞当前方案"} · ${c.role_ids.map(roleName).map(e).join("、")}</small></div>`).join("");
  const review = complete ? notice("人工审核已保存", `最终记录：${REVIEW_CHOICES[finalOutcome] || tr(finalOutcome)}。会议建议已记录，不代表已执行资源分配。`) + `<p>${e(d.human_review.action?.reason || "")}</p>` : r.status === "AWAITING_HUMAN" ? (canReview ? reviewForm() : reviewer ? notice("等待决策负责人审核", `当前角色不能提交最终审核。请切换到已确认的${roleName(reviewer.role_id)}。`, "warn") + `<button class="secondary" data-role="${e(reviewer.role_id)}" data-page="result">切换为${e(roleName(reviewer.role_id))}</button>` : notice("需要先确认决策负责人", reviewers.length ? `当前案例中的审核角色（${reviewers.map(x => roleName(x.role_id)).join("、")}）尚未确认参与或权限。` : "当前案例尚未识别具有决策审核职责的角色。", "warn")) : "";
  return `<div class="breadcrumb">负责人定案 / ${e(d.meta.title)}</div>
    <section class="decision-hero"><span class="stage-label">${e(statusText())}</span><h1>${title}</h1><p>${subtitle}</p>${failed ? `<div class="actions"><button class="primary" data-action="recover" data-mutation>用已保存内容恢复分析</button><button class="text-button" data-action="evidence">查看已保存内容</button></div>` : waiting ? '<a class="primary" href="#tasks">前往我的待办</a>' : ""}</section>
    ${failed ? `<section class="decision-expect"><h2>完成分析后，你将看到</h2><ol><li><strong>建议做什么</strong><p>明确开会、异步处理，还是转交人工判断。</p></li><li><strong>哪些问题必须先解决</strong><p>说明未解决的影响，以及需要谁补充什么。</p></li><li><strong>需要你作出什么决定</strong><p>接受具体建议，或说明理由选择其他处理方式。</p></li></ol></section><details class="technical"><summary>失败原因与恢复说明</summary>${failurePanel()}</details>` : `<section class="decision-focus"><h2>${complete ? "本轮最终记录" : "现在需要做什么"}</h2>${openRequests().map(q => `<div class="list-row"><strong>${e(roleName(q.to_role_id))}</strong><p>${e(tr(q.question))}</p><button class="text-button" data-role="${e(q.to_role_id)}">查看此角色待办</button></div>`).join("")}${!complete && (conflicts.length || gaps.length) ? `<p class="blocker-definition">必须先处理：不解决这些问题，就不能认为当前方案已经可行。</p>${conflicts.map(c => `<div class="list-row"><strong>${e(tr(c.summary))}</strong><p>负责核对：${c.role_ids.map(roleName).map(e).join("、")}</p></div>`).join("")}${gaps.map(x => `<div class="list-row"><strong>${e(tr(x.question))}</strong><p>待补充：${x.owner_role_ids.map(roleName).map(e).join("、")}</p></div>`).join("")}` : !complete && evaluated ? '<p class="resolved-note">当前没有未解决的阻塞事项。</p>' : ""}${evaluated ? `<details class="technical"><summary>为什么给出这个建议</summary>${finalReasons(d)}<p>${e(tr(g.reason))}</p>${g.agenda.map(x=>`<p>${e(tr(x))}</p>`).join("")}${evidenceButton("查看证据")}</details>` : ""}${review}</section>`}
    <details class="technical"><summary>${failed ? "历史事项 · 本轮尚未复核" : "其他事项与已解决记录"}</summary>${history}${d.evidence_gaps.map(x=>`<p>${x.blocking ? "待核对" : "后续跟进"}：${e(tr(x.question))}</p>`).join("")}${impactPanel()}</details>
    ${correctionPanel()}${technicalPanel()}`;
}
function impactPanel() {
  const previous = state.current?.previous_decision;
  if (!previous) return "";
  const d = state.current.decision;
  const changes = d.conflicts.filter((c) => {
    const old = previous.conflicts.find((x) => x.conflict_id === c.conflict_id);
    return !old || old.status !== c.status;
  });
  return `<section class="section"><h3>这次回复后的变化</h3><div class="impact">会议建议：${e(tr(previous.meeting_gate.recommendation))} → ${e(tr(d.meeting_gate.recommendation))}</div>${changes.length ? changes.map((c) => `<div class="impact">${e(tr(c.type))}冲突：${e(tr(c.status))}<p>${e(tr(c.resolution || c.summary))}</p></div>`).join("") : "<p>本次分析未改变冲突状态。已保存回复不等于阻塞项已解决。</p>"}<small>对比本次提交前后的实际快照。</small></section>`;
}
function correctionPanel() {
  const d = state.current.decision;
  return `<details id="correction" class="technical"><summary>补充事实、纠正角色或冲突，并重新分析</summary><p>有新的优先级、时间、资源或职责依据时，请在下方填写。系统会保留原记录，建立关联的新运行并重新分析；原材料中的矛盾仍需核对。</p><form id="correction-form"><label class="field"><span>补充事实（以当前模拟角色提交）</span><textarea name="additionalFacts" maxlength="4000" placeholder="例如：决策负责人确认本次任务优先于原排期，依据为……">${e(state.additionalFacts)}</textarea></label>${d.roles.map((r) => `<label class="check field"><input type="checkbox" name="${e(r.role_id)}" ${r.participation === "CONFIRMED" ? "checked" : ""}><span>${e(roleName(r.role_id))}：模拟确认参与及既定职责</span></label>`).join("")}${d.conflicts.map((c) => `<label class="field"><span>${e(tr(c.summary))}</span><select name="${e(c.conflict_id)}">${["FACT", "MEANING", "PREFERENCE", "RESOURCE", "AUTHORITY", "RISK"].map((t) => `<option value="${t}" ${c.type === t ? "selected" : ""}>${e(tr(t))}</option>`).join("")}</select></label>`).join("")}<label class="field"><span>纠正理由</span><textarea name="reason" required maxlength="4000">${e(state.correctionReason)}</textarea></label><button class="primary" type="submit">保存纠正并重新分析</button></form></details>`;
}
function technicalPanel() {
  return `<details class="technical"><summary>技术详情 · Agent 调用与运行记录</summary><p class="muted">以下为原始技术记录；不是业务批准或真实身份验证。</p><div class="table-wrap"><table><thead><tr><th>模块</th><th>实际调用状态</th></tr></thead><tbody>${(state.current.run_record.calls || []).map((c) => `<tr><td>${e(c.agent_id)}</td><td>${e(tr(c.status))}</td></tr>`).join("")}</tbody></table></div><button class="text-button" data-action="download">下载本轮记录</button><pre>${e(JSON.stringify({ run_id: state.current.run_record.run_id, workflow: state.current.decision.workflow, errors: state.current.decision.errors.map((x) => ({ code: x.code, retryable: x.retryable })) }, null, 2))}</pre></details>`;
}
function renderOverview() {
  if (!state.current)
    return '<h1>演示总览</h1><p>开始后可查看实际角色路由与处理进展。</p><a href="#entry">开始决策准备</a>';
  return `<h1>本次决策如何流转</h1><p>下面是合成案例的跨角色演示。角色切换不验证真实身份，也不代表权限隔离。</p>${state.current.decision.roles
    .map((r) => {
      const qs = requests().filter((q) => q.to_role_id === r.role_id);
      const route = lastArtifact("ROUTING_PLAN")?.routes.find(
        (x) => x.role_id === r.role_id,
      );
      return `<section class="section"><div class="row wrap"><h2>${e(roleName(r.role_id))}</h2>${badge(tr(r.participation), r.participation !== "CONFIRMED")}</div><p>${e(r.responsibilities.map((t) => DUTIES[t] || t).join("、"))}</p>${route ? `<small>${e(tr(route.reason))}</small>` : ""}${qs.map((q) => `<div class="list-row">${badge(tr(q.status))}<p>${e(tr(q.question))}</p></div>`).join("") || '<p class="muted">当前没有定向问题，无需重复填写。</p>'}<button class="secondary" data-role="${e(r.role_id)}">以此演示身份查看</button></section>`;
    })
    .join("")}${technicalPanel()}`;
}
function showEvidence() {
  const sources =
    (state.page === "entry" && state.materials
      ? state.materials.sources.map((s) => ({
          ...s,
          excerpts: s.excerpts || s.text
            .split("\n\n")
            .filter((p) => p.trim())
            .map((text, i) => ({ quote_span: `input.p${i + 1}`, text })),
        }))
      : null) ||
    state.current?.artifacts
      .filter((a) => a.artifact_type === "SOURCE_MATERIAL")
      .map((a) => a.content) ||
    state.context?.sources ||
    [];
  let relevant = sources;
  let allowedRefs = new Set();
  if (state.page === "tasks") {
    const packet = lastArtifact("ROLE_PACKET")?.packets.find(x => x.role_id === state.role);
    allowedRefs = new Set([...(packet?.refs || []), ...(packet?.facts || []).flatMap(f => f.ref ? [f.ref] : (f.evidence_refs || []).map(r => r.source_id + '#' + r.quote_span))]);
    relevant = sources.map(s => ({...s, excerpts:s.excerpts.filter(x => allowedRefs.has(s.source_id + '#' + x.quote_span))})).filter(s=>s.excerpts.length);
  }
  const evidenceItems = (state.current?.decision.evidence_items || []).filter(item => state.page !== "tasks" || (item.source_refs || []).some(ref=>allowedRefs.has(ref)));
  $("evidence-body").innerHTML =
    `<details class="source"><summary>系统采用的证据与分类</summary>${evidenceItems.map((item) => `<div class="list-row">${badge(tr(item.classification), item.classification !== "VERIFIED_FACT")}<p>${e(tr(item.statement))}</p><small>${(item.source_refs || []).map(e).join("、")}</small></div>`).join("") || "<p>尚未生成证据分类。</p>"}</details><p class="muted">${state.page === "tasks" ? "当前模拟角色的相关材料" : "本次决策的合成材料"}。中文为阅读译文，原始引用保留供核对。</p>${relevant.map((s) => `<section class="source"><h3>${e(s.title || sourceName(s.source_id))}</h3>${s.excerpts.map((x) => `<blockquote>${e(tr(x.text))}</blockquote><div class="source-ref">${e(s.source_id)} # ${e(x.quote_span)}</div><details><summary class="muted">查看原文</summary><p>${e(x.text)}</p></details>`).join("")}</section>`).join("") || "<p>当前没有已路由的来源材料。</p>"}${
      state.current
        ? `<section class="source"><h3>已保存回复</h3>${
            Object.entries(getSavedAnswers())
              .filter(
                ([id]) =>
                  state.page !== "tasks" ||
                  requests().some(
                    (q) => q.request_id === id && q.to_role_id === state.role,
                  ),
              )
              .map(
                ([id, a]) =>
                  `<p><strong>${e(tr(requests().find((q) => q.request_id === id)?.question || id))}</strong></p><blockquote>${e(a.response)}</blockquote>`,
              )
              .join("") || "<p>暂无已保存回复。</p>"
          }</section>`
        : ""
    }`;
  $("evidence").showModal();
}
async function fetchJSON(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      ...options.headers,
      ...(state.accessCode ? { "X-Demo-Access-Code": state.accessCode } : {}),
    },
    signal: AbortSignal.timeout(path === "/document-intake" ? 90000 : 15000),
  });
  let data;
  try {
    data = await response.json();
  } catch {
    throw Error("服务器暂未返回可读取的结果，请核对状态后重试。");
  }
  if (
    response.status === 403 &&
    (path.startsWith("/runs/") || path.startsWith("/jobs/"))
  )
    state.authRequired = true;
  if (!response.ok) throw Error(data.error || "操作未成功，请核对后重试。");
  return data;
}
function rememberJob(id) {
  try {
    sessionStorage.setItem("nexus-job", id);
  } catch {}
}
function clearJob() {
  try {
    sessionStorage.removeItem("nexus-job");
  } catch {}
}
async function action(payload) {
  if (state.busy) return;
  state.error = "";
  state.receipt = null;
  state.actionKind = payload.answers
    ? payload.action === "correct"
      ? "amend"
      : "answer"
    : payload.action;
  state.busy = true;
  state.job = null;
  render();
  announce("正在提交");
  let accepted = false;
  try {
    const mode = payload.action === "start" ? state.mode : state.current.mode;
    const data = await fetchJSON("/action", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...payload, mode, access_code: state.accessCode }),
    });
    accepted = true;
    state.job = { job_id: data.job_id, status: "QUEUED" };
    rememberJob(data.job_id);
    await pollJob(data.job_id);
  } catch (error) {
    state.busy = false;
    state.error = `${error.message} ${state.receipt ? "本次回复已保存。" : "尚不能确认本次操作是否保存；输入已保留，请先核对状态。"}`;
    if (!accepted) state.job = null;
    render();
    announce(state.error);
  }
}
async function pollJob(id) {
  while (true) {
    const job = await fetchJSON("/jobs/" + id);
    state.job = { ...job, job_id: id };
    if (job.saved_reply && !state.receipt) {
      state.receipt = job.saved_reply;
      announce("回复已保存，正在重新分析");
      render();
    }
    if (job.status === "ERROR") {
      state.busy = false;
      clearJob();
      state.error =
        job.error +
        (state.receipt
          ? " 本次回复已保存。"
          : " 尚未收到保存回执，请核对运行记录。");
      render();
      announce(state.error);
      return;
    }
    if (job.status === "DONE") {
      if (state.actionKind === "start") state.drafts = {};
      state.current = job.result;
      state.mode = job.result.mode;
      state.busy = false;
      clearJob();
      state.error = "";
      const own = openRequests().find((q) => q.to_role_id === state.role);
      if (!own && state.page === "entry") {
        const next = openRequests()[0];
        if (next) state.role = next.to_role_id;
      }
      state.page =
        job.result.run_record.status === "WAITING_FOR_INPUT"
          ? "tasks"
          : "result";
      state.request = null;
      saveWorkspaceDraft();
      history.replaceState(
        null,
        "",
        `?run=${encodeURIComponent(state.current.run_record.run_id)}#${state.page}`,
      );
      render();
      announce(state.receipt
        ? (state.current.run_record.status === "FAILED" ? "回复已保存，但分析失败，请查看错误说明" : "回复已保存，分析已更新")
        : statusText());
      return;
    }
    await new Promise((r) => setTimeout(r, 900));
  }
}
async function refresh() {
  if (state.busy) return;
  state.error = "";
  try {
    if (state.job?.job_id) {
      state.busy = true;
      render();
      await pollJob(state.job.job_id);
    } else if (state.current) await loadRun(state.current.run_record.run_id);
    else {
      const last = await fetchJSON("/latest");
      await loadRun(last.run_id);
    }
  } catch (error) {
    state.busy = false;
    state.error = error.message + " 输入仍保留，请稍后重试。";
    render();
  }
}
async function loadRun(id) {
  state.current = await fetchJSON("/runs/" + encodeURIComponent(id));
  state.mode = state.current.mode;
  const issue = lastArtifact("ISSUE_INPUT");
  if (issue && !state.draftRestored)
    state.materials = {
      generic: issue.generic, organization: issue.organization, draft_id: issue.draft_id, case_id: issue.case_id, version: issue.case_version,
      title: issue.title,
      summary: issue.summary,
      decision_needed: issue.decision_needed,
      desired_by: issue.desired_by,
      risk_level: issue.risk_level,
      sources: state.current.artifacts
        .filter((a) => a.artifact_type === "SOURCE_MATERIAL")
        .map((a) => ({
          ...a.content,
          source_id: a.content.source_id,
          title: a.content.title,
          text: a.content.excerpts.map((x) => x.text).join("\n\n"),
        })),
    };
  state.page = location.hash.slice(1) || "tasks";
  state.error = "";
  history.replaceState(
    null,
    "",
    `?run=${encodeURIComponent(id)}#${state.page}`,
  );
  render();
}
function go(page) {
  state.page = page;
  document.querySelector(".shell").classList.remove("show-queue");
  render();
  $("main").focus({ preventScroll: true });
  window.scrollTo(0, 0);
}
window.addEventListener("hashchange", () => {
  if (location.hash === "#main") return;
  go(
    ["entry", "cases", "tasks", "result", "overview"].includes(location.hash.slice(1))
      ? location.hash.slice(1)
      : "entry",
  );
});
$("role").addEventListener("change", (ev) => {
  state.role = ev.target.value;
  state.request = null;
  saveWorkspaceDraft();
  render();
});
$("close-evidence").onclick = () => $("evidence").close();
document.addEventListener("click", (ev) => {
  const link = ev.target.closest(".nav-link");
  if (link && link.hash === location.hash) {
    ev.preventDefault();
    go(link.hash.slice(1));
    return;
  }
  const b = ev.target.closest("button");
  if (!b) return;
  if (b.type === "submit" && b.closest("form")) return;
  const role = b.dataset.role;
  if (role) {
    state.role = role;
    state.request = null;
    saveWorkspaceDraft();
    go(b.dataset.page || (state.current ? "tasks" : "entry"));
    return;
  }
  if (b.dataset.request) {
    state.request = b.dataset.request;
    document.querySelector(".shell").classList.remove("show-queue");
    render();
    return;
  }
  switch (b.dataset.action) {
    case "reset-materials":
      state.resetPending = true;
      render();
      break;
    case "cancel-reset":
      state.resetPending = false;
      render();
      break;
    case "confirm-reset":
      state.materials = structuredClone(state.context.input_template);
      state.resetPending = false;
      state.draftRestored = false;
      saveWorkspaceDraft();
      render();
      break;
    case "queue":
      document.querySelector(".shell").classList.toggle("show-queue");
      break;
    case "evidence":
      showEvidence();
      break;
    case "refresh":
      refresh();
      break;
    case "recover":
      action({ action: "recover", run_id: state.current.run_record.run_id });
      break;
    case "correction":
      go("result");
      $("correction").open = true;
      $("correction").scrollIntoView({ behavior: "instant" });
      break;
    case "download": {
      const url = URL.createObjectURL(
        new Blob([JSON.stringify(state.current, null, 2)], {
          type: "application/json",
        }),
      );
      const link = document.createElement("a");
      link.href = url;
      link.download = state.current.run_record.run_id + ".json";
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      break;
    }
  }
});
document.addEventListener("input", (ev) => {
  const f = ev.target.closest("form");
  if (!f) return;
  const data = new FormData(f);
  if (f.id === "materials-form") {
    state.materials.risk_level =
      ev.target.name === "risk_level" ? data.get("risk_level") : "UNKNOWN";
    if (ev.target.name !== "risk_level")
      f.querySelector("[name=risk_level]").value = "UNKNOWN";
    for (const key of ["title", "summary", "decision_needed", "desired_by"])
      state.materials[key] =
        key === "desired_by"
          ? data.get(key)
            ? new Date(data.get(key)).toISOString().replace(".000Z", "Z")
            : ""
          : data.get(key);

  }
  if (f.id === "reply-form") {
    state.drafts[f.dataset.requestId] = Object.fromEntries(data);
    const date = f.querySelector("[name=approvedOn]");
    if (date) {
      date.required = data.get("stance") === "CONFIRMED";
      $("approval-date-field").hidden = !date.required;
    }
  }
  if (f.id === "review-form") {
    state.reviewReason = data.get("reason");
    state.outcome = data.get("outcome");
    $("review-preview").textContent = REVIEW_CHOICES[state.outcome]
      ? `将保存：${REVIEW_CHOICES[state.outcome]}`
      : "请选择最终决定；填写理由不会自动改变选择。";
  }
  if (f.id === "correction-form") {
    state.correctionReason = data.get("reason");
    state.additionalFacts = data.get("additionalFacts");
  }
  if (f.id === "start-form") {
    state.mode = data.get("mode");
    state.accessCode = data.get("accessCode");
    state.confirmRoles = data.has("confirmRoles");
    f.querySelector("summary").textContent =
      state.mode === "MODEL"
        ? "演示设置 · 真实模型，会产生调用费用"
        : "演示设置 · 离线规则，不作为真实模型验收";
  }
});
document.addEventListener("input", saveWorkspaceDraft);
document.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const f = ev.target,
    data = new FormData(f);
  if (state.busy) return;
  if (f.id === "access-form") {
    state.accessCode = data.get("accessCode");
    saveWorkspaceDraft();
    try {
      const pending = sessionStorage.getItem("nexus-job");
      const run = new URLSearchParams(location.search).get("run");
      if (run) await loadRun(run);
      if (pending) await pollJob(pending);
      state.authRequired = false;
      state.error = "";
      render();
    } catch (error) {
      state.error = error.message;
      render();
    }
    return;
  }
  if (f.id === "start-form") {
    state.mode = data.get("mode");
    state.accessCode = data.get("accessCode");
    state.confirmRoles = data.has("confirmRoles");
    if (!$("materials-form").reportValidity()) return;
    if (state.documentBusy || (state.materials.generic && !state.materials.organization)) { state.error="请先完成文档识别并核对人物。"; render(); return; }
    action({
      action: "start",
      confirm_roles: state.confirmRoles,
      materials: state.materials,
    });
  }
  if (f.id === "reply-form") {
    const id = f.dataset.requestId,
      stance = data.get("stance"),
      raw = data.get("response").trim();
    if (!raw) {
      f.querySelector("textarea").focus();
      return;
    }
    let response = raw;
    const answer = { response, evidence_refs: [] };
    if (id === "request.orbit.asset-approval") {
      answer.response_data = { kind: "ASSET_APPROVAL", status: stance };
      if (stance === "CONFIRMED")
        answer.response_data.approved_on = data.get("approvedOn");
      answer.response = `${{ CONFIRMED: "已获批准", REJECTED: "明确未获批准", UNKNOWN: "无法确认" }[stance]}${stance === "CONFIRMED" ? "；审批日期：" + data.get("approvedOn") : ""}。${raw}`;
    } else if (id === "request.conflict.allocation") answer.response_data = { kind: "ALLOCATION", status: stance };
    else answer.response = `${stance === "CONFIRMED" ? "明确确认" : stance === "REJECTED" ? "明确否认" : stance === "PROPOSED" ? "提议待确认" : "无法确认"}：${raw}`;
    const amended =
      requests().find((q) => q.request_id === id)?.status === "ANSWERED";
    action({
      action: amended ? "correct" : "answer",
      run_id: state.current.run_record.run_id,
      answers: { [id]: answer },
      ...(amended
        ? {
            reason: raw,
            conflict_types: {},
            role_confirmations: Object.fromEntries(
              state.current.decision.roles.map((r) => [
                r.role_id,
                r.participation === "CONFIRMED",
              ]),
            ),
          }
        : {}),
    });
  }
  if (f.id === "review-form") {
    const outcome = data.get("outcome");
    if (!data.get("reason").trim() || !REVIEW_CHOICES[outcome]) return;
    action({
      action: "review",
      run_id: state.current.run_record.run_id,
      actor_role_id: state.role,
      review_action: outcome === state.current.decision.meeting_gate.recommendation ? "CONFIRM" : "OVERRIDE",
      reason: data.get("reason").trim(),
      selected_outcome: outcome,
    });
  }
  if (f.id === "correction-form") {
    if (!data.get("reason").trim()) return;
    const d = state.current.decision;
    action({
      action: "correct",
      run_id: state.current.run_record.run_id,
      reason: data.get("reason").trim(),
      additional_facts: data.get("additionalFacts").trim(),
      actor_role_id: state.role,
      role_confirmations: Object.fromEntries(
        d.roles.map((r) => [r.role_id, data.has(r.role_id)]),
      ),
      conflict_types: Object.fromEntries(
        d.conflicts
          .filter((c) => data.get(c.conflict_id) !== c.type)
          .map((c) => [c.conflict_id, data.get(c.conflict_id)]),
      ),
    });
  }
});
(async () => {
  try {
    state.accessCode = sessionStorage.getItem("nexus-access-code") || "";
  } catch {}
  render();
  try {
    state.context = await fetchJSON("/demo-context");
    state.cases = (await fetchJSON("/cases")).cases;
    state.materials = await fetchJSON("/cases/shared-design");
    try {
      const saved = JSON.parse(
        sessionStorage.getItem("nexus-workspace-draft-v1") || "null",
      );
      if (saved?.materials?.sources?.length) {
        state.materials = saved.materials;
        state.role = saved.role || state.role;
        state.mode = saved.mode || state.mode;
        state.materials.risk_level ||= "UNKNOWN";
        state.drafts =
          saved.draftRun === new URLSearchParams(location.search).get("run")
            ? saved.drafts || {}
            : {};
        state.reviewReason = saved.reviewReason || "";
        state.correctionReason = saved.correctionReason || "";
        state.additionalFacts = saved.additionalFacts || "";
        state.draftRestored = true;
      }
    } catch {}
    if (state.context.model_ready || state.materials.generic) state.mode = "MODEL";
    let pending;
    try {
      pending = sessionStorage.getItem("nexus-job");
    } catch {}
    const run = new URLSearchParams(location.search).get("run");
    if (run) await loadRun(run);
    if (pending) {
      state.busy = true;
      state.job = { job_id: pending };
      render();
      await pollJob(pending);
    } else render();
  } catch (error) {
    state.busy = false;
    state.error = error.message;
    render();
  }
})();

document.addEventListener("change", async (event) => {
  const index = event.target.dataset.import;
  if (index === undefined) return;
  const file = event.target.files?.[0];
  if (!file) return;
  if (!/\.(txt|md)$/i.test(file.name) || file.size > 16000) {
    state.error = "请导入不超过 16 KB 的 UTF-8 .txt 或 .md 文件。";
    render();
    return;
  }
  try {
    const text = new TextDecoder("utf-8", { fatal: true }).decode(
      await file.arrayBuffer(),
    );
    if (!text.trim() || text.length > 4000) throw Error("材料须为 1–4000 字。");
    state.materials.sources[Number(index)].text = text;
    state.materials.risk_level = "UNKNOWN";
    saveWorkspaceDraft();
    render();
    announce("材料已导入，请检查内容后开始分析。");
  } catch {
    state.error = "无法导入，请检查 UTF-8 编码和 4000 字限制。";
    render();
  }
});

function organization() {
  return (state.page === 'entry' || state.page === 'cases') ? state.materials?.organization : (lastArtifact('STAKEHOLDER_MAP')?.organization || lastArtifact('ISSUE_INPUT')?.organization || state.materials?.organization);
}
function roleNames() {
  const nodes=organization()?.nodes;
  if (nodes?.length) return Object.fromEntries(nodes.map(n=>[n.role_id,`${n.name} · ${n.position}`]));
  if (state.materials?.generic && !state.current) return {};
  return state.current ? Object.fromEntries(state.current.decision.roles.map(r=>[r.role_id,r.name])) : ROLE_NAMES;
}
function organizationChart() {
  const org=organization();
  if (!org) return '<p class="muted">选择推荐案例，或上传文档并识别人物后显示架构。</p>';
  const nodes=org.nodes, edges=org.edges, byId=Object.fromEntries(nodes.map(n=>[n.role_id,n]));
  const children=id=>edges.filter(x=>x.kind==='REPORTS_TO' && x.from===id).map(x=>byId[x.to]).filter(Boolean);
  function draw(n,seen=new Set()) {
    if(seen.has(n.role_id))return '';
    const next=new Set([...seen,n.role_id]);
    return `<li><button class="org-person ${n.role_id===state.role?'selected':''}" data-role="${e(n.role_id)}" aria-pressed="${n.role_id===state.role}"><small>${e(n.department)} · ${e(n.position)}</small><strong>${e(n.name)}</strong></button><details><summary>材料依据</summary>${n.refs.map(organizationCitation).join('')}</details>${children(n.role_id).length?`<ul>${children(n.role_id).map(x=>draw(x,next)).join('')}</ul>`:''}</li>`;
  }
  const roots=nodes.filter(n=>!edges.some(x=>x.kind==='REPORTS_TO'&&x.to===n.role_id));
  return `<p class="muted">${org.origin==='PRELOADED'?'案例预置架构 · 无需模型调用':org.origin==='HUMAN_AMENDED'?'人工修订架构 · 请核对依据':'根据本次材料识别 · 请核对'}<br>模拟人物视角，点击不代表确认参与。</p><ul class="org-chart">${roots.map(n=>draw(n)).join('')}</ul><div class="org-relations">${edges.map(x=>`<p>${e(byId[x.from]?.name)} → ${e(byId[x.to]?.name)} · ${e({REPORTS_TO:'上下级',COLLABORATION:'协作',GUIDANCE:'指导',DECISION:'决策职责',UNCERTAIN:'待确认'}[x.kind])}<details><summary>关系依据</summary>${x.refs.map(organizationCitation).join('')}</details></p>`).join('')||'<p>材料未明确上下级关系，不额外推断。</p>'}</div>`;
}
function renderCases() {
 return `<div class="intro"><h1>推荐材料</h1><p class="subtitle">四组虚构案例，直接使用即可加载材料与预置架构。</p></div><div class="case-grid">${(state.cases||[]).map(c=>`<section class="section case-card"><h2>${e(c.title)}</h2><p>${e(c.summary)}</p><button class="primary" data-case="${e(c.case_id)}" data-version="${e(c.version)}">直接使用</button> <a href="/cases/${encodeURIComponent(c.case_id)}/download?version=${encodeURIComponent(c.version)}">下载整组</a><div>${c.sources.map((f,i)=>`<div class="list-row"><a href="/cases/${encodeURIComponent(c.case_id)}/download?version=${encodeURIComponent(c.version)}&file=${i}">${e(f.filename)}</a><p class="muted">${e(f.description)}</p></div>`).join('')}</div><small>版本 ${e(c.version)} · 仅含原始材料</small></section>`).join('')}</div>`;
}
function useMaterials(m) {
 state.materials=m;state.current=null;state.drafts={};state.reviewReason='';state.confirmRoles=false;state.draftRestored=false;state.error='';state.request=null;
 state.role=m.organization?.nodes[0]?.role_id || (m.generic?'':'role.orbit-lead');
 state.mode=m.generic?'MODEL':(state.context.model_ready?'MODEL':'DETERMINISTIC');
 history.replaceState(null,'','#entry');state.page='entry';saveWorkspaceDraft();render();
}
document.addEventListener('click',async ev=>{
 const b=ev.target.closest('button');if(!b)return;
 if(b.dataset.case){
  if(state.busy||state.documentBusy)return;
  if(state.materials && !confirm('使用此案例会替换当前准备草稿，已有运行记录仍保留。继续？'))return;
  try{useMaterials(await fetchJSON(`/cases/${encodeURIComponent(b.dataset.case)}?version=${encodeURIComponent(b.dataset.version)}`));}catch(err){state.error=err.message;render();}
 }
 if(b.dataset.action==='recognize'){
  if(state.documentBusy)return;state.documentBusy=true;state.error='';render();
  try{const m=await fetchJSON('/document-intake',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({draft_id:state.materials.draft_id})});useMaterials(m);}catch(err){state.error=err.message;}finally{state.documentBusy=false;render();}
 }
});
async function uploadDocuments(files, replaceId=null){
 if(!files.length||state.documentBusy||state.busy)return;
 if(files.length>12||files.reduce((n,f)=>n+f.size,0)>5*1024*1024){state.error='每批最多12份，合计不超过5 MB。';render();return;}
 if(state.materials && !confirm(replaceId ? '替换此文件后需重新识别人物，继续？' : '上传这些文件会替换当前准备草稿。继续？'))return;
 state.documentBusy=true;state.error='';render();
 try{
  const uploads=await Promise.all(files.map(async f=>{const bytes=new Uint8Array(await f.arrayBuffer());let raw='';for(let i=0;i<bytes.length;i+=8192)raw+=String.fromCharCode(...bytes.subarray(i,i+8192));return {name:f.name,data:btoa(raw)};}));
  useMaterials(await fetchJSON('/documents',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({files:uploads,...(replaceId?{base:materialReference(),keep_source_ids:state.materials.sources.filter(s=>s.source_id!==replaceId).map(s=>s.source_id)}:{})})}));
 }catch(err){state.error=err.message;}finally{state.documentBusy=false;render();}
}
document.addEventListener('change',ev=>{if(ev.target.id==='documents-upload')uploadDocuments([...ev.target.files]);if(ev.target.dataset.replaceSource)uploadDocuments([...ev.target.files],ev.target.dataset.replaceSource);});
document.addEventListener('dragover',ev=>{if(ev.target.closest('#upload-zone'))ev.preventDefault();});
document.addEventListener('drop',ev=>{if(ev.target.closest('#upload-zone')){ev.preventDefault();uploadDocuments([...ev.dataTransfer.files]);}});

function materialReference(){return state.materials.case_id?{case_id:state.materials.case_id,version:state.materials.version}:{draft_id:state.materials.draft_id};}
document.addEventListener('click',async ev=>{
 const b=ev.target.closest('[data-remove-source]');if(!b||state.documentBusy||state.busy)return;
 if(!confirm('移除此文档后需重新识别人物，继续？'))return;
 state.documentBusy=true;
 try{const m=await fetchJSON('/documents',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({files:[],base:materialReference(),keep_source_ids:state.materials.sources.filter(s=>s.source_id!==b.dataset.removeSource).map(s=>s.source_id)})});useMaterials(m);}catch(err){state.error=err.message;}finally{state.documentBusy=false;render();}
});

function organizationEditor(){
 const org=state.materials?.organization;if(!org)return '';
 const options=(selected)=>org.nodes.map(n=>`<option value="${e(n.role_id)}" ${n.role_id===selected?'selected':''}>${e(n.name)} · ${e(n.position)}</option>`).join('');
 const kinds={REPORTS_TO:'上级 → 下属',COLLABORATION:'协作',GUIDANCE:'指导',DECISION:'决策职责',UNCERTAIN:'待确认',REMOVE:'移除这条关系'};
 return `<details class="technical"><summary>核对或修订组织架构</summary><p>修订仅用于新草稿，原案例和已有运行保留。职责权限需在本轮明确确认。</p><form id="organization-form">${org.nodes.map((n,i)=>`<fieldset><legend>${e(n.name)}</legend>${[['name','姓名'],['position','职位'],['department','部门']].map(([k,label])=>`<label class="field"><span>${label}</span><input name="node-${i}-${k}" maxlength="120" required value="${e(n[k])}"></label>`).join('')}</fieldset>`).join('')}${[...org.edges,{from:org.nodes[0].role_id,to:org.nodes[0].role_id,kind:'REMOVE'}].map((x,i)=>`<fieldset><legend>${i===org.edges.length?'增加一条关系（可选）':'关系 '+(i+1)}</legend><label>起点 <select name="edge-${i}-from">${options(x.from)}</select></label><label>关系 <select name="edge-${i}-kind">${Object.entries(kinds).map(([k,v])=>`<option value="${k}" ${x.kind===k?'selected':''}>${v}</option>`).join('')}</select></label><label>终点 <select name="edge-${i}-to">${options(x.to)}</select></label></fieldset>`).join('')}<label class="field"><span>修订依据</span><textarea name="reason" maxlength="1000" required></textarea></label><button type="submit" class="secondary">保存为修订草稿</button></form></details>`;
}
document.addEventListener('submit',async ev=>{
 if(ev.target.id!=='organization-form'||state.documentBusy||state.busy)return;ev.preventDefault();
 const d=new FormData(ev.target),org=state.materials.organization;
 const nodes=org.nodes.map((n,i)=>({role_id:n.role_id,...Object.fromEntries(['name','position','department'].map(k=>[k,d.get(`node-${i}-${k}`)]))}));
 const edges=Array.from({length:org.edges.length+1},(_,i)=>Object.fromEntries(['from','to','kind'].map(k=>[k,d.get(`edge-${i}-${k}`)]))).filter(x=>x.kind!=='REMOVE');
 state.documentBusy=true;
 try{useMaterials(await fetchJSON('/organization-edit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({base:materialReference(),nodes,edges,reason:d.get('reason')})}));}catch(err){state.error=err.message;}finally{state.documentBusy=false;render();}
});

function organizationCitation(ref){
 const split=ref.indexOf('#'),sid=ref.slice(0,split),span=ref.slice(split+1);
 const sources=(state.page==='entry'||state.page==='cases')?state.materials?.sources:state.current?.artifacts.filter(a=>a.artifact_type==='SOURCE_MATERIAL').map(a=>a.content);
 const source=sources?.find(s=>s.source_id===sid),part=source?.excerpts?.find(x=>x.quote_span===span);
 return `<p class="source-ref">${e(source?.filename||source?.title||sid)} · ${e(span)}</p>${part?`<blockquote>${e(part.text)}</blockquote>`:''}`;
}
