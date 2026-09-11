# Contributing

## 标准流程

1. 在 Issue 或 `TASKS.md` 中确认任务、负责人和验收条件。
2. 同步主分支：

   ```bash
   git switch main
   git pull --ff-only
   ```

3. 创建任务分支：

   ```bash
   git switch -c feat/<name>-<topic>
   ```

4. 完成修改，并运行：

   ```bash
   python scripts/check_repo.py
   python -m compileall -q scripts work
   git diff --check
   ```

5. 在 `docs/handoffs/` 新增交接文件。
6. 提交并推送当前分支：

   ```bash
   git add <本任务文件>
   git commit -m "type: concise description"
   git push -u origin HEAD
   ```

7. 创建 Pull Request，并邀请至少一位组员检查。

## Pull Request 要求

- 一个 PR 只处理一个清晰主题。
- 写明关联 Issue、改动范围、验证结果和交接文件。
- 不得混入无关格式化或重构。
- 不得提交密钥、令牌、真实客户数据或个人信息。
- 合并前解决 review 意见，并确保 CI 通过。

## 文档责任

- `README.md`：长期稳定的项目入口。
- `TASKS.md`：当前任务和负责人。
- `docs/HANDOFF.md`：由项目负责人维护的全局状态。
- `docs/handoffs/`：每项任务的具体交接。
- `docs/decisions/`：需要长期保留的产品或技术决策。
