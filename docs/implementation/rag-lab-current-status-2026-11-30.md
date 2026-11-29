# RAG Lab — Current Status Snapshot

**Date：2026-11-30（Asia/Shanghai）**
**Type：Project Snapshot / Handover Note**
**Authority：当前状态快照；不覆盖历史 Acceptance、Roadmap 或 Handover。**

---

## 1. Repository State at Snapshot Time

```text
Branch: main
HEAD:   documentation checkpoint commit (parent bf7f4dc; see git log)
Origin: local ahead 4 / origin ahead 0
```

Worktree after the checkpoint commit：

```text
Tracked modified: 0
Untracked:        4 (excluded B3/M2/Contract/ADR design files)
Staged:            0
```

具体以 `git status --short` 为准。被排除的设计文件未进入本次提交。

---

## 2. Phase Status

| 阶段 | 状态 | 说明 |
|---|---|---|
| P1.M1 / Personal Knowledge | 已完成 | 既有纵向切片与 i18n 已提交 |
| M1-A Execution / Dossier | 已完成 | M05 Runtime/Worker、M06 Facade、M01 API、RAG FE |
| M1-B B1 | **FROZEN / COMMITTED** | 六表、Migration `8e66bec94618`、Parser Contract、M03 Services；提交于 `427a8ed`，未 Push |
| M1-B B2 | **IMPLEMENTED / COMMITTED / NOT CLOSED** | Dataset/Source API、Storage、Facade、FE、Tests 已提交于 `bf7f4dc`；Final Closeout 尚未完成 |
| M05 Runtime Enhancement | **COMPLETE / SOURCE-REVIEWED** | JCS Canonical JSON、legacy hash 兼容、Lease Guard、Atomic Multi-Job、M05 Shared UoW 接口；提交于 `536f2e4` |
| M1-B B3 | **DESIGN REVISED / NOT IMPLEMENTED** | Parser Design v1.2.0 等待最终实施契约确认；Parser/Page/Worker/UI 未编码 |
| M2 Chunking | **DESIGN REVISED / NOT IMPLEMENTED** | Chunking Design v1.2.0 等待最终实施契约确认；必须等待 B3 验收 |

当前测试状态：

```text
269 passed
PostgreSQL 17.12
```

完整后端测试已通过；历史 B1 冻结记录仍保留 **200 passed** 的原记录。

---

## 3. Completed / Not Completed

### Completed

- P1.M1 Personal Knowledge 基线。
- M1-A Execution & Dossier Foundation。
- B1 Schema/Migration/M03 Service/Parser Contract。
- B0.2 Output Data Audit（READY WITH CONSTRAINTS）。
- B2 Dataset/Source 实现（已提交，尚未 Closeout）：
  - Dataset API / Source upload / local storage / SHA256 / dedup
  - Source content validation
  - Dataset FE 导入与 Source 列表
  - B2 tests
- M05 Runtime Enhancement：
  - 严格 JCS Canonical JSON；Python int 安全整数边界已修复
  - `legacy_json_fingerprint` 保留旧 `json.dumps` 语义
  - 新 Multi-Job `creation_fingerprint` 使用 JCS
  - transaction-aware Lease Guard
  - Atomic Multi-Job Creation
  - M05 Shared UoW 接口
  - 269 passed；无新增 Migration

### Not Completed

- B2 Final Closeout。
- B3 Parser implementation。
- B3 Parser Result Persistence / Source Snapshot。
- B3 Page/Block persistence / Parsing Worker / Inspection UI。
- B3 Acceptance。
- M2 Chunking implementation。
- Embedding / Vector Index / Retrieval / Reranking / Evaluation。
- PyMuPDF License Gate。

---

## 4. Database / Runtime Facts

```text
PostgreSQL 17.12
workbench migration: 8e66bec94618
pgvector extension: not enabled (only plpgsql currently)
SQLite: not current
```

- M05 是唯一 Execution Runtime；不得新增第二套任务系统。
- `workbench` 已应用 B1 Migration。
- 未新增 Migration。
- B2 文件存储在应用管理目录；实现已提交，但 Final Closeout 未完成。
- 当前 Git 工作区仅剩被排除的 B3/M2/ADR 设计文件，未清理或覆盖。

