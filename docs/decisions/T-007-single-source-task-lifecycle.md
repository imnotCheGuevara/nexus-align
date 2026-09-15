# Decision T-007: Single-Source Task Lifecycle

- 生效状态：PR #12 已合并时为 Accepted；否则为 Proposed
- 日期：2026-09-14
- 决策人：Yang 提案；等待非作者 Review
- 关联 Issue / PR：Issue #8 / PR #12 / `TASKS.md` T-007
- 生效证据：GitHub PR #12 的 merged 状态

## 背景

仓库曾同时在 GitHub Issue/PR、`TASKS.md`、Decision 和 handoff 中维护负责人及 `REVIEW/DONE` 状态。T-001 与 T-002 已经由团队批准并合并，但事后状态同步仍产生 PR #11；同步分支更新后，GitHub 又按保护规则撤销旧提交上的批准，导致同一事实需要重复审批。

## 备选方案

1. 保留多处状态并继续人工同步：信息直观，但容易漂移并制造重复 PR。
2. 降低分支保护，允许状态提交绕过最新 Review：步骤少，但削弱真正代码变更的安全门。
3. 以 GitHub Issue/PR 为实时状态唯一来源，并减少 handoff：保留安全门，同时删除重复行政步骤。

## 决定

采用方案 3：

- GitHub Issue/PR 保存负责人、状态、Review、CI 和完成证据。
- `TASKS.md` 只保存稳定任务、依赖、Issue 链接和验收产物。
- 原任务 PR 使用 `Closes #<Issue>`；合并即代表任务完成并关闭 Issue。
- 决策文件使用条件式生效状态：关联 PR 已合并时为 Accepted，否则为 Proposed。
- 不再创建只修改 `REVIEW/DONE` 或 `Proposed/Accepted` 的状态同步 PR。
- 正常完成记录保存在 PR；handoff 仅用于暂停、换人、复杂集成或发布。
- 保留非作者 Review、Required checks、管理员保护和禁止直接推送 `main`。

## 后果

- 减少重复文档、重复审批和过期状态。
- Codex 每项任务只需实时读取目标 Issue/PR，而不必加载全局状态文件和全部 handoff。
- 历史 handoff 保持当时快照，不再回写为最新状态。
- T-001/T-002 的现有状态漂移在 PR #12 中一次性校正；PR #11 在 PR #12 合并后可以关闭为 superseded。

## 重新评估条件

- GitHub 不再是团队正式协作平台；
- 比赛或组织要求仓库内离线保存完整任务状态；
- 自动关闭 Issue 或分支保护无法稳定工作；
- 团队规模扩大，需要独立项目管理系统。
