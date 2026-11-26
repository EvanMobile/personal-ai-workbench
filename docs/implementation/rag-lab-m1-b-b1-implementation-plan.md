# RAG Lab M1-B B1 — Implementation Preparation Plan

**状态：FROZEN / COMPLETED — B1 已实施并通过验收，2026-11-27。**
**最终验收记录：**[rag-lab-m1-b-b1-acceptance.md](rag-lab-m1-b-b1-acceptance.md)
**范围：Schema / Migration / M03 Domain Service Foundation。**
**基线：`main` @ `5cdbb07`，M1-A 已验收；B0.2 Parser Spike 已完成；M2 Design v1.0.1 已冻结。**
**实现状态：B1 代码、Migration 与测试仍在工作区，尚未 Commit / Push。**
**B0.2 Audit：READY WITH CONSTRAINTS / COMPLETED（见 [B0.2 Data Audit](rag-lab-m1-b-b0-data-audit.md)）。**

---

## 1. Executive Summary

B1 的目标是为 M1-B 建立可持久化、可测试的领域基础：

- B1 创建 6 张表：M03 5 张、M06 1 张。M1-B 总设计中的 M05 Artifact/Verification 2 张表延期到 B4。
- 稳定 Parser Protocol / ParsedDocument IR（仅契约，不实现 Parser）。
- M03 Dataset / DocumentSet / Document / DocumentBlock 的持久化 Service 基础；Source 只建 Schema，不建 Service。
- 与现有 M1-A Execution 模型保持模块边界。
- 不实现文件上传、Parser、Parsing Worker、Artifact 执行、Verification 执行、Backup/Restore、FE、Chunking。

当前关键判断：

- B1 6 张表及关键 Schema 决策已按 Round 2 关闭；额外 PDF、异常 PDF、OCR、多栏、Table 验证不再是 B1 的前置条件。
- PyMuPDF 仍不得作为 B1 正式依赖安装；Schema/IR/Service 可以先建，正式 Parser Adapter 待许可证决策。
- M2 已冻结，但 M2 实现必须等待 M1-B B1–B5 完成并通过门禁。

---

## 2. Current Repository Baseline

### 2.1 Git / Runtime

| 项目 | 当前值 |
|---|---|
| Branch | `main` |
| HEAD | `5cdbb07 feat(runtime): manage worker lifecycle in workbench` |
| origin/main | `5cdbb07` |
| Worktree | B1 实现、Migration、测试与设计文档均未提交；M2 设计文档保持未跟踪 |
| Database | PostgreSQL 17.12 |
| Alembic head（测试库） | `8e66bec94618` |
| 当前 RAG 表 | M1-A 六表 + B1 六表（测试库）；生产开发库 `workbench` 未应用 B1 Migration |

### 2.2 已有 M1-A 结构

- `rag_dossiers`
- `execution_runs`
- `execution_steps`
- `execution_jobs`
- `execution_job_attempts`
- `execution_events`

M1-A API / Worker / Evidence State 已实现并验收。

### 2.3 B0.2 证据

B0.2 已对真实 TXT/PDF 完成隔离 Spike：

- 真实 TXT：608,315 字符，120 章，UTF-8；
- 真实 PDF：325 页，文本层存在，字符偏移在固定 canonical text 下可精确重放；
- Table 0 个、Figure/多栏/异常样本未验证；
- Spike 输出只在 `/tmp`，未进入正式 DB。

B0.2 的结论是“有条件可行”，不是 B1 的阻塞；B1 不安装 PyMuPDF、不实现 Parser。

---

## 3. Scope / Non-goals

### 3.1 B1 In Scope

1. B1 6 张表：M03 五张 + M06 `rag_dossier_datasets`。
2. M03 基础 Domain Service：
   - Dataset
   - DocumentSet
   - Document
   - DocumentBlock
   （Source 只有 ORM/Schema，不实现 SourceService）
3. Parser Protocol / ParsedDocument IR（仅类型契约）。
4. M06 `rag_dossier_datasets` 关联模型。
5. Schema/ORM 一致性、约束、删除行为、offset 契约测试。
6. Module boundary 测试扩展到 M03/M05/M06。
7. B2/B3/B4 的未来字段与状态预留，不在 B1 执行。

### 3.2 B1 Out of Scope

- 文件上传 / 文件 Storage 实现（B2）
- 真实 Parser / PyMuPDF 依赖（B3）
- Parsing Worker / parse run（B3）
- Artifact 写入执行（B4）
- Verification 执行（B4）
- Backup / Restore（B4）
- Dataset Workspace FE（B5）
- Chunking（M2）
- Embedding / pgvector（M3）
- Retrieval / Reranking / Evaluation（M5/M7）

---

## 4. Module Ownership

| 表 | 模块 | 所有者职责 |
|---|---|---|
| `rag_datasets` | M03 | Dataset 聚合 |
| `rag_sources` | M03 | 原始文件元数据 / 生命周期 |
| `rag_document_sets` | M03 | 一次解析输出 |
| `rag_documents` | M03 | 单文档 canonical text |
| `rag_document_blocks` | M03 | 结构与定位最小单元 |
| `rag_dossier_datasets` | M06 | Dossier↔Dataset 关联 |
| `execution_artifacts` | M05 | 执行证据文件登记；**B4 创建/实现，不在 B1 migration** |
| `execution_verifications` | M05 | 独立校验记录；**B4 创建/实现，不在 B1 migration** |

### 4.1 模块依赖

```text
M01 API
  -> M06 Facade
     -> M03 Dataset/Document/Block Services
     -> M05 Execution Runtime

M03 -> 不依赖 M05 Execution ORM/表
M05 -> 不依赖 M03 Domain
M06 -> 通过 M03/M05 public service/read models 协调
```

### 4.2 强制边界

- M03 表不能有指向 `execution_*` 的 FK。
- M05 表不能有指向 `rag_datasets/rag_sources/rag_documents/...` 的 FK。
- M06 `rag_dossier_datasets` 只关联 Dossier 与 Dataset，不拥有 Dataset。
- Dataset 独立聚合；删除 Dossier 只删除 Join，不删除 Dataset。
- M06 不直接写 M03 Domain ORM；M03 Service 负责写入。
- M06 不直接访问 M05 ORM；通过 M05 public service/read model。
- 不新增跨模块 ORM 外键，使用逻辑 ID 引用。

