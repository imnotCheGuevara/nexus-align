# Nexus Align MVP Flow and Decision Object Contract

- 任务：`TASKS.md` T-002
- GitHub Issue：[#2](https://github.com/imnotCheGuevara/nexus-align/issues/2)
- Pull Request：[#10](https://github.com/imnotCheGuevara/nexus-align/pull/10)
- 状态：Proposed，等待团队 Review
- Schema：`schemas/decision-object.v1.schema.json`
- Schema 版本：`1.0.0`

## 依赖与适用边界

本流程以 T-001 的候选产品边界作为输入：Nexus Align 处理会议前的信息不对称和决策准备，不替真人作决定。截至 2026-09-13 创建 PR #10 时，T-001 的 PR #9 仍未合并；Wang 已 Approve，He 仍待 Review。因此，共享资源冲突只是候选首个场景，本文件与 Decision T-002 保持 `Proposed`，不得解释为 T-001 已 Accepted。

本契约只冻结技术栈中立的数据字段、状态、路由条件和真人门控边界，不冻结前端、12-Agent 编排、存储、真实集成或端到端 Demo 实现。

## 不可绕过的契约

1. `schema_version` 固定为 `1.0.0`；不兼容字段变更必须提升主版本号。
2. `knowledge.verified_facts`、`knowledge.assumptions` 和 `knowledge.open_items` 分开保存；已验证事实必须引用状态为 `VERIFIED` 的证据。
3. 相关角色、定向问题/反馈、证据缺口、冲突和 Gate 阻塞项通过 ID 引用，校验器拒绝悬空或重复 ID。
4. `meeting_gate` 只能给 `NO_MEETING`、`MEETING` 或 `ESCALATE_TO_HUMAN` 建议，`is_final_decision` 永远为 `false`。
5. 所有 Gate 结果都进入 `human_checkpoint`。只有 `actor_type: HUMAN` 可以确认或覆盖建议；Agent 不能写入最终批准。
6. 高风险、已评估置信度低于 `0.70`、权责不清或必要角色不确定时，必须使用 `ESCALATE_TO_HUMAN` 并保留真人复核路径。
7. 未回复不等于同意。缺少证据、未回答问题或未确认角色必须保持开放、继续定向澄清或升级。
8. `FAILED` 必须记录至少一个 `processing_error` 并转入人工处理；不得把处理失败包装成无会议或开会结论。

## MVP 状态流

```mermaid
flowchart TD
    A[INTAKE] --> B[EVIDENCE_REVIEW]
    B -->|有证据缺口| C[EVIDENCE_GAPS_OPEN]
    C --> D[ASYNC_CLARIFICATION]
    D --> B
    B -->|证据足够| E[ROLE_REVIEW]
    E -->|角色或权责待确认| F[ROLE_GAPS_OPEN]
    F --> D
    E -->|角色明确| G[CONFLICT_REVIEW]
    D --> G
    G -->|可异步澄清| D
    G --> H[CONSENSUS_ASSESSMENT]
    H -->|仍需澄清| D
    H --> I[MEETING_GATE_REVIEW]
    I -->|高风险、低置信度、权责或角色不确定| J[HUMAN_REVIEW_REQUIRED]
    I -->|可给出建议| K[AWAITING_HUMAN_CONFIRMATION]
    J --> K
    J --> L[COMPLETED_CONFIRMED]
    J --> M[COMPLETED_OVERRIDDEN]
    K --> L
    K --> M
    A -. 任一未完成状态处理失败 .-> N[FAILED]
    N --> O[人工检查错误并决定是否重试]
```

`FAILED`、`COMPLETED_CONFIRMED` 和 `COMPLETED_OVERRIDDEN` 是当前 Decision Object 快照的终态。重试应创建新的处理记录，不得覆盖或删除原有失败证据。

### 状态职责

| 状态 | 进入条件 | 允许的下一步 |
| --- | --- | --- |
| `INTAKE` | 真人提交议题与待决策问题 | `EVIDENCE_REVIEW` / `FAILED` |
| `EVIDENCE_REVIEW` | 检查证据、事实、假设与待确认项 | `EVIDENCE_GAPS_OPEN` / `ROLE_REVIEW` / `FAILED` |
| `EVIDENCE_GAPS_OPEN` | 存在缺失或不可验证的关键证据 | `ASYNC_CLARIFICATION` / `ROLE_REVIEW` / `HUMAN_REVIEW_REQUIRED` / `FAILED` |
| `ROLE_REVIEW` | 识别信息持有者、资源拥有者、权责人与受影响方 | `ROLE_GAPS_OPEN` / `ASYNC_CLARIFICATION` / `CONFLICT_REVIEW` / `FAILED` |
| `ROLE_GAPS_OPEN` | 必要角色或决策权责无法确认 | `ASYNC_CLARIFICATION` / `HUMAN_REVIEW_REQUIRED` / `FAILED` |
| `ASYNC_CLARIFICATION` | 向相关角色定向索取证据、回答或反馈 | 回到证据/角色检查，进入冲突检查，或升级/失败 |
| `CONFLICT_REVIEW` | 区分事实、语义、偏好、资源、权责和风险冲突 | `ASYNC_CLARIFICATION` / `CONSENSUS_ASSESSMENT` / `HUMAN_REVIEW_REQUIRED` / `FAILED` |
| `CONSENSUS_ASSESSMENT` | 计算 Consensus Readiness，并列出阻塞引用 | `ASYNC_CLARIFICATION` / `MEETING_GATE_REVIEW` / `HUMAN_REVIEW_REQUIRED` / `FAILED` |
| `MEETING_GATE_REVIEW` | 生成非最终的 Gate 建议 | `AWAITING_HUMAN_CONFIRMATION` / `HUMAN_REVIEW_REQUIRED` / `FAILED` |
| `HUMAN_REVIEW_REQUIRED` | 安全条件触发保守升级 | 等待真人确认、直接由真人确认或覆盖，或 `FAILED` |
| `AWAITING_HUMAN_CONFIRMATION` | 已生成 Gate 建议但尚无真人动作 | `COMPLETED_CONFIRMED` / `COMPLETED_OVERRIDDEN` / `FAILED` |
| `COMPLETED_CONFIRMED` | 有权真人确认建议 | 终态 |
| `COMPLETED_OVERRIDDEN` | 有权真人修改或否决建议并说明理由 | 终态 |
| `FAILED` | 处理错误阻止形成可靠输出 | 终态并保留人工处理入口 |

校验脚本中的允许转移表是上述状态表的可执行版本；非法跳转会被拒绝。

## 显式条件与安全路由

`workflow.conditions` 描述当前快照，而不是把曾经出现但已解决的问题永久保留为异常。正常快照只使用 `NORMAL`，且不能与其他条件并存。

| 条件 | 判定 | 必须采取的行为 |
| --- | --- | --- |
| `NORMAL` | 当前没有以下异常条件 | 继续流程；Gate 后仍需真人确认 |
| `MISSING_EVIDENCE` | 至少一个阻塞性证据缺口为 `OPEN` 或 `REQUESTED` | 继续定向补证；无法安全继续时升级 |
| `HIGH_RISK` | `risk_level` 为 `HIGH` 或 `CRITICAL` | `ESCALATE_TO_HUMAN`，记录 `HIGH_RISK` 复核原因 |
| `LOW_CONFIDENCE` | Readiness 已评估且 `confidence < 0.70` | `ESCALATE_TO_HUMAN`，记录 `LOW_CONFIDENCE` 复核原因 |
| `AUTHORITY_UNCLEAR` | 任一相关角色的 `authority_status` 为 `UNCLEAR` | `ESCALATE_TO_HUMAN`，不得推断批准权 |
| `REQUIRED_ROLE_UNCERTAIN` | 必要角色的参与状态为 `UNCERTAIN` | `ESCALATE_TO_HUMAN`，不得自行删除该角色 |
| `UNRESOLVED_CONFLICT` | 存在未异步解决的阻塞冲突 | 继续澄清、建议最小会议或保守升级 |
| `HUMAN_ESCALATION` | Gate 为 `ESCALATE_TO_HUMAN` | `human_checkpoint` 保持可追踪的人工路径 |
| `FAILURE` | 当前状态为 `FAILED` | 保存错误，Gate 只允许升级真人 |
| `HUMAN_OVERRIDE` | 当前状态为 `COMPLETED_OVERRIDDEN` | 记录真人、理由和替代结果 |

`0.70` 是 MVP V1 的保守路由阈值，不代表概率真值。T-006 应用测试集评估后若需调整，必须同步规则版本、测试和决策记录。

## Decision Object 结构

| 区域 | 作用 |
| --- | --- |
| `input` | 真人提交的议题、待决策问题、时限、风险和约束 |
| `knowledge` | 证据、已验证事实、假设、待确认项和证据缺口 |
| `stakeholders` | 相关角色、职责、必要性、参与和权责确认状态 |
| `directed_interactions` | 只发给相关角色的提问、反馈、补证和权责确认请求 |
| `conflicts` | 冲突类型、涉及角色、阻塞性和解决状态 |
| `consensus_readiness` | 是否具备进入 Gate 的条件、置信度、依据和阻塞引用 |
| `meeting_gate` | 非最终的会议建议、最小参会角色、议程、理由和 timebox |
| `human_checkpoint` | 必经真人检查、确认或覆盖动作 |
| `workflow` | 当前状态、显式条件、错误和完整状态历史 |
| `provenance` | 生成组件、时间、规则版本和“Agent 输出仅供建议”声明 |

Schema 负责字段、枚举和条件约束；`scripts/validate_decision_objects.py` 额外验证跨引用、唯一 ID、合法状态转移和由内容推导的安全条件。

## 完整可校验示例

- `examples/decision-objects/normal-no-meeting.json`：阻塞证据通过定向请求补齐，资源冲突异步解决，Gate 建议不开会，最后由真人确认。
- `examples/decision-objects/human-escalation.json`：高风险、缺证据、低置信度、权责不清和必要角色不确定同时存在，Gate 不推断参会人或批准，转人工复核。

两份材料均为公开安全的合成示例，不包含真实客户或个人数据。

## 本地校验

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/validate_decision_objects.py
python -m unittest discover -s tests -v
```

校验单个文件：

```bash
python scripts/validate_decision_objects.py path/to/decision-object.json
```

## 变更规则

- 兼容性新增字段：提升次版本并提供迁移说明。
- 删除、重命名、改变字段含义或放宽真人安全门：提升主版本并重新评审。
- 修正文案但不改变行为：提升修订版本。
- 任何会改变产品边界、真人权力或 12-Agent 职责的变更，先新增或更新 `docs/decisions/`，不得静默修改。
