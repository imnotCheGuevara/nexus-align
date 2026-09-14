# Handoff: T-002 Decision Object and MVP Flow

- 日期：2026-09-13
- 负责人：Yang / `@imnotCheGuevara`
- Issue：#2 / PR #10 / `TASKS.md` T-002
- 分支：`feat/yang-t002-decision-object`
- 状态：REVIEW

## 任务目标

定义可程序校验、带明确版本号的 Decision Object，并冻结从议题输入、证据与缺口、相关角色、定向澄清、冲突、Consensus Readiness、Meeting Gate 到真人确认或覆盖的 MVP 状态流。

## 已完成

- 新增 JSON Schema Draft 2020-12 契约，版本为 `1.0.0`。
- 明确输入、证据、已验证事实、假设、待确认项、角色、定向交互、冲突、Readiness、Gate、人工动作、失败和状态历史字段。
- 将第一版 14 个平铺状态和 10 个条件简化为 10 个 Stage、7 个 Status 和 8 个自动推导 Flag。
- 强制高风险、已评估置信度低于 `0.70`、权责不清和必要角色不确定进入人工路径。
- 将 Meeting Gate 固定为建议输出；Schema 只允许 `HUMAN` 记录最终确认或覆盖。
- 增加正常不开会与高风险人工升级两份完整合成示例。
- 增加 JSON Schema 与语义校验器，检查跨引用、唯一 ID、内容推导条件、状态历史和安全路由。
- 增加 16 项自动测试，覆盖两个有效示例、`0.69`/`0.70` 边界、合法失败/覆盖，以及关键无效状态拒绝。
- 更新 CI，在 Pull Request 中安装依赖、校验示例并运行测试。
- 将 T-002 同步为 Yang 负责、`REVIEW` 状态，并新增 Proposed Decision T-002。
- 2026-09-14 根据团队反馈完成简化审查：上述核心实现和说明从 3,078 行降至 1,583 行，减少 1,495 行（约 49%），未删除人工门控与证据边界。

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
- `.venv/bin/python -m unittest discover -s tests -v`：通过，16 项测试全部成功。
- `git diff --check`：通过，无空白错误。
- 以上结果均在当前任务、当前分支实际执行；未把尚未运行的远程 CI 写成通过。

## 未完成与已知问题

- 简化结果已推送到 PR #10，PR 保持 Draft；等待项目负责人确认方向后再请求正式 Review。
- T-001 已由 Yang、Wang 与 He 批准，产品边界 PR #9 已合并；状态同步 PR #11 等待 Review/合并。
- 当前两份示例为合成数据，不替代 T-003 的正式模拟数据包。
- 尚未实现前端、12-Agent 编排、持久化、真实集成或 T-005 Demo。
- `0.70` 是 MVP 路由阈值，尚未由 T-006 测试集校准。

## 风险与待确认项

- 若后续决策改变 T-001 的目标用户、共享资源冲突场景或不做范围，需要重新检查字段和流程说明。
- JSON Schema 无法独立表达跨数组引用和全部状态边；实现方必须运行本仓库校验器或实现等价规则。
- `HUMAN` 类型证明记录来源是人工动作，但真实身份、权限和签名验证属于后续工程与权限设计。
- T-002 在 Wang 与 He Review 前保持 Proposed/REVIEW，不得写成 Accepted/DONE。

## 下一步

1. 项目负责人确认简化方向后，由 Yang 将 PR #10 从 Draft 转为 Ready，并请求 `@yehouwang-dev` 与 `@evelyn00556` Review Schema、安全路由、示例与测试。
2. 两位 Reviewer 无异议后，再由项目负责人决定是否接受和合并 T-002。
3. T-003/T-004 使用本契约准备模拟数据与最小工程，并运行同一校验入口。
