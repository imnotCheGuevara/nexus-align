# Handoff: T-003 Synthetic Input Materials

- 日期：2026-09-14
- 负责人：He / `@evelyn00556`
- Issue：#3 / PR #13 / `TASKS.md` T-003
- 分支：`feat/evelyn-t003-synthetic-inputs`
- 状态：REVIEW

## 任务目标

为共享资源冲突场景准备四份可公开、可追溯、不含真实敏感信息的模拟输入材料。材料需覆盖不同角色视角、稳定的 `source_id` 与 `quote_span` 引用、至少一个语义冲突和一个真实决策冲突。

## 已完成

- 新增 Orbit 项目负责人、Lantern 风险负责人、设计资源负责人、组合优先级审批者四份独立 JSON 材料。
- 用 `package.json` 记录公开使用声明、角色视角、来源路径、可追溯主张和预期冲突。
- 显式加入 `P0` 定义差异的语义冲突，以及 44 小时需求与 36 小时容量之间的资源决策冲突。
- 保留异步化解候选：Orbit 可把 8 小时移至提前空档；不把该候选写成最终决定。
- 说明全部名称、日期、金额、角色和事件均为虚构，不包含真实个人、客户或生产数据。
- 新增校验脚本和 7 项回归测试，自动检查四份材料、角色隔离、公开数据声明及所有引用。
- 根据 PR #13 Review 补充 `quote_span` 非空字符串约束，并覆盖缺失、空字符串和纯空白编号三类退化。
- 根据第二轮 Review 恢复 `quote_span` 唯一性检查，并新增同一来源重复编号的反例测试。

## 主要文件

- `examples/synthetic-inputs/shared-design-capacity/package.json`：数据包索引、来源、主张和冲突引用。
- `examples/synthetic-inputs/shared-design-capacity/source.*.json`：四份不同角色视角的原始模拟材料。
- `examples/synthetic-inputs/shared-design-capacity/README.md`：来源、合成方法、信息边界和使用说明。
- `scripts/validate_synthetic_inputs.py`：T-003 数据包一致性和引用校验入口。
- `tests/test_synthetic_inputs.py`：有效包、悬空 quote span 和冲突覆盖测试。
- `TASKS.md`：关联 Issue #3，并同步负责人和 Review 状态。

## 运行方法

```bash
python scripts/validate_synthetic_inputs.py
python -m unittest discover -s tests -v
python scripts/check_repo.py
python -m compileall -q scripts work
git diff --check
```

## 验证结果

- `.venv/bin/python scripts/validate_synthetic_inputs.py`：通过，4 份材料及全部引用有效。
- `.venv/bin/python scripts/validate_decision_objects.py`：通过，既有 2 份 Decision Object 示例有效。
- `.venv/bin/python -m unittest discover -s tests -v`：通过，23 项测试全部成功，其中 T-003 新增 7 项。
- `python scripts/check_repo.py`：通过，9 个必需文件完整。
- `.venv/bin/python -m compileall -q scripts work`：通过，无输出。
- `git diff --check`：通过，无空白错误。
- GitHub Actions `Repository Check`（run #20）：通过。

## 未完成与已知问题

- PR #13 已创建并请求 Yang 与 Wang Review；尚未获得非作者批准或合并。
- 本数据包是原始输入，不是完整 Decision Object；T-005 需要把材料转换为符合 V1 契约的运行结果。

## 风险与待确认项

- `expected_conflicts` 是测试元数据，不代表 Agent 已作最终判断或真人已同意分配方案。
- 合成数据只验证流程和追溯能力，不能证明真实组织中的角色、容量或优先级规则有效。
- 若 T-002 契约在 Review 后改变引用方式，T-005 映射本数据包时需重新检查。

## 下一步

1. 由非作者检查公开使用声明、四种角色视角、两类冲突和引用完整性。
2. 处理 Review 意见，并确认最新提交的 GitHub Actions 继续通过。
3. 由项目负责人合并 PR #13；不要自行合并。
