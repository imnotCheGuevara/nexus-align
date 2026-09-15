# Nexus Align

Nexus Align 是 Nexus 团队正在评估的企业决策协作 Agent 项目。核心方向不是“把会议总结得更好”，而是先通过证据检索、信息路由、异步澄清和冲突识别，判断是否真的需要开会，并把必须由真人处理的阻塞项交回真人。

> 已合并的 PR #9 与 PR #10 分别记录 T-001 产品边界和 T-002 Decision Object V1；12-Agent 架构及后续功能仍以对应任务和决策为准。

## 当前目标

- 将模糊议题转换为可追溯的 Decision Object。
- 只把相关信息发送给相关角色，减少无效同步。
- 优先异步澄清知识、语义和证据缺口。
- 识别真正阻塞决策的偏好、资源与权责冲突。
- 仅在必要时生成最小参会人、议程和 timebox 建议。
- 保留真人的最终决策权、覆盖权和责任边界。

## 当前产物

- `output/pdf/Nexus_Align_12Agent_Design_Map_V1.0.pdf`：12-Agent 设计地图与协作规范。
- `docs/PRODUCT_BOUNDARY.md`：T-001 已确认的问题定义、目标用户、首个场景和明确不做范围。
- `work/build_agent_design_map_pdf.py`：PDF 可重复生成脚本。
- `TASKS.md`：稳定任务路线图；负责人和实时状态见 GitHub Issue/PR。
- `schemas/decision-object.v1.schema.json`：版本化 Decision Object MVP 契约。
- `schemas/synthetic-input-package.v1.schema.json`：T-003 输入包、来源材料与评估夹具的结构契约。
- `docs/MVP_FLOW.md`：MVP 状态流、安全条件与人工门控说明。
- `examples/decision-objects/`：正常路径与人工升级的完整合成示例。
- `examples/synthetic-inputs/shared-design-capacity/`：T-003 四份公开合成输入材料、追溯清单与来源说明。
- `docs/HANDOFF.md`：仓库级恢复入口，不保存实时任务状态。
- `docs/handoffs/`：暂停、换人、复杂集成或发布时使用的历史交接。
- `docs/decisions/`：重要产品与技术决策记录。

## 快速开始

### 1. 克隆仓库

```bash
git clone git@github.com:imnotCheGuevara/nexus-align.git
cd nexus-align
```

### 2. 建立 Python 环境

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Windows PowerShell 激活命令：

```powershell
.venv\Scripts\Activate.ps1
```

### 3. 启动最小服务

T-004 骨架仅在本机 `127.0.0.1` 监听，不需要模型或 API Key：

```bash
python -m app
```

另开一个终端检查服务：

```bash
curl --fail --silent http://127.0.0.1:8000/health
```

正常响应：

```json
{"status":"ok","service":"nexus-align","mode":"skeleton","contract_version":"1.0.0"}
```

如需修改端口，先把 `.env.example` 复制为 `.env`，再把其中的值导入当前 shell。程序不会自动读取 `.env`，也不要把 `.env` 提交到仓库：

```bash
set -a
source .env
set +a
python -m app
```

服务启动前会校验内置 Decision Object Schema；Schema 缺失或无效、端口配置错误、端口占用时会明确失败，不会进入等待状态。当前骨架只提供健康检查，不包含 Agent 编排、持久化、身份认证或业务 API。

### 4. 生成设计文档

```bash
python work/build_agent_design_map_pdf.py
```

生成结果位于 `output/pdf/`。

### 5. 运行仓库检查

```bash
python scripts/check_repo.py
python scripts/validate_decision_objects.py
python scripts/validate_synthetic_inputs.py
python -m unittest discover -s tests -v
python -m compileall -q app scripts tests work
```

## 团队协作流程

1. 在 GitHub Issue 中认领任务并确认范围、依赖和验收条件；Issue/PR 是实时状态的唯一来源。
2. 从最新 `main` 创建独立分支，例如 `feat/yang-meeting-gate`。
3. 让 Codex 遵循根目录 `AGENTS.md`，只加载当前任务需要的 Issue/PR、决策、代码和必要交接。
4. 只修改本任务范围内的内容，并运行相应检查。
5. 推送分支并创建一个带 `Closes #<Issue>` 的 Pull Request；不要直接推送到 `main`。
6. 至少由另一位组员检查最新提交后再合并；合并即完成任务并关闭 Issue，不再创建状态同步 PR。
7. 只有暂停、换人、复杂集成或发布时才新增 handoff。

完整规则见 `CONTRIBUTING.md` 和 `AGENTS.md`。

## 产品边界

Agent 可以理解、检索、路由、转译、澄清、识别冲突并提出 Meeting Gate 建议，但不能替代真人行使组织权力、承担风险责任或做最终决定。

## 安全

不要提交 API Key、密码、访问令牌、真实客户数据或其他敏感信息。请使用 `.env` 保存本地变量，并只提交 `.env.example` 中的变量名称。
