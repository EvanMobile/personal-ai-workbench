# ADR-0001: Chunking Providers, Length Units, and PDF Page Model

**Status：ACCEPTED（Owner decisions, 2026-11-30）；PARTIALLY IMPLEMENTED（M2 Native Fixed + Character core，commit `4d64ba9`；LangChain / tiktoken / PDF Page persistence 仍 pending）**  
**Supersedes：none**  
**Related：B3 Parser Design, M2 Chunking Design v1.2.0**

---

## 1. Context

RAG Lab 已完成：

- M1-A Execution Runtime / Dossier；
- M1-B B1 Schema、Parser Contract、M03 Document/Block services；
- M1-B B2 Dataset / Source upload；
- B3 Parser 与 M2 Chunking 尚未实现。

M2 v1.0.1 冻结设计只覆盖 Native 切分策略、Token 目标和两张 Chunk 表；实际审核发现：

- 没有 Provider 维度；
- 没有 Character/Token 双长度单位；
- 没有 PDF Page 持久化；
- 设计引用的 `RagStageView` 不存在；
- B3 Parser 尚未落地，Chunking 不能端到端开始。

Owner 已确认以下边界，需要形成正式 ADR。

---

## 2. Decisions

### D1. Chunking Provider

- **Native Provider**：Fixed-size。
- **LangChain Provider**：Fixed-size、Recursive Character。
- **LlamaIndex**：只保留 Adapter 扩展契约，不引入依赖，不实现 Provider。
- 所有 Provider 共用统一 Chunking Adapter Interface。
- 所有 Provider 输出转换为 Workbench Canonical Chunk Model。
- Embedding / Vector Indexing / Retrieval 不因 Provider 分叉。

### D2. Length Unit / Length Counter / Tokenizer Adapter

第一阶段支持：

```text
character
token
```

概念区分：

- **Chunking Provider**：Fixed / Recursive 切分策略。
- **CharacterLengthCounter**：只计算 Python Unicode code point 长度，不是 Tokenizer。
- **TokenizerAdapter**：提供真实 token encoding/decoding。
- **TiktokenLengthCounter**：通过 TokenizerAdapter 计算真实 token 数。

规则：

- Character：Python Unicode code point 计数。
- Token：真实 tokenizer 计数，不得用字符数近似。
- CharacterLengthCounter 不创建 tokenizer 依赖，也不得命名为 `UnicodeCodePointTokenizer`。
- TokenizerAdapter 独立，不绑定未来 Embedding Provider。
- 记录 `length_counter_id`、`length_counter_version`、`length_counter_config`。
- Token 模式额外记录 `tokenizer_id`、`tokenizer_version`、`tokenizer_config`。
- Native 与 LangChain 共用同一 LengthCounter 契约。
- ChunkSet 保存完整实际执行配置。

### D3. PDF Page Persistence

- 新增 `rag_document_pages`。
- Page 表示原始 PDF 物理页面。
- 每个物理页有独立记录，包括空白页、无文本页、解析失败页。
- 保存：
  - physical page_no
  - printed page label（可空）
  - page size
  - rotation
  - char range
  - parse status
  - warnings
  - metadata
- DocumentBlock 通过既有 `page_no` 关联 Page。
- 不新增 `page_id`，避免双事实来源。
- TXT 不虚构 Page。
- Chunk 通过 Source Span → Block → Page 追溯。
- 不混淆 Personal Knowledge `pages`。

### D4. Runtime / Module Ownership

- 复用 M05 Execution Runtime。
- M03 拥有 Chunking Service、Provider Adapter、Canonical Model、ChunkSet/Chunk 持久化。
- M06 拥有业务组合与 Run 编排。
- M01 只负责 API。
- 不建立第二套 Execution/Queue。
- Preview 不写正式 ChunkSet；正式 Run 每次写独立、不可变 ChunkSet。
- Source Span 必须由 Workbench 验证，不信任 Provider 的位置声明。
- 不提前施工 Embedding / Retrieval。
- 不把 Parser、Chunking、Embedding 生命周期揉成一个服务。
- Chunking 入口在 Dataset Detail；不依赖 Dossier–Dataset UI/API。

