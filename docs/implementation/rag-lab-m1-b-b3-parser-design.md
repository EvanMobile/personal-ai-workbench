# RAG Lab M1-B B3 Parser — Design Revision

**Status：REVISED DESIGN / PENDING ARCHITECTURE REVIEW**  
**Version：1.2.0（Final M05/B3 Transaction & Idempotency Contract）**  
**Date：2026-11-30**  
**Scope：B3 Parser + PDF Page persistence + Parser Worker + Parser Inspection. 不包含 M2 Chunking 实现。**  
**Related decisions：[ADR-0001](../decisions/0001-chunking-providers-tokenizer-and-pages.md)**

> 本文件是基于当前实际代码、B0.2 数据审计、B1 冻结 Schema 与 M05 Runtime 的设计修订，不修改任何代码或数据库。

---

## 1. 设计目标

B3 的目标是让以下链路真实成立：

```text
Source file
  -> Parser Adapter
  -> DocumentSet
  -> Document
  -> DocumentPage
  -> DocumentBlock
  -> Parser Run / Evidence
```

B3 必须解决：

1. PDF/TXT 的 Preflight 与 Quality Gate。
2. TXT Parser。
3. PyMuPDF PDF Parser。
4. 每个 PDF 物理 Page 的持久化。
5. Document / Page / Block 的稳定关系。
6. Parser Worker 对 M05 Execution Runtime 的复用。
7. Parser 状态、警告、错误和可检查结果。
8. Parser Inspection UI 的数据基础。
9. 原始 PDF、提取文本、Block、图片/表格证据的来源关系。
10. PyMuPDF 依赖与许可证边界。

B3 不解决：

- Chunking 算法；
- Embedding / Vector Index / Retrieval；
- OCR / 通用图片语义；
- 复杂多栏阅读顺序；
- 通用 Table 结构识别；
- 第二套执行系统；
- 绕过 M03/M05/M06 边界的直接写库。

---

## 2. 模块边界

```text
M01 RAG API
  -> M06 ParsingFacade
     -> M03 Parser / DocumentSet / Document / Page / Block
     -> M05 Execution Runtime
```

| 模块 | B3 职责 |
|---|---|
| M01 | Parsing request、read API、错误映射；不解析文件 |
| M06 | Parser 用例编排、DocumentSet 生命周期、Run 启动、结果组合 |
| M03 | Parser Adapter、Canonical IR、Page/Document/Block 持久化、Source Span 基础 |
| M05 | Run/Step/Job/Attempt/Event/Worker/Lease/Retry/Cancel |
| M07 | 不参与 Parser |

强制边界：

- M01 不直接 import M03/M05 ORM。
- M06 不直接写 Page/Document/Block ORM。
- M03 不依赖 M05 Execution ORM。
- Parser Adapter 不写数据库、不创建 Run。
- 不允许 Parser 与 Chunking 共用一个“万能服务”。
- 不新建独立于 M05 的队列/Worker。

---

## 3. 当前 B1 Schema 兼容性审查

### 3.1 已有 B1 结构

当前实际存在：

```text
rag_sources
rag_document_sets
rag_documents
rag_document_blocks
```

已有稳定事实：

- `rag_documents.text` 是 canonical text。
- `rag_document_blocks.char_start/char_end` 是 Document-global 半开区间。
- `rag_document_blocks.page_no` 是可空物理页码。
- 所有 B1 冻结表当前不修改列类型或语义。

### 3.2 新 Page 表

新增：

```text
rag_document_pages
```

Page 表属于 M03，属于 B3 的必要 Schema 增量。

### 3.3 Page 与 Block 的单一事实来源

**决定：不新增 `page_id` 到 `rag_document_blocks` 作为第二份页码事实。**

原因：

- B1 已有 `page_no`。
- 再新增 `page_id` 会同时保留两个可独立写入的 Page 引用，容易产生双重事实。
- Page 以 `(document_id, page_no)` 天然唯一识别。
- TXT Block 的 `page_no` 为 null，不虚构物理 Page。

推荐关系：

```text
rag_document_pages:
  UNIQUE(document_id, page_no)

rag_document_blocks:
  (document_id, page_no)
    -> rag_document_pages(document_id, page_no)
  ON DELETE RESTRICT
  page_no 可为 null（TXT）
```

结果：

- PDF Block 通过现有 `page_no` 关联 Page。
- TXT Block `page_no = null`，没有 Page 行。
- 不需要新增 `page_id`。
- `page_no` 是唯一 Page 引用事实。
- 这是 B3 Migration 增量，不是修改 B1 列。

### 3.4 兼容性风险

- B1 冻结表已有 `page_no`，但当前没有 Page 表。
- 添加组合 FK 需要：
  1. 先创建 `rag_document_pages`；
  2. 再为 `rag_document_blocks` 增加 `(document_id, page_no)` FK；
  3. 若已有 Block 数据，必须在新增约束前完成 Page 回填与一致性校验；
  4. 当前工作区/数据库没有 Document/Block 业务行，施工时仍需以实际数据检查为准。
- 该 Schema 增量必须经过 Owner/架构审查，不能与 B3 功能实现一起静默变更。

---

## 4. `rag_document_pages` 设计

### 4.1 目的

`rag_document_pages` 表示**原始 PDF 物理页面**。

与 Personal Knowledge 的 `pages` 表完全无关：

```text
Personal Knowledge pages：阅读页面 / 业务 Page
rag_document_pages：PDF 物理页
```

两者不得复用表、类型或 UI 概念。

### 4.2 字段

```text
id                      String PK, rdpg_...
document_id             String FK -> rag_documents.id
page_no                 Integer, physical page number, 1-based
printed_page_label      String | null
width_pt                Numeric/Decimal | null
height_pt               Numeric/Decimal | null
rotation                Integer, 0 | 90 | 180 | 270
char_start              Integer
char_end                Integer
parse_status            String
warnings                JSONB
metadata                JSONB
created_at              Timestamp
```

### 4.3 字段语义

| 字段 | 语义 |
|---|---|
| `page_no` | PDF 物理页，1-based，严格连续覆盖 1..N |
| `printed_page_label` | 页面上显示的印刷页码，可为 null；不得替代物理页码 |
| `width_pt` / `height_pt` | 页面尺寸，PDF points；解析异常页可为 null |
| `rotation` | 页面旋转角度；只允许 0/90/180/270 |
| `char_start` / `char_end` | 该页在 Document canonical text 中的半开区间；空白页允许 start == end |
| `parse_status` | `succeeded` / `empty` / `no_text_layer` / `failed` |
| `warnings` | 页面级结构化 warning |
| `metadata` | 原始证据；不得存放第三方对象 |
| `created_at` | 页面记录创建时间 |

### 4.4 Page 状态

| 状态 | 含义 |
|---|---|
| `succeeded` | 页面成功提取文本 |
| `empty` | 页面可打开但没有文本内容；不是解析失败 |
| `no_text_layer` | 页面存在但没有可提取文本层 |
| `failed` | 页面解析本身失败 |

要求：

- 每个 PDF 物理页面必须有 Page 行。
- 空白页、无文本页、解析失败页都必须有行。
- 不允许因为页面为空或失败而漏掉 Page。
- Page 失败不能静默跳过；DocumentSet 必须反映 partial/failed。

### 4.5 约束

建议：

