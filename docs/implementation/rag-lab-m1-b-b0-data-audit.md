# RAG Lab M1-B B0.2 Output Data Audit

**状态：READY WITH CONSTRAINTS**
**审计日期：2026-11-27（Asia/Shanghai）**
**审计对象：B0.2 Parser Spike 的真实输出与两份原始样本**
**审计性质：只读审计；未重新执行 Parser Spike，未修改 B1 Schema/Migration/Service。**

> 本报告只申明已有数据的证据强度。没有证据的字段或能力标记为 UNKNOWN / PARTIALLY VERIFIED，不根据 B1 IR 中存在字段反推 Parser 已经能提供。

---

## 1. 审计对象与文件完整性

### 1.1 输入文件

全部存在：

```text
/tmp/rag-lab-m1-b-b0/output/
├── corpus-manifest.md
├── txt-analysis.json
├── pdf-analysis.json
└── parser-spike-report.md

~/Downloads/三国演义.txt
~/Downloads/AI-Agents-in-Depth-zh-CN.pdf
```

### 1.2 哈希与大小

| 文件 | 大小 | SHA256 | 结论 |
|---|---:|---|---|
| `三国演义.txt` | 1,795,281 bytes | `48922aa73c07e0b9c6e23a9cf5cf61f1779dd33e11947a1eaac364f1c50f65c4` | 与 manifest / TXT JSON 一致 |
| `AI-Agents-in-Depth-zh-CN.pdf` | 10,302,719 bytes | `73e37bfbd4672f2a50e41fe83edef9ad2cd39176e6922f0eebc69469c87c9672` | 与 manifest / PDF JSON 一致 |
| `corpus-manifest.md` | 533 bytes | `c20219c1b6e8b046457f45a9379a92090bc57b853b31e4028e4d1e6d99df3dc9` | 存在 |
| `parser-spike-report.md` | 16,535 bytes | `b1b32342056648d69767a691ac53c1ff1af152117dfad6061a3f1932e476fe82` | 存在 |
| `pdf-analysis.json` | 462 KB | `fb6879ad76ce4d996a9ae611c722cf6680e7d7041f90b1b3a5c5fafe341f53e9` | 存在 |
| `txt-analysis.json` | 22 KB | `5e002d7ed9a745cf9d7d7b6d6cccb50fd5be434e7c168b8ec1910bc2ca55c9d5` | 存在 |

**完整性结论：PASS。** 四个输出文件和两份原始样本均存在；原始文件 hash 与 Spike 记录一致。

说明：

- 文件完整性通过 hash 复核，但 **没有重新运行 PyMuPDF 提取**。
- 本文所有解析结论均来自已有 JSON/报告与原始文件的只读核对。
- 报告 §13 的“B1 暂不具备进入条件”是 B0.2 当时的结论；后续 Owner 已按 B1 的缩小范围正式授权 B1。该历史结论不重新打开 B1，也不把 B0.2 当作 B1 的验收替代。

---

## 2. TXT 实际数据分析

### 2.1 编码与字符完整性

| 检查 | 证据 | 结论 |
|---|---|---|
| 编码 | `txt-analysis.json.encoding`：`utf-8`、`bom=false`、`decoded=true` | VERIFIED |
| 严格解码 | `hash_stable=true`；原始字节 SHA256 = decoded text SHA256 | VERIFIED |
| 文件字节数 | 1,795,281 bytes | VERIFIED |
| 字符数 | 608,315 Python `str` code points | VERIFIED |
| UTF-8 字节数 | 1,795,281 | VERIFIED；与文件大小一致 |
| BOM | 无 | VERIFIED |
| 乱码/替换 | strict UTF-8 解码成功；报告称无乱码 | VERIFIED（本样本） |
| 非 UTF-8 样本 | 未提供 | UNKNOWN |

### 2.2 换行、空行、特殊字符

证据：`txt-analysis.json` + 原始字节只读核对。

- 行数：3,612。
- CRLF：3,612 个。
- LF：3,612 个；没有 CR-only。
- 空行：2,046；非空行：1,566。
- 原始文本包含 240 个 Tab，首行样例包含 `\t`。
- 文本没有 BOM；没有进行 Unicode normalization 或空白折叠。

**关键发现：**

`txt-analysis.json` 的章节 offset 是基于 **保留 CRLF 的 decoded text**：

```text
raw decoded text length = 608,315
raw char_start=13 -> "第一回 宴桃园豪杰三结义 斩黄巾英雄首立功"
```

