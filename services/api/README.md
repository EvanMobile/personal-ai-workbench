# Personal AI Workbench API

FastAPI 服务 + PostgreSQL，承载 P1.M1 的 Capture、Digest、Draft、Publish、Dossier、Page，跨业务共享的 Visual Artifact Service，以及 RAG Lab 的 Dataset/Source 管理、Execution Runtime 和 RAG Dossier API。

## 环境要求

- Python 3.15.2（`pyproject.toml` 约束 `>=3.15,<3.16`）
- PostgreSQL 17（本地 Homebrew 安装）
- 依赖：FastAPI、Pydantic、SQLAlchemy 2.x、Alembic、psycopg 3、Pillow、Langfuse Python SDK `5.2.0`

## 本地运行

从仓库根目录推荐使用统一脚本：

```bash
./scripts/workbench.sh start     # 启动 PostgreSQL / API / RAG Worker / Web
./scripts/workbench.sh status
./scripts/workbench.sh stop      # 停止 Worker / API / Web（PostgreSQL 保留）
./scripts/workbench.sh stop --all
```

手动运行：

```bash
cd services/api
python3.15 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
cp .env.example .env             # 按需修改 DATABASE_URL
alembic upgrade head
uvicorn app.main:app --reload
```

默认监听 `http://127.0.0.1:8000`。Swagger UI：`/docs`；健康检查：`/health`、`/health/ready`。

## 配置

`services/api/.env` 被 Git 忽略，参考 `.env.example`：

| 变量 | 说明 |
|---|---|
| `DATABASE_URL` | PostgreSQL 连接串，默认 `postgresql+psycopg://127.0.0.1:5432/workbench` |
| `LLM_PROVIDER` | `mock`（默认）或 `openai`；真实 Provider 默认禁止 |
| `LLM_MODEL` | 模型标识；Mock 默认 `mock-digest-v1`，不在业务代码硬编码 |
| `ALLOW_REAL_LLM` | 默认 `false`；首次真实调用须 Owner 授权 |
| `WORKBENCH_DATA_DIR` | 上传文件、Artifact、RAG 数据根目录，默认 `.data` |
| `MAX_UPLOAD_BYTES` | Personal Knowledge 文本上传大小上限，默认 2 MB |
| `WORKBENCH_RAG_STORAGE_DIR` | RAG Source 存储根，默认 `.data/rag-storage` |
| `RAG_MAX_SOURCE_BYTES` | RAG Source 单文件上限，默认 200 MB |
| `LANGFUSE_PUBLIC_KEY` | 可选；未配置时 Observability 为 no-op |
| `LANGFUSE_SECRET_KEY` | 可选；与 Public Key 同时配置后启用 SDK |
| `LANGFUSE_BASE_URL` | Langfuse Web 地址，默认 `http://localhost:3000` |
| `WORKBENCH_ENV` | Trace Environment，默认 `local` |

## Observability（Langfuse，按需）

Langfuse 是独立、按需启动的观测服务，不是 API 启动依赖。服务与 Docker/Colima 生命周期说明见 [infra/langfuse/README.md](../../infra/langfuse/README.md)；Phase 1 验收记录见 [Langfuse Observability Phase 1](../../docs/implementation/langfuse-observability-phase-1.md)。

- SDK 封装：`app/core/observability.py`，使用 `langfuse==5.2.0`；未配置或上报失败时 fail-open。
- Trace Smoke Test：`scripts/langfuse_smoke_test.py`；它使用独立 Trace，不伪造 M05 Run。
- 不将文档全文、用户隐私内容或完整 Chunk 默认发送到 Langfuse。
- Workbench 启动和普通业务执行不依赖 Docker、Colima 或 Langfuse。

## Infrastructure Control（按需）

`/api/v1/infrastructure/status` 返回 Colima、Docker、Compose、Langfuse Health 与当前操作状态；`/api/v1/infrastructure/actions/{start|stop|restart}` 创建异步生命周期操作。Backend Host Executor 只执行固定 argv 命令，不接收任意 Shell。

Stop 前会检查所有运行中容器是否属于 `paw-langfuse`；Docker 不可用、`docker ps`/`inspect` 失败或其他工作负载存在时返回 blocked，不关闭 Colima。Colima 停止必须明确确认 `Stopped`，查询失败或 Profile 缺失不算成功。当前使用 `default` Colima Profile，不迁移或重建数据卷。详见 [Infrastructure Control v1](../../docs/implementation/infrastructure-control-v1.md)。

## 主要 API

### Capture

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/v1/ingestion/captures` | 文本或 URL；持久化 Raw Content，不触发 Digest |
| POST | `/api/v1/ingestion/captures/files` | 上传 UTF-8 文本类文件（txt/md/csv/json/log/yaml/yml） |
| GET | `/api/v1/ingestion/captures/{id}` | Capture 记录 |
| GET | `/api/v1/ingestion/raw-contents` | Raw Content 列表 |

URL 输入只保存原值并标记 `needs_fetch`，P1.M1 不抓取外部网页。

### Knowledge

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/v1/knowledge/raw-contents/{id}/digest` | 生成 Card Draft（默认 Mock Provider） |
| GET | `/api/v1/knowledge/drafts` `/drafts/{id}` | 查看 Draft |
| POST | `/api/v1/knowledge/drafts/{id}/revisions` | 人工触发修订，不自动发布 |
| POST | `/api/v1/knowledge/drafts/{id}/publish` | **人工确认发布**，生成 Asset 与 Artifact |
| GET | `/api/v1/knowledge/assets` `/assets/{id}` | 已发布 Card |
| PATCH | `/api/v1/knowledge/assets/{id}` | 分类、标签、归档、归入 Dossier |
| GET | `/api/v1/knowledge/stats` | 计数 |

