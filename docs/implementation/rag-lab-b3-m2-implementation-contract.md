# B3 → M2 Implementation Contract

**Status：PENDING ARCHITECTURE REVIEW**  
**Date：2026-11-30**  
**Related：B3 Parser Design, M2 Chunking Design v1.2.0, ADR-0001**

> 本文件只定义 B3 与 M2 的数据/阶段/验收契约，不包含功能实现或 Migration。

---

## 1. 端到端对象链

```text
Dataset
  └── Source
        └── DocumentSet
              ├── Document
              │     ├── DocumentPage (PDF only)
              │     └── DocumentBlock
              └── ChunkSet (M2)
                    └── Chunk (M2)
```

稳定 ID：

```text
dataset_id       rdst_...
source_id        rsrc_...
document_set_id  rdset_...
document_id      rdoc_...
page_id          rdpg_...
block_id         rblk_...
chunk_set_id     rchset_...  （建议）
chunk_id         rchk_...    （建议）
run_id           rrun_...
```

---

## 2. B3 → M2 数据交接

### 2.1 Source

M2 只读：

```text
source.id
source.dataset_id
source.original_filename
source.media_type
source.sha256
source.page_count
source.parse_status
source.parser_id
source.parser_version
```

M2 不修改 Source。

### 2.2 DocumentSet

M2 接受：

```text
ready
partial（仅当存在可验证 Document/Block/Text）
```

M2 不接受：

- `building`；
- `failed`；
- `partial` 但没有可用/不可验证文本；
- 没有 Document/Block 的空 Set；
- 只有 Mock/empty 结果。

Partial 门禁：

- 至少一个 Document 的 `len(text) == char_count`；
- 至少一个 Block 满足 `document.text[start:end] == block.text`；
- PDF Block 的 Page 关系可验证；
- 失败/不可验证内容不得进入 Chunk.text/Source Span；
- ChunkSet `status=partial`，保存 warnings 与 excluded_items；
- 不得把 Partial 标成 ready/succeeded。

Data Readiness 规则：

- Execution Run/Job succeeded 不代表 DocumentSet ready。
- DocumentSet 状态由 B3 Data Readiness 评估器计算。
- ChunkSet 必须引用确定的 `document_set_id`，不得只引用 Dataset。
- 一个 Parsing Run 创建一个 DocumentSet；Source Job Retry 不创建新 Set。
- 新 Parsing Run 创建新 DocumentSet，不覆盖旧 Set。

### 2.3 Document

M2 读取：

```text
document.id
document.document_set_id
document.dataset_id
document.source_id
document.ordinal
document.title
document.text
document.char_count
document.page_count
document.metadata
```

不变量：

```text
len(document.text) == document.char_count
```

### 2.4 DocumentPage

仅 PDF 有 Page；TXT 无 Page 行。

M2 读取：

```text
page.id
page.document_id
page.page_no
page.printed_page_label
page.width_pt
page.height_pt
page.rotation
page.char_start
page.char_end
page.parse_status
page.warnings
page.metadata
```

约束：

- Page 覆盖 `1..page_count`。
- Page char range 在 Document canonical text 内。
- 空白/无文本/失败页仍有 Page 行。
- TXT 不得有任何 Page 行。

Page canonical 坐标规则：

```text
document.text =
  page_1_text + "\n" + page_2_text + "\n" + ... + page_N_text
```

- 所有 offset：Python Unicode code point，半开区间。
- 每个物理页之间恰好一个 `"\n"`；最后一页后不追加。
- Page `char_start/char_end` 只覆盖页文本，不包含分隔符。
- 分隔符属于 Document；不归 Page/Block/Source Span。
- 空白/无文本/失败页 `page.char_start == page.char_end`；不生成伪 Block。
- PDF Block 必须完全落在一个 Page 范围内。
- `document.text[page.char_start:page.char_end]` 必须等于该页文本（若保留 page text 证据）。
- 不允许不可解释的 offset、跨页 Block 或分隔符伪来源。

### 2.5 DocumentBlock

M2 读取：

```text
block.id
block.document_id
block.ordinal
block.block_type
block.text
block.page_no
block.char_start
block.char_end
block.heading_path
block.bbox
block.metadata
```

不变量：

```text
document.text[block.char_start:block.char_end] == block.text
```

- PDF Block：`page_no` 指向真实 Page。
- TXT Block：`page_no` 为 null。
- Block 不跨 Page。
- Ordinal 稳定排序。

### 2.6 数据门禁

M2 正式 Run 前必须验证：

