# T-005 End-to-End Demo

Status: implementation proposed in PR #16. T-005 remains open until the reviewed implementation is merged and the real-model acceptance runs are recorded.

## What runs

The demo reads the four raw T-003 source files. It never reads `evaluation/expected-signals.json`. A01–A12 run through the shared protocol and an orchestrator validates every response before applying candidate changes to a Decision Object copy.

Run state is written below `.nexus-runs/` by default. The directory is ignored by Git. Files are owner-only, writes are atomic, and logs contain IDs and status rather than source bodies or credentials.

## Offline run

Start from a clean run with all four required roles explicitly confirmed:

```bash
python -m app.demo start --confirm-roles
```

The command returns a `run_id` and stops at the open asset-approval request. Silence remains unresolved. Continue with the returned ID:

```bash
python -m app.demo answer RUN_ID request.orbit.asset-approval \
  "Final assets were approved by 17 September."
```

If the assets were not approved, A09/A10 keep the resource conflict open and A08 requests a portfolio allocation. Allocation text alone cannot clear the conflict. Save the confirmed, machine-checkable allocation as `allocation.json`:

```json
{
  "kind": "ALLOCATION",
  "status": "CONFIRMED",
  "action": "MOVE",
  "project_id": "ORBIT",
  "hours": 8,
  "source_window": {"start": "2026-09-21", "end": "2026-09-25"},
  "target_window": {"start": "2026-09-28", "end": "2026-09-28"},
  "target_capacity_hours": 8
}
```

Then submit the explanation and structured facts together:

```bash
python -m app.demo answer RUN_ID request.conflict.allocation \
  "Move eight Orbit hours to the confirmed 28 September capacity." \
  --response-data allocation.json
```

A08 stores the normalized response data in a `CLARIFICATION` runtime artifact linked by request ID; it does not add fields to the frozen Decision Object V1. A09 verifies that the source window matches the constrained window, the target does not overlap it, target capacity covers the moved hours, Orbit's early-work approval prerequisite is satisfied, and Lantern never moves past its regulatory deadline. Missing or unstructured facts remain blocked.

Every Gate result waits for a human. Confirm or override it with a role that has confirmed decision or risk authority:

```bash
python -m app.demo review RUN_ID \
  --actor-role-id role.portfolio-director \
  --action CONFIRM \
  --reason "I checked the evidence and confirm the recommendation."
```

Use `show RUN_ID` to print a summary. It does not print stored source content.

## Human correction and recomputation

A participant correction starts a clean successor run with the same Decision ID and a new Run ID. The new run records `supersedes_run_id`; it does not mutate or hide the prior audit record.

```bash
python -m app.demo recompute RUN_ID --confirm-roles
```

This resets derived evidence, conflicts, readiness, and Gate output, then recomputes them from source inputs and the corrected role confirmations.

## Optional real-model call

Offline mode is deterministic and is marked `DETERMINISTIC` in the run record. To replace a semantic module with a Responses API call, set credentials only in the local process environment and identify the provider and model explicitly.

OpenAI:

```bash
export OPENAI_API_KEY="..."
export NEXUS_MODEL_PROVIDER="openai"
export NEXUS_MODEL="YOUR_AVAILABLE_MODEL_ID"
python -m app.demo --model-agent A03 start --confirm-roles
```

DeepSeek uses its official Responses API endpoint:

```bash
export DEEPSEEK_API_KEY="..."
export NEXUS_MODEL_PROVIDER="deepseek"
export NEXUS_MODEL="deepseek-flash"
python -m app.demo --model-agent A03 start --confirm-roles
```

Do not paste or commit the key. The adapter sends `store: false`, requests the runtime response JSON Schema, records the provider/model/prompt version, and requires the model to return the same response envelope. Model output still passes protocol, section-permission, Decision Object Schema, and semantic validation. Invalid output or timeout follows bounded retry and then returns to human review.

The model and account availability are environment-specific. A real-model run is not claimed until its run record shows `mode: MODEL`, identifies the selected provider and model, and the complete workflow succeeds.

## Limits and failure behavior

