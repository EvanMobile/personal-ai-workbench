# Personal AI Workbench 工程上下文

> 本文件是 Personal AI Workbench 的综合工程上下文入口。它描述可验证的代码与文档事实、已确认的设计、候选方案和待解决差异。接手任务时仍必须检查当前代码和 Git 状态；本文件不替代实现证据。

## 状态标记

- **CONFIRMED**：由当前代码、测试、Git 历史或可靠文件证据验证。
- **DECIDED**：设计方向已确认，但不表示已经实现。
- **PENDING**：未完成、未验证、信息冲突或有待 Owner 确认。
- **PROPOSED**：候选方案，尚未批准为项目决策。
- **DEPRECATED**：已经废弃的方案或历史决策。

信息冲突时，最新明确的 Owner 决策优先；代码和可重复运行结果说明实现状态；本存档记录经核对后的上下文；历史讨论和 Agent 建议只作为参考。若实现事实与架构意图冲突，应同时记录两者并提交审查，不能静默改写其中一方。

## 00-A. 2026-12-01 当前状态修订（当前施工以本节为准）

- **CONFIRMED — B2 Dataset / Source 核心已验收：PASS WITH WARNINGS。** 正式记录见 [B2 Dataset / Source 正式验收记录](docs/implementation/rag-lab-b2-dataset-source-closeout.md)。**M1-B 整体 NOT READY；B3 完整施工 NOT READY。** 不得把 B2 核心通过当成 M1-B 或 B3 通过。
- **CONFIRMED — B2 核心证据：** Dataset/Source API、Storage、SHA256、去重、异常补偿、FE 与测试已实现；只读数据库查询确认 2 Dataset / 2 Source，Source 文件 size/SHA256 与 DB 一致。完整后端测试 **269 passed 为历史记录，本轮未重跑**。
- **WARNING — B2 未关闭项：** Backup/Restore 未覆盖 `.data/rag-storage` 的 Source 文件；MD 尚未被 B2 接收；B3 Parser/Page/Worker/ParsingFacade/Verified Source Snapshot 未实现；PyMuPDF License 未决。
- **CONFIRMED — Permission Policy：** 项目共享配置 `.claude/settings.json` 当前为 144 Allow / 179 Ask / 89 Deny；正式记录见 [Claude Code Permission Policy](docs/governance/claude-code-permission-policy.md)。P1 只读 `psql` 仍 Ask；P3/P4/P5 仍有复杂 Shell/跨目录/组合命令限制；`/permissions` UI 未验证。
- **CURRENT — 下一阶段：** 先完成 B3-A 前置条件与契约（M03 Shared UoW、Page Schema、`parse_run_id` 唯一约束、Verified Source Snapshot）；需 Owner 明确授权，不得直接把 B2 核心验收转换为 B3/M2 开工。
- **DOCS：** [docs/README.md](docs/README.md) 为统一文档索引。B3/M2/Contract/ADR 已纳入项目文档目录，仍按设计/契约状态标记；实现状态以各文档标记为准，Git 提交状态以实际 Git 历史为准；不得当作已实现事实。

## 00-C. 2026-12-03 FE Design System / Infrastructure 状态

- **CONFIRMED（代码，未提交）**：Web FE 使用 `apps/web/src/styles.css` 的 FLEXOKI Base Primitive + Semantic Tokens（含 legacy aliases）；Dark 默认，Light 为 provisional；`ThemeProvider`/`ThemeSwitcher` 与 `index.html` 首屏主题脚本一致；图标统一经 `Icon.tsx`（`lucide-react`）输出。
- **CONFIRMED（边界）**：Engineering Capability Registry 是静态能力目录，不调用运维 API、不轮询；Local Infrastructure Ops 复用真实 `GET /api/v1/infrastructure/status` 与 Start/Stop/Restart API，局部 Provider 仅在页面挂载时轮询。
- **CONFIRMED（响应式）**：760px Chat 为 Overlay Drawer；940px 隐藏 Context Panel；Stage B 截图检查页面横向溢出均为 0。
- **PENDING（提交/验证）**：FE 工作区尚未提交；`App.tsx`/`types.ts` 当前整体版本含 Personal Knowledge 变更，Stage B 不拆分/不暂存。阶段存档见 [FE Design System / Infrastructure](docs/archive/fe-design-system-infrastructure-v1.md)。
- **DEFERRED / 限制**：Light 色板未最终验收；Vite chunk >500 kB 警告；Page WorkSession 截图因无 Page 数据未采集。

## 00-D. 2026-12-06 Infrastructure Commit 1 状态

- **CONFIRMED — Commit 1 六域能力体系已实现（当前工作区，未提交）**：六域 61 项一级能力、628 项二级能力接入 Web FE；数据源为 `apps/web/src/infrastructure/engineeringCapabilities.ts`，内容 i18n 为 `src/i18n/engineeringCapabilities.ts` 与 `src/i18n/engineeringUi.ts`。
- **CONFIRMED — 数据核验**：状态 `introduced 1 / in-progress 15 / planned 27 / evaluate 10 / insufficient 8 / rejected 0`；策略 `core 43 / planned 9 / conditional 6 / optional 3 / excluded 0`；行业需求 `core-required 43 / foundational-engineering 12 / advanced-specialization 6`；证据 `expert-judgment × 61`，验证 `pending-sample × 61`。
- **CONFIRMED — SubCapability.kind**：使用显式 `SUB_CAPABILITY_KINDS` 映射覆盖 609 个唯一名称；628 实例计数 `capability 448 / parameter 17 / concept 84 / technology 79`；未映射名称抛错，不再默认 capability。
- **CONFIRMED — crossDomainLinks**：按 Baseline 展开斜杠/范围简写后共 277 项有效一级能力关联；本次恢复 80 项；非能力引用 12 处（9 个主题、10 个能力）未写入链接；2 处不确定引用未推断映射。
- **CONFIRMED — 导航与 UI**：四个同级入口（Architecture Overview、Core Engineering Capabilities、Ecosystem & Developer Infrastructure、Local Operations）；「六大核心工程能力」下新增六个领域级子节点；六域 3×2 主页面；双栏详情四区；三色灯；legacy 八域路由归一；导航状态以当前 URL 为权威，生态分组普通路由不自动折叠。
- **CONFIRMED — 验证**：`pnpm build` PASS；`check:i18n` 5/5；`check:engineering` 19/19；`check:rag-i18n` / `check:chat-commands` / `check:rag-polling` 均 3/3；`git diff --check` PASS；浏览器页面验证无运行时异常。
- **CONFIRMED — 审查状态**：六域数据与代码完整性、kind 四类、crossDomainLinks 277 项、详情页 UI、生态分组修正已审查通过；导航与路由同步已实现；领域级导航补齐已实现，已通过 ChatGPT 最终审查；FE 运行环境已恢复。
- **CONFIRMED — 代码提交**：Commit 1 code 已提交为 `82209cffae11920146a66476e679ed096d408d35`（message：`feat(infrastructure): deliver six-domain capability registry`）。
- **PENDING — 文档提交**：6 份 Commit 1 文档尚未提交；文档提交后更新最终 hash。
- **PENDING — Baseline 与后续 Commit**：Obsidian Baseline v1.0.1 仍标记 `ChatGPT final review pending`；Commit 2 Architecture Overview 完整画布未实施；Commit 3 第三方技术深度能力映射未实施。
- **CONFIRMED — 领域级导航（2026-12-06 补齐）**：左侧「六大核心工程能力」下新增 LLM / Agent / Harness / RAG / Evaluation / Software Systems 六个领域子节点；直接刷新领域详情 URL 时基础设施与能力分组自动展开，当前领域节点选中；前进/后退一致；生态分组折叠保持规则不变。**PASSED — ChatGPT 最终审查。**
- **存档**：[Infrastructure Commit 1 阶段存档](docs/archive/infrastructure-commit1-v1.md)、[施工日志](docs/implementation/infrastructure-commit1-construction-log-20261206.md)、[Project Archive Index](docs/archive/README.md)。
- **边界**：以上为当前工作区事实，不代表 Git 已提交或 Baseline 已最终冻结。