---

## 5. M1-B Table Design and B1 Creation Scope

> M1-B 总设计包含 8 张表；B1 只创建 M03 5 张 + M06 Join 1 张。M05 `execution_artifacts` / `execution_verifications` 的完整设计保留在本节，但**延期到 B4**。Round 2 已确认的 B1 字段/约束标记为 **CONFIRMED**；B4 表的具体字段仍待 B4 决策。

### 5.1 `rag_datasets` — M03

| 字段 | SQL 类型 | Null | Default | 说明 |
|---|---|---:|---|---|
| `id` | `String(64)` | no | `new_id("rdst")` | PK |
| `name` | `String(200)` | no | — | Dataset 名称 |
| `description` | `Text` | no | `""` | 描述 |
| `status` | `String(32)` | no | `draft` | draft / ingesting / ready / partial / failed |
| `created_at` | `DateTime(tz)` | no | `utcnow` | |
| `updated_at` | `DateTime(tz)` | no | `utcnow` / onupdate | |

约束/索引：

- PK `id`。
- CHECK `status IN ('draft','ingesting','ready','partial','failed')`。
- INDEX `(status, updated_at)`.
- **CONFIRMED（Round 2）**：Dataset name 暂不唯一。

### 5.2 `rag_sources` — M03

| 字段 | SQL 类型 | Null | Default | 说明 |
|---|---|---:|---|---|
| `id` | `String(64)` | no | `new_id("rsrc")` | PK |
| `dataset_id` | `String(64)` | no | — | FK -> `rag_datasets.id` |
| `original_filename` | `String(512)` | no | — | 原始文件名 |
| `storage_key` | `String(1024)` | no | — | B2 文件存储 key |
| `media_type` | `String(128)` | no | — | MIME/类型 |
| `size_bytes` | `BigInteger` | no | — | 文件大小 |
| `sha256` | `String(64)` | no | — | 原始文件 hash |
| `upload_status` | `String(32)` | no | `uploaded` | uploaded / stored / rejected（CONFIRMED） |
| `parse_status` | `String(32)` | no | `not_started` | not_started / queued / running / succeeded / partial / failed / cancelled（CONFIRMED） |
| `page_count` | `Integer` | yes | — | PDF 页数 |
| `parser_id` | `String(64)` | yes | — | 解析器 identity |
| `parser_version` | `String(32)` | yes | — | parser version |
| `error_code` | `String(64)` | yes | — | |
| `error_detail` | `Text` | yes | — | |
| `metadata` | `JSONB` | no | `{}` | 扩展元数据 |
| `created_at` | `DateTime(tz)` | no | `utcnow` | |
| `updated_at` | `DateTime(tz)` | no | `utcnow` / onupdate | |

约束/索引：

- PK `id`。
- FK `dataset_id -> rag_datasets.id ON DELETE RESTRICT`。
- UNIQUE `(id, dataset_id)`（供组合 FK）。
- UNIQUE `(dataset_id, sha256)`（同 Dataset 不重复 Source；CONFIRMED）。
- UNIQUE `storage_key`（全局唯一；CONFIRMED）。
- CHECK `size_bytes >= 0`。
- CHECK `page_count IS NULL OR page_count >= 0`。
- CHECK upload/parse status 枚举（CONFIRMED）。
- INDEX `(dataset_id, parse_status)`。
- Source 删除：B1 不提供删除；历史 Source 保留。
- 文件 Hash、大小、MIME、原始文件名属于 Source，不属于 Dataset/Document。
- **B1 不创建 SourceService、不写入 Source 行、不写文件、不做 hash 读回。**
- Schema 允许未来 B2/B3 写入；Source 生命周期见 §5.2a。

**Source SHA256 去重语义（CONFIRMED）：**

- 同一 Dataset 内不重复登记内容完全相同的 Source：
  `UNIQUE(dataset_id, sha256)`。
- 不同 Dataset 可以拥有相同 SHA256 的 Source。
- 同一 Source 可以在不同 DocumentSet 中重复解析。
- `source_set_hash` 不唯一，不影响 Source SHA256 去重语义。
- `storage_key` 全局唯一，不等于 `sha256` 全局唯一。

### 5.2a Source Lifecycle and Write Responsibility

| 字段 | B1 | B2 | B3 |
|---|---|---|---|
| `storage_key` | Schema only | 创建并写入真实存储 key | 只读 |
| `upload_status` | Schema only | `uploaded/stored/rejected` 生命周期 | 只读 |
| `parse_status` | Schema only | 初始 `not_started` | `queued/running/succeeded/partial/failed/cancelled` |
| `page_count` | Schema only | 不写入 | Parser 解析后写入 |
| `parser_id/parser_version` | Schema only | 不写入 | Parser 成功后写入 |
| `error_code/error_detail` | Schema only | 上传/存储错误 | 解析错误 |
| `metadata` | Schema only | 文件元数据 | 可补解析元数据 |

原则：

- **B1 仅建 Schema/ORM；不创建 Source 行。**
- **B2 负责 Upload / Storage / SHA256 / size / media type / upload_status，以及 Source 的创建。**
- **B3 负责 Parser Adapter、parse_status、page_count、parser identity、解析错误。**
- B1 不实现“Source metadata registration”Service，避免没有真实业务来源的空服务。
- B1 仅测试 Schema、约束和未来生命周期字段的容纳能力。

### 5.3 `rag_document_sets` — M03

