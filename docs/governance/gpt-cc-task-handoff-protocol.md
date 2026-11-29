# GPT → Claude Code 任务交接协议

**版本：** v1.0
**状态：** PROPOSED — 待 Project Owner 与 ChatGPT 审核后生效；生效前不改变既有治理规则。
**适用对象：** ChatGPT（Architecture & Coordination）、Claude Code（Implementation Agent）、Project Owner。
**上位文档：** `PROJECT_CONTEXT.md`、`docs/governance/frozen-engineering-scope-v1.0.md`、`docs/governance/human-owned-engineering.md`、`docs/governance/multi-model-engineering-collaboration.md`。

---

## 1. 目的与优先级

本协议把 ChatGPT 设计的任务转化为 Claude Code（下称 CC）可直接执行的标准化 Prompt，确保 CC 能可靠判断：

- 当前任务是只读、方案设计、允许修改文件，还是只做验证 / 交接；
- 哪些文件可以写，哪些绝对不能碰；
- 何时可以自主决定，何时必须暂停上报；
- 是否允许 Commit / Push；
- 报告写到哪里、必须包含什么。

**优先级：** Owner 决策与既有治理文档 > 本协议 > 单次任务 Prompt。单次任务 Prompt 不得扩大 Frozen Scope，也不得推翻已批准架构。若任务 Prompt 与本协议或上位文档冲突，CC 必须暂停并报告冲突，不得自行选择。

## 2. 角色与授权

| 角色 | 职责 | 授权边界 |
|---|---|---|
| Project Owner | 最终决策、范围批准、验收、Commit / Push 授权 | 唯一最终决策方 |
| ChatGPT（Chief Architect） | 架构指导、任务拆解、Task Prompt 设计、Review | 建议与 Review 不代替 Owner 批准；不得授予 Commit / Push 或 Migration 授权 |
| Claude Code | 在授权范围内检查、设计、实施、验证、报告 | 不得扩大范围、不得擅自决策、不得擅自 Commit / Push |

CC 的默认立场是**执行者**，不是项目决策者。发现更好的方案时可以提出 `PROPOSED` 建议，但不能把建议当作已批准设计继续实施。

## 3. Task ID 规范

```text
PAW-<TYPE>-<YYYYMMDD>-<NN>
```

- `PAW`：Personal AI Workbench。
- `TYPE`：`AUDIT` | `DESIGN` | `IMPL` | `VERIFY` | `HANDOVER`。
- `YYYYMMDD`：任务派发日期（Asia/Shanghai）。
- `NN`：同日同类型序号，两位数字，从 `01` 开始。

示例：`PAW-IMPL-20261130-01`、`PAW-AUDIT-20261130-02`。

Task ID 由任务派发方给定；CC 不得自行编造或改写。若缺失，CC 使用 `PAW-UNASSIGNED-<YYYYMMDD>-00` 作为报告临时标识，并在报告中标注。

## 4. 任务类型与权限矩阵

| Task Type | 允许写入 | 允许执行 | 默认 Git | 必须产出 |
|---|---|---|---|---|
| **Read-only Audit** | 仅 `reports/` | 只读检查、Git 查询；默认不运行会改状态的测试 | `none` | Audit 报告 |
| **Architecture & Design** | 仅 `reports/`；写入 `docs/` 仅限 Owner 明确授权的 PROPOSED 草案路径 | 只读检查 | `none` | Design 报告 |
| **Implementation** | `Allowed Scope` 内的代码、测试、文档 | 相关测试、构建；迁移需 Owner 单独授权（§5.1） | `none` | Implementation 报告 |
| **Verification** | 仅 `reports/`；不得修改源码 | 测试、构建、只读检查 | `none` | Verification 报告 |
| **Handover** | 仅 `reports/` | 只读检查、Git 查询 | `none` | Handover 报告 |

**识别规则：**

