# Infrastructure Commit 1 — Construction Log

**日期：** 2026-12-06
**状态：** `STAGE LOG — PENDING CHATGPT REVIEW`
**范围：** Web FE Infrastructure Commit 1 及其修正过程

本日志记录 Commit 1 从基础设施导航到六域能力体系的施工时间线。每项区分原始目标、实际修改、关键调整、验证证据、当前结论与遗留问题；中间方案与已修正问题不写成最终状态。

---

## 1. Infrastructure 基础（上一轮，未提交）

**原始目标**

建立 Infrastructure 的统一导航、Architecture Overview 入口、Ecosystem & Developer Infrastructure 页面与 Local Operations 真实状态入口。

**实际修改**

- `ContextTree.tsx`：Infrastructure 分组、四个入口、Ecosystem 子分组、Local Ops 状态灯。
- `types.ts`：新增 `infrastructure-capabilities`、`infrastructure-domain`、`infrastructure-ecosystem` view kinds。
- `Icon.tsx`：新增 `assistant` / `network` 等图标，调整领域图标映射。
- `useInfrastructureStatus.ts`：支持 `pollMs: number | null`，折叠时停止轮询。
- `InfrastructureDetailView.tsx`、`LocalInfrastructureView.tsx`、`status.ts`、`InfrastructureEcosystemView.tsx`、`registry.ts` ecosystem 数据、`styles.css`。

**关键调整**

- Architecture Overview 从旧的 Registry 列表页改为三入口概览。
- Local Operations 使用真实 `GET /api/v1/infrastructure/status`，不使用 Mock。
- Ecosystem 与 Core Capabilities 分离。

**验证证据**

- 当前代码构建通过；Local Ops 状态灯来自真实 API；导航四个入口存在。

**当前结论**

`Implemented; uncommitted`。属于 Commit 1 的前置基础，最终与六域工作一并提交。

**遗留问题**

- 六域能力模型尚未接入。
- 工作区未提交。

---

## 2. 六域能力体系与 Infrastructure 重构

**原始目标**

以 Obsidian Baseline v1.0.1 为唯一分类依据，将旧八域能力分类重构为六域 61 项能力的正式能力地图。

**实际修改**

- 新增 `apps/web/src/infrastructure/engineeringCapabilities.ts`：六域、61 项一级能力、628 项二级能力、状态/策略/行业需求/证据/跨域关联。
- 新增 `src/i18n/engineeringCapabilities.ts`（61 项内容）与 `src/i18n/engineeringUi.ts`（页面 UI 文案）。
- 新增 `EngineeringStatusLight.tsx`、重写 `CapabilityCard.tsx`、`InfrastructureCapabilitiesView.tsx`、`InfrastructureDomainView.tsx`。
- `registry.ts` 退役旧八域 `CAPABILITY_DOMAINS`；`App.tsx` 增加六域路由与 legacy 归一。
- 新增 `scripts/check-engineering-capabilities.mjs` 与 `package.json` 的 `check:engineering`。

**关键调整**

- 六域主页面固定 3×2；领域卡不保存手工状态，计数从一级能力派生。
- 详情页左右双栏；四区详情；状态灯绿色/橙色/灰色；`insufficient` 灰灯 + 待核实。
- 中文内容全部进入 i18n 目录，满足 CJK 守卫。

**验证证据**

- 六域计数 `[11,11,12,7,8,12]`，总数 61；状态 `1/15/27/10/8/0`；策略 `43/9/6/3/0`；二级能力 628。
- `pnpm build` PASS；`check:i18n` 5/5；`check:engineering` 初始 11/11。
- Headless Chrome 验证 6 张领域卡、六个详情页、旧路由与响应式。

**当前结论**

`Implemented; review passed`（后续 UI 修正亦已通过审查）。

**遗留问题**

- `SubCapability.kind` 初始为机械默认，需修正。
- `crossDomainLinks` 斜杠/范围简写被折叠，需修正。
- 最终 Git 提交未执行。

---

## 3. SubCapability.kind 四类修正

**原始目标**

将 628 项二级能力从「除 10 个参数外全部 capability」改为四类显式分类。