| 字段 | SQL 类型 | Null | Default | 说明 |
|---|---|---:|---|---|
| `id` | `String(64)` | no | `new_id("rdset")` | PK |
| `dataset_id` | `String(64)` | no | — | FK -> Dataset |
| `supersedes_document_set_id` | `String(64)` | yes | — | 同 Dataset 旧 set |
| `parse_run_id` | `String(64)` | yes | — | M05 Run 逻辑引用，无 FK |
| `parser_id` | `String(64)` | yes | — | |
| `parser_version` | `String(32)` | yes | — | |
| `parser_config` | `JSONB` | no | `{}` | |
| `config_hash` | `String(64)` | no | — | |
| `source_set_hash` | `String(64)` | no | — | 输入 Source 集合 hash |
| `status` | `String(32)` | no | `building` | building / ready / partial / failed |
| `source_count` | `Integer` | no | 0 | |
| `document_count` | `Integer` | no | 0 | |
| `block_count` | `Integer` | no | 0 | |
| `failed_source_count` | `Integer` | no | 0 | |
| `created_at` | `DateTime(tz)` | no | `utcnow` | immutable |

约束/索引：

- PK `id`。
- FK `dataset_id -> rag_datasets.id ON DELETE RESTRICT`。
- UNIQUE `(id, dataset_id)`。
- 自引用组合 FK `(supersedes_document_set_id, dataset_id) -> (rag_document_sets.id, rag_document_sets.dataset_id) ON DELETE RESTRICT`（CONFIRMED）。
- **CONFIRMED（Round 2）**：`source_set_hash` 不唯一；允许相同输入配置重复创建 DocumentSet。
- CHECK status 枚举；counts >= 0。
- INDEX `(dataset_id, created_at)`。
- `parse_run_id` 只存逻辑引用，无 M05 FK。
- **DocumentSet 生命周期与不可变性（CONFIRMED）：**
  - 创建后固定：`id`、`dataset_id`、`supersedes_document_set_id`、`source_set_hash`、`parser_id`、`parser_version`、`parser_config`、`config_hash`。
  - 生命周期字段允许更新：`status`、`source_count`、`document_count`、`block_count`、`failed_source_count`。
  - `building` 阶段允许写入解析内容；达到 `ready` 或 `partial` 后，Document/Block 解析内容不可再修改。
  - 重新解析必须创建新的 DocumentSet；旧 DocumentSet 及其内容保留。
  - B1 只建 Schema/Service 基础；Parser 生命周期由 B3 执行。

### 5.4 `rag_documents` — M03

| 字段 | SQL 类型 | Null | Default | 说明 |
|---|---|---:|---|---|
| `id` | `String(64)` | no | `new_id("rdoc")` | PK |
| `document_set_id` | `String(64)` | no | — | FK -> DocumentSet |
| `dataset_id` | `String(64)` | no | — | Dataset consistency key |
| `source_id` | `String(64)` | no | — | FK -> Source |
| `ordinal` | `Integer` | no | — | 文档在 set 内序号 |
| `title` | `String(500)` | yes | — | 可由 parser 提供 |
| `text` | `Text` | no | — | canonical text |
| `char_count` | `Integer` | no | — | Python code point 数 |
| `page_count` | `Integer` | yes | — | |
| `metadata` | `JSONB` | no | `{}` | |
| `created_at` | `DateTime(tz)` | no | `utcnow` | immutable |

约束/索引：

- PK `id`。
- FK `dataset_id -> rag_datasets.id ON DELETE RESTRICT`。
- Composite FK `(source_id, dataset_id) -> rag_sources(id, dataset_id) ON DELETE RESTRICT`。
- Composite FK `(document_set_id, dataset_id) -> rag_document_sets(id, dataset_id) ON DELETE RESTRICT`。
- UNIQUE `(id, dataset_id)`。
- UNIQUE `(id, document_set_id)`（供 M2/Block 组合引用）。
- UNIQUE `(document_set_id, source_id)`（同一 DocumentSet 内一个 Source 最多一个 Document；CONFIRMED）。
- CHECK `char_count >= 0`；`page_count IS NULL OR page_count >= 0`；`ordinal >= 1`。
- INDEX `(document_set_id)`。
- 每个 Document 必须属于同一 Dataset 的 Source 和 DocumentSet。
- 原 `UNIQUE(document_set_id, source_id, ordinal)` 由 `UNIQUE(document_set_id, source_id)` 覆盖，移除冗余唯一约束；ordinal 仍按 Parser 输出顺序保存。

### 5.5 `rag_document_blocks` — M03

| 字段 | SQL 类型 | Null | Default | 说明 |
|---|---|---:|---|---|
| `id` | `String(64)` | no | `new_id("rblk")` | PK |
| `document_id` | `String(64)` | no | — | FK -> Document |
| `ordinal` | `Integer` | no | — | 文档内顺序 |
| `block_type` | `String(32)` | no | — | text / heading / code / table / figure / list / unknown |
| `text` | `Text` | no | — | block 文本 |
| `page_no` | `Integer` | yes | — | 物理 PDF page_no；TXT 可为 null |
| `char_start` | `Integer` | no | — | Document-global offset，半开 |
| `char_end` | `Integer` | no | — | Document-global offset，半开 |
| `heading_path` | `JSONB` | no | `[]` | |
| `bbox` | `JSONB` | yes | — | `[x0,y0,x1,y1]` |
| `metadata` | `JSONB` | no | `{}` | caption/table/font 等证据 |
| `created_at` | `DateTime(tz)` | no | `utcnow` | immutable |

约束/索引：

- PK `id`。
- FK `document_id -> rag_documents.id ON DELETE RESTRICT`。
- UNIQUE `(document_id, ordinal)`。
- CHECK `ordinal >= 1`。
- CHECK `char_start >= 0`（CONFIRMED）。
- CHECK `char_end >= char_start`（CONFIRMED）。
- CHECK `page_no IS NULL OR page_no >= 1`。
- CHECK `block_type IN ('text','heading','code','table','figure','list','unknown')`（CONFIRMED）。
- INDEX `(document_id, page_no)`。
- Block 查询必须按 `ordinal ASC` 稳定排序。
- 不要求不同 Block 的 offsets 连续或相邻。
- `ordinal` 表示 Parser 输出顺序，不额外承诺语义阅读顺序。
- **Service-level invariants**:
  - `char_end <= document.char_count`；
  - `document.text[char_start:char_end] == block.text`。
- DB 不做跨行文本内容校验；不增加触发器。
- Block 的 char offset 是 Document-global，不是 Block-local。
- 不要求 Table/Figure/Code 语义识别；Parser 只能提供真实证据。

### 5.6 `rag_dossier_datasets` — M06

