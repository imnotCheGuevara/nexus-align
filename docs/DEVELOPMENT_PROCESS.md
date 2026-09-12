# Nexus Align 三人开发流程与交付责任 V1.0

- 日期：2026-09-12
- 状态：`REVIEW`，人员姓名已确认；待三名成员确认技术栈和官方提交时间后生效
- 关联任务：`TASKS.md` T-001 至 T-007
- 项目负责人：一号 Yang / `@imnotCheGuevara`
- 二号：Wang / `@yehouwang-dev`
- 三号：He / `@evelyn00556`

## 0. 信息口径

- **[已确认]**：来自当前仓库 README、TASKS、已接受决策、交接文件或现有 V1.0/V1.1 设计文档。
- **[内部计划]**：为按期完成 MVP 制定的执行安排，不代表外部事实或已完成结果。
- **[待确认]**：仓库中尚无证据，必须由团队或官方页面确认。
- **[禁止]**：违反当前产品边界、安全规则或协作规则的做法。

人员和 GitHub 账号已由项目负责人确认：一号 Yang / `@imnotCheGuevara`、二号 Wang / `@yehouwang-dev`、三号 He / `@evelyn00556`。Wang 的旧账号 `@wyh13976722402-art` 已于 2026-09-12 从仓库移除；新账号邀请已发出，需由 Wang 接受后才能参与 Review。

## 1. 本轮开发的唯一目标

### 1.1 [已确认] 产品闭环

在一个“传统客服升级为 LLM Agent”的受控合成场景中，让同一个 Decision Object 完成以下流程：

```text
议题与四份材料
→ 证据提取
→ 问题拆解
→ 利益相关者识别
→ 按角色路由与认知转译
→ 异步反馈和澄清
→ 冲突检测与分类
→ Consensus Readiness
→ Meeting Gate
→ 真人确认或覆盖
→ KPI 与审计记录
```

### 1.2 [已确认] 必须证明的三项能力

1. `Stakeholder Routing`：说明谁必须参与、谁提供证据、谁只需知会、谁不需要参与，以及理由。
2. `Cognitive Translation`：同一证据根据真人职责生成不同决策包，但不改变事实与约束。
3. `Conflict → Meeting Gate`：先异步处理知识、语义和证据问题；只把仍阻塞的偏好、资源、权责或高风险事项交给真人。

### 1.3 [禁止] 本轮加入的内容

- 会议录音、Speech-to-Text 和普通会议纪要。
- 视频会议、会议室或真实日历预约。
- AI 模拟 CFO、CTO、法务或管理者替真人批准。
- 完整 Slack、飞书、Teams、ERP、HR 或权限中台。
- 接入真实客户数据、个人信息、企业密钥或受限制资料。
- 在核心闭环稳定之前增加第二个业务场景。

## 2. 三人责任边界

| 人员 | 最终责任 | 可以独立决定 | 必须与他人确认 | 不负责 |
| --- | --- | --- | --- | --- |
| 一号 Yang | 产品、Decision Object、人工金标准、集成验收、进度、答辩与最终提交 | 文档口径、验收用例、优先级、是否进入下一阶段 | 技术栈、Schema 可实现性、UI 是否可演示 | 独自编写全部后端或全部前端 |
| 二号 Wang / Agent后端负责人 | Schema 落地、12 Agent、Orchestrator、API、证据链、状态与日志 | 后端内部结构、测试隔离、错误处理实现 | Schema 变更、Meeting Gate 规则、前端接口 | 修改产品边界、替真人决定业务结局 |
| 三号 He / 前端Demo负责人 | 四份模拟材料、页面、交互、人工覆盖、KPI展示、录屏和离线演示 | 前端组件、视觉层级、演示交互实现 | API 字段、材料事实、KPI计算口径 | 在前端写死 Agent 正确答案或收益百分比 |

### 2.1 最终签字规则

- 产品规则与金标准：Yang 签字，二号确认可实现，三号确认可展示。
- 后端与 Agent PR：Wang提交，Yang按金标准验收，He验证接口可用。
- 前端与 Demo PR：He提交，Wang验证接口契约，Yang验证叙事和人工控制。
- Schema 或12-Agent划分变更：三人确认，并新增 `docs/decisions/` 记录；不得口头或静默修改。
- 主分支合并：由项目负责人决定，但必须至少有一名组员 review，任何人不得自行合并自己的 PR。