1. Prompt 明确给出 `Task Type` 时按其执行。
2. 未给出或含糊时，**默认按 Read-only Audit 处理**，先询问，不写任何文件（报告除外）。
3. 一个 Prompt 不得同时授权互相冲突的类型；混合任务必须拆分为多个 Task ID。
4. “顺手修复”“顺便重构”“顺便提交”不属于任何默认授权。

## 5. Prompt 必填字段

每个任务 Prompt 必须包含以下字段。缺项时 CC 先补齐询问，不得自行假设。

| 字段 | 必填 | 说明 |
|---|---|---|
| `Task ID` | 是 | 见 §3。 |
| `Task Type` | 是 | 五类之一，见 §4。 |
| `Objective` | 是 | 一句话说明要达成的结果。 |
| `Background` | 是 | 任务由来、当前阶段、前置结论；避免只写“继续做”。 |
| `Authoritative Context` | 是 | 必须阅读的文档路径、代码区域、测试、ADR；明确哪些是事实、哪些是设计。 |
| `Allowed Scope` | 是 | 允许读取与写入的精确路径 / 模块；写入需逐项列出。 |
| `Forbidden Scope` | 是 | 明确禁止触碰的文件、模块、操作。 |
| `Permission Boundary` | 是 | Read / Write / Execute / Network / Dependencies 五类权限及取值范围。 |
| `Autonomous Decision Boundary` | 是 | 哪些实现细节可自行决定；哪些必须暂停上报。 |
| `Execution Steps` | 是 | 有顺序的步骤，CC 可细化但不得跳过授权门禁。 |
| `Acceptance Criteria` | 是 | 可检查的完成标准，避免“质量良好”这类主观表述。 |
| `Test Requirements` | 是 | 必须运行的测试 / 构建；若不运行须说明原因。 |
| `Report Output Path` | 是 | 本地报告路径，默认位于 `reports/`。 |
| `Git Authorization` | 是 | `none` / `commit` / `push`，默认 `none`；只能由 Project Owner 明确授予，见 §7。 |

### 5.1 Permission Boundary 取值

```text
Read:          repo | listed-paths | none
Write:         none | reports-only | listed-paths
Execute:       none | read-only | tests | build | migrations
Network:       none | listed-hosts
Dependencies:  none | listed-packages
```

`Network: listed-hosts` 与 `Dependencies: listed-packages` 必须同时取得 Project Owner 授权；单次任务 Prompt 不能自行授予。

`Execute: migrations` 同样必须取得 Project Owner 明确授权，并在 Prompt 中注明：

- 目标数据库（例如 `workbench_test`；不得默认指向 `workbench`）；
- 允许新增 / 修改的 Migration 文件范围；
- 是否允许执行 `alembic upgrade`。

未注明上述三项时，不得执行任何 Migration 或 upgrade。

### 5.2 Autonomous Decision Boundary 默认规则

**可自主决定：**

- 读取顺序与检查方法；
- 授权范围内的内部实现细节（命名、私有函数拆分、测试数据构造）；
- 报告的章节组织与表达；
- 在不改变行为与契约前提下的等价实现。

**必须暂停上报：**

- 架构、模块边界、依赖方向；
- 数据模型、Schema、Migration、索引；
- API 契约、状态码、错误语义；
- 新增依赖、外部服务、真实 LLM 调用、成本相关行为；
- 安全、隐私、许可证、不可逆操作；
- 授权范围歧义、文档与代码冲突、测试无法通过且原因不明；
- 任何需要跨越 `Allowed Scope` 的修改。

## 6. CC 执行流程

1. **解析与分类**：确认 Task ID、Task Type、权限与 Git 授权；缺项先询问。
2. **读取权威上下文**：按 `Authoritative Context` 阅读文档、代码、测试、Migration；检查 `git status`、HEAD、分支、remote。不假设工作区干净。
3. **声明计划**：用简短列表说明将读取什么、写入什么、运行什么；写入清单不得超出 `Allowed Scope`。
4. **执行**：最小充分修改；遇到暂停条件立即停止并报告。
5. **验证**：运行 `Test Requirements`；检查 `git diff` / `git status`；扫描密钥与个人配置；记录实际命令与结果。
6. **报告落盘**：按 `Report Output Path` 或默认 `reports/<TASK-ID>-<type>-<slug>.md` 写入完整报告。
7. **终端摘要**：只输出结论、关键变更、验证结果、报告路径、未决风险。
8. **停止**：等待 ChatGPT / Owner 审查；未获授权不 Commit / Push。

