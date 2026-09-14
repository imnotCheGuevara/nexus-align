# Nexus Align MVP Flow and Decision Object Contract

- 任务：`TASKS.md` T-002
- GitHub Issue：[#2](https://github.com/imnotCheGuevara/nexus-align/issues/2)
- Pull Request：[#10](https://github.com/imnotCheGuevara/nexus-align/pull/10)
- 状态：Accepted（PR #10 经 Wang 与 He 审批后合并）
- Schema：`schemas/decision-object.v1.schema.json`
- Schema 版本：`1.0.0`

## 什么叫“好的 T-002”

T-002 的目标不是设计完整平台数据库，而是给比赛 MVP 一份队友能快速理解、Demo 能直接使用、关键错误能自动拒绝的数据契约。当前标准是：

1. 十分钟内能看懂主流程和核心字段；
2. 正常路径与人工升级路径都能用同一对象表达；
3. 高风险、低置信度、权责不清和必要角色不确定不能绕过真人；
4. 不绑定前端、模型、存储或 12-Agent 编排；
5. 两份合成示例可以直接作为 T-003/T-005 的起点。

T-001 的产品边界已由 Yang、Wang 与 He 批准，PR #9 已合并。T-002 随经团队批准的 PR #10 合并而生效，不需要额外状态同步 PR。

## 一条主流程

```mermaid
flowchart LR
    A[INTAKE 议题] --> B[EVIDENCE 证据]
    B --> C[ROLES 角色]
    C --> D[ASYNC 定向澄清]
    D --> B
    D --> E[CONFLICTS 冲突]
    E --> D
    E --> F[READINESS 准备度]
    F --> D
    F --> G[GATE 是否开会]
    G --> H[HUMAN_REVIEW 真人检查]
    H --> I[COMPLETE 确认或覆盖]
    A -. 任一未完成阶段处理失败 .-> J[FAILED]
```

Agent 可以补证据、找角色、提问、识别冲突并给 Gate 建议，但所有 Gate 结果都必须进入 `HUMAN_REVIEW`。真人确认或覆盖后才能进入 `COMPLETE`。

## 状态设计

不再为每种问题建立一套重复状态。一个快照只需要三部分：

- `stage`：现在走到哪一步；
- `status`：当前是在运行、等输入、等真人、完成还是失败；
- `flags`：为什么不能继续或为什么需要人工。

### Stage（10 个）

`INTAKE` → `EVIDENCE` → `ROLES` → `ASYNC` → `CONFLICTS` → `READINESS` → `GATE` → `HUMAN_REVIEW` → `COMPLETE`，以及任一未完成阶段可进入的 `FAILED`。

校验器保存允许的状态边并拒绝跳步，例如 `INTAKE → COMPLETE`。

### Status（7 个）

| Status | 含义 |
| --- | --- |
| `ACTIVE` | 正在处理当前阶段 |
| `WAITING_FOR_INPUT` | 等待证据、回答或角色确认 |
| `HUMAN_REVIEW_REQUIRED` | 安全条件强制人工复核 |
| `AWAITING_HUMAN` | Gate 建议已生成，等待真人确认 |
| `CONFIRMED` | 真人确认 Agent 建议 |
| `OVERRIDDEN` | 真人修改或否决 Agent 建议 |
| `FAILED` | 处理失败，错误已记录并交回真人 |

### Flags（8 个）

| Flag | 自动触发条件 | 结果 |
| --- | --- | --- |
| `MISSING_EVIDENCE` | 阻塞性证据缺口开放，或必要角色未回答 | 继续补证；Gate 已生成时必须人工 |
| `HIGH_RISK` | 风险为 `HIGH` 或 `CRITICAL` | Gate 只能为 `HUMAN_REVIEW` |
| `LOW_CONFIDENCE` | Readiness 已评估且分数 `< 0.70` | 立即进入 `HUMAN_REVIEW` |
| `AUTHORITY_UNCLEAR` | 任一相关角色权责为 `UNCLEAR` | 不得推断批准权，转人工 |
| `REQUIRED_ROLE_UNCERTAIN` | 必要角色参与状态为 `UNCERTAIN` | 不得静默删除角色，转人工 |
| `UNRESOLVED_CONFLICT` | 阻塞冲突未解决 | 不得建议 `NO_MEETING` |
| `PROCESSING_FAILURE` | 当前阶段为 `FAILED` | 记录错误并转人工 |
| `HUMAN_OVERRIDE` | 最终状态为 `OVERRIDDEN` | 保存真人选择和理由 |

`0.70` 是 MVP V1 的明确边界：`0.69` 必须人工，`0.70` 不因低置信度这一项强制人工。它是路由阈值，不代表概率真值；T-006 可以用测试集校准，但任何修改都要同步规则、示例和测试。

## Decision Object 的 12 个核心区域

| 区域 | 最小作用 |
| --- | --- |
| `meta` | Schema 版本、Decision ID、标题、生成时间和规则版本 |
| `workflow` | `stage`、`status`、`flags` 和可审计历史 |
| `issue` | 议题、待决策问题、期限、提交角色、风险和约束 |
| `evidence_items` | 明确区分 `VERIFIED_FACT`、`ASSUMPTION`、`TO_CONFIRM` |
| `evidence_gaps` | 缺什么、向谁要、是否阻塞、是否解决 |
| `roles` | 相关角色、职责、必要性、参与和权责状态 |
| `requests` | 定向问题、补证、反馈或权责确认，不群发全部信息 |
| `conflicts` | 事实、语义、偏好、资源、权责和风险冲突 |
| `readiness` | 准备度状态、分数、理由和阻塞引用 |
| `meeting_gate` | `NO_MEETING`、`MEETING` 或 `HUMAN_REVIEW` 建议 |
| `human_review` | 必经真人检查，以及确认或覆盖动作 |
| `errors` | 失败代码、说明、可重试性和时间 |

## 不可绕过的规则

- `meeting_gate.is_final_decision` 固定为 `false`。
- `human_review.required` 固定为 `true`；最终动作的 `actor_type` 只能是 `HUMAN`。
- 最终动作角色必须拥有 `DECISION_AUTHORITY` 或 `RISK_OWNER` 职责。
- 最终动作角色的参与和权责必须都已确认；仅写上职责名称不能替代确认。
- 未回复是 `NO_RESPONSE`，不能携带伪响应或被当成同意；必要角色未回答会触发 `MISSING_EVIDENCE`。
- 已验证事实必须至少有一个来源；假设和待确认项不能伪装成事实。
- 所有 ID 必须唯一，角色、证据和阻塞引用不能悬空。
- `READY` 不能仍保留阻塞项，必要角色也不能同时标为 `required` 和 `NOT_REQUIRED`。
- `FAILED` 必须包含错误，并保持待人工检查状态。

JSON Schema 校验字段与枚举；`scripts/validate_decision_objects.py` 校验跨引用、标志推导、状态转移和安全路由。实现方应运行两者或实现等价规则。

## 完整示例

- `examples/decision-objects/normal-no-meeting.json`：补齐证据并异步解决资源冲突，Agent 建议不开会，最终由真人确认。
- `examples/decision-objects/human-escalation.json`：高风险、缺证据、`0.42` 低置信度、权责和必要角色不确定，Agent 只能转人工。

两份均为合成材料，不包含真实个人、客户或受限制数据。

## 校验命令

```bash
python -m pip install -r requirements.txt
python scripts/validate_decision_objects.py
python -m unittest discover -s tests -v
```

不兼容字段变更提升主版本；兼容新增提升次版本；只修正文案提升修订版本。任何改变产品边界、真人权力或 12-Agent 职责的变更都必须先记录到 `docs/decisions/`。
