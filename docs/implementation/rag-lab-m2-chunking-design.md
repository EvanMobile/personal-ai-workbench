# RAG Lab M2 Chunking — Revised Design (Architecture Decisions Frozen)

**版本：1.2.0**
**状态：REVISED / PENDING FINAL ARCHITECTURE REVIEW**
**修订日期：2026-11-30**
**基础版本：v1.0.1（2026-11-26 冻结）；v1.1.0（2026-11-30）**
**适用范围：M2 Chunking Foundation；不包含 M3 Embedding、M4 Index、M5 Retrieval、M6 Rerank、M7 Evaluation。**
**实现状态：PARTIAL — Native Fixed + Character core 已实现并提交（`4d64ba9`）；LangChain / Token / Persistence / Preview / Worker 尚未实现；M2 Schema/Migration 未应用。**
**关联决策：[ADR-0001](../decisions/0001-chunking-providers-tokenizer-and-pages.md)**
**B3 前置设计：[B3 Parser Design](rag-lab-m1-b-b3-parser-design.md)**

> 本版把 Owner 已冻结的 Provider、Character/Token、PDF Page 决策并入 M2 基线。  
> Provider 结果必须转换为 Workbench Canonical Chunk Model；Source Span 必须由 Workbench 验证。  
> 除本版明确修订外，v1.0.1 的模块边界、三态字符定位和 Preview/Run 隔离规则继续有效。

---

## 0. 当前前置状态

### 0.1 M1-B 阶段

恢复 M1-B 原定阶段划分：

| 阶段 | 内容 | 状态 |
|---|---|---|
| B0 | Parser Spike | **B0.2 首轮真实 TXT/PDF 已完成** |
| B1 | Schema / Migration / M03 Service | **COMPLETE / FROZEN** |
| B2 | Source Upload / Storage | **IMPLEMENTED / COMMITTED（`bf7f4dc`）；core PASS WITH WARNINGS** |
| B3 | Parser / Page Persistence / Parsing Worker | **PARTIAL — A1/A2 DocumentPage foundation + TXT Preflight/Parser implemented；PDF/Worker/Persistence pending** |
| B4 | Verification / Backup / Restore | 待 B3 后 |
| B5 | Dataset Workspace FE | 待 B4 后 |

说明：

- B1 不包含 B2/B3/B4 的全部工作。
- B0.2 已使用真实 TXT/PDF 完成首轮 Spike。
- 额外技术 PDF、异常 PDF、OCR、多栏、Table 验证不作为 B1 的强制前置条件。
- PyMuPDF 许可证是正式依赖集成前必须处理的问题，但不扩大 Parser Spike 前置要求。
- B1 已冻结；B2 已实现并提交（`bf7f4dc`），核心 PASS WITH WARNINGS；B3 为部分实现，B4–B5 尚未完成。
- M2 Core Phase 1（Native Fixed + Character）已实现并提交（`4d64ba9`）；LangChain / Token / Persistence / Preview / Worker 仍 pending。
- B3 必须在 M2 之前落地 `rag_document_pages`、真实 Parser 和 Parsed Document/Block 持久化。
- M2 实施仍需等待 B3 完成并通过 B3 数据契约门禁；不以设计文档替代真实 Parsed Document。

### 0.2 M2 范围

M2 只做：

- ChunkSet / Chunk；
- Chunking Adapter Interface；
- Native Provider（Fixed-size）；
- LangChain Provider（Fixed-size / Recursive Character）；
- LlamaIndex Adapter Contract（不引入依赖、不实现 Provider）；
- Character / Token 长度单位、Character Length Counter 与 Tokenizer Adapter；
- Chunking 配置与真实长度/Token 计量；
- Recursive / Fixed 算法；
- 结构约束；
- Preview 与正式 Run；
- Chunk Explorer / Chunk Detail；
- ChunkSet History / Compare；
- Storage Before / After / Delta；
- FE Chunking Workspace。

M2 不做：

- Parser / Parsing Worker / PDF Page 持久化（属于 B3）；
- Embedding / pgvector；
- Retrieval / Reranking / Evaluation；
- OCR / 图像语义；
- 复杂多栏 PDF 识别；
- 第二套执行系统；
- Parser Registry / Fallback Framework；
- LlamaIndex Provider 实现或依赖；
- `rag_experiments` 等 M7 表。

---

## 1. 模块边界

```text
M01 RAG API / Product Surface
        ↓
M06 Experiment / Dossier Facade
        ↓
M03 RAG Assets:
  DocumentSet / Document / Block / ChunkSet / Chunk / Chunker
        ↓
M05 Execution Runtime:
  Run / Step / Job / Attempt / Event
```

| 模块 | M2 职责 |
|---|---|
| M01 | Chunking API、Stage Read Model；不实现算法 |
| M06 | 用例编排、Dossier/Dataset/DocumentSet 关联、执行编排；不拥有 Chunk 数据 |
| M03 | Chunking 策略、LengthCounter/Tokenizer Adapter、ChunkSet/Chunk、字符定位与 Chunk 写入 |
| M05 | Run/Step/Job/Attempt/Event/Worker 基础设施 |
| M02 | 不参与 RAG Chunking |
| M07 | M2 不使用 Provider/Embedding |

约束：

- M01 不直接访问 M03/M05 ORM。
- M06 不直接写 `rag_chunk_sets/rag_chunks`。
- M03 不依赖 M05 Execution 表。
- 复用现有 Execution Runtime，不另建队列。
- 不新增 M03 之外的 Chunk 模块。

### 1.1 已冻结的 Provider / Adapter 边界

| Provider | Fixed-size | Recursive Character | 说明 |
|---|---:|---:|---|
| Native | 实现 | 不实现 | 无框架基线，负责 canonical span/token window |
| LangChain | 实现 | 实现 | 复用 LangChain splitter，不重写递归逻辑 |
| LlamaIndex | 契约 | 契约 | 仅 Adapter extension contract，不安装依赖 |

统一规则：

- 所有 Provider 实现 `ChunkingAdapter` Protocol。
- 所有结果转换为 `CanonicalChunkSet` / `CanonicalChunk`。
- Provider 不写 DB，不创建 Run，不修改 Document/Block/Page。
- Provider 不得直接返回“已校验”的 Source Span；M03 `ChunkingService` 必须重新验证。
- Embedding / Indexing / Retrieval 使用统一的 `ChunkSet/Chunk`，不得按 Provider 分叉数据模型。
- LlamaIndex 仅保留 contract 与 registry 位置；不进入首期依赖与实现。

### 1.2 PDF Page 前置

M2 依赖 B3 提供的：

```text
rag_document_pages
```

- Page 是 PDF 物理页面事实。
- TXT 不生成 Page。
- Block 通过既有 `page_no` 关联 Page。
- Chunk 通过 Source Span → Block → Page 追溯。
- M2 不新增 Page 表，不把 Page 与 Personal Knowledge `pages` 混淆。