## 7. Git 授权

| 值 | 允许操作 |
|---|---|
| `none`（默认） | 不 `git add`、不 commit、不 push；可保留工作区变更供审查。 |
| `commit` | 仅 stage 任务列出的文件；使用 Prompt 指定或 CC 建议的 message；不 push。 |
| `push` | 在 `commit` 基础上推送到指定 remote / branch；不 force push。 |

- **授权来源：** `commit` / `push` 只能由 Project Owner 明确授予。ChatGPT 与 CC 只能转写或建议，不能自行设置或推断；授权来源不明、字段缺失或仅由 GPT 生成时，一律按 `none` 处理。Owner 授权应记录在任务 Prompt 或可追溯的任务记录中。
- Git 授权必须逐次明确，不继承上一次任务。
- “实现完成”“Review 通过”不等于 Commit 授权。
- 发现工作区已有他人未提交变更时，不得 stage 或纳入本次 commit。
- 不得提交 `.env`、`.claude/settings.local.json`、`.serena/project.local.yml`、密钥、临时报告。

## 8. 五类任务模板

以下模板可直接复制给 CC。尖括号内容由派发方填写。

### 8.1 Read-only Audit

````text
Task ID: PAW-AUDIT-<YYYYMMDD>-<NN>
Task Type: Read-only Audit

Objective:
<审计要回答的问题；例如：确认当前工作区状态与 B2 Closeout 前置条件>

Background:
<当前阶段、已知结论、为何需要审计>

Authoritative Context:
- PROJECT_CONTEXT.md
- docs/governance/frozen-engineering-scope-v1.0.md
- docs/implementation/rag-lab-current-status-2026-11-30.md
- <相关设计/契约/代码路径>

Allowed Scope:
- 读取：<路径或整个仓库>
- 写入：仅 reports/<TASK-ID>-audit-<slug>.md

Forbidden Scope:
- 不修改任何源码、配置、测试、Schema、Migration 或数据库
- 不移动/删除既有文件
- 不 Commit / Push

Permission Boundary:
- Read: repo
- Write: reports-only
- Execute: read-only
- Network: none
- Dependencies: none

Autonomous Decision Boundary:
- 可自行决定：读取顺序、检查方法、报告结构
- 必须暂停：发现范围外问题、文档冲突、需要修改任何文件

Execution Steps:
1. 检查 Git 分支、HEAD、remote、status。
2. 阅读权威文档与指定代码区域。
3. 按审计目标收集证据。
4. 写入审计报告，列出事实、风险与建议。

Acceptance Criteria:
- 每个结论都有文件/命令/测试证据
- 明确区分 CONFIRMED / DECIDED / PROPOSED / PENDING
- 不修改任何非报告文件

Test Requirements:
- 默认运行只读检查；如需运行测试，必须在任务中明确列出

Report Output Path: reports/<TASK-ID>-audit-<slug>.md
Git Authorization: none
````

### 8.2 Architecture & Design

````text
Task ID: PAW-DESIGN-<YYYYMMDD>-<NN>
Task Type: Architecture & Design

Objective:
<要形成的设计结论或方案；例如：B3 Parser Result Persistence 实施方案>

Background:
<现有设计、已冻结决策、待解决问题>

Authoritative Context:
- PROJECT_CONTEXT.md
- docs/decisions/<相关 ADR>
- docs/implementation/<相关设计/契约>
- <相关代码与测试>

Allowed Scope:
- 读取：<路径>
- 写入：仅 reports/<TASK-ID>-design-<slug>.md
- docs/ 写入：默认禁止；如需写入，必须由 Owner 明确授权具体路径，并标记 PROPOSED
- 不写业务代码、测试或迁移

