# Handoff: T-002 Decision Object and MVP Flow

- 日期：2026-09-13
- 负责人：Yang / `@imnotCheGuevara`
- Issue：#2 / PR 待创建 / `TASKS.md` T-002
- 分支：`feat/yang-t002-decision-object`
- 状态：REVIEW

## 任务目标

定义可程序校验、带明确版本号的 Decision Object，并冻结从议题输入、证据与缺口、相关角色、定向澄清、冲突、Consensus Readiness、Meeting Gate 到真人确认或覆盖的 MVP 状态流。

## 已完成

- 新增 JSON Schema Draft 2020-12 契约，版本为 `1.0.0`。
- 明确输入、证据、已验证事实、假设、待确认项、角色、定向交互、冲突、Readiness、Gate、人工动作、失败和状态历史字段。
- 冻结 14 个工作流状态、允许转移和 10 个显式条件。
- 强制高风险、已评估置信度低于 `0.70`、权责不清和必要角色不确定进入人工路径。
- 将 Meeting Gate 固定为建议输出；Schema 只允许 `HUMAN` 记录最终确认或覆盖。
- 增加正常不开会与高风险人工升级两份完整合成示例。
- 增加 JSON Schema 与语义校验器，检查跨引用、唯一 ID、内容推导条件、状态历史和安全路由。
- 增加 11 项自动测试，覆盖两个有效示例、合法失败/覆盖，以及关键无效状态拒绝。
- 更新 CI，在 Pull Request 中安装依赖、校验示例并运行测试。
- 将 T-002 同步为 Yang 负责、`REVIEW` 状态，并新增 Proposed Decision T-002。

## 主要文件

- `schemas/decision-object.v1.schema.json`：Decision Object V1 的机器可读契约。
- `docs/MVP_FLOW.md`：字段、状态、条件、人工边界、示例和版本规则。
- `scripts/validate_decision_objects.py`：Schema 与跨引用/状态语义校验入口。
- `examples/decision-objects/normal-no-meeting.json`：正常路径完整示例。
- `examples/decision-objects/human-escalation.json`：缺证据、低置信度、权责和角色不确定的人工升级示例。
- `tests/test_decision_object_schema.py`：有效与无效状态的自动测试。
- `docs/decisions/T-002-decision-object-and-mvp-flow.md`：T-002 的取舍与重新评估条件。
- `.github/workflows/repository-check.yml`：CI 中的 Schema 校验与测试。
- `TASKS.md`：T-002 负责人、状态和验收产物。

## 运行方法

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/validate_decision_objects.py
python -m unittest discover -s tests -v
python scripts/check_repo.py
python -m compileall -q scripts work
git diff --check
```

## 验证结果

- `python3 scripts/check_repo.py`：通过，9 个必需文件完整。
- `python3 -m compileall -q scripts work`：通过，无输出。
- `.venv/bin/python scripts/validate_decision_objects.py`：通过，2 个完整示例均有效。
- `.venv/bin/python -m unittest discover -s tests -v`：通过，11 项测试全部成功。
- `git diff --check`：通过，无空白错误。
- 以上结果均在当前任务、当前分支实际执行；未把尚未运行的远程 CI 写成通过。

## 未完成与已知问题

- PR 尚待创建；创建后需要补充本文件和 Decision T-002 的 PR 编号。
- T-001 仍为 Proposed/REVIEW；PR #9 的 CI 已通过，Wang 已 Approve，He 尚未 Review。
- 当前两份示例为合成数据，不替代 T-003 的正式模拟数据包。
- 尚未实现前端、12-Agent 编排、持久化、真实集成或 T-005 Demo。
- `0.70` 是 MVP 路由阈值，尚未由 T-006 测试集校准。

## 风险与待确认项

- 若 T-001 改变目标用户、共享资源冲突场景或不做范围，需要重新检查字段和流程说明。
- JSON Schema 无法独立表达跨数组引用和全部状态边；实现方必须运行本仓库校验器或实现等价规则。
- `HUMAN` 类型证明记录来源是人工动作，但真实身份、权限和签名验证属于后续工程与权限设计。
- T-002 在 Wang 与 He Review、T-001 依赖确认前保持 Proposed/REVIEW，不得写成 Accepted/DONE。

## 下一步

1. 推送 `feat/yang-t002-decision-object` 并创建关联 Issue #2 的 Pull Request。
2. 请求 `@yehouwang-dev` 与 `@evelyn00556` Review Schema、安全路由、示例与测试。
3. T-001 被接受后，复核本契约是否仍与产品边界一致；两位 Reviewer 无异议后再由项目负责人决定是否合并。
4. T-003/T-004 使用本契约准备模拟数据与最小工程，并运行同一校验入口。