### 1.3 统一 Chunking Adapter Interface

```python
class ChunkingAdapter(Protocol):
    provider_id: str
    provider_version: str
    adapter_version: str
    supported_algorithms: frozenset[str]

    def chunk(self, request: ChunkingRequest) -> ChunkingResult: ...
```

```python
@dataclass(frozen=True)
class ChunkingRequest:
    document_id: str
    document_set_id: str
    canonical_text: str
    blocks: tuple[SourceBlock, ...]
    algorithm: str
    config: ChunkingConfig
    length_counter: LengthCounter
```

```python
@dataclass(frozen=True)
class ChunkingResult:
    chunks: tuple[CanonicalChunk, ...]
    warnings: tuple[ChunkingWarning, ...]
    stats: ChunkStats
```

约束：

- Adapter 不访问 ORM/Session。
- Adapter 不持久化、不创建 Run。
- Adapter 输出未校验的 `CanonicalChunk`；M03 ChunkingService 校验 Span/offset/text 后再持久化。
- Adapter 不得把 LangChain 的 `start_index` 或任何 Provider 位置声明当作已验证 Source Span。
- Adapter 必须显式声明支持的 algorithm；不支持的组合直接失败。
- Adapter 失败不得回退到其他 Provider 或 Mock。

### 1.4 Native / LangChain Provider

#### Native Provider

- 首期实现 `fixed`。
- 使用统一 LengthCounter 做 character/token 窗口。
- 生成 canonical text 上的连续切片及重叠。
- 作为无外部框架的基线，便于验证 Source Span 与 Token 计量。

#### LangChain Provider

- 首期实现 `fixed` 与 `recursive`。
- `recursive` 使用 `RecursiveCharacterTextSplitter`，不重写递归分隔逻辑。
- `fixed` 可使用 `TokenTextSplitter`，但必须共用 Workbench LengthCounter/TokenizerAdapter 契约。
- 通过 `length_function`/tiktoken 实现真实 token 长度；不得用默认字符长度冒充 token。
- `add_start_index` 只作为线索；Adapter 必须把 chunk 映射回 canonical text 并验证内容。
- `strip_whitespace`、`keep_separator` 造成的偏移变化必须被显式处理；无法精确映射时标记 `non_contiguous`/`unavailable`。

#### LlamaIndex

- 仅保留 Adapter contract 与 registry 占位。
- 不引入 `llama-index` 依赖。
- 不实现 Provider。

### 1.5 Canonical Chunk Model

```text
CanonicalChunkSet
  provider_id
  provider_version
  adapter_version
  strategy
  strategy_version
  length_unit
  length_counter_id
  length_counter_version
  length_counter_config
  tokenizer_id
  tokenizer_version
  tokenizer_config
  params
  config_hash
  chunks
  stats
  warnings
  excluded_items

CanonicalChunk
  document_id
  document_set_id
  ordinal
  text
  content_hash
  content_type
  page_start
  page_end
  char_start
  char_end
  char_range_mode
  source_spans
  length_count
  char_count
  byte_size
  heading_path
  block_ids
```

Source Span：

```json
{
  "document_id": "rdoc_...",
  "block_id": "rblk_...",
  "page_no": 12,
  "char_start": 100,
  "char_end": 250,
  "chunk_char_start": 0,
  "chunk_char_end": 150
}
```

不变量：

```text
document.text[char_start:char_end]
  == chunk.text[chunk_char_start:chunk_char_end]
```

- 验证失败时不得入库为 `exact`。
- 多 Block/插入分隔符使用多 Span 或 `non_contiguous`。
- 无可靠位置使用 `unavailable`。
- TXT Source Span `page_no = null`。
- PDF Source Span 的 `page_no` 必须与 Block/Page 事实一致。

---

## 2. 数据模型

M2 只新增两张 Chunk 表；`rag_document_pages` 是 B3 的前置表，不重复建设。

### 2.1 `rag_chunk_sets`

```text
id                      String PK
document_set_id         String FK -> rag_document_sets.id
provider_id             String  # native | langchain
provider_version        String
adapter_version         String
strategy                String  # fixed | recursive
strategy_version        String
length_unit             String  # character | token
length_counter_id       String  # character-counter | tiktoken
length_counter_version  String
length_counter_config   JSONB
tokenizer_id            String | null   # token mode only
tokenizer_version       String | null   # token mode only
tokenizer_config        JSONB | null    # token mode only
params                  JSONB
config_hash             String
status                  String  # building | ready | partial | failed
chunk_count             Integer
length_count_total       Integer
char_count_total        Integer
byte_size_total         BigInteger
avg_length              Numeric/Integer
storage                 JSONB
warnings                JSONB   # partial/quality warnings
excluded_items          JSONB   # source/document/page/block exclusion reasons
created_by_run_id       String  # logical M05 ref, no FK
created_at              Timestamp
```

`params` 包含：

```json
{
  "algorithm": "recursive",
  "constraints": {
    "respect_chapter_boundary": true,
    "respect_section_boundary": true,
    "preserve_code_block": true,
    "preserve_table_block": true,
    "preserve_figure_reference": true
  },
  "chunk_size": 512,
  "overlap": 64,
  "min_chunk": 64,
  "max_chunk": 1024,
  "separators": ["\n\n", "\n", "。"],
  "content_type_policy": {},
  "length_unit": "token",
  "length_counter_id": "tiktoken",
  "length_counter_version": "0.14.0",
  "length_counter_config": {"encoding_name": "cl100k_base"},
  "tokenizer_id": "tiktoken",
  "tokenizer_version": "0.14.0",
  "tokenizer_config": {"encoding_name": "cl100k_base"}
}
```

**Overlap 语义：**

- `overlap` 是配置的**期望目标值**，不是所有策略的硬性保证。
- `fixed` 策略按所选 length unit 的固定窗口实现明确 Overlap；边界处仍可能出现实际偏差。
- `recursive` 策略优先遵守 Separator 和结构约束，尽量满足 Overlap 目标。
- 实际 Overlap 可能因章节/节边界、Separator、Code/Table/Figure 保留和 Chunk 边界而变化。
- 不得把 `overlap` 配置值直接当作相邻 Chunk 的实际 Overlap。
- 实际 Overlap 应从相邻 Chunk 的 Source Spans / 原文区间派生，并按当前 LengthCounter 计量共享区间；不得为展示 Overlap 新增独立数据表。
- Chunk Explorer/Detail 展示真实共享来源区间，不使用配置值伪造重叠范围。

约束：

- `strategy` 只允许 `fixed` / `recursive`。
- `provider_id` 只允许已注册 Provider；Provider/algorithm 组合必须符合能力矩阵。
- `length_unit` 只允许 `character` / `token`。
- Character 模式使用 `CharacterLengthCounter`，不伪装成 Tokenizer；Token 模式使用 `TokenizerAdapter` + `TiktokenLengthCounter`。
- `status` CHECK。
- ChunkSet 不可变。
- 同一配置重跑产生新 ChunkSet，不覆盖旧 set。
- `created_by_run_id` 是逻辑引用，不是 M03→M05 FK。
- ChunkSet 必须保存 Provider、algorithm、length unit、length counter、tokenizer 的完整实际配置。

