# Nexus Align Tasks

本文件只保存稳定路线图。负责人、状态、Review 和 CI 结果以对应 GitHub Issue/PR 为准。

| ID | GitHub Issue | 任务 | 依赖 | 验收产物 |
| --- | --- | --- | --- | --- |
| T-001 | [#1](https://github.com/imnotCheGuevara/nexus-align/issues/1) | 确认问题边界与目标用户 | — | `docs/PRODUCT_BOUNDARY.md`、Decision T-001、团队审批记录 |
| T-002 | [#2](https://github.com/imnotCheGuevara/nexus-align/issues/2) | 冻结 MVP 流程与 Decision Object Schema | T-001 | Schema、MVP Flow、两个示例、语义校验器与自动测试 |
| T-003 | [#3](https://github.com/imnotCheGuevara/nexus-align/issues/3) | 准备四份可公开使用的模拟输入材料 | T-001、T-002 | 可追溯的模拟数据包与来源说明 |
| T-004 | [#4](https://github.com/imnotCheGuevara/nexus-align/issues/4) | 建立最小可运行工程骨架 | T-001、T-002 | 本地启动命令、示例环境变量、健康检查 |
| T-005 | [#5](https://github.com/imnotCheGuevara/nexus-align/issues/5) | 实现端到端最小 Demo | T-003、T-004 | 从议题输入到 Meeting Gate 的可重复演示 |
| T-006 | [#6](https://github.com/imnotCheGuevara/nexus-align/issues/6) | 建立评估与演示指标 | T-001、T-002；最终验证依赖 T-005 | Meeting-hours saved、decision latency、安全门槛和测试样例 |
| T-007 | [#8](https://github.com/imnotCheGuevara/nexus-align/issues/8) | 确认三人开发流程与仓库治理 | — | 精简职责、阶段门、Codex 协作与仓库治理规则 |

| T-008 | [#18](https://github.com/imnotCheGuevara/nexus-align/issues/18) | 支持文档上传与四组推荐案例 | T-002、T-005 | 文档解析、数据库预加载、下载与直接使用、组织架构切换及验证 |

## 使用规则

- 开始任务时打开对应 Issue，实时确认负责人、状态、范围和验收条件。
- 一个任务使用一个主要 Issue 和一个聚焦 PR；PR 使用 `Closes #<Issue>`。
- PR 合并后由 GitHub 自动关闭 Issue，不回写本表的负责人或状态。
- 依赖或验收产物发生长期变化时才修改本表。
