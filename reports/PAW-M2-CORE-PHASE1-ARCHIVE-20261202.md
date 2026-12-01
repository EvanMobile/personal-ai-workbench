# PAW-M2-CORE-PHASE1-ARCHIVE-20261202 — M2 Core Phase 1 Archive

## 4.1 Milestone Overview

- **阶段目标：** 在已完成的 TXT Parser 输出上实现纯 Chunking Core，不接 Persistence / M05 Worker / B3-E。
- **起始基线：** `b1e5e248d8db285bd20926914c3d8fb34a5c525a`。
- **实现范围：**
  - Native Fixed Chunker（Character 长度单位）。
  - Character Length Counter。
  - CanonicalChunk / SourceSpan 契约。
  - ChunkingRequest Block Range Overlap 校验。
  - Chunking Provider Registry。
  - Tiktoken Offline Cache Integrity Guard。
  - TXT Parser → CanonicalDocument → Native Fixed Chunking 纯内存集成测试。
- **架构边界：** 纯算法/契约层；无 ORM、Session、M05 Runtime、Persistence、网络依赖。

## 4.2 Architecture

### 输入

- A4 `CanonicalDocument`。
- `document_id` / `document_set_id`（由调用者提供）。
- `SourceBlock` projection：
  - `block_id`、`ordinal`、`block_type`、`text`、`page_no`、`char_start`、`char_end`、`heading_path`、`metadata`。
  - 纯阶段可使用确定性本地 key；B3-E 持久化必须注入真实 `rblk_...` ID。
- `ChunkingRequest`：
  - canonical text、blocks、algorithm、`ChunkingConfig`、`LengthCounter`。
- `LengthCounter`：
  - `CharacterLengthCounter`（已实现）。
  - Token 模式边界（阻塞，见 4.5）。

### 输出

- `ChunkingResult`：
  - provider/adapter/strategy/length metadata。
  - `params` / `config_hash`。
  - `chunks` / `warnings` / `stats`。
- `CanonicalChunk`：
  - `document_id` / `document_set_id` / `ordinal` / `text` / `content_hash` / `content_type`。
  - `page_start` / `page_end` / `char_start` / `char_end` / `char_range_mode`。
  - `source_spans` / `length_count` / `char_count` / `byte_size` / `heading_path` / `block_ids`。
- `SourceSpan`：
  - Document-global `char_start/char_end`。
  - Chunk-local `chunk_char_start/chunk_char_end`。
  - `page_no`（TXT 为 null，PDF 来自 Block/Page）。

## 4.3 Native Fixed

- **Provider：** `native`，`fixed` only。
- **窗口：** `step = chunk_size - overlap`。
- 生成 canonical text 上的连续 character 窗口。
- 每个 Chunk 重新计算 Source Span，并逐字符验证：
  `canonical_text[span.char_start:span.char_end] == chunk.text[span.chunk_char_start:span.chunk_char_end]`。
- 输出 ordinal 从 1 连续递增。
- 纯空白窗口跳过；不产生伪造 Span。
- 多 Block / 多 Page：
  - Source Span 可形成 Chunk-local gap；
  - Document separator 不归任何 Block；
  - `page_start/page_end` 来自来源 Span。
- Overlap：
  - 配置值按 character 窗口；
  - `shared_source_ranges()` 对同一 document/block 的 Span 求交；
  - `actual_overlap_length()` 用当前 LengthCounter 计量；
  - 不持久化配置值冒充实际 overlap。

## 4.4 Contract Hardening

- **Exact SourceSpan coordinate invariant：**
  - `span.char_start - chunk.char_start == span.chunk_char_start`
  - `span.char_end - chunk.char_start == span.chunk_char_end`
  - 不满足 → `ChunkingInvariantError`。
- **ChunkingRequest Block Range Overlap：**
  - 非空 Block 按 `char_start` 排序后不得重叠；
  - 零长度 Block 允许；
  - separator gap 允许；
  - 重叠 → `ChunkingRequestError`。
- **SourceBlock 文本：**
  - `canonical_text[start:end] == block.text`；
  - `len(text) == char_end - char_start`；
  - block_id / ordinal 不重复。

## 4.5 Tokenizer Boundary