### D5. Parser Job Granularity / Persistence / Atomic Creation

- Dataset-level Parsing Run。
- 一个 Parsing Step。
- 每个 Source 独立 Job。
- 单 Source 失败不影响其他 Source 的独立处理和重试。
- Run/Step 聚合多 Source Execution 状态。
- 每个 Source 在同一个 DocumentSet 内只有一个解析结果。
- Document + Page + Block 在同一事务内写入。
- 同一 Job Retry / Lease Recovery 必须幂等，不重复插入。
- 内容 commit 后、Job finish 前崩溃，retry 复用已提交结果。
- 新解析结果不得隐式覆盖旧结果。

**M05 Runtime Enhancement（尚未实现，B3 前置条件）：**

- 新增 `create_run_with_step_jobs`。
- Run + Step + N Jobs 同一事务。
- `JobSpec`：job_key/kind/payload/max_attempts。
- 完整 Job key 集合唯一；任一失败整体 rollback。
- `creation_fingerprint` 覆盖 Run 参数、Step 参数、完整 JobSpec 集合。
- 同 idempotency_key + 同 creation_fingerprint 才复用。
- 同 Job key 但 payload/kind/max_attempts 不同 → 冲突。
- 集合不完整/额外 Job/空集合 → 明确失败。
- 保留现有单 Job `create_run_with_step_job`。
- B3 不得调用多次独立 `create_job` 创建完整集合。
- 空 Job 集合由 M05 显式拒绝；B3 无可处理 Source 返回业务错误，不创建伪 Run。
- `creation_fingerprint` 使用 canonical JSON；仅接受 JSON-native 类型，拒绝 `repr`/不稳定对象序列化。
- 现有 `execution_runs.idempotency_payload_hash` 为 String(64) nullable，可存 SHA-256 creation_fingerprint；不新增列。
- 数据库唯一索引 `(scope_type, scope_id, idempotency_key)` 处理并发；失败方 rollback 后重读并校验完整 Job key 集合。

### D6. DocumentSet Lifecycle / Shared Unit of Work

- 一个 Parsing Run 对应一个 Dataset。
- 一个正式 Parsing Run 创建一个新 DocumentSet。
- 一个 DocumentSet 聚合该 Run 下所有 Source Job 结果。
- Source Job Retry 不创建新 DocumentSet。
- 新 Parsing Run 不覆盖旧 DocumentSet。
- DocumentSet 是 terminal 后不可变的历史解析结果集合。
- ChunkSet 必须引用确定的 DocumentSet，不得只引用 Dataset。
- 最小 Schema 调整：`parse_run_id` 唯一索引；Page 表与 Block→Page 约束。

Transaction boundary：

```text
M06 ParsingFacade
  -> shared Session
      M05 create_run_with_step_jobs(commit=False)
      M03 DocumentSetService.create(parse_run_id=run.id, commit=False)
  -> one COMMIT
  -> Worker
```

- M05/M03 提供 transaction-aware 接口。
- 共享事务中不得自行 commit。
- Run/Step/Jobs/DocumentSet 同事务成功或全部 rollback。
- Worker commit 前不可 claim。
- 不采用先 Jobs 后异步补 Set 的最终一致性方案。

### D7. Partial DocumentSet Gate and Page Coordinates

- `ready` DocumentSet 正常 Chunking。
- `partial` DocumentSet 仅在存在可验证文本/Block 时允许 Chunking。
- `failed`、`building`、无可用文本禁止正式 Chunking。
- ChunkSet 必须保留 partial warnings 与被排除的 Source/Document/Page/Block。
- PDF Page canonical 拼接使用 `PAGE_SEPARATOR = "\n"`，每个物理页之间恰好一个分隔符。
- Page range 不含 separator；separator 属于 Document，不归 Page/Block/Source Span。
- 空白/无文本/失败页为零长度 Page range。
- 全部 offset 为 Python Unicode code point、半开区间；Page/Block/Document 必须可互相验证。

### D8. Execution / Parsing / Data Readiness Separation

