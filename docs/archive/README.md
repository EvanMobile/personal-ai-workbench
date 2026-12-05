# Project Archive

**更新日期：** 2026-12-06
**用途：** 本目录保存阶段性工程档案，记录已完成范围、设计决策、验证证据与遗留事项。它是过程存档，不替代源码、测试、Git 历史或权威设计文档。

## 1. 权威顺序

```text
Owner 决策 / 已批准 ADR
  > Baseline / 定版设计文档
  > 源码 / 测试 / Migration / Git 当前事实
  > PROJECT_CONTEXT.md（经核对的上下文）
  > 本目录的阶段存档与历史记录
```

阶段存档不得被写成最终验收记录，也不得覆盖原始设计文档。

## 2. 存档清单

| 存档 | 日期 | 状态 | 说明 |
|---|---|---|---|
| [FE Design System / Infrastructure v1](fe-design-system-infrastructure-v1.md) | 2026-12-03 | Implemented / Verified / Commit pending | Semantic Tokens、Theme、Icon、Registry 与 Local Infrastructure 的阶段成果 |
| [Infrastructure Commit 1 v1](infrastructure-commit1-v1.md) | 2026-12-06 | Implemented; final nav review passed; code commit 82209cf; docs commit pending | 六域能力体系、61 项能力、628 项二级能力、状态/策略/关联数据、导航与六域 UI |

## 3. 仓库外权威设计文档

以下文件位于 Obsidian vault，不在本仓库内，本轮未复制、未修改：

- `80-Memory/六大核心工程能力 Baseline.md` — v1.0.1，六域 61 项能力的唯一分类依据；状态仍为 `ChatGPT final review pending`。
- `80-Memory/基础设施三个commit.md` — v2.0，三个 Commit 的范围、导航、页面与验收要求。
- `80-Memory/系统架构图.md` — 系统架构与模块关系参考；Commit 2 的完整画布仍待实施。

## 4. 维护规则

1. 新增阶段存档时同步更新本索引。
2. 保留历史存档的原始日期与结论；需要更正时使用 `Superseded` 或日期说明，并指向替代文档。
3. 不把施工摘要当作设计文档替代品。
4. 不修改 Baseline 或已定版设计文档。
5. 存在不确定事项时保留原始状态，不自行补充推断。
