# Nexus Align Tasks

状态使用：`TODO`、`IN PROGRESS`、`BLOCKED`、`REVIEW`、`DONE`。

| ID | 任务 | 负责人 | 状态 | 验收产物 |
| --- | --- | --- | --- | --- |
| T-001 | [团队确认问题边界与目标用户](https://github.com/imnotCheGuevara/nexus-align/issues/1) | Yang / `@imnotCheGuevara` | REVIEW | `docs/PRODUCT_BOUNDARY.md`、Decision T-001、Wang 与 He 的确认记录 |
| T-002 | 冻结 MVP 流程与 Decision Object Schema（[#2](https://github.com/imnotCheGuevara/nexus-align/issues/2) / [PR #10](https://github.com/imnotCheGuevara/nexus-align/pull/10)） | Yang | REVIEW | `schemas/decision-object.v1.schema.json`、`docs/MVP_FLOW.md`、两个完整示例与自动校验测试 |
| T-003 | 准备四份可公开使用的模拟输入材料 | 待认领 | TODO | 可追溯的模拟数据包与来源说明 |
| T-004 | [建立最小可运行工程骨架](https://github.com/imnotCheGuevara/nexus-align/issues/4) | Wang / `@yehouwang-dev` | DONE | 本地启动命令、`.env.example`、健康检查、CI、任务交接（[PR #14](https://github.com/imnotCheGuevara/nexus-align/pull/14)） |
| T-005 | 实现端到端最小 Demo | 待认领 | TODO | 从议题输入到 Meeting Gate 的可重复演示 |
| T-006 | 建立评估与演示指标 | 待认领 | TODO | Meeting-hours saved、decision latency、安全门槛和测试样例 |

## 认领规则

- 修改负责人和状态时同时关联 GitHub Issue 或 PR。
- 一个人同时只保留一个主要 `IN PROGRESS` 任务。
- 阻塞超过一天时改为 `BLOCKED`，写明原因、需要谁提供什么信息。
- 新增功能前先确认是否属于 T-001/T-002 已定义的边界。
