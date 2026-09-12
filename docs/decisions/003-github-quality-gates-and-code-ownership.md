# Decision 003: GitHub Quality Gates and Code Ownership

- 状态：Accepted
- 日期：2026-09-12
- 决策人：项目负责人 Yang
- 关联 Issue / PR：Issue #8 / PR #7

## 背景

仓库已有 PR 模板、基础 CI 和 `main` 分支保护，但 CI 不是必需检查，管理员可绕过保护；GitHub Issue、`TASKS.md` 和 CODEOWNERS 也未反映已确认的三人账号与职责。仅靠文字约定不足以防止错误合并和任务漂移。

## 备选方案

1. 只保留文档约定：变更最少，但无法由 GitHub 强制执行。
2. 强化现有分支保护和路径责任：保留轻量流程，同时让 CI、Review、Issue 和账号映射可验证。
3. 引入复杂发布流水线和多环境审批：控制更强，但超出当前三人比赛项目需要。

## 决定

采用方案 2：

- 每项任务必须同时对应 GitHub Issue 与 `TASKS.md` 条目。
- Yang 使用 `@imnotCheGuevara`；Wang 使用 `@yehouwang-dev`；He 使用 `@evelyn00556`。
- CODEOWNERS 按治理、后端 Agent、前端 Demo 和共享文档划分 Review 路由。
- `main` 立即强制 Pull Request、至少一人批准、最近推送由他人批准、讨论解决和 `validate` 检查。
- PR #7 合并后再启用 Required Code Owner Review；合并前基线 CODEOWNERS 只有 PR 作者本人，提前启用会形成无法由非作者满足的门槛。
- 分支保护对管理员同样生效，并继续禁止强推、删除，保持线性历史。
- 仓库只保留 Squash merge，并在合并后自动删除来源分支。
- 关闭空白 Issue，启用 Dependabot alerts 和每周依赖更新。

## 后果

- 正面影响：任务、账号、Review 和自动检查形成同一条可追溯链路；失败 CI 不能被忽略。
- 代价：管理员也不能跳过门槛；Wang 或 He 至少一人需要及时 Review。
- 风险：CODEOWNERS 使用计划目录，未来实际目录变化时必须同步更新。
- 当前 PR #7 在 CODEOWNERS 合入 `main` 前不会自动应用新路径规则，因此本次需手动指定 Reviewer，并将 Code Owner 强制门延后到合并后开启。
- Wang 的新账号必须先接受仓库邀请，之后才能为 PR #7 请求其 Review；邀请待接受期间由 He 保持非作者 Reviewer 路径。

## 重新评估条件

- 团队账号、角色或目录结构发生变化。
- 比赛交付平台不支持 GitHub PR 流程。
- CI 平均耗时影响短周期迭代，或检查出现持续误报。
- 团队需要发布分支、自动部署或多环境审批。