Forbidden Scope:
- 不实现代码
- 不修改 Schema / Migration / API 契约
- 不新增依赖
- 不 Commit / Push

Permission Boundary:
- Read: listed-paths
- Write: reports-only
- Execute: read-only
- Network: none
- Dependencies: none

Autonomous Decision Boundary:
- 可自行决定：方案组织、对比维度、文档结构
- 必须暂停：需要在多个架构方向中做最终取舍、改变已冻结决策、引入新依赖

Execution Steps:
1. 核对现有设计与实现事实。
2. 列出候选方案、约束、影响面与风险。
3. 给出推荐方案及理由，明确未决项。
4. 写入设计报告，等待 Owner / ChatGPT 决策。

Acceptance Criteria:
- 方案与 Frozen Scope、ADR、模块边界一致
- 明确标注推荐项仍是 PROPOSED
- 列出实施前置条件与验收方式

Test Requirements:
- 设计任务不要求运行完整测试；如引用测试结论，须注明来源

Report Output Path: reports/<TASK-ID>-design-<slug>.md
Git Authorization: none
````

### 8.3 Implementation

````text
Task ID: PAW-IMPL-<YYYYMMDD>-<NN>
Task Type: Implementation

Objective:
<要实现的具体能力>

Background:
<已批准的设计/契约、前置任务、当前状态>

Authoritative Context:
- PROJECT_CONTEXT.md
- docs/governance/<相关治理文档>
- docs/implementation/<已审设计或契约>
- <相关代码、测试、Migration>

Allowed Scope:
- 读取：<路径>
- 写入：
  - <精确文件或模块 1>
  - <精确文件或模块 2>
- 允许新增测试：<路径>

Forbidden Scope:
- <不得修改的模块/API/Schema/文件>
- 不新增或修改 Migration、不执行 upgrade（除非 Owner 按 §5.1 单独授权）
- 不新增未列出依赖
- 不调用真实外部 Provider
- 不 Commit / Push

Permission Boundary:
- Read: listed-paths
- Write: listed-paths
- Execute: tests, build
- Network: none
- Dependencies: none

Autonomous Decision Boundary:
- 可自行决定：<内部实现细节>
- 必须暂停：<架构/数据模型/API/依赖/范围问题>

Execution Steps:
1. 阅读权威上下文，核对 Git 状态与既有未跟踪文件。
2. 按设计实施，保持最小变更。
3. 新增/更新测试。
4. 运行指定测试与构建。
5. 自查 diff，写入报告。

Acceptance Criteria:
- <可检查的功能/行为标准>
- 相关测试通过，且未删除或弱化既有测试
- 无授权外文件变更

Test Requirements:
- <精确测试命令>
- 如无法运行，说明原因与替代证据

Report Output Path: reports/<TASK-ID>-implementation-<slug>.md
Git Authorization: none
````

### 8.4 Verification

````text
Task ID: PAW-VERIFY-<YYYYMMDD>-<NN>
Task Type: Verification

Objective:
<验证哪个实现/阶段是否满足验收标准>

Background:
<被验证的实现、提交或工作区状态；验收标准来源>

Authoritative Context:
- <验收标准文档>
- <实现报告/设计契约>
- <相关代码与测试>

Allowed Scope:
- 读取：<路径>
- 写入：仅 reports/<TASK-ID>-verification-<slug>.md
- 不修改源码、测试或配置

Forbidden Scope:
- 不修复缺陷（发现问题只报告）
- 不调整测试以制造通过
- 不 Commit / Push

Permission Boundary:
- Read: listed-paths
- Write: reports-only
- Execute: tests, build
- Network: none
- Dependencies: none

Autonomous Decision Boundary:
- 可自行决定：验证顺序、补充只读检查
- 必须暂停：需要修改代码才能验证、验收标准本身有歧义

