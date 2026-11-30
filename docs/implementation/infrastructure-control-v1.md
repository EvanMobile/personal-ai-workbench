# Infrastructure Control v1

**日期：** 2026-12-01
**状态：** 已实现并完成当前环境验证；尚未 Commit / Push
**范围：** Workbench 左侧全局 Infrastructure 导航、Langfuse 状态查询与 Start / Stop / Restart 生命周期
**环境决策：** 使用当前 Colima `default` Profile；不创建专用 Profile、不迁移或重建现有数据卷

## 1. 目标与边界

Infrastructure Control 让 Workbench 用户在不打开终端的情况下管理按需运行的 Langfuse 基础设施：

- 全局展示 Colima、Docker、Langfuse Compose 和 Langfuse Health 状态；
- 通过 Backend 管理 Langfuse 与 Colima 的完整生命周期；
- 状态灯和阶段反馈由 Backend 真实检测结果驱动；
- 普通 Workbench 业务不依赖 Langfuse、Colima 或 Docker。

本轮不是通用 Docker 管理平台，不提供容器终端、镜像管理、资源监控大屏或任意 Shell。

## 2. 架构

```text
ContextTree / InfrastructureView (React)
  → GET  /api/v1/infrastructure/status
  → POST /api/v1/infrastructure/actions/{start|stop|restart}
  → InfrastructureController (in-process operation state)
  → HostExecutor (fixed argv, macOS host)
  → colima / docker / docker-compose / infra/langfuse/langfuse.sh
```

- FE 不访问 Docker Socket，不执行 Shell，不自行判断 Ready。
- Backend 只暴露固定 action 枚举，命令在 HostExecutor 白名单内构造。
- Backend 通过显式 `DOCKER_HOST` 指向当前 Colima default socket。
- 当前状态通过 Colima、Docker Engine、Compose 容器标签和 Langfuse Health 四层检测。
- 生命周期操作为异步任务；HTTP 请求只创建操作，不等待整套 Compose 启动完成。
- 操作状态保存在 Backend 进程内；页面轮询同一状态接口恢复当前阶段。

## 3. 生命周期阶段

### Start

```text
STARTING_COLIMA
  → WAITING_DOCKER
  → STARTING_LANGFUSE
  → WAITING_HEALTH
  → RUNNING
```

1. 检查 Colima `default` Profile；未运行时启动。
2. 等待 Docker Engine Ready。
3. 复用 `infra/langfuse/langfuse.sh start` 启动现有 Compose Stack。
4. 等待 Langfuse Health 与全部预期容器 healthy。
5. 写入 RUNNING。

### Stop

```text
STOPPING_LANGFUSE
  → STOPPING_COLIMA
  → VERIFYING_STOPPED
  → STOPPED
```

1. 检查所有运行中 Docker 容器是否都属于 `paw-langfuse`。
2. 若发现其他工作负载，操作进入 blocked，停止不执行。
3. 停止 Langfuse Compose（不删除卷）。
4. 关闭 Colima `default` VM。
5. 确认 Colima 已停止后写入 STOPPED。

### Restart

按 Stop → Start 顺序执行，不并发执行冲突操作。

## 4. 安全与数据保护

- Stop 前和停止 Compose 后都会检查非 `paw-langfuse` 运行中工作负载。
- 发现其他容器或 Compose 工作负载时阻止关闭 Colima，返回明确原因。
- Docker 不可用、`docker ps` 失败或 `docker inspect` 失败时，工作负载检查为错误状态，Stop/Restart 必须 blocked；不会继续执行 Colima Stop。
- Colima 停止确认要求查询成功、Profile 可识别且状态明确为 `Stopped`；查询失败、Profile 缺失或状态 unknown 不算停止成功。
- 不执行 `docker compose down -v`。
- 不删除、导出或恢复命名卷。
- 不重新初始化 Langfuse Organization / Project / API Keys。
- 不修改 Colima CPU / Memory / Disk 配置。
- 不修改 M03/M05/M06 Schema、Migration 或 Workbench 业务数据库。

## 5. FE 入口

