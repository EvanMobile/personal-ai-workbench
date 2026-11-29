# RAG Lab M1-B / B1 Final Acceptance Record

**状态：FROZEN / COMPLETED**
**冻结日期：2026-11-27（+08:00）**
**验收对象：RAG Lab M1-B B1 — Schema / Migration / M03 Domain Service Foundation**
**Git baseline：`main` @ `5cdbb07`**
**B1 migration：`8e66bec94618`**
**实现状态：工作区实现已完成；尚未 Commit / Push（按 Owner 指令保留工作区状态）。**

> B1 Frozen 表示本阶段设计、Schema、Migration、Parser Contract 与 M03 基础 Service 已通过验收并可冻结。
> 这不表示整个 M1-B 已完成。B2–B5 仍未开始；M2 仍等待 M1-B 全部完成。

---

## 1. 验收结论

# PASS

B1 范围内没有遗留阻塞项。

验收范围：

- B1 六张表：完成。
- 唯一 B1 Migration：完成。
- Parser Protocol / ParsedDocument IR：完成。
- Dataset / DocumentSet / Document / DocumentBlock Service：完成。
- SourceService：按 B1 决策未实现。
- M05 Artifact / Verification：按 B1 决策延期 B4。
- 事务安全、状态转换、Offset 校验、模块边界：通过。
- 后端全量测试：**200 passed**。

---

## 2. 冻结的六张表

| # | 表 | 模块 | 作用 |
|---|---|---|---|
| 1 | `rag_datasets` | M03 | Dataset 独立聚合 |
| 2 | `rag_sources` | M03 | 原始 Source 元数据；B1 只建 Schema |
| 3 | `rag_document_sets` | M03 | 一次解析的身份、配置与生命周期 |
| 4 | `rag_documents` | M03 | Document canonical text |
| 5 | `rag_document_blocks` | M03 | 可查询的结构化 Block |
| 6 | `rag_dossier_datasets` | M06 | Dossier↔Dataset 关联 |

关键约束：

```text
rag_sources:
  UNIQUE(dataset_id, sha256)
  UNIQUE(storage_key)
  UNIQUE(id, dataset_id)

rag_documents:
  UNIQUE(document_set_id, source_id)
  UNIQUE(id, dataset_id)
  UNIQUE(id, document_set_id)
  Composite FK to rag_sources(id, dataset_id)
  Composite FK to rag_document_sets(id, dataset_id)

rag_document_blocks:
  UNIQUE(document_id, ordinal)
  CHECK(char_start >= 0)
  CHECK(char_end >= char_start)
  CHECK(block_type IN seven types)

rag_dossier_datasets:
  PK(dossier_id, dataset_id)
  dossier_id -> rag_dossiers.id ON DELETE CASCADE
  dataset_id -> rag_datasets.id ON DELETE RESTRICT
```

M05 两张表未在 B1 创建：

```text
execution_artifacts
execution_verifications
```

归属 B4，完整设计保留在 B1 实施计划与 M1-B 计划中。

---

## 3. Migration

| 项目 | 值 |
|---|---|
| Revision | `8e66bec94618` |
| File | `services/api/migrations/versions/8e66bec94618_rag_lab_m1b_b1_foundation.py` |
| down_revision | `acfc2ed0fc2e` |
| B1 Revision 数 | 1 |
| 表创建方式 | 一次创建六张表 |
| Upgrade | 通过 |
| Downgrade | 通过 |
| Re-upgrade | 通过 |
| alembic check | No new upgrade operations detected |
| 当前 head | `8e66bec94618` |

B1 Migration 不修改 M1-A 六表及其 Migration。

---

## 4. M03 Service 与事务边界

### 4.1 已实现 Service

- `DatasetService`: create / get / list
- `DocumentSetService`: create / get / mark_status
- `DocumentService`: create / get
- `DocumentBlockService`: bulk_create / list / count

`SourceService` 未实现，符合 B1 范围。

### 4.2 事务所有权

四类写 Service 均采用：

- Service 拥有 commit / rollback 边界；
- 调用方必须提供干净 Session；
- Session 中存在无关 pending 变更时，Service 抛出 `RagTransactionConflict`，不提交其他变更；
- Block Bulk Create 整批 commit，失败整批 rollback，无部分写入。

该约定与现有 M05/M06 Service 自行管理事务的风格一致。

### 4.3 DocumentSet 状态机

| 当前状态 | 允许目标 |
|---|---|
| `building` | `building`, `ready`, `partial`, `failed` |
| `ready` | `ready` |
| `partial` | `partial` |
| `failed` | `failed` |

`ready` / `partial` / `failed` 为终端状态；内容只能写入 `building` 状态的 DocumentSet。

重新解析必须创建新的 DocumentSet，旧 DocumentSet 保留。

### 4.4 Block Offset 校验

Service 层校验：

```text
char_start >= 0
char_end >= char_start
char_end <= document.char_count
document.text[char_start:char_end] == block.text
```

Block 查询按 `ordinal ASC` 稳定排序；不要求 Block offsets 连续或相邻。

---

## 5. Parser Contract

已实现：