**实际修改**

- 在 `engineeringCapabilities.ts` 增加 `SUB_CAPABILITY_KINDS`，覆盖 609 个唯一名称。
- `subs()` 改用 `subKind(name)`；未映射名称抛错，不再默认 capability。
- `check-engineering-capabilities.mjs` 新增四类计数、参数/技术/概念代表性断言。

**关键调整**

- 参数从 10 项扩展到 17 项（加入运行时数值限制）。
- `LoRA/BM25/Docker/REST API/Semantic Chunking/Cross-Encoder Reranking/LLM-as-a-Judge` → `technology`。
- `Least Privilege/ReAct Pattern/Circuit Breaker/Session State/Faithfulness` → `concept`。
- 其余明确工程职责保持 `capability`。

**验证证据**

```text
capability: 448
parameter:   17
concept:     84
technology:  79
Total:      628

pnpm check:engineering  19/19 PASS
pnpm build              PASS
```

**当前结论**

`Implemented; review passed`。

**遗留问题**

- kind 是语义判断；边界项可在后续审查中调整显式映射。
- JS 体积因 609 项映射增加约 20.5 kB。

---

## 4. crossDomainLinks 完整性修正

**原始目标**

恢复 Baseline 原文中因 `/` 或 `~` 简写被折叠掉的有效一级能力关联，同时不伪造非能力引用。

**实际修改**

- 逐项展开 61 项 Baseline「跨领域关联」，过滤为 61 个有效能力 ID。
- 更新 `engineeringCapabilities.ts` 的 61 个 `crossDomainLinks` 数组。
- `check-engineering-capabilities.mjs` 增加 `BASELINE_CROSS_DOMAIN_LINKS` 测试 oracle 与 4 项完整性检查。

**关键调整**

- 从 197 个有效关联恢复到 277 个，恢复 80 个。
- 非能力引用 12 处（9 个主题、10 个能力）保留原文，不写入链接。
- 仍无法确认的 2 处（`SWE-04 部署/运维`、`SWE-12 DingTalk 集成`）不推断映射。

**验证证据**

```text
llm 41 / agent 50 / harness 45 / rag 28 / evaluation 60 / software-systems 53
Total 277

pnpm check:engineering  19/19 PASS
pnpm build              PASS
git diff --check        PASS
```

**当前结论**

`Implemented; review passed`（按后续验收记录）。

**遗留问题**

- 2 处不确定引用仍待后续决定。

---

## 5. 六域 UI 修正（命名、重复横条、数字前缀）

**原始目标**

保留「基础设施」概念；删除详情页重复横条；删除四个区块的数字前缀。

**实际修改**

- `messages.ts`：`nav.infrastructure` 从「基础设施注册表」恢复为「基础设施」/「Infrastructure」。
- `InfrastructureDomainView.tsx`：删除左侧 `section-head`（标题 + 数字 + 容器）。
- `engineeringUi.ts`：四个区块标题去掉 `01 ·`、`02 ·`、`03 ·`、`04 ·` 前缀，zh/en 同步。

**关键调整**

- 页面主标题右侧的领域名称与一级能力数量保留。
- 左右双栏顶部对齐；左侧能力列表直接开始。
- 未新增领域级导航节点。
  - 历史状态说明：该描述记录 7.1 实施前的状态；六领域导航已在 7.1 补齐，并已通过 ChatGPT 最终审查。

**验证证据**

- 六个领域详情页：11/11/12/7/8/12 项；空状态与选中状态正常；四区标题无数字前缀。
- 左/右 `getBoundingClientRect().top` 相等（297/297 或 318/318）。
- 导航父级为「基础设施」/「Infrastructure」；未使用其他模块名称。
- 浏览器运行时异常：无。

**当前结论**

`Implemented; review passed`。

**遗留问题**

- 导航树没有领域级节点；`#/infrastructure/capabilities/llm` 高亮最近的「六大核心工程能力」节点，而非字面 LLM Engineering 节点。
  - 历史状态说明：该描述记录 7.1 实施前的状态；六领域导航已在 7.1 补齐，并已通过 ChatGPT 最终审查。