- Agent timeout: 20 seconds by default.
- Attempts per call: 2 by default.
- Clarification rounds: 4 by default, enough for the asset and conflict loops.
- Override these bounds with `--max-attempts`, `--timeout-seconds`, and `--max-clarification-rounds` before the subcommand.
- Exhaustion, invalid output, missing handler, timeout, or internal failure enters `FAILED`, records an error, sets `PROCESSING_FAILURE`, and keeps pending human review.
- Thread timeouts return control to the orchestrator; integrations must also configure a transport-level timeout because Python cannot forcibly stop arbitrary in-process code.
- This is local MVP storage. Production use still requires authenticated APIs, encryption/retention policy, and a managed database.

## Seven integration groups

The automated suite covers the Issue #5 groups:

1. asset approval resolves the eight-hour condition and permits a `NO_MEETING` recommendation before human confirmation;
2. an unapproved asset condition keeps the resource conflict open and triggers a second targeted clarification;
3. missing replies remain open and set `MISSING_EVIDENCE`;
4. uncertain required roles set `REQUIRED_ROLE_UNCERTAIN` and force human review;
5. high risk forces human review, while the accepted Decision Object validator keeps the 0.70 threshold boundary;
6. timeout, malformed model/Agent output, retry exhaustion, and clarification exhaustion fail closed;
7. human confirmation, override, and participant correction are recorded, with correction producing a recomputed successor run.

These tests establish deterministic MVP behavior on the synthetic fixture. They do not establish real-company effectiveness or the T-006 KPI results.

## 2026-09-17 接手：全模型实现（待本 PR 真人评审）

保留 Wang 的实现历史与同一 PR #16。新增 `app/semantic_agents.py` 的 A01–A12
独立实例和职责特定输入/输出 Schema，使用同一个受预算约束的 DeepSeek 客户端。
原 `app/agents.py` 仍是明确标注的离线规则基线，不冒充模型运行。

| Agent | 实际语义输出 | 下游使用 |
| --- | --- | --- |
| A01 | 归一议题、范围、来源及缺项 | A02 检索、A03 拆解 |
| A02 | 引用选择、相关理由、证据缺口 | A03 数量/约束提取、后续证据链 |
| A03 | 原子问题、依赖、带引用的数量与日期 | A04–A09 路由、澄清及资源算术 |
| A04 | 证据支持的角色映射及理由 | A05 画像、A06 定向路由 |
| A05 | 每角色解释重点、深度建议和依据 | A06 信息选择、A07 转译 |
| A06 | 必知/待答/待补、排除理由及引用 | A07 个人信息包 |
| A07 | 角色化解释、影响与待答问题 | A08 对照信息包解释回复 |
| A08 | 实际回复的语义、完整日期和分配提案 | A02 补证、A09 可行性检查 |
| A09 | 相反命题及证据、资源候选 | A10 独立复核冲突 |
| A10 | 有效冲突、根因、阻断性、澄清问题 | A08 反馈、A11 准备度 |
| A11 | 不确定性评估、理由和置信度 | A12 Gate |
| A12 | 建议及解释、议程和参会需求 | 真人检查页面，非自动批准 |

所有中间结果保存在运行 artifact；不增加 Decision Object V1 字段。
每个模型输出先经专属 Schema、角色/引用/输入覆盖检查，再适配为候选更新。
角色权力及参与确认、数值计算、项目工时/空档上限、日期比较、风险门槛、状态转移
和最终人工动作仍由本地规则控制。A05 空画像、重复或未知角色、职责不一致都拒绝。
A07 不再把缺失画像当空字典继续运行。

本场景的角色责任 allowlist 和 ORBIT/LANTERN 资源约束是明确的 Demo 边界，
不是任意企业议题通用调度器。引用存在及数量见证可由程序检查；完整语义蕴含仍须
真人评审。原文始终保留，模型解释不会替换证据文本。

### 本地操作

安装 `requirements.txt`。在本机环境设置 `DEEPSEEK_API_KEY`，不要放入源码、命令参数或浏览器。
运行 `python -m app.web_demo`，打开 `http://127.0.0.1:8765`。
远程两种模式的操作都需要 `NEXUS_DEMO_ACCESS_CODE`；本机环回访问无需访问码。
浏览器只处理合成案例；不自动发消息、不安排会议、不执行资源配置。

