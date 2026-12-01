# Personal AI Workbench — 功能历史

| Date | Feature / Milestone |
|---|---|
| 2026-11-21 | Personal Knowledge P1.M1 本地工作台与知识资产闭环（已交付） |
| 2026-11-24 | 全局 zh-CN / en-US 界面切换（已交付） |
| 2026-11-24 | DingTalk 手动消息测试链路（已交付） |
| 2026-11-24 | Personal Arsenal 工程资产库基础结构（施工中） |
| 2026-11-26 | RAG Lab M1-A Execution / Dossier 基础与 RAG FE（已交付） |
| 2026-11-27 | RAG Lab B1 Dataset Schema / Migration / M03 基础（已交付） |
| 2026-11-30 | M05 Execution Runtime 事务与幂等增强（已交付） |
| 2026-12-01 | RAG Lab B2 Dataset / Source 管理（已交付） |
| 2026-12-01 | Langfuse Observability Phase 1（已交付） |
| 2026-12-01 | Infrastructure Control v1（已交付） |
| 2026-12-02 | RAG Lab B3-A1/A2 Shared UoW + Document Pages / Block Foundation（已交付；Runtime 92 passed；Migration b3a2d7c41e09 仅 workbench_test） |
| 2026-12-02 | RAG Lab B3-B/B3-C TXT Preflight + TXT Parser（实现完成；含 Preflight/SourceInput 绑定与 parser_config 白名单硬化；纯单元测试 37 passed；待审查；未提交） |

> 2026-12-02 边界备注：B3-A1/A2、A3 Verified Source Snapshot、A4 Canonical Parser IR 已验收；B3-B/B3-C 已实现并通过纯单元测试，等待审查与提交；B3-D PDF（License Gate）、B3-E Parsing Worker、B3-F Read API、B3-G Acceptance、M2 Chunking 尚未完成。未修改 `workbench` 开发库。

维护规则：重要功能正式完成并验收后追加一行；普通代码修改、Bug Fix 和中间施工进度不追加。