## 3. 精确到人的工作包

### 3.1 一号 Yang：产品契约、评估、集成和答辩

#### WP-Y1 问题边界

- 对应任务：T-001。
- 编写一页问题定义、目标用户、首个场景和“不做什么”。
- 冻结八个 Demo 真人角色及其权责；Agent不得充当这些真人。
- 把任何尚未确认的产品边界写入决策记录，状态为 `Proposed`。
- 交付路径：`docs/product/problem-definition.md`、`docs/decisions/`。
- 完成条件：二号和三号分别用自己的话复述后，含义一致。

#### WP-Y2 Decision Object 与状态机

- 对应任务：T-002。
- 定义 `decision`、`context`、`sources`、`issues`、`stakeholders`、`positions`、`conflicts`、`decision_status`、`meeting_gate`、`human_overrides`、`audit_log`。
- 冻结状态：`DRAFT`、`ASYNC_REVIEW`、`ASYNC_CLARIFICATION`、`READY_FOR_DECISION`、`HUMAN_REQUIRED`、`DECIDED`、`CLOSED`、`FAILED`。
- 定义统一 Agent Envelope：输入引用、结果、证据、置信度、未决项、人工要求和下一状态。
- 交付路径：`schemas/decision_object.schema.json`、`schemas/agent_envelope.schema.json`、`docs/examples/decision_object.example.json`。
- 完成条件：Schema验证通过；二号能生成对象；三号能仅依赖对象字段完成页面映射。

#### WP-Y3 人工金标准与测试

- 对应任务：T-006。
- 为七个案例冻结正确的角色、证据、冲突类型、状态和 Meeting Gate。
- 七个案例至少覆盖：Knowledge Gap、Semantic Gap、Missing Evidence、Preference Conflict、Resource Conflict、Authority Decision、High-risk Override。
- 记录有争议答案的裁决理由；未回复不得标为同意，缺少证据不得标为共识。
- 交付路径：`tests/golden/`、`docs/evaluation.md`。
- 完成条件：每个答案均能回指材料 `source_id` 或明确标记为产品规则。

#### WP-Y4 集成验收和答辩

- 每日检查主链是否可运行，而不是只查看单个Agent截图。
- 主持 G1、G3、G5、G6、G7 阶段验收。
- 冻结五分钟讲稿、演示动作、备用视频和异常处理口径。
- 只报告实际受控测试结果，不把模拟参数描述成企业真实收益。
- 交付路径：`docs/demo-script.md`、`docs/release-checklist.md`、提交包。

### 3.2 二号 Wang：Agent、后端和Orchestrator

#### WP-B1 最小工程骨架

- 对应任务：T-004。
- 建立领域模型、Agent注册表、Orchestrator、API、配置和健康检查。
- 技术栈必须在 G1 记录为决策；本文不假装它已经冻结。
- 计划路径：`src/domain/`、`src/agents/`、`src/orchestrator/`、`src/api/`、`tests/unit/`。
- 完成条件：一条本地命令启动；健康检查成功；可载入示例Decision Object。

#### WP-B2 最短真实链路

- 对应任务：T-005 第一阶段。
- 优先实现 `A01 → A02 → A03 → A11 → A12`。
- A04-A10初期可使用结构化fixture，但不得在最终版保留写死结论。
- 每个Agent必须独立调用、独立失败、返回统一Envelope并写回Decision Object。
- 完成条件：客服试点案例从议题输入走到 Meeting Gate，无需人工修改中间JSON。

#### WP-B3 补齐12个Agent

- 第二批：A04、A05、A06、A07，完成角色识别、画像边界、路由和转译。
- 第三批：A08、A09、A10，完成澄清、冲突检测和六类冲突分类。
- 强化：A11、A12，落实状态规则、高风险保守升级和最小参会人。
- 每个Agent必须有输入Schema、输出Schema、失败状态、日志和单元测试。
- 完成条件：12个Agent均能单独运行；编排器不计入12个Agent；失败时不生成伪确定答案。

#### WP-B4 API和可观测性

