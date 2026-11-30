# Langfuse Observability Phase 1 验收归档

**日期：** 2026-12-01
**状态：** `ACCEPTED`
**范围：** 独立 Langfuse 部署、Python SDK 基础接入、真实 Trace Smoke Test
**权威边界：** 本记录是 Langfuse Observability Phase 1 的验收归档，不替代 M05 运行状态、RAG Lab 验收或 Workbench 产品验收。

## 1. 建设目标与最终决策

本阶段建立独立的 Langfuse Observability 基础设施，使 Workbench 能够在可用时观测 Python Trace，同时保持以下边界：

- Langfuse 不是 Workbench 业务执行运行时。M05 仍然是唯一的 Run / Step / Job / Attempt 状态所有者。
- Langfuse 按需启动，不进入 `workbench.sh` 的默认启动流程。
- Workbench 启动不依赖 Docker、Colima 或 Langfuse。
- Langfuse 不可用、未配置或上报失败时，业务代码继续执行。
- Langfuse Trace ID 只是关联 ID，不是 Workbench Run ID；Trace / Span 状态不参与 M05 状态决策。
- 本阶段不引入 LangChain / LangGraph，不实施 Chunking，不修改 M03 / M05 / M06 Schema。

最终决策：Phase 1 范围通过验收，状态 **ACCEPTED**。

## 2. 独立部署架构

部署位于：

```text
infra/langfuse/
  compose.yaml
  .env.example
  .env                 # 本地配置，Git 忽略
  langfuse.sh
  README.md
```

Compose project：`paw-langfuse`。独立 network：`paw-langfuse-network`。

### 固定组件

| 服务 | 固定镜像 |
|---|---|
| Langfuse Web | `docker.langfuse.com/langfuse/langfuse:4.90.0` |
| Langfuse Worker | `docker.langfuse.com/langfuse/langfuse-worker:4.90.0` |
| Langfuse AI Gateway | `docker.langfuse.com/langfuse/ai-gateway:4.90.0` |
| ClickHouse | `docker.io/clickhouse/clickhouse-server:26.3.62.3` |
| MinIO | `cgr.dev/chainguard/minio@sha256:fdbc0d5b977a24ad86a8525f49c6bec64fe869742f92b9009957e67f80729ae4` |
| Redis | `docker.io/redis:7.4.5` |
| Postgres | `docker.io/postgres:17.12` |

### 端口

```text
Web UI:        127.0.0.1:3000
Worker:        127.0.0.1:3030
AI Gateway:    127.0.0.1:3031
MinIO API:     127.0.0.1:19090
MinIO Console: 127.0.0.1:19091
```

Postgres、ClickHouse、Redis 不发布 host port，不使用 Workbench 的业务 PostgreSQL。

### 持久化

```text
paw-langfuse-postgres-data
paw-langfuse-clickhouse-data
paw-langfuse-clickhouse-logs
paw-langfuse-minio-data
paw-langfuse-redis-data
```

容器日志统一为 `json-file`，`max-size=10m`、`max-file=3`。

## 3. 按需启动与独立生命周期

入口：

```bash
cd infra/langfuse
./langfuse.sh start
./langfuse.sh stop
./langfuse.sh status
./langfuse.sh logs
./langfuse.sh restart
```

- `start` 启动独立 Compose 栈并等待 `/api/public/health`。
- `stop` 使用 `compose stop`，保留容器和命名卷。
- 从未使用 `down -v` 作为日常停止方式。
- Langfuse 启动/停止不影响 Workbench；Workbench 启动/停止不影响 Langfuse。
- Workbench 的 `workbench.sh` 未修改。

## 4. Python SDK 与 Observability 封装

依赖：

```text
langfuse==5.2.0
```

接入模块：

```text
services/api/app/core/observability.py
```

模块读取：

```text
LANGFUSE_PUBLIC_KEY
LANGFUSE_SECRET_KEY
LANGFUSE_BASE_URL
WORKBENCH_ENV
```

行为：

- 未配置时 no-op。
- SDK 初始化、Span 创建、Span 更新、清理、Flush、Shutdown 的普通异常 fail-open；系统级 `KeyboardInterrupt` / `SystemExit` 在初始化阶段清理后继续传播。
- 业务异常尝试标记 Span ERROR，并将真实异常类型、实例和 traceback 传给 `ExitStack`，随后原样传播。
- 不默认发送文档全文、用户隐私内容或完整 Chunk。
- SDK exporter 后台批处理；`flush()` / `shutdown()` 只在明确的进程/测试边界使用。
- `workbench_metadata()` 预留 `workbench_run_id`、`workbench_step_id`、`workbench_job_id`；本轮没有真实 M05 Run 关联。

Smoke Test：

```text
services/api/scripts/langfuse_smoke_test.py
```

Trace：`workbench.observability.smoke_test`
Span：`workbench.observability.smoke_test.custom_span`

## 5. 已验证事实

| 项目 | 结果 |
|---|---|
| Compose 配置 | `docker-compose config --quiet` 通过 |
| 容器健康 | 7/7 容器 healthy |
| Web Health | `200 {"status":"OK","version":"4.90.0"}` |
| AI Gateway Health | `200 {"status":"ok"}` |
| MinIO Health | `200` |
| 首个管理员 / Organization / Project | 通过官方 `LANGFUSE_INIT_*` 初始化并登录 UI |
| Project API Keys | Python SDK 鉴权与 Trace 上报成功 |
| 真实 Smoke Trace | `177789e4fb1f2ffa39d3c275cac71dde`，UI Traces 列表可见 |
| Trace 元数据 | ClickHouse `events_full` 确认 environment、application、duration、status |
| 数据持久化 | Langfuse 重启后已有 Trace 仍存在 |
| 独立启停 | Workbench 与 Langfuse 互不影响 |
| SDK fail-open | Langfuse 不可达 / 未配置时业务代码继续执行 |
| 单元测试 | `services/api/tests/test_observability.py` 13/13 通过 |
| 静态检查 | `py_compile`、`pip check`、`git diff --check` 通过 |

真实 Trace 是独立的 Smoke Test，不是 M05 Run 集成验证；没有伪造 Run ID。

## 6. 已知限制与未验证事项

### 已验证的限制

- AI Gateway `/ready` 返回 503：Phase 1 未配置 gateway service key/JWT；Trace 接收不依赖它。
- Docker/Colima 是 Langfuse 本地部署的前置条件；Workbench 默认启动不依赖它们。
- 本轮机器为 16 GiB 主机 + 8 GiB Colima VM；官方推荐 16 GiB，当前为本地单机验证，不是生产容量结论。
- `infra/langfuse/.env` 为本地文件，Git 忽略；创建时权限设置为 600，敏感内容不进入仓库。

### 未验证

- 手动首次管理员注册流程未单独执行；首个管理员通过官方 init 创建并验证登录。
- 没有使用真实 M05 Run 验证 Trace 关联；仅验证 metadata 关联字段设计。
- 未运行完整后端 pytest 套件。
- 未运行前端完整构建。
- 未验证生产级 HA、备份/恢复、监控告警或长期容量。
- 未引入或验证 LangChain / LangGraph、Chunking、Embedding、Vector Store 或 RAG UI 变更。

## 7. 验收结论

```text
Langfuse Observability Phase 1: ACCEPTED
```

验收范围限于独立部署、按需生命周期、Python SDK 基础接入、真实 Smoke Trace、持久化与 fail-open。该结论不表示 M05 Trace 集成、生产 HA 或完整 RAG Pipeline 已完成。