---

## 6. 导航与当前路由状态同步

**原始目标**

让左侧导航树根据当前 URL 自动展开必要父级并高亮当前页面，覆盖首次加载、刷新、页面内切换与浏览器前进/后退。

**实际修改**

- `ContextTree.tsx`：`isInfrastructureView` / `isEcosystemView` 在状态初始化前计算。
- `infraOpen` 初始值来自当前路由；`ecosystemOpen` 初始值来自当前路由。
- 增加 `useEffect`，路由变化时同步展开状态。

**关键调整**

- 初版采用严格同步（每次路由都设置两个状态）。
- 后续发现该策略会在 Back 时自动折叠生态分组，进入第 7 项修正。
- 当前策略：基础设施父级按路由展开/收起；生态分组只按详情页需要展开，不自动折叠。

**验证证据**

- 六个领域直接打开/刷新：基础设施展开，当前节点高亮。
- Architecture Overview、Ecosystem、Local Ops：对应节点高亮。
- Back/Forward：状态与当前页面一致。
- RAG 数据集：无错误的基础设施选中态。

**当前结论**

`Implemented; adjusted by item 7`。

**遗留问题**

- 领域级导航节点缺失（同第 5 项）。
  - 历史状态说明：该描述记录 7.1 实施前的状态；六领域导航已在 7.1 补齐，并已通过 ChatGPT 最终审查。

---

## 7. 生态分组自动折叠问题修正

**原始目标**

修复「LangChain 详情 → 连续 Back → 架构概览」时生态分组被自动折叠的问题。

**实际修改**

- `ContextTree.tsx`：新增 `isEcosystemDetailView`。
- `useEffect` 不再执行 `setEcosystemOpen(isEcosystemView)`；仅在 `isEcosystemDetailView` 为真时 `setEcosystemOpen(true)`。
- 基础设施父级仍按路由展开/收起。

**关键调整**

- 路由负责「必要父级必须展开」，不负责自动折叠用户已展开的分组。
- 用户手动折叠在普通路由变化中保留。
- 详情页 → 详情页时，若当前 URL 必须经过生态父级定位子节点，则重新展开。

**验证证据**

- LangChain → Back → 架构概览：生态保持展开。
- 架构概览 → 六大核心工程能力：生态保持展开。
- Forward → LangChain：生态保持展开。
- 手动折叠生态 → 架构概览/能力页：保持折叠。
- 手动折叠生态 → 另一生态详情：自动展开（必要父级例外）。
- 离开基础设施 → RAG：基础设施收起；RAG/个人知识库状态不受影响。
- 浏览器运行时异常：无。

**当前结论**

`Implemented; review passed`。

**遗留问题**

- 无新增。

---

## 7.1 领域级导航子节点补齐

**原始目标**

在左侧「六大核心工程能力」下增加六个领域级导航子节点，使领域详情页在导航树中有明确位置，并保持 URL、页面和选中状态一致。

**实际修改**

- `ContextTree.tsx`：
  - 导入 `ENGINEERING_DOMAINS`。
  - 新增 `isCapabilitiesView` / `isDomainDetail` 派生状态。
  - 新增 `capabilitiesOpen` 分组展开状态与路由同步 effect。
  - 将原「六大核心工程能力」单节点改为可展开分组，下挂六个 `InfraLeaf` 领域节点。
- `messages.ts`：新增 `nav.expandCoreCapabilities` / `nav.collapseCoreCapabilities` 中英文文案。

**关键调整**

- 领域节点名称复用现有 `engcap.domain.*.nameZh/nameEn` i18n 文案，不硬编码。
- 当前 URL 是唯一状态源；没有新增路由状态或持久化。
- 直接刷新领域详情 URL 时，基础设施父级与能力分组自动展开。
- 普通路由变化不自动折叠用户手动展开的能力分组；领域路由变化会确保必要父级展开。
- 生态分组的折叠保持规则不变；四个基础设施一级入口结构不变。

**验证证据**