| 字段 | SQL 类型 | Null | Default | 说明 |
|---|---|---:|---|---|
| `dossier_id` | `String(64)` | no | — | FK -> `rag_dossiers.id` |
| `dataset_id` | `String(64)` | no | — | FK -> `rag_datasets.id` |
| `added_at` | `DateTime(tz)` | no | `utcnow` | |

约束：

- PK `(dossier_id, dataset_id)`。
- `dossier_id` FK `ON DELETE CASCADE`。
- `dataset_id` FK `ON DELETE RESTRICT`。
- INDEX `(dataset_id)`。
- 删除 Dossier 只删除关联，不删除 Dataset。
- **CONFIRMED** from existing plan.
- 不将 Dataset 作为 Dossier 子对象。

### 5.7 `execution_artifacts` — M05 — **DEFERRED TO B4**

| 字段 | SQL 类型 | Null | Default | 说明 |
|---|---|---:|---|---|
| `id` | `String(64)` | no | `new_id("eart")` | PK |
| `run_id` | `String(64)` | no | — | FK -> `execution_runs.id` |
| `kind` | `String(64)` | no | — | parse_report / chunk_stats / metrics 等 |
| `filename` | `String(512)` | no | — | 逻辑文件名 |
| `storage_key` | `String(1024)` | no | — | 文件存储 key |
| `media_type` | `String(128)` | no | — | |
| `sha256` | `String(64)` | no | — | 文件 hash |
| `size_bytes` | `BigInteger` | no | — | |
| `schema_version` | `String(32)` | no | — | artifact schema 版本 |
| `metadata` | `JSONB` | no | `{}` | |
| `created_at` | `DateTime(tz)` | no | `utcnow` | |

约束/索引：

- PK `id`。
- FK `run_id -> execution_runs.id ON DELETE RESTRICT`。
- UNIQUE `storage_key`。
- UNIQUE `(run_id, kind, filename)`。
- CHECK `size_bytes >= 0`。
- INDEX `(run_id)`。
- 无 status；存在即 Artifact Persisted，后续由 Verification 独立判断 Verified。
- **B1 不创建此表、不建 M05 Artifact Service、不实现文件写入。**
- 完整 DDL 保留为 B4 设计基线。

### 5.8 `execution_verifications` — M05 — **DEFERRED TO B4**

| 字段 | SQL 类型 | Null | Default | 说明 |
|---|---|---:|---|---|
| `id` | `String(64)` | no | `new_id("ever")` | PK |
| `target_type` | `String(64)` | no | — | artifact / source / document_set 等 opaque |
| `target_id` | `String(64)` | no | — | opaque logical target |
| `checks` | `JSONB` | no | `{}` | 检查结果 |
| `result` | `String(16)` | no | — | passed / failed / partial |
| `artifact_id` | `String(64)` | yes | — | FK -> `execution_artifacts.id` |
| `artifact_sha256` | `String(64)` | yes | — | 快照 |
| `verifier` | `String(128)` | no | — | |
| `notes` | `Text` | no | `""` | |
| `created_at` | `DateTime(tz)` | no | `utcnow` | immutable |

约束/索引：

- PK `id`。
- FK `artifact_id -> execution_artifacts.id ON DELETE RESTRICT`。
- CHECK `result IN ('passed','failed','partial')`。
- INDEX `(target_type, target_id, created_at)`。
- Verification 不可变；新验证追加，不覆盖旧记录。
- `target_type/target_id` 是逻辑 target，不对 M03 建 FK。
- **B1 不创建此表、不创建 Verification 执行流程；B4 创建并实现。**

### 5.9 Document / Block Text Storage and Capacity Metrics

**CONFIRMED 设计取舍：**

- `rag_documents.text` 保存完整 canonical text。
- `rag_document_blocks.text` 保存可独立查询、展示、处理的 Block 文本。
- Block 文本与 Document 文本存在**有意的内容重复**；通过 `document.text[char_start:char_end] == block.text` 验证一致性。
- 不使用 Block 文本替代 canonical text；Block 是结构/定位单元，不是完整文档。

**容量指标口径：**

| 指标 | 口径 / 计算方式 | B1 Schema |
|---|---|---|
| `char_count` | Python Unicode code point 数；`len(document.text)` | 已有 `rag_documents.char_count` |
| `text_size_bytes` | canonical text 的 UTF-8 字节数；`len(text.encode("utf-8"))` 或 PostgreSQL `octet_length(text)` | **不新增列**；按需查询 |
| Block count | `COUNT(*) FROM rag_document_blocks WHERE document_id=...` | 查询计算 |
| Block text bytes | `SUM(octet_length(text))` over blocks | 查询计算 |
| Raw source bytes | 原始文件字节数；`rag_sources.size_bytes` | 已有字段 |
| Serialized JSON bytes | 解析结果/parse report 序列化后的实际字节数；Python JSON encode 后 `len` | 运行/Artifact 指标，不入 B1 表 |
| PostgreSQL Actual Storage | `pg_table_size` / `pg_indexes_size` / `pg_total_relation_size` / `pg_database_size` | **不存列**；真实写入后测量 |

**结论：**

- B1 **不增加** `text_size_bytes` 列；通过 `octet_length(text)` 计算，避免冗余字段。
- 不把 UTF-8 文本字节数称为数据库实际占用。
- 不把 PostgreSQL 表/索引/数据库大小混为一个指标。
- 真实占用必须在真实数据写入后，通过 PostgreSQL 统计测量。
- 未来观测链路：

```text
Source Size
  -> Canonical Text Size
  -> Block Text Size
  -> (M2) Chunk Text Size
  -> (M3) Embedding Size
  -> PostgreSQL Actual Storage
```

Chunk/Embedding 仅定义观测口径；B1 不创建其表、不实现其逻辑。

### 5.10 M05 Artifact / Verification Creation Timing

**Current M05 code check（只读）：**

- `app/modules/execution/models.py` 当前只有 Run/Step/Job/Attempt/Event 五个 ORM 类。
- 没有 `ExecutionArtifact` / `ExecutionVerification` ORM。
- Execution Runtime 当前没有 Artifact/Verification 的调用需求。
- M1-A API 只把 Artifact/Verification 标记为 `not_available` / `not_implemented`。

