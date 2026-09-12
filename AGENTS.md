# Nexus Align Codex Working Agreement

本文件适用于整个仓库。所有 Codex 任务在开始前都必须读取并遵守。

## 1. 开始任务前

- 阅读 `README.md`、`TASKS.md`、`docs/HANDOFF.md` 和与任务有关的最新交接文件。
- 运行 `git status --short --branch`，确认当前改动和分支。
- 不得直接在 `main` 上开发或推送；每项任务使用独立分支。
- 将每项任务绑定到一个明确的 GitHub Issue，同时同步 `TASKS.md` 的负责人、状态和验收条件。
- 如果需求会改变产品核心边界、12-Agent 划分或 Decision Object 契约，先记录为待决策事项，不得静默修改。

## 2. 实施规则

- 只修改完成当前任务所需的文件，保留其他组员的未提交改动。
- 先理解现有结构，再做最小、可解释的修改；不要顺手大规模重构。
- 关键事实、Agent 输出和产品文档必须区分：已验证事实、假设、待确认项。
- 不得把“未回复”视为“同意”，不得把“缺少证据”视为“已有共识”。
- 高风险、低置信度、权责不清或必要角色不确定时，必须保留人工复核路径。
- 不得提交密钥、令牌、密码、真实个人信息或受限制数据。

## 3. 验证规则

- 运行与修改范围相符的测试、lint、构建或文档生成检查。
- 最低仓库检查：`python scripts/check_repo.py`。
- 修改 Python 文件后运行：`python -m compileall -q scripts work`。
- 修改 PDF 生成脚本后，必须重新生成 PDF、渲染页面并检查裁切、重叠、乱码和页码。
- 不得声称检查通过，除非在当前任务中实际执行并记录了结果。

## 4. 交接规则

- 每项完成或暂停的任务都在 `docs/handoffs/` 新增一个交接文件，命名格式：`YYYY-MM-DD-姓名-任务.md`。
- 交接必须写明：任务目标、已完成内容、主要文件、运行方法、验证结果、未完成内容、风险和下一步。
- 重大产品或技术决策写入 `docs/decisions/`，不要只留在聊天记录中。
- 只有项目负责人维护 `docs/HANDOFF.md` 的全局摘要；组员避免同时修改该文件造成冲突。

## 5. Git 与 Pull Request

- 分支命名：`feat/<name>-<topic>`、`fix/<name>-<topic>`、`docs/<name>-<topic>` 或 `chore/<name>-<topic>`。
- 提交信息使用简短动词开头，例如 `docs: add repository handoff workflow`。
- 提交前检查 `git diff --check` 和 `git status --short`。
- Pull Request 中必须写明关联 Issue、`TASKS.md` 编号、范围、验证结果、风险和对应交接文件。
- 创建 Pull Request 后指定至少一位非作者 Reviewer；Required checks 和至少一位组员 review 通过前不得合并。
- 不得自行合并 Pull Request，除非用户或项目负责人明确要求。
- 遇到冲突时先理解双方改动，不得用覆盖式命令丢弃他人工作。

## 6. Codex 最终汇报

最终回复需要简洁列出：完成结果、验证命令与结果、重要文件、遗留问题，以及需要人工完成的 GitHub 操作。
