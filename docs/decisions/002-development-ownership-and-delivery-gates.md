# Decision 002: Three-Person Ownership and Delivery Gates

- 状态：Proposed
- 日期：2026-09-12
- 决策人：Yang、Wang、He共同确认；当前提案负责人为Yang
- 关联 Issue / PR：Issue #8 / PR #7 / `TASKS.md` T-007

## 背景

现有项目说明书给出产品、Agent后端和前端Demo三类职责，但仓库尚未记录具体人员、阶段依赖和每个Agent的实施与验收责任。如果三个人直接平均拆分12个Agent，容易产生多个不兼容的Decision Object和重复编排逻辑。

## 备选方案

1. 每人实现四个Agent：表面平均，但共享Schema、状态和证据链容易分裂。
2. 按技术层分工：一人产品与评估、一人统一Agent后端、一人前端与Demo；通过共同Schema协作。
3. 所有人共同修改所有模块：短期灵活，但责任与验收边界不清晰。

## 决定

提议采用方案2：

- 一号Yang负责产品契约、Decision Object、人工金标准、集成验收和答辩。
- 二号Wang负责12个Agent的统一实现、Orchestrator、API、状态、证据和日志。
- 三号He负责四份模拟材料、前端、人工覆盖、KPI、录屏和离线演示。
- 所有工作按G0-G8阶段门推进；G1 Decision Object契约冻结后才能全面并行开发。

该决定当前为Proposed。人员和 GitHub 账号已确认：Wang 为 `@yehouwang-dev`，He 为 `@evelyn00556`；Wang 的新账号邀请仍待本人接受，技术栈和两人对最终职责的接受仍待 Review 确认。

## 后果

- 优点：后端架构只有一个责任人，减少12个Agent接口分裂；产品答案和前端呈现分别有人负责。
- 代价：二号的实现工作量较大，需要先跑最短链路，再分批补齐Agent。
- 风险：若二号阻塞，后端成为关键路径；必须保留fixture，使三号可独立推进页面。
- Yang需要控制需求，不能同时成为所有模块的实际开发者。

## 重新评估条件

- 团队人数或成员能力发生变化。
- 比赛平台要求每个Agent以不同技术形式独立部署。
- 技术栈或Decision Object发生破坏性变化。
- 任一关键负责人阻塞超过一天，且现有fixture或handoff无法继续推进。
