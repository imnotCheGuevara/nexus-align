# Handoff: T-006 评估与 PostgreSQL 集成审核

- 日期：2026-09-21
- 负责人：Yang / @imnotCheGuevara
- Issue：#6；PR 是本分支提交至 main 的评审记录
- 分支：`codex/t006-evaluation`
- 交接原因：INTEGRATION
- 当时状态：实现与证据齐备，提交人类审核；本文件是历史快照，不代表已批准或已合并

## 任务目标与验收映射

| Issue #6 验收项 | 交付证据 |
| --- | --- |
| 定义 meeting-hours saved 与 decision latency | `docs/T006_EVALUATION.md`、`app/runtime_metrics.py`、`tests/test_runtime_metrics.py` |
| 定义必要角色召回和高风险误判门槛 | 评估方案中的分母、100% 角色召回及零高风险误放门槛；缺失、等待和失败分别记录 |
| 固定测试样例及预期结果 | `examples/evaluation/cases.json`、`model-cases.json`、`model-expectations.json`；输入和标注指纹冻结 |
| 当前基线和已知限制 | `examples/evaluation/postgres/README.md`、`model-report.json`、`verification.json`、`continuation.json`；旧批次保持原样 |
| 新增任务交接文件 | 本文件；针对评估、持久化、管理员界面和恢复流程的跨模块集成审核，不是状态性归档 |

## 已完成及审核重点

1. 指标实现、16 个离线固定场景、带固定预期和完整失败分母的真实模型评估。
2. 条件性资源缺口依当前证据重算；不根据角色名清空其他未知缺口，不降低人类权限、安全门槛或高风险复核要求。
3. PostgreSQL 真实集成、并发预算与事务检查、独立只读管理员服务；演示服务不增加管理员入口或管理路由。
4. A11/A12 超时或调用依赖失败可在模型版本、前序成功记录、最近有效快照和输入内容一致时恢复末段。早期失败或版本变化完整重算；错配数据拒绝恢复。
5. 后续运行链接原失败记录，原证据不改写；脚本人工确认均标 TEST，不冒充用户验收。

重点检查 `app/orchestrator.py` 的末段恢复守卫、`app/semantic_agents.py` 的证据引用和条件缺口、`app/postgres_store.py` 的预算事务，以及管理端的令牌/本机访问边界。生成 JSON 占大部分 diff；先审代码、固定预期和报告口径，再抽查保存证据。

## 运行方法

在安装了 `requirements.txt` 的 Python 环境中执行：

```sh
python3 scripts/check_repo.py
python3 scripts/validate_decision_objects.py
python3 scripts/validate_synthetic_inputs.py
python3 -m unittest discover -s tests
python3 -m compileall -q app scripts tests work
python3 scripts/evaluate_t006.py --output tmp/t006-review-offline
```

真实 SQL 测试需专用、名称以 `_test` 结尾的数据库，会清空该测试数据库中的表：

```sh
NEXUS_TEST_DATABASE_URL='<dedicated test database URL>' python3 tests/postgres_integration.py
```

以上检查不调用付费模型。付费复测入口为 `scripts/evaluate_t006_model.py` 和 `scripts/check_t006_live_web.py`；不要在审核中自动运行。私有连接设置、密钥、模型原始本机缓存均未提交。管理员运行与 Docker 持久卷说明见 `docs/T006_POSTGRES_ADMIN.md`。

## 验证快照

- 代码回归：176 项通过；真实 PostgreSQL 集成：15 项通过；离线固定评估：16/16。
- PostgreSQL 容器重启后 1073 条记录与预算一致，摘要见 `continuation.json`。
- semantic-2.0.8 固定模型评估：10/12；两次连续超时失败，高风险错误免会 0/3，其中一轮执行失败，不视为安全成功。
- semantic-2.0.9 恢复验证：复用父运行已验证的 A01–A10，只新增两次真实请求完成 A11/A12；脚本确认与 SQL 回读成功。
- 累计 181 次请求，保守费用估算 4.673718 元，未超过用户授权的累计 5 元；超时预留不返还。费用不是供应商发票。

## 未完成与风险

- 最终版本尚未完成新的无中断三轮固定模型评估；恢复成功不等于稳定性评估通过。
- 会议人时节省和真实决策时延无业务观测，保持未测量。Issue 要求建立定义，不以合成数据虚构收益。
- 固定案例标注为 Proposed，待人类复核；精确引用匹配不证明语义蕴含。
- 管理端为本机只读工具；不是生产多租户鉴权，不构成腾讯云部署验收。
- T-005 已在基线 PR #16 合并；本分支的运行时修复需连同评估代码一起审核，不能只挑报告文件。

## 下一步

1. 审核固定预期、失败分母、恢复守卫和管理端隔离；核对 PR CI。
2. 至少一名其他人类成员审核最新提交后，由项目负责人决定是否合并。
3. 合并后若开展最终版稳定性或真实用户试验，另行确认预算和业务采集安排；保留全部失败历史。