```text
PRIMARY KEY(id)
UNIQUE(document_id, page_no)
FOREIGN KEY(document_id) -> rag_documents(id) ON DELETE RESTRICT
CHECK(page_no >= 1)
CHECK(rotation IN (0, 90, 180, 270))
CHECK(char_start >= 0)
CHECK(char_end >= char_start)
CHECK(parse_status IN ('succeeded','empty','no_text_layer','failed'))
```

额外 Service 不变量：

- 同一 Document 的 Page 必须覆盖 `1..document.page_count`，每个物理页恰好一行。
- 页面 char ranges 不得超出 `document.char_count`。
- 页面范围之间允许存在页面连接符造成的 gap；不得伪造文本。
- 空页/无文本页的 `char_start == char_end`，位置由 canonicalization 策略决定。

---

## 5. Document / Page / Block 关系

### 5.1 关系

```text
Document 1 --- N Page
Document 1 --- N Block
Page     1 --- N Block
```

- 一个 PDF Document 必须有连续的物理 Page 行。
- 一个 Block 属于一个 Document，若为 PDF Block 则必须属于一个 Page。
- TXT Document 不创建 Page 行；TXT Block `page_no = null`。
- Page 是物理页事实；Document 是 canonical text 事实；Block 是结构/来源事实。

### 5.2 Block 约束

- PDF Block 的 `page_no` 必须存在且存在对应 Page 行。
- TXT Block 的 `page_no` 必须为 null。
- Block 的 `char_start/char_end` 必须完整落在所属 Page 的 canonical 范围内；不得覆盖页面分隔符。
- Block 不得跨 Page；解析器必须按页/结构切分。
- `document.text[block.char_start:block.char_end] == block.text` 继续成立。
- `bbox` 采用页面局部 PDF points；需要 Page 的尺寸/旋转信息解释。

### 5.3 Page 与 canonical text 坐标契约（冻结）

#### 5.3.1 统一坐标

所有 offset 必须使用：

```text
Python Unicode code point
半开区间 [start, end)
Document-global 坐标
```

Page、Block、Document 的字符范围必须能相互验证；不允许生成无法解释的 offset。

#### 5.3.2 PDF Page 文本拼接

PDF canonical text 按物理页顺序构造：

```text
canonical_text =
  page_1_text
  + PAGE_SEPARATOR
  + page_2_text
  + PAGE_SEPARATOR
  + ...
  + page_N_text
```

其中：

- `PAGE_SEPARATOR = "\n"`。
- 每个物理页之间恰好一个分隔符；最后一页后不追加。
- 空白页、无文本页、失败页也占一个物理页位置，但其 page text 为空。
- 页面文本先按固定 canonicalization 规则处理（换行、页眉页脚清洗、空白处理），再拼接。
- canonicalization version 必须写入 Document metadata。
- 若清洗策略变化，必须重新生成 DocumentSet/Document，不能沿用旧 offset。

#### 5.3.3 Page char_start / char_end

逐页构建：

```text
cursor = 0
for page in 1..N:
    page.char_start = cursor
    page_text = extracted_or_empty(page)
    page.char_end = page.char_start + len(page_text)
    append page_text to document.text
    cursor = page.char_end
    if page != N:
        append PAGE_SEPARATOR
        cursor += len(PAGE_SEPARATOR)
```

因此：

- `page.char_start/char_end` 只覆盖该页文本，不包含页面分隔符。
- 页面分隔符属于 Document，不属于 Page。
- Page 之间的 separator gap 不允许被任何 Block 或 Source Span 声称拥有。
- Page 范围必须单调、非重叠；空页允许 `start == end`。
- 所有 Page 的文本与 separator 必须完整拼成 `document.text`。

#### 5.3.4 空白页、无文本页、失败页

| 情况 | Page char range | 规则 |
|---|---|---|
| 空白页 | `start == end` | 保留 Page 行；无 Block；不伪造文本 |
| 无文本层页 | `start == end` | 保留 Page 行；warning；不伪造文本 |
| 解析失败页 | `start == end` | 保留 Page 行；error/warning；不生成 Block |
| 成功文本页 | `start <= end` | 可生成 Block；文本必须与 Document 切片一致 |

对于零长度页：

- `page.char_start == page.char_end` 是合法值。
- 该页不得生成任何 text Block。
- 该页仍参与物理页顺序与 Page 数量。
- 页面分隔符仍按 5.3.2 规则存在，不归该 Page。

#### 5.3.5 Block 与 Page

对每个 PDF Block：

```text
page.char_start <= block.char_start
block.char_end <= page.char_end
```

并满足：

```text
document.text[block.char_start:block.char_end] == block.text
```

- Block 不跨 Page。
- Block 不覆盖页面分隔符。
- Block 的 bbox 是页面局部坐标，不能改变字符 offset。
- 如果 parser 产生跨页 Block，必须按页拆分或标记失败，不得保留不可解释范围。

#### 5.3.6 TXT

TXT 不创建 Page：

- 没有 `rag_document_pages` 行。
- Block `page_no = null`。
- Block 仍使用 Document-global Unicode code point offset。
- 不得把行号、段落号或伪页号写入 Page。

#### 5.3.7 验证

必须可执行以下不变量：

```text
len(document.text) == document.char_count
page[1].char_start == 0
page[i].char_end <= page[i+1].char_start
page[N].char_end <= document.char_count
document.text[page.char_start:page.char_end] == page_text
document.text[block.char_start:block.char_end] == block.text
block range within one page range
page ranges + separator gaps reconstruct document.text
```

Page 文本是否需要单独持久化：

- 默认不保存重复 page text。
- 可由 `document.text[page.char_start:page.char_end]` 还原。
- 若需要保留 raw extracted text，应写入 Page metadata，并明确不是 canonical text 的第二事实来源。

---

## 6. Parser Preflight / Quality Gate

### 6.1 目的

在创建/提交 Document 内容前，确认源文件是否可解析，以及解析结果是否具有基本可用性。

Preflight 不属于 M2 Chunking；属于 B3 Parser 生命周期。

### 6.2 Preflight 检查

```text
Source exists / storage hash verified
File type / suffix / magic
File size / page limit
PDF opens
Encrypted / password-protected
PDF has extractable text layer
Page count
Per-page text presence
TXT byte decoding
TXT NUL / invalid encoding
```

### 6.3 Quality Gate

Quality Gate 输出：

```text
ready
partial
failed
```

建议检查：

- 至少一个有效文本页；
- 空白页数量；
- 无文本层页面数量；
- 提取字符数量是否为 0；
- 页面异常数量；
- TXT 是否可严格 UTF-8 解码；
- 是否存在不可解释的 offset/结构错误。

门禁原则：

- 不把“0 字符”自动当作成功。
- 不把“无文本层”静默当作空文档。
- 不因个别页面失败丢弃整本 PDF；但必须记录 Page failed 和 DocumentSet partial。
- 阈值必须是配置项，不得在 UI 中伪造通过。
- 具体阈值（例如空页比例）需在 B3 实施前由 Owner 以真实样本校准。

### 6.4 Preflight 失败

- 记录 Source `parse_status`、错误码、错误详情。
- 不创建可被 M2 使用的 ready DocumentSet。
- Page 失败不会伪造成空文本页。
- UI 必须显示失败原因和可重试状态。

---

## 7. TXT Parser

