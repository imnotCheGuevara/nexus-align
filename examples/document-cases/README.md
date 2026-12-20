# 四组推荐演示材料

全部为虚构演示材料，支持在推荐材料页面直接使用或下载。

| ID | 案例 | 文件 |
| --- | --- | --- |
| shared-design | 原共享设计资源案例 | 四份 PDF，保留原始英文材料事实与引用 |
| university | 大学小组做 pre | 三份 DOCX |
| recruitment | AI 与人事协作 | 五份 DOCX |
| routine | 每周办公用品盘点 | 任务 DOCX、职责 PDF、安排 XLSX |

`case.json` 保存核对后的正文、文件摘要、简介与组织架构。Markdown 是维护用正文，不重复作为来源或出现在网页整组下载中。讲解参考和测试预期不在此目录的输入清单中。

运行 `python3 scripts/seed_document_cases.py` 将案例、组织架构和原文件预加载到数据库。无 DATABASE_URL 时使用本地 SQLite，有 DATABASE_URL 时复用现有 Postgres 文档表。Web 服务启动也会初始化。该过程不调用模型。

已存在的同版本内容不可覆盖；更新材料或组织架构时增加 case.json 的 version 并同步文件 SHA-256、提取正文和来源引用。旧版本正文及原文件保留在数据库，旧运行记录关联原版本。

本组素材不代表功能已通过真实模型验收，也不构成真实参与或批准。网页另行模拟本轮参与确认，所有最终建议仍需真人审核。
