# Handoff: T-004 Minimal Runnable Engineering Skeleton

- 日期：2026-09-14
- 负责人：Wang / `@yehouwang-dev`
- Issue：#4 / `TASKS.md` T-004
- 分支：`feat/wang-t004-engineering-skeleton`
- 状态：REVIEW

## 任务目标

建立三名组员可从零安装、启动和验证的最小 Python 工程骨架，并沿用 T-002 Decision Object 契约。

## 已完成

- 新增 `python -m app` 本地启动入口和 `GET /health` 健康检查。
- 服务启动前校验 T-002 JSON Schema；配置、契约或端口失败均返回明确错误并退出。
- 服务仅监听 `127.0.0.1`，不读取或返回 Decision Object、请求头、Cookie 或本地文件。
- 新增不含秘密信息的 `.env.example` 和从零启动说明。
- 新增真实 HTTP、未知路径、非法端口、缺失契约和端口占用测试。
- CI 运行全部测试，并编译 `app`、`scripts`、`tests` 和 `work`。

## 主要文件

- `app/__main__.py`：本地健康服务和启动失败处理。
- `.env.example`：可选端口配置示例。
- `tests/test_app.py`：工程骨架测试。
- `README.md`：安装、启动、健康检查和配置说明。
- `.github/workflows/repository-check.yml`：CI 测试与编译入口。
- `scripts/check_repo.py`：检查 T-004 必需文件存在。

## 运行方法

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m app
curl --fail --silent http://127.0.0.1:8000/health
```

## 验证结果

- `python scripts/check_repo.py`：通过，12 个必需文件完整。
- `python scripts/validate_decision_objects.py`：通过，2 个示例有效。
- `python -m unittest discover -s tests -v`：通过，20 项测试成功。
- `python -m compileall -q app scripts tests work`：通过，无输出。
- `git diff --check`：通过，无空白错误。
- `NEXUS_PORT=8765 python -m app`：成功启动并监听本机地址。
- `curl --fail --silent http://127.0.0.1:8765/health`：返回 `status=ok`、`mode=skeleton` 和契约版本 `1.0.0`。

## 未完成与已知问题

- 当前只提供 T-004 健康检查，不实现 Agent 编排、持久化、业务 API 或 T-005 Demo。
- T-003 正式模拟材料完成后，需要验证其与 T-002 契约兼容。

## 风险与待确认项

- Python 标准库 HTTP 服务用于本地演示骨架，不是生产部署服务器。
- `.env` 不会自动加载，避免为一个端口配置新增依赖；README 已提供显式加载方法。
- 真实身份、权限、模型和外部资料接入仍属于后续工程决定。

## 下一步

1. 由组员 Review T-004 的启动方式、失败行为和范围边界。
2. T-003 合并后，用正式模拟材料运行现有契约校验器。
3. T-005 在本骨架上增加业务 API、编排和可重复端到端流程。
