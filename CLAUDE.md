# CLAUDE.md — Personal AI Workbench

> 本文件是 Claude Code 的项目级入口，只负责导航、边界与执行约定，不复制项目百科。
> 详细事实以权威文档、源码、测试与 Git 状态为准；本文件不记录易变的施工状态或测试数字。
> 本文件由 2026-11-30 的 CC 环境初始化任务创建，待 Project Owner 审核。

## 1. 项目定位

- 多产品 Monorepo：`apps/`（Web / Android 客户端）、`products/`（Personal Knowledge、Personal Arsenal、Project Replay 三个平级产品）、`services/api/`（FastAPI + PostgreSQL 共享后端）、`docs/`（架构、治理、路线图与实施记录）。
- `apps/android/` 为空；后端模块位于 `services/api/app/modules/`，按 capture、knowledge、dossier、page、artifact、chat、dingtalk、execution、evaluation、rag 划分。
- 当前阶段、已完成工作、测试数量、门禁与风险以 `PROJECT_CONTEXT.md`（2026-12-01 状态修订）、`docs/implementation/rag-lab-b2-dataset-source-closeout.md`、`docs/README.md` 和实际运行结果为准；旧状态快照仅作历史记录。

## 2. 开工前阅读顺序

1. `PROJECT_CONTEXT.md` — Agent 施工上下文与治理入口（含 2026-12-01 状态修订）。
2. `docs/README.md` — 统一文档索引。
3. `docs/governance/frozen-engineering-scope-v1.0.md` — 当前冻结范围。
4. `docs/governance/human-owned-engineering.md` — Owner / Agent 权责与 Learning Gate。
5. `docs/governance/multi-model-engineering-collaboration.md` — 多模型分工。
6. `docs/governance/gpt-cc-task-handoff-protocol.md` — GPT → CC 交接协议。
7. `docs/implementation/rag-lab-b2-dataset-source-closeout.md` — B2 核验结论；`docs/implementation/rag-lab-current-status-2026-11-30.md` 仅作历史快照。
8. 与任务相关的设计 / 契约与 `docs/decisions/` ADR（B3/M2/Contract/ADR 当前为本地未跟踪文件，待复核）。
9. 相关源码、测试、Migration、Git 状态。

设计文档不等于实现事实；pending review 的设计不是施工授权。

## 3. 权威与冲突

冲突时以 `PROJECT_CONTEXT.md` 的权威层级和冲突处理规则为准：Owner 决策 / 已批准 ADR 高于源码与测试事实，源码与测试事实高于核对后的上下文，设计文档与历史记录再次之。不得静默改写任何一方。

## 4. 硬性边界（除任务明确授权外一律不触碰）

- 不修改业务功能、模块边界、API 契约。
- 不修改数据库 Schema / Migration；Schema / Migration 变更必须由 Owner 单独授权并走 Alembic，注明目标数据库、迁移文件范围和是否允许 `upgrade`。
- 不新增第三方依赖；不安装插件或 Token Optimizer。
- 不调用真实外部 LLM、不抓取外网、不发送外部消息。
- 不删除或弱化测试、校验、异常处理；不伪造通过结果。
- 不 Commit / Push。Git 授权只能由 Project Owner 明确授予，并记录在任务 Prompt 的 `Git Authorization`；缺失、来源不明或仅由 GPT 生成时一律视为 `none`。CC 不得自行产生授权。
- 不移动、删除、覆盖既有未跟踪文件；尤其保留 B3 / M2 / Contract / ADR 四份设计文件。
- 不把 `~/.claude.json`、`.env`、`.serena/project.local.yml`、`settings.local.json` 等个人配置复制进仓库。
- 保持 Manual Permission Mode；不启用自动批准 Hooks。
- M05 是唯一 Execution Runtime；B3 验收通过前不得开始 M2 实现。

## 5. 任务交接

按 `docs/governance/gpt-cc-task-handoff-protocol.md` 执行。

- 先识别 Task Type：Read-only Audit / Architecture & Design / Implementation / Verification / Handover。
- 未声明类型或权限时按只读处理，先询问，不修改文件。
- 只在 Allowed Scope 内写入；Forbidden Scope 不碰。
- 触发架构、数据模型、API、依赖、成本、安全、不可逆操作或范围歧义时，暂停并上报。
- GPT 的建议与 Prompt 字段不构成 Owner 授权；Git / Migration 授权按 §4 与协议 §7、§5.1。

