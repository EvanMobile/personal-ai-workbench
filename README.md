# Personal AI Workbench

Personal AI Workbench 是面向个人专业工作与工程实践的 AI Workbench。它将个人知识管理、可复用工程资产与项目经验回放组织在同一个工作台中，并通过 RAG Foundation 与 Agent Engineering 基础设施连接知识、实验与智能工作流。

产品方向包括 Personal Knowledge、Personal Arsenal 与 Project Replay，三者保持平级，各自拥有独立业务边界。当前工作台以 Personal Knowledge 与 RAG Lab 为主要产品界面，持续演进为可观察、可实验、可评估的个人 AI 工作环境。

## Product Preview

以下截图来自当前运行中的产品界面，按 Workbench、RAG Lab、Personal Knowledge 与 Infrastructure Control 的顺序展示工作台的主要形态。

### Workbench Overview

**工作台概览** — 三栏 IDE 式布局：Context Directory 组织上下文，中央工作区承载当前任务，AI Chat 保留对话与建议；左侧导航串联 Personal Knowledge 与 RAG Lab，顶部以工作标签管理并行任务。
![Workbench overview](docs/assets/screenshots/workbench-overview.png)

### RAG Lab

**RAG Lab — 数据集管理** — 从数据集入口导入 PDF/TXT、管理原始资料，并从同一工作台进入后续检索实验。
![RAG Lab datasets](docs/assets/screenshots/rag-lab-datasets.png)

**RAG Lab — Dataset / Source 详情** — 查看原始文件、大小、校验信息与处理状态，为解析、分块与检索实验保留可追溯输入。
![RAG Lab dataset detail](docs/assets/screenshots/rag-lab-dataset-detail.png)

RAG Lab 将 Dataset / Source 管理与后续解析、检索实验组织在同一工作台中，持续形成可观察、可实验的知识检索环境。

### Personal Knowledge

**Capture** — 将文本、文件等原始上下文送入 Digest、卡片、Dossier 与 Page 流程，形成可持续积累的知识资产。
![Personal Knowledge capture](docs/assets/screenshots/personal-knowledge-capture.png)

### Infrastructure Control

**Infrastructure Control** — 全局展示 Colima、Docker Engine、Langfuse Compose 与 Langfuse Health；生命周期阶段和状态由 Backend 真实检测驱动，支持按需 Start / Stop / Restart。
![Infrastructure Control](docs/assets/screenshots/infrastructure-control.png)

**容器与健康状态** — 7 个 Langfuse 容器运行与健康状态来自同一份最新 Backend 响应；健康检查阶段持续刷新，`running` 与 `healthy` 分开呈现。
![Infrastructure Control containers](docs/assets/screenshots/infrastructure-control-containers.png)

## Current Development

Personal AI Workbench 正从 Personal Knowledge 的本地知识闭环，延伸到 RAG Foundation 与 Agent Engineering：

- Personal Knowledge 已建立从 Capture、Digest 到 Card、Dossier、Page 与 Visual Artifact 的知识资产工作流。
- Personal Knowledge Schema Foundation 的 ORM、Schema Migration 文件与 Page-centric WorkSession / Page 编辑代码已实现；Page 可无 Dossier 创建，Dossier 资源列表识别 Card/Page/RawContent/Artifact。`workbench` 尚未应用 `b3a2d7c41e09` 与 sf01–sf04，DB 验证待 Owner 授权；ProcessingResult 生产接线 Deferred（无真实 Page content Handler）。详见 [实施记录](docs/implementation/personal-knowledge-schema-foundation.md)。
- RAG Lab 已完成 B3-A1–A4 解析基础、B3-B/C TXT Preflight / Parser 与 M2 Core Phase 1 Native Fixed 纯 Chunking；Parsing Worker、Persistence、真实 Token / LangChain Chunking、Embedding、向量索引、Retrieval 与 Evaluation 仍在后续阶段。
- M05 Execution Runtime 为 RAG 实验与后续 Agent 工作流提供统一运行基础；Project Replay、Personal Arsenal 与 Agent Applications 是工作台后续持续演进的重要方向。

