# 全模型开发测试（不算真人验收）

本目录保存 2026-09-17 的真实 DeepSeek 开发测试。输入是 T-003 合成材料；
审批反馈 artifact 明确为 `TEST-INPUT-not-human-acceptance`。没有调用最终真人确认。

- 全部 A01–A12 实际成功调用，22 次调用；A01–A11 输出有下游采用记录。
- 最终为 `NO_MEETING / AWAITING_HUMAN`，不是已批准决定。
- 原文引用检查 16/16；材料提供角色保留 4/4；所有运行信封和最终 V1 快照通过验证。
- Agent 耗时合计 69.952 秒；输入 71456、输出 14454 tokens（按模型 usage）。
- 按 CNY 3/12 的保守费率，该次调用上界 CNY 0.387816；它是本次开发预算的一部分。
- `semantic-variants.json` 另含真实同义改写、容量变化、相互矛盾材料及旧摘要冲突的定向测试。

开发测试先于最终补充的产物选择与纠正界面改进，不能冒充最新提交的三次真人验收。
三次新状态真人交互、独立云端部署及数据库持久化在线检查仍待完成。

复核：`python scripts/audit_semantic_run.py examples/development-runs/deepseek-2026-09-17/run.8acabda7e9ea4653be68bfd962f7ae1b`。
覆盖率只代表本固定输入的引用/角色检查，不代表模型语义正确率或真实业务效果。
