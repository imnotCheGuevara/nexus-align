# Project Resume Guide

本文件只提供仓库级恢复入口，不保存易过期的负责人、Review 或任务状态。

## 状态来源

- 当前负责人、进度、Review 和 CI：查看对应 GitHub Issue/PR。
- 稳定任务路线与依赖：查看 `TASKS.md`。
- 已接受的产品或技术规则：查看 `docs/decisions/` 及其已合并 PR。
- 暂停、换人、复杂集成或发布上下文：按需查看匹配的 `docs/handoffs/` 文件。

## 已建立的产品基础

- Nexus Align 聚焦会议前的决策准备，真人保留权力、责任、覆盖权和最终决定。
- T-001 产品边界由合并的 PR #9 记录。
- T-002 Decision Object V1、MVP Flow、示例、校验器和测试由合并的 PR #10 记录。
- 12-Agent 架构仍需以对应决策和目标任务的实时状态为准。

## 恢复工作

1. 读取根目录 `AGENTS.md`。
2. 打开目标任务的 GitHub Issue/PR。
3. 读取 `TASKS.md` 对应行和相关 Accepted Decision。
4. 只有任务确实需要时，才读取最新匹配 handoff。
5. 从最新 `main` 创建独立分支并运行任务相关检查。

不要根据本文件推断某项任务仍在进行或已经完成；GitHub 是实时状态源。