详细架构、实施记录与阶段计划见 [RAG Lab Dataset / Source 实施记录](docs/implementation/rag-lab-b2-dataset-source-closeout.md) 与 [工程路线图](docs/roadmap/engineering-roadmap-v1.0.md)。

## Infrastructure & Six Core Engineering Capabilities

Infrastructure 区域以当前 URL 为权威来源组织四个同级入口：

- **Architecture Overview** — 架构概览入口；完整架构画布属于 Commit 2。
- **Core Engineering Capabilities** — 六域能力地图；下含 LLM / Agent / Harness / RAG / Evaluation / Software Systems 六个领域级导航子节点；3×2 领域卡与双栏详情。
- **Ecosystem & Developer Infrastructure** — LangChain / LangGraph / Langfuse、MCP / A2A。
- **Local Operations** — Colima / Docker / Compose / Langfuse 真实运行状态；位于导航最后。

六域与 61 项一级能力来自 Obsidian `80-Memory/六大核心工程能力 Baseline.md` v1.0.1（仓库外，仍待 ChatGPT final review）：

| Domain | 一级能力 |
|---|---:|
| LLM Engineering | 11 |
| Agent Engineering | 11 |
| Harness Engineering | 12 |
| RAG Engineering | 7 |
| Evaluation Engineering | 8 |
| Software Systems Engineering | 12 |
| **Total** | **61** |

- 628 项二级能力使用显式 `capability / parameter / concept / technology` 映射；当前计数 `448 / 17 / 84 / 79`。
- 内部六状态映射为 FE 三色灯：`introduced → green`、`in-progress → orange`、`planned/evaluate/rejected/insufficient → gray`；`insufficient` 额外标记「待核实」。
- 领域卡不保存手工状态，数量从一级能力实时派生。
- 详情页左侧双列能力地图；右侧 `Capability Identity`、`Responsibility & Boundary`、`Capability Composition`、`Industry & PAW Adoption` 四区。
- 跨域关联按 Baseline 展开斜杠/范围简写，当前 277 项有效关联；非能力引用不伪造为 ID。
- Commit 1 状态：**六域数据与代码完整性、kind 四类、跨域关联 277 项、详情页 UI、生态分组修正均已审查通过；导航与路由同步已实现；领域级导航子节点已补齐，已通过 ChatGPT 最终审查；FE 运行环境已恢复；代码提交已完成（`82209cf`），文档提交尚未完成。**

### Three Commit Plan

| Commit | 主题 | 当前状态 |
|---|---|---|
| Commit 1 | Infrastructure Refactor | Implemented; final nav review passed; code commit 82209cf; docs commit pending |
| Commit 2 | Architecture Overview | 未开始；完整架构画布/动画待实施 |
| Commit 3 | Ecosystem & Developer Infrastructure Details | 未开始；LangChain / LangGraph / Langfuse 深度能力映射待实施 |

## Web Application & Design System

- React + TypeScript + Vite 三栏工作台；Application Shell 使用 FLEXOKI Base Primitive 派生的 Semantic Tokens、legacy aliases 与 Dark / Light Theme。Light Theme 仍为 provisional 色板。
- 图标统一经 `apps/web/src/components/Icon.tsx` 输出（`lucide-react`），页面不直接引入图标库。
- Infrastructure 区域区分不同职责的页面：
  - **Core Engineering Capabilities**：六域 61 项能力的静态能力地图；状态来自 Baseline / 工程记录，不调用运维 API。
  - **Ecosystem & Developer Infrastructure**：第三方框架、平台与 Agent 通信协议的定位、状态与边界。
  - **Local Infrastructure Ops**：复用真实 `GET /api/v1/infrastructure/status` 与 `POST /api/v1/infrastructure/actions/{action}`（`action = start | stop | restart`），展示真实 Colima / Docker / Compose / Langfuse 状态；操作需确认，不自动启动。