## 00. RAG Lab 当前状态（2026-11-30，历史段落）

- **CONFIRMED — M1-A 已完成**：Execution & Dossier Foundation、M05 Runtime/Worker、M06 Facade、M01 RAG API、RAG FE、Evidence State 已实现。M05 是唯一 Execution Runtime，不建立第二套任务系统。
- **CONFIRMED — M1-B/B1 已冻结并提交**：B1 六表、唯一 Migration `8e66bec94618`、Parser Protocol/IR、M03 Dataset/DocumentSet/Document/Block Services 已完成；B1 已提交于 `427a8ed`；当前推送状态以 Git 查询为准。
- **HISTORICAL — B1 冻结记录**：B1 验收时的测试记录为 **200 passed**。
- **CONFIRMED — M05 Runtime Enhancement 已完成并通过源码级验收**：
  - 严格 JCS Canonical JSON，Python int 安全整数边界已修复；
  - `legacy_json_fingerprint` 保留旧 `json.dumps` 语义；
  - 新 Multi-Job `creation_fingerprint` 使用 JCS；
  - transaction-aware Lease Guard 已实现；
  - Atomic Multi-Job Creation 已实现；
  - M05 Shared UoW 接口已实现；
  - 完整后端测试 **269 passed**（PostgreSQL 17.12，历史记录）；未新增 Migration；已提交于 `536f2e4`。
- **WARNING — M05 hash 字段语义**：`execution_runs.idempotency_payload_hash` 当前承载旧单 Job Legacy Hash 与新 Multi-Job Creation Fingerprint 两种语义。跨 API 复用相同 idempotency key 必须 fail closed；未来统一迁移需要版本化设计。
- **WARNING — Shared UoW 尚未端到端**：M05 接口已完成；M03 `DocumentSetService` 尚未 transaction-aware，M06 尚未形成真实 ParsingFacade Shared UoW。不得把 M05 接口完成写成 B3 端到端 UoW 已完成。
- **WARNING — B3 尚未实现**：B3 Parser Result Persistence、Source Snapshot、Parser/Page/Worker/Inspection UI 尚未编码；B3 Design v1.2.0 仍待最终实施契约确认。
- **WARNING — M2 尚未实现**：M2 Chunking 尚未编码；必须在 B3 验收通过后才允许开工。
- **CONFIRMED — B2 核心已验收（2026-12-01）**：B2 Dataset / Source 核心 **PASS WITH WARNINGS**；M1-B 整体 **NOT READY**；B3 完整施工 **NOT READY**。正式记录见 [B2 Dataset / Source 正式验收记录](docs/implementation/rag-lab-b2-dataset-source-closeout.md)。不得把 B2 核心通过当成 M1-B 或 B3 通过。
- **CONFIRMED — B0.2 Output Data Audit 已完成（2026-11-27）**：结论 **READY WITH CONSTRAINTS**；审计报告已生成。
- **CONFIRMED — 数据库状态**：PostgreSQL 17 为当前数据库；`workbench` 已应用 Migration `8e66bec94618`；SQLite 不是当前方案；pgvector 是后续方向，当前尚未启用。
- **CONFIRMED — 决策记录**：`docs/decisions/` 已有 ADR-0001（Chunking Provider / Length Unit / PDF Page），已纳入项目文档目录；实现状态以 ADR 标记为准，Git 提交状态以实际 Git 历史为准。
- **CONFIRMED — 当前测试状态**：完整后端测试 **269 passed**；当前后端测试收集为 269；不得再写 213 或 RAG-only 测试数。
- **CURRENT — Worktree（2026-12-01，本轮文档提交后）**：0 tracked modified、6 untracked（2 个 `.serena` 文件 + 4 份 B3/M2/Contract/ADR 设计文件）、0 staged；具体以 `git status --short` 为准。
- **NEXT — 当前施工顺序**：
  1. Documentation / Context Alignment — 完成
  2. M05 Runtime Enhancement — 完成
  3. B2 核心 Closeout — 完成（PASS WITH WARNINGS）
  4. B3-A 前置条件 / 契约 — 下一步（需 Owner 授权）
  5. B3 Parser Implementation
  6. B3 Acceptance
  7. M2 Chunking
- **边界**：B2 核心 Closeout 已完成（PASS WITH WARNINGS）；M1-B 整体与 B3 仍 NOT READY；M05 端到端 Shared UoW 仍需 M03/M06 适配；B3 未验收前不开始 M2；设计完成不等于代码完成。
- **CONFIRMED — Framework-first**：优先使用合适成熟框架，同时保留 Workbench Canonical Data Model；不得以 Provider/框架替换 Workbench 核心数据契约。
- 详见 [B2 Dataset / Source 正式验收记录](docs/implementation/rag-lab-b2-dataset-source-closeout.md)、[文档索引](docs/README.md)、[Permission Policy](docs/governance/claude-code-permission-policy.md)、[M1-B/B1 Final Acceptance](docs/implementation/rag-lab-m1-b-b1-acceptance.md)、[Current Status Snapshot（历史）](docs/implementation/rag-lab-current-status-2026-11-30.md)。
- B3 Parser Design、M2 Chunking Design、B3 → M2 Contract、ADR-0001 已纳入项目文档目录；仍为设计/契约，不作为实现事实。

### 文档权威关系

- Owner 决策 / ADR：产品方向与架构决策。
- 源码 / Tests / Migration / Git：当前实现事实。
- B3/M2 Design / Contract：详细设计契约；pending review 时不是实现事实。
- 本文件：Agent 当前施工上下文与入口；与代码冲突时先按代码核查并记录。
- README：项目介绍、入口与文档导航。
- Project Snapshot / Acceptance / Handover：历史过程与阶段存档；不覆盖历史。

## 治理文档入口与当前施工边界

- **DECIDED**：当前工程周期以 Project Owner 批准的 **Frozen Engineering Scope v1.0** 为施工边界；七个施工模块、产品级工程要求、最终交付标准和排除范围见 [`docs/governance/frozen-engineering-scope-v1.0.md`](docs/governance/frozen-engineering-scope-v1.0.md)。增加范围须经 Project Owner 明确批准。
- **DECIDED**：协作遵循 **Human-Owned Engineering, AI-Assisted Implementation**；职责、Knowledge Mastery、Learning Gate 和 Milestone Capability Review 见 [`docs/governance/human-owned-engineering.md`](docs/governance/human-owned-engineering.md)。
- **CONFIRMED**：Knowledge Mastery L1-L4 与本文件的 L1/L2/L3 Minimum Sufficient Review（CR Policy）是两套不同制度；前者评估人的知识能力，后者定义代码审查深度。
- **CONFIRMED**：Frozen Scope v1.0 已按 Project Owner 提供的完整批准文本记录于治理文档。施工不得自行缩减、重新解释或扩展该范围。

