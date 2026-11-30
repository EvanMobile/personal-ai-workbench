# Personal AI Workbench

Personal AI Workbench 是一个由多个独立产品组成的个人 AI 工作台，聚焦工程经验复现、可复用工程能力与技术知识资产。三个产品保持平级，拥有各自独立的业务边界。

当前工程同时承载 RAG Foundation、Agent Harness / Agent Applications 的演进基础；产品侧以 Personal Knowledge、Personal Arsenal、Project Replay 为长期方向。已实现与规划中的能力在本文档中明确区分。

## Product Preview

以下截图来自当前已实现的 Personal Knowledge UI，不使用静态设计稿；RAG Lab 的数据集/执行界面尚未纳入本轮展示截图。

**Workbench overview** — 三栏 IDE 式工作台：Context Directory、Focused Artifact 与 AI Chat 面板，顶部保留工作标签。
![Workbench overview](docs/assets/screenshots/workbench-overview.png)

**Capture → Draft → Publish** — Mock Digest 明确标注规则模拟；Draft 经人工审阅后显式 Publish。
![Capture, draft and publish](docs/assets/screenshots/capture-draft-publish.png)

**Dossier → Page** — 卡片组织为 Dossier，并生成带来源与版本的 Page Reader。
![Dossier and page reader](docs/assets/screenshots/dossier-page-reader.png)

**Visual Artifact** — 已发布知识卡的视觉产物与来源信息；可查看 [完整 Artifact PNG](docs/assets/screenshots/visual-artifact.png)。
![Visual artifact in card detail](docs/assets/screenshots/visual-artifact-card.png)

## 当前阶段（2026-12-01）

- **B2 Dataset / Source 核心：PASS WITH WARNINGS。** Dataset/Source API、Storage、SHA256、去重、补偿、FE 与测试已实现；详见 [B2 正式验收记录](docs/implementation/rag-lab-b2-dataset-source-closeout.md)。
- **M1-B 整体：NOT READY。** Parser、Page/Block、Parsing Worker、Backup/Restore 源文件覆盖、MD 支持与 PyMuPDF License 尚未闭合。
- **B3 完整施工：NOT READY。** B3-A 的 Shared UoW、Page Schema、`parse_run_id` 唯一约束、Verified Source Snapshot 与 M06 ParsingFacade 尚未完成。
- **M1-A / B1 / M05：** M1-A Execution & Dossier、B1 Schema/Migration/Parser Contract、M05 Runtime Enhancement 已完成并提交；M05 是唯一 Execution Runtime。
- **B3 / M2：** 设计仍待架构复核；Parser 与 Chunking 尚未实现。M2 必须等待 B3 验收。

## 快速开始

```bash
# 1) 一次性环境准备（PostgreSQL 17 + Python 依赖 + Web 依赖）
brew install postgresql@17
(
  cd services/api
  python3.15 -m venv .venv
  .venv/bin/pip install -e '.[dev]'
)
(
  cd apps/web
  pnpm install
)

# 2) 启动全部服务（从仓库根目录执行）
./scripts/workbench.sh start
#    Web: http://127.0.0.1:5173
#    API: http://127.0.0.1:8000/docs

# 3) 状态与停止
./scripts/workbench.sh status
./scripts/workbench.sh stop          # 停止 API/Worker/Web，保留 PostgreSQL
./scripts/workbench.sh stop --all
```

## 本地服务生命周期

`workbench.sh start` 统一启动 PostgreSQL、API、RAG Worker 和 Vite；Worker 使用
`.run/worker.heartbeat` 与 `/api/v1/rag/runtime/worker` 做就绪判断，而不是只检查 PID。
Worker 未就绪或 heartbeat 过期时，`status` 会报告 `degraded`，不会误报 Workbench ready。

```bash
./scripts/workbench.sh status
./scripts/workbench.sh start-worker   # 仅启动/确认 Worker
./scripts/workbench.sh stop-worker    # 仅停止 Worker
```

默认 `stop` 停止 Worker、API、Web 并保留 PostgreSQL；PostgreSQL 可被其他本地工作流共享，只有 `stop --all` 才停止它。

## 当前能力

### Personal Knowledge（P1.M1 基线）

- **Capture**：文本、URL（仅保存不抓取）、UTF-8 文本文件上传；Raw Content 持久化。
- **Digest**：Mock Provider 生成六节 Card Draft（What / Accuracy / Decision / Value / Action / Pipeline）。
- **人工修订与发布**：只有用户显式 Publish 才生成正式 Card；旧版本保留。
- **知识资产**：分类、标签、Dossier 归档、Page 生成与版本化。
- **Visual Artifact**：跨业务共享服务，按知识内容渲染 PNG 知识卡片，带文件缓存、来源版本与校验。
- **Web Workbench**：三栏 IDE 式界面、Artifact Tabs、Dossier Canvas、Card Masonry、Page Reader、沉浸式 Canvas。
- **Global i18n**：zh-CN / en-US 即时切换；默认中文，语言偏好持久化。
- **AI Chat**：对话历史与上下文建议；当前回复由本地规则生成，不调用外部模型。
- **DingTalk 手动消息测试**：右侧 AI Chat 提供手动测试入口；真实消息送达由 Owner 确认。

### RAG Lab

