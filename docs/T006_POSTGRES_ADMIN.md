# T-006：真实 PostgreSQL、独立管理与评估展示

关联 Issue #6。此处记录实现和实测证据，不替代 GitHub 的任务、审核或合并状态。

## 使用边界

- 演示服务：`python -m app.web_demo`。管理员服务：`python -m app.admin`，默认端口 8766，只绑定 `127.0.0.1`。
- 管理员服务需要 `DATABASE_URL`、`NEXUS_ADMIN_TOKEN`（至少 32 字符随机令牌）、`NEXUS_PRIOR_SPEND_CNY` 和 `NEXUS_BUDGET_CNY`。使用与演示服务相同的数据库和累计预算。数据库中已有预算时，不重新导入、不归零。
- `NEXUS_EVALUATION_REPORT` 指向该批次 `model-report.json`；管理页面显示实际数据库、累计模型预算、最近 100 次运行以及固定评估结果。`NEXUS_ADMIN_PORT` 可更改本机端口。
- 浏览器手动输入令牌；令牌不放在 URL、不保存到浏览器存储；退出清除页面数据。此界面只读，没有执行 SQL、修改人工决定或删除数据的功能。
- 演示页面没有管理员入口；演示服务也不提供管理员 HTML、JS 或 API。管理员数据 API 要求令牌，同时拒绝外部 Host 和转发请求。
- 单进程演示服务仍按原设计串行运行；此实现不等于多租户后台、生产鉴权或腾讯云部署验收。

## 本次本机环境

使用独立 PostgreSQL 17.11 Docker 容器 `nexus-t006-postgres`，数据库 `nexus_t006`，映射 `127.0.0.1:55436`，数据卷 `nexus-t006-postgres`。破坏性集成测试只在独立的 `nexus_t006_test` 数据库运行，不清空模型评估数据库。

本机私有连接设置保存在被 Git 忽略的 `tmp/t006-postgres/local-settings.json`，权限 0600。管理员实测端口 18766。模型密钥不写入报告、命令参数或数据库。

本机重启管理员可使用（在本任务 worktree 中、已安装 requirements 的 Python 环境下）：

```python
import json, os, runpy
from pathlib import Path
os.environ.update(json.loads(Path('tmp/t006-postgres/local-settings.json').read_text()))
runpy.run_module('app.admin', run_name='__main__')
```

管理员页面的令牌来自该私有设置文件的 `NEXUS_ADMIN_TOKEN`。连接失败时先启动 Docker 和已有容器；不要通过重建数据库来“恢复”预算。`docker start nexus-t006-postgres` 保留原数据卷与预算。

## 可重复验证

```sh
python -m unittest discover -s tests
# 只允许专用测试数据库：名称必须以 _test 结尾，其中表会清空。
NEXUS_TEST_DATABASE_URL='<dedicated test database URL>' python tests/postgres_integration.py
python scripts/check_repo.py
python -m compileall -q app scripts tests work
```

集成测试真实执行 SQL，覆盖异步回复、全 Agent 链、人工权限、纠错重算、高风险、失败路径、并发 artifact 顺序、预算并发锁与失败预留、事务回滚、HTTP 提交/回复/确认、无本地文件重新读取，以及演示服务无管理端路由。

真实模型评估可在设置 `DATABASE_URL` 后使用 `scripts/evaluate_t006_model.py`，数据库账本为累计预算来源，文件 budget.json 只是报告快照。每个数据库中的评估 run ID 不允许覆盖。原始记录导出后使用既有审计器验证消息、快照、证据和 Agent 采用链。

`scripts/check_t006_live_web.py` 是显式付费的合成 HTTP 验证工具，读取既有本机设置与模型配置；沿用同一数据库账本，上限 5 元，不清零。它用 TEST 材料走真实 HTTP、真实模型和 SQL，脚本确认不代表真实用户验收。

展示页由 `scripts/render_t006_showcase.py REPORT.json OUTPUT.html` 从报告生成，不在演示界面硬编码 KPI。评估 JSON、失败记录与方法限制一起保留。

## 本次修正

1. 数据库模式下读取真实预算，而不是始终显示预算可用。
2. 单次输入过长与累计金额耗尽使用不同错误码。模型提示中的 JSON 去除多余空格，保留完整内容与原有 42000 输入上限。
3. 离线 Web 流程在审批未答复时不提前生成分配问题，避免 A08 在重新计算可行性前再次中止。真实模型模式已有相同依赖顺序。
4. 数据库导入历史费用允许任意非负有限金额；即使历史费用超过当前预算也保留，由预算层阻止新调用，不能因旧的 4.5 元硬编码而拒绝正确账本。

5. A06 明确使用来源引用白名单，不能把 evidence.N 内部记录 ID 当作引用。
6. 失败恢复统一从原始材料和人工事件重建，避免旧等待快照与新检索产物混用。原失败记录和回复历史保持不变。

7. 历史费用导入记录不再占用付费请求次数；缺少状态的旧账本记录仍保守计数。

本轮结果、失败原因及尚未测量的业务指标见 `examples/evaluation/postgres/`；更早批次保持原样。


## 继续验证：受校验的 A11/A12 末段恢复

A11/A12 因超时或预算/传输依赖失败时，若当前模型版本与保存调用一致、此前所有必需 Agent 已成功、失败请求引用最近的有效快照、保存输入与该请求完全相符，可以建立有父运行链接的后续运行，只重试末段。快照错配或新增未处理产物会拒绝恢复；早期失败、模型版本改变和输出验证失败仍完整重算。失败历史不修改，人类仍负责最终确认。

`NEXUS_EVALUATION_CONTINUATION` 可指向 `examples/evaluation/postgres/continuation.json`；管理员显示续验结果。展示页用该文件作为 `--verification` 输入，同时继续显示未改写的固定评估报告。

本次真实末段恢复、脚本确认及 SQL 回读通过；新增两次请求，累计保守费用 4.673718 元。累计金额上限始终 5 元；继续时仅把自设的请求次数保护从 180 调整至 183（当时已用 179 次，最多允许四次补充请求）。并未重置账本或返还超时预留。