## 00-B. 2026-12-03 Personal Knowledge Schema Foundation 状态

- **IMPLEMENTED（代码）**：`DossierResource`、Page/PageVersion 版本化字段、`page_version_assets(position)`、`ProcessingResult`/`PageVersionSource`、Artifact owner FK 的 ORM、Service、API 与 Alembic Migration 文件 `sf01_dossier_resources → sf02_page_version → sf03_processing → sf04_artifact_owner` 已落盘。
- **IMPLEMENTED（FE）**：Page-centric WorkSession v3（pageId 去重）、Dossier/Global Collection 浏览不建 Session、Page JSON 编辑器与内存 Draft/Save/Discard/Close 确认；旧 v2 Dossier Session 不迁移。
- **NOT APPLIED**：`workbench` 仍在 `8e66bec94618`；仓库 head `b3a2d7c41e09` 与 sf01–sf04 均未应用。应用代码在 Migration 应用前不保证运行。
- **NOT VERIFIED**：未执行 DB Migration、DB tests、API 集成测试或浏览器交互验证；`pnpm build` 与 FE checks 通过，后端静态导入/编译通过。
- **DEFERRED**：SF-07 Legacy Cleanup（`pages.dossier_id`、`current_version`、`source_asset_ids`、artifact target、`dossier_assets`）保留兼容；Page 发布工作流、管理员物理清理未实现。
- **IMPLEMENTED（收尾）**：Page API 允许无 Dossier 创建；Dossier 资源列表识别 Card/Page/RawContent/Artifact（Raw/Artifact 显示真实状态，无内容读取伪装）。
- **DEFERRED（收尾）**：ProcessingResult 生产接线——当前唯一生产 Handler 是 RAG `dossier_rollup`，不产出 Page content；未伪造接线。
- **边界**：M05 仍是唯一 Execution Runtime；RAG Dataset/Source 未进入 DossierResource；正式实施记录见 [Personal Knowledge Schema Foundation](docs/implementation/personal-knowledge-schema-foundation.md)。

## 01. 项目背景（Project Background）

**CONFIRMED**：Personal AI Workbench 是一个由多个独立产品组成的个人 AI 工作台，聚焦工程经验复现、可复用工程能力和技术知识资产。Workbench 提供统一入口、共享基础设施和跨产品协作基础；各产品保持平级并拥有自己的业务边界。

**PENDING**：尚无正式 Persona 文档。基于“个人 AI 工作台”的定位，项目所有者及其开发协作者是目标用户假设，待 Owner 确认。

项目要解决的问题包括：工程经验难以复现和验证、工程工具与方法缺乏系统沉淀、技术知识来源与整理结果难以关联和维护。产品定义分别见 `products/project-replay/README.md`、`products/personal-arsenal/README.md` 和 `products/personal-knowledge/README.md`。

## 02. 项目愿景与目标（Project Vision & Goals）

**DECIDED**：长期方向是建设 Web、Android 和 Python API 的统一工程基础，并支持 Project Replay、Personal Arsenal、Personal Knowledge 持续积累与演进。Workbench 采用 Monorepo，但不预先决定必须拆成微服务。

阶段目标：

1. **CONFIRMED**：建立仓库基线、三个平级产品的定位、总体架构说明和 API 工程基础。
2. **CONFIRMED**：API 提供健康检查、Capture 持久化入口，以及 P1.M1 的 Capture → Mock Digest → Draft → Publish → Card / Dossier / Page → Visual Artifact 纵向链路。
3. **CURRENT**：真实 Provider 摄取/处理、URL 抓取、Android 端仍未实现。RAG Lab 中 M1-A 与 B1 已完成并冻结；B2 核心已按 **PASS WITH WARNINGS** 验收，M1-B 整体与 B3 仍为 **NOT READY**；B3/M2 仍是设计/待实现；各后续步骤须先有明确契约并经授权，不把设计或未 Closeout 实现当作已交付功能。

## 03. 架构上下文（Architecture Context）

### 已实现架构

- **CONFIRMED**：Monorepo 包含 `apps/`、`products/`、`services/`、`docs/`、`scripts/`，并在仓库根目录包含可独立版本管理的 `personal-arsenal/` 工程资产库。`apps/web/` 已实现 React + TypeScript + Vite 工作台；`apps/android/` 仍为空。
- **CONFIRMED**：三个产品各有 README；Personal Knowledge 已具备 P1.M1 纵向切片实现，Project Replay 仍以产品定义为主；Personal Arsenal 已初始化全局 Catalog、Topic Manifest / 文档规范及 DingTalk Topic。Personal Arsenal 保存可复用工程资产；Personal Knowledge 保存知识解释、专业经验及整理后的知识资产。
- **CONFIRMED**：`services/api/` 使用 FastAPI、Pydantic、Uvicorn、PostgreSQL、SQLAlchemy 2.x、Alembic；`app/main.py` 注册 Capture、Knowledge、Dossier、Page、Artifact、Chat、DingTalk 路由，以及 RAG Dataset / Dossier / Run / Runtime 路由；后端模块包含 `execution`、`evaluation`、`rag`。
- **CONFIRMED**：Capture 支持文本、URL（仅保存不抓取）与 UTF-8 文本文件上传；Raw Content 持久化到 PostgreSQL，含来源、hash 与 metadata。
- **CONFIRMED**：知识流程为 Capture → Mock Digest（六节 Draft）→ 人工修订 → 人工 Publish → Knowledge Asset + Visual Artifact；Publish 仅由显式接口触发。
- **CONFIRMED**：Dossier（共享标签生成 edges）、Page（版本化 JSON 内容）与 Artifact（PNG 渲染、文件缓存、来源 hash 校验）已实现。
- **CONFIRMED（历史 P1.M1）**：后端测试 28 项通过（2026-11-20 实际运行，PostgreSQL 测试库）；Web `pnpm build` 通过。当前后端测试为 **269 passed**（完整套件，非 RAG-only）。
- **CONFIRMED**：Create Page 后前端标签页导航缺陷已于 2026-11-21 修复（`215045b`），并由前端构建与浏览器交互验证。
- **CONFIRMED**：Web 已实现全局 zh-CN / en-US 切换（默认中文，localStorage 持久化）；UI 文案集中于 `apps/web/src/i18n/messages.ts`，日期与相对时间随语言切换。
- **CONFIRMED（2026-11-24，`99463fa`）**：右侧 ChatPanel 已增加独立 DingTalk 手动消息测试入口；FE 调用 FastAPI DingTalk Router / Service，通过服务端环境变量读取群机器人 Webhook，执行关键词校验并安全反馈成功或失败。Mock 测试 10 项通过；真实消息端到端结果由 Owner 确认已送达钉钉群。实现见 `apps/web/src/components/ChatPanel.tsx`、`services/api/app/api/v1/dingtalk/` 与 `services/api/app/modules/dingtalk/`；排查和验证依据见 [DingTalk TLS 案例](personal-arsenal/topics/dingtalk/docs/01-local-python-https-tls-diagnosis.md)。
- **CONFIRMED（2026-11-24，`99463fa`）**：`scripts/workbench.sh` 在启动 API 子进程时设置 `SSL_CERT_FILE=/etc/ssl/cert.pem`。该设置仅作用于 API 子进程；API Python 已验证加载 128 个 CA，访问 DingTalk 公共 HTTPS 主机时证书链和主机名验证成功，TLS 验证保持开启。
- **CONFIRMED（2026-11-24，`e48a63a`）**：Personal Arsenal 已在仓库根目录初始化，包含全局 README、Topic Catalog、Manifest 与统一资产文档规范；DingTalk Topic 已登记并收录完整中文 TLS 故障排查案例。工程文档保留 Markdown 原始资料，供研发人员直接阅读；不与 Personal Knowledge 的职责混同。
- **CONFIRMED**：总体架构文档为 `docs/architecture/overview.md`；`docs/decisions/` 的 ADR-0001 已纳入项目文档目录。

