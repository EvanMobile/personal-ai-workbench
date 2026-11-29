---
name: local-report
description: 在 reports/ 下生成受治理的本地工程报告（审计、设计、实施、验证、交接），强制终端只输出摘要且报告默认不进 Git。用于任何需要落盘工作报告的 Claude Code 任务结束时。
---

# local-report

## 何时使用

- 当前任务属于 GPT → CC 协议中的五类之一：Read-only Audit、Architecture & Design、Implementation、Verification、Handover。
- 任务 Prompt 指定了 `Report Output Path`，或要求“所有工作报告必须本地落盘”。
- 任务结束前需要向 Owner / ChatGPT 提供可审查的事实、证据与风险。

## 路径与命名

```text
reports/<TASK-ID>-<type>-<slug>.md
```

- `TASK-ID`：任务派发方给定，例如 `PAW-IMPL-20261130-01`。
- `type`：`audit` | `design` | `implementation` | `verification` | `handover`。
- `slug`：简短英文 kebab-case，描述任务主题。
- 示例：`reports/PAW-AUDIT-20261130-01-cc-environment-init.md`。

若目标文件已存在，不得覆盖；追加 `-v2` 或询问后再处理。

## 通用要求

1. 明确区分 **CONFIRMED（事实）**、**DECIDED（决策）**、**PROPOSED（提案）**、**PENDING（未决）**、**RISK（风险）**。
2. 每条实质结论都应有证据：文件路径与行号、实际执行的命令、测试输出摘要、Git 状态。
3. 未运行的测试必须说明原因；不得声称“测试通过”而没有实际运行。
4. 不写入密钥、token、Webhook、个人配置或本机绝对路径中的敏感信息。
5. 报告只写入 `reports/`（或任务明确指定的本地报告路径）。`docs/` 仅允许 Owner 明确授权具体路径的 `PROPOSED` 草案，且不得混入正式验收记录。
6. 不得 `git add` 报告文件；`reports/` 内容默认被 Git 忽略。
7. 终端只输出：结论摘要、关键变更、验证结果、报告路径、未决风险；长内容留在报告文件。

## 全部报告必备章节

```markdown
# <Task ID> — <标题>

## 1. 任务信息
- Task ID / Task Type / 日期 / Git Authorization
- 执行者与授权范围

## 2. 结论摘要
<3–6 条要点>

## 3. 依据与证据
<权威文档、代码位置、命令、测试结果>

## 4. 执行与发现
<实际做了什么、发现了什么>

## 5. 验证
<命令、结果、未运行项及原因>

## 6. 风险与未决
<RISK / PENDING / 需要谁决策>

## 7. 下一步
<建议，不代替 Owner 决策>
```

## 按任务类型追加

- **audit**：Git 现场（分支 / HEAD / remote / status）、权威文档入口、目录与模块结构、发现清单（按严重度）、最小化建议。
- **design**：问题定义、约束与既有决策、候选方案对比、推荐方案、影响面、待 Owner 决策项。
- **implementation**：改动文件清单、关键位置、测试与构建结果、与设计的偏差、回滚方式。
- **verification**：验收项矩阵（PASS / FAIL / BLOCKED）、实际命令与输出摘要、失败复现步骤、是否修改源码（应为否）。
- **handover**：完成 / 未完成、Git 与提交状态、门禁与前置条件、下一阶段必读材料、禁止事项。

## 完成后检查

1. 报告路径符合命名规则。
2. 报告包含事实、证据、风险与未决。
3. `git status` 中报告未被 stage。
4. 终端输出不超过摘要范围。