- 六个领域节点点击后分别进入 `#/infrastructure/capabilities/{llm|agent|harness|rag|evaluation|software-systems}`。
- 六个领域 URL 刷新后均选中对应节点，基础设施与能力分组展开。
- 架构概览、前进/后退、手动折叠/展开与生态分组行为正常。
- zh-CN 节点为中文名称，en-US 节点为英文名称。
- `pnpm build` PASS；`check:i18n` 5/5；`check:engineering` 19/19；`check-infrastructure-rules.mjs` 13/13；`git diff --check` PASS。
- 浏览器运行时异常：无。

**当前结论**

`Implemented; review passed`。

**遗留问题**

- 代码提交已完成（`82209cf`）；文档提交待完成；Baseline v1.0.1 仍待 ChatGPT 全文终审。
- 未修改 Baseline 数据、kind 映射或 crossDomainLinks。

---

## 8. 前端运行现场恢复

**原始目标**

查明前端无法打开的原因并恢复本地开发环境。

**实际修改**

- 未修改源码或配置。
- 重启 Vite：`cd apps/web && nohup pnpm dev > /tmp/paw-vite-recovery.log 2>&1 &`。

**根因**

- Vite 进程此前在测试清理时被 SIGTERM（exit 143）停止；5173 无监听，API 8000 仍正常。

**验证证据**

- `http://localhost:5173/` HTTP 200。
- Headless Chrome / CDP：六域主页面 6 张卡、LLM 详情 11 项、选中交互正常、Local Ops 正常。
- 浏览器运行时异常：无。

**当前结论**

`RECOVERED`。Vite 继续运行。

**遗留问题**

- 若机器重启或会话被清理，需要重新执行 `pnpm dev`。

---

## 9. 最终验证与 Git 收尾准备

**原始目标**

完成 Commit 1 的构建、i18n、工程能力检查与页面验证；准备最终提交范围，但不执行 Git 写操作。

**实际修改**

- 未修改源码。
- 读取并核对 Git 状态、diff 归属与提交范围。

**验证证据**

```text
pnpm build                    PASS；JS 744.53 kB / gzip 193.85 kB；保留 >500 kB chunk warning
pnpm check:i18n               5 / 5 PASS
pnpm check:engineering        19 / 19 PASS
check-infrastructure-rules    13 / 13 PASS
git diff --check              PASS
```

六域领域级导航节点：

- 六个节点点击、刷新、前进/后退均与当前 URL 一致。
- 中文/英文节点名称均来自 i18n。
- 能力分组在领域路由下自动展开，普通路由不自动折叠手动状态。

Git 收尾建议：

- 建议纳入 23 个文件（14 tracked modified + 9 untracked new）。
- 排除 `.claude/settings.json` 与 `.serena/`。
- 无必须按 hunk 暂存的文件。
- 代码提交已完成（`82209cf`）；文档提交待执行。

**当前结论**

`Implemented; final nav review passed; code commit 82209cf; docs commit pending`。

**遗留问题**

- 最终 Git 授权与提交。
- Commit 2 / Commit 3 尚未开始。

---

## 10. 时间线摘要

| 日期 | 事件 | 结论 |
|---|---|---|
| 2026-12-04（历史） | Infrastructure 基础：导航、Architecture Overview、Ecosystem、Local Ops | Implemented; uncommitted |
| 2026-12-06 | 六域能力体系与 Infrastructure 重构 | Implemented |
| 2026-12-06 | SubCapability.kind 四类修正 | Implemented; review passed |
| 2026-12-06 | crossDomainLinks 完整性修正（277） | Implemented; review passed |
| 2026-12-06 | 六域 UI 修正（命名/横条/数字前缀） | Implemented; review passed |
| 2026-12-06 | 导航与路由状态同步 | Implemented |
| 2026-12-06 | 生态分组自动折叠修正 | Implemented; review passed |
| 2026-12-06 | 六大核心工程能力领域级导航子节点 | Implemented; review passed |
| 2026-12-06 | 前端运行现场恢复 | Recovered |
| 2026-12-06 | 最终构建、i18n、工程能力检查与页面验证 | PASS；code commit 82209cf；docs commit pending |
| 2026-12-06 | Commit 1 code commit | `82209cf`；docs commit pending |