### 规划架构

- **DECIDED**：Workbench 共享服务不承载所有产品业务逻辑；产品通过明确接口和共享能力协作。
- **DECIDED**：Personal Knowledge 的概念流程包含 Capture、Digest、Link、Publish，原始知识与整理后的知识需要可追溯关联。
- **PENDING**：未来 Capture 持久化、Ingestion Fetch/Parse/Normalize、Document 持久化及后续知识整理/检索的实体、接口、执行方式和数据流尚未确定或实现。
- **PROPOSED**：FxTwitter API 可用于 X 内容提取实验。仓库没有 Provider、FxTwitter 接入或相关实验结果。
- **PROPOSED**：LangGraph 多智能体工作流和 GPT Review Callback 是后续可研究方向；目前没有相关依赖或实现。

## 04. 架构不变量（Architecture Invariants）

以下不变量来自现有 `docs/architecture/overview.md`、产品文档和用户明确约束：

1. **DECIDED**：三个产品是平级业务产品，边界独立，不将一个产品作为另一个的子模块。
2. **DECIDED**：`apps/` 是客户端入口，`products/` 定义业务边界，`services/` 提供共享后端能力，`docs/` 保存架构与工程治理材料。
3. **DECIDED**：产品只通过明确接口和共享能力协作；没有确认的协作流程不得被实现成隐含依赖。
4. **DECIDED**：Monorepo 不等同于微服务承诺；是否拆分服务应基于实际需求另行决策。
5. **CONFIRMED**：Capture API 当前会持久化 Raw Content 并返回确认，但不抓取 URL、不执行 Fetch/Parse/Normalize、不自动触发 Digest；不得把 Capture 等同于已解析或已发布的知识资产。
6. **DECIDED**：不得以删除测试、放宽校验或隐藏异常制造虚假的通过结果。

## 05. 技术栈与选型理由（Technology Stack & Rationale）

| 技术/方向 | 状态 | 依据与边界 |
| --- | --- | --- |
| Python 3.15.2 | **CONFIRMED（本地环境）** | 用户当前本地解释器为 3.15.2；`services/api/pyproject.toml` 声明 `requires-python = ">=3.15,<3.16"`。该声明是当前工程事实，不等同于正式确定项目长期基线。 |
| Python 3.12 | **PROPOSED（曾由 Assistant 建议）** | 曾作为生态成熟度较高的候选版本提出；用户未批准为项目最终基线。 |
| 项目 Python 基线 | **PENDING** | 尚未正式决定。应在项目实际依赖引入并完成兼容性验证后评估；不得将本地版本或当前声明单独升级为不可变架构决策。 |
| FastAPI、Pydantic、Uvicorn | **CONFIRMED** | API 实际依赖与代码使用；FastAPI 提供 HTTP/OpenAPI，Pydantic 校验契约，Uvicorn 启动服务。 |
| PostgreSQL | **CONFIRMED（已实现）** | Owner 于 2026-11-19 决定采用；本地 PostgreSQL 17.12 已运行，迁移已应用，测试使用 `workbench_test`。 |
| SQLAlchemy 2.x + Alembic | **CONFIRMED（已实现）** | SQLAlchemy 2.1.9、Alembic 1.20.1、psycopg 3.3.9 已安装；迁移由 Alembic 管理。 |
| React + TypeScript + Vite | **CONFIRMED（已实现）** | `apps/web/` 工作台；构建通过（Vite 7.3）。 |
| Pillow（Visual Artifact） | **CONFIRMED（已实现）** | 知识卡片 PNG 渲染；无外部图片服务依赖。 |
| pgvector | **PROPOSED** | 仅作为未来向量检索的演进路径；当前不启用、不建表，P3 再评估。 |
| REST API | **CONFIRMED** | 当前 API 采用 HTTP 路径、JSON 请求/响应和状态码；该风格不代表全部资源契约已定。 |
| FxTwitter API | **PROPOSED** | 作为 X 内容提取实验候选接口；未接入、未验证，不得当作 Provider 决策或能力。 |
| LangGraph / Agent Runtime | **PROPOSED** | 作为未来多智能体工作流方向，尚未批准具体架构或加入依赖。 |

依赖版本以当前 `pyproject.toml` 与已安装环境为准；新增第三方依赖须有明确授权和理由。架构设计须区分“决定使用”与“已经实现”。

## 06. 工程推进历史（Development History）

### 可由 Git 识别的两个后端施工动作

Git 历史中可确认两个后端实现提交，均记录于 **2026-11-13（+08:00）**（`e123255`、`5148ecf`）；同期及之后另有若干文档与治理提交，索引见下节「相关文档动作」。核对本文档时当前日期为 **2026-11-21**，仓库证据仍不能证明这两个实现提交发生在用户所指的“昨天”。它们是目前能确认的两个具体后端施工动作；是否就是用户所指“昨天的两个动作”继续标记为 **PENDING**，不伪造日期。

#### 动作 A：FastAPI 工程骨架 — `e123255`

- **目标**：建立可运行、可测试的共享 API 工程基础。
- **实施与文件**（`git show --name-only e123255`）：新增 `services/api/.env.example`、`services/api/README.md`、`services/api/app/__init__.py`、`services/api/app/api/__init__.py`、`services/api/app/api/v1/__init__.py`、`services/api/app/api/v1/shared/__init__.py`、`services/api/app/core/__init__.py`、`services/api/app/main.py`、`services/api/app/schemas/__init__.py`、`services/api/app/services/__init__.py`、`services/api/pyproject.toml`、`services/api/tests/test_health.py`。
- **技术决策**：当次施工任务要求使用本地 Python 3.15.2、FastAPI/Pydantic、独立 `.venv` 与 Pytest；提交中 `pyproject.toml` 声明 `>=3.15,<3.16`。这证明当次实现环境/工程约束，不证明 Owner 已确定长期 Python 基线。没有数据库或 ORM 实现。
- **验证**：历史施工报告记载 2 项健康/Swagger 测试通过且依赖安装成功；提交包含 `test_health.py`。当前没有独立 CI 测试日志，故通过结果属于历史报告，不能由 Git 提交本身独立验证。
- **遗留**：SQLite 被提供的历史信息称为讨论方向，但仓库没有数据库实现；Python 最终基线仍为 **PENDING**。（2026-11-19 Owner 已决定改用 PostgreSQL，见 §05 与 §10。）
- **治理审查**：施工范围与当次授权一致，添加依赖是为满足 FastAPI/测试要求且当次获得授权；未实现未授权业务。该动作发生时没有 `PROJECT_CONTEXT.md`，因此无法遵守“开工前阅读统一上下文”以及“施工后同步上下文”的流程；历史中也没有记录当时的 14 项治理协议。其余过程证据以提交内容和当时测试报告为限，不推断未留痕的审查步骤。

#### 动作 B：CLIENT Capture API — `5148ecf`

