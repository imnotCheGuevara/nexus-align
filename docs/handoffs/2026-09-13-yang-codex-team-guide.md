# Handoff: Consolidated Codex Instructions

- 日期：2026-09-13；2026-09-14 补充 GitHub 连接流程
- 负责人：Yang / `@imnotCheGuevara`
- Issue：#8 / PR #12 / T-007 的协作补充材料（对应任务表改动尚未进入 `main`）
- 分支：`docs/yang-codex-team-guide`
- 状态：REVIEW

## 任务目标

将原仓库规则与 GitHub 连接说明合并为一份直接供 Codex 自动加载的精简指令，减少每次任务重复读取 README、全局交接和长篇指南造成的上下文占用。

## 已完成

- 将协作规则、GitHub bootstrap、产品安全边界、开发、验证、交接、PR 和 Review 合并进根目录 `AGENTS.md`。
- 把 GitHub 验证限定为新环境、认证失败或远端操作时执行，避免每个任务重复检查。
- 把启动读取改为任务定向加载：只读目标任务、Issue/PR、相关决策和最新任务交接。
- 明确默认不读取所有 handoff、所有 decision、PDF、README 或全局 HANDOFF。
- 删除 320 行、面向人的 `docs/CODEX_TEAM_GUIDE.md`，避免维护重复规则。
- 按项目负责人要求删除已被新版替代的远端分支 `docs/yang-development-process`；关闭的 PR #7 仅保留历史记录。
- 更新 README，使其不再要求 Codex 每次完整读取多份项目文档。
- 保留 GitHub 账号、安全、Cloud 授权和 `@codex review` 的必要规则。

## 主要文件

- `AGENTS.md`：唯一的仓库级 Codex 持久指令。
- `README.md`：将 Codex 启动说明改为按任务定向加载。
- `docs/handoffs/2026-09-13-yang-codex-team-guide.md`：本任务交接。
- `docs/CODEX_TEAM_GUIDE.md`：已删除，其必要内容已压缩进 `AGENTS.md`。

## 运行方法

```bash
python3 scripts/check_repo.py
python3 -m compileall -q scripts work
git diff --check
git status --short
```

## 验证结果

- `AGENTS.md` 精简度与关键口径检查：通过；97 行、5822 bytes，唯一持久指令中包含定向加载、GitHub、产品边界、开发、验证、交接和 Review 规则。
- `python scripts/check_repo.py`：当前环境没有 `python` 命令，未执行。
- `python3 scripts/check_repo.py`：通过，9 个必需文件完整。
- `python3 -m compileall -q scripts work`：通过，无输出。
- `git diff --check`：通过，无空白错误。
- GitHub 权限检查：通过；Yang 为 Admin，Wang 与 He 为 Write，待处理仓库邀请为 0。
- OpenAI 官方文档核对：通过；Cloud 流程按“连接 GitHub、选择仓库、创建环境、运行任务、检查结果”编写，PR Review 入口与限制已记录。
- GitHub：分支 `docs/yang-codex-team-guide` 已推送，PR #12 已创建，首轮 `validate` CI 通过。
- 远端旧版检查：`docs/yang-development-process` 已删除；新版分支和 PR #12 保持存在。

## 未完成与已知问题

- PR #12 尚未经过其他组员 Review，也尚未合并到 `main`。
- `AGENTS.md` 不保存易过期的 PR/Issue 状态；Codex 只在任务需要时实时读取目标记录。
- 每位组员仍需在自己的电脑和 Codex/ChatGPT 账号内亲自完成 GitHub 授权；本任务无法代替他人完成登录、Passkey、Touch ID 或二次验证。

## 风险与待确认项

- 当前 `main` 已包含 T-001 评审稿，但 Decision T-001 仍应以仓库当前状态和目标 PR 为准；T-002 尚未合并。
- 本地 Git 凭据与 Codex Cloud GitHub App 授权彼此独立，一边连接成功不能证明另一边可用。
- 过度压缩可能丢失任务细节，因此 `AGENTS.md` 保留按任务读取 Issue、决策和 handoff 的要求，而不是禁止补充上下文。
- 旧远端分支的提交仍可从本地同名分支或关闭的 PR #7 历史定位；如确有需要可重新推送恢复，`main` 未因此删除任何文件。

## 下一步

1. Wang 或 He Review PR #12，检查根目录 `AGENTS.md` 的规则和上下文预算是否合适。
2. Review 通过后，由项目负责人决定是否合并；作者不自行合并。
3. 合并后，Wang 与 He 从最新 `main` clone/pull，并在新 Codex 会话中让 Codex 概述已加载指令。
4. 两人仅在首次环境配置时完成 GitHub 连接验证，不在每项任务重复导入长文档。
