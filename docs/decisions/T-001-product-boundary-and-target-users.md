# Decision T-001: Product Boundary and Target Users

- 状态：Accepted
- 日期：2026-09-13
- 决策人：Yang、Wang、He
- 关联 Issue / PR：Issue #1 / PR #9 / `TASKS.md` T-001

## 背景

Nexus Align 已有“减少不必要会议”和 12-Agent 候选架构，但团队需要先冻结具体问题、目标用户、首个场景和不做范围。否则后续 Schema、工程骨架、前端 Demo 和评估指标会各自扩大产品边界。

## 备选方案

1. 做通用会议助手：覆盖录音、转写、总结和待办，容易理解，但与现有会议工具重叠，无法突出会议前的决策准备。
2. 做决策前置协作 Agent：先补证据、定向路由和异步澄清，再判断是否需要最小会议，边界更窄且与当前架构一致。
3. 做自动决策系统：减少人工参与，但会越过权责与风险边界，不适合当前项目。

## 决定

采用方案 2：以跨职能项目的项目负责人或议题发起人为主要用户，以共享资源冲突作为首个验证场景。系统负责形成可追溯的 Decision Object、异步消解信息缺口并给出 Meeting Gate 建议；真人保留批准、修改、否决和最终决策权。

完整问题定义、用户、场景、不做范围和验收边界见 `docs/PRODUCT_BOUNDARY.md`。

## 明确排除

- 通用会议录音、转写和会后摘要；
- 代替组织角色作最终决定或承担责任；
- 把未回复、缺少证据或低置信度判断当作共识；
- 无差别向所有参与者广播全部信息；
- 在本决策中冻结技术栈和正式 Decision Object Schema。

## 后果

- T-002 至 T-006 必须以该边界为输入，新增功能需要说明与核心问题的关系。
- 首个 Demo 应优先验证资源冲突从议题输入到 Meeting Gate 的完整路径。
- 对高风险、低置信度、权责不清或必要角色不确定的情况必须保留人工复核。
- 若组员要求改变主要用户、首个场景或产品非目标，应先修改本决策并重新评审。

## 确认记录

| 成员 | GitHub | 状态 | 确认方式 |
| --- | --- | --- | --- |
| Yang | `@imnotCheGuevara` | 已确认 | PR #9 作者 |
| Wang | `@yehouwang-dev` | 已确认 | [PR #9 Approve](https://github.com/imnotCheGuevara/nexus-align/pull/9#pullrequestreview-5190234633) |
| He | `@evelyn00556` | 已确认 | [PR #9 Approve](https://github.com/imnotCheGuevara/nexus-align/pull/9#pullrequestreview-5191397851) |

PR #9 的两位 Reviewer 均批准当前评审提交，PR 于 2026-09-14 合并；本决策据此改为 `Accepted`。

## 重新评估条件

- 比赛赛道、官方交付要求或目标用户证据发生变化；
- 首个场景无法提供合法、可公开且足够完整的模拟材料；
- 评估发现 Meeting Gate 无法比普通会议流程产生可解释的改进；
- 团队一致同意调整产品核心问题或真人决策边界。
