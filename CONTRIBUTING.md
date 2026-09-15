# Contributing

## 单一任务流程

1. 在 GitHub Issue 中确认负责人、范围、依赖和验收条件。Issue/PR 是实时状态的唯一来源，`TASKS.md` 只提供稳定路线图。
2. 从最新 `main` 创建独立分支：

   ```bash
   git switch main
   git pull --ff-only
   git switch -c feat/<name>-<topic>
   ```

3. 完成最小范围修改，运行与改动相符的检查。最低要求：

   ```bash
   python3 scripts/check_repo.py
   git diff --check
   git status --short
   ```

4. Python、Schema、应用或 PDF 改动还必须运行对应测试、构建或视觉检查。
5. 推送分支并创建一个聚焦的 Pull Request，在正文中写 `Closes #<Issue>`。
6. 至少一位非作者检查最新提交；Required checks 和讨论全部通过后，由项目负责人决定是否合并。
7. PR 合并即代表任务完成并自动关闭 Issue。不要再创建只修改 `REVIEW/DONE` 或 `Proposed/Accepted` 的状态同步 PR。

## Decision 与 handoff

- 重大产品或技术选择写入 `docs/decisions/`。
- 决策在关联 PR 合并前属于 Proposed；PR 经人工批准并合并后自动生效为 Accepted，以合并记录作为证据。
- 只有任务暂停、转交负责人、复杂集成或发布时才新增 `docs/handoffs/` 文件。
- 正常完成内容、验证结果和风险直接保存在 PR，不再复制到 handoff。
- 历史 handoff 是当时快照，不要求随项目状态反复更新。

## Pull Request 要求

- 一个 PR 只处理一个 Issue 或明确主题。
- 写明范围、明确排除、实际验证结果、风险和回滚方法。
- 使用 `Closes #<Issue>`；如有特殊 handoff，再附路径。
- 不得混入无关格式化、重构、密钥、令牌或真实敏感数据。
- 不得自行合并自己的 PR，除非项目负责人明确授权且仓库保护规则允许。

## 文档责任

- `README.md`：稳定的项目入口和运行方式。
- `TASKS.md`：稳定路线图，不保存负责人或进行中状态。
- GitHub Issue/PR：负责人、状态、Review、CI 和完成证据。
- `AGENTS.md`：唯一的 Codex 持久指令。
- `docs/decisions/`：长期产品或技术决定。
- `docs/HANDOFF.md`：仓库级恢复入口，不复制实时任务状态。
- `docs/handoffs/`：仅保存必要的暂停、换人、集成或发布交接。
