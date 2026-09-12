# Handoff: Repository Governance

- 日期：2026-09-12
- 负责人：Yang / `@imnotCheGuevara`
- Issue：#8
- 分支：`docs/yang-development-process`
- 状态：REVIEW

## 任务目标

把 Yang、Wang、He 的实际 GitHub 账号、Issue 负责人、Review 路由和合并质量门固化到仓库与 GitHub 设置中，消除文档规则与平台强制规则之间的差距。

## 已完成

- 将 T-001 至 T-007 映射到 GitHub Issue，并按三人分工设置负责人。
- 为 PR #7 请求 Wang 与 He Review。
- 增加路径级 CODEOWNERS、完整状态标签和 Issue/PR 同步规则。
- 扩展 CI 的依赖安装、依赖一致性、编译与差异空白检查。
- 增加 Dependabot 每周更新配置，关闭普通贡献者的空白 Issue。
- 记录 GitHub 质量门与代码所有权决策。

## 主要文件

- `.github/CODEOWNERS`：三人账号与路径 Review 路由。
- `.github/workflows/repository-check.yml`：CI 质量检查。
- `.github/dependabot.yml`：依赖更新计划。
- `TASKS.md`：Issue、负责人和状态的单一映射表。
- `docs/decisions/003-github-quality-gates-and-code-ownership.md`：治理决策。

## 运行方法

```bash
python scripts/check_repo.py
python -m compileall -q scripts work
git diff --check
```

## 验证结果

- `python scripts/check_repo.py`：通过，15 个必需文件完整，实际 handoff 章节、三人 CODEOWNERS 与空白 Issue 配置均通过检查。
- `python -m compileall -q scripts work`：通过，无输出。
- `git diff --check`：通过，无空白错误。
- 三个 YAML 文件由 Ruby Psych 成功解析。
- 三人开发流程 PDF 已重新生成：12 页、A4；12 页全部渲染并完成目视检查，无裁切、重叠、乱码、黑方块或页码问题。
- GitHub API 已确认：`validate` 为严格必需检查，管理员保护开启，最近推送需由他人批准，仍要求一人批准、解决讨论、线性历史，并禁止强推和删除。
- GitHub 已确认只允许 Squash merge，合并后自动删除来源分支。
- Dependabot alerts 与自动安全修复已启用；PR #7 的 Wang、He Review 请求和 Issue #1 至 #8 的负责人映射已核对。

## 未完成与已知问题

- Wang 与 He 尚未在 PR #7 中提交 Review。
- Required Code Owner Review 必须等 PR #7 把三人 CODEOWNERS 合入 `main` 后再开启，避免只有 PR 作者本人能够满足旧规则。
- T-001 和 T-007 的团队内容确认尚未完成。
- 产品代码尚未建立，CI 暂无单元测试或端到端测试可运行。

## 风险与待确认项

- Wang 的可分配 GitHub 登录名是 `@wyh13976722402-art`；`WANGYEHOU` 不是当前可访问的登录名。
- Decision 002 仍为 Proposed；任务分配通知不等于成员已经接受最终职责。

## 下一步

1. Wang 与 He Review PR #7，并在 Issue #8 留下职责确认或调整意见。
2. 至少一位非作者批准且 `validate` 成功后，由 Yang 决定是否合并。
3. 合并后从最新 `main` 创建 T-002、T-003、T-004 的独立分支。