### 来源追溯（Provider provenance）

Draft、Knowledge Asset、Draft Revision 与 Artifact 均返回以下字段：

| 字段 | 说明 |
|---|---|
| `provider` | 实际执行方：`mock` / `openai` / `unknown` |
| `model` | 具体模型标识；Mock 固定为 `mock-digest-v1` |
| `prompt_version` | Prompt 版本 |
| `processing_mode` | `rule_based` / `llm` / `unknown` |
| `is_mock` | `true` = 规则模拟；`false` = 真实 Provider；`null` = 历史来源未知 |

Mock 的 `Accuracy` 固定说明"未执行语义分析或外部事实核验"；Artifact 图片带 `MOCK` 徽标。

### Dossier / Page

`/api/v1/knowledge/dossiers`（列表、创建、详情、加/移 Card），
`/api/v1/knowledge/pages`（列表、从 Dossier 生成、详情、重新生成版本）。

### Visual Artifact

`/api/v1/artifacts`、`/{id}`、`/{id}/regenerate`、`/{id}/validate`、`/{id}/file`（PNG）。
Artifact 不是知识资产本身；生成失败不会使 Publish 失败，也不会返回 ready。

### Chat

`/api/v1/chat/conversations`、`/messages`、`/suggestions`。P1.M1 助手回复由本地规则生成，不调用外部模型。

## RAG Lab API（当前实现）

### Dataset / Source（B2）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/v1/rag/datasets` | Dataset 列表（limit 1–100） |
| POST | `/api/v1/rag/datasets` | 创建 Dataset |
| GET | `/api/v1/rag/datasets/{dataset_id}` | Dataset 详情 + Source 列表 |
| POST | `/api/v1/rag/datasets/{dataset_id}/sources` | 上传 PDF/TXT Source；201 新建 / 200 重复 |

- 当前 Source 仅支持 `.pdf` / `.txt`；MD 是正式产品要求，但 **B2 尚未接收**。
- Source 按 `(dataset_id, sha256)` 去重；`storage_key` 全局唯一。
- 文件存储在 `WORKBENCH_RAG_STORAGE_DIR`（默认 `.data/rag-storage`），不提交 Git。
- Source 保存 `upload_status` / `parse_status`；上传成功不等于解析成功。

### RAG Dossier / Execution

| 方法 | 路径 | 说明 |
|---|---|---|
| GET/POST | `/api/v1/rag/dossiers` | RAG Dossier 列表 / 创建 |
| GET | `/api/v1/rag/dossiers/{dossier_id}` | Dossier 详情与执行读模型 |
| POST | `/api/v1/rag/dossiers/{dossier_id}/runs` | 启动 Dossier Run（需 `Idempotency-Key`） |
| GET | `/api/v1/rag/runs/{run_id}` | Run 详情 / Step / Job / Attempt |
| GET | `/api/v1/rag/runs/{run_id}/events` | Runtime 事件分页 |
| POST | `/api/v1/rag/runs/{run_id}/cancel` | 请求取消 |
| GET | `/api/v1/rag/runtime/worker` | Worker 就绪快照 |

M05 是唯一 Execution Runtime；API 不创建第二套任务系统。B3 Parser 与 Page/Block 解析持久化尚未实现，RAG Dataset Run/Parse 尚未接入。

## 数据库迁移

```bash
alembic upgrade head          # 应用迁移
alembic current               # 当前版本
alembic revision --autogenerate -m "message"
```

所有 Schema 变更必须由 Alembic 管理；不要手工建表。Migration 执行须经 Owner 授权。

## 测试

```bash
cd services/api
.venv/bin/pytest -q
```

测试使用独立 PostgreSQL 数据库 `workbench_test`，通过 Alembic 建库；不使用 SQLite 替身，不调用真实外部 Provider。测试 fixture 会重建 `workbench_test` schema；不得将测试指向开发库 `workbench`。

## 当前实现边界

- Personal Knowledge Capture 只支持文本、URL（不抓取）与 UTF-8 文本类文件；PDF/Word/图片/视频未实现。
- RAG Source 当前支持 PDF/TXT 上传、存储、SHA256、去重；MD 尚未接收；B3 Parser、Page/Block、Parsing Worker 尚未实现。
- URL 不抓取。
- LLM 使用确定性 Mock；真实 Provider 受双重开关保护且尚未实现调用。
- 无 Redis、无独立向量数据库、无 pgvector 实现、无 RBAC。
- Backup/Restore 尚未覆盖 `.data/rag-storage` 的 Source 文件；不能用于 RAG Source 的完整恢复。详见 [B2 验收记录](../../docs/implementation/rag-lab-b2-dataset-source-closeout.md)。
- Langfuse Observability 是可选旁路，不是 API 启动或业务成功的依赖；当前仅完成 SDK 基础接入与独立 Smoke Trace，未接入真实 M05 Run 关联。
- 详细文档入口：[docs/README.md](../../docs/README.md)。