**依赖判断：**

| 阶段 | 是否需要两张表 |
|---|---|
| B1 Schema/M03 Service | 否；M03 六表无 M05 FK |
| B2 Source Upload/Storage | 否 |
| B3 Parsing Worker | 否；解析结果可只写 Document/Block；Artifact 后续 |
| B4 Verification/Backup | **是**；Artifact/Verification 的写入与校验在此阶段实现 |

**CONFIRMED（Round 2）：**

- B1 创建 **6 张表**：M03 五张 + M06 Join。
- M05 `execution_artifacts` / `execution_verifications` **延期到 B4**，与真实 Artifact/Verification 执行一起建。
- 不因“M1-B 总共 8 表”要求 B1 同批创建。
- B1/B2/B3 不依赖这两张表；无 FK 阻塞。
- 完整表定义保留在 §5.7/§5.8，供 B4 使用。

---

## 6. Migration Dependency Order

### 6.0 B1 Migration Atomicity（CONFIRMED）

B1 只有**一份** Alembic Migration：

- T1 先完成 M03 五个 ORM Model。
- T2 再完成 M06 `rag_dossier_datasets` ORM Model。
- 六个 ORM Model 全部完成后，才创建 B1 的唯一 Migration。
- 该 Migration 一次性创建全部六张表。
- `down_revision = acfc2ed0fc2e`。
- 不允许先创建“五表”Migration，再通过额外 Revision 补第六张表。
- B1 downgrade 必须一次删除六表并回到 `acfc2ed0fc2e`。

### 6.1 B1 推荐顺序（6 张表）

1. `rag_datasets`
2. `rag_dossier_datasets`（依赖现有 `rag_dossiers` + `rag_datasets`）
3. `rag_sources`（依赖 `rag_datasets`）
4. `rag_document_sets`（依赖 `rag_datasets`；自引用 `supersedes`）
5. `rag_documents`（依赖 `rag_sources` + `rag_document_sets` + `rag_datasets`）
6. `rag_document_blocks`（依赖 `rag_documents`）

### 6.2 B4 未来顺序（2 张表，不在 B1）

7. `execution_artifacts`（依赖 M1-A `execution_runs`）
8. `execution_verifications`（依赖 `execution_artifacts`）

### 6.3 理由

- `rag_documents` 使用 `(source_id,dataset_id)` 和 `(document_set_id,dataset_id)` 组合 FK，必须先有 Source/DocumentSet 的唯一键。
- `rag_document_blocks` 依赖 Document。
- `rag_dossier_datasets` 只依赖 Dataset 与既有 Dossier。
- M05 Artifact/Verification 与 M03 六表无 FK；B1/B2/B3 不依赖，故延后到 B4。
- M03 与 M05 之间无 FK，只有 `parse_run_id` 等逻辑 ID。
- `rag_document_sets.supersedes_document_set_id` 自引用必须在同表创建时或之后建立；如 Alembic 自引用约束创建有限制，则先建表、后 `op.create_foreign_key`。

### 6.4 新 revision

- 当前 head：`acfc2ed0fc2e`。
- B1 新 revision 的 `down_revision` 应为 `acfc2ed0fc2e`。
- B1 只创建 6 张表；B4 的 Artifact/Verification 使用后续 revision。

---

## 7. M03 Directory Structure

最小目录，不引入额外框架：

```text
services/api/app/modules/rag/
├── __init__.py
├── models.py                 # 5 张 M03 表 ORM
├── schemas.py                # Domain DTO / Pydantic types
├── errors.py                 # M03 errors
├── parser_contracts.py       # Parser Protocol + ParsedDocument IR
├── services/
│   ├── __init__.py
│   ├── datasets.py           # Dataset create/get/list
│   ├── document_sets.py      # DocumentSet create/get
│   ├── documents.py          # Document create/get
│   └── blocks.py             # Block bulk create/list/count
└── read_models.py            # 可选：跨表 read DTO
```

### 7.1 B1 不创建

- `adapters/pymupdf.py`
- `adapters/txt.py`
- Parser Registry
- Fallback framework
- Worker handler
- Upload/storage service
- SourceService（B2 才有真实生命周期）
- FE

### 7.2 设计原则

- `models.py` 只负责 ORM。
- `parser_contracts.py` 不 import PyMuPDF/PyPDF。
- Service 接收 SQLAlchemy `Session`，不自行创建全局 Session。
- 不在 M03 import M05。
- 不强制 repository 层；Service + SQLAlchemy 足够。
- 若 SQL 查询变复杂，再按需加 `repositories.py`，B1 不预建。

---

## 8. Parser Protocol / ParsedDocument IR

### 8.1 Parser Protocol

```python
class Parser(Protocol):
    parser_id: str
    parser_version: str
    supported_media_types: frozenset[str]

    def parse(self, source: SourceInput) -> ParsedDocument:
        ...
```

### 8.2 Input

```text
SourceInput:
  path: Path
  source_sha256: str
  media_type: str
  original_filename: str
  parser_config: Mapping[str, Any]
```

约束：

- 输入是本地文件路径和元数据；Adapter 不访问 M05/M06。
- 不定义上传、存储生命周期（B2）。
- 不定义 Worker/Execution。
- 不实现具体 Parser。

### 8.3 Output IR

```text
ParsedDocument:
  metadata: DocumentMetadata
  canonical_text: str
  pages: list[ParsedPage]
  blocks: list[ParsedBlock]
  warnings: list[ParseWarning]

DocumentMetadata:
  title: str | None
  author: str | None
  creator: str | None
  producer: str | None
  page_count: int
  source_sha256: str
  parser_id: str
  parser_version: str
  text_layer_present: bool
  canonical_text_sha256: str

ParsedPage:
  page_no: int                 # 物理页号，从 1 开始
  printed_page_label: str | None
  char_start: int
  char_end: int

ParsedBlock:
  ordinal: int
  block_type: Literal[
    "text", "heading", "code", "table", "figure", "list", "unknown"
  ]
  text: str
  page_no: int | None
  char_start: int              # Document-global, half-open
  char_end: int
  heading_path: list[str]
  bbox: tuple[float, float, float, float] | None
  metadata: Mapping[str, Any]
```