如果使用 Python `Path.read_text()` 的默认 universal-newline 行为：

```text
translated length = 604,703
delta = 3,612
120/120 chapter slices fail
```

因此：

- B3 TXT Adapter 必须使用原始字节 `decode("utf-8")` 或等价的 `newline=""` 读取。
- 不得默认使用会把 CRLF 变为 LF 的读取方式后再沿用现有 offset。
- 若选择 LF 规范化，必须重新计算全部 offset 并记录 canonicalization 版本。
- B1 Schema 当前没有 canonicalization 版本字段；可通过 `rag_documents.metadata` / DocumentSet parser_config 记录，但属于 B3 约束。

### 2.3 Canonical text 与 offset

- 定义：原始字节严格 UTF-8 解码后的完整字符串；不做规范化；Python `str` 索引；半开区间。
- `offset_index`：`Python str index over decoded text; no normalization`。
- 120 个章节标题 offset 全部可精确重放：

```text
chapter_offset_failures = []
```

- 章节起止范围是 Document-global offset；不是行号或字节偏移。
- 当前证据只支持 TXT 的章节级边界，不支持正文 Paragraph 边界。

### 2.4 Heading / Text Block 识别能力

| 类型 | 证据 | 结论 |
|---|---|---|
| Heading | 120 个 `第…回` 章节标题，规则命中；offset 精确 | VERIFIED（仅章节级） |
| Text | 正文存在；没有形成正式 Block 列表 | PARTIAL / UNKNOWN |
| Paragraph | Spike 没有为 TXT 定义段落切分 | UNKNOWN |
| Section | 没有二级/三级结构证据 | UNKNOWN |

结论：

- TXT 可以作为 B3 的最小输入格式。
- B3 必须明确章节 Heading 规则和正文 Block 切分规则。
- 不能因为 `ParsedBlock` 支持 `text`/`heading` 就声称 TXT 已产生完整 Paragraph IR。

---

## 3. PDF 实际数据分析

### 3.1 页数与解析页数

| 项目 | 值 | 证据 |
|---|---:|---|
| PDF 物理页数 | 325 | `page_count` |
| `pages` 数组长度 | 325 | `len(pages)=325` |
| 空文本页 | 0 | `empty_page_count=0` |
| 极短页 | 1 | page 272，20 chars |
| 加密 | 否 | `is_encrypted=false`, `needs_pass=false` |
| 文本层 | 存在 | 报告 §4.1；每页可提取文本 |
| 总字符数 | 429,983 | `full_text_char_count` |
| 全文字符串 hash | `8447d01c…` | `full_text_sha256` |

页 272 内容：

```text
title: 8.16 本章小结
text: 校准训练？
last line/page label: 264
```

它不是空白页，只是极短页。

### 3.2 物理页码与印刷页码

- 物理页：1–325。
- 检测到印刷页码/罗马页码：324 页。
- 物理页 1 没有印刷页码。
- 前置页使用 `i`–`vii`：物理页 2–8。
- 317 页的阿拉伯数字印刷页码与物理页号相差 **-8**。
- 例：物理 21 → 印刷 13；物理 325 → 印刷 317。
- `printed_page_label_offsets = [[-8, 317]]`。

结论：

**VERIFIED：物理 page_no 与 printed_page_label 必须分开存储。**

B1 Schema 的 `rag_document_blocks.page_no` 只能表达物理 page_no；`printed_page_label` 不在 Block 字段中，必须通过 Document metadata 或未来 Page 持久化表达。

### 3.3 页面文本质量

证据：`pdf-analysis.json.pages`、`block_samples`、报告 §4.2。

- 0 个空文本页。
- 1 个极短页（272，20 chars）。
- 中文提取正常；中英混排可读。
- 文本包含页眉、页脚、页码。
- 没有观察到扫描页；本 PDF 有文本层。
- 没有 OCR；没有图像语义。
- 页面文本包含重复页眉；例如页首章节标题重复出现。

风险：

- 当前 canonical text 包含页眉/页脚/页码；业务清洗会改变 offset。
- 页面文本质量结论只适用于这份 PDF，不外推到扫描件或异常 PDF。

### 3.4 字符偏移与页面范围

Spike 方法：

```text
每页 page.get_text("text")
页面文本之间用单个 "\n" 连接
形成 full_text
```

证据：

- `locator.located = 10,733`
- `exact = 10,733`
- `stripped_fallback = 0`
- `not_found = 0`
- `offset_verify_failures = []`
- 重复 block 文本值：155；用页内游标区分。