### 7.1 输入

- 原始 bytes
- `SourceInput`
- 编码配置；默认 UTF-8

### 7.2 解码与规范化

- 必须从原始 bytes 解码，不能默认使用会转换换行的通用读取方式。
- 默认严格 UTF-8；非法字节必须失败（`TEXT_ENCODING_ERROR`）。
- 记录 BOM 处理策略。
- 保留 CRLF，或显式规范化并重算全部 offset。
- canonicalization version 必须写入 metadata。

### 7.3 Page

TXT 不创建 `rag_document_pages`。

- `document.page_count` 可为 null 或明确约定值；不得伪造物理页。
- Block `page_no = null`。
- 不生成 Page 行，不把行号当物理页。

### 7.4 Block

首批基础策略：

- 空行分段；
- 行/段落作为 `text` Block；
- 章节标题作为 `heading` 候选，但必须保留证据状态；
- 无法确认的 heading/table/figure 使用 `unknown`/`text`，不得伪造。

所有 Block：

```text
char_start/char_end = Document-global
document.text[start:end] == block.text
ordinal 严格递增
```

---

## 8. PYMuPDF PDF Parser

### 8.1 依赖

候选：

```text
pymupdf==1.28.2
```

但 PyMuPDF 是 **AGPLv3 或商业许可**，不得在 Owner 明确许可前加入正式依赖。

### 8.2 打开与异常

必须显式处理：

- `PDF_ENCRYPTED`
- `PDF_CORRUPT`
- `PDF_NO_TEXT_LAYER`
- `PDF_PAGE_LIMIT_EXCEEDED`
- `PARSER_TIMEOUT`
- 页面级异常

不得把异常 PDF 解析成成功的空文档。

### 8.3 每页处理

对每个物理页：

1. 创建 Page 行（无论文本是否存在）。
2. 提取文本。
3. 记录 bbox、字体/raw block type 等证据到 Block metadata。
4. 计算该页在 canonical text 的 char range。
5. 空页/无文本层页记录对应状态。
6. 页面失败也保留 Page 行与 warning/error。
7. 不得因页面失败改变物理页编号。

### 8.4 文本与顺序

- 物理页顺序是 Page 事实。
- 不把 PyMuPDF native block 顺序直接当作最终阅读顺序。
- 可使用原生 block 作为证据；最终 Block 必须按页面内可解释顺序输出。
- 多栏、复杂阅读顺序在 B3 初始版本中不得声称已解决。

### 8.5 Block 类型

B0.2 证据约束：

- Table：未验证，不得伪造。
- Figure：只有可靠 raster bbox/caption 证据时才保留引用。
- Code：只作为候选/证据，不能无证据升级。
- Heading：只保留候选和 heading_path；不伪造层级。

---

## 9. 原始来源关系

### 9.1 链路

```text
rag_sources（原始字节 + SHA256 + storage_key）
  -> rag_document_sets（解析配置/身份）
    -> rag_documents（canonical text）
      -> rag_document_pages（PDF 物理页）
        -> rag_document_blocks（Block 文本/结构/bbox）
```

### 9.2 图片

B3 初始设计不新增独立图片表。

若 Parser 能可靠提供图片证据：

- 在 Block `metadata` 中记录：
  - source xref / page_no
  - bbox
  - caption（若有）
  - image kind / confidence/evidence
- 不把 inline image、drawing、caption 自动升级为 Figure。
- 图片二进制若未来需要持久化，应由 B4 Artifact/Storage 设计处理；B3 不伪造图片文件记录。

### 9.3 表格

- 只有真实 Table 结构证据才允许 `block_type=table`。
- 无 cells/真实结构时：
  - 使用 `text`/`unknown`；
  - 记录 warning；
  - 不得伪造 Table 或 cells。
- 表格 metadata 必须包含 page_no、bbox、raw evidence；不新增独立 table 表。

### 9.4 PDF 原始文件

- Source 仍保存原始文件字节。
- Page/Document/Block 只保存提取结果与来源证据。
- 不复制整份 PDF 到每个 Page/Block。

---

## 10. Parser Worker 与 M05 Runtime

### 10.1 复用 M05

不新建执行系统。复用：

```text
ExecutionRun
ExecutionStep
ExecutionJob
ExecutionJobAttempt
ExecutionEvent
Worker / Lease / Heartbeat / Retry / Cancel / Recovery
```

### 10.2 冻结执行模型

```text
pipeline   = "dataset"
stage      = "parsing"
scope_type = "rag_dataset"
scope_id   = dataset_id
kind       = "parsing"
```

冻结粒度：

```text
Dataset-level Parsing Run
  └── one Parsing Step: parse_sources
        ├── Job: parse_source:<source_id_1>
        ├── Job: parse_source:<source_id_2>
        └── Job: parse_source:<source_id_n>
```

规则：

- 一个 Parsing Run 对应一个 Dataset。
- 一个 Parsing Step 聚合该 Dataset 的所有 Source Job。
- **每个 Source 独立 Job**。
- 每个 Job：
  - `job_key = "parse_source:" + source_id`
  - `kind = "parse_source"`
  - payload 只包含 `source_id`、`dataset_id`、`document_set_id` 等 ID，不包含文件全文。
- `DocumentSet` 是 Dataset 级解析身份；所有 Source Job 写入同一 building DocumentSet。
- 初期全局并发限制固定为 **1**。
  - 当前单个 Worker 进程内部串行 claim/执行，天然并发 1。
  - 多个 Worker 进程仍可并发 claim；数据库 lease/fencing 允许这种并发。
  - B3 初期采用部署约束：**只启动一个 RAG Worker 实例**。
  - 该约束必须记录在部署说明、运行配置和验收中。
  - 本阶段不新增全局并发控制系统。
- 后续如需更高并发，只能调整 Worker 数量/并发配置，不改变 Run/Step/Job 语义。

- B3 不允许调用多次独立 `create_job` 来拼装完整 Source Job 集合；必须使用 M05 Runtime Enhancement。

### 10.2.1 M05 Runtime Enhancement（B3 实施前置条件）

**当前 M05 尚未实现该能力；B3 不得假定已存在。**

新增通用 M05 Service：

```python
create_run_with_step_jobs(
    session,
    *,
    run_metadata,
    step_metadata,
    jobs: Sequence[JobSpec],
    ...
) -> RunCreationResult
```

`JobSpec`：

```python
@dataclass(frozen=True)
class JobSpec:
    job_key: str
    kind: str
    payload: dict[str, Any]
    max_attempts: int = 3
```

要求：

- Run + Step + 全部 Jobs 在同一个数据库事务内创建。
- 任一 Job 创建失败，整体 rollback。
- `job_key` 集合内唯一。
- Worker 只能在 commit 后 claim。
- 保留 `create_run_with_step_job` 供现有 Dossier 单 Job Runtime 使用。
- 不新增第二套 Runtime、队列或表。
- 不通过多次独立 `create_job` 创建 B3 的完整 Job 集合。

#### creation_fingerprint

同一 `idempotency_key` 必须校验完整 `creation_fingerprint`：