### 2.2 Partial DocumentSet → Chunking Gate

| DocumentSet | Formal Chunking |
|---|---|
| `ready` | 允许 |
| `partial` + verifiable Document/Block/Text | 允许，ChunkSet 必须 `partial` |
| `partial` + no usable text / unverifiable Blocks | 禁止 |
| `failed` | 禁止 |
| `building` | 禁止 |
| absent | 禁止 |

“可验证文本”要求：

- Document 存在且 `len(text) == char_count`。
- 至少一个 Block 满足 `document.text[start:end] == block.text`。
- Block 的 Page 关系（PDF）可验证。
- 不存在只由失败页/空页伪造的正文。

Partial 执行规则：

- 只对可验证 Document/Block 生成 Chunk。
- 失败/不可验证 Source、Page、Block 不得进入 Chunk.text 或 Source Span。
- ChunkSet：
  - `status = partial`
  - `warnings` 保存原因
  - `excluded_items` 保存 source/document/page/block ID 与排除原因
  - 保留实际参与 Chunk 的范围
- 不得把 Partial 结果标成 ready 或 succeeded。
- 无可用文本时正式 Run 必须失败，不得生成空 ready ChunkSet。
- Preview 同样必须显示 partial/excluded/warnings，但不持久化。
- DocumentSet 的 ready/partial/failed 必须以 B3 Data Readiness 为准，不得由 Execution Run/Job 的 succeeded 直接推导。
- ChunkSet 必须绑定确定的 `document_set_id`；不得只保存 `dataset_id` 或使用“最新 Set”隐式指针。

### 2.3 `rag_chunks`

```text
id                  String PK
chunk_set_id        String FK -> rag_chunk_sets.id
document_id         String FK
document_set_id     String
ordinal             Integer
text                Text
content_hash        String
content_type        String  # text | code | table | figure | mixed | unknown
page_start          Integer | null   # physical PDF page, derived from blocks/pages
page_end            Integer | null   # physical PDF page, derived from blocks/pages
char_start          Integer | null
char_end            Integer | null
char_range_mode     String  # exact | non_contiguous | unavailable
source_spans        JSONB
length_count         Integer
char_count          Integer
byte_size           Integer
heading_path        JSONB
block_ids           JSONB
created_at          Timestamp
```

约束：

- `(chunk_set_id, document_id, ordinal)` unique。
- 组合 FK 保证 Document 属于同一 DocumentSet。
- `content_type` CHECK。
- `char_range_mode` CHECK。
- `byte_size = len(text.encode("utf-8"))`。
- `char_count = len(text)`，Python Unicode code point 计数。
- `length_count` 来自当前 LengthCounter；Character 模式为 Python code point 数，Token 模式为真实 token 数。
- `heading_path`、`block_ids` 为来源证据。
- `source_spans` 为 JSON 数组；详见第 3 节。
- M2 的 Chunk 不跨 Document。
- `page_start` / `page_end` 从 Source Block 的 Page 关系派生；不是独立页码事实。
- Chunk 不新增 Page FK；追溯链固定为 Source Span → Block → Page。

---

## 3. Source Traceability 坐标契约（冻结）

### 3.1 Canonical Text 坐标系

所有 `source_spans` 中的 `char_start` / `char_end` 都以所属 Document 的 **canonical text** 为统一坐标系。

强制规则：

1. 坐标是 **Document-global offset**。
2. 不允许把 Block-local offset 直接当作 Document-global offset。
3. 字符计数单位是 **Python Unicode code point**，不是 UTF-8 byte、UTF-16 code unit 或显示宽度。
4. 使用半开区间 `[char_start, char_end)`。
5. `document.text[char_start:char_end]` 表示对应原文区间。
6. canonical text 必须绑定：
   - `document_id`
   - parser_id / parser_version
   - parser/extraction config
   - normalization version（若存在）
7. 不同 canonical text 版本之间不得直接复用 offset。

### 3.2 Source Span 契约

每个 Source Span 至少包含：

```json
{
  "document_id": "rdoc_...",
  "block_id": "rblk_...",
  "page_no": 12,
  "char_start": 100,
  "char_end": 250,
  "chunk_char_start": 0,
  "chunk_char_end": 150
}
```

规则：

- `document_id` 必须与 Chunk 的 `document_id` 一致；M2 不支持跨 Document Chunk。
- `block_id` 标识该区间所属来源 Block。
- `page_no` 对 PDF Chunk 必须与 Block 的物理页一致；TXT 为 null；Page 事实来自 Block/Page，不由 Provider 自行声明。
- `char_start/char_end` 是 **Document-global offset**，不是 Block-local offset。
- `chunk_char_start/chunk_char_end` 是 **Chunk-local offset**，相对 `chunk.text`。
- 两组坐标都使用 Python Unicode code point，半开区间 `[start, end)`。
- 原文片段与 Chunk 对应片段必须**内容完全相等**：
  `document.text[char_start:char_end] == chunk.text[chunk_char_start:chunk_char_end]`。
- 该比较使用 Python Unicode code point 与半开区间；仅长度相同但内容不同，不得通过 Source Span 验证。
- `source_spans` 按 `chunk_char_start` 顺序排列，必须能够解释 Chunk 文本的组成。
- 插入的分隔符、连接符或其他非原文内容不得伪造 Source Span；这些区间在 Chunk-local 坐标中可以形成空隙。
- 不允许仅凭 `block_id` 推导字符范围。
- Block 有自身的 `char_start/char_end` 时，必须先把 Block-local 区间转换成 Document-global 区间。
- 不能用一个连续范围覆盖多个不连续来源；应使用多个 Source Span 或标记 `non_contiguous`。
- `chunk_char_start/chunk_char_end` 保存在现有 `rag_chunks.source_spans` JSONB 中，不新增数据库表或列。

### 3.3 Overlap 来源追溯

Overlap 不产生新的原文来源。

示例：

```text
Document offsets:
Chunk A: [100, 600)
Chunk B: [500, 1000)
Shared original: [500, 600)
```

两个 Chunk 的 Source Spans 都应指向同一个 Document 的原始区间 `[500, 600)`。

规则：

- 不因 Overlap 复制文本而认为原文存在两份不同内容。
- 不为 Overlap 新建表。
- 不额外持久化一份“Overlap 文本”。
- `chunk.text` 是实际 Chunk 内容。
- `source_spans` 是来源追溯证据。
- 两者必须保持可解释的一致关系。
- 多 Block 拼接、插入分隔符或其他 non_contiguous 情况，不得伪造单一连续 Document 区间。
- 实际 Overlap 长度应从相邻 Chunk 的共享 Source Spans 派生：
  - 对共享 Document-global `[char_start, char_end)` 调用当前 LengthCounter 计数；
  - 该值仅表示共享原文片段在当前 LengthCounter 下的长度；
  - 不得直接用 `overlap` 配置值替代；
  - 多个不连续共享区间分别处理，不伪造单一连续区间。