- **Character：** `CharacterLengthCounter` 已实现，Python Unicode code point。
- **Tiktoken Guard：**
  - `TiktokenEncodingContract`、`TIKTOKEN_ENCODING_CONTRACTS`。
  - 缓存文件必须存在、非空、可读，内容 SHA-256 必须匹配可信 expected hash。
  - 不删除、不修复、不重新下载、不 fallback。
  - Loader 在 `get_encoding()` 之前完成验证。
- **目前阻塞：**
  - 要求 tiktoken 0.14.0；本地仅有 tiktoken 0.12.0 源码，没有 0.14.0 artifact/source。
  - `cl100k_base` / `o200k_base` 的 `expected_sha256` 仍为 `None`，真实 Token 模式 BLOCKED。
  - 未使用 0.12.0 哈希冒充 0.14.0。
- `NativeFixedChunker` 对 token 模式明确 `ChunkingUnsupported`，不允许 Character fallback。
- 未实现真实 Token Window / Token Source Span。

## 4.6 Provider Capability Matrix

| Provider | Strategy | Status |
|---|---|---|
| Native | Fixed | **IMPLEMENTED (Character)** |
| Native | Recursive | NOT IMPLEMENTED |
| LangChain | Fixed | **BLOCKED** |
| LangChain | Recursive | **BLOCKED** |
| LlamaIndex | Fixed | CONTRACT ONLY |

## 4.7 Testing Evidence

```text
M2 contracts: 16 passed
Native Fixed: 14 passed
Integration: 2 passed

Total: 32 passed
```

- 使用 `pytest --noconftest`。
- 无新增 skip。
- `py_compile` 通过。
- `git diff --check` 通过。
- 本轮未重复运行 A3/A4/B3 全量回归。

测试覆盖：

- 短文本 / 长文本；
- 单 Block / 多 Block；
- 空 Block / 空白内容；
- overlap 0 / > 0；
- chunk size 边界；
- Unicode / 中文 / Emoji；
- 多 Page / 跨 Page separator；
- ordinal 连续性；
- Source Span 双坐标一致性；
- Character length；
- token counter 契约（确定性测试 Tokenizer）；
- 缓存缺失 / 空 / 损坏 / 合成有效缓存；
- loader 安全边界（fake tiktoken，无网络）；
- 非法配置；
- Block overlap 拒绝 / 零长度与 gap 允许；
- TXT Parser → CanonicalDocument → Chunking。

## 4.8 Explicit Non-Goals / Remaining Work

- M2 Persistence（ChunkSet / Chunk ORM / Migration）未实现。
- M05 Runtime / Worker 集成未实现。
- 正式 Chunking Run / Preview / Explorer / Compare 未实现。
- LangChain Fixed / Recursive 未实施。
- 真实 Token Window / tiktoken 0.14.0 执行未实施。
- PDF Parser 仍受 License Gate 约束。
- Markdown Parser 未实现。
- B3-E ParsingFacade / Worker / Persistence / Data Readiness 未完成。
- B3-F Read API / B3-G Acceptance 未完成。
- 完整 RAG Ingestion → Chunking → Embedding → Retrieval Pipeline 尚未打通。

## 4.9 Git Finalization

- **Base HEAD：** `b1e5e248d8db285bd20926914c3d8fb34a5c525a`。
- **Commit Message：** `feat(rag): implement M2 core chunking phase 1`。
- **Files Changed：** 12 个授权文件（见下）。
- **Commit SHA：** 由本轮 finalization 提交产生；最终 SHA 在交付报告中记录（本文件不能内嵌自身提交 SHA）。
- **Push / Remote Sync：** 以最终交付报告为准。

授权文件：

```text
services/api/app/modules/rag/chunking/errors.py
services/api/app/modules/rag/chunking/lengths.py
services/api/app/modules/rag/chunking/contracts.py
services/api/app/modules/rag/chunking/__init__.py
services/api/app/modules/rag/chunking/native.py
services/api/app/modules/rag/chunking/registry.py

services/api/tests/test_m2_chunking_contracts.py
services/api/tests/test_m2_native_fixed.py
services/api/tests/test_m2_chunking_integration.py

README.md
reports/FEATURE_HISTORY.md
reports/PAW-M2-CORE-PHASE1-ARCHIVE-20261202.md
```

## 4.10 Safety Boundary

- 未连接 `workbench` / `workbench_test`。
- 未执行 Migration / SQL / DDL / DML / 数据库测试。
- 未安装依赖。
- 除 Git push 外未访问网络。
- 未修改 `.claude/settings.json`、`.serena/`、`docs/decisions/` 或既有正式设计文档。