- Execution Outcome = M05 Job/Run 是否执行完成。
- Parsing Outcome = Parser 是否完成、是否报告错误/警告。
- Data Readiness = DocumentSet 是否具有可供下游使用的真实数据。
- Execution succeeded 不代表 Data Readiness ready。
- 所有 Job succeeded 不得自动把 DocumentSet 标为 ready。
- DocumentSet ready/partial/failed 由数据就绪评估器计算。
- 无有效文本/Block、所有页面无文本层、仅空白页时 Data Readiness 为 failed。
- 部分 Source 失败但存在可验证文本时为 partial。

### D9. Parse Fingerprint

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

- Canonical JSON：排序、紧凑、UTF-8、禁止 `repr`、无运行时信息；类型规则同 D5，拒绝非 JSON-native/NaN/Infinity。
- 存储于 `rag_documents.metadata`。
- 至少包含 `parse_fingerprint`、`canonicalization_version`、`parser_config_hash`。
- Retry 仅当 DocumentSet building + 同 `(document_set_id,source_id)` + fingerprint 完全匹配。
- 不匹配 → 明确冲突，不覆盖。
- 缺失 fingerprint → fail closed。
- 新 Parsing Run → 新 DocumentSet，不复用旧结果。

### D10. Worker Concurrency

- 单 Worker 进程内部并发为 1。
- 多 Worker 进程仍可并发 claim。
- B3 初期全局并发 1 采用部署约束：只启动一个 RAG Worker 实例。
- 该约束写入部署说明、运行配置和验收。
- 本阶段不新增全局并发控制系统。

### D11. Lease-Fenced Result Persistence / Source Integrity

- Parser 在数据库事务外执行。
- 进入结果持久化事务后，M05 必须验证 Job Lease Token、Attempt、fencing token 仍有效。
- 失去 Lease 的旧 Worker 不得写 Document/Page/Block。
- 同一事务内验证 DocumentSet 仍为 building。
- 然后执行 fingerprint 检查和内容写入。
- 写入前后验证 Lease；失败整体 rollback，不依赖 finish_job 补救。
- M05 提供 transaction-aware lease guard；M03 只验证 DocumentSet/写入解析结果；M06 协调顺序与 Session。
- Parser 实际读取字节必须与 `Source.sha256` 一致；使用不可变 Verified Snapshot。
- hash 校验与 Parser 读取必须使用同一字节；禁止先验证再另读的 TOCTOU。
- Retry fingerprint 匹配时，还必须验证 Document/Page/Block 完整性；缺失/异常 fail closed。

---

## 3. Consequences

### Positive

- 可以通过相同 canonical chunk model 比较 Native/LangChain 结果。
- Character 与 Token 实验可复现。
- PDF 页级空白/失败可被真实记录，不再靠 `page_no` 猜测。
- Chunk→Block→Page 追溯成立。
- 复用既有 M05 Runtime，避免重复队列与状态机。
- LlamaIndex 仅保留扩展点，不增加依赖。

### Negative / Costs

- B3 必须新增 Page Migration，并为 Block 增加组合 FK。
- `rag_chunk_sets` 相对 M2 v1.0.1 需要 Provider、Length Counter、warnings/excluded 字段。
- LangChain/tiktoken 引入新的依赖和版本锁定。
- PyMuPDF 许可证未决，B3 PDF 实现被阻塞。
- LangChain 输出不能直接信任 offset，需要 Workbench span localization 与校验。
- Dataset-level Run 下每 Source 独立 Job 增加状态聚合复杂度，但复用 M05。
- Partial DocumentSet 允许 Chunking，需要严格排除不可验证内容。
- Parser 与 Chunking 的 UI 都需要新增，不能复用不存在的 `RagStageView`。

---

## 4. Alternatives Considered

### A. 只保留 Native 切分

拒绝：无法验证成熟 LangChain 递归策略，也不符合 Owner 的对比实验目标。

### B. 只保留 LangChain

拒绝：Native Fixed 是无框架基线，适合验证 canonical span 与 tokenizer 契约。

### C. 同时引入 LlamaIndex 依赖

拒绝：当前只批准 Adapter Contract，不批准依赖和 Provider 实现。

### D. Character 作为唯一长度单位

拒绝：Token-based Chunking 是 RAG 核心实验能力；字符近似不可接受。