### 3.4 Character Range 三态

#### `exact`

- Chunk 是 canonical text 的连续切片。
- `char_start` / `char_end` 非空。
- 必须满足：

```text
document.text[char_start:char_end] == chunk.text
```

- 可以作为精确回放证据。

#### `non_contiguous`

- Chunk 由多个非连续来源区间组成，或包含额外拼接内容。
- 可通过 `source_spans` 追溯来源。
- 不声称存在单一连续字符区间。
- `char_start` / `char_end` 可以为空。
- 不得用任何连续范围伪装精确。

#### `unavailable`

- 没有可靠字符定位信息。
- 不显示精确字符范围。
- 不伪造 Source Spans。
- 不纳入 exact replay 通过数。

---

## 4. Chunking Algorithms and Constraints

### 4.1 Algorithms

| Provider | 算法 | 首期状态 | 说明 |
|---|---|---|---|
| Native | Fixed | 实现 | 固定 character/token 窗口 + overlap |
| LangChain | Fixed | 实现 | LangChain Token/字符窗口，共用 LengthCounter |
| LangChain | Recursive | 实现 | `RecursiveCharacterTextSplitter`，不重复实现 |
| LlamaIndex | 任意 | 契约 | 仅 Adapter contract，不安装依赖 |

- Native 不重复实现 LangChain Recursive。
- 不将 `chapter` 或 `structure` 作为独立算法；它们是 recursive 的约束组合。
- Registry 必须同时按 `provider_id + algorithm` 检查能力。

### 4.2 Structural Constraints

| 约束 | 首期状态 | 说明 |
|---|---|---|
| `respect_chapter_boundary` | 实现 | 有章节证据时不跨章 |
| `respect_section_boundary` | 实现 | 有 heading 证据时不跨节 |
| `preserve_code_block` | 实现 | 有可靠 Code 证据时尽量完整 |
| `preserve_table_block` | 有条件 | 仅真实 Table 结构下生效 |
| `preserve_figure_reference` | 实现 | 保留 Figure 引用、页码、Caption、章节 |

缺少结构证据时：

- 约束不生效；
- 返回 warning；
- 不伪造章节/表格/图；
- 不影响其他有效约束。

### 4.3 Overlap Semantics

| 策略 | Overlap 行为 |
|---|---|
| `fixed` | 按所选 length unit 的固定窗口生成明确重叠；窗口边界和文档边界仍需实际测量 |
| `recursive` | 以 `overlap` 为目标；Separator 和结构约束优先，实际值可高于或低于目标 |
| 结构约束启用 | 章节/节/Code/Table/Figure 边界可能截断或保留更多重叠 |
| Document 边界 | 首 Chunk 之前、末 Chunk 之后没有额外来源，不制造伪 Overlap |

- 配置值 `overlap` 只表示目标。
- ChunkSet 保存配置值，不保存伪造的实际 Overlap。
- 实际 Overlap 由相邻 Chunk 的共享 Source Spans / 原文区间派生。
- 相邻 Chunk 的实际共享长度使用当前 ChunkSet 的 LengthCounter 计算。
- 该计量基于共享的 canonical text 区间，不重新切分 Chunk；由于单位边界可能与 Chunk 内边界不同，UI 应称其为“共享来源区间长度”，不得声称是两边单位序列的严格交集。
- 不新增 Overlap 数据表；不额外持久化 Overlap 文本。
- 若无法可靠计算（如 `unavailable`），UI 明确显示不可统计，不显示 0 或配置值。

### 4.4 Registry

- `native` + `fixed`: implemented
- `langchain` + `fixed`: implemented
- `langchain` + `recursive`: implemented
- `llamaindex`: contract only
- `registered_only`: `semantic`, `parent_child`, `table_aware`, `code_aware`
- `chapter` / `structure` 不是独立算法，不进入 Registry 算法枚举。

任何 Provider/algorithm 组合必须在 Registry 中显式声明；未声明即失败。

---

## 5. Content Type

| Type | 来源 | 处理 |
|---|---|---|
| `text` | Paragraph / Heading / 普通文本 | 基础能力 |
| `code` | M1-B 可靠 CodeBlock | 尽量完整；超限按行拆分 + warning |
| `table` | M1-B 真实 Table 结构 | 保结构；没有 cells 证据不得标记 Table |
| `figure` | M1-B Figure 引用/Caption/图片信息 | 保留 page/caption/heading/block；不做图像语义 |
| `mixed` | 多个实际 Block 类型 | 按实际组成 |
| `unknown` | 无法可靠识别 | 显式显示 unsupported/unknown |

规则：

- 不得为了 FE 标签伪造 Table/Figure。
- Table 只有真实结构数据时才处理。
- Figure 不要求 OCR 或图像语义。
- 无法识别时，UI 必须显示 `Unknown / Unsupported`，不能默认显示为 text/table/figure。
- `unknown` 必须在 metadata/警告中记录原因。

---

## 6. Length Units, Character Counter, Tokenizer Adapter

### 6.1 两种正式长度单位

第一阶段同时支持：

```text
character
token
```

| Unit | 定义 | 依赖 |
|---|---|---|
| `character` | Python Unicode code point 数，`len(text)` | 无 |
| `token` | 真实 Tokenizer 编码后的 token 数 | `tiktoken==0.14.0` |

规则：

- Character 不使用 UTF-8 byte、UTF-16 code unit 或显示宽度冒充。
- Token 不使用字符数或单词数近似；不得 fallback 到 `len(text)`。
- 同一 ChunkSet 只能使用一个 length unit。
- 同一配置、同一 unit、同一 LengthCounter/Tokenizer 版本才可复现实验。
- `length_count` 表示所选 unit 的长度；`char_count` 始终表示 Python code point 数。
- 不再使用 `token_count` 作为单列；Token 模式下 `length_count` 即真实 token 数。
- `chunk_size` / `overlap` / `min_chunk` / `max_chunk` 的单位由 `length_unit` 决定。

### 6.2 Length Counter / Tokenizer Adapter

必须区分四个概念：

```text
Chunking Provider      -> 负责 Fixed/Recursive 切分策略
CharacterLengthCounter -> 只计算 Python Unicode code point 长度
TokenizerAdapter       -> 提供真实 token encoding/decoding
TiktokenLengthCounter  -> 用 TokenizerAdapter 计算真实 token 数
```

#### LengthCounter Protocol

```python
class LengthCounter(Protocol):
    length_counter_id: str
    length_counter_version: str
    length_unit: Literal["character", "token"]
    config: Mapping[str, Any]

    def count(self, text: str) -> int: ...
```