1. DocumentSet 状态为 ready/partial。
2. Document 与 Block 数量真实存在。
3. 每个 Chunk 的来源 Block 可以在同一 DocumentSet 中找到。
4. PDF Chunk 的 Block → Page 关系可读。
5. Source Span 内容可逐字符验证。
6. 不存在用空 Document/Block 冒充 parsed data。
7. Partial DocumentSet 必须存在可验证文本/Block；否则禁止正式 Chunking。
8. ChunkSet 必须保留 partial warnings 与 excluded source/document/page/block。

不满足时：

```text
明确失败
不得使用 Mock Chunking
不得生成 ready ChunkSet
```

### 2.7 Source Job / DocumentSet 幂等契约

唯一性：

```text
execution_jobs: UNIQUE(run_id, job_key)
job_key = "parse_source:" + source_id

rag_document_sets: UNIQUE(parse_run_id)
  WHERE parse_run_id IS NOT NULL

rag_documents: UNIQUE(document_set_id, source_id)

rag_document_pages: UNIQUE(document_id, page_no)

rag_document_blocks: UNIQUE(document_id, ordinal)
```

事务：

- Parser 计算在事务外。
- Document + Page + Block 在同一事务内写入。
- 任一写入失败整体 rollback。
- 内容 commit 后再 finish Job。
- Worker 崩溃/Lease Recovery/Job Retry 后，已提交结果按唯一约束识别为 reuse；不重复插入。
- 不执行 delete-then-insert，不覆盖旧 Set。
- 新 Parsing Run 创建新 DocumentSet；旧 Set 不可变。
- Source Job Retry 不创建新 DocumentSet。

### 2.8 M05 Runtime Enhancement — Prerequisite

**当前未实现；B3 实施前置条件。**

新增 M05：

```text
create_run_with_step_jobs(
  run_metadata,
  step_metadata,
  Sequence[JobSpec],
  ...
)
```

`JobSpec`：

```text
job_key
kind
payload
max_attempts
```

要求：

- Run + Step + N Jobs 同一事务。
- 任一 Job 失败整体 rollback。
- 完整 Job key 集合唯一且完整。
- creation_fingerprint 覆盖 Run/Step/全部 JobSpec。
- 相同 idempotency_key + 相同 creation_fingerprint 才复用。
- payload/kind/max_attempts/key 集合不同 → 明确冲突。
- 空 Job 集合 → 显式拒绝。
- Worker 只能 commit 后 claim。
- 保留现有 `create_run_with_step_job`。
- B3 不得通过多次独立 `create_job` 创建完整集合。
- 现有 DB 唯一索引 `(scope_type, scope_id, idempotency_key) WHERE idempotency_key IS NOT NULL` 提供并发保障。
- 冲突失败方 rollback 后重新读取 Run，校验 creation_fingerprint + 完整 Job key 集合；不一致冲突。
- 不允许只检查/返回第一个 Job。
- `execution_runs.idempotency_payload_hash` 实际为 `String(64)` nullable，可安全存 SHA-256 creation_fingerprint；不新增 Schema。

Canonical JSON 类型：

- 支持 null/Bool/String/int/finite number/array/object；
- 拒绝 bytes/datetime/Decimal/Path/UUID/set/ORM/自定义对象；
- 拒绝 NaN/Infinity；
- 对象 key 排序、数组顺序保留；
- Unicode 不做隐式 normalization；
- 禁止 `repr` / 不稳定默认序列化。

### 2.9 M05 / M03 Shared Unit of Work

```text
M06 ParsingFacade
  -> shared Session
      -> M05 create_run_with_step_jobs(commit=False)
      -> M03 DocumentSetService.create(parse_run_id=run.id, commit=False)
  -> one COMMIT
  -> Worker
```

要求：

- M05/M03 transaction-aware interface；共享事务中不自行 commit。
- Run/Step/Jobs/DocumentSet 同事务成功或全部 rollback。
- `DocumentSet.parse_run_id = Run.id`。
- Worker 在 commit 前不可 claim。
- 禁止先创建 Job 集合、后异步补 DocumentSet 的最终一致性方案。
- 若硬限制无法共享 Session，必须另立设计并提供恢复/幂等/孤立资源处理；当前无此限制。

### 2.10 Parse Fingerprint

```python
parse_fingerprint = SHA256(canonical_json({
    "source_sha256": source.sha256,
    "parser_id": parser_id,
    "parser_version": parser_version,
    "parser_config_hash": parser_config_hash,
    "canonicalization_version": canonicalization_version,
}))

parser_config_hash = SHA256(canonical_json(parser_config))
```