- **目标**：提供首个可通过 Swagger 验证的 Capture 请求入口。
- **实施与文件**（`git show --name-only 5148ecf`）：新增/修改 `services/api/README.md`、`services/api/app/api/v1/client/__init__.py`、`services/api/app/api/v1/client/ingestion/__init__.py`、`services/api/app/api/v1/client/ingestion/captures.py`、`services/api/app/main.py`、`services/api/app/schemas/capture.py`、`services/api/app/services/capture_service.py`、`services/api/tests/test_capture.py`。之后经独立 Review 将状态码对齐到 HTTP 200，并补充空白字符串校验与测试；最终状态包含在该提交中。
- **实际结果**：URL/text 请求通过 Pydantic 校验后，Service 生成临时 ID，API 返回 `200 OK`；缺字段、非法 `input_type`、纯空白 `content`/`intent` 返回 `422`。没有写数据库、创建 Ingestion Task 或抓取内容。
- **验证**：历史施工报告记载提交前 Pytest 为 9 passed、`pip check` 无依赖问题、`git diff --check` 通过；测试文件包含 URL/text、422 校验、Audience 与 OpenAPI 200 断言。当前没有独立 CI 测试日志，因此运行通过结果属于历史报告，不是 Git 可独立证明的事实。
- **技术决策与原因**：同步生成确认标识对应 HTTP 200，不使用暗示异步受理的 202；Audience 为 CLIENT；输入仅支持 `url`/`text`；没有新增依赖。
- **遗留**：提交内容不持久化，Capture ID 仅为临时标识；Fetch、Parse、Normalize、Provider、后台任务等未实现。请求的业务意图及 Capture 持久化模型尚未深化。
- **治理审查**：实现与授权范围相符、未改变产品边界、未新增依赖，有测试和独立 Review，提交/推送获得了明确授权。施工当时仍没有 `PROJECT_CONTEXT.md`，上下文前置读取和后续存档要求未能满足；因此不能宣称完全符合后来建立的全部治理流程。其他未被提交、测试或会话证据覆盖的过程细节标为 **PENDING**。

### 相关文档动作

提交 `b5c3421`（`docs: update workbench project overview`，2026-11-13）仅修改 `README.md`。Git Diff 显示其更新项目总览、目录状态及文档导航；这是 README 项目介绍更新，不是 AI Agent 治理规范提交，也不计为上述两个后端施工动作。随后本任务要求 README 加入协作规范并创建本文件。

### 文档、治理与 P1.M1 提交索引（2026-11-13 至 2026-11-24）

**CONFIRMED**：以下提交由 `git log`、`git show --stat` 直接核实。前五项为文档与治理提交；`03a8382` 为 P1.M1 工程基线，`215045b` 为 Create Page 导航修复，`f01fb6e` / `ec6c7a7` 为 README 产品展示与版式修正，`4b2bd21` 为 FE 全局中英文切换，`d3d5453` 为 README 展示截图的中文最新版刷新。

| 提交 | 日期（+08:00） | 变更文件 | 说明 |
|---|---|---|---|
| `594dec5` | 2026-11-13 | `PROJECT_CONTEXT.md` | 首次建立本主存档（+189 行） |
| `05b2ecd` | 2026-11-13 | `README.md` | README 治理规范补充（+98/−48） |
| `3a2e59d` | 2026-11-14 | `skills/knowledge-analysis/SKILL.md` | ContentParser Skill v1.1（+370 行） |
| `12d119e` | 2026-11-19 | `docs/governance/` 两份新文档、`PROJECT_CONTEXT.md`、`README.md` | Frozen Scope v1.0 与 Human-Owned Engineering 落地 |
| `29e895f` | 2026-11-19 | `docs/governance/multi-model-engineering-collaboration.md` | 多模型协作约定 |
| `03a8382` | 2026-11-21 | 127 files（API / Web / docs / scripts） | P1.M1 工程基线与实现入库 |
| `215045b` | 2026-11-21 | `apps/web/src/api.ts`、`DossierDetailView.tsx`、`PagesView.tsx` | 修复 Create Page 后 Page 标签导航 |
| `f01fb6e` | 2026-11-21 | `README.md`、`PROJECT_CONTEXT.md`、4 张产品截图 | README 增加 Product Preview |
| `ec6c7a7` | 2026-11-21 | `README.md`、`PROJECT_CONTEXT.md`、`visual-artifact-card.png` | 修正 README 截图为横版布局 |
| `4b2bd21` | 2026-11-24 | 30 files（FE i18n） | 全局 zh-CN / en-US UI 切换 |
| `d3d5453` | 2026-11-24 | README 4 screenshots | 刷新为中文最新界面（含语言入口） |
| `99463fa` | 2026-11-24 | 13 files（DingTalk FE/API、Mock tests、API CA runtime） | 增加真实 Webhook 消息测试链路及 API TLS CA 启动配置 |
| `e48a63a` | 2026-11-24 | `personal-arsenal/` 8 files | 初始化 Personal Arsenal 与 DingTalk TLS 工程案例 |

**CONFIRMED**：前述提交记录按 Git 提交历史核实；`99463fa` 与 `e48a63a` 是最近完成的两个独立交付。本节保留较早文档提交时的历史上下文，不代表当前 HEAD 或当前工作区状态。

## 07. 当前项目状态（Current Project Status）

- **CONFIRMED — 已完成**：P1.M1 第一阶段纵向切片：PostgreSQL 基础设施、Capture 持久化、Mock Digest、Draft 修订、人工 Publish、Dossier、Page、Visual Artifact、Web 三栏工作台、启动/停止/健康检查脚本、备份与恢复脚本；Create Page 导航缺陷已修复；Web 全局 zh-CN / en-US 切换已完成并提交。
- **CONFIRMED — 已验证（2026-11-20）**：后端 `pytest` 28 passed（真实 PostgreSQL 测试库）；前端 `pnpm build` 通过；`./scripts/workbench.sh start` 可启动三项服务并输出 URL；备份/恢复演练已执行并通过。验证时的数据规模与当前数据库行数可能不同，不将历史数据量当作当前事实。
- **CONFIRMED — 已验证（2026-11-21）**：Create Page 修复通过 `tsc -b` + `vite build`；浏览器交互中 Create Page 能打开对应 Page，已有 Page 的打开与标签切换正常。为避免写入数据库，交互验证拦截了 POST `/knowledge/pages` 并返回既有 Page 详情；后端真实创建路径由既有测试覆盖。
- **CONFIRMED — 已验证（2026-11-24）**：FE 全局 i18n 使用 React Context + 集中词典（zh-CN / en-US 各 **462** 个消息键），零新增运行时依赖；`pnpm check:i18n` 5 项通过，`pnpm build` 通过；浏览器实测默认中文、即时切换、刷新/重开持久化、日期本地化及 480/600px Header 无横向溢出。
- **CONFIRMED — 已验证（2026-11-24）**：DingTalk Mock 测试 10 项通过；Phase 3 使用 API Python 验证 DNS、公共 HTTPS、CA 加载、证书链和 hostname；API Health / Readiness 与路由检查通过。Owner 确认真实消息在钉钉群送达，端到端验收完成。Personal Arsenal 文档与 Topic 元数据随 `e48a63a` 初始化。
- **CONFIRMED — Git 交付（2026-11-24，历史记录）**：`99463fa`（DingTalk FE/API、Mock 测试与 API CA 运行配置）先于 `e48a63a`（Personal Arsenal 结构与案例）提交。当时为本地提交；当前推送与分支同步状态以 Git 查询为准。
- **CONFIRMED — RAG Lab B1 已提交（2026-11-27 / `427a8ed`，历史记录）**：M1-B/B1（Schema/Migration/M03 Service）已完成；B1 六表、唯一 Migration `8e66bec94618`、Parser Contract、四类 M03 服务。B1 验收记录为 **200 passed**；完整后端测试 **269 passed 为历史记录**；当前推送状态以 Git 为准。
- **CONFIRMED — B2 核心已验收（2026-12-01）**：Dataset / Source API、Storage、Facade、FE、Tests 已实现并提交（`bf7f4dc`）；B2 核心为 **PASS WITH WARNINGS**，M1-B 整体与 B3 仍为 **NOT READY**；详见 [B2 验收记录](docs/implementation/rag-lab-b2-dataset-source-closeout.md)。
- **CONFIRMED — B3/M2 设计待审，未实现**：B3 Design v1.2.0、M2 Design v1.2.0、B3→M2 Contract 均等待最终架构复核；没有 Parser、DocumentPage、Chunking 代码。
- **CONFIRMED — M05 Runtime Enhancement 已完成（源码级验收，提交 `536f2e4`）**：JCS Canonical JSON、legacy hash 兼容、transaction-aware Lease Guard、Atomic Multi-Job Creation、M05 Shared UoW 接口已实现；完整后端测试 **269 passed**；无新增 Migration。
- **WARNING — M05 后续边界**：`idempotency_payload_hash` 仍承载 legacy 与 JCS 两种语义，跨 API 复用 key 必须 fail closed；M03/M06 端到端 Shared UoW 未完成。
- **PENDING — 未开始**：真实外部 LLM Provider 调用；URL 抓取；Android；完整评测；Knowledge Page Generation / Visual Generation / MCP Adapter；RAG Lab B3/B4/B5 与 M2 实现。
- **CONFIRMED — ADR**：`docs/decisions/0001-chunking-providers-tokenizer-and-pages.md` 已存在并纳入项目文档目录；没有 LangGraph、Agent Runtime 或 FxTwitter Provider。

