# PAW-B3-MILESTONE-ARCHIVE-20261202 — B3 A1–C Milestone Archive

## 1. Executive Summary

- **当前 `main` HEAD：** `e75e7af704814d937cc59501248d292bb61baf23`，与 `origin/main` 同步。
- **已完成并已提交：** B3-A1 Shared UoW、B3-A2 Page / Block Schema、B3-A3 Verified Source Snapshot、B3-A4 Canonical Parser IR、B3-B TXT Preflight / Quality Gate、B3-C TXT Parser、B3-B/C Contract Hardening。
- **测试事实：** A1/A2 的 PostgreSQL 集成测试记录为 **92 passed**；A3/A4 纯单元回归为 **65 passed**；B3-B/C 纯单元测试为 **37 passed**；A3/A4 + B3-B/C 全量纯单元回归为 **102 passed**。
- **尚未完成：** B3-D PDF Parser（PyMuPDF License Gate）、B3-E ParsingFacade / Worker / Persistence / Data Readiness、B3-F Read API / Inspection UI、B3-G Acceptance、M2 Chunking、Embedding / Retrieval。
- **关键边界：** TXT Parser 能生成 `CanonicalDocument`，但正式 Parsing Runtime / Persistence 尚未打通；当前没有完整的 RAG Ingestion → Chunking → Embedding → Retrieval Pipeline。

## 2. B3-A1/A2：Shared UoW + Page / Block Schema

### 2.1 实现

- **B3-A1：** M03 `DocumentSetService` / `DocumentService` / `DocumentBlockService` / `PageService` 支持 `commit=False`、SAVEPOINT 与 caller-owned transaction；M05 提供 Shared UoW 接口。
- **B3-A2：** 新增 `rag_document_pages`；`rag_document_blocks` 增加 `(document_id, page_no)` 组合 FK；`rag_document_sets.parse_run_id` 增加部分唯一索引。
- 关键代码：`services/api/app/modules/rag/models.py`、`services/api/app/modules/rag/services/*.py`、Migration `b3a2d7c41e09_rag_lab_b3_a2_document_pages.py`。

### 2.2 Schema / Migration

- Migration revision：`b3a2d7c41e09`。
- **只在 `workbench_test` 验收执行**；开发库 `workbench` 未迁移。
- Migration 仅创建 Schema，不做 Backfill / destructive transform。

### 2.3 验收 / Commit

- **Commit：** `db3e0fc1883b750d83ee042294ef36faa30644c9` — `feat(rag): finalize B3-A1 shared UoW and A2 page-block foundation`。
- **测试：** 92 passed（PostgreSQL 集成测试，`workbench_test`）。
- 证据：
  - `reports/PAW-B3-A1-A2-IMPLEMENTATION-REPORT-20261202.md`
  - `reports/PAW-B3-A1-A2-OVERLAP-VALIDATION-FIX-20261202.md`
  - `reports/PAW-B3-A1-A2-RUNTIME-VERIFICATION-20261202.md`
  - `reports/PAW-HANDOVER-20261202-01-b3-a1-a2-finalization.md`

## 3. B3-A3/A4：Verified Snapshot + Canonical Parser IR

### 3.1 B3-A3

- `VerifiedSourceSnapshot`：不可变内存 bytes；`verified_snapshot_from_source()` 单次读取、同字节 SHA256/Size。
- `SourceService.open_verified_snapshot()`：消费 A3 snapshot；实际读取通过 `read_bytes_bounded()` 执行 `max_bytes + 1` 有界读取。
- 消除 verify-then-reread TOCTOU；BOM/offset 等不在 A3 范围。
- 关键文件：`services/api/app/modules/rag/snapshot.py`、`storage.py`、`services/sources.py`。

### 3.2 B3-A4

- `CanonicalDocument` / `CanonicalPage` / `CanonicalBlock`：A0 v1.0.1 嵌套 `pages[].blocks[]`。
- `DocumentMetadata`：A0 §5.1 字段、JCS fingerprint、parse fingerprint 重算校验。
- `SourceInput.from_snapshot()`：A3 → A4 输入接口，不 import A3。
- `parser_warnings.py`：稳定 Warning Code Registry。
- `ParsedBlock`：A1/A2 persistence projection 兼容层；旧扁平 `ParsedDocument` / `ParsedPage` 已移除。
- 关键文件：`parser_contracts.py`、`parser_warnings.py`。

### 3.3 验收 / Commit

- **Commit：** `d283a548c0463926013f4d685f23de9407ce88d9` — `feat(rag): finalize B3 A3 snapshot and A4 parser contracts`。
- **测试：** A3 **18 passed**、A4 **45 passed**、A3→A4 集成 **2 passed**，合计 **65 passed**（`pytest --noconftest`）。
- 证据：
  - `reports/PAW-A3-A4-IMPLEMENTATION-20261202.md`
  - `reports/PAW-A3-HARDENING-BOUNDED-SNAPSHOT-20261202.md`
  - `reports/PAW-B3-A1-A4-GIT-FINALIZATION-20261202.md`

