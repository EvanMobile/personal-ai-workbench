# Infrastructure Commit 1 — Stage Archive v1

**日期：** 2026-12-06
**状态：** `COMMIT 1 IMPLEMENTED; FINAL NAV REVIEW PASSED; CODE COMMIT 82209CF; DOCS COMMIT PENDING`
**文档状态：** `STAGE ARCHIVE — PENDING CHATGPT DOCUMENT REVIEW`
**范围：** Personal AI Workbench Web FE Infrastructure Commit 1

本存档记录 Commit 1 的六域能力体系、数据模型、导航与六域 UI 的实际落地状态。它不替代源码、测试、Git 历史或 Obsidian Baseline；Baseline v1.0.1 仍标记 `ChatGPT final review pending`。

## 1. 权威依据

| 文档 | 版本 / 状态 | 用途 |
|---|---|---|
| `80-Memory/六大核心工程能力 Baseline.md`（Obsidian，仓库外） | v1.0.1；ChatGPT final review pending | 六域、61 项一级能力、完整字段、状态/策略/行业需求 |
| `80-Memory/基础设施三个commit.md`（Obsidian，仓库外） | v2.0 | 三个 Commit 范围、导航、页面与验收要求 |
| `80-Memory/系统架构图.md`（Obsidian，仓库外） | 参考 | 整体架构与模块关系；Commit 2 完整画布待实施 |

本轮未修改上述文件，也未在仓库内建立第二套能力数据源。

## 2. 六大领域与 61 项一级能力

| Domain ID | Domain | 一级能力数 |
|---|---|---:|
| D01 | LLM Engineering | 11 |
| D02 | Agent Engineering | 11 |
| D03 | Harness Engineering | 12 |
| D04 | RAG Engineering | 7 |
| D05 | Evaluation Engineering | 8 |
| D06 | Software Systems Engineering | 12 |
| | **Total** | **61** |

数据核验（2026-12-06）：

```text
Internal status:
  introduced:   1
  in-progress: 15
  planned:     27
  evaluate:    10
  insufficient: 8
  rejected:     0

Adoption strategy:
  core:        43
  planned:      9
  conditional:  6
  optional:     3
  excluded:     0

Requirement attributes:
  core-required:            43
  foundational-engineering: 12
  advanced-specialization:   6

Evidence:      expert-judgment × 61
Verification:  pending-sample × 61
SubCapabilities: 628
```

唯一绿色：`SWE-03 Persistence & Data Access`。`SWE-04 Async & Background Execution` 为橙色（M05 可用但缺 DLQ、Graceful Shutdown、分布式执行）。

`AGENT-MEM Memory Engineering` 保留 `legacyIds = ['LLM-06']`；不存在 `LLM-06` 一级能力。

## 3. 数据模型

权威数据文件：`apps/web/src/infrastructure/engineeringCapabilities.ts`。

每项 `PrimaryCapability` 保留：

```text
id / legacyIds / domainId / nameEn / nameKey
responsibilityKey / responsibilityDetailKey
boundaries.responsibleKey / boundaries.notResponsibleKey
subCapabilities[]（id / nameKey / kind / status?）
crossDomainLinks[]
requirementAttributes / evidenceType / evidenceNoteKey / verificationStatus
status / adoptionStrategy / ownerDecisionRequired
strategyNoteKey? / evidenceRefs? / knowledgeRefs / statusNoteKey
```

设计约束：

- `EngineeringDomain` 没有独立 `status`；领域计数全部从 `primaryCapabilities[].status` 派生。
- 内部六状态映射为 FE 三色灯：`introduced → green`、`in-progress → orange`、其余 → `gray`；`insufficient` 额外标记「待核实」。
- `pendingVerification` 是 `notIntroduced` 的子集，不是第四项统计。
- 三个维度独立展示：Industry Requirement、PAW Adoption Status、PAW Adoption Strategy。
- 中文内容位于 `src/i18n/engineeringCapabilities.ts`；UI 文案位于 `src/i18n/engineeringUi.ts`；不硬编码中文 UI。
- 二级能力 `nameKey` 保留 Baseline 英文技术术语；未编造中文译名。

## 4. SubCapability.kind 四类映射

当前实现使用显式 `SUB_CAPABILITY_KINDS` 映射覆盖 609 个唯一名称；`subs()` 在遇到未映射名称时抛错，不再使用「非 parameter 一律 capability」的默认规则。

| Kind | 计数（628 实例） | 口径 |
|---|---:|---|
| capability | 448 | 具有明确工程功能或执行职责的能力 |
| parameter | 17 | 控制模型、运行时或系统行为的参数/数值限制 |
| concept | 84 | 抽象概念、设计思想、架构模式、机制、指标或属性 |
| technology | 79 | 具体技术、协议、标准、产品、算法或实现技术 |
| **Total** | **628** | |