- `Parser` Protocol
- `SourceInput`
- `DocumentMetadata`
- `ParsedPage`
- `ParsedBlock`
- `ParsedDocument`
- `ParseWarning`
- `ParserError`

约束：

- IR 不生成持久化 `block_id`；由 M03 持久化时生成。
- Offset 使用 Document-global Python Unicode code point，半开区间。
- `canonical_text[char_start:char_end] == block.text`。
- 物理 page_no 与 printed page label 分离。
- `block_type` 允许 7 类，未知内容必须使用 `unknown`。
- 不引入 PyMuPDF、OCR、多栏识别、复杂 Table Parser、Parser Registry/Fallback。
- IR 可 JSON 序列化；Metadata 不保存第三方 Parser 对象。

---

## 6. 测试与验证

### 测试数据库

```text
workbench_test
```

### 命令与结果

```bash
cd services/api
.venv/bin/pytest -q
```

```text
200 passed in 45.78s
0 failed
0 skipped
```

### 覆盖范围

- B1 六表存在；M05 两表未创建。
- 唯一 B1 Revision。
- PK / FK / Unique / Check / Index。
- Source SHA256 去重范围。
- `storage_key` 全局唯一。
- Document `(document_set_id, source_id)` 唯一。
- Block Offset 与批量原子性。
- DocumentSet 生命周期及内容冻结。
- 重新解析生成新 set。
- Parser Protocol / IR 与 JSON 序列化。
- M03/M05/M06 模块边界。
- Migration Upgrade / Downgrade / Re-upgrade。
- H1 IntegrityError 分类。
- H2 事务所有权与 pending Session 保护。
- H3 状态转换。

### 模块边界

- M03 不依赖 M05。
- M03 不依赖 M06。
- M06 Join 不直接访问 M03/M05 ORM 内部实现。
- M05 未新增 B1 表。
- 未提前实施 B2–B5/M2。

---

## 7. 验收范围边界

B1 不做：

- Source Upload / Storage / SHA256 文件读回（B2）
- 真实 Parser Adapter / Parsing Worker（B3）
- Artifact / Verification（B4）
- Backup / Restore（B4）
- Dataset Workspace FE（B5）
- M2 Chunking / Embedding / pgvector

B1 已完成的是数据基础与 M03 服务基础，不是 M1-B 全阶段完成。

---

## 8. 未解决事项

- B1 范围内：**无**。
- B4 决策（Artifact `kind`、Verification `target_type`）仍为 B4 scope，不阻塞 B1。
- PyMuPDF 许可证需在 B3 正式 Parser Adapter 前解决，不阻塞 B1。
- B2–B5 尚未开始。

---

## 9. B0.2 Output Data Audit — Completed

**状态：READY WITH CONSTRAINTS / COMPLETED（2026-11-27）。**

审计报告：

[docs/implementation/rag-lab-m1-b-b0-data-audit.md](rag-lab-m1-b-b0-data-audit.md)

结论摘要：

- B2：**READY**，尚未开始，等待 Owner 施工授权。
- B3：**READY WITH CONSTRAINTS**，尚未开始；保留 PyMuPDF 许可证、TXT 换行与 Offset、PDF 文本层解析约束。
- B4、B5：**NOT STARTED**。
- M1-B 整体：**NOT COMPLETED**。

已完成：

- B0.2 Spike 输出与两份真实文件完整性核对。
- TXT 编码、CRLF、章节 offset 与 canonicalization 风险审计。
- PDF 页数、物理/印刷页码、block offset、heading/code/table/figure 证据审计。
- Parser IR 与 B1 六表适配性审计。
- B2/B3 输入约束与风险清单。

下一步：

1. 完成本次 Git Milestone Commit；
2. 等待 Owner 授权 B2；
3. B2 未获授权前不得进入 B2 或 M2。

## 10. 冻结声明

**RAG Lab M1-B B1：FROZEN / COMPLETED。**

B1 的设计范围、六表 Schema、唯一 Migration、Parser Contract、M03 Service 与测试证据以此记录为准。

工作区实现仍未提交；本记录不构成 Commit / Push 授权。

B0.2 Output Data Audit 已完成（READY WITH CONSTRAINTS）；下一步为 Git Milestone Commit，之后等待 Owner 授权 B2。

---

## Post-freeze Status Note — 2026-11-30

> 本节为后续状态注记，不修改上方 B1 冻结验收结论、历史测试数量或原始证据。

- B1 已提交于 `427a8ed0dd13b3e10d11a464f62e33e9613d67d1`；本地领先 `origin/main` 一个 Commit，尚未 Push。
- B2 Dataset / Source API、Storage、Facade、FE、Tests 已有未提交实现；尚未 Final Closeout。
- B3 Parser Design v1.2.0 与 M2 Chunking Design v1.2.0 已有后续设计（untracked），均待最终架构复核，尚未实现。
- `workbench` 当前已应用 Migration `8e66bec94618`。
- 当前测试收集为 **213 tests collected**；本节不将其写成 passed。
- 原 B1 冻结记录仍以本文上方的 **200 passed** 为当时证据。