- 760px 下 Chat 作为 Overlay Drawer；940px 下隐藏 Context Panel；响应式与状态色已通过构建/规则检查与本地视觉抽查。
- 当前限制：Light 色板未最终验收；FE 工作区仍包含未提交变更，实际提交状态以 Git 历史为准。阶段存档见 [FE Design System / Infrastructure](docs/archive/fe-design-system-infrastructure-v1.md)。

## Observability

Langfuse 4.90.0 作为独立的 Observability 平台按需运行，不是 Workbench 核心运行依赖，也不替代 M05 的 Run / Step / Job / Attempt 状态。

- 通过 [Langfuse 部署说明](infra/langfuse/README.md) 中的 `langfuse.sh` 独立启动、停止、查看状态和日志；Langfuse 不在 `workbench.sh` 默认启动流程内。
- Workbench 启动不依赖 Docker、Colima 或 Langfuse；Langfuse 停止不影响普通业务运行。
- Python SDK 通过 `services/api/app/core/observability.py` 接入；未配置或 Langfuse 不可用时为 fail-open，Trace 上报失败不改变业务结果。
- Smoke Test 使用 `workbench.observability.smoke_test` 验证 Trace；它是独立观测验证，不是 M05 Run 集成验证。
- 当前限制与未验证事项见 [Langfuse Phase 1 验收归档](docs/implementation/langfuse-observability-phase-1.md)。

### Infrastructure Control

左侧 Context Directory 底部提供全局 Infrastructure 状态：Backend 检测 Colima `default` Profile、Docker Engine、`paw-langfuse` Compose Stack 与 Langfuse Health；用户可按需 Start / Stop / Restart，状态灯与阶段反馈由 Backend 真实状态驱动。

Stop 前会检查是否存在非 `paw-langfuse` 运行中工作负载；发现冲突时只阻止关闭，不停止其他工作负载。停止会保留 Langfuse 命名卷，不执行 `docker compose down -v`。详见 [Infrastructure Control v1](docs/implementation/infrastructure-control-v1.md)。

## Project Archive

Project Archive 在当前 Workbench 中尚未形成独立的产品模块，也没有独立的运行时数据模型、UI 或 API；它不等同于 Project Replay、Personal Knowledge 或 Personal Arsenal。

当前可确认的项目存档资料是仓库级工程记录：

- `docs/architecture/`、`docs/governance/`、`docs/roadmap/`：架构边界、工程治理与路线图；
- `docs/implementation/`：实施记录、验收结论与阶段证据；
- `docs/archive/`：阶段工程存档与索引，见 [Project Archive Index](docs/archive/README.md)；
- [Infrastructure Commit 1 阶段存档](docs/archive/infrastructure-commit1-v1.md) 与 [施工日志](docs/implementation/infrastructure-commit1-construction-log-20261206.md)；
- [功能历史](reports/FEATURE_HISTORY.md)：已纳入 Git 管理的正式项目功能历史；
- `reports/` 下其他本地施工与审计记录：默认由 Git 忽略，不作为正式验收文档。

这些记录用于追溯技术决策、工程过程、验收证据和功能演进，帮助后续任务复用既有上下文。若未来在 Workbench 中提供 Project Archive 产品能力，需要单独定义归档对象、证据链、版本与保留策略、检索方式及其与其他产品的边界；当前不宣称该产品能力已经实现。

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

`workbench.sh start` 统一启动 PostgreSQL、API、RAG Worker 和 Vite；Worker 通过 heartbeat 与 runtime 接口确认就绪，`status` 会显示各服务的实际运行状态。

```bash
./scripts/workbench.sh status
./scripts/workbench.sh start-worker   # 仅启动/确认 Worker
./scripts/workbench.sh stop-worker    # 仅停止 Worker
```

默认 `stop` 停止 Worker、API、Web 并保留 PostgreSQL；PostgreSQL 可被其他本地工作流共享，只有 `stop --all` 才停止它。