## 4. B3-B/C：TXT Preflight + TXT Parser

### 4.1 Preflight

- `PreflightResult`：`allowed`、error code、warnings、text、encoding、effective config、Source 元信息。
- 严格 UTF-8；非法字节 → `TEXT_ENCODING_ERROR`；NUL / 类型 / 后缀 / hash / 可选大小上限 → `PARSER_UNSUPPORTED`；空/仅空白 → `TEXT_EMPTY`。
- BOM strip、CRLF/lone CR → LF；`CANONICALIZATION_APPLIED`（info）。
- Preflight 不读取文件；文件存在性/可读性/实际读取上限由 A3 负责。
- 关键文件：`services/api/app/modules/rag/preflight.py`。

### 4.2 TXT Parser

- `TxtParser.parse()` / `TxtParser.parse_preflight()`。
- 输出 A0 `CanonicalDocument`：单个逻辑 `document` Page；空行分段 `text` Block；ordinal 1..N；code point 半开区间。
- `canonical_text_sha256`、`parser_config_hash`、`parse_fingerprint` 由 A4 helpers 计算。
- TXT 不生成物理 Page；`to_persisted_blocks()` 的 `page_no=None`。
- canonicalization version：`txt-utf8-bomstrip-lf-v1`；block strategy：`blank-line-paragraphs-v1`。
- 关键文件：`services/api/app/modules/rag/parsers/txt.py`。

### 4.3 验收 / Commit

- 初版 B3-B/C：**29 passed**（Preflight 13 + TXT Parser 14 + integration 2）。
- 证据：
  - `reports/PAW-B3-B-C-PREFLIGHT-TXT-PARSER-20261202.md`

## 5. B3-B/C Contract Hardening

- **PreflightResult ↔ SourceInput 绑定：** 比较 `source_id`、`source_sha256`、`size_bytes`、`media_type`、`original_filename`、`effective_parser_config`；任一不匹配拒绝，不生成 `CanonicalDocument`。
- **Effective parser config 白名单：**
  - `encoding`：`utf-8` / `utf8`（归一化）
  - `normalize_newlines`：`"lf"` / `true`（归一化）
  - `bom_policy`：`"strip"`
  - `block_strategy`：`"blank-line-paragraphs-v1"`
  - 未知 key / 拼写错误 / 非法值拒绝；effective config 仅含白名单 4 项。
- **错误码：** 继续使用 A4 `PARSER_ERROR_CODES`；未扩展 A0/A4。hash mismatch、绑定不匹配、非法 config 使用 `PARSER_UNSUPPORTED`；UTF-8 使用 `TEXT_ENCODING_ERROR`；空/空白使用 `TEXT_EMPTY`。
- **测试：** B3-B/C **37 passed**（Preflight 18 + TXT Parser 17 + integration 2）。
- 证据：
  - `reports/PAW-B3-B-C-CONTRACT-HARDENING-20261202.md`

## 6. Test Evidence

| 阶段 | 测试类型 | 结果 |
|---|---|---:|
| B3-A1/A2 | PostgreSQL 集成测试（`workbench_test`） | **92 passed** |
| B3-A3/A4 | 纯单元测试（A3 18 + A4 45 + A3→A4 integration 2） | **65 passed** |
| B3-B/C 初版 | 纯单元测试（Preflight 13 + TXT Parser 14 + integration 2） | **29 passed** |
| B3-B/C Hardening | 纯单元测试（Preflight 18 + TXT Parser 17 + integration 2） | **37 passed** |
| **A3/A4 + B3-B/C 全量纯单元回归** | `pytest --noconftest`（当前 HEAD） | **102 passed** |

当前全量纯单元命令：

```bash
cd services/api
./.venv/bin/pytest --noconftest -q \
  tests/test_rag_source_snapshot.py \
  tests/test_parser_contracts.py \
  tests/test_a3_a4_integration.py \
  tests/test_rag_b3b_preflight.py \
  tests/test_rag_b3c_txt_parser.py \
  tests/test_rag_b3bc_integration.py
```

结果：`102 passed`（0 failed / 0 skipped / 0 errors）。

> A1/A2 的 92 passed 是 PostgreSQL 集成测试记录，不计入上述 102 个纯单元测试；两者不可混写。

## 7. Git History

| Commit | Message | 状态 |
|---|---|---|
| `db3e0fc1883b750d83ee042294ef36faa30644c9` | `feat(rag): finalize B3-A1 shared UoW and A2 page-block foundation` | 已提交并推送 |
| `d283a548c0463926013f4d685f23de9407ce88d9` | `feat(rag): finalize B3 A3 snapshot and A4 parser contracts` | 已提交并推送 |
| `e75e7af704814d937cc59501248d292bb61baf23` | `feat(rag): harden B3 preflight and TXT parser contracts` | 已提交并推送；首次 Push 遇到临时 TLS 错误，重试成功 |

当前 `main` HEAD 与 `origin/main` 均为 `e75e7af704814d937cc59501248d292bb61baf23`。