## 08. 当前施工位置（Current Working Position）

- **CONFIRMED**：项目总体架构为 Active Baseline；P1.M1 第一阶段实现已落盘、验证、提交并推送。后续 `99463fa` 与 `e48a63a` 完成 DingTalk 消息测试链路与 Personal Arsenal 初始化；当时为本地提交，当前推送状态以 Git 为准。
- **CONFIRMED — 当前阶段（2026-12-01）**：P1.M1、DingTalk 手动 Webhook、Personal Arsenal、RAG Lab M1-A、B1、M05 Runtime Enhancement 与 B2 Dataset/Source 核心已完成；B2 核心验收为 **PASS WITH WARNINGS**，M1-B 整体与 B3 完整施工仍为 **NOT READY**；B3/M2 尚未实现。
- **CONFIRMED — 边界**：真实外部 LLM 调用仍未授权，默认 Mock Provider；URL 不抓取；PostgreSQL 是当前数据库，SQLite 不使用；M05 是唯一 Execution Runtime。
- **CONFIRMED — 门禁**：M05 接口完成不等于 B3 端到端 Shared UoW 完成；B2 核心 Closeout 已完成并记录 W1–W4 警告；M1-B 整体与 B3 仍 NOT READY；B3 未验收前不开始 M2；设计完成不等于代码完成。
- **PROPOSED — 待讨论**：Personal Arsenal 后续可评估 LLM 驱动的工程资产综合消化与图文报告生成，使工程文档、源码、Git 历史和验收证据可组织为面向 FE 阅读的技术报告。尚未形成产品决策；Schema、数据库结构、Renderer 与任务流水线均留待单独讨论，不属于当前实现。
- **下一步 — 当前施工顺序**：
  1. Documentation / Context Alignment — 完成
  2. M05 Runtime Enhancement — 完成
  3. B2 核心 Closeout — 完成（PASS WITH WARNINGS）
  4. B3-A 前置条件 / 契约 — 下一步（需 Owner 授权）
  5. B3 Parser Implementation
  6. B3 Acceptance
  7. M2 Chunking

## 09. 遗留问题与技术债务（Pending Issues & Technical Debt）

1. **PENDING**：项目最终 Python 基线尚未决定；当前本地为 3.15.2，`pyproject.toml` 要求 `>=3.15,<3.16`。Python 3.12 是 Assistant 曾建议的候选，未获用户最终批准。
2. **CONFIRMED（已实现）**：PostgreSQL 17 已作为基础关系数据库运行；Schema 由 Alembic 管理；备份/恢复脚本已完成一次空库演练。剩余债务：索引与查询优化、pgvector 评估。
3. **PENDING**：无法由提交时间验证两项后端动作是“昨天”发生的；Git 记录日期均为 2026-11-13。
4. **PENDING**：Capture 已持久化 Raw Content 并对相同来源做 hash 去重；但 Ingestion Task 生成、后台重试、失败恢复与 URL 抓取后的处理仍未设计。
5. **PENDING**：输入类型扩展、URL 规范化、Provider 选择、来源证据及错误契约待需求确认。未来实现 URL Fetch 时按风险核对目标地址、重定向、超时和响应大小；当前不引入额外安全架构或基础设施。
6. **CURRENT**：`apps/web/` 已实现；`apps/android/` 仍为空；ADR-0001 已纳入项目文档目录。
7. **PROPOSED**：FxTwitter 是候选实验接口，不代表其可用性、合规性或项目采纳已验证。
8. **PENDING**：Page 追溯仅有 `model` / `renderer`，缺少 provider / processing_mode / is_mock / prompt_version；Visual Artifact 目前只支持 `knowledge_asset`，且渲染器是单一 Pillow 实现。这两项是下一阶段生成服务的前置缺口。

## 10. 重要架构决策（Important Decisions）

- **DECIDED**：三大产品平级、边界独立；共享服务不得吞并产品业务逻辑。
- **DECIDED**：现阶段采用 Monorepo，不承诺微服务拆分。
- **CONFIRMED**：当前 API 使用 FastAPI/Pydantic 与 REST 风格 HTTP 接口。
- **CONFIRMED**：Capture 当前成功状态为 200，并持久化 Capture 与 Raw Content；URL 不抓取、不自动触发 Digest，也不代表后台任务。
- **PROPOSED（曾由 Assistant 建议）**：Python 3.12 曾作为候选方案提出，用户未批准为最终基线。
- **PENDING**：项目 Python 基线尚未正式决定；当前本地为 3.15.2，工程声明为 `>=3.15,<3.16`。应在依赖引入并验证兼容性后由 Owner 决定。
- **DECIDED / CONFIRMED**：采用 PostgreSQL 作为基础关系数据库；数据访问采用 SQLAlchemy 2.x、迁移采用 Alembic；已实现并通过测试。
- **PROPOSED**：FxTwitter、LangGraph/GPT Review Callback 是待评估方向，不得当作批准或已实现。

## 11. AI Agent 施工契约（Agent Engineering Contract）

### 角色

- **Project Owner**：项目所有者，拥有最终决策权、授权权和验收权。
- **Chief Architect**：ChatGPT，负责架构指导、上下文治理、施工任务设计和 Review；不取代 Owner 的决定。
- **Implementation Agents**：Codex、Gemini、DeepSeek 等，按任务授权实施代码、测试与文档变更。

