# Nexus Align Tasks

状态使用：`TODO`、`IN PROGRESS`、`BLOCKED`、`REVIEW`、`DONE`。

| ID | 任务 | 负责人 | 状态 | 验收产物 |
| --- | --- | --- | --- | --- |
| T-001 | 团队确认问题边界与目标用户 | Yang | REVIEW | 一页问题定义、明确不做什么、团队确认记录 |
| T-002 | 冻结 MVP 流程与 Decision Object Schema | Yang | TODO | Schema、状态流、失败状态、示例输入输出 |
| T-003 | 准备四份可公开使用的模拟输入材料 | He | TODO | 可追溯的模拟数据包与来源说明 |
| T-004 | 建立最小可运行工程骨架 | Wang | TODO | 本地启动命令、示例环境变量、健康检查 |
| T-005 | 实现端到端最小 Demo | Wang（后端主责）/ He（前端主责） | TODO | 从议题输入到 Meeting Gate 的可重复演示 |
| T-006 | 建立评估与演示指标 | Yang | TODO | Meeting-hours saved、decision latency、安全门槛和测试样例 |
| T-007 | 制定三人开发流程与责任边界 | Yang | REVIEW | 精确到人的开发流程、阶段门、交付物、验证与交接说明 |

## 认领规则

- 修改负责人和状态时同时关联 GitHub Issue 或 PR。
- 一个人同时只保留一个主要 `IN PROGRESS` 任务。
- 阻塞超过一天时改为 `BLOCKED`，写明原因、需要谁提供什么信息。
- 新增功能前先确认是否属于 T-001/T-002 已定义的边界。