### 8.4 IR 约束

- 所有 offset 是 **Document-global Python Unicode code point**。
- 半开区间 `[start,end)`。
- `canonical_text[char_start:char_end] == block.text`。
- `page_no` 是物理 PDF 页码；印刷页码单独在 `printed_page_label`。
- native text block 不等于业务 Paragraph；`block_type` 是 Adapter/后处理结果，不是 PyMuPDF 原始类型。
- Table/Figure/Code 只在真实证据下提供；无法识别用 `unknown`。
- 不包含 OCR、多栏识别、复杂表格 cells。
- 不把 PyMuPDF 类型放入 IR。

### 8.5 Field Semantics and Non-guarantees

| 字段 | 语义 | 不可假设 |
|---|---|---|
| `heading_path` | Parser 实际提供的章节路径；没有可靠 heading 时为空 list | 不保证 PDF 有标题层级；不合成层级 |
| `bbox` | 可选页面内坐标（PDF point） | 不保证 text block 有 bbox；不用于语义判断 |
| `block_type` | 有证据时的粗粒度类型；否则 `unknown` | 不保证 Table/Figure/Code 语义识别 |
| `page_no` | PDF 物理页号，从 1 开始 | 不等于印刷页码；TXT 可为 null |
| `printed_page_label` | 可选印刷页码/罗马页码 | 不保证存在或连续 |
| `char_start/char_end` | Document-global offset，半开区间 | 不是 Block-local；不是 UTF-8 byte offset |
| `metadata` | Adapter 可解释的原始证据 | 不包含 PyMuPDF 对象；不是业务最终结构 |

补充：

- `ParsedBlock` 不包含最终 `block_id`；持久化时由 M03 分配 `rblk_*`。
- `ordinal` 是 Parser 输出顺序，不等同于最终业务阅读顺序的保证。
- `ParsedPage.char_start/char_end` 是 canonical text 中该页覆盖范围；允许页间存在分隔符。
- 没有可靠结构时使用空 `heading_path`、`bbox=null`、`block_type="unknown"`；不伪造。
- IR 不增加未来 Parser 能力字段；M2 只消费 M1-B 已持久化的真实 Block 证据。

M2 影响：

- M2 可使用 `block_type/page_no/char_start/char_end/heading_path` 作为 Chunk 约束与来源证据；
- M2 必须把 `unknown` 显示为未识别，不得推断 Table/Figure/Code；
- M2 的 Source Span 依赖 M1-B 持久化 Block 的 Document-global 字符范围。

### 8.6 Errors / Warnings

```text
ParserError:
  code: PARSER_UNSUPPORTED | PDF_ENCRYPTED | PDF_NO_TEXT_LAYER |
        PDF_CORRUPT | PDF_PAGE_LIMIT_EXCEEDED | PARSER_TIMEOUT |
        TEXT_ENCODING_ERROR | TEXT_EMPTY
  message: str
  recoverable: bool
  page_no: int | None
```

Warnings：

- `PAGE_WITHOUT_TEXT`
- `TABLE_NOT_IDENTIFIED`
- `FIGURE_REFERENCE_ONLY`
- `HEADER_FOOTER_SUSPECTED`
- `NON_CONTIGUOUS_TEXT`
- `ENCODING_FALLBACK`

B1 只定义契约；不执行 Parser。

---

## 9. M03 Service Contracts

所有 Service 使用真实 DB Session，不 import M05 Execution。

### 9.1 B1 可实现的 Service

#### DatasetService

```text
create_dataset(session, name, description="") -> DatasetDTO
get_dataset(session, dataset_id) -> DatasetDTO | None
list_datasets(session, limit, offset) -> DatasetList
```

- `limit/offset` 为最小分页；不引入复杂分页框架。
- 列表稳定排序：`created_at DESC, id DESC`（implementation detail；B1 实现需固定并测试）。
- 状态默认 `draft`。
- 不做 Dossier 关联；关联由 M06。
- 不删除 Dataset（B1 无删除 API）。

#### DocumentSetService

```text
create_document_set(
  session, dataset_id, parser_id, parser_version,
  parser_config, source_set_hash, parse_run_id=None
) -> DocumentSetDTO
get_document_set(session, document_set_id) -> DocumentSetDTO
mark_document_set_status(session, id, status, counts)
```

- B1 可创建 `building` set。
- 完整解析/ready 由 B3。
- `parse_run_id` 只存逻辑引用。
- `mark_document_set_status` 只能更新 `status` 和统计计数；不得修改 Parser 配置、source_set_hash、supersedes 等身份字段。
- `ready` / `partial` 后禁止再写入或修改该 DocumentSet 的 Document/Block 解析内容；重新解析创建新 DocumentSet。

#### DocumentService

```text
create_document(session, document_set_id, source_id, ordinal, text, ...) -> DocumentDTO
get_document(session, document_id) -> DocumentDTO
```

- 验证 DocumentSet/Dataset/Source 组合一致性。
- DB 强制同一 DocumentSet 内一个 Source 最多一个 Document。
- B1 可用契约 fixture 测试；真实 Parser 输出在 B3。

#### DocumentBlockService

```text
bulk_create_blocks(session, document_id, blocks) -> list[BlockDTO]
list_blocks(session, document_id, offset, limit) -> BlockList
count_blocks(session, document_id) -> int
```

- `list_blocks` 必须按 `ordinal ASC` 稳定排序；`limit/offset` 为最小分页。
- B1 可用 IR fixture 测试；真实解析在 B3。
- 写入时验证：
  - `char_start >= 0`；
  - `char_end >= char_start`；
  - `char_end <= document.char_count`；
  - `document.text[char_start:char_end] == block.text`。
- 不要求 Block offsets 连续或相邻；允许 Parser 输出顺序中存在空隙。
- 失败时不部分提交（事务边界由 caller 控制）。

#### Source

B1 **不实现 SourceService**。

- B1 只建 `rag_sources` ORM/Schema。
- Source 生命周期创建、storage_key、upload_status、SHA256、size、media_type 属于 B2。
- parse_status、page_count、parser_id/version、解析错误属于 B3。
- B1 不创建 Source 行，不写文件，不伪造 Source 生命周期。

