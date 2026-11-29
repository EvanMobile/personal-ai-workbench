---
description: 按 GPT → CC 协议执行只读工程审计，报告写入 reports/
argument-hint: "[审计范围或关注点]"
---

按 `docs/governance/gpt-cc-task-handoff-protocol.md` 执行 **Read-only Audit**。

审计范围：$ARGUMENTS（为空时审计整个仓库）

要求：

1. 先读 `CLAUDE.md` 及其列出的权威文档；检查 `git status`、分支、HEAD、remote、未跟踪文件。
2. 不假设工作区干净；不修改源码、配置、测试、Schema、Migration 或数据库。
3. 不 Commit / Push；不移动或删除既有文件。
4. 使用 `.claude/skills/local-report/SKILL.md`，把完整报告写入 `reports/PAW-AUDIT-<YYYYMMDD>-<NN>-<slug>.md`。
5. 终端只输出：审计结论、关键发现、报告路径、未决风险。