## 产品能力

### Personal Knowledge

- **Capture**：支持文本、URL 与 UTF-8 文本文件，保留原始输入与来源。
- **Digest**：生成六节 Card Draft（What / Accuracy / Decision / Value / Action / Pipeline）；当前以本地规则运行，后续接入真实模型。
- **人工修订与发布**：用户显式 Publish 后生成正式 Card，旧版本保留。
- **知识资产**：分类、标签、Dossier 归档、Page 生成与版本化。
- **Visual Artifact**：按知识内容渲染 PNG 知识卡片，保留来源版本与校验信息。
- **Web Workbench**：三栏 IDE 式界面、Artifact Tabs、Dossier Canvas、Card Masonry、Page Reader、沉浸式 Canvas。
- **Global i18n**：zh-CN / en-US 即时切换，默认中文并持久化语言偏好。
- **AI Chat**：对话历史与上下文建议；本地规则回复，真实模型接入规划中。
- **DingTalk**：右侧 AI Chat 提供手动消息测试入口，用于验证外部协作通道。

### RAG Lab

RAG Lab 从 Dataset / Source 管理出发，逐步建设文档解析、Chunking、Embedding、向量索引、Retrieval 与 Evaluation，形成可观察、可实验、可评估的知识检索工程环境。

- **Dataset / Source 管理**：导入 PDF/TXT，保存原始文件，计算 SHA256，支持同 Dataset 去重与上传补偿。
- **B3 已完成**：
  - **B3-A1 Shared UoW**：M03 共享事务接口与 SAVEPOINT 边界已交付。
  - **B3-A2 Page / Block Schema**：`rag_document_pages`、Block → Page 关系与 `parse_run_id` 唯一性已交付。
  - **B3-A3 Verified Source Snapshot**：单次读取、同字节 Hash/Size、实际读取上限；Parser 消费不可变快照。
  - **B3-A4 Canonical Parser IR**：A0 v1.0.1 对齐的 Document / Page / Block、Warning Registry 与 parse fingerprint。
  - **B3-B TXT Preflight / Quality Gate**：严格 UTF-8、NUL / 空文本 / 类型校验、BOM 与 CRLF 规范化；Preflight 与已验证 SourceInput 强绑定。
  - **B3-C TXT Parser**：生成 CanonicalDocument；TXT 使用单个逻辑 Page 和空行分段 Block，不写物理 Page 表。
  - **B3-B/C Contract Hardening**：Preflight / SourceInput 绑定，`parser_config` 仅接受白名单项。
- **M2 Core Phase 1（Pure Chunking）已完成**：
  - **Native Fixed Chunker**：Character 长度单位、固定窗口与 overlap。
  - **Character Length Counter**：Python Unicode code point 计数。
  - **CanonicalChunk / SourceSpan**：Document-global + Chunk-local 双坐标与精确来源校验。
  - **ChunkingRequest Block Range Overlap**：非空 Block 范围重叠拒绝；零长度 Block 与 separator gap 允许。
  - **Provider Registry**：Native Fixed 可用；LangChain / token 状态明确。
  - **Tiktoken Offline Cache Integrity Guard**：实际缓存文件 + SHA-256 校验；未验证 hash 时阻塞。
  - **TXT Parser → CanonicalDocument → Native Fixed Chunking** 纯内存集成测试通过。
- **尚未开始 / 阻塞**：
  - **B3-E**：ParsingFacade / M05 Worker / Persistence / Data Readiness
  - **M2 Persistence / M05 Worker 集成**：NOT IMPLEMENTED
  - **Tiktoken 0.14.0 真实 Token 模式**：BLOCKED；`cl100k_base` / `o200k_base` trusted SHA-256 未核实，`expected_sha256=None`
  - **LangChain Fixed / Recursive**：BLOCKED
  - **LlamaIndex**：Contract Only
  - **PDF Parser**：PyMuPDF License Gate
  - **Markdown Parser**：Not Implemented