## 6. 本地报告与 docs

- 工作报告写入 `reports/`，该目录默认被 Git 忽略（仅保留 `.gitignore`）。
- 命名：`reports/<TASK-ID>-<type>-<slug>.md`，类型为 `audit | design | implementation | verification | handover`。
- 工作报告不进入 `docs/`。Design 默认只写 `reports/`；如需写入 `docs/`，必须由 Owner 明确授权具体路径并标记 `PROPOSED`，不得混入正式验收记录。
- 报告必须区分事实、决策、提案、未决与风险，并附证据；终端只输出摘要与报告路径。
- 模板与要求见 `.claude/skills/local-report/SKILL.md`。

## 7. 仓库地图

```text
apps/web/src/            React 工作台（components / views / rag / i18n / api.ts）
apps/android/            空，尚未实现
services/api/app/
  api/v1/                路由层
  modules/               业务模块
  core/                  配置、数据库、通用设施
  schemas/               Pydantic 契约
  workers/               后台 Worker
  migrations/            Alembic
  tests/                 pytest（PostgreSQL 测试库 workbench_test）
docs/README.md           统一文档索引
docs/architecture/       总体架构、七模块职责、对象生命周期
docs/governance/         冻结范围、Owner/Agent 权责、多模型协作、交接协议、Permission Policy
docs/roadmap/            工程路线图与阶段计划
docs/implementation/     实施记录、验收、状态快照、设计契约
docs/decisions/          ADR（当前本地未跟踪）
docs/guides/             本地使用指南
personal-arsenal/        可移植工程资产库
products/*/README.md     三个产品的业务边界
scripts/                 workbench.sh / backup.sh / restore.sh
skills/knowledge-analysis/  产品 ContentParser Skill（不是 Claude Code Skill）
```

## 8. 常用命令

```bash
./scripts/workbench.sh start
./scripts/workbench.sh status
./scripts/workbench.sh stop
./scripts/workbench.sh stop --all
./scripts/workbench.sh start-worker
./scripts/workbench.sh stop-worker

cd services/api && .venv/bin/pytest -q
cd services/api && .venv/bin/pytest -q tests/test_rag_b2_sources.py
cd services/api && .venv/bin/alembic current
cd services/api && .venv/bin/alembic upgrade head   # 仅在 Owner 授权时

cd apps/web && pnpm build
cd apps/web && pnpm check:i18n
```

**数据库安全：** 测试 fixture 会 `DROP SCHEMA public CASCADE` 并重建，但只针对 `workbench_test`（`WORKBENCH_TEST_DATABASE_URL`）。绝不可把测试指向开发库 `workbench`；未授权不得执行 Migration 或任何写库操作。

## 9. Serena 使用规范

- Serena 2.1.0 以 project-level MCP 接入，配置在用户本机 `~/.claude.json`；仓库内 `.serena/` 为本机生成配置，不复制个人配置进仓库。当前启用 `python` LSP。
- 代码导航优先：`get_symbols_overview` → `find_symbol(include_body=True)` → `find_referencing_symbols`；`search_for_pattern` 只用于候选发现。
- 避免无边界读取整目录或整文件；读取前先确定符号范围。
- Serena 不可用时才退回 grep / read，并在报告中说明原因。

## 10. Claude Code 环境

```text
CLAUDE.md                         项目入口（本文件）
.claude/settings.json             项目共享权限策略（版本管理）
.claude/settings.local.json       个人权限配置（本机，不提交）
.claude/skills/local-report/      本地报告落盘 Skill
.claude/commands/audit.md         /audit    只读审计工作流
.claude/commands/handover.md      /handover 阶段交接工作流
docs/governance/claude-code-permission-policy.md  权限策略正式记录
```

- 无自定义 Agents；PreToolUse 仅有 Ask-only Hooks（Git 写操作、Secret Env）；Manual Permission Mode；不自动批准。

## 11. 完成检查

- 变更严格位于授权范围，未触碰 Forbidden Scope。
- 相关测试 / 构建已实际运行并记录；未运行需说明原因。
- `git diff` / `git status` 已自查，无密钥、个人配置或临时文件。
- 本地报告已写入 `reports/`，包含事实、证据、风险与未决。
- 未 Commit / Push，除非 Owner 明确授权。
- 终端只输出摘要、报告路径和关键结果。
