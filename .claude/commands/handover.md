---
description: 生成阶段交接报告并核验工作区状态（Handover）
argument-hint: "[阶段或任务范围]"
---

按 `docs/governance/gpt-cc-task-handoff-protocol.md` 执行 **Handover**。

交接范围：$ARGUMENTS（为空时交接当前阶段全部工作）

要求：

1. 核对分支、HEAD、remote、`git status`、未跟踪文件与暂存状态。
2. 汇总已完成 / 未完成、测试与验证证据、当前门禁、风险、下一步与禁止事项。
3. 不修改源码、配置、测试或数据库；不清理工作区；不 Commit / Push。
4. 使用 `.claude/skills/local-report/SKILL.md`，把完整报告写入 `reports/PAW-HANDOVER-<YYYYMMDD>-<NN>-<slug>.md`。
5. 终端只输出：交接摘要、报告路径、下一阶段必读材料与门禁。