CLI 全模型模式：`python -m app.demo --semantic --timeout-seconds 60 start --confirm-roles`。
`--confirm-roles` 表示操作者明确确认模拟角色，自动测试必须标为 TEST 输入。
真实验收由操作者提交回复，检查 Gate 后亲自点击确认/覆盖。预填或脚本反馈不能算真人批准。
自然语言中的素材审批日期必须由回复者写出完整年份、月份和日期（如 `2026-09-16`）；
模型从案例时间推断的年份不会解除资源冲突，而会触发补问。A02 提出缺口的实际信息负责人，
在 A08 已完成角色映射后写入 Decision Object。演示操作者可模拟多个角色，但这不验证真实身份。
确认 Gate 只记录是否开会的流程建议，不会自动预留资源、批准优先级例外或执行分配。

首次执行在 A08 等待定向回复。反馈计划重新运行 A08 → A02 → A03 → A04 → A05 →
A06 → A07 → A09 → A10 → A08 → A11 → A12，重新计算所有受影响依赖。
未解决的资源冲突由 A10 发起第二个定向问题；最多 8 次 A08。网页每个 Agent 最多尝试两次，
临时网络故障、超时、HTTP 408/429/5xx、服务商响应缺字段、JSON 或输出 Schema 错误允许重试，
首次重试前等待 0.5 秒。Schema 合法但缺来源、引用无效、角色覆盖错误或日期非法的候选，
通过专门的 `ModelCandidateError` 请求重新生成，每次仍须通过完整校验，失败候选不写入决策。
预算耗尽、认证错误、实际输入错误，以及越权、越界披露、伪造真人回复等安全违规不重试；
数值见证等本地安全约束也不会因重试而放宽。重试耗尽后保留人工路径。
每次付费尝试重新预留预算，超时的旧预留不退回。

回复和中间产物按独立的 `artifact-order.json` 索引读取；JSON 文件和 PostgreSQL 均保存提交顺序，
重新计算及失败恢复沿用这一顺序。旧记录通过持久化调用历史恢复顺序，无法确定多份回复先后时
明确停止，不能以文件名或 UUID 猜测。该索引不改变 Decision Object V1 或 Agent 信封。
`semantic-2.0.2` 只向模型提供每个问题的最新回复，原始事件仍完整保留供审计；
审批状态或日期未知时，原澄清问题继续保持 OPEN，允许补充。
网页纠正重算先重建 A01–A07，再执行完整反馈计划，使 A09/A10 使用最新 A08 解释而非旧冲突。
网页同时最多保留 8 个运行中/排队任务；已完成任务的内存索引保留至多 100 个、最长 10 分钟。
清理仅移除内存索引，已持久化的任务结果仍可通过原任务 ID 读取。

### 费用边界

2026-09-17 核对官方 DeepSeek `deepseek-flash` 可用，当前高峰价格为每百万
输入 tokens（未命中缓存）CNY 2、输出 CNY 8：
https://api-docs.deepseek.com/zh-cn/quick_start/pricing/

实现按更高的 CNY 3/12 计算预留，不依赖缓存或低峰折扣；本任务硬性测试支出上限
CNY 4.5，另留 CNY 0.5 余量。每次请求前根据 UTF-8 字节上界、协议余量及输出上限
持久化扣住预算；失败/断连保留预留，不盲目退款。返回 usage 后只以已知上界结算。
关闭思考模式，单次输出最多 4200 tokens，最多 180 次调用。账本不得删除或重置。
`NEXUS_HTTP_TRANSPORT=curl` 可在 Python TLS 受本机网络影响时使用原生 TLS，
密钥仅经 stdin 传递，不进入进程参数。

### 免费比赛部署

`render.yaml` 描述一个 Free Python Web Service 加一个 Free Render Postgres。
数据库保存运行文档和预算账本，事务锁保证重启或并发不会重置预算。
首次云端初始化必须设置 `NEXUS_PRIOR_SPEND_CNY`，导入本地已用费用的保守上界；
切换后应停止本地付费调用，避免两个独立账本同时消耗同一任务额度。

Render 免费网页闲置 15 分钟休眠，唤醒约一分钟；免费 Postgres 创建后 30 天到期。
这是比赛临时部署，不承诺长期在线。重要运行记录要下载并提交 PR 留档。
官方限制：https://render.com/docs/free

### 验证与证据标识

`python -m unittest discover -s tests -q` 包含既有资源漏洞回归和新的模型边界测试。
`tests/fixtures/semantic-candidates.json` 是人工整理的离线回放夹具，不能计为真实模型验收。
付费开发测试的输入明确标为 TEST，停在待人工状态；正式三次真人运行另行保存，
在完成前不能把测试记录写成已通过的真实验收。