#### CharacterLengthCounter

```text
length_counter_id      = "character-counter"
length_counter_version = "1"
length_unit            = "character"
config                 = {}
```

- 使用 Python `len(text)`（Unicode code points）。
- 它不是 Tokenizer，不提供 token 编码/解码。
- 不得命名为 `UnicodeCodePointTokenizer`。

#### TokenizerAdapter / TiktokenLengthCounter

```python
class TokenizerAdapter(Protocol):
    tokenizer_id: str
    tokenizer_version: str
    config: Mapping[str, Any]

    def encode(self, text: str) -> list[int]: ...
    def decode(self, tokens: list[int]) -> str: ...
```

首批：

```text
TokenizerAdapter:
  tokenizer_id      = "tiktoken"
  tokenizer_version = "0.14.0"
  config            = {"encoding_name": "cl100k_base"}

TiktokenLengthCounter:
  length_counter_id      = "tiktoken"
  length_counter_version = "0.14.0"
  length_unit            = "token"
  config                 = {"encoding_name": "cl100k_base"}

count(text) = len(TokenizerAdapter.encode(text))
```

规则：

- Token 计数必须来自真实 TokenizerAdapter，不得用 `len(text)` 近似。
- Character 模式不得创建 tokenizer 依赖。
- `ChunkingProvider` 不实现长度计算；只接收 `LengthCounter`。
- Native / LangChain 都使用同一 `LengthCounter`。
- `char_count` 始终由 Python code point 计算，与 length unit 无关。

### 6.3 Native / LangChain 共用契约

- Native Provider 与 LangChain Provider 都接收同一 `LengthCounter`。
- LangChain 的 `length_function` 必须由 Workbench `LengthCounter.count` 注入；不得使用默认 `len` 代替 token 计数。
- Character 模式使用 `CharacterLengthCounter`，不创建 TokenizerAdapter。
- Token 模式使用 `TiktokenLengthCounter`，底层 `TokenizerAdapter` 必须是真实 tiktoken。
- ChunkSet 保存：
  - `length_unit`
  - `length_counter_id`
  - `length_counter_version`
  - `length_counter_config`
  - Token 模式下的 `tokenizer_id/version/config`
  - `provider_id/version`
  - algorithm/params
  - `config_hash`

## 7. Preview and Formal Run

### 7.1 Preview

```http
POST /api/v1/rag/document-sets/{id}/chunking/preview
```

规则：

- 真实执行 M03 Chunking。
- 使用真实 Document/Block/Page 数据。
- 必须选择已注册 `provider_id + algorithm`。
- 必须使用与正式 Run 相同的 LengthCounter/TokenizerAdapter 契约。
- 不写 `rag_chunk_sets`。
- 不写 `rag_chunks`。
- 不创建 Execution Run。
- 完整统计：
  - total_chunks
  - length_count_total
  - avg_length
  - char_count_total
  - byte_size_total
- 默认返回前 **20** 个 Chunk。
- `offset` / `limit` 分页；单次 limit 默认 20、最大 50。
- Chunk 内容可继续通过同一配置的 offset 请求加载。
- 明确标识 `Preview · Not persisted`。
- 不提供正式 DB Chunk ID。
- 必须返回 Preview 中验证失败的 Span/offset warning；不得把未验证位置标成 exact。

### 7.2 Formal Run

```http
POST /api/v1/rag/document-sets/{id}/chunking/runs
Idempotency-Key: ...
```

流程：

```text
M01 Router
  -> M06 ChunkingFacade
     -> M05 create_run_with_step_job(
          pipeline="dataset",
          stage="chunking",
          scope_type="rag_document_set",
          scope_id=document_set_id,
          kind="chunking"
        )
  -> Worker
     -> M06 chunking handler
        -> M03 ChunkingService
           -> rag_chunk_sets + rag_chunks
```

要求：

- 复用现有 Execution Runtime、Job、Step、Attempt、Event。
- Provider/algorithm/length counter/tokenizer/unit 全部进入 config snapshot 与 `rag_chunk_sets`。
- `execution_runs.config_snapshot` 保存完整实际配置。
- `rag_chunk_sets.created_by_run_id` 逻辑引用 Run。
- 同一配置再次运行生成新 ChunkSet；Provider 不同也生成独立 ChunkSet。
- Worker 失败/取消不留下 ready ChunkSet。
- Parser/Page 未就绪时正式 Run 必须失败，不得用空数据 Mock。
- DocumentSet 必须为 ready 或 partial，且通过可验证文本/Block 门禁；failed/building 禁止。
- Partial ChunkSet 必须保留 warnings/excluded_items。
- 写入后使用新 Session 回读。
- 结果和 storage 写入 Run/ChunkSet read model。

---

## 8. Chunk Explorer / Chunk Detail

### 8.1 定位

Chunk Explorer 是 M2 正式功能，不是 Preview 附属展示。

当前仓库**不存在** `RagStageView`。M2 必须新增或扩展 Dataset Detail 的 Chunking 区域，不得假装已有组件可复用。

建议新增：

```text
Dataset Detail
  └── Chunking
      ├── Configuration
      ├── Preview
      ├── Run Experiment
      ├── ChunkSet History
      ├── Chunk Explorer
      │     └── Chunk Detail
      └── Compare
```

不新增顶层产品模块；Chunking 是 Dataset/DocumentSet 的工作区。

### 8.2 Chunk Explorer

- 选择一个 persisted ChunkSet。
- 分页读取全部 persisted Chunk。
- 支持 offset/limit。
- 支持 content_type 过滤。
- 列表显示：
  - ordinal
  - chunk_id
  - content_type
  - length_count
  - page range
  - heading path 摘要
  - source document
  - char range mode
  - text preview
- 空、失败、无数据状态明确。
- 不触发 Chunking，不重新计算。
- Preview Chunk 不进入此列表。

### 8.3 Chunk Detail

```http
GET /api/v1/rag/chunks/{chunk_id}?include_source_context=true
```

直接读取：

- `rag_chunks`
- `rag_chunk_sets`
- `rag_documents`
- `rag_document_blocks`
- `rag_document_pages`（通过 Block.page_no）

不重新执行 Chunking。

详情展示：

- Chunk ID
- ChunkSet ID
- Ordinal
- Strategy / Constraints
- Content Type
- Length Count (unit)
- Character Count
- UTF-8 Byte Size
- Source Document
- Heading Path
- Page Range
- Block IDs
- Character Range
- Character Range Mode
- Source Spans（Document-global + Chunk-local 双坐标）
- 数据库中真实完整 `chunk.text`
- `content_hash`
- source mapping warning（如非 exact）

### 8.4 Source Context

`include_source_context=true` 时：

- 从原始 Document/Block 读取 bounded context。
- 通过 Block → Page 读取 PDF 物理页元数据；TXT 不显示假 Page。
- 明确 `context_truncated`。
- 不执行 Chunking。
- 不要求 PDF 截图或文本区域高亮；这些不属于 M2。

