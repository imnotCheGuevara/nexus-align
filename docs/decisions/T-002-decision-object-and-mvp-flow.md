# Decision T-002: Minimal Decision Object and Human-Gated MVP Flow

- 状态：Accepted
- 日期：2026-09-14
- 决策人：Yang、Wang、He
- 关联 Issue / PR：Issue #2 / PR #10 / `TASKS.md` T-002
- 依赖：Accepted Decision T-001；产品边界 PR #9 已批准并合并

## 背景

第一版 T-002 草案覆盖了安全边界，但把阶段、异常和输出拆成过多嵌套对象：14 个平铺状态、10 个条件和大量重复字段会增加队友理解、Demo 填充和后续实现成本。T-001 已确认产品只处理会议前的决策准备，因此 T-002 应聚焦比赛 MVP 所需的最小契约，而不是提前设计完整平台数据模型。

## 备选方案

1. 保留第一版完整模型：约束细，但学习和实现成本高，容易让 T-004/T-005 围绕 Schema 而不是用户问题开发。
2. 只保留自然语言流程：最容易读，但无法自动拒绝越权、悬空引用和非法状态。
3. 使用精简 JSON Schema 加小型语义校验器：核心字段清楚，安全规则可执行，也不绑定具体技术栈。

## 决定

采用方案 3，并继续使用 JSON Schema Draft 2020-12，Schema 版本保持 `1.0.0`。由于第一版从未 Accepted，本次简化不需要为未发布草案保留兼容层。

- 用 10 个 `stage` 表示主流程、7 个 `status` 表示运行结果、8 个自动推导 `flags` 表示风险原因，删除重复的平铺状态。
- 将事实、假设和待确认项合并为 `evidence_items`，但保留强制分类和事实来源要求。
- 将定向提问、反馈、补证和权责确认统一为 `requests`。
- 保留独立的证据缺口、角色、冲突、Readiness、Meeting Gate、人工检查和失败错误。
- Readiness `< 0.70` 必须立即进入人工；`0.70` 本身不触发低置信度规则。
- Meeting Gate 永远只是建议，最终动作只允许参与和权责均已确认的真人记录。
- JSON Schema 负责结构，Python 校验器负责跨引用、自动标志、合法状态边和安全路由。

完整字段和状态说明见 `docs/MVP_FLOW.md`。

## 确认记录

| 成员 | GitHub | 状态 | 确认方式 |
| --- | --- | --- | --- |
| Yang | `@imnotCheGuevara` | 已确认 | PR #10 作者 |
| Wang | `@yehouwang-dev` | 已确认 | [PR #10 Approve](https://github.com/imnotCheGuevara/nexus-align/pull/10#pullrequestreview-5194383545) |
| He | `@evelyn00556` | 已确认 | [PR #10 Approve](https://github.com/imnotCheGuevara/nexus-align/pull/10#pullrequestreview-5194702027) |

两位 Reviewer 均批准提交 `5b05886`，远程 `validate` 通过；PR #10 于 2026-09-14 合并到 `main`，合并提交为 `5d1a147`。

## 后果

- T-003/T-005 可以用更短的对象准备和演示数据；T-004 不需要实现与 MVP 无关的数据库结构。
- 旧草案示例需要同步到新结构，但 Git 历史仍可追溯第一版。
- `jsonschema` 仍是唯一新增依赖，CI 继续验证两个示例和反例测试。
- Schema 中的 `HUMAN` 是数据契约，不等于真实身份认证；权限和签名属于后续工程。
- `0.70` 阈值由 T-006 校准；调整时必须同步规则版本与边界测试。

## 明确不决定

- 前端布局、API、数据库和部署方式；
- 12-Agent 的运行框架、模型或具体编排；
- 真实企业数据接入、身份认证和权限系统；
- T-005 Demo 的完整业务逻辑。

## 重新评估条件

- T-003 无法用合成数据填充核心字段；
- T-004 发现契约仍显著阻碍最小实现；
- T-006 证明 `0.70` 阈值造成不可接受的误报或漏报；
- 团队要求改变 T-001 的产品边界或真人最终决策权。