```python
creation_fingerprint = SHA256(canonical_json({
    "run": {
        "scope_type": ...,
        "scope_id": ...,
        "pipeline": ...,
        "stage": ...,
        "config_snapshot": ...,
        "config_hash": ...,
        "fingerprint": ...,
        "parent_run_id": ...,
        "app_git_sha": ...
    },
    "step": {
        "step_key": ...,
        "ordinal": ...
    },
    "jobs": [
        {
            "job_key": ...,
            "kind": ...,
            "payload": ...,
            "max_attempts": ...
        },
        ...
    ]
}))
```

Canonical JSON：

- key 排序；
- 紧凑分隔符；
- UTF-8；
- 禁止 Python `repr`；
- JobSpec 按 `job_key` 排序；
- 不包含时间戳、Worker ID、临时路径或随机量。

Canonical JSON 类型规范：

- 仅支持 JSON-native 类型：
  - null
  - boolean
  - string
  - finite number / integer
  - array
  - object（key 必须为 string）
- 不支持的类型直接拒绝，不得自动 `str()`、`repr()` 或默认对象序列化：
  - `bytes`
  - `datetime`
  - `Decimal`（除最终确认的 JSON number 规范化）
  - `Path`
  - `UUID`
  - `set`
  - ORM 对象
  - 自定义类实例
- 数字：
  - 禁止 `NaN`、`Infinity`、`-Infinity`；
  - 整数使用十进制；
  - 浮点数必须遵循确定的 canonical number 规则（建议 RFC 8785/JCS）；
  - 无法稳定表示的数值应拒绝，不得静默转字符串。
- Unicode 字符串：
  - UTF-8；
  - 禁止 lone surrogate；
  - 不做隐式 Unicode normalization；
  - 相同业务输入必须具有相同 code point 序列。
- null：
  - 使用 JSON literal `null`；
  - 不得与缺失字段、空字符串混同。
- 数组：
  - 保留顺序。
- 对象：
  - key 排序；
  - 禁止重复 key。
- 必须在不同 Python 进程、机器、locale 下产生相同字节。

存储：

```text
execution_runs.idempotency_payload_hash
```

实际字段审查：

- 类型：`String(64)`；
- 可空；
- CHECK：`idempotency_key IS NULL OR idempotency_payload_hash IS NOT NULL`；
- 现有唯一索引：`(scope_type, scope_id, idempotency_key) WHERE idempotency_key IS NOT NULL`；
- 当前单 Job Runtime 存储的是 canonical payload hash。

因此：

- 64 字符 SHA-256 hex 可安全存储 `creation_fingerprint`；
- 该字段应被视为**不透明 64 字符 hash**，不能根据字段名推断只用于 Job payload；
- 新 helper 使用完整 creation fingerprint；现有单 Job helper 继续使用原 payload hash；
- 不需要新增列或 Migration。

复用条件：

- 同一 scope + idempotency_key；
- creation_fingerprint 完全一致；
- 完整 Job key 集合存在且一致；
- 缺任一 Job、额外 Job、key 集合不同、payload/kind/max_attempts 不同 → 明确失败；
- 不允许只找到第一个 Job 就返回成功。

数据库级并发保障：

```text
execution_runs UNIQUE(scope_type, scope_id, idempotency_key)
  WHERE idempotency_key IS NOT NULL
```

并发创建：

1. 两个请求同时进入事务；
2. 数据库唯一约束只允许一个赢家；
3. 失败方必须 rollback；
4. 失败方按同 scope + idempotency_key 重新读取已有 Run；
5. 比较 creation_fingerprint；
6. 校验完整 Job key 集合；
7. 完全一致才返回已有完整集合；
8. 不一致 → `IdempotencyConflict` / `RunIncomplete`。

不允许：

- 只找到第一个 Job 就认为完整；
- 忽略额外 Job；
- 部分集合返回成功；
- 用自己的输入覆盖已有 Run。

现有唯一索引已足够；本轮不提出 Schema/Migration 变更。

空集合语义：

- M05 通用 API 对空 `jobs` **显式拒绝**（不允许创建无 Job Run）；
- B3 空 Dataset / 无可处理 Source 返回业务错误，不创建伪 Parsing Run；
- 空集合不得依赖隐式 `skipped/failed` 行为。

每个 Source Job 的成功/失败由 M05 `_refresh_step/_refresh_run` 聚合；不新增 finalizer job 或第二套状态机。

### 10.2.2 M05 / M03 Shared Unit of Work

采用 M06 `ParsingFacade` 作为应用层协调者：

```text
M06 ParsingFacade
  -> Shared Session / Unit of Work
      -> M05 create_run_with_step_jobs(..., commit=False)
      -> M03 DocumentSetService.create(..., parse_run_id=run.id, commit=False)
  -> one COMMIT
  -> M05 Worker can claim
```

要求：

- M05/M03 Service 支持外部 Session 或等价的 transaction-aware 接口。
- 共享事务中 Service 不得自行 `COMMIT`。
- Run、Step、Jobs、DocumentSet 同事务成功或全部 rollback。
- `DocumentSet.parse_run_id = Run.id` 在同一事务内建立。
- Worker 在 COMMIT 前不可 claim。
- M05 仍只管理 Execution；M03 仍只管理 DocumentSet；M06 只协调。
- 不采用“先创建 Run/Jobs，后创建 DocumentSet”的最终一致性方案。
- 如果未来出现无法共享 Session 的硬限制，必须另立设计，明确恢复、幂等和孤立资源处理；当前不存在该限制。

### 10.3 生命周期

```text
M06 ParsingFacade
  -> shared transaction:
       M05 create Run + Step + N Jobs (queued)
       M03 create DocumentSet (building, parse_run_id)
  -> COMMIT
  -> Worker claim (concurrency 1)
  -> Preflight
  -> per-source parse
  -> Document / Pages / Blocks
  -> counts/status
  -> Ready / Partial / Failed
```

### 10.4 状态与聚合

- Source `parse_status`：`queued` → `running` → `succeeded` / `partial` / `failed` / `cancelled`。
- DocumentSet：`building` → `ready` / `partial` / `failed`。
- Page：`succeeded` / `empty` / `no_text_layer` / `failed`。
- Run/Step/Job 使用 M05 既有状态，不新增第二套状态机。

Dataset Parsing Run 聚合规则：

| Source Job 结果 | Run / Step（Execution Outcome） | DocumentSet（Data Readiness） |
|---|---|---|
| 全部 succeeded | succeeded | 由数据就绪评估器计算：ready / partial / failed |
| 部分 succeeded + 部分 failed/partial | partial | partial / failed（按可用数据） |
| 全部 failed | failed | failed |
| 取消且无可用结果 | cancelled（按 M05） | failed / 不可供下游 |
| 取消但有可用结果 | cancelled / partial（按 M05 终态） | partial（不得 ready） |

补充规则：

- 单 Source 失败不得阻塞其他 Source Job。
- 单 Source 失败不取消整个 Step；其他可执行 Job 继续。
- Source 失败原因、错误码和 warning 必须可读。
- DocumentSet count 必须与实际 Document/Page/Block 行一致。
- **Execution succeeded 不等于 DocumentSet ready。**
- 即使全部 Source Job succeeded，也必须执行 Data Readiness 评估。
- 不允许把“全失败”汇总为 succeeded 或 ready。
- 不允许把“部分失败”汇总为 ready。
- 不允许把“无有效 Block/文本”的 Set 标记为 ready。
- Worker 并发为 1 时，Run 仍表示多个 Source 的聚合，不因串行执行而退化。