### 8.5 Preview / Persisted 区分

Persisted Chunk：

```text
source = "persisted"
chunk_id = rag_chunks.id
```

Preview Chunk：

```text
source = "preview"
preview_key = ephemeral
chunk_id = null
persisted = false
```

UI：

```text
Persisted · DB
Preview · Not persisted
```

Preview 不调用 Chunk Detail DB API，不显示正式 ID，不进入 History/Compare。

### 8.6 Copy

支持：

- 复制 persisted Chunk ID
- 复制完整 Chunk 文本
- 使用现有 Toast 反馈

### 8.7 Adjacent Chunks / Overlap Observation

不新增独立功能模块。

#### 作用域

Previous / Next 只在相同：

```text
chunk_set_id + document_id
```

范围内查找。

- 不跨 Document 导航。
- 到达 Document 首个 Chunk：`previous_chunk = null`，返回 `at_document_start=true`。
- 到达 Document 末个 Chunk：`next_chunk = null`，返回 `at_document_end=true`。
- 不同 Document 的 Chunk 不得被判定为相邻或 Overlap。

Chunk Detail / Explorer 支持：

- 前一 Chunk / 后一 Chunk 导航。
- 查看相邻 Chunk 文本。
- 查看相邻 Chunk 的 `source_spans`（含 Document-global 和 Chunk-local 坐标）。
- 识别共享的 Document-global 原文区间。
- 展示实际共享来源区间和可计算的共享长度。
- 配置的 `overlap` 作为“目标”显示，不标记为实际值。

Detail Response 可包含派生字段：

```json
{
  "previous_chunk": {
    "id": "...",
    "ordinal": 2,
    "char_range_mode": "exact",
    "source_spans": [
      {
        "document_id": "rdoc_...",
        "block_id": "rblk_...",
        "page_no": 12,
        "char_start": 500,
        "char_end": 600,
        "chunk_char_start": 0,
        "chunk_char_end": 100
      }
    ]
  },
  "next_chunk": {},
  "at_document_start": false,
  "at_document_end": false,
  "shared_source_ranges": [
    {"char_start": 500, "char_end": 600}
  ],
  "actual_overlap": 42
}
```

约束：

- 不新增 Overlap 表。
- 不新增重复 Overlap 文本存储。
- 不增加复杂可视化组件。
- `shared_source_ranges` 仅对同一 Document 的 Source Spans 求交派生，不持久化。
- `actual_overlap` 从共享区间与当前 LengthCounter 派生；不可计算时为 `null`，不能回退到配置值。
- 该值是“共享来源区间长度”，不保证等于两个 Chunk 各自 unit 序列的严格交集；Token 模式下才称为 token 数。
- 不能把 Overlap 文本复制误认为两个原文来源。
- 不同 Document 之间 `shared_source_ranges` 必须为空或不返回，不得求交。

### 8.8 Retrieval Reuse

`ChunkDetailPanel` 契约：

```text
source: "persisted" | "preview" | "retrieval"
chunk_id: string | null
initial_preview?: PreviewChunk
```

- `persisted` / `retrieval` 使用 `GET /chunks/{id}`。
- `preview` 使用传入数据，不请求 DB。
- Retrieval 结果可携带 `chunk_id`，复用同一组件。
- 不新增独立 Retrieval Chunk Detail 页面。

---

## 9. API

| Method | Path | 用途 |
|---|---|---|
| POST | `/api/v1/rag/document-sets/{id}/chunking/preview` | 真实预览，不持久化 |
| POST | `/api/v1/rag/document-sets/{id}/chunking/runs` | 正式 Run |
| GET | `/api/v1/rag/document-sets/{id}/chunk-sets` | ChunkSet 历史/比较基础 |
| GET | `/api/v1/rag/chunk-sets/{id}` | ChunkSet 摘要 |
| GET | `/api/v1/rag/chunk-sets/{id}/chunks` | 分页 Chunk Explorer |
| GET | `/api/v1/rag/chunks/{id}` | Chunk Detail |
| GET | `/api/v1/rag/runs/{id}` | 复用 Run Detail |
| GET | `/api/v1/rag/runs/{id}/events` | 复用 Event Timeline |

B3 前置 read API（由 B3 提供，M2 复用）：

```text
GET /api/v1/rag/document-sets/{id}
GET /api/v1/rag/document-sets/{id}/documents
GET /api/v1/rag/documents/{id}/pages
GET /api/v1/rag/documents/{id}/blocks
```

不新增不必要的 API 层；没有 B3 Parsed Document/Page/Block，M2 API 不得用空数据冒充真实结果。

---

## 10. FE

页面位于 Dataset Detail 的 Chunking 工作区（新建/扩展，当前无 `RagStageView`）：

```text
Header
  Dataset / DocumentSet / Stage / Worker
  Preview / Run Experiment

Configuration Panel
  Provider: Native | LangChain
  Algorithm: Fixed | Recursive
  Length Unit: Character | Token
  Length Unit / Length Counter / Tokenizer Encoding
  Constraints: Chapter / Section / Code / Table / Figure
  Chunk Size / Overlap / Min / Max
  Separators
  Content Type Policy
  Presets 256 / 512 / 1024
  Explanations

Preview
  Summary (full stats)
  First 20 chunks
  Load more / offset
  Preview badge

Experiment
  Run status / RunTimeline / Error

Persisted
  ChunkSet History
  Chunk Explorer
  Chunk Detail Drawer
  Adjacent chunks / overlap spans
  Storage Observation
  Partial warnings / excluded items
  Compare
```

要求：

- 参数说明、影响和适用场景可见。
- Presets 只填充参数，不锁定。
- Preview 与 persisted 视觉/数据身份明确。
- 所有内容类型按真实 DB/Block 显示；unknown 明确。
- 所有文案 `rag.*` 中英双语。
- 不新增全局状态框架。
- 不伪造 Retrieval/Evaluation 指标。

---

## 11. Storage Observation

### 11.1 SQL

```sql
SELECT pg_table_size('rag_chunks')         AS chunk_data_bytes,
       pg_indexes_size('rag_chunks')       AS chunk_index_bytes,
       pg_total_relation_size('rag_chunks') AS chunk_total_bytes,
       pg_database_size(current_database()) AS database_total_bytes;
```

### 11.2 规则

- Before / After / Delta。
- 分开显示：
  - Chunk Table Data
  - Chunk Table Index
  - Chunk Table Total
  - Database Total
- 这些是 PostgreSQL 实际观测值，不保证精确归因。
- 不引入复杂精确计量系统。
- 不在 Preview 写正式 storage。

---

## 12. Compare

同一 DocumentSet 下比较多个 ChunkSet：

- strategy
- size / overlap
- constraints
- chunk count
- average length
- storage growth
- status
- run id

Retrieval / Evaluation 指标在 M5/M7 前显示 `Not available`，不得伪造。

