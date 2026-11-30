# Langfuse Observability（Phase 1）

## 1. 概述

Langfuse 是 Personal AI Workbench 的**独立 Observability 服务**，用于查看 Trace、Span 与实验观测信息。它不是 Workbench 的业务执行运行时：M05 仍然唯一负责 Run / Step / Job / Attempt 状态，Langfuse 上报失败不会改变业务结果。

本目录提供独立部署配置、生命周期脚本和 Phase 1 使用说明。Langfuse 按需启动，不进入 Workbench 的默认启动流程。Phase 1 的验收范围、限制和未验证事项见 [Langfuse Observability Phase 1 验收归档](../../docs/implementation/langfuse-observability-phase-1.md)。

Workbench 的 [Infrastructure Control v1](../../docs/implementation/infrastructure-control-v1.md) 通过 Backend Host Executor 管理当前 Colima `default` Profile 与 `paw-langfuse` Compose Stack；不迁移 Profile 或数据卷。

## 2. 部署组件与镜像版本

Compose 固定以下版本，不使用浮动 `latest`：

| 服务 | 镜像 |
|---|---|
| Langfuse Web | `docker.langfuse.com/langfuse/langfuse:4.90.0` |
| Langfuse Worker | `docker.langfuse.com/langfuse/langfuse-worker:4.90.0` |
| Langfuse AI Gateway | `docker.langfuse.com/langfuse/ai-gateway:4.90.0` |
| ClickHouse | `docker.io/clickhouse/clickhouse-server:26.3.62.3` |
| MinIO | `cgr.dev/chainguard/minio@sha256:fdbc0d5b977a24ad86a8525f49c6bec64fe869742f92b9009957e67f80729ae4` |
| Redis | `docker.io/redis:7.4.5` |
| Postgres | `docker.io/postgres:17.12` |

AI Gateway 容器包含在部署中且健康，但 Phase 1 没有配置 gateway service key/JWT；`/ready` 返回 503 属于预期状态，Trace 接收不依赖 AI Gateway。

## 3. 独立部署结构

- Compose project：`paw-langfuse`
- Network：`paw-langfuse-network`
- 容器：
  - `paw-langfuse-web`
  - `paw-langfuse-worker`
  - `paw-langfuse-ai-gateway`
  - `paw-langfuse-clickhouse`
  - `paw-langfuse-minio`
  - `paw-langfuse-redis`
  - `paw-langfuse-postgres`
- 独立命名卷：
  - `paw-langfuse-postgres-data`
  - `paw-langfuse-clickhouse-data`
  - `paw-langfuse-clickhouse-logs`
  - `paw-langfuse-minio-data`
  - `paw-langfuse-redis-data`

Postgres、ClickHouse、Redis 只在容器网络内通信，不发布 host port；Workbench 的 PostgreSQL 5432 不被复用。

### 本机端口

```text
Web UI:        127.0.0.1:3000
Health:        http://127.0.0.1:3000/api/public/health
Worker:        127.0.0.1:3030
AI Gateway:    127.0.0.1:3031
MinIO API:     127.0.0.1:19090
MinIO Console: 127.0.0.1:19091
```

所有服务日志使用 Docker `json-file`，配置为 `max-size=10m`、`max-file=3`。

## 4. 初始化与首次登录

```bash
cd infra/langfuse
cp .env.example .env
# 替换所有 CHANGEME 值；不要提交 .env
./langfuse.sh start
```

`LANGFUSE_INIT_*` 用于在全新数据卷上初始化：

- Organization：Personal AI Workbench
- Project：Personal AI Workbench
- 首个管理员：由 `.env` 中的 `LANGFUSE_INIT_USER_*` 决定
- Project API Keys：由 `.env` 初始化

首次登录后，建议在共享环境中修改初始密码。`.env` 权限应为 `600`，并由 Git 忽略；`.env.example` 只保留占位值。

## 5. 启动、停止、状态与日志

```bash
./langfuse.sh start
./langfuse.sh stop
./langfuse.sh status
./langfuse.sh logs [service]
./langfuse.sh restart
```

`stop` 使用 `compose stop`，**不会删除命名卷或 Langfuse 数据**。不要使用 `docker compose down -v`；`-v` 会删除持久化数据。

## 6. Python SDK 接入

Workbench API 使用当前 Python SDK，并在 `services/api/pyproject.toml` 精确锁定：

```text
langfuse==5.2.0
```

接入模块：

```text
services/api/app/core/observability.py
```

行为：

- 未配置 `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` 时为 no-op；
- 初始化、Span 创建、Span 更新、清理或 Flush 失败只记录日志，不改变业务结果；
- 不默认发送文档全文、用户隐私内容或完整 Chunk；
- SDK exporter 在后台批量发送；不要在业务热路径逐次调用 `flush()`；
- `flush()` / `shutdown()` 只用于明确的进程退出或 smoke test 边界。

使用当前 SDK API：`propagate_attributes`、`start_as_current_observation`、`flush`、`shutdown`。

## 7. 环境变量

SDK 读取：

```text
LANGFUSE_PUBLIC_KEY
LANGFUSE_SECRET_KEY
LANGFUSE_BASE_URL
WORKBENCH_ENV
```

Compose 读取独立 `.env` 中的数据库、Redis、MinIO、Langfuse 初始化和 S3 配置。所有密钥只存在于本地 `.env`，不写入代码或模板。

## 8. Smoke Test

在 `services/api` 目录运行：

```bash
cd services/api
LANGFUSE_PUBLIC_KEY=... \
LANGFUSE_SECRET_KEY=... \
LANGFUSE_BASE_URL=http://127.0.0.1:3000 \
WORKBENCH_ENV=local \
.venv/bin/python scripts/langfuse_smoke_test.py --require
```

Smoke Test 产生：

```text
Trace: workbench.observability.smoke_test
Span:  workbench.observability.smoke_test.custom_span
```

Metadata 仅包含应用标识、组件、scenario、开始/结束时间、耗时和状态。该 Smoke Test 是独立验证入口，不伪造 M05 Run。

## 9. M05 关联边界

未来业务执行可以把以下非敏感字段写入 Trace metadata：

```text
workbench_run_id
workbench_step_id
workbench_job_id
```

Langfuse Trace ID 是关联 ID，不是 Workbench Run ID；Langfuse Span 状态不是 M05 Job 状态。Langfuse 不参与 M05 的 claim、lease、retry、cancel 或 recovery。

## 10. 当前范围与后续规划

Phase 1 包含：

- 独立 Langfuse 部署；
- 独立 PostgreSQL / ClickHouse / Redis / MinIO 存储；
- Python SDK 基础接入；
- 真实 Smoke Trace。

当前不包含：LangChain/LangGraph、Chunking、Embedding、Vector Store、RAG UI 变更、M03/M05 Schema 变更或自研 Trace 存储。

后续 LangChain 集成可以复用同一 Langfuse SDK 边界，但不应替换 M05，也不应引入第二套业务状态存储。