### 10.5 错误、重试与取消

- 单个 Source 失败：只影响该 Source Job；其他 Source Job 继续，Run 为 partial（或全失败时 failed）；DocumentSet 由数据就绪评估器决定。
- 每个 Source Job 独立重试，使用 M05 的 `max_attempts`/backoff/attempt history。
- 不允许因为一个 Source 的 retry 阻塞其他 Source 的独立处理。
- 重复执行必须幂等：同一 Run + Source Job 不能重复创建 DocumentSet/Document。
- 取消：`check_stop()` 在 Source/Page 边界检查；不得写出假 ready 结果。
- Graceful shutdown：复用 M05 abandon/requeue。
- 关键写入使用既有 Service 事务边界；不可把 Parser、Chunking、Embedding 生命周期揉在一起。

### 10.6 Partial DocumentSet → M2 门禁

| DocumentSet | M2 正式 Chunking |
|---|---|
| `ready` | 允许 |
| `partial` 且有可验证 Document/Block/Text | 允许，但 ChunkSet 必须为 `partial` |
| `partial` 但无可用/不可验证文本 | 禁止 |
| `failed` | 禁止 |
| `building` | 禁止 |
| 不存在 | 禁止 |

“可验证文本”要求：

- Document 存在且 `len(text) == char_count`。
- 至少一个 Block 满足 `document.text[start:end] == block.text`。
- Block 的 Page 关系（如为 PDF）可验证。
- 不含只由失败页/空页伪造的正文。

Partial 处理：

- Parser 必须保留失败 Source/Page 的错误与 warning。
- M2 只能 Chunk 可用且可验证的内容。
- 不可把失败页、无文本页或不可验证 Block 伪装成正常 text。
- ChunkSet 必须保存：
  - `status=partial`
  - warning
  - excluded Source/Document/Page/Block 的原因与 ID
  - 实际参与 Chunk 的 Document/Block 范围
- excluded 内容不得出现在 Chunk.text 或 Source Span 中。

### 10.7 Source Job 持久化与幂等

#### 事务边界

Parser 计算不持有长事务。建议：

```text
Job claimed
  -> read source bytes / parse outside DB write transaction
  -> validate ParsedDocument
  -> begin one persistence transaction
       lock/verify DocumentSet building
       check existing result for (document_set_id, source_id)
       insert Document + Pages + Blocks
       flush/commit
  -> recompute DocumentSet counts/readiness
  -> M05 finish job
```

要求：

- Document、Page、Block 必须在**同一个事务**内写入；不能先提交 Document 再独立提交 Page/Block。
- Parser 结果验证失败不得写任何行。
- Page/Block 任一写入失败必须整体 rollback。
- Job 的 M05 finish 必须发生在内容 commit 之后。
- 如果内容 commit 成功但 Worker 在 finish 前崩溃：
  - Lease Recovery 后 Job retry；
  - retry 必须通过唯一约束/已有结果识别为已持久化；
  - 不得再次插入 Document/Page/Block；
  - 可返回 `reused=true` 并正常 finish。
- 不允许用“先删后插”或“覆盖写入”实现重试。

#### 唯一归属与约束

每个 Source 在同一个 DocumentSet 内只能有一个解析结果：

```text
rag_documents:
  UNIQUE(document_set_id, source_id)     # 已有 B1 约束

rag_document_pages:
  UNIQUE(document_id, page_no)

rag_document_blocks:
  UNIQUE(document_id, ordinal)
```

M05 Job 唯一性：

```text
execution_jobs:
  UNIQUE(run_id, job_key)
  job_key = "parse_source:" + source_id
```

DocumentSet 与 Run 的唯一归属：

```text
rag_document_sets:
  UNIQUE(parse_run_id) WHERE parse_run_id IS NOT NULL
```

这是 B3 的必要 Schema 增量，用于保证一个正式 Parsing Run 不会创建第二个 DocumentSet。

#### 10.7.1 Parse Fingerprint

统一定义：

```python
parse_fingerprint = SHA256(canonical_json({
    "source_sha256": source.sha256,
    "parser_id": parser_id,
    "parser_version": parser_version,
    "parser_config_hash": parser_config_hash,
    "canonicalization_version": canonicalization_version,
}))
```

```python
parser_config_hash = SHA256(canonical_json(parser_config))
```

Canonical JSON 规则：

- key 排序；
- 紧凑分隔符；
- UTF-8；
- 禁止 Python `repr`；
- 不包含时间戳、Worker ID、随机量、文件路径、临时目录等运行时信息。
- 类型约束与 creation_fingerprint 共用：仅 JSON-native；拒绝 bytes/datetime/Decimal/Path/UUID/set/ORM/自定义对象；拒绝 NaN/Infinity；数组保序、对象 key 排序、Unicode 不做隐式 normalization。

存储位置：

```text
rag_documents.metadata["parse_fingerprint"]
rag_documents.metadata["canonicalization_version"]
rag_documents.metadata["parser_config_hash"]
```

说明：

- `rag_documents` 已有 `UNIQUE(document_set_id, source_id)`，每个 Source 在 Set 内只有一个 Document。
- 现有 `rag_document_sets.config_hash` 只覆盖 parser config，不能替代 per-source `parse_fingerprint`。
- `canonicalization_version` 必须是 Parser/Canonicalization 配置的稳定版本号。
- 同 Source 的 `parser_id`、`parser_version`、`parser_config_hash`、`canonicalization_version` 任一变化都会产生不同 fingerprint。

#### 10.7.2 幂等语义

Retry 条件：

```text
DocumentSet.status == building
AND Document exists for (document_set_id, source_id)
AND stored parse_fingerprint == computed parse_fingerprint
```

匹配：

- `reused=true`；
- 不重复写 Document/Page/Block；
- 不修改原有解析结果；
- Job 可正常 finish。

不匹配：

- 明确冲突失败；
- 不删除、不覆盖、不重写。

缺失 fingerprint：

- **fail closed**；
- 不推断为匹配；
- 不静默复用；
- 返回冲突，或要求新建 DocumentSet。

其他：

- 同一 Job retry 复用同一 DocumentSet、同一 Source 归属。
- 新 Parsing Run：新的 Run、新的 DocumentSet；同一 Source 可以产生新的 Document，但不得改动旧 DocumentSet。
- 新解析结果不能隐式覆盖旧 DocumentSet 的 Document/Page/Block。

#### 10.7.3 Lease / Fencing 与结果持久化

强制顺序：

```text
Parser 在数据库事务外执行
  -> 打开共享 Session
  -> M05 lock/verify current Job lease + Attempt fencing
  -> M03 verify DocumentSet building
  -> fingerprint 检查
  -> insert Document + Pages + Blocks
  -> M05 再次 verify lease/fencing
  -> one COMMIT
  -> M05 finish Job（独立事务）
```

M05 需要提供 transaction-aware 公共能力：

```text
lock_current_job_lease(session, job_id, lease_token, attempt_id)
assert_current_job_lease(session, job_id, lease_token, attempt_id)
```

当前 M05 只有私有 `_lock_current_job` / `_lock_current_attempt` 和后来的 `finish_job` 校验；上述**写前 Lease Guard 尚未实现**，属于 B3-P0 Runtime Enhancement。内部复用现有 Lease/Fencing 语义，不新增第二套执行权机制。

必须验证：