---

## 5. Current ADR / Design Decisions

- [ADR-0001](../decisions/0001-chunking-providers-tokenizer-and-pages.md)（untracked，未提交）
  - Native Provider = Fixed-size
  - LangChain Provider = Fixed / Recursive
  - LlamaIndex = Adapter Contract only
  - Character / Token length units
  - `rag_document_pages` PDF Page model
- [B3 Parser Design v1.2.0](rag-lab-m1-b-b3-parser-design.md)（untracked，未提交）
- [M2 Chunking Design v1.2.0](rag-lab-m2-chunking-design.md)（untracked，未提交）
- [B3 → M2 Implementation Contract](rag-lab-b3-m2-implementation-contract.md)（untracked，未提交）

设计文档是设计契约，不代表代码已实现。

---

## 6. Current Construction Order

```text
1. Documentation / Context Alignment — 完成
2. M05 Runtime Enhancement — 完成
3. B2 Final Closeout — 下一步
4. B3 Parser Implementation
5. B3 Acceptance
6. M2 Chunking
```

门禁：

- M05 增强已完成；M05 Shared UoW 接口完成不等于 B3 端到端 UoW 完成。
- B2 实现已提交，但不得把提交当成 Final Closeout。
- B3 未验收前不开始 M2。
- 设计完成不等于代码完成。

---

## 7. Open Blockers / Risks

1. **Hash 字段双语义**：`execution_runs.idempotency_payload_hash` 当前承载旧单 Job Legacy Hash 与新 Multi-Job Creation Fingerprint 两种语义。跨 API 复用相同 idempotency key 必须 fail closed；未来统一迁移需要版本化设计。
2. **M03 尚未 transaction-aware**：`DocumentSetService` 仍自行 commit。
3. **M06 尚未形成真实 ParsingFacade Shared UoW**。
4. **B3 Parser Result Persistence / Source Snapshot 尚未实现**。
5. **M2 Chunking 尚未实现**。
6. **B2 未 Closeout**：实现已提交，但 Final Closeout 尚未完成，不能宣称 B2 已交付。
7. **B3/M2 设计仍待最终架构复核**。
8. **PyMuPDF License Gate**：许可证未决；不得安装或开始正式 PDF Parser。
9. **pgvector 未启用**：PostgreSQL 17 是当前数据库，但 pgvector 只是后续方向。
10. **文档历史冲突**：旧 Roadmap/Context 仍有过期状态；本轮仅做对齐，不删除历史。

---

## 8. Documentation Authority

| 文档类型 | 权威用途 |
|---|---|
| Owner 决策 / ADR | 产品方向与架构决策 |
| 源码 / Tests / Migration / Git | 当前实现事实 |
| B3/M2 Design / Contract | 详细设计契约；pending review 时不是实现事实 |
| `PROJECT_CONTEXT.md` | Agent 当前施工上下文与入口 |
| `README.md` | 项目介绍、入口与文档导航 |
| Project Snapshot / Acceptance / Handover | 历史过程与阶段存档 |

冲突处理：

```text
Owner/ADR 决策
  > 源码/测试/Git 当前事实
  > 修订后的 PROJECT_CONTEXT
  > 当前设计文档
  > 历史记录
```

设计意图与当前实现事实必须分别表述，不得用一个覆盖另一个。

---

## 9. Next Handover

下一阶段执行者应先阅读：

1. [PROJECT_CONTEXT.md](../../PROJECT_CONTEXT.md)
2. [B3 Parser Design](rag-lab-m1-b-b3-parser-design.md)
3. [B3 → M2 Implementation Contract](rag-lab-b3-m2-implementation-contract.md)
4. [ADR-0001](../decisions/0001-chunking-providers-tokenizer-and-pages.md)
5. 当前代码、Git status 和 Migration 状态

下一阶段为 **B2 Final Closeout**。在获得 B2 Closeout 授权前，不开始 B3 或 M2 编码。
