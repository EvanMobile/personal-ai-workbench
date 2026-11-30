# RAG Lab B2 Dataset / Source 正式验收记录

**日期：** 2026-12-01
**状态：** B2 Dataset / Source 核心 `PASS WITH WARNINGS`；M1-B 整体 `NOT READY`；B3 完整施工 `NOT READY`
**权威边界：** 本记录是 B2 子阶段验收记录，不替代 M1-B 或 B3 验收，不替代 Owner 最终决定。
**相关：** [PROJECT_CONTEXT.md](../../PROJECT_CONTEXT.md)、[文档索引](../README.md)、B2 只读审计报告（本地 `reports/` 文件，不纳入 Git）

## 1. 验收背景与范围

B2 范围是 Dataset / Source 数据管理：Dataset 与 Source 模型、PostgreSQL 持久化、Dataset/Source API、Source 文件上传与本地存储、SHA256、去重、异常补偿、FE 与测试。

本轮不是 B3 Parser 验收，也不是 M1-B 整体验收。B2 核心通过不代表 Parser、Page/Block、Backup/Restore 源文件覆盖或 M1-B 完成。

## 2. 验收结论

- **B2 Dataset / Source 核心：PASS WITH WARNINGS。**
- **M1-B 整体：NOT READY。**
- **B3 完整施工授权：NOT READY。**

两者不得合并表述。

## 3. 已通过能力

| 能力 | 证据 |
|---|---|
| Dataset Domain Model | `services/api/app/modules/rag/models.py:49-73`；`rag_datasets` 实际存在 |
| Source Domain Model | `models.py:76-136`；唯一约束/FK/CHECK；`rag_sources` 实际存在 |
| PostgreSQL Persistence | Migration `8e66bec94618`；只读查询确认表、约束、索引 |
| Dataset API | `services/api/app/api/v1/rag/datasets.py:25-64` |
| Source Upload API | `datasets.py:67-99`；201 created / 200 duplicate |
| Source 文件上传与存储 | `services/api/app/modules/rag/services/sources.py:80-177`；`storage.py:33-163` |
| SHA256 / size 一致性 | 实际 2 个 Source 的 DB 值与文件 `shasum -a 256`、`stat` 一致 |
| 上传去重 | 同 Dataset 同 SHA256 返回既有 Source；DB `UNIQUE(dataset_id, sha256)` |
| 异常补偿 | DB/存储失败回滚并清理；历史测试覆盖 |
| FE Dataset / Source | `apps/web/src/views/rag/RagDatasetsView.tsx`、`RagDatasetView.tsx`；真实 API |
| i18n 基础检查 | `pnpm check:i18n` 5/5 通过 |

**实际数据证据（2026-12-01 只读查询）：**

```text
rag_datasets:        2（均 draft）
rag_sources:         2（均 stored / not_started）
rag_document_sets:   0
rag_documents:       0
rag_document_blocks: 0
```

两个 Source 文件位于 `services/api/.data/rag-storage/datasets/.../sources/`，size/SHA256 与 DB 完全一致。

## 4. 测试与验证证据分级

- **本轮实际执行：** Git 状态、PostgreSQL 只读查询、文件 size/SHA256、`pnpm check:i18n`、代码与文档审查。
- **历史记录：** 完整后端测试 **269 passed**（2026-11-30 状态快照）；不是本轮重新执行结果。
- **本轮未执行：** 后端 pytest、前端 `pnpm build`、Backup/Restore 演练、B3 Parser 验收、`/permissions` UI。
- **未实现：** B3 Parser、Page/Page persistence、Parsing Worker、Inspection UI、Verified Source Snapshot。

## 5. 保留警告

### W1 — Backup / Restore

RAG Source 文件当前未进入 `scripts/backup.sh` / `restore.sh` 的覆盖范围；实际存储根为 `services/api/.data/rag-storage`，备份脚本只覆盖 DB 与 `.data/uploads`。因此只恢复数据库会得到“Source 行存在、文件缺失”的不可解析状态。

后续必须完成 Source 文件备份、恢复、DB↔文件一致性验证，以及真实 Backup → Restore → SHA256 演练。该事项是 M1-B/B3 验收门禁。

### W2 — PDF / TXT / MD 范围

Owner 已确认 PDF/TXT/MD 均为正式产品能力。当前 B2 只接受 PDF/TXT，MD 被拒绝；B3 Design 仍需补充 MD Parser 契约。不得删除 MD 产品要求。

### W3 — 测试/验证覆盖

本记录不把历史 269 passed 写成本轮结果；本轮未重新执行后端测试、Build 或 Backup/Restore。UI 弹窗与浏览器截图未重新验证。

### W4 — 其他技术债务

并发重复上传缺少专门测试、Source 列表无分页、Dataset 状态生命周期未实现、SourceDTO 未暴露 parser 字段、Source 崩溃窗口/orphan scan、错误码/环境变量命名不一致等，按 P2/P3 记录，不扩大本轮范围。

## 6. M1-B 未关闭事项

- B3 Parser 未实现/未验收。
- B3-A 事务、Page Schema、`parse_run_id` 唯一约束、Verified Snapshot 未完成。
- Backup/Restore 未覆盖 RAG Source 文件。
- MD 支持未进入 B2/B3。
- PyMuPDF License 未决。
- M06 ParsingFacade 尚未实现。
- 完整 M1-B 测试与真实 Parse 验收未执行。
- M2 Chunking 未开始。

## 7. B3 前置条件

1. M03 `DocumentSetService` 支持 Shared UoW（`commit=False`）。
2. M03 clean-session 策略兼容 M05 pending objects。
3. 建立 `rag_document_pages` Schema。
4. 建立 Block → Page 外键关系。
5. 建立 `UNIQUE(parse_run_id) WHERE parse_run_id IS NOT NULL`。
6. 设计并实现 Verified Source Snapshot API。
7. M06 ParsingFacade 与 B3 Worker 编排。
8. PyMuPDF License Gate（PDF Parser）。

## 8. 后续建议

1. Owner/GPT 确认 B2 验收记录与警告处置。
2. 先补 B2 MD Source 接收与 Backup Source 覆盖。
3. 按 B3-A 完成 Shared UoW、Page/Block、Parse Run 唯一性、Verified Snapshot。
4. B3-C 优先 TXT；MD 在 B2-MD 后；PDF 在 License Gate 后。
5. B3 验收通过后才启动 M2。

**本记录不表示 M1-B 或 B3 已通过。**