页面范围核对：

```text
sum(page.text_length) = 429,659
+ 324 page separators = 429,983
= full_text_char_count
```

因此页面 char range 可以按该固定拼接策略推导：

```text
page_start = cumulative previous lengths + page separators
page_end = page_start + page.text_length
```

但注意：

- `pdf-analysis.json.pages` 没有直接保存 `char_start` / `char_end`。
- 报告称记录了页面 offset，但 JSON 只提供 `text_length`；页面范围是**可由固定策略推导**，不是逐页显式字段证据。
- 因此 `ParsedPage.char_start/char_end` 对本 PDF 标记 **PARTIALLY VERIFIED**。

### 3.5 Block、顺序与 bbox

证据：`block_samples`、`block_order_diff_pages`。

- 原始 text block：10,733。
- 每个样本 block 有 `block_no`、`block_type=0`、`bbox`、`text`、`char_start/end`、`match_mode=exact`。
- bbox 来自 PyMuPDF block；是**页面局部坐标**，不是 Document-global。
- 33 个页面的原始 block 顺序与简单 top-left 排序不同。
- 原生 block 不等于业务 Paragraph；大量 block 为单行/少量行。
- 155 个重复文本值需要页码、顺序或上下文区分。

结论：

- `ParsedBlock.ordinal / text / char_start / char_end / page_no / bbox`：**PARTIALLY VERIFIED**。
- 原始 block 顺序不能直接当作最终语义阅读顺序。
- 业务 Paragraph / Heading 结构需要后处理。

### 3.6 Heading 证据

- 307 个 heading candidate。
- 基于字号 ≥ 11.5 的启发式。
- 样本包含封面、目录、章标题、二级/三级标题。
- 重复页眉会产生大量候选。

结论：

- `block_type="heading"` 不能由字号候选直接确认。
- `heading_path`：**UNKNOWN**；没有已确认的层级路径。
- `heading_level`：B1 IR 未定义，不评估。
- B3 可保留候选/证据，但必须把未验证结果标为 `heading` 候选或 `unknown`，不能伪造最终层级。

### 3.7 Code 证据

- 39 个页面有高比例等宽字体候选。
- 样本页 251 有连续 Python 风格代码，使用 Menlo 字体。
- 代码行常被拆成多个 block；有中英混排注释。
- 等宽字体也会出现在行内技术标识符中。

结论：

- 代码“有字体/位置信号”：PARTIAL。
- 原生 CodeBlock 边界：UNKNOWN。
- B3 不得仅凭 Menlo 字体或单个 block 标记正式 CodeBlock；必须后处理并记录证据。

### 3.8 Table 证据

- 全 325 页 `page.find_tables()`：0 个表格，0 个错误。
- 没有已确认真实表格页。

结论：

- **Table：UNKNOWN / 未验证。**
- 不能由 0 个表格推导“无表格能力”；也不能断言该 PDF 没有表格。
- B3 不得为满足 Schema 或 UI 伪造 Table Block。

### 3.9 Figure / Image 证据

- 真 raster image 页面：2 页（33、54）。
- 2 个 image figure，带 bbox。
- 72 页存在小型 inline image（多为 5×5 装饰/项目符号）。
- 109 页有 ≥50 个 drawing path；325 页都有 vector drawing。
- 150 页有 `图\d+` / `Figure` 文本，但包含正文引用，不等于 Figure。
- `get_text("blocks")` 的 `image_block_count=0`；图像位置需另行 `get_image_info()` / drawings。

结论：

- raster figure bbox：PARTIAL / VERIFIED for 2 pages.
- vector figure：UNKNOWN。
- Figure 语义/图像理解：UNKNOWN，不在范围。
- 不能把 inline image、drawing、caption 文本自动等同为业务 Figure。

### 3.10 页眉、页脚、页码与 canonicalization

- 页首重复章节标题。
- 页尾印刷页码。
- 当前 full_text 包含页眉、页脚、页码。
- 155 个重复 block 文本值。
- 业务正文清洗会改变 canonical text 和所有 offset。

结论：

- B3 必须先固定 canonicalization policy。
- 如果清洗页眉/页脚/页码，必须重新计算 Document/Block/Page offsets，并记录 policy/version。
- 当前 10,733 exact 只对当前“页面文本 + 单换行拼接”的 canonical text 成立。

---

## 4. Parser Contract 逐项验证矩阵