- **M1-A**：RAG Dossier、Execution Run/Step/Job/Worker、Runtime 事件、Evidence State、RAG FE 已实现。
- **B1**：Dataset/Source/DocumentSet/Document/Block 六表、Migration `8e66bec94618`、Parser Contract、M03 基础 Service 已冻结。
- **B2**：Dataset/Source API、本地文件存储、SHA256、同 Dataset 去重、上传异常补偿、Dataset/Source FE 已实现；核心验收为 PASS WITH WARNINGS。
- **M05**：JCS Canonical JSON、Atomic Multi-Job Creation、transaction-aware Lease Guard、Shared UoW 接口已实现；M05 是唯一 Execution Runtime。
- **尚未实现**：B3 Parser、Page/Block 解析持久化、Parsing Worker、Inspection UI、Verified Source Snapshot、M2 Chunking、Embedding/Vector/Retrieval/Evaluation。

## 架构与模块边界

| 模块 | 职责 |
|---|---|
| **M01 Product Showcase** | Web / Android / DingTalk 交互入口，RAG API 组合与读模型；不实现业务规则 |
| **M02 Personal Knowledge** | Capture、Digest、Card、Dossier、Page、Publish 等知识资产 |
| **M03 RAG Data Assets** | Dataset、Source、DocumentSet、Document、Page、Block、Parser Adapter 与持久化 |
| **M04 Agent Engineering** | Agent Loop、Workflow、Tool Calling、Human-in-the-loop（规划中） |
| **M05 Execution Runtime** | Run/Step/Job/Attempt/Event、Worker、Lease、Retry、Cancel、Recovery |
| **M06 Evaluation / Parsing Orchestration** | RAG Dossier、Experiment、Evaluation、ParsingFacade 用例编排；不写 M03/M05 ORM |
| **M07 Provider Integration** | GPT/DeepSeek Provider、统一调用与 Usage 追踪（规划中） |

依赖方向：M01 → M06 → M03/M05；M03 不依赖 M05/M06；M05 不依赖 M03/M06。详见 [七模块职责](docs/architecture/module-responsibilities-and-dependencies.md)。

## 技术基线

- PostgreSQL 17、SQLAlchemy 2.x、Alembic、psycopg 3
- FastAPI、Pydantic、Uvicorn
- React + TypeScript + Vite
- Pillow（Artifact 渲染）
- M05 PostgreSQL 持久化队列 + 独立 RAG Worker
- P1.M1 默认 Mock LLM Provider；真实外部调用默认关闭
- pgvector 是后续向量索引方向；当前尚未启用

## 目录结构

```text
apps/web/                 React + TypeScript 工作台
apps/android/             Android 客户端（尚未实现）
services/api/             FastAPI + PostgreSQL
  app/modules/            按业务职责划分（capture/knowledge/dossier/page/artifact/chat/dingtalk/execution/evaluation/rag）
  migrations/             Alembic 迁移
  tests/                  pytest（真实 PostgreSQL 测试库 workbench_test）
docs/                     架构、治理、路线图与实施记录；入口见 docs/README.md
personal-arsenal/         可移植的工程资产库与 Topic 文档
products/                 三个平级产品定位
skills/                   知识分析 Skill 文档
scripts/                  workbench.sh / backup.sh / restore.sh
reports/                  本地工作报告（Git 忽略）
backups/                  本地备份（Git 忽略）
```

## 数据、备份与本地目录

```bash
./scripts/backup.sh                       # 数据库 + .data/uploads + 配置副本 + 迁移版本
./scripts/restore.sh backups/<stamp>     # 恢复到 workbench_restore 并校验行数
```

**已知限制：** 当前 `backup.sh` / `restore.sh` 尚未覆盖 RAG Source 文件（`.data/rag-storage`）。只恢复数据库会得到 Source 行在、文件缺失的状态；该事项是 M1-B/B3 验收门禁，详见 [B2 验收记录 W1](docs/implementation/rag-lab-b2-dataset-source-closeout.md)。

本地运行数据位于 `services/api/.data/`（uploads、rag-storage、artifacts 等），由 `.gitignore` 忽略，不应提交。

## 文档

统一入口：[docs/README.md](docs/README.md)

- [工程上下文](PROJECT_CONTEXT.md)
- [B2 Dataset / Source 正式验收记录](docs/implementation/rag-lab-b2-dataset-source-closeout.md)
- [Claude Code Permission Policy](docs/governance/claude-code-permission-policy.md)
- [总体架构](docs/architecture/overview.md)
- [七模块职责](docs/architecture/module-responsibilities-and-dependencies.md)
- [Personal Knowledge 对象生命周期](docs/architecture/personal-knowledge-object-lifecycle.md)
- [Frozen Engineering Scope v1.0](docs/governance/frozen-engineering-scope-v1.0.md)
- [Human-Owned Engineering](docs/governance/human-owned-engineering.md)
- [多模型工程协作约定](docs/governance/multi-model-engineering-collaboration.md)
- [GPT → Claude Code 任务交接协议](docs/governance/gpt-cc-task-handoff-protocol.md)
- [工程路线图](docs/roadmap/engineering-roadmap-v1.0.md)
- [RAG Lab 历史状态快照（2026-11-30）](docs/implementation/rag-lab-current-status-2026-11-30.md)
- [本地启动与体验指南](docs/guides/local-workbench-preview-guide.md)
- [API README](services/api/README.md)

B3 Parser Design、M2 Chunking Design、B3 → M2 Implementation Contract 与 ADR-0001 当前仍是本地未跟踪设计文件，待 Owner/GPT 复核后单独决定是否纳入 Git；见 [docs/README.md §7](docs/README.md)。

## 治理

Project Owner 拥有最终决策、授权与验收权；AI Agent 在明确授权范围内实施。Commit / Push 需要单独授权。

Claude Code 项目权限策略见 [docs/governance/claude-code-permission-policy.md](docs/governance/claude-code-permission-policy.md)；权限配置不替代 Owner 授权，Git Push 在工具层仍需确认。