Canonical JSON：key 排序、紧凑分隔符、UTF-8、禁止 `repr`、不含时间戳/Worker ID/随机量/路径/临时目录。类型规则同 §2.8；拒绝非 JSON-native 类型、NaN/Infinity。

存储：

```text
rag_documents.metadata.parse_fingerprint
rag_documents.metadata.canonicalization_version
rag_documents.metadata.parser_config_hash
```

Retry：

- DocumentSet building；
- 同 `(document_set_id, source_id)` Document 存在；
- fingerprint 完全匹配 → reused=true，不重写 Document/Page/Block；
- 不匹配 → 明确冲突，不删除、不覆盖、不重写；
- 缺失 fingerprint → fail closed；
- 新 Parsing Run → 新 DocumentSet，不复用旧 Set。

### 2.11 Lease-Fenced Result Persistence / Source Integrity

Parser 在 DB 事务外执行。

结果持久化事务：

```text
M05 lock_current_job_lease / verify token+attempt+fencing
  -> M03 verify DocumentSet building
  -> fingerprint check
  -> Document/Page/Block writes
  -> M05 re-verify lease/fencing
  -> COMMIT
  -> M05 finish_job
```

要求：

- 失去 Lease 的旧 Worker 不得写入。
- 不依赖 finish_job 失败补救。
- DocumentSet 在同一事务内仍为 building。
- M05 提供 transaction-aware lease guard；M03 不管理 Lease。
- M06 负责调用顺序和 Session 边界。
- Source 实际字节必须与 `Source.sha256` 一致。
- 使用不可变 Verified Snapshot；hash 与 Parser 实际读取同一字节。
- Source 校验失败不进入 Parser。
- Retry fingerprint 匹配时，还须验证 Document/Page/Block 完整；不完整 fail closed。

---

## 3. M2 → B3 只读边界

M2 不修改：

- `rag_sources`
- `rag_document_sets`
- `rag_documents`
- `rag_document_pages`
- `rag_document_blocks`

M2 只新增：

- `rag_chunk_sets`
- `rag_chunks`

B3 不读取/不依赖 Chunk 表。

---

## 4. Source Span 与 Page 契约

```text
Chunk
  -> source_spans[]
       -> block_id
       -> page_no (PDF)
       -> document_id
       -> DocumentBlock
       -> DocumentPage (if PDF)
```

要求：

- Provider 提供的位置只是候选。
- M03 重新验证 `document.text` 与 `chunk.text` 的双坐标一致性。
- Page 事实来自 Block/Page，不来自 Provider 自行声明。
- TXT Span 的 `page_no = null`。
- 不允许 Chunk 直接跨 Document。
- 不允许 Chunk 的 Page 范围跨 Document。

---

## 5. 分阶段实施顺序

| Phase | 内容 | Gate |
|---|---|---|
| B3-P0 | M05 Runtime Enhancement | `create_run_with_step_jobs` + creation_fingerprint + Shared UoW tests |
| B3-A | Schema & Persistence Foundation | Page table/FK/unique constraints + transaction/idempotency tests |
| B3-B | Preflight / Quality Gate | Real TXT/PDF preflight |
| B3-C | TXT Parser | Real TXT tests |
| B3-D | PDF Parser + Page persistence | Real PDF tests + PyMuPDF License Gate |
| B3-E | M05 Parsing Worker | Dataset Run + per-Source Job + concurrency 1 + retry/recovery |
| B3-F | API / Inspection UI | i18n/build/browser |
| B3-G | B3 Acceptance | Parsed docs/pages/blocks real + readiness gates |
| M2-0 | Provider/Tokenizer/Canonical contract | Unit tests, no DB |
| M2-1 | Chunk tables + services | Migration/schema tests |
| M2-2 | Native Fixed + LangChain Fixed/Recursive | Adapter/span tests |
| M2-3 | Preview API | No writes |
| M2-4 | Formal Run + Worker | Persistence/idempotency/cancel |
| M2-5 | Chunk Explorer/Detail | DB read-only, UI |
| M2-6 | Compare/Storage/Provider comparison | Acceptance matrix |
| M3+ | Embedding/Index/Retrieval | Separate approval |

---

## 6. 依赖 Gate

| 依赖 | 阶段 | Gate |
|---|---|---|
| `pymupdf` | B3 PDF | AGPL/商业许可 |
| `langchain-text-splitters` | M2 LangChain | Owner approval + locked version |
| `langchain-core` | M2 transitive | lock actual version |
| `tiktoken` | M2 token | Owner approval + locked version |
| `llama-index` | 不引入 | contract only |

