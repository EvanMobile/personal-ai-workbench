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
| 2026-12-02 | RAG Lab B3-A1/A2 Shared UoW + Document Pages / Block Foundation（已交付；Commit db3e0fc；Runtime 92 passed；Migration b3a2d7c41e09 仅 workbench_test） |
| 2026-12-02 | RAG Lab B3-A3/A4 Verified Source Snapshot + Canonical Parser IR（已验收；Commit d283a54；A3/A4 纯单元回归 65 passed） |
| 2026-12-02 | RAG Lab B3-B/C TXT Preflight + TXT Parser（实现完成；纯单元测试 29 passed） |
| 2026-12-02 | RAG Lab B3-B/C Contract Hardening（Preflight / SourceInput 绑定 + parser_config 白名单；纯单元测试 37 passed） |
| 2026-12-02 | RAG Lab B3-B/C Git Finalization（Commit e75e7af，Push 成功；A3/A4 + B3-B/C 全量纯单元回归 102 passed） |
| 2026-12-02 | RAG Lab M2 Core Phase 1（Native Fixed + Character；CanonicalChunk / SourceSpan 契约；Block Range Overlap 校验；Tiktoken Offline Cache Integrity Guard；32 passed；Tiktoken 0.14.0 真实 Token 模式仍 BLOCKED；Commit 见本轮交付） |

> 2026-12-02 边界备注：B3-A1–A4 与 B3-B/C 已验收并提交（db3e0fc、d283a54、e75e7af）；M2 Core Phase 1 纯 Chunking 已完成（Native Fixed + Character、SourceSpan 校验、Block overlap 校验、Tiktoken 离线缓存完整性 Guard），但 M2 Persistence、M05 Worker 集成、真实 Token 模式（tiktoken 0.14.0 trusted hash 未核实）、LangChain Fixed/Recursive、B3-E Parsing Runtime / Persistence / Data Readiness、B3-F Read API、B3-G Acceptance、PDF Parser（License Gate）与 Markdown Parser 尚未完成；尚未形成完整 RAG Ingestion → Chunking → Embedding → Retrieval Pipeline。未修改 `workbench` 开发库。

维护规则：重要功能正式完成并验收后追加一行；普通代码修改、Bug Fix 和中间施工进度不追加。