- 向前端提供：创建决策、读取决策、运行下一步、提交真人反馈、人工覆盖、读取KPI与审计记录。
- 日志至少包含：`decision_id`、`agent_id`、耗时、输入引用、输出版本、置信度、错误和状态迁移。
- API错误必须返回可展示状态，不允许前端静默吞掉失败。
- 完成条件：三号可以只通过API完成完整Demo，不读取后端内部文件。

### 3.3 三号 He：模拟材料、前端、Demo和录屏

#### WP-F1 四份模拟材料

- 对应任务：T-003。
- 准备 `SYN-TECH-001`、`SYN-FIN-001`、`SYN-RISK-001`、`SYN-OPS-001`。
- 为每份材料标注 `source_id`、版本、负责人、合成数据声明和可引用段落。
- 与Yang共同检查财务计算、角色意见、风险控制和最终结局是否一致。
- 交付路径：`data/demo/documents/`、`data/demo/manifest.json`。
- 完成条件：每条金标准证据都能回指材料；不存在真实个人或企业敏感数据。

#### WP-F2 页面骨架

- 与WP-B1并行完成静态页面和fixture数据绑定。
- 页面顺序：Decision Overview → Evidence/Issue → Stakeholder Map → Personal Packet → Async Feedback → Conflict Map → Meeting Gate → KPI。
- 每页必须展示加载、空、失败、低置信度和需要人工处理状态。
- 完成条件：不连接真实后端时，可以用fixture完整演示页面顺序。

#### WP-F3 前后端连接与人工覆盖

- 连接真实API，删除只用于页面演示的写死结果。
- 提供修改参与人、修正冲突类型、补充证据、提交立场、覆盖Gate和填写原因的入口。
- 页面显示事实来源、合成数据标签和实际计算依据。
- 完成条件：刷新页面后Decision Object状态一致；人工覆盖进入audit_log。

#### WP-F4 KPI、录屏和离线备份

- 记录材料准备、异步阅读/回复、残余会议person-minutes和decision latency。
- 计算 `Net Person-Minutes Saved`，不得只展示同步会议减少量。
- 录制五分钟演示视频，准备截图和离线fixture模式。
- 完成条件：网络或模型服务异常时仍可用固定、诚实标注的离线数据完成演示。

## 4. 12-Agent实施责任矩阵

| Agent | Wang实现内容 | Yang验收内容 | He展示内容 |
| --- | --- | --- | --- |
| A01 Context Intake | 标准化输入、缺失字段、材料清单 | 必填字段与缺失处理 | 议题输入和缺失提示 |
| A02 Evidence Retrieval | 证据片段、source_id、quote_span、冲突来源 | 引用可追溯，不得补写常识 | 证据查看与来源跳转 |
| A03 Issue Decomposition | 原子问题、依赖和风险标记 | 问题覆盖与边界 | Issue Graph或问题列表 |
| A04 Stakeholder Mapping | 四级参与关系和理由 | 必要人召回、不得误排除 | Stakeholder Map与人工修改 |
| A05 Cognitive Profile | known/unknown、解释深度、禁用推断 | 不按职位武断推断能力 | 简化画像与修正入口 |
| A06 Relevance Routing | 每人需知、无需知、需回答、需举证 | 路由理由和无关信息率 | 每人信息范围 |
| A07 Cognitive Translation | Personal Decision Packet | 关键事实保真、约束不丢失 | 角色决策包 |
| A08 Clarification | 定向问题、回答人、轮次和截止 | 缺口消解、最大轮次 | 内置异步收件箱 |
| A09 Conflict Detection | 相反命题、参与方和证据 | 冲突召回、避免语气误报 | 冲突候选和证据 |
| A10 Conflict Classification | 六类冲突、根因、可解性和阻塞性 | 分类金标准和低置信度复核 | 类型修改和原因展示 |
| A11 Consensus Readiness | READY/ASYNC/HUMAN及未决项 | 未回复不等于同意；高风险不跳人 | 状态、阻塞项和下一步 |
| A12 Meeting Gatekeeper | YES/NO、理由、最小人群、议程、timebox | 必要人安全、高风险保守Gate | Gate结果、override和KPI入口 |