建议版本：

```text
langchain-text-splitters==1.2.0
langchain-core>=1.4.7,<2  (lock resolved version)
tiktoken==0.14.0
pymupdf==1.28.2 candidate (license pending)
```

不得：

- 安装完整 `langchain`；
- 安装 LlamaIndex；
- 用字符数冒充 token；
- 用 Mock 替代 Parser/Chunking 核心链路。

---

## 7. 联合验收矩阵

### M05 Runtime Enhancement

- N Jobs 原子创建成功。
- 第 N 个 Job 失败 → Run/Step/Jobs 全部 rollback。
- creation_fingerprint 相同重复请求 → 同一完整集合。
- 同幂等键但 Job payload 不同 → 冲突。
- 同 Job key 但 kind/max_attempts 不同 → 冲突。
- 并发相同请求 → 单套完整集合。
- 空 Job 集合 → 显式业务错误。
- M05/M03 同事务 Commit/Rollback。
- DocumentSet 创建失败 → Run/Step/Jobs 不残留。
- Run/Job 创建失败 → DocumentSet 不残留。
- Worker 仅在 commit 后 claim。
- 同幂等键但 Job payload/kind/max_attempts 不同 → 冲突。
- 同 Job key 集合但定义不同 → 冲突。
- 空 Job 集合 → 显式业务错误。
- M05/M03 同事务 Commit/Rollback。
- DocumentSet 创建失败 → Run/Step/Jobs 不残留。
- Run/Job 创建失败 → DocumentSet 不残留。
- creation/parse fingerprint canonical JSON 类型校验。
- Source SHA256 不一致 → 拒绝解析。
- Lease Token / Attempt / Fencing 失效 → 不写入。
- Worker 失 Lease 后不能提交结果。
- Retry fingerprint 匹配但 Page/Block 不完整 → fail closed。

### B3

- PDF 每个物理页都有 Page 行。
- 空白页、无文本页、失败页有状态与 warning。
- Page char range 与 Document canonical text 一致。
- PDF Block 都有 Page；TXT Block 无 Page。
- DocumentSet ready/partial 与 Source 状态一致。
- Dataset-level Run、单 Step、每 Source 独立 Job。
- 单 Source 失败不影响其他 Source；每 Source 可独立重试。
- 初期 Worker 并发 1 仍正确聚合 Run/Set 状态。
- Parser Run 可取消/重试/恢复。
- 初期只启动一个 RAG Worker 实例，全局并发为 1（部署约束）。
- 多 Worker 进程可并发 claim；本阶段不新增全局并发控制系统。
- Parsing UI 可检查 Page/Block/警告。

### M2

- Native Fixed + LangChain Fixed/Recursive 可运行。
- Character/Token 均真实计量。
- Provider/version/tokenizer 写入 ChunkSet。
- Source Span 由 Workbench 验证。
- exact / non_contiguous / unavailable 正确。
- PDF Page 追溯成立；TXT 无 Page。
- Preview 不写正式数据。
- 正式 Run 不可用空 parsed data 冒充。
- Chunk Explorer/Detail 直读 DB。
- 不同 Provider/配置产生独立历史 ChunkSet。
- Partial DocumentSet 有可验证内容时可 Chunk；ChunkSet 保留 warnings/excluded。
- CharacterLengthCounter 与 TokenizerAdapter 明确区分；Token 不退化字符近似。
- Fingerprint matching/mismatch/missing 三种 Retry 行为符合契约。

### 联合

- 一个真实 PDF 完成 Source → DocumentSet → Page → Block → ChunkSet → Chunk → 详情追溯。
- 一个真实 TXT 完成 Source → DocumentSet → Block → ChunkSet → Chunk，且无 Page。
- 刷新/重启后数据仍可读。
- 中英文 UI 正常。
- 无 Mock 核心结果。
- 不修改 Schema/Migration 之外的任何隐式结构。

---

## 8. 需 Owner 再决策

1. PyMuPDF AGPL/商业许可与候选版本。
2. Preflight 阈值（页数、文本质量、超时）。
3. Tokenizer encoding 默认值（`cl100k_base` / `o200k_base`）。
4. `langchain-text-splitters` / `langchain-core` / `tiktoken` 的精确版本批准。
5. Parser API 的具体路由/分页参数。
6. Page `width_pt/height_pt` 精度。
