# Handoff: Wang GitHub Account Migration

- 日期：2026-09-12
- 负责人：Yang / `@imnotCheGuevara`
- Issue：#8 / `TASKS.md` T-007
- 分支：`docs/yang-development-process`
- 状态：REVIEW

## 任务目标

将 Wang 的仓库身份从旧 GitHub 账号 `@wyh13976722402-art` 迁移到新账号 `@yehouwang-dev`，同步访问权限、任务负责人和 CODEOWNERS，并保留邀请接受与 Review 的人工确认路径。

## 已完成

- 已确认 `@yehouwang-dev` 是可访问的 GitHub 用户账号。
- 已向 `@yehouwang-dev` 发出 `nexus-align` 私有仓库 Write 权限邀请。
- 已从仓库移除旧账号 `@wyh13976722402-art`。
- 已更新 T-004、T-005、开发流程、决策记录、全局交接和 CODEOWNERS 中的 Wang 账号映射。
- 已更新仓库检查脚本中的预期团队账号。

## 主要文件

- `.github/CODEOWNERS`：将 Wang 的路径责任迁移到新账号。
- `TASKS.md`：更新 T-004 与 T-005 的 Wang 负责人账号。
- `docs/DEVELOPMENT_PROCESS.md`：更新三人账号映射和邀请状态。
- `docs/decisions/002-development-ownership-and-delivery-gates.md`：更新 Proposed 分工中的账号。
- `docs/decisions/003-github-quality-gates-and-code-ownership.md`：更新治理账号和 Review 前置条件。
- `docs/HANDOFF.md`：更新当前账号状态和最近交接。
- `scripts/check_repo.py`：验证新账号出现在 CODEOWNERS 中。

## 运行方法

```bash
python3 scripts/check_repo.py
python3 -m compileall -q scripts work
git diff --check
```

## 验证结果

- GitHub API：旧账号已不在仓库协作者列表中。
- GitHub API：新账号邀请存在，权限为 Write，状态为等待接受。
- `python scripts/check_repo.py`：未执行，当前环境没有名为 `python` 的命令。
- `python3 scripts/check_repo.py`：通过，15 个必需文件完整。
- `python3 -m compileall -q scripts work`：通过，无输出。
- `git diff --check`：通过，无空白错误。

## 未完成与已知问题

- `@yehouwang-dev` 尚未接受邀请，因此目前不会出现在已加入的协作者列表中。
- 接受邀请前无法将 Wang 添加为 PR #7 Reviewer。
- 历史交接文件保留当时使用旧账号的事实，不回写历史记录。

## 风险与待确认项

- 账号映射已按项目负责人提供的信息更新；邀请接受仍必须由 Wang 本人完成，不能把“已邀请”视为“已加入”。
- PR #7 合并前，新 CODEOWNERS 尚未进入 `main`。

## 下一步

1. Wang 登录 `@yehouwang-dev` 接受仓库邀请。
2. Yang 确认新账号出现在协作者列表中，并为 PR #7 请求 Wang Review。
3. 至少一位非作者批准且 Required checks 通过后，再由项目负责人决定是否合并 PR #7。