### 所有 Agent 必须遵守

1. 开工前阅读本文件，并检查当前实际代码、Git 状态和相关文档；存档不能代替代码核实。
2. 只修改授权文件和范围；不得自行扩展需求或改变核心架构。
3. 不擅自增加第三方依赖；发现冲突或需求歧义应暂停并报告。
4. 遵循现有风格和模块职责，提供可复核的测试/验证证据。
5. 报告每个修改文件、原因、关键位置、测试结果、遗留事项和架构偏差。
6. 按授权同步必要上下文；上下文与代码不一致时记录差异并请求审查。
7. 未获 Owner 明确授权不得 Commit 或 Push。
8. 不得删测试、降低校验、吞掉异常或伪造成功结果。

## 12. 变更与审查协议（Change & Review Protocol）

1. 发现架构问题时先提出问题、原因、影响和可选方案；未经授权不实施架构变更。
2. 需要决策或范围不清时，暂停受影响的工作并提交 Project Owner 决定；Chief Architect / GPT 可以提供分析、方案比较和 Review 意见，但不拥有独立的 Owner 决策或授权权力。
3. 实施后提供完整 Diff、验证命令与结果、范围检查和未解决风险。
4. GPT Review 检查实现与设计的一致性、模块职责、依赖变化、异常处理、测试质量和技术债务；Review 是建议与证据，不是 Owner 批准。
5. 核心架构变更由 Project Owner 最终确认。提交、推送、发布等操作遵循每项任务的明确授权。
6. 所有工程变更应可审查、可验证、可回滚；不得通过隐藏变更或改写历史规避审查。

### Minimum Sufficient Review（CR Policy）

审查深度与改动风险匹配，默认 L1；仅在具体风险需要时升级。不得无理由扫描全仓、重复可靠验证或默认要求完整 Diff。

- **L1 — Lightweight Review**：适用于文档、README、`PROJECT_CONTEXT.md` 和低风险配置。检查修改文件、Diff 摘要、政策符合性、重要内容准确性及明显遗漏/不一致；不做无关全仓扫描，不复现完整 Diff。
- **L2 — Targeted Code Review**：适用于 API、Service、Schema、业务逻辑和数据库改动。检查变更代码及必要上下游、架构边界、异常与边缘情况、相关测试；默认只运行相关测试。
- **L3 — Deep Architecture Review**：适用于核心架构、依赖体系、跨模块或安全敏感改动。检查相关调用链与数据流、系统边界和依赖影响、架构一致性、安全/稳定性及回归风险；按具体疑点扩展范围。
- **升级原则**：按实际风险自动选择级别；说明扩大审查范围的理由。优先给出简洁摘要、验证证据和关键代码位置；仅在必要时展开完整 Diff。

## 13. 工程交接协议（Handover Protocol）

每个 Agent 交付时应提供：任务目标、完成内容、修改文件、关键代码位置、测试/验证证据、未完成事项、遗留问题、架构偏差和下一步建议。交接记录必须区分事实、决策、候选方案和未知事项，使新 Agent 无须依赖原始聊天即可从本文件与代码继续工作。

## 14. 下一步行动（Next Actions）

### 14.1 当前 RAG Lab 施工顺序（2026-12-01）

1. **Documentation / Context Alignment**：README、本文件、Roadmap、当前状态快照对齐；本轮完成文档与 API/权限索引统一。
2. **M05 Runtime Enhancement**：已完成并源码级验收；JCS/legacy hash、Lease Guard、Atomic Multi-Job、M05 Shared UoW API 已落地；端到端 M03/M06 UoW 仍待后续。
3. **B2 核心 Closeout**：已完成（**PASS WITH WARNINGS**）；M1-B 整体仍 **NOT READY**，警告与未关闭项见 [B2 验收记录](docs/implementation/rag-lab-b2-dataset-source-closeout.md)。
4. **B3-A 前置条件 / 契约**：M03 Shared UoW、Page Schema、`parse_run_id` 唯一约束、Verified Source Snapshot；需 Owner 明确授权。
5. **B3 Parser Implementation**：等待 B3-A、MD 契约与 PyMuPDF License Gate。
6. **B3 Acceptance**：真实 Parser/Page/Block 数据通过门禁。
7. **M2 Chunking**：B3 验收通过后才开始。

### 14.2 历史 Next Actions（保留记录）

0. **CONFIRMED**：Frozen Engineering Scope v1.0 和 Human-Owned Engineering 治理文档已落入 `docs/governance/`；后续施工应按 Phase → Milestone → Task 依赖关系规划，并遵守学习门槛、Milestone Review 和既有 CR Policy。

1. **PENDING**：Project Owner 审阅本上下文与 README，确认项目 Python 基线；3.12 仅为曾提出的候选，3.15.2 是本地环境，工程声明为 `>=3.15,<3.16`。
2. **CONFIRMED（已实现）**：PostgreSQL 17 为当前数据库基线，SQLAlchemy 2.x + Alembic 已落地。M1-A 六表及既有业务表已应用；B1 六表与 Migration `8e66bec94618` 已应用到 `workbench_test`，并已应用到当前开发库 `workbench`。后续 Schema 变更须新增 Alembic migration 并经授权。
3. **PENDING**：Capture 持久化与去重已实现；Ingestion Task、URL 抓取、Fetch/Parse/Normalize 以及失败重试语义仍未设计。
4. **PROPOSED**：在 Provider 选择获批后，单独设计 X 内容提取实验；不得直接把 FxTwitter 接入生产路径。
5. **PENDING**：`apps/web/` 已实现；Android 与 LangGraph/GPT Review Callback 仅在需求和架构获批后排期。

6. **CONFIRMED（历史记录）**：Owner 曾受理 D1（本文档事实性修订）与 D2（四份规划文档审查与授权机制），当时不批准 P1.M1 编码与 Commit/Push；后续 P1.M1 已获独立施工授权，并于 `03a8382`、`215045b` 完成基线与修复。

7. **CONFIRMED（2026-11-19）**：Owner 批准七模块职责与依赖、Personal Knowledge 对象生命周期两份文档为当前架构基线；Owner 决定采用 PostgreSQL 作为基础关系数据库（SQLAlchemy 2.x + Alembic 方向）。P1.M1 实施准备已收敛为 v0.3。

8. **CONFIRMED（2026-11-20 / 2026-11-21）**：P1.M1 第一阶段完成并通过本地端到端验证（后端 28 tests、前端 build、启动脚本、备份恢复演练）；`03a8382` 建立工程基线，`215045b` 修复 Create Page 导航。真实外部 LLM 调用仍未获授权。

9. **PENDING（未授权）**：Knowledge Page Generation Service、Knowledge Visual Generation Service、MCP Adapter 尚未开始；当前评估为 Page/Visual 部分就绪、MCP 未就绪。开工前须由 Owner 派发 Task 并确认相关 Provider/同步或异步策略。

10. **CONFIRMED（2026-11-21）**：README `Product Preview` 已完成（`f01fb6e` / `ec6c7a7`），使用 4 张横版展示图于 `docs/assets/screenshots/`；完整 Artifact PNG 作为链接保留。该项为展示文档，不改变功能边界。

11. **CONFIRMED（2026-11-24）**：FE 全局 i18n 已完成并提交（`4b2bd21`，30 files）：React Context、zh-CN / en-US 即时切换、localStorage 持久化、日期/相对时间本地化；集中词典 **462** 个消息键，`check:i18n` 5 项检查，零新增运行时依赖。真实 Provider、后端错误详情与生成内容仍按各自语言/数据原样呈现。