### E. 不新增 Page 表，只保留 page_no

拒绝：无法表示空白页、无文本页、失败页、页面尺寸、旋转与页面级警告；无法建立完整 Page 追溯。

### F. 新增 `page_id` 到 Block 并保留 page_no

拒绝：会形成两个可写入的 Page 引用，容易产生双事实来源；以 `(document_id,page_no)` 作为唯一 Page 关系更简单。

### G. 新建 Chunking Runtime

拒绝：M05 已有成熟 lease/fencing/retry/cancel/shutdown；新 Runtime 违反边界。

---

## 5. Schema Impact

### New

```text
rag_document_pages
rag_chunk_sets       （M2 施工时）
rag_chunks           （M2 施工时）

rag_document_sets:
  partial UNIQUE INDEX (parse_run_id)
  WHERE parse_run_id IS NOT NULL
```

### Existing table change

```text
rag_document_blocks:
  add composite FK (document_id, page_no)
    -> rag_document_pages(document_id, page_no)
```

### ChunkSet provider/length metadata fields

```text
provider_id
provider_version
adapter_version
length_counter_id
length_counter_version
length_counter_config
tokenizer_id / tokenizer_version / tokenizer_config  # token mode only
warnings
excluded_items
```

### No new columns for fingerprint storage

- `execution_runs.idempotency_payload_hash` (String(64), nullable) stores creation_fingerprint.
- `rag_documents.metadata` stores parse_fingerprint / canonicalization_version / parser_config_hash.
- Existing unique index `(scope_type, scope_id, idempotency_key)` handles concurrent creation.
- No new Schema column/Migration is required for these contracts.

### Explicitly not changed

- `rag_sources`
- `rag_documents`
- `rag_document_sets`
- existing `rag_document_blocks` columns semantics
- Personal Knowledge `pages`

No Migration is created or executed in this design round.

---

## 6. Dependency Impact

### Proposed, not installed

| Package | Version | Purpose | License / Note |
|---|---|---|---|
| `langchain-text-splitters` | `1.2.0` | LangChain Fixed/Recursive | MIT |
| `langchain-core` | `>=1.4.7,<2`（锁定实际版本） | transitive | 需与 text-splitters 一起锁定 |
| `tiktoken` | `0.14.0` | Token length unit | MIT |
| `pymupdf` | `1.28.2` candidate | PDF Parser | **AGPLv3 / commercial；许可证未决** |

不引入：

```text
llama-index
langchain（完整包）
```

说明：

- `langchain-text-splitters` 当前 PyPI 版本 1.2.0，要求 Python >=3.11,<4，并依赖 `langchain-core`。
- `tiktoken` 当前 PyPI 版本 0.14.0，提供 Python 3.15 wheels。
- PyMuPDF 在 Owner 批准 AGPL 或商业许可前不得安装/发布。
- PyMuPDF 只能被具体 PDF Adapter 使用；Parser Protocol/M03 契约不得绑定 PyMuPDF 类型。
- 许可证门禁通过前，不得以“临时绑定”方式提前实现正式 PDF Parser。

参考：

- [langchain-text-splitters on PyPI](https://pypi.org/project/langchain-text-splitters/)
- [tiktoken on PyPI](https://pypi.org/project/tiktoken/)
- [PyMuPDF licensing](https://pymupdf.io/licensing)

---

## 7. Open Questions

1. PyMuPDF 许可证选择与候选版本。
2. Tokenizer 默认 encoding：`cl100k_base` 还是 `o200k_base`。
3. Preflight 质量阈值、页数/超时限制。
4. Page `width_pt/height_pt` 精度。
5. Parser API 的具体路由/分页参数。
6. LangChain / tiktoken 精确版本锁定。

---

## 8. Decision Record

- **Decision owner：Project Owner**
- **Recorded：2026-11-30**
- **Implementation status：PARTIALLY IMPLEMENTED** — M2 Native Fixed + Character core committed at `4d64ba9`; LangChain Provider、tiktoken Token 模式与 PDF Page persistence 仍 pending。
- **No code, Migration, or database change was made in the 2026-11-30 design round.** 后续 M2 Core Phase 1 实现以 Git/验收记录为准。
