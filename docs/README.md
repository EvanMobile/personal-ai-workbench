# Personal AI Workbench 文档索引

**更新日期：** 2026-12-06
**用途：** 本文档只做导航与权威入口说明，不替代各权威文档的正文。

## 1. 权威顺序

发生冲突时按以下顺序处理：

```text
Owner 决策 / 已批准 ADR
  > 源码 / 测试 / Migration / Git 当前事实
  > PROJECT_CONTEXT.md（经核对的上下文）
  > 当前设计 / 契约
  > 历史快照、验收、交接与聊天记录
```

`PROJECT_CONTEXT.md` 仍是 Agent 工程协作的第一入口；本文档只帮助定位详细材料。

## 2. 当前状态入口

- [PROJECT_CONTEXT.md](../PROJECT_CONTEXT.md) — 项目上下文、治理、当前阶段与边界。
- [B2 Dataset / Source 正式验收记录](implementation/rag-lab-b2-dataset-source-closeout.md) — B2 核心 `PASS WITH WARNINGS`；M1-B 整体 `NOT READY`；B3 完整施工 `NOT READY`。
- [Langfuse Observability Phase 1 验收归档](implementation/langfuse-observability-phase-1.md) — `ACCEPTED`；独立、按需启动的观测服务，不是 Workbench 运行依赖，不是 M05 Run 集成。
- [Infrastructure Control v1](implementation/infrastructure-control-v1.md) — 已实现并验证；管理 Langfuse 与当前 Colima `default` Profile 生命周期，不迁移或重建数据。
- [Infrastructure Commit 1 阶段存档](archive/infrastructure-commit1-v1.md) — 六域 61 项能力、628 项二级能力、状态/策略/跨域关联、导航与六域 UI；**Commit 1 已实现；领域级导航补充已通过最终审查；代码提交已完成（`82209cf`），文档提交未完成**。
- [Infrastructure Commit 1 施工日志](implementation/infrastructure-commit1-construction-log-20261206.md) — 从基础设施导航到六域能力体系、kind/跨域关联修正、UI 与导航同步、运行恢复的时间线。
- [RAG Lab 当前状态快照（2026-11-30）](implementation/rag-lab-current-status-2026-11-30.md) — 历史快照，保留其原始时间与状态；当前施工以更新的验收记录和 `PROJECT_CONTEXT.md` 为准。
- [Claude Code Permission Policy](governance/claude-code-permission-policy.md) — 项目级权限策略、分层、验证与未解决问题。

## 3. 工程治理

- [Frozen Engineering Scope v1.0](governance/frozen-engineering-scope-v1.0.md)
- [Human-Owned Engineering, AI-Assisted Implementation](governance/human-owned-engineering.md)
- [多模型工程协作约定](governance/multi-model-engineering-collaboration.md)
- [GPT → Claude Code 任务交接协议](governance/gpt-cc-task-handoff-protocol.md)
- [Claude Code Permission Policy](governance/claude-code-permission-policy.md)

## 4. 架构

- [总体架构](architecture/overview.md)
- [七模块职责与依赖](architecture/module-responsibilities-and-dependencies.md)
- [Personal Knowledge 对象生命周期](architecture/personal-knowledge-object-lifecycle.md)
- [FE Design System / Infrastructure 阶段存档](archive/fe-design-system-infrastructure-v1.md) — Implemented / Verified（Build + FE checks + visual spot check）/ Commit pending
- [Infrastructure Commit 1 阶段存档](archive/infrastructure-commit1-v1.md) — 六域能力地图、数据模型、导航与六域 UI；Commit 1 Implemented; final nav review passed; code commit 82209cf; docs commit pending
- [Project Archive Index](archive/README.md) — 阶段存档索引与仓库外权威文档说明

## 5. 路线图

- [工程路线图 v1.0](roadmap/engineering-roadmap-v1.0.md)
- [P1.M1 实施准备](roadmap/p1-m1-implementation-preparation.md)
- [RAG Lab Phase 0 审计与实施计划](roadmap/rag-lab-phase-0-audit-and-implementation-plan.md) — 含 2026-11-30 amendment；历史段落中的旧状态不覆盖当前验收记录。

## 6. 实施与验收

### RAG Lab