## 15. 规划文档基座与审批状态（Planning Document Baseline）

**本节记录 2026-11-19 至 2026-11-21 的规划文档基座、审批状态与并存差异；除 Owner 已明确的 PostgreSQL 决定、P1.M1 基线提交及由此同步的事实状态外，不改变其他既有状态判定，也不构成对未决事项的裁决。**

### 15.1 规划文档入库与审批状态（CONFIRMED）

- **CONFIRMED**：以下 4 个文件此前长期处于未跟踪状态，已于 2026-11-21 随 P1.M1 工程基线提交 `03a8382` 纳入 Git：
  - `docs/architecture/module-responsibilities-and-dependencies.md`
  - `docs/architecture/personal-knowledge-object-lifecycle.md`
  - `docs/roadmap/engineering-roadmap-v1.0.md`
  - `docs/roadmap/p1-m1-implementation-preparation.md`
- **CONFIRMED**：纳入 Git 不等于文档获批。七模块职责与依赖、Personal Knowledge 对象生命周期两份文档已于 2026-11-19 获 Owner 批准为架构基线；工程路线图与 P1.M1 实施准备仍为 **PROPOSED**。
- **PENDING**：路线图与 P1.M1 实施准备是否转为正式批准文档，仍待 Owner 决定。

### 15.2 审批状态

| 文档 | 角色 | 文档自述状态 | Owner 审批状态 | Git 状态 |
|---|---|---|---|---|
| 七模块职责与依赖 | M01–M07 协作边界 | 未标注 | **Owner 已批准（2026-11-19）**，当前架构基线 | 已提交（`03a8382`） |
| Personal Knowledge 对象生命周期 | M02 对象归属与生命周期 | 未标注 | **Owner 已批准（2026-11-19）**，当前架构基线 | 已提交（`03a8382`） |
| 工程路线图 v1.0 | P1–P4 与首个 Task Brief | **PROPOSED** | 保持 PROPOSED | 已提交（`03a8382`） |
| P1.M1 实施准备 | 基础设施与业务方案、接口草案、测试要求 | **PROPOSED** | 保持 PROPOSED；第一阶段实现已落盘并提交（`03a8382`），待验收 | 已提交（`03a8382`） |

### 15.3 技术选型授权口径

- **PROPOSED — 待 Owner 确认**：曾讨论的“折中授权制”（涉及数据外发、费用、第三方服务、长期数据格式与外部契约的事项由 Owner 决定；局部实现方案由 Agent 提出论证、经 Owner 授权后执行）目前仍是建议，**不是已批准的项目制度**。
- **CONFIRMED — Owner（2026-11-19）**：DSH 是 Implementation Agent，可在明确授权范围内自主分析、编码、测试和处理普通实现细节。该原则不改变“折中授权制”整体仍为 PROPOSED 的状态。
- **CONFIRMED**：该建议不构成对 Provider、Web 技术基线或其他未决选型的批准；PostgreSQL 已由 Owner 单独决定（§05），相关事项保持本文件既有状态不变。
- **CONFIRMED**：`docs/roadmap/p1-m1-implementation-preparation.md` 已按 v0.3 修订（2026-11-19）：采用 PostgreSQL 基线，不再包含“不需要 Owner 决策”“本次已解决”表述；路线图门禁措辞保持原文，见 15.4 CF-1。

### 15.4 口径冲突记录（含已解决与未决，不得静默改写）

| 编号 | 冲突内容 | 现状 | 处理约束 |
|---|---|---|---|
| **CF-1** | 路线图 P1.M1 依赖列要求 Owner 先确认持久化/迁移、Provider/模型、Web 基线，“不得由施工 Agent 暗选”；`human-owned-engineering.md` 允许 Agent 做可逆实现选择 | 实施准备已修订（v0.3），不再声称“不需要 Owner 决策”；路线图门禁措辞与 `human-owned-engineering.md:22` 的解释仍未统一 | 以更严格者为准；两份文本的措辞统一须 Owner 授权 |
| **CF-2** | ~~SQLite：本文件 §05/§09 为 PENDING；实施准备默认采用标准库 `sqlite3` 方案~~ | **已解决（2026-11-19）**：Owner 决定采用 PostgreSQL；本文件 §05/§09/§10 与实施准备已同步，SQLite 不再作为当前方案 | — |
| **CF-3** | Provider：实施准备曾称 Owner 已明确允许 OpenAI，仓库内无独立授权记录；初始模型 `gpt-6.2-sol` 未经仓库证据验证 | 未决；实施准备 v0.3 保持“待核实”，但授权本身仍未确认 | 保持待确认；不得把转述当作已核实授权 |
| **CF-4** | 术语 `M0.2` / `M02` 在路线图与对象生命周期文档中混用，仓库无其定义 | 未决 | 先确认指代，再统一写法；不得自行补定义 |
| **CF-5** | Frozen Scope 交付标准要求 ADR；`docs/decisions/` 曾为空 | ADR-0001 已创建并纳入项目文档目录；正式审批/入库记录仍需完善 | 不得以其他文档替代 ADR 交付标准 |

### 15.5 当前门禁（CONFIRMED）

- **Current RAG Gate（2026-12-01）**：Documentation/Context Alignment（完成）→ M05 Runtime Enhancement（完成）→ B2 核心 Closeout（完成，PASS WITH WARNINGS）→ B3-A 前置条件/契约（下一步，需 Owner 授权）→ B3 Parser Implementation → B3 Acceptance → M2 Chunking；M1-B 整体与 B3 完整施工仍为 NOT READY，M05 Shared UoW 接口完成不等于 B3 端到端 UoW 完成。
- P1.M1 第一阶段已完成实现、验证，并建立工程基线（`03a8382`）；Create Page 导航缺陷已修复（`215045b`）。等待 Owner 对下一阶段的派发与验收。
- P1.M1 基线的 Commit / Push 已获授权并完成；后续 Commit / Push 仍需单独授权。
- 真实外部 LLM Provider 调用未获授权，默认 Mock。
- 下一阶段 Page / Visual / MCP 未获授权，不得自行开工。

## 16. 项目展示与截图维护（Product Showcase Maintenance）

- **DECIDED（Owner，2026-11-21）**：README 的 `Product Preview` 使用 `docs/assets/screenshots/` 中经过验证的精选截图；当前为 4 张横版展示图（工作台总览、Capture/Draft/Publish、Dossier/Page Reader、Visual Artifact Card 详情），并保留 `visual-artifact.png` 作为完整 Artifact 的链接。
- **CONFIRMED**：截图必须来自当前运行中的 Web FE 或当前真实 Artifact，不使用静态设计稿；Mock/规则生成能力必须保留明确标识，不得包装为真实模型输出。
- **CONFIRMED（2026-11-24）**：README 的 4 张横版展示图已刷新为当前 zh-CN 界面，包含 Header 语言切换、Mock 标识与真实 Card/Page 数据，且无临时 Toast；图片仍使用原路径，完整 Artifact PNG 保留链接。
- **维护约定**：每次重要 Feature 完成并通过验证后，判断是否值得更新展示；只替换或新增最有代表性的截图，删除过时截图；不因小改动频繁增加图片。
- **一致性**：README 展示内容必须与实际代码、功能边界和 Mock 状态一致；展示截图发生变化时，同步检查 README 与本节的截图清单。