## 8. Database / Migration 状态与安全边界

- **`workbench_test`：** Migration `b3a2d7c41e09` 已执行并通过；A1/A2 集成测试在该库运行。
- **`workbench`：** 未迁移；未应用 `b3a2d7c41e09`。
- **A3/A4 / B3-B/C：** 无 Schema / Migration 变更；纯单元测试不连接数据库。
- 严禁把测试 fixture 的 `DROP SCHEMA` / Alembic upgrade 指向 `workbench`。
- 当前 B3-B/C 未产生任何数据库写入；TXT Parser 只生成内存 `CanonicalDocument`。

## 9. 未完成事项与阻塞

- **B3-D PDF Parser：** 未实现；PyMuPDF AGPL / 商业许可未决，License Gate 未通过。
- **B3-E Parsing Runtime：** ParsingFacade、M05 Parsing Worker、Document/Block 事务持久化、DocumentSet Data Readiness、Source parse_status 聚合均未实现。
- **B3-F Read API / Inspection UI：** 未实现。
- **B3-G Acceptance：** 未执行；缺少真实 Parsed DocumentSet 的端到端验收。
- **M2 Chunking Core：** 未开始。
- **Markdown Parser：** 未实现；Markdown 产品能力仍未进入 B3。
- **完整 Pipeline：** RAG Ingestion → Chunking → Embedding → Retrieval 尚未形成。

## 10. B3-E / M2 下一阶段依赖与交接

### 10.1 已具备的接口

- `SourceService.open_verified_snapshot()`：A3 不可变 Source bytes。
- `SourceInput.from_snapshot()`：A4 Parser 输入。
- `run_txt_preflight(source)`：B3-B `PreflightResult`（allowed / error / warnings / text / effective config）。
- `TxtParser.parse_preflight(source, preflight)`：B3-C `CanonicalDocument`，不重复解码/读取。
- `CanonicalDocument.to_persisted_blocks()`：TXT `page_no=None` 的 `ParsedBlock`。
- M05 Runtime：Run/Step/Job/Attempt/Event、Lease、Retry、Cancel、Recovery 已实现；A1 Shared UoW 已交付。

### 10.2 B3-E 仍需实现

1. M06 `ParsingFacade`：M05 `create_run_with_step_jobs` + M03 DocumentSet 的 Shared UoW。
2. M05 Parsing Worker handler：Dataset-level Run、单 Step、per-Source Job。
3. 结果持久化：Lease Guard + Document/Block（TXT 无 Page）事务写入；`ParsedBlock` 投影。
4. DocumentSet Data Readiness evaluator：ready / partial / failed；Execution succeeded ≠ ready。
5. Source `parse_status` 与 DocumentSet 计数/状态聚合。
6. B3-F Read API / Inspection UI；B3-G Acceptance；W1 Backup/Restore 覆盖 RAG storage。
7. PDF Parser 在 PyMuPDF License Gate 通过后实施；Markdown Parser 需独立 Contract/Adapter。

### 10.3 M2 依赖

- M2 输入必须是 **已持久化的 Canonical Document / Block** 与确定的 `document_set_id`。
- TXT Chunk 的 Source Span `page_no=None`；不得伪造物理 Page。
- M2 正式 Run 必须等待 B3-E 数据就绪与真实 Parsed DocumentSet；不得用空数据或 Mock。
- M2 仍需处理 Chunk 持久化幂等 / Lease-Fenced 写入 / ChunkSet 生命周期（见 `reports/PAW-B3-NEXT-STAGE-ARCHITECTURE-REVIEW-20261202.md`）。

## 11. 文档与归档边界

- 本归档只同步 README、Feature History 与里程碑状态；未修改 A0/A4 Contract、正式 `docs/`、代码、测试、ORM/Schema/Migration。
- 后续正式架构变更仍以 `docs/` 与 Owner/ADR 决策为准；本归档是工程交接资料，不是新的设计契约。

## 12. 相关报告索引

- `reports/PAW-B3-A1-A2-IMPLEMENTATION-REPORT-20261202.md`
- `reports/PAW-B3-A1-A2-RUNTIME-VERIFICATION-20261202.md`
- `reports/PAW-B3-A1-A2-OVERLAP-VALIDATION-FIX-20261202.md`
- `reports/PAW-HANDOVER-20261202-01-b3-a1-a2-finalization.md`
- `reports/PAW-A3-A4-IMPLEMENTATION-20261202.md`
- `reports/PAW-A3-HARDENING-BOUNDED-SNAPSHOT-20261202.md`
- `reports/PAW-B3-A1-A4-GIT-FINALIZATION-20261202.md`
- `reports/PAW-B3-B-C-PREFLIGHT-TXT-PARSER-20261202.md`
- `reports/PAW-B3-B-C-CONTRACT-HARDENING-20261202.md`
- `reports/PAW-B3-B-C-GIT-FINALIZATION-20261202.md`
- `reports/PAW-B3-NEXT-STAGE-ARCHITECTURE-REVIEW-20261202.md`