参数包含 LLM-02 的 10 项推理参数，以及运行时数值限制（Execution Time Budget、Tool Call Budget、Compute Resource Limits、Memory Limits、Concurrency Limits、Resource Quota、Loop Iteration Limit）。

代表性分类：

```text
Temperature              → parameter
LoRA                     → technology
BM25                     → technology
Docker                   → technology
REST API                 → technology
Semantic Chunking        → technology
Cross-Encoder Reranking  → technology
Least Privilege          → concept
ReAct Pattern            → concept
Circuit Breaker          → concept
Session State            → concept
Faithfulness             → concept
Context Selection        → capability
Tool Registry            → capability
Memory Extraction        → capability
Human Approval           → capability
```

## 5. crossDomainLinks 完整性

Baseline 原文大量使用 `AGENT-06/07`、`RAG-03/05/06`、`EVAL-01~07` 等斜杠/范围简写。当前实现已将这些简写展开为具体一级能力 ID。

```text
Baseline 原始有效一级能力关联：277
修正前代码有效关联：            197
本次恢复的关联：                 80
修正后代码有效关联：            277
```

六个领域的关联数量：

| Domain | 关联数 |
|---|---:|
| LLM Engineering | 41 |
| Agent Engineering | 50 |
| Harness Engineering | 45 |
| RAG Engineering | 28 |
| Evaluation Engineering | 60 |
| Software Systems Engineering | 53 |
| **Total** | **277** |

非一级能力引用（12 处，9 个主题，10 个能力）未被强行写入链接数组：

```text
HARNESS-12  Ecosystem（MCP/A2A）
RAG-02      ADR-0001
EVAL-05     Evaluation Run
EVAL-07     M05（执行运行时）
SWE-01      全部领域的模块边界
SWE-03      Cost Management（成本数据持久化）
SWE-04      M05 Execution Runtime
SWE-04      部署/运维
SWE-08      Cost Management（用量指标）
SWE-10      Local Operations
SWE-12      Cost Management（计费数据接入）
SWE-12      DingTalk 集成
```

仍无法确认的引用（2 处，保留原文，不推断映射）：

```text
SWE-04  部署/运维       可能对应 SWE-10，但 Baseline 未给出 ID
SWE-12  DingTalk 集成   可能属于外部集成或 SWE-12 自身，未给出能力 ID
```

## 6. 导航与路由

四个同级一级入口，顺序固定，Local Operations 最后：

```text
Infrastructure（基础设施 / Infrastructure）
├── Architecture Overview（架构概览）
├── Core Engineering Capabilities（六大核心工程能力）
│   ├── LLM Engineering（大语言模型工程）
│   ├── Agent Engineering（智能体工程）
│   ├── Harness Engineering（智能体运行时工程）
│   ├── RAG Engineering（检索增强生成工程）
│   ├── Evaluation Engineering（评估工程）
│   └── Software Systems Engineering（软件系统工程）
├── Ecosystem & Developer Infrastructure（生态与开发基础设施）
│   ├── Third-party Frameworks & Platforms：LangChain / LangGraph / Langfuse
│   └── Agent Communication Protocols：MCP / A2A
└── Local Operations（本地运维）
```

2026-12-06 补充：领域级子节点已加入导航；该最终导航补充已通过 ChatGPT 复审。导航状态以当前 URL 为权威；直接刷新领域详情 URL 时基础设施与能力分组自动展开，当前领域节点选中；普通路由变化不自动折叠用户手动展开的能力分组；生态分组折叠保持规则不变。

路由：

```text
#/infrastructure
#/infrastructure/capabilities
#/infrastructure/capabilities/:domainId
#/infrastructure/ecosystem
#/infrastructure/ecosystem/:id
#/local-infrastructure
```

Legacy 八域路由：

```text
document-processing → RAG domain
retrievers          → RAG domain
models / vector-stores / tools / agents / composition / memory-context
                    → Core Engineering Capabilities overview
unknown id          → domain empty state + back to overview
```

导航状态同步：

- 当前 URL 是页面位置与导航选中状态的权威来源。
- 进入任意基础设施页面时展开「基础设施」父级；离开基础设施区域时收起。
- 生态详情页展开「生态与开发基础设施」；普通路由切换不自动折叠已展开的生态分组。
- 用户手动展开/折叠在普通路由变化中保留；只有详情 URL 必须经过该父级定位子节点时才强制展开。
- RAG 实验室、个人知识库、项目回放、个人工具库的展开状态不受影响。

## 7. 六域 UI