- Job.status == running；
- Job.lease_token == claimed lease_token；
- Job.lease_expires_at > now；
- Attempt.id == claim attempt_id；
- Attempt.status == running；
- Attempt.fencing_token == lease_token；
- Attempt 属于当前 Job。

规则：

- Parser 不需要也不得持有数据库写事务。
- 结果持久化事务先锁定并验证 Job/Attempt。
- 失去 Lease 的旧 Worker 不得写入 Document/Page/Block。
- DocumentSet 在同一事务内验证仍为 building。
- fingerprint 检查和内容写入在同一事务内。
- 写入前后均校验 lease/fencing；任一次失败 rollback。
- 不允许依赖后续 `finish_job` 失败来补救旧 Worker 的写入。
- M05 仍管理 Lease/Fencing；M03 只验证 DocumentSet 状态并持久化解剖结果；M06 负责调用顺序和 Session 边界。
- 内容 commit 后 Worker 崩溃，retry 通过 fingerprint 复用；不得重复写。
- `finish_job` 仍在内容 commit 后独立执行；内容事务不允许持有长事务。
- 若后续需要把 Job finish 与内容 commit 合并，必须另立 M05 Runtime 设计，不在本轮扩大范围。

#### 10.7.4 Source SHA256 输入完整性

Parser 实际读取的字节必须与 `rag_sources.sha256` 一致。

执行位置：

- 在 Parser Adapter 之前，由 M03 Source/Storage 层生成 **Verified Snapshot**：
  1. 打开 Source 最终文件；
  2. 读取到不可变私有 snapshot；
  3. 同时计算实际字节的 SHA256/size；
  4. 与 `Source.sha256` / `size_bytes` 比较；
  5. 不匹配 → `RAG_SOURCE_HASH_MISMATCH` / 明确失败；
  6. Parser 只读取该 snapshot，不再直接读取可变的最终路径。

必须保证：

- hash 与 Parser 实际读取的是同一份字节；
- 不允许“先验证最终文件，再另行读取一次”的 TOCTOU 模式；
- snapshot 在 Job 执行期间不被重写；
- 重试重新验证 Source；
- 验证失败不进入 Parser，不产生 Document/Page/Block。

Retry 复用完整性：

除 fingerprint 一致外，还必须确认：

- Document 存在；
- 该 Document 的 Page/Block 完整性符合预期；
- PDF Page 连续覆盖，TXT 无 Page；
- `document.text` / `char_count` / block offset 可验证；
- 任一结果缺失、数量异常、关系异常 → fail closed；
- 不得只凭 Document 存在就返回 reused。

#### 集成测试建议

- Worker 在内容 commit 后、Job finish 前崩溃 → retry 无重复 Document/Page/Block。
- Worker 在内容 commit 前崩溃 → retry 完整写入一次。
- Lease Recovery 后 retry 同一 Job → 唯一 Document。
- 同一 DocumentSet 内同一 Source 重复 Job → 第二 Job 幂等返回/不插入。
- 不同 Parsing Run 同一 Source → 两个 DocumentSet、两个独立 Document。
- 新 Run 不修改旧 DocumentSet。

### 10.8 DocumentSet 生命周期

#### 归属

```text
一个 Parsing Run
  -> 一个 Dataset
  -> 一个新 DocumentSet
```

- 一个正式 Parsing Run 创建一个新的 DocumentSet。
- 一个 DocumentSet 聚合该 Run 下所有 Source Job 的结果。
- Source Job Retry 不创建新 DocumentSet。
- 新 Parsing Run 不覆盖旧 DocumentSet。
- 旧 DocumentSet 保留为不可变历史。

#### 不可变性

DocumentSet 作为解析结果集合，必须满足：

- 内容（Document/Page/Block）只允许在 `building` 状态写入。
- 进入 `ready` / `partial` / `failed` 后不再接受内容写入。
- Source Job Retry 只能补充/确认该 Set 内尚未完成的结果；不得修改已终态 Set。
- 新结果写入必须创建新 DocumentSet，不能覆盖旧 Set。
- `DocumentSet` 的 `parse_run_id` 唯一，防止重试/编排重复创建 Set。

现有 B1 状态模型：

```text
building -> ready / partial / failed
terminal 不可逆
```

该模型足够支持不可变解析集合；最小必要调整仅为：

- `parse_run_id` 增加部分唯一索引。
- 新的 Page 表与 Block→Page 约束。
- 明确内容写入与终态的事务/状态门禁。

#### ChunkSet 引用

- M2 ChunkSet 必须引用确定的 `document_set_id`。
- 不允许只引用 `dataset_id` 或“最新 DocumentSet”隐式指针。
- 新 Parsing Run 产生新 Set；旧 ChunkSet 继续引用旧 Set。
- 因此 ChunkSet 必须绑定具体、不可变解析结果集合。

### 10.9 Execution / Parsing / Data Readiness 分离

必须区分三层结果：

| 层 | 含义 | 来源 |
|---|---|---|
| Execution Outcome | Job/Run 是否完成执行 | M05 Run/Step/Job/Attempt |
| Parsing Outcome | Parser 是否完成、是否报告错误/警告 | Parser/Page/Source 状态 |
| Data Readiness | DocumentSet 是否有可供 M2 使用的真实数据 | Document/Page/Block 验证 |

规则：

- **Execution succeeded 不代表 Data Readiness ready。**
- 所有 Source Job succeeded，也不能自动把 DocumentSet 标记为 ready。
- DocumentSet 的 ready/partial/failed 必须由数据就绪评估器计算，而不是由 M05 状态直接赋值。
- 数据就绪评估必须检查：
  - 至少一个 Document；
  - `len(text) == char_count`；
  - 至少一个可验证 Block；
  - Page/Block 关系可验证（PDF）；
  - 是否存在可用文本；
  - 失败/无文本/空白页是否已被排除并记录。
- Chunking 只读取 DocumentSet 的数据就绪状态，不读取 Run 的 succeeded 作为充分条件。

边界场景：

| 场景 | Execution | Parsing | Data Readiness | DocumentSet |
|---|---|---|---|---|
| PDF 正常打开但所有页面无文本层 | succeeded | completed with `no_text_layer` | 无可用文本 | `failed` |
| Parser 执行成功但没有有效 Block | succeeded | completed | 不可供 Chunking | `failed` |
| 部分 Source 失败，其他 Source 有可验证文本 | succeeded/partial | partial | 可用子集 | `partial` |
| Parser 成功但只有空白页面 | succeeded | completed | 无可用文本 | `failed` |

禁止：

- `execution=succeeded` → 自动 `ready`
- `parsing=completed` → 自动 `ready`
- 空 Block 集合 → `ready`
- 空白页 → 伪造 text Block
- 失败页 → 伪造可 Chunk 内容

---

## 11. Parser API

建议新增（设计，不实现）：

```http
POST /api/v1/rag/datasets/{dataset_id}/parsing/runs
GET  /api/v1/rag/runs/{run_id}
GET  /api/v1/rag/runs/{run_id}/events
GET  /api/v1/rag/document-sets/{document_set_id}
GET  /api/v1/rag/document-sets/{document_set_id}/documents
GET  /api/v1/rag/documents/{document_id}/pages
GET  /api/v1/rag/documents/{document_id}/blocks
GET  /api/v1/rag/documents/{document_id}/pages/{page_no}
```

