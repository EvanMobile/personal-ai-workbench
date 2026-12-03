# Personal Knowledge Schema Foundation — Implementation Record

**Date:** 2026-12-03
**Status:** `IMPLEMENTED (CODE) / MIGRATION PREPARED — NOT APPLIED / DB VERIFICATION PENDING`

本记录对应 Final Schema Design 与 M0 Audit 的工程落地。设计基线：

- `reports/PAW-PERSONAL-KNOWLEDGE-FINAL-SCHEMA-DESIGN.md`
- `reports/PAW-PERSONAL-KNOWLEDGE-M0-AUDIT-RESULT.md`
- `reports/PAW-PERSONAL-KNOWLEDGE-SCHEMA-FOUNDATION-IMPLEMENTATION-PLAN.md`

## 1. 状态边界

| 项 | 状态 |
|---|---|
| ORM Models | Implemented |
| Alembic Migration 文件（sf01–sf04） | Implemented（未执行） |
| DossierResource / PageVersion / ProcessingResult / Artifact Owner 代码 | Implemented |
| Frontend Page-centric WorkSession + Page JSON 编辑器 | Implemented |
| 目标数据库 `workbench` Migration upgrade | **Blocked**：等待 Owner 单独授权 |
| `workbench_test` DB tests | **Blocked**：等待测试库授权 |
| SF-07 Legacy Cleanup | **Deferred**：兼容期保留旧字段/表 |
| Page 发布工作流 | Deferred |
| ProcessingResult 生产接线 | **Deferred**：当前唯一生产 Handler `dossier_rollup` 不产出 Page content；未伪造接线 |
| Page 独立创建 | Implemented（API `dossier_id` 可选，创建空 Page） |
| Dossier 多类型资源列表 | Implemented（Card/Page 可打开；RawContent/Artifact 显示真实状态，无内容读取伪装） |

## 2. Schema / Migration

Migration 链（未应用）：

```text
8e66bec94618 (current workbench)
  → b3a2d7c41e09 (RAG B3 A2, repository head)
  → sf01_dossier_resources
  → sf02_page_version
  → sf03_processing
  → sf04_artifact_owner
```

- SF-01：`dossier_resources` exclusive-arc、partial UNIQUE、FK、索引。
- SF-02：`pages.current_version_id/deleted_at`；PageVersion `origin/origin_dossier_id/created_by/note/base_version_id`；唯一约束；同 Page current/base 复合 FK；`page_version_assets(position)`；PageVersion/Asset 不可变触发器。
- SF-03：`processing_results`、`page_version_sources`；Run/Job 复合 FK；`result_type=page_content`；不可变触发器。
- SF-04：`artifacts.asset_id/page_id` owner FK（SET NULL）与 CHECK；旧 target 字段保留。

**未执行 `alembic upgrade`。** 当前 `workbench` 仍在 `8e66bec94618`；应用代码在 Migration 应用前不应视为可运行。

## 3. Backend

- `DossierResource` Model + Service + API（list / attach / detach / delete Dossier）。
- Page API：`POST /knowledge/pages/{id}/versions`（`base_version_id` 409）、Page 软删除、`current_version_id`。
- ProcessingResult：M05-atomic helper `finish_job_with_results`（`finish_job(commit=False)` + `processing_results` 同事务）、只读查询 API。
- Artifact Owner：`asset_id/page_id` 写入与查询；旧 target 兼容。
- M05 未新增 Runtime；RAG Dataset/Source 未并入 DossierResource。

## 4. Frontend

- WorkSession v3：`pageId` 去重；Dossier/Collection 浏览不建 Session；Page 打开创建/恢复 Session。
- 两个入口：Global Page Collection 与 Dossier Page 资源链接统一 `openPageWorkSession`。
- Page JSON 内容编辑器：内存 Draft、Save/Discard、Dirty 注册；Close 确认 Save & Close / Discard & Close / Cancel。
- 旧 v2 Dossier Session 不迁移（只保留 fixedView）。
- 未重做视觉系统；Draft 不写 localStorage/IndexedDB。

## 5. Verification

- `pnpm build`：PASS。
- `pnpm check:i18n` 5/5；`check:rag-i18n` 3/3；`check:chat-commands` 3/3；`check:rag-polling` 3/3；infrastructure rules 13/13。
- Backend `import app.main`、`py_compile`：PASS。
- `alembic heads`：`sf04_artifact_owner`（offline revision graph check）。
- **未执行 DB migration、DB tests、API 集成测试**（授权未提供）。
- **未验证**：Migration 对真实 PostgreSQL 的 upgrade/downgrade、约束/触发器、Page Save 409、ProcessingResult 事务、Artifact SET NULL、WorkSession 浏览器交互。

## 6. Legacy / Cleanup

兼容期保留：

- `pages.dossier_id`、`pages.current_version`
- `page_versions.source_asset_ids`
- `artifacts.target_type/target_id`
- `dossier_assets`

SF-07 清理未执行；需在代码完全切换、Migration 验证后单独授权。

## 7. Risks

- 当前 `workbench` 未升级；应用代码引用新表/列，Migration 前不保证运行。
- `b3a2d7c41e09` 尚未应用，新 Migration 必须以其为 down_revision。
- PageVersionAsset 当前按 Asset 去重并以 position 表达顺序；重复 Asset 的遗留语义需在后续数据审计确认（M0 数据为空）。
- WorkSession Close 仅覆盖 Page 编辑 Draft；Job 运行状态仍由 Execution Lifecycle 管理，未与 Session 强绑定。