| IR 字段 | 状态 | 证据 / 说明 |
|---|---|---|
| `DocumentMetadata.title` | VERIFIED（PDF）/ UNKNOWN（TXT） | PDF metadata title；TXT 无文档 metadata |
| `author` | VERIFIED（PDF）/ UNKNOWN（TXT） | PDF `李博杰` |
| `creator` | VERIFIED（PDF）/ UNKNOWN（TXT） | `LaTeX via pandoc` |
| `producer` | VERIFIED（PDF）/ UNKNOWN（TXT） | `xdvipdfmx` |
| `page_count` | VERIFIED（PDF 325）/ PARTIAL（TXT） | PDF 325；TXT 没有页概念，IR 要求 int，语义待 B3 定义 |
| `source_sha256` | VERIFIED | 原始文件 hash 与 JSON/manifest 一致 |
| `parser_id` | PARTIAL | Spike 使用 PyMuPDF 1.28.2，但 B0.2 没有生成最终 `ParsedDocument` 实例 |
| `parser_version` | PARTIAL | 同上；版本证据在报告/头文件 |
| `text_layer_present` | VERIFIED（PDF true）/ UNKNOWN（TXT） | PDF 文本层存在；TXT 的 IR 语义未定义 |
| `canonical_text_sha256` | VERIFIED（在明确策略下） | PDF full_text hash；TXT decoded hash |
| `canonical_text` | VERIFIED（策略绑定） | PDF 页面文本 + 单换行；TXT raw decoded CRLF |
| `ParsedPage.page_no` | VERIFIED | PDF 1–325 |
| `ParsedPage.printed_page_label` | VERIFIED | 324/325；i–vii + -8 偏移 |
| `ParsedPage.char_start/end` | PARTIALLY VERIFIED | 可由 text_length + 324 separators 推导；JSON 未逐页显式保存 |
| `ParsedBlock.ordinal` | VERIFIED | 10,733 个 block；block_no 顺序 |
| `ParsedBlock.block_type` | PARTIAL | 原始 block_type=0；heading/code/table/figure 是候选/未验证 |
| `ParsedBlock.text` | VERIFIED | 10,733/10,733 exact |
| `ParsedBlock.page_no` | VERIFIED | block_samples 有 page_no |
| `ParsedBlock.char_start/end` | VERIFIED | offset_verify_failures=[] |
| `ParsedBlock.heading_path` | UNKNOWN | 无确认层级路径；只有 heading candidate |
| `ParsedBlock.bbox` | VERIFIED（text block）/ PARTIAL（figure） | raw block bbox 存在；页面局部；image bbox 仅部分 |
| `ParsedBlock.metadata` | PARTIAL | 可放 font/raw block type/caption 等，但不是完整证据模型 |
| `warnings` | UNKNOWN | JSON 没有结构化 warnings；报告有失败/未验证叙述 |
| `ParserError` 无文本层 | UNKNOWN | 无扫描件/无文本层样本 |
| `ParserError` 加密/损坏 | UNKNOWN | 无样本；PDF 当前未加密 |
| `Parser` Protocol 具体实现 | 未实现 | B1 只定义契约；不在本审计范围 |

### 4.1 IR 数据边界结论

- `ParsedDocument` 结构能够承载 PDF/TXT 的文本、页面、block、offset、bbox、metadata。
- 但 **不是所有字段都有实际数据证据**：
  - `heading_path`、`warnings`、Table/Figure/Code 语义、异常 PDF 错误码均为 UNKNOWN。
  - `ParsedPage.char_start/end` 仅能按固定策略推导，没有逐页显式数据。
- B3 实现不得把字段存在当作数据已可提供。

---

## 5. B1 Schema 适配性结论

### 5.1 `rag_documents`

能保存：

- canonical `text`
- `char_count`
- `page_count`
- parser identity 可通过 `rag_document_sets.parser_id/version` / metadata 记录
- canonicalization / page manifest 可放在 `metadata` JSONB

不足 / 约束：

- 没有显式 `canonical_text_sha256` 字段；可放 `metadata`，但需要 B3 约定 key。
- 没有显式 page 表；`ParsedPage` 的 `printed_page_label`、`char_start/end` 不能直接落表，只能放 `rag_documents.metadata` 或未来单独迁移。
- **不得声称 B1 Schema 已完整表达 Page。**

结论：**PARTIALLY VERIFIED**。

### 5.2 `rag_document_blocks`

能保存：

- `block_type`
- `text`
- `page_no`（物理页）
- `char_start/char_end`（Document-global）
- `bbox`（JSON；需 B3 定义为页面局部 PDF points）
- `heading_path`（JSON；可为空）
- `metadata`（字体、raw block type、caption、confidence 等）