- 主页面：固定 3 列 × 2 行领域卡；桌面 3 列、1180px 以下 2 列、760px 以下 1 列。
- 领域卡：Lucide 图标、英文/中文名称、领域摘要、已引入/建设中/未引入数量；不保存手工领域状态。
- 详情页：左右双栏；左侧能力地图双列，右侧四区详情。
- 状态灯：green / orange / gray；`insufficient` 灰灯 + 「待核实」。
- 四区标题（已删除数字前缀）：
  - `Capability Identity`
  - `Responsibility & Boundary`
  - `Capability Composition`
  - `Industry & PAW Adoption`
- 详情页左侧不再显示重复的「六大核心工程能力 + 数量」横条；主标题右侧保留领域名称与一级能力数量。
- 不展示源码类名、内部文件路径或 Commit Log；`statusNote` 只展示缺口摘要，完整路径保留在内部 `evidenceRefs`。
- `knowledgeRefs` 当前为空数组；Baseline 未提供知识资产引用，界面显示不可点击说明。

## 8. Local Operations

- 数据来源：既有 `GET /api/v1/infrastructure/status`，未新增重复 API。
- 导航指示器：展开时立即请求，之后每 30 秒刷新；折叠时停止轮询；卸载时清理。
- 页面内 Local Operations 使用既有 4 秒刷新；与导航指示器是不同 surface。
- 状态灯：数据未返回为中性灰；stopped 红色柔和脉冲；running 绿色；失败/阻止为红色。
- 真实 API 验证：展开后 0s 与 30s 各一次请求；折叠后 35 秒内 0 次请求。

## 9. 关键决策

1. 六域是唯一正式能力分类；旧八域退出，不再作为第二套能力状态源。
2. 61 项一级能力、628 项二级能力、稳定 ID 与 `AGENT-MEM` legacy 映射保持不变。
3. `SubCapability.kind` 使用显式映射，不使用机械默认；四类均实际使用。
4. `crossDomainLinks` 按 Baseline 原文展开斜杠/范围简写；非能力引用不伪造为 ID。
5. 三色灯只由一级能力 `status` 派生；领域卡不合成单一状态灯。
6. 导航状态以当前 URL 为权威；自动展开必要父级，普通路由不自动折叠用户展开的分组。
7. Local Operations 使用真实后端状态，不使用 Mock。
8. 不新增第三方依赖；数据完整性检查以 Node 内置 test 运行。

## 10. 验证证据（2026-12-06）

```text
pnpm build                    PASS；JS ~743 kB / gzip ~194 kB；保留 >500 kB chunk warning
pnpm check:i18n               5 / 5 PASS
pnpm check:engineering        19 / 19 PASS
pnpm check:rag-i18n           3 / 3 PASS
pnpm check:chat-commands      3 / 3 PASS
pnpm check:rag-polling        3 / 3 PASS
git diff --check              PASS
```

浏览器/CDP 页面验证：

- 六域主页面 6 张领域卡；计数与 Baseline 一致。
- 六个领域详情页：一级能力数量 11/11/12/7/8/12；空状态与选中状态正常；四区详情存在。
- Legacy 路由：`document-processing → rag`、`models → overview`、未知 id → 空态。
- 600px / 760px 无横向溢出。
- 导航：基础设施自动展开；生态分组在 Back/Forward 与普通路由切换中不被自动折叠；手动折叠保留；详情页必要父级例外展开。
- Local Operations：真实状态灯；展开 0s/30s 轮询；折叠停止。
- 浏览器运行时异常：无。

## 11. 已知限制与未决

1. Baseline v1.0.1 仍标记 `ChatGPT final review pending`；本存档不宣称其已最终冻结。
2. 代码提交已完成（`82209cf`）；文档提交尚未执行。
3. Commit 2 Architecture Overview 完整画布/动画尚未实施。
4. Commit 3 LangChain / LangGraph / Langfuse 深度技术能力映射尚未实施。
5. 领域级导航子节点已于 2026-12-06 补齐；最终导航补充已通过 ChatGPT 复审。
6. `SubCapability.kind` 是语义判断，不是 Baseline 明文字段；边界项可在后续审查中调整显式映射。
7. 英文描述为 CC 翻译，尚未经过母语审校；`statusNote` 为缺口摘要，不是完整证据文本。
8. 48 个 `evidenceNote` 使用统一专家判断说明，替代 Baseline 中仅重复枚举 token 的行。
9. 二级能力中文名未编写，中文 locale 下仍显示 Baseline 英文技术术语。
10. Vite bundle 超过 500 kB 警告仍存在；当前没有路由级 code splitting。

## 12. 相关文档

- [Project Archive Index](README.md)
- [Commit 1 Construction Log](../../docs/implementation/infrastructure-commit1-construction-log-20261206.md)
- [Commit 1 施工报告（本地）](../../reports/PAW-SIX-DOMAIN-REGISTRY-COMMIT1-implementation-20261206.md)
- [FE Design System / Infrastructure Stage Archive](fe-design-system-infrastructure-v1.md)
- [Project Context](../../PROJECT_CONTEXT.md)
