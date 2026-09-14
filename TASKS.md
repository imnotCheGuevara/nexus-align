# Nexus Align Tasks

状态使用：`TODO`、`IN PROGRESS`、`BLOCKED`、`REVIEW`、`DONE`。

| ID | 任务 | 负责人 | 状态 | 验收产物 |
| --- | --- | --- | --- | --- |
| T-001 | [团队确认问题边界与目标用户](https://github.com/imnotCheGuevara/nexus-align/issues/1) | Yang / `@imnotCheGuevara` | DONE | `docs/PRODUCT_BOUNDARY.md`、Accepted Decision T-001、PR #9 的 Wang 与 He 审批记录 |
| T-002 | 冻结 MVP 流程与 Decision Object Schema（[#2](https://github.com/imnotCheGuevara/nexus-align/issues/2) / [PR #10](https://github.com/imnotCheGuevara/nexus-align/pull/10)） | Yang / `@imnotCheGuevara` | DONE | `schemas/decision-object.v1.schema.json`、`docs/MVP_FLOW.md`、两个完整示例、16 项测试与 Accepted Decision T-002 |
| T-003 | [准备四份可公开使用的模拟输入材料](https://github.com/imnotCheGuevara/nexus-align/issues/3) | He / `@evelyn00556` | TODO | 可追溯的模拟数据包与来源说明 |
| T-004 | 建立最小可运行工程骨架 | 待认领 | TODO | 本地启动命令、示例环境变量、健康检查 |
| T-005 | 实现端到端最小 Demo | 待认领 | TODO | 从议题输入到 Meeting Gate 的可重复演示 |
| T-006 | 建立评估与演示指标 | 待认领 | TODO | Meeting-hours saved、decision latency、安全门槛和测试样例 |

## 认领规则

- 修改负责人和状态时同时关联 GitHub Issue 或 PR。
- 一个人同时只保留一个主要 `IN PROGRESS` 任务。
- 阻塞超过一天时改为 `BLOCKED`，写明原因、需要谁提供什么信息。
- 新增功能前先确认是否属于 T-001/T-002 已定义的边界。