不足 / 约束：

- 没有 `heading_level`；B1 IR 也没有该字段。若未来需要层级，必须另立设计。
- 没有 `printed_page_label`；只能放 Page/Document metadata。
- `block_type` 的 Table/Figure/Code 只有在真实证据下才可写；B0.2 不足以支持。
- 不允许通过 metadata 伪造结构确定性。

结论：**PARTIALLY VERIFIED**，足以承载 text/heading candidates/raw evidence，不足以宣称完整 Table/Figure 语义。

### 5.3 Page 持久化

B1 没有 Page 表。

可选兼容方案（B3 约束，不修改 Schema）：

```json
{
  "pages": [
    {
      "page_no": 1,
      "printed_page_label": null,
      "char_start": 0,
      "char_end": 52
    }
  ]
}
```

存放于 `rag_documents.metadata`。

需要 B3 明确：

- key 名称与版本；
- char range 是否基于当前 canonical text；
- printed label 可空；
- 清洗策略变化时整份 metadata 重新生成。

如果后续需要独立 Page 查询/索引，应作为新设计/迁移决策，不在本审计中修改 Schema。

### 5.4 Source

`rag_sources` 已具备 B2 所需字段：

- `storage_key`
- `media_type`
- `size_bytes`
- `sha256`
- `upload_status`
- `parse_status`
- `page_count`
- `metadata`

B0.2 未审计真实上传/存储流程；该部分属于 B2，不由 Spike 数据替代。

---

## 6. 已发现的问题与风险

| ID | 问题 | 严重性 | 证据 | 影响 |
|---|---|---|---|---|
| A1 | TXT 默认 `read_text` 会转换 CRLF，导致全部章节 offset 失效 | **High** | raw 608,315 / translated 604,703；120/120 chapter slices fail | B3 必须使用原始字节解码或 `newline=""`；否则 offset 契约失败 |
| A2 | Page char range 未在 JSON 逐页显式保存 | Medium | pages 只有 `text_length`；可由 sum + 324 separators 推导 | B3 必须自行生成 Page manifest，不能声称已有逐页字段 |
| A3 | Page / printed label 没有 B1 表 | Medium | Schema 无 Page 表；仅供 `rag_documents.metadata` | B3 需定义 metadata 形状；未来查询/索引需另立设计 |
| A4 | canonical text 包含页眉/页脚/页码 | **High** | 重复页眉、页尾页码、155 重复 block 文本 | 清洗后必须重算全部 offsets |
| A5 | Heading/Paragraph/Code 不是原生结构 | High | 307 字号候选；10,733 行级 block；39 页 code 候选 | B3 只能保留候选/证据，不能伪造最终结构 |
| A6 | Table 完全 UNVERIFIED | High | 325 页 find_tables=0 | 不得实现/宣称 Table 识别；不得伪造 Table Block |
| A7 | Figure 语义/vector figure 未验证 | High | 2 raster pages；72 inline；109 drawing-heavy；150 caption-like | 只能保留少量 raster bbox/caption 引用；不得宣称通用 Figure |
| A8 | 无文本层/加密/损坏样本 | High | 报告 §7 | B3 对应错误路径未验证；需要合成/真实异常样本 |
| A9 | `DocumentMetadata.page_count` 对 TXT 的语义未定义 | Medium | IR 要求 int；TXT 无页 | B3 需明确 0/1/其他约定；不修改 B1 Schema |
| A10 | warnings 无结构化证据 | Medium | JSON 无 warning 数组 | B3 必须定义 warning code；不能伪造已发生 warning |
| A11 | PyMuPDF 许可证未决策 | High | 报告 §1 | 不进入正式依赖；B3 Adapter 前必须决策 |
| A12 | `bbox` 坐标语义未在 B1 IR 明确 | Medium | 原始 bbox 为页面局部坐标 | B3 必须在 metadata/文档中固定坐标系 |

---

## 7. B2 输入约束

B2 可以开始的前提与约束：

1. **上传原始字节，不做文本规范化。**
   - TXT 文件 hash 必须对原始 bytes 计算。
   - 不得先用 universal newline 读取再计算 size/hash。
2. Source 必须保存：
   - `storage_key`
   - `media_type`
   - `size_bytes`
   - `sha256`
   - `original_filename`
3. TXT：
   - 声明/检测 UTF-8；
   - 记录 BOM 状态；
   - 不改变 CRLF；
   - 解析推迟到 B3。