---

### 12.1 Embedding / Retrieval Data Contract

M2 只定义向下游交付的稳定契约，不实现 Embedding/Vector/Retrieval。

未来 M3 数据关系：

```text
rag_chunk_sets
  └── rag_chunks
        └── rag_embedding_sets / rag_embeddings（未来表）
```

规则：

- Embedding 输入必须是 `rag_chunks.text` 或明确的派生文本；不得重新按 Provider 切分。
- EmbeddingSet 必须引用不可变 `chunk_set_id`。
- Embedding 记录必须保存 `chunk_id`，保证回到 Chunk → Document/Block/Page。
- Chunk ID 是跨 Provider 的稳定引用，不随 Provider 变化。
- Provider 只影响 Chunking 结果，不影响 Embedding/Index/Retrieval Schema。
- Retrieval 结果复用 `ChunkDetailPanel` 的 `chunk_id` 契约；不得建立独立 Retrieval Chunk 模型。
- 同一 ChunkSet 可被多个 Embedding 实验引用；不同 ChunkSet 不共享 Chunk ID。
- ChunkSet 不可变；Embedding 必须绑定具体 ChunkSet，不得绑定“最新 ChunkSet”的隐式指针。
- M2 不创建 Embedding 表、不引入向量库、不写 Retrieval API。

---

## 13. Acceptance Criteria

| ID | 验收 |
|---|---|
| C1 | `recursive` 主策略产生 ChunkSet |
| C2 | `fixed` 对照策略产生 ChunkSet |
| C3 | chapter boundary 约束 |
| C4 | section boundary 约束 |
| C5 | Code 保留与超限 warning |
| C6 | Table 仅在真实结构下处理；否则 unknown |
| C7 | Figure reference 保留 page/caption/heading/block |
| C8 | Mixed / Unknown 正确显示 |
| C9 | Preview 不写 ChunkSet/Chunk/Run |
| C10 | Preview 完整统计 |
| C11 | Preview 默认 20 + offset/limit |
| C12 | 正式 Run 持久化 |
| C13 | 所有 `exact` Chunk 抽样回放 100% 满足 `document.text[start:end] == chunk.text` |
| C14 | `non_contiguous` 不伪造连续范围；双坐标 source_spans 的每个片段内容完全相等 |
| C15 | `unavailable` 不伪造范围和 source spans |
| C16 | Length Counter id/version/config、Tokenizer Adapter id/version/config（Token 模式）与 config hash |
| C17 | Storage Data/Index/Total/Database Before/After/Delta |
| C18 | ChunkSet Compare |
| C19 | Chunk Explorer 分页浏览全部 persisted Chunk |
| C20 | Chunk Detail 直读 DB，不重新 Chunking |
| C21 | Chunk Detail 字段完整 |
| C22 | Source Context 可读取且有 truncated 标记 |
| C23 | Copy Chunk ID / text |
| C24 | Preview/Persisted 身份区分 |
| C25 | Retrieval 复用 Detail 组件契约 |
| C26 | Overlap 共享来源区间以 Document-global offset 可观察，且实际 overlap length 可派生 |
| C27 | FE / i18n / tsc / build 通过 |
| C28 | Fixed 策略实际 Overlap 行为可测量，不能仅记录目标值 |
| C29 | Recursive 策略实际 Overlap 与 `overlap` 目标可区分 |
| C30 | 不得用配置值伪造 `shared_source_ranges` 或实际 Overlap |
| C31 | `non_contiguous` Source Span 的 Document-global 与 Chunk-local 映射内容完全相等 |
| C32 | 插入分隔符不生成伪 Source Span；Chunk-local 空隙可解释 |
| C33 | 相邻 Chunk 只在同一 `chunk_set_id + document_id` 内导航 |
| C34 | `shared_source_ranges` 只对同一 Document 求交，不跨 Document |
| C35 | Native Provider 只支持 Fixed；LangChain 支持 Fixed/Recursive；能力矩阵外组合必须失败 |
| C36 | Character 与 Token 两种 length unit 均可产生 ChunkSet，且 Token 计数来自真实 Tokenizer |
| C37 | ChunkSet 保存 provider_id/provider_version/adapter_version/length counter/tokenizer/unit/config |
| C38 | 同一输入、不同 Provider 产生独立 ChunkSet，不覆盖历史 |
| C39 | PDF Chunk 的 Page 追溯可通过 Source Span → Block → Page 验证 |
| C40 | TXT Chunk 不生成/不伪造 Page |
| C41 | LangChain Adapter 的 offset 映射经 Workbench 重验，不盲信 Provider |
| C42 | B3 未完成/无真实 Parsed Document 时，正式 Run 明确失败而不是 Mock |
| C43 | ready DocumentSet 正常 Chunking |
| C44 | partial DocumentSet 仅在存在可验证文本/Blocks 时允许 Chunking |
| C45 | partial ChunkSet 保存 warnings 与 excluded_items，状态不得显示 succeeded/ready |
| C46 | failed/building/无可用文本的 DocumentSet 禁止正式 Chunking |
| C47 | excluded 内容不进入 Chunk.text 或 Source Span |
| C48 | ChunkSet 必须绑定确定 DocumentSet；仅 Dataset 引用不足 |
| C49 | DocumentSet ready/partial 由 B3 Data Readiness 决定，不从 Run succeeded 自动推断 |

### M2 门禁

1. `fixed` / `recursive` + constraints 真实可用。
2. Persistent ChunkSet/Chunk 可从 DB 读取。
3. Explorer / Detail 直读 DB。
4. `exact` 抽样回放 100%；非 exact 明确标记。
5. `non_contiguous` Source Span 具备 Document-global + Chunk-local 双坐标，且两段文本内容完全相等；插入内容不伪造来源。
6. 相邻 Chunk 不跨 Document；实际 Overlap 与配置目标可区分。
7. Preview 不写正式数据。
8. Storage 来自真实 PostgreSQL。
9. 无 Mock Chunking / Mock 入库。
10. 无 Embedding / Retrieval / Evaluation。
11. Provider/algorithm 能力矩阵与版本可验证。
12. Character/Token 单位不混淆，Token 不退化字符近似。
13. PDF Page 追溯通过 B3 `rag_document_pages` 成立；TXT 无 Page。

---

## 14. Final Delta / Revision History

### 14.1 M1-B 前置条件

- B1 已冻结。
- B2 已实现并提交（`bf7f4dc`），核心 PASS WITH WARNINGS；M1-B 整体仍非 READY。
- B3 必须先落地 Parser、`rag_document_pages` 和真实 Parsed Document/Block 持久化；M2 不得以空数据或 Mock 开工。
- PyMuPDF 许可证在 B3 PDF 实现前处理。
- B4/B5 不阻塞 M2 的数据契约设计，但 B3 数据门禁必须通过。

### 14.2 Provider and Strategy