规则：

- `POST parsing/runs` 必须验证 Dataset、Source 状态、Worker 可用性。
- Preview/只读接口不得写 DB。
- 返回 Page/Document/Block 的真实字段。
- 无效资源返回业务 404，不能导致整个 app 消失。
- 所有 UI 文案走 i18n。

---

## 12. Parser Inspection UI

当前没有 `RagStageView`；B3 需要新增或扩展 Dataset Detail 的 Parsing 区域，不假装已有组件。

建议结构：

```text
Dataset Detail
  └── Parsing
      ├── Source parse status
      ├── Run / RunTimeline / Events
      ├── DocumentSet summary
      ├── Documents
      │     ├── Pages
      │     └── Blocks
      ├── Warnings / Errors
      └── Source link / hash
```

Page 详情：

- physical page_no
- printed page label
- width/height/rotation
- char range
- parse status
- warnings
- block count
- 原始文件/页码来源

Block 详情：

- block_type
- text
- page_no
- char range
- bbox
- heading_path
- metadata 中的 raw evidence

要求：

- 空页、无文本页、失败页必须明确显示。
- 不把 Page 与 Personal Knowledge `pages` 混淆。
- 不显示未验证的 Table/Figure。
- 不硬编码中文；使用 `rag.*` i18n 键。

---

## 13. Schema 增量汇总

### 新增

```text
rag_document_pages
```

### 变更 / 新增约束

```text
rag_document_sets:
  add partial UNIQUE INDEX (parse_run_id)
    WHERE parse_run_id IS NOT NULL

rag_document_blocks:
  add composite FK (document_id, page_no)
    -> rag_document_pages(document_id, page_no)

rag_document_pages:
  UNIQUE(document_id, page_no)
```

### 已有约束复用

```text
rag_documents:
  UNIQUE(document_set_id, source_id)

rag_document_blocks:
  UNIQUE(document_id, ordinal)

execution_jobs:
  UNIQUE(run_id, job_key)
```

### 不修改

```text
rag_sources 既有字段语义
rag_document_sets 既有字段语义
rag_documents 既有字段语义
rag_document_blocks 既有列类型/语义
```

> `parse_run_id` 仍是逻辑 M05 引用，不新增 FK；只是增加唯一索引，保证一个 Run 不创建多个 DocumentSet。

### 明确不做

- 不新增 `page_id` 列。
- 不新增 `rag_pdf_pages` 第二套 Page 表。
- 不修改 B1 的 `page_no` 语义。
- 不修改 Personal Knowledge `pages`。
- 不执行 Migration（本轮）。

---

## 14. 依赖与许可证

| 依赖 | 候选 | 状态 |
|---|---|---|
| PyMuPDF | `pymupdf==1.28.2` | **许可证未决，不得安装** |
| Python | 3.15.x | 当前工程基线 |
| 其他 Parser 依赖 | 无 | 不引入 |

PyMuPDF 许可：

- AGPLv3 或商业许可。
- 若产品/服务不能接受 AGPL 源代码披露义务，必须取得商业许可。
- 在 Owner 明确许可前，B3 PDF Parser 不得进入正式实现或依赖安装。
- 不得因为本地 spike 成功就默认批准依赖。

Adapter 边界：

- `Parser` Protocol / M03 Parser Service 不依赖 PyMuPDF 类型。
- PyMuPDF 只能存在于具体 PDF Adapter 的实现内部。
- Adapter 输出必须是 Workbench `ParsedDocument` IR。
- 如果未来更换 PDF Parser，不得修改 M03 Page/Document/Block 契约。
- 在许可证门禁通过前，不得创建“临时 PyMuPDF 绑定”作为正式依赖。

参考：