- **RAG 实验基础**：RAG Dossier、Execution Run/Step/Job/Worker、Runtime 事件与 Evidence State 已形成基础能力。
- **统一执行运行时**：M05 提供 Run/Step/Job/Attempt/Event、Worker、Lease、Retry、Cancel 与 Recovery。
- **后续演进**：B3-E Parsing Worker、Data Readiness、M2 Persistence、真实 Token/LangChain Chunking、Embedding / Vector / Retrieval / Evaluation。

> 当前边界：B3 TXT Parser 与 M2 Core Phase 1 纯 Chunking 已实现，但不代表 ChunkSet Persistence、正式 Chunking Run、真实 Token/LangChain Chunking 或完整 RAG Ingestion → Chunking → Embedding → Retrieval Pipeline 已完成。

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
- 默认使用规则模拟 Provider；真实外部模型调用默认关闭
- pgvector 预留在向量索引演进路径中

## 目录结构

```text
apps/web/                 React + TypeScript 工作台
apps/android/             Android 客户端（规划中）
services/api/             FastAPI + PostgreSQL
  app/modules/            按业务职责划分（capture/knowledge/dossier/page/artifact/chat/dingtalk/execution/evaluation/rag）
  migrations/             Alembic 迁移
  tests/                  pytest（真实 PostgreSQL 测试库 workbench_test）
docs/                     架构、治理、路线图与实施记录；入口见 docs/README.md
personal-arsenal/         可移植的工程资产库与 Topic 文档
products/                 三个平级产品定位
skills/                   知识分析 Skill 文档
scripts/                  workbench.sh / backup.sh / restore.sh
infra/langfuse/           独立、按需启动的 Langfuse Observability 部署
reports/                  FEATURE_HISTORY.md 已跟踪；其他本地报告默认 Git 忽略
backups/                  本地备份（Git 忽略）
```

## 数据、备份与本地目录

```bash
./scripts/backup.sh                       # 数据库 + .data/uploads + 配置副本 + 迁移版本
./scripts/restore.sh backups/<stamp>     # 恢复到 workbench_restore 并校验行数
```

**备份说明：** 当前备份脚本覆盖数据库、上传文件与配置；RAG Source 文件的备份覆盖持续完善中，详见 [RAG Lab Dataset / Source 实施记录](docs/implementation/rag-lab-b2-dataset-source-closeout.md)。

本地运行数据位于 `services/api/.data/`（uploads、rag-storage、artifacts 等），由 `.gitignore` 忽略，不应提交。

## 文档

统一入口：[docs/README.md](docs/README.md)

- [工程上下文](PROJECT_CONTEXT.md)
- [Infrastructure Commit 1 阶段存档](docs/archive/infrastructure-commit1-v1.md)
- [Infrastructure Commit 1 施工日志](docs/implementation/infrastructure-commit1-construction-log-20261206.md)
- [Project Archive Index](docs/archive/README.md)
- Obsidian `80-Memory/六大核心工程能力 Baseline.md`（v1.0.1，仓库外权威 Baseline）
- Obsidian `80-Memory/基础设施三个commit.md`（v2.0，仓库外设计文档）
- [RAG Lab Dataset / Source 实施记录](docs/implementation/rag-lab-b2-dataset-source-closeout.md)
- [Langfuse Observability Phase 1 验收归档](docs/implementation/langfuse-observability-phase-1.md)
- [Langfuse 部署与使用说明](infra/langfuse/README.md)
- [Infrastructure Control v1](docs/implementation/infrastructure-control-v1.md)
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

## 治理

Project Owner 拥有最终决策、授权与发布权；AI Agent 在明确授权范围内实施。Commit / Push 需要单独授权。

Claude Code 项目权限策略见 [docs/governance/claude-code-permission-policy.md](docs/governance/claude-code-permission-policy.md)；权限配置不替代 Owner 授权，Git Push 在工具层仍需确认。