## 5. 阶段、依赖和出门条件

| Gate | 阶段 | 主负责人 | 必须完成 | 出门条件 |
| --- | --- | --- | --- | --- |
| G0 | 团队启动 | Yang | T-001边界、三人姓名、官方节点、技术栈讨论 | 三人确认问题定义与不做事项 |
| G1 | 契约冻结 | Yang；Wang技术复核；He进行UI复核 | Decision Object、Envelope、状态流、六类冲突、七个金标准 | Schema可验证；任何变更需决策记录 |
| G2 | 数据与骨架 | Wang和He并行 | 工程启动、Agent registry、四份材料、静态UI | 后端载入示例；前端载入fixture；材料可追溯 |
| G3 | 最短闭环 | Wang；Yang验收 | A01/A02/A03/A11/A12 + 最小Gate页面 | 一个案例无需手改中间数据走完全程 |
| G4 | 完整Agent链 | Wang | A04-A10、失败状态、反馈回路、单测 | 12 Agent独立运行并共享一个Decision Object |
| G5 | 完整产品流 | He；Wang联调 | 全页面、真人反馈、override、audit_log | 真实API下完成端到端操作 |
| G6 | 评估与安全 | Yang；全员修复 | 七个测试、KPI、错误分析、高风险红队 | 金标准全部通过；安全门槛满足 |
| G7 | Release Candidate | Yang | 三次完整演示、视频、离线备份、材料校对 | 无阻塞、无敏感数据、说法与证据一致 |
| G8 | 提交与复核 | Yang执行；二三号交叉检查 | 上传、下载复核、链接和备份 | 平台内重新打开并确认最终版本 |

## 6. 倒排执行日历

> [待确认] 此时间表沿用此前说明书中的“9月20日提交”内部假设；Yang必须以最新官方页面重新确认。若日期变化，保持Gate顺序，只平移日期。

| 日期 | Yang | Wang | He | 当日共同产物 |
| --- | --- | --- | --- | --- |
| 9/12 | 完成T-001草案、Decision Object V0.1、金标准框架 | 评审Schema可实现性、提出技术栈决策 | 整理四份材料、页面字段映射 | G0/G1评审包 |
| 9/13 | 冻结Schema V1、写测试输入和预期 | 建骨架、Agent接口、Orchestrator、健康检查 | 材料manifest、静态页面骨架 | G2：数据与骨架可运行 |
| 9/14 | 验收证据、问题和Gate正确性 | 完成A01/A02/A03/A11/A12 | 接入议题、证据、Gate最小页面 | G3：最短端到端闭环 |
| 9/15 | 完成角色和转译金标准 | 完成A04-A07及单测 | Stakeholder和Personal Packet页面 | 路由与转译闭环 |
| 9/16 | 完成冲突和澄清金标准 | 完成A08-A10及反馈回路 | Feedback和Conflict页面 | G4：12 Agent完整链 |
| 9/17 | 运行七个验收案例、记录缺陷 | 修复逻辑、日志和API问题 | 接入完整API、KPI和override | G5/G6候选版本 |
| 9/18 | 冻结讲稿和答辩口径 | 性能、异常和离线模式修复 | 录制视频v1、截图和视觉修复 | Demo v1与测试报告 |
| 9/19 | 主持三次彩排、冻结RC | 运行保障、备份和最终技术检查 | 视频Final、离线演示包 | G7：Release Candidate |
| 9/20 | 提前提交并重新下载复核 | 交叉检查线上Agent和API | 交叉检查页面、视频和材料 | G8：Final；不得自行声称已提交成功 |

## 7. 每日协作节奏

### 7.1 上午：10分钟同步

每人只回答：昨天完成了什么、今天唯一主任务是什么、阻塞需要谁在什么时候提供什么。一个人同时只保留一个主要 `IN PROGRESS` 任务。

### 7.2 白天：独立分支开发

- Yang：`docs/yang-<topic>`、`feat/yang-<topic>`。
- Wang：`feat/wang-agent-backend`。
- He：`feat/he-frontend-demo`。
- 一个分支只处理一个Issue；不得直接在`main`开发或推送。

### 7.3 每晚：固定集成检查