- 左侧 Context Directory 底部、会话区域上方新增全局 Infrastructure 栏目。
- 栏目默认折叠；展开后显示 Langfuse。
- 栏目头部状态灯在折叠和展开状态下始终可见。
- `/infrastructure` 页面展示：
  - Colima VM 状态与 CPU / Memory / Disk；
  - Docker Engine 版本与 Context；
  - Compose Project、容器运行/健康计数；
  - Langfuse Health、HTTP Status、Version；
  - 容器健康表；
  - 生命周期阶段、失败原因与 Start / Stop / Restart。
- Stop / Restart 使用确认弹窗，明确会关闭 Colima VM、释放资源且保留数据卷。
- Start/Stop/Restart 按钮由 Backend 最新状态约束：running 禁止 Start，stopped 禁止 Stop/Restart，starting/stopping/unknown 全部禁用，degraded 禁止 Start 但允许 Stop/Restart；确认弹窗提交按钮遵循同一约束。
- Langfuse 运行时提供统一常量 `LANGFUSE_WEB_URL` 的新标签页入口；未运行时入口显示但禁用，不改 Langfuse 认证或 URL。
- 健康阶段复用 `InfrastructureStatusProvider` 的定时轮询，容器 running/health、Compose 汇总和 Langfuse HTTP Health 来自同一份最新响应；`starting` 与 `unhealthy` 独立展示。
- failed / blocked 操作显示阶段和错误，并提供 Retry；Retry 使用当前 operation.action，安全门禁仍在 Backend。
- Colima/Docker 不可用时显示 Unknown / Unavailable，不伪装为 Stopped；Compose 全部预期容器停止时显示 Stopped。

## 6. API

```text
GET  /api/v1/infrastructure/status
POST /api/v1/infrastructure/actions/start
POST /api/v1/infrastructure/actions/stop
POST /api/v1/infrastructure/actions/restart
GET  /api/v1/infrastructure/operations/current
```

并发创建生命周期操作时返回 409。状态接口包含 `overall`、`operation`、`colima`、`docker`、`compose`、`langfuse`、`stop_blocked` 与容器列表。

## 7. 已验证证据

以下验证均在本机真实环境执行：

- Colima `default`：Running，4 CPU / 8 GiB / 60 GiB；
- Docker Context：`colima`，Server `29.5.2`；
- Langfuse Compose：`paw-langfuse`，7/7 容器 healthy；
- Langfuse Health：`200 {"status":"OK","version":"4.90.0"}`；
- 真实 Stop：Colima Stopped，Docker unavailable，Langfuse unreachable，Workbench Backend 继续运行；
- 真实 Start：Colima Running、Docker Ready、7/7 容器 healthy、Langfuse healthy；
- 真实 Restart：Stop → Start 完整成功；
- Stop 前后五个 `paw-langfuse-*` 命名卷保持存在；
- 已有 Trace `95d7e270...`、`7d5ad879...`、`177789e4...` 在重启后仍可由 ClickHouse 查询；
- 临时非 Langfuse 容器存在时，Stop 返回 blocked，Langfuse 保持 healthy；
- Backend 单元测试：Infrastructure 14 个、Observability 13 个，共 27 个通过；
- 覆盖 Docker ps 失败、Docker inspect 失败、Docker 不可用、Colima 查询失败/Profile 缺失/明确 Stopped、blocked 与 failed 操作状态；
- 真实 Stop/Start 在严格停止确认逻辑下通过；
- 前端 `pnpm check:i18n` 5/5 通过，`pnpm build` 通过；
- 前端 Infrastructure UI 规则测试 `node --experimental-strip-types --test scripts/check-infrastructure-rules.mjs` 13/13 通过（含 Web 容器 running 与 HTTP health 解耦）；
- Chrome 实际页面检查：导航、状态灯、阶段列表、容器表与停止确认弹窗正常。

## 8. 未验证与限制

- 仅验证当前 macOS Host + Colima `default` Profile；未验证其他 Profile 或其他操作系统。
- 未验证多个 Infrastructure 服务或通用 Docker 管理。
- 操作状态为进程内状态；Backend 重启后只依据真实 Runtime 状态恢复，不恢复历史操作记录。
- 页面刷新恢复当前操作依赖 Backend 进程仍在运行；Backend 重启会丢失正在进行的操作状态。
- 停止 Compose 后若出现新的其他工作负载，会再次阻止关闭 Colima。
- 未修改 M05，也未将 Langfuse 变成业务运行依赖。
- 本轮无 Commit / Push 授权；交付等待独立复审。