- [PyMuPDF licensing](https://pymupdf.io/licensing)
- [PyMuPDF on PyPI](https://pypi.org/project/pymupdf/)

---

## 15. 测试与验收矩阵

### 15.1 Preflight

- 支持 PDF/TXT
- 空文件拒绝
- 损坏 PDF 拒绝
- 加密 PDF 明确错误
- 无文本层 PDF 明确错误/部分结果
- 超页数错误
- TXT 非 UTF-8 明确错误
- 页面级异常产生 Page 记录

### 15.2 PDF Page

- 每个物理页恰好一条 Page
- 空白页有 Page
- 无文本页有 Page 且状态正确
- 失败页有 Page 且状态/warning 正确
- Page page_no 连续 1..N
- Page char ranges 在 Document 内
- Block page_no 与 Page 一致
- Page size/rotation 正确
- Page 不生成伪文本
- Page 文本拼接严格遵守 PAGE_SEPARATOR 规则
- Page ranges + separator gaps 可重建 document.text
- 空白/无文本/失败页为零长度 Page range
- Block 完整落在单一 Page 范围内，不覆盖 separator
- Page/Block/Document offset 全部为 Unicode code point 半开区间

### 15.2.1 Page Separator 边界矩阵

必须覆盖：

1. 普通连续页面（每页都有文本）。
2. 单个空白页位于文本页之间。
3. 连续多个空白页。
4. 空白页与解析失败页相邻。
5. 最后一页为空。
6. 单页 PDF（有文本/空白）。
7. 首页为空、末页为空。

每个场景必须验证：

- `document.text` 可完全重建。
- Page ranges 单调、非重叠。
- Page range 不包含 separator。
- separator gaps 数量/位置与物理页顺序一致。
- 空白/失败页 `char_start == char_end`。
- separator 不属于 Page、Block、Source Span。
- 不存在无法解释的 offset。
- Block 完整落在单一 Page 范围内。

### 15.3 Document/Block

- `document.text[block.char_start:block.char_end] == block.text`
- Block ordinal 稳定递增
- Block 不跨 Page
- TXT Block `page_no = null`
- Table/Figure/Code 不伪造
- bbox 页面局部坐标有解释

### 15.4 Runtime

- Dataset-level Parsing Run、单 Step、每 Source 独立 Job
- 单 Source 失败不影响其他 Source
- 单 Source 独立 Retry，不重复创建 DocumentSet/Document
- Worker 并发 1 时仍正确聚合多 Source 状态
- Execution Outcome 与 Data Readiness 分离
- 全部 Source Job succeeded 但无有效文本 → DocumentSet failed
- 所有页面无文本层 → DocumentSet failed
- Parser 成功但无 Block → DocumentSet failed
- 部分 Source 失败、其他有可验证文本 → DocumentSet partial
- 仅空白页面 → DocumentSet failed
- Cancel、Retry、Graceful Shutdown
- Source/DocumentSet 状态一致
- 失败不产生 ready DocumentSet

### 15.4.1 Source Job 幂等 / 事务

- 内容 commit 后、Job finish 前崩溃 → retry 不重复 Document/Page/Block
- 内容 commit 前崩溃 → retry 完整写入一次
- Lease Recovery 后 retry → 唯一 Document
- 同一 DocumentSet 内同 Source 的重复 Job → 不插入第二个 Document
- 不同 Parsing Run 同 Source → 两个独立 DocumentSet/Document
- 新 Run 不修改旧 DocumentSet
- `UNIQUE(document_set_id, source_id)` 冲突时按幂等已有结果处理或明确失败，不覆盖
- `UNIQUE(document_id, page_no)` / `UNIQUE(document_id, ordinal)` 生效

### 15.4.1a Parse Fingerprint

- 相同 Source SHA256 + parser_id/version + parser_config_hash + canonicalization_version → fingerprint 相同。
- parser version 变化 → fingerprint 不同。
- parser config 变化 → fingerprint 不同。
- canonicalization version 变化 → fingerprint 不同。
- retry：fingerprint 完全匹配 → reused=true，不重写 Document/Page/Block。
- fingerprint 不匹配 → 明确冲突，不覆盖。
- metadata 缺失 parse_fingerprint → fail closed，不静默复用。
- 新 Parsing Run → 新 DocumentSet，不复用旧 Set。

### 15.4.2 DocumentSet 生命周期

- 一个 Parsing Run 只创建一个 DocumentSet
- Source Job Retry 不创建新 DocumentSet
- 新 Parsing Run 创建新 DocumentSet，不覆盖旧 Set
- terminal Set 不接受新 Document/Page/Block
- `parse_run_id` 唯一索引生效
- ChunkSet 只能引用具体 DocumentSet，不能只引用 Dataset

### 15.4.3 M05 / M03 Shared Unit of Work

- N Jobs 原子创建成功。
- 第 N 个 Job 创建失败 → Run/Step/0 Jobs 全部 rollback。
- Run + Step + N Jobs + DocumentSet 同一事务 commit。
- DocumentSet 创建失败 → Run/Step/Jobs 全部 rollback。
- Run/Step/Job 创建失败 → DocumentSet 不残留。
- Worker 在 commit 前 claim 不到任何 Job。
- 相同 idempotency key + 完整 creation_fingerprint → 返回同一 Run/Set/Job 集合。
- 相同幂等键但 Job payload/kind/max_attempts 不同 → `IdempotencyConflict`。
- 同 Job key 集合但定义不同 → 明确失败。
- 缺少任一 Job、额外 Job、空 Job 集合 → 明确失败。
- 并发相同创建请求 → 一套完整 Run/Step/Jobs/DocumentSet。
- `parse_run_id` 唯一索引生效。
- creation_fingerprint / parse_fingerprint canonical JSON 类型：
  - null/bool/string/int/finite number/array/object 正常；
  - bytes/datetime/Decimal/Path/UUID/set/ORM/自定义对象拒绝；
  - NaN/Infinity 拒绝；
  - 对象 key 排序，数组顺序保留；
  - Unicode 不做隐式 normalization；
  - 相同输入跨进程产生相同 hash。
- 同 idempotency key 但 Job payload/kind/max_attempts 不同 → 冲突。
- 同 Job key 集合但定义不同 → 冲突。
- 并发相同 creation 请求 → 一套完整集合。
- 空 Job 集合 → 显式拒绝。
- Worker commit 前不可 claim。
- DocumentSet 创建失败 → Run/Step/Jobs 不残留。
- Run/Job 创建失败 → DocumentSet 不残留。

### 15.4.4 Lease / Source Integrity

- Lease Token 失效时，Parser 结果持久化事务拒绝写入。
- Attempt 状态/fencing token 不匹配时拒绝写入。
- 旧 Worker 失去 Lease 后不能提交 Document/Page/Block。
- 写入前验证 DocumentSet 仍为 building。
- 写入前后任一 Lease 校验失败 → rollback。
- 不依赖 finish_job 失败补救。
- Source 实际字节 SHA256 与 `rag_sources.sha256` 不一致 → 拒绝解析。
- hash 校验与 Parser 读取使用同一 snapshot 字节。
- Source 文件在读取期间变化 → 拒绝，不生成结果。
- Retry fingerprint 匹配但 Page/Block 结果不完整 → fail closed，不复用。

### 15.5 UI

- Dataset Parsing 页面
- Source 状态
- Page 列表/详情
- Block 列表/详情
- Warning/Error
- 中英文 i18n
- `pnpm build`

---

## 16. 分阶段实施顺序

最终 B3 顺序：

0. **B3-P0 M05 Runtime Enhancement（实施前置条件）**
   - `create_run_with_step_jobs`
   - creation_fingerprint
   - transaction-aware lease guard / fencing assertion
   - Shared Session / transaction-aware M05 + M03 interfaces
   - M06 ParsingFacade Unit of Work
1. **B3-A Schema & Persistence Foundation**
   - `rag_document_pages`
   - Block → Page 组合 FK
   - `parse_run_id` 唯一约束
   - Verified Source Snapshot / SHA256 一致性
   - DocumentSet / Source Job 事务、Lease 与幂等契约
2. **B3-B Preflight / Quality Gate**
3. **B3-C TXT Parser**
4. **B3-D PDF Parser（等待 PyMuPDF License Gate）**
5. **B3-E M05 Parsing Worker**
   - Dataset-level Run
   - one Step
   - per-Source Job
   - Worker concurrency 1
6. **B3-F API / Inspection UI**
7. **B3-G Acceptance**
8. **M2 implementation**（必须等待 B3 通过）

理由：

- 先建立稳定持久化、唯一约束和事务边界；
- 再实现 Parser Adapter；
- 最后接入 Worker/API/UI。

---

## 17. 已冻结与待决事项

### 已冻结

- Dataset-level Parsing Run。
- 一个 Parsing Step。
- 每 Source 独立 Job。
- 初期 Worker 并发 1。
- Page/Block 使用 `(document_id,page_no)` 关联。
- B3 不持久化图片二进制，只保留 Source/Page/bbox/xref 等证据。
- Chunking 入口为 Dataset Detail。
- Partial DocumentSet 有可验证文本/Block 时允许 Chunking；否则禁止。
- 一个 Parsing Run 只创建一个 DocumentSet；`parse_run_id` 唯一。
- Source Job Retry 不创建新 DocumentSet；新 Run 不覆盖旧 Set。
- Source 结果在一个事务内写 Document/Page/Block；重试幂等。
- Execution Outcome / Parsing Outcome / Data Readiness 分离。
- Execution succeeded 不自动等于 DocumentSet ready。
- M05 `create_run_with_step_jobs` 是 B3 实施前置条件，当前尚未实现。
- B3 不得用多次独立 `create_job` 创建完整 Job 集合。
- M06 Shared Unit of Work 是 Parsing 启动事务边界。
- creation_fingerprint 覆盖 Run/Step/完整 JobSpec 集合。
- Parse fingerprint 由 source hash/parser id/version/config hash/canonicalization version 计算。
- Canonical JSON 仅接受 JSON-native 类型；不支持类型直接拒绝。
- Parser 实际读取字节必须与 Source.sha256 一致；使用不可变 Verified Snapshot。
- 结果持久化事务必须验证 Lease Token / Attempt / Fencing；旧 Worker 不得写入。
- 结果事务内验证 DocumentSet building，再写入 Document/Page/Block。
- 不得依赖后续 finish_job 失败补救 Lease 失效。
- Worker 初期全局并发 1 采用单 Worker 实例部署约束。
- TXT 不生成 Page。
- M05 是唯一 Execution Runtime。

### 仍待 Owner 决策

1. PyMuPDF AGPL/商业许可。
2. Preflight 质量阈值与具体页数/超时限制。
3. Page `width_pt/height_pt` 的 Numeric 精度。
4. Parser API 的具体路由/分页参数。
5. PyMuPDF 候选版本与 Python 3.15 平台验证结果。