- [B0.2 Output Data Audit](implementation/rag-lab-m1-b-b0-data-audit.md)
- [B1 Implementation Plan](implementation/rag-lab-m1-b-b1-implementation-plan.md)
- [B1 Acceptance](implementation/rag-lab-m1-b-b1-acceptance.md)
- [B2 Dataset / Source 正式验收记录](implementation/rag-lab-b2-dataset-source-closeout.md)
- [B3 Parser Design](implementation/rag-lab-m1-b-b3-parser-design.md) — `REVISED DESIGN / PENDING ARCHITECTURE REVIEW`
- [M2 Chunking Design](implementation/rag-lab-m2-chunking-design.md) — `PARTIAL IMPLEMENTATION`（Native Fixed + Character）；LangChain/Token/Persistence pending
- [B3 → M2 Implementation Contract](implementation/rag-lab-b3-m2-implementation-contract.md) — `PENDING ARCHITECTURE REVIEW`
- [ADR-0001: Chunking Providers, Length Units, PDF Page Model](decisions/0001-chunking-providers-tokenizer-and-pages.md) — `ACCEPTED；PARTIALLY IMPLEMENTED`
- [M1-A FE Delivery](implementation/rag-lab-m1-a-fe-delivery.md)
- [M1-A Round 3 API/Facade Plan](implementation/rag-lab-m1-a-round-3-api-facade-plan.md)
- [M1-A i18n Audit](implementation/rag-lab-m1-a-r3.4.3-i18n-audit.md)
- [Current Status Snapshot（2026-11-30，历史）](implementation/rag-lab-current-status-2026-11-30.md)

### Infrastructure

- [Infrastructure Commit 1 阶段存档](archive/infrastructure-commit1-v1.md)
- [Infrastructure Commit 1 施工日志](implementation/infrastructure-commit1-construction-log-20261206.md)
- [FE Design System / Infrastructure 阶段存档](archive/fe-design-system-infrastructure-v1.md)

### Observability

- [Langfuse Observability Phase 1 验收归档](implementation/langfuse-observability-phase-1.md) — `ACCEPTED`；验证范围、限制与未验证事项以正文为准。
- [Langfuse 部署与使用说明](../infra/langfuse/README.md)
- [Infrastructure Control v1](implementation/infrastructure-control-v1.md) — 全局状态、生命周期、Host Executor 与数据保护边界。

## 7. RAG 设计/决策文件

以下文件已纳入项目文档目录，仍按各自状态标记为设计/契约，不表示功能已实现；Git 提交状态以实际 Git 历史为准：

```text
docs/decisions/0001-chunking-providers-tokenizer-and-pages.md   (ACCEPTED / PARTIALLY IMPLEMENTED)
docs/implementation/rag-lab-m1-b-b3-parser-design.md            (PENDING ARCHITECTURE REVIEW)
docs/implementation/rag-lab-m2-chunking-design.md               (PARTIAL IMPLEMENTATION)
docs/implementation/rag-lab-b3-m2-implementation-contract.md    (PENDING ARCHITECTURE REVIEW)
```

## 8. 使用与开发指南

- [本地启动与体验指南](guides/local-workbench-preview-guide.md)
- [API README](../services/api/README.md)
- [Personal Knowledge](../products/personal-knowledge/README.md)
- [Personal Arsenal](../products/personal-arsenal/README.md)
- [Project Replay](../products/project-replay/README.md)
- [Personal Arsenal 资产库](../personal-arsenal/README.md)

## 9. 历史与本地材料

- `reports/`：本地工作报告与审计记录，默认被 Git 忽略，不作为正式验收文档。
- `backups/`：本地备份，默认被 Git 忽略。
- 历史 Roadmap / Status / Acceptance 中的旧状态保留原样；当前状态以 `PROJECT_CONTEXT.md`、正式验收记录与 Git 代码事实为准。
- 不删除历史设计、决策或验收证据；需要标记过时内容时，使用 `Superseded` 或日期说明，并指向替代文档。

## 10. 文档维护规则

1. 新增重要文档时同步更新本索引。
2. 不创建与 `PROJECT_CONTEXT.md` 竞争的第二份“当前状态”主文档。
3. 设计、计划、提案必须明确状态；不得写成已实现。
4. 历史记录保留日期与原始结论，不静默改写。
5. 正式文档进入 Git；`reports/` 与 `backups/` 保持本地忽略。

## 11. Personal Knowledge

- [Schema Foundation 实施记录](implementation/personal-knowledge-schema-foundation.md) — `IMPLEMENTED (CODE) / MIGRATION PREPARED — NOT APPLIED / DB VERIFICATION PENDING`；目标库尚未升级，DB tests 未执行。