- Native：Fixed。
- LangChain：Fixed / Recursive Character。
- LlamaIndex：Adapter contract only。
- `chapter` / `structure` 改为约束组合，不是独立算法。
- Registry 按 `provider_id + algorithm` 检查能力。

### 14.3 Content Type

- 以 M1-B 实际 Block 为准。
- 增加 `unknown`。
- 不伪造 Table/Figure。

### 14.4 Length Counter / Tokenizer

- 支持 Character / Token 两种 length unit。
- 取消 `cl100k_base` 永久绑定；第一批以明确 config 固定 encoding。
- 使用可替换 Protocol + id/version/config。
- Token 模式使用 `tiktoken==0.14.0`；Character 使用 Python code point。

### 14.5 Preview

- 完整统计。
- 默认 20 个 Chunk。
- offset/limit。
- 明确未持久化。

### 14.6 Explorer / Detail

- 正式功能，不是 Preview 附属。
- 分页浏览 persisted Chunk。
- Detail 直读 DB。
- Source context、复制、相邻 Chunk、Overlap 来源可观察。
- 不新增表/模块。

### 14.7 Source Traceability

- Document-global Unicode code point offsets。
- 半开区间。
- SourceSpan: document_id/block_id/page_no/char_start/char_end/chunk_char_start/chunk_char_end；TXT page_no=null。
- 双坐标：Document-global + Chunk-local。
- 禁止 Block-local 直接冒充 global。
- 原文片段与 Chunk 对应片段必须逐字符完全一致。
- 插入分隔符不生成 Source Span。
- Overlap 共享原文区间，不产生新来源。
- `exact` / `non_contiguous` / `unavailable` 三态。
- 非连续情况不伪造单一连续范围。

### 14.8 Overlap Semantics

- `overlap` 是配置目标，不是硬性保证。
- Fixed 有明确窗口重叠；Recursive 受 Separator/结构约束影响。
- 实际 Overlap 从共享 Source Spans 派生。
- 不新增 Overlap 表或重复文本。
- 相邻 Chunk 仅在相同 `chunk_set_id + document_id` 内查找。
- `shared_source_ranges` 仅同 Document 求交。
- Document 首尾返回明确边界状态。

### 14.9 v1.0.1 Freeze

v1.0.1 的 Source Span 内容完全相等规则继续有效，并已被本版继承。

### 14.10 v1.1.0 Revision — Provider / Length / Page

本版新增：

- Native（Fixed）与 LangChain（Fixed/Recursive）Provider。
- LlamaIndex 仅 Adapter Contract，不引入依赖。
- Character / Token 双长度单位。
- Tokenizer Adapter 与 `tiktoken==0.14.0`。
- `rag_chunk_sets` 的 Provider、Adapter、length unit、tokenizer config 字段。
- B3 `rag_document_pages` 前置与 Chunk→Block→Page 追溯。
- `ChunkingAdapter`/`CanonicalChunk` 契约。
- Provider/algorithm Registry。
- 依赖版本与 License 记录。
- Chunk Inspection UI 必须新建/扩展，不使用不存在的 `RagStageView`。
- B3 → M2 门禁：B3 未完成不得以 Mock 进入正式 Run。

### 14.11 v1.2.0 Final B3 Amendment

本版新增：

- Source Job 持久化事务与幂等契约。
- DocumentSet 生命周期与 `parse_run_id` 唯一约束。
- Source Job Retry 不创建新 DocumentSet。
- 新 Parsing Run 不覆盖旧 DocumentSet。
- ChunkSet 必须绑定确定 DocumentSet。
- Page Separator 边界测试矩阵。
- Execution Outcome / Parsing Outcome / Data Readiness 分离。
- Execution succeeded 不自动等于 DocumentSet ready。
- Partial Data Readiness 门禁。
- B3 实施顺序调整为 A–G。

版本决策依据：

- [ADR-0001](../decisions/0001-chunking-providers-tokenizer-and-pages.md)
- [B3 Parser Design](rag-lab-m1-b-b3-parser-design.md)
- [B3 → M2 Implementation Contract](rag-lab-b3-m2-implementation-contract.md)

---

## 15. 依赖与版本建议

| 依赖 | 建议 | 用途 | 状态 |
|---|---|---|---|
| `langchain-text-splitters` | `1.2.0` | LangChain Fixed/Recursive | 需批准，未安装 |
| `langchain-core` | `>=1.4.7,<2`，锁定实际版本 | transitive | 需随 text-splitters 锁定 |
| `tiktoken` | `0.14.0` | Token length unit | 需批准，未安装 |
| `pymupdf` | `1.28.2` candidate | B3 PDF Parser | AGPLv3/商业许可未决 |
| `llama-index` | 不引入 | LlamaIndex contract only | 明确不引入 |

说明：

- `langchain-text-splitters` 当前 PyPI 版本 1.2.0，MIT License，要求 Python >=3.11,<4，依赖 `langchain-core`。
- `tiktoken` 当前 PyPI 版本 0.14.0，MIT License；实际 encoding 由 Tokenizer config 固定。
- PyMuPDF 只在 Owner 批准 AGPL/商业许可后进入 B3。
- 不安装完整 `langchain` 包；只使用 text-splitters。
- 不将 LangChain/Tokenizer 版本与 Embedding Provider 绑定。

参考：

- [langchain-text-splitters on PyPI](https://pypi.org/project/langchain-text-splitters/)
- [tiktoken on PyPI](https://pypi.org/project/tiktoken/)
- [PyMuPDF licensing](https://pymupdf.io/licensing)

---

## 16. 未决实现决策

1. M2 Tokenizer 默认 encoding：`cl100k_base` 或 `o200k_base`。
2. LangChain/tiktoken 精确锁定版本与依赖审批。
3. PyMuPDF 正式依赖许可证决策（属于 B3）。
4. M1-B 实际 Block/Page 类型可用范围，特别是 Table/Figure/Code。
5. Preflight 阈值/页数/超时。
6. Parser API 具体路由/分页参数。
7. M2 实现排期：必须等 B3 完成并通过门禁。

---

## 17. 状态

- M2 Design: **REVISED — v1.2.0，等待最终架构审查**
- M2 Implementation: **PARTIAL — Native Fixed + Character core committed（`4d64ba9`）；LangChain / Token / Persistence / Preview / Worker pending**
- M1-B B1: **COMPLETE / FROZEN**
- M1-B B2: **IMPLEMENTED / COMMITTED（`bf7f4dc`）；core PASS WITH WARNINGS**
- M1-B B3–B5: **PARTIAL — A1/A2 DocumentPage foundation + TXT Preflight/Parser implemented；PDF/Worker/Persistence pending**
- Code/Schema/Migration: **2026-11-30 设计轮未修改；后续 M2 Core Phase 1 以 `4d64ba9` 为准**
- Commit / Push: **M2 Core Phase 1 已提交（`4d64ba9`）；本设计文档纳入 RAG Documentation 提交**