### 9.2 B2/B3 才能实现

- 文件上传、流式存储、SHA256 读回、Source 创建（B2）
- Source `upload_status` 完整状态机（B2）
- Parser Adapter 具体实现（B3）
- Parse run / Worker（B3）
- DocumentSet 从真实 Parser 输出变为 ready（B3）
- Artifact 文件写入（B4）
- Verification 执行（B4）
- Backup/Restore（B4）

### 9.3 禁止

- M03 Service 调用 M05 Execution。
- M03 Service 创建 `execution_runs/jobs`。
- M05 依赖 M03 ORM。
- M06 直接写 M03 表。

---

## 10. Testing Strategy

> 当前 `conftest.py` 使用 session 级 autouse fixture，会 DROP/CREATE `public` schema 并执行 Alembic upgrade。禁止把完整测试套件当作只读检查运行。

### 10.1 Migration

1. 空测试库 `alembic upgrade head`。
2. `alembic downgrade` 到 B1 前一 revision。
3. 再次 `alembic upgrade head`。
4. `alembic check`。
5. 确认 M1-A 表未被修改。
6. 确认 B1 只有一个新 revision，且一次创建六张表；不存在五表 + 一表的拆分 revision。

证据：

- Alembic 输出；
- `alembic_version`；
- 表/索引/约束查询。

### 10.2 ORM / DB Schema

- ORM metadata 与 DB 一致。
- B1 6 张表存在（M03 五张 + M06 Join）。
- ID / timestamp 默认符合现有风格。
- 所有 CHECK/FK/UNIQUE/INDEX 存在。
- M1-A 六表列/约束不变。

### 10.3 约束与删除行为

- Dataset 被 Source/DocumentSet/Dossier 关联时 RESTRICT。
- Dossier 删除只 CASCADE Join，不删除 Dataset。
- Source 被 Document 引用时 RESTRICT。
- 同一 Dataset 重复 SHA256 Source 被拒绝；不同 Dataset 相同 SHA256 允许。
- 全局重复 `storage_key` 被拒绝。
- DocumentSet 被 Document 引用时 RESTRICT。
- 同一 DocumentSet 内同一 Source 的第二个 Document 被拒绝。
- Document 被 Block 引用时 RESTRICT。
- 非法状态/负值/offset 越界被拒绝。

### 10.4 Service

- Dataset create/get/list。
- DocumentSet create/get/status。
- Document create/get + 组合一致性。
- 同一 DocumentSet 内一个 Source 最多一个 Document。
- Block bulk create/list/count。
- 同一 Source 在不同 DocumentSet 可重复解析（DB 允许）。
- 完整事务回滚：失败不留半写。
- DocumentSet 身份/parser config/source set 创建后不可变。
- `ready` / `partial` 后拒绝修改该 DocumentSet 的 Document/Block 内容。
- 重新解析创建新 DocumentSet，旧 set 保留。

### 10.5 Offset 契约

- 对真实/合成 IR fixture：
  - `char_start >= 0`、`char_end >= char_start`、`char_end <= document.char_count`；
  - `document.text[char_start:char_end] == block.text`；
  - page_no 独立于 printed label；
  - block ordinal 顺序稳定；
  - 查询按 `ordinal ASC` 返回；
  - offsets 不要求连续或相邻。
- 不伪装为真实 Parser 输出；测试 fixture 必须明确标记。

### 10.6 Parser Contract

- Protocol signature / IR validation。
- `ParserError` codes。
- 无 PyMuPDF import。
- 不含 registry/fallback。

### 10.7 Module Boundary

扩展现有 boundary tests：

- M03 不 import M05 ORM。
- M03 不 import M06。
- M05 不 import M03。
- M06 只通过 M03/M05 public service/read model。
- M03 表无 M05 FK。
- M05 表无 M03 FK。

### 10.8 Commands / Side Effects

建议：

```bash
cd services/api
.venv/bin/pytest -q tests/test_rag_m1b_schema.py
.venv/bin/pytest -q tests/test_rag_m03_services.py
.venv/bin/pytest -q tests/test_parser_contracts.py
.venv/bin/pytest -q tests/test_module_boundaries.py
```

副作用：

- `conftest.py` 会重建 `workbench_test` public schema；
- 需要 PostgreSQL；
- 不连接 `workbench` 生产库；
- 不执行 M1-B 文件/Worker 流程。

---

## 11. Acceptance Criteria

### B1-A Schema

- B1 6 张表创建成功（M03 五张 + M06 Join）。
- 当前 M1-A 六表不变。
- 所有列、类型、nullable、default 与设计一致。
- PK/FK/UNIQUE/CHECK/INDEX 存在。
- `rag_sources`：`UNIQUE(dataset_id,sha256)`、`UNIQUE(storage_key)`。
- `rag_documents`：`UNIQUE(document_set_id,source_id)`。
- `rag_document_blocks`：`char_start>=0`、`char_end>=char_start`、block_type CHECK。
- FK 删除行为符合设计。
- 无 M03→M05 或 M05→M03 FK。

### B1-B Migration

- upgrade 成功。
- downgrade 成功。
- re-upgrade 成功。
- `alembic check` 无差异。
- B1 只有一份 Migration，一次创建六张表。
- 不存在五表 + 额外 Revision 补第六表的拆分迁移。
- 迁移只新增 B1 表/索引/约束，不改 M1-A。

### B1-C Service

- Dataset create/get.
- DocumentSet create/get/status.
- Document create/get；同一 DocumentSet 内一个 Source 最多一个 Document。
- Block bulk create/list/count；按 ordinal 稳定排序。
- Combination FK/unique 校验。
- Service 校验 `char_end <= document.char_count` 与文本内容一致。
- DocumentSet 身份、Parser 配置、Source 集合创建后不可变。
- `ready` / `partial` 后解析内容不可修改；重新解析生成新 DocumentSet。
- 事务回滚。
- Offset 内容一致性。

### B1-D Parser Contract

