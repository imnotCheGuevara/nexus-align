# Handoff: Codex Instructions and Single-Source Workflow

- 日期：2026-09-13；2026-09-14 完成 GitHub 连接与流程去重
- 负责人：Yang / `@imnotCheGuevara`
- Issue / PR：Issue #8 / PR #12 / `TASKS.md` T-007
- 分支：`docs/yang-codex-team-guide`
- 交接原因：INTEGRATION
- 当时状态：REVIEW

## 任务目标

建立一份由 Codex 自动加载的精简仓库指令，并取消 GitHub、`TASKS.md`、Decision 和 handoff 之间的重复状态维护。

## 已完成

- 将 GitHub bootstrap、产品安全边界、实现、验证和 Review 规则集中到根目录 `AGENTS.md`。
- 将 `AGENTS.md` 从 97 行、5822 bytes 压缩为 71 行、4833 bytes。
- 将 GitHub Issue/PR 设为负责人、状态、Review 和 CI 的唯一实时来源。
- 将 `TASKS.md` 改为只保存任务、Issue、依赖和验收产物的稳定路线图。
- 规定原任务 PR 使用 `Closes #<Issue>`；合并即完成任务并关闭 Issue，不再创建状态同步 PR。
- 决策使用条件式生效状态：关联 PR 已合并时为 Accepted，否则为 Proposed。
- 正常完成记录保存在 PR；handoff 仅用于暂停、换人、复杂集成或发布。
- 将 T-001 和 T-002 文档一次性校正为已由 PR #9/#10 批准并合并的事实。
- 保留恢复后的 `docs/yang-development-process` 旧分支作为 T-007 内容来源，不再整分支合并或删除。

## 主要文件

- `AGENTS.md`：唯一 Codex 持久指令。
- `CONTRIBUTING.md`：单一 Issue/PR 生命周期。
- `TASKS.md`：无负责人和状态列的稳定路线图。
- `.github/PULL_REQUEST_TEMPLATE.md`：`Closes #` 与条件式 Decision 生效。
- `docs/decisions/T-007-single-source-task-lifecycle.md`：流程去重决策。
- `docs/HANDOFF.md`、`docs/handoffs/TEMPLATE.md`：按需恢复与特殊交接。

## 运行方法

```bash
python3 scripts/check_repo.py
python3 scripts/validate_decision_objects.py
python3 -m unittest discover -s tests -v
python3 -m compileall -q scripts tests work
git diff --check
```

## 验证结果

- `python3 scripts/check_repo.py`：通过，9 个必需文件完整。
- Decision Object 示例校验：通过，2 个示例有效。
- 单元测试：通过，16 项全部成功。
- Python 编译检查：通过。
- `git diff --check`：通过，无空白错误。
- 旧远端分支：已验证存在于提交 `b63e041`。
- PR #9/#10：已验证均由 Wang 与 He Approve 后合并。

## 未完成与已知问题

- PR #12 需要非作者 Review 最新提交并合并后，新流程才正式生效。
- Issue #1/#2 仍因旧流程保持打开；可由 PR #12 合并时一次性关闭。
- PR #11 是旧流程产生的状态同步 PR；PR #12 合并后可关闭为 superseded。
- 精简三人责任与阶段门文档仍需从旧分支选择性迁移，不能整分支合并。

## 风险与待确认项

- 历史 handoff 继续保留当时的 `REVIEW` 快照；它们不代表当前状态。
- 本地 Git 凭据与 Codex Cloud GitHub 授权彼此独立，组员仍需在各自环境首次授权。
- 不应为了减少审批而关闭最新提交 Review、Required checks 或管理员分支保护。

## 下一步

1. 推送 PR #12 的最新流程修改，并让 Wang 或 He Review。
2. PR #12 合并后关闭 PR #11，并确认 Issue #1/#2 已关闭。
3. 从最新 `main` 单独制作精简 T-007 人员职责与阶段门 PR。
4. 再以独立治理 PR 选择性迁移 Dependabot、CI、Security 和 CODEOWNERS。