- [内部计划] 建议每天21:00前提交可review的PR或明确的handoff。
- 只集成通过当前Gate最小要求的内容，未完成部分用fixture隔离。
- 每次联调使用同一个客服试点Decision Object，禁止各自准备不同“成功案例”。
- 阻塞超过一天，在TASKS和handoff中标为`BLOCKED`，写明依赖人和所需内容。

## 8. Git、PR与交接流程

```text
确认TASKS/Issue与验收条件
→ 从最新main创建独立分支
→ 最小范围实现
→ 运行测试和仓库检查
→ 新增docs/handoffs交接
→ git diff --check
→ 提交并推送分支
→ 创建PR
→ 至少一人review
→ Yang决定是否合并
```

每个PR必须写明：

1. 关联Issue和TASKS编号。
2. 修改范围和明确未修改范围。
3. 实际运行的验证命令及结果。
4. 风险、已知问题和回滚方式。
5. 对应 `docs/handoffs/YYYY-MM-DD-姓名-任务.md`。

## 9. 集成接口冻结规则

- 前后端只通过已版本化的Decision Object和API交互，不读取彼此内部文件。
- Agent输出必须先过Schema校验，再写回共享对象。
- Schema破坏性变更必须提升版本，并由Yang、二号、三号共同确认迁移方式。
- 三号发现页面缺字段时提交契约问题，不在前端创建同义私有字段。
- 二号发现产品规则不可实现时提交Decision记录，不在后端悄悄改变语义。
- Yang修改金标准时必须记录原因，不得为了让当前模型通过而降低安全答案。

## 10. 冻结成功标准

### 10.1 功能

- 12个Agent均可独立输入、输出并返回失败状态。
- 一个Decision Object完成从Intake到Meeting Gate和真人override的全链路。
- 所有关键输出包含证据引用、置信度和未决项。
- 真人可以修改参与者、冲突分类和Meeting Gate，修改进入审计记录。

### 10.2 正确性和安全

- 七个固定测试全部通过。
- 必要参与者召回率100%。
- 关键事实证据可追溯率100%。
- 高风险案例错误输出“无需真人”的次数为0。
- 未回复不视为同意；缺证据不视为共识；低置信度不自动排除必要人。

### 10.3 效率

- 主指标：`Net Person-Minutes Saved = 基线同步人时 - 发起准备人时 - 异步审阅/回复人时 - 残余会议人时`。
- 受控Demo目标：净协调person-minutes降低不少于70%；必须依据实际记录计算，不在前端写死。
- 时间节省只有在Decision Quality、Stakeholder Recall和Evidence Traceability达标时才计为成功。

### 10.4 演示和发布

- 五分钟内完成完整叙事。
- 完整流程连续运行三次无阻塞。
- 具备离线fixture和视频备份，但明确标记模拟状态。
- 提交包不含密钥、令牌、真实个人信息和受限制数据。

## 11. 今天立即执行的顺序

1. Yang在 Issue #3、#4、#5、#8 和 PR #7 中向 Wang、He 发出任务与 Review 请求，两人确认职责。
2. 三人用30分钟确认T-001、技术栈和计划中的9月20日节点。
3. Yang认领T-001和T-002；Wang认领T-004和T-005后端部分；He认领T-003和T-005前端部分；T-006由Yang主责、全员执行。
4. Yang当天提交Decision Object V0.1和七个金标准框架。
5. Wang只做Schema技术评审和骨架准备，不提前发明另一套字段。
6. He只做材料清洗、source_id和静态页面映射，不在UI写死最终答案。
7. 完成G1评审后，三人才进入并行开发。

## 12. 当前遗留问题

- [已确认] Yang 为 `@imnotCheGuevara`、Wang 为 `@yehouwang-dev`、He 为 `@evelyn00556`；[待确认] Wang 接受新账号的仓库邀请，以及 Wang 与 He 对最终职责分工的接受。
- [待确认] 前端、后端、模型和存储技术栈。
- [待确认] 最新官方提交时间及平台对“独立有效Agent”的验收方式。
- [待确认] Meeting Gate风险阈值、A08最大澄清轮次和其余准确度阈值。
- [待完成] Decision Object正式Schema、四份材料入库、可运行工程骨架和七个测试fixture。