- Protocol/IR 类型可导入。
- `ParsedDocument` 字段完整。
- Page physical/printed 分离。
- Block offset 规则文档化。
- 无 PyMuPDF import。
- 无 Parser Registry/Fallback。

### B1-E Boundaries

- 模块边界测试通过。
- 无 M03/M05 反向依赖。
- M06 Join 不删除 Dataset。

### B1 Not Acceptance

- 上传、Parser、Worker、Artifact/Verification 执行、Backup/Restore、FE 不属于 B1。
- M05 Artifact/Verification 两张表延期到 B4，不属于 B1 Schema。
- SourceService/文件生命周期属于 B2/B3，不属于 B1。
- 不把“表能创建”当作“文件入库完成”。

---

## 12. Open Decisions

| ID | 问题 | 当前建议 | 状态 |
|---|---|---|---|
| O-B1-1 | Source upload/parse 状态枚举 | 采用本文枚举 | CONFIRMED（Round 2） |
| O-B1-2 | `rag_sources.storage_key` 是否全局唯一 | 全局 UNIQUE | CONFIRMED（Round 2） |
| O-B1-3 | 一个 Source 在同一 DocumentSet 是否允许多个 Document | 最多一个 | CONFIRMED（Round 2） |
| O-B1-4 | `rag_datasets.name` 是否唯一 | 暂不唯一 | CONFIRMED（Round 2） |
| O-B1-5 | `source_set_hash` 是否唯一 | 不唯一，允许相同输入重复建 Set | CONFIRMED（Round 2） |
| O-B1-6 | Block `block_type` 是否 CHECK | 保留 CHECK + 七类枚举 | CONFIRMED（Round 2） |
| O-B1-7 | DocumentSet 自引用 FK 删除行为 | ON DELETE RESTRICT | CONFIRMED（Round 2） |
| O-B1-8 | Artifact `kind` 枚举是否固定 | B4 再定；B1 不建表 | OPEN（B4 scope） |
| O-B1-9 | Verification `target_type` 允许值 | B4 再定；B1 不建表 | OPEN（B4 scope） |
| O-B1-10 | B1 是否实现 SourceService | 不实现；B2 创建/更新 | CONFIRMED（Round 2） |
| O-B1-11 | Parser IR 的 `block_id` 生成时机 | IR 不生成；M03 持久化时生成 | CONFIRMED（Round 2） |
| O-B1-12 | PyMuPDF 正式依赖与许可证 | B3 正式 Adapter 前解决；不阻塞 B1 | CONFIRMED（Round 2） |
| O-B1-13 | M03 service 分页 | B1 最小 get/list 分页，不做复杂框架 | CONFIRMED（Round 2） |
| O-B1-14 | 是否增加 `text_size_bytes` 列 | 不增加；用 `octet_length(text)` | CONFIRMED（Round 2） |
| O-B1-15 | M05 Artifact/Verification 是否在 B1 创建 | 延期到 B4 | CONFIRMED（Round 2） |

---

## 13. Implementation Task Breakdown

### T1 — M03 ORM Models

- 添加 `app/modules/rag/models.py` 五个 ORM。
- 在 `models_registry.py` 注册 M03 模型。
- 落实 Source/Document/Block 已确认 UNIQUE/CHECK。
- **不创建 Migration。**
- 不写 Service/API。

### T2 — M06 Dossier-Dataset ORM Model

- 在 M06 添加 `RagDossierDataset` 模型。
- 确认六个 ORM Model 均已注册。
- **不创建 Migration。**
- 不实现 Dataset API/FE。

### T3 — Single B1 Alembic Migration

- 在 T1 + T2 六个 ORM Model 全部完成后创建唯一 B1 revision。
- `down_revision = acfc2ed0fc2e`。
- 一次创建六张表及全部索引/约束。
- 禁止五表 Migration + 额外 Revision。
- 验证 upgrade / downgrade / re-upgrade。

### T4 — M03 Parser Contracts

- `parser_contracts.py`：Protocol、IR、errors、warnings。
- 无 PyMuPDF import。
- 无 Adapter 实现。

### T5 — M03 Services

- Dataset Service。
- DocumentSet/Document/Block Service。
- 最小 get/list 分页；Block 按 ordinal 稳定排序。
- 不实现 SourceService（B2）。
- 事务、char_count 上限与 offset 内容校验。
- DocumentSet 生命周期字段更新与终态内容不可变规则。

### T6 — Tests

- `test_rag_m1b_schema.py`
- `test_rag_m03_services.py`
- `test_parser_contracts.py`
- 扩展 `test_module_boundaries.py`
- Migration up/down/up；确认只有一份 B1 migration。
- DocumentSet 不可变性测试。

### T7 — B1 Acceptance

- 运行 B1 测试。
- 记录 Migration 和 DB 证据。
- 不开始 B2/B3/B4/B5。
- 不进入 M2。

### Deferred — B4

- 在 B4 创建 `execution_artifacts` / `execution_verifications`。
- 与真实 Artifact/Verification 执行一起迁移和测试。

---

## 14. B1 Freeze / Completion

**B1 已实施并冻结：2026-11-27。**

已完成：

1. B1 六表 ORM / 唯一 Migration `8e66bec94618`。
2. M03 Dataset / DocumentSet / Document / DocumentBlock Services。
3. Source 仅建 Schema；无 SourceService。
4. Parser Protocol / ParsedDocument IR。
5. DocumentSet 生命周期与内容冻结规则。
6. Block Offset / 批量事务安全。
7. Schema / Migration / Module Boundary / Parser Contract 测试。

未完成且不在 B1 范围：

- M05 `execution_artifacts` / `execution_verifications`（B4）
- B2 Upload / Storage
- B3 Parser / Worker
- B5 Dataset Workspace FE
- M2 Chunking

**B1 正式验收记录：**[rag-lab-m1-b-b1-acceptance.md](rag-lab-m1-b-b1-acceptance.md)。

B1 可以冻结；B0.2 Output Data Audit 已完成（READY WITH CONSTRAINTS）。M1-B 整体尚未完成；B2 为 READY 但尚未开始、尚未获施工授权。下一步先完成 Git Milestone Commit，之后等待 Owner 授权 B2；不提前进入 B2 或 M2。