4. PDF：
   - 记录 `application/pdf`；
   - 记录文件大小/hash；
   - 不解析页面；
   - 加密/损坏检测可以在 B2/B3 边界定义，但本 Spike 无异常样本。
5. Source `parse_status` 初始为 `not_started`；`page_count` 在 B2 可为 null，由 B3 写入。
6. 不得把 B0.2 的 `/tmp` JSON 直接登记为正式 Dataset/Source 行；必须在 B2 通过真实上传/存储流程建立。
7. 同一 Dataset 内按 SHA256 去重；不同 Dataset 可复用相同内容；storage_key 全局唯一。

---

## 8. B3 Parser 实施约束

1. **TXT Adapter**
   - 从原始 bytes `decode("utf-8")`，或使用 `newline=""`；
   - 保留 CRLF，或显式规范化并重算 offset；
   - 记录 canonicalization version；
   - 章节 heading 规则需要固定；
   - 正文 Block 切分规则尚未由 Spike 提供，必须另行定义。
2. **PDF Adapter**
   - 只支持已验证的文本层 PDF 路径；
   - canonical text 采用已定义的页面文本拼接策略，并记录版本；
   - 物理 `page_no` 与 `printed_page_label` 分开；
   - Page manifest 必须生成并持久化（建议 `rag_documents.metadata["pages"]`）；
   - 原始 block 必须保留 raw type/bbox/font 证据；
   - 不直接使用 native block 顺序作为最终阅读顺序；
   - 不宣称 Table / Figure / Code 完整语义；
   - 无文本层、加密、损坏、超页数必须有明确 ParserError；
   - 记录 PyMuPDF parser_id/version。
3. **Heading**
   - 307 个候选只是证据；最终 `heading_path` 为空或明确候选状态；
   - 不伪造层级。
4. **Table**
   - 未验证；B3 不得输出 Table Block，除非有独立真实表格证据。
5. **Figure**
   - 仅保留已确认真实 raster bbox/caption 引用；
   - 不把 inline image/drawing/caption 文本自动升级为 Figure；
   - 不做图像语义/OCR。
6. **Page metadata**
   - 需要 B3 明确定义 JSON 结构、版本和 offset 依据；
   - 如果清洗页眉/页脚/页码，必须重算全部 offset；
   - 现有 B1 Schema 不修改；如需独立 Page 表，另立设计/迁移决策。
7. **Warnings / Errors**
   - 需要定义实际 warning/error 映射；
   - 本 Spike 没有结构化 warnings 证据；
   - 无文本层/加密/损坏异常本轮 UNKNOWN，B3 必须补测试。
8. **License**
   - PyMuPDF 正式依赖前必须完成 AGPL/商业许可决策；
   - B3 不得因 Spike 可安装就默认批准依赖。

---

## 9. 最终结论

# READY WITH CONSTRAINTS

### B2

**可以进入 B2。**

B0.2 已提供：

- 两份真实文件的 hash、大小、格式、编码/页数证据；
- TXT/PDF 的文本质量与结构边界；
- 足够的存储/来源元数据输入。

B2 必须先遵守：

- 原始 bytes 保留；
- TXT 不默认转换 CRLF；
- 不解析、不伪造 Document/Block；
- 不把 Spike JSON 当正式 Dataset。

### B3

**可以进入 B3 的“文本层 PDF + TXT 基础路径”实现，但必须带约束。**

已验证：

- 文本层 PDF 文本、物理页号、原始 block、offset；
- TXT 编码/字符/章节 offset；
- bbox 来源（页面局部）。

未验证/不得宣称：

- Table；
- 通用 Figure 语义；
- 多栏阅读顺序；
- 无文本层/加密/损坏 PDF 错误路径；
- 完整 Heading 层级 / Paragraph 切分 / CodeBlock 边界；
- 结构化 warnings 的既有证据。

### 总体

**B2 READY；B3 READY WITH CONSTRAINTS；完整 M1-B 仍不 READY，需在 B3/B4 补齐上述异常/结构能力。**
本审计不构成 B2/B3 施工授权，不修改 Schema，不进入 B2。

---

## 10. 审计边界声明

- 只读审计；未重新运行 PyMuPDF。
- 未修改 B1 Schema、Migration、Service、Parser Contract。
- 未安装 PyMuPDF。
- 未实现 Parser Adapter。
- 未启动 Worker。
- 未上传或写入正式 Dataset/Source/Document/Block。
- 未进入 B2 或 M2。
- 未 Commit / Push。