Execution Steps:
1. 逐条提取验收标准。
2. 运行指定测试/构建与必要的只读检查。
3. 对照标准给出 PASS / FAIL / BLOCKED 及证据。
4. 写入验证报告。

Acceptance Criteria:
- 每条验收标准都有明确结论与证据
- 失败项包含复现命令与实际输出摘要
- 未修改任何源码

Test Requirements:
- <精确测试命令与期望结果>

Report Output Path: reports/<TASK-ID>-verification-<slug>.md
Git Authorization: none
````

### 8.5 Handover

````text
Task ID: PAW-HANDOVER-<YYYYMMDD>-<NN>
Task Type: Handover

Objective:
<交接哪个阶段/任务的状态给下一个执行者>

Background:
<已完成工作、当前门禁、下一阶段>

Authoritative Context:
- PROJECT_CONTEXT.md
- docs/implementation/rag-lab-current-status-2026-11-30.md
- <本阶段实现/验收报告>
- 当前代码、Git 状态、Migration 状态

Allowed Scope:
- 读取：repo
- 写入：仅 reports/<TASK-ID>-handover-<slug>.md

Forbidden Scope:
- 不修改源码、配置、测试或数据库
- 不清理工作区
- 不 Commit / Push

Permission Boundary:
- Read: repo
- Write: reports-only
- Execute: read-only
- Network: none
- Dependencies: none

Autonomous Decision Boundary:
- 可自行决定：交接报告结构、必读材料清单
- 必须暂停：发现状态与文档冲突、未提交变更来源不明

Execution Steps:
1. 核对分支、HEAD、remote、status、未跟踪文件。
2. 汇总已完成 / 未完成、测试证据、门禁、风险。
3. 列出下一阶段必读文档与前置条件。
4. 写入交接报告。

Acceptance Criteria:
- 交接对象无需原始聊天即可继续工作
- 事实、决策、建议、未决事项分离
- 明确下一步与禁止事项

Test Requirements:
- 默认不运行测试；引用既有测试结果时注明日期与来源

Report Output Path: reports/<TASK-ID>-handover-<slug>.md
Git Authorization: none
````

## 9. 报告与验收

- 报告默认写入 `reports/`，该目录内容不纳入 Git。
- 报告命名：`reports/<TASK-ID>-<type>-<slug>.md`。
- 详细模板与章节要求见 `.claude/skills/local-report/SKILL.md`。
- 报告必须包含：任务信息、结论摘要、证据、变更/发现、验证结果、风险与未决、下一步。
- 只有经过 Owner 审核确认的结论，才可进入 `docs/`、`PROJECT_CONTEXT.md` 或 ADR。
- Design 草案默认留在 `reports/`；如需写入 `docs/`，必须由 Owner 明确授权具体路径并标记 `PROPOSED`，且不得混入正式验收记录。
- 终端只输出摘要、报告路径与关键结果；不得用终端长文替代报告文件。

## 10. 暂停与升级

出现以下情况时，CC 必须停止受影响的工作，在报告中记录 `BLOCKED` 与所需决策，并等待 ChatGPT / Owner：

1. 任务范围、权限、Git 授权互相矛盾、缺失或来源不明。
2. 需要修改 `Forbidden Scope` 或超出 `Allowed Scope`。
3. 发现架构、数据模型、API 契约、依赖、成本、安全、许可证问题。
4. 文档与代码冲突，且无法在现有授权内判定。
5. 测试失败原因不明，或修复需要改变设计。
6. 发现密钥、个人配置或不可逆操作风险。
7. 需要真实外部网络、真实 LLM 或额外费用。

暂停不等于任务失败；隐藏问题继续施工才是失败。

## 11. 协议变更

- 本协议由 Project Owner 最终批准。
- ChatGPT 可提出修订；CC 只能提出 `PROPOSED` 变更建议，不得自行修改协议效力。
- 修订需记录版本、日期、变更点与批准状态。
- 本协议不取代 `PROJECT_CONTEXT.md` 的 Agent 契约、变更审查协议（CR Policy）和交接协议；冲突时以上位文档为准。
