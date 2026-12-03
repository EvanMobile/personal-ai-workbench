# FE Design System / Infrastructure — Stage Archive v1

**Date:** 2026-12-03
**Status:** `IMPLEMENTED / VERIFIED (BUILD + FE CHECKS + VISUAL SPOT CHECK) / COMMIT PENDING`

本存档记录 Personal AI Workbench Web FE 在 Design System、Theme、Registry 与 Local Infrastructure 方向上的阶段成果。它是阶段工程存档，不替代源码、测试或 Git 事实。

## 1. 阶段背景与目标

- 将 Application Shell 从局部硬编码样式迁移到 FLEXOKI Base Primitive + Semantic Tokens。
- 统一 Dark / Light Theme、Typography、Spacing、Surface、Border、Elevation 与状态语义。
- 将全站图标收敛到集中式 `Icon.tsx`，统一使用 `lucide-react`。
- 将 Engineering Capability Registry（静态）与 Local Infrastructure Ops（真实运维）分离。
- 保持 760px Chat Overlay Drawer 与既有 Workspace 布局。

## 2. Design System 架构

- `apps/web/src/styles.css`：`:root` 语义 Token、Light 覆盖、组件样式与 legacy aliases。
- FLEXOKI Base Primitive：Paper / Black / Red / Orange / Yellow / Green / Cyan / Blue / Purple / Magenta。
- Semantic Token：`--color-bg/surface/text/border/action/link/success/warning/danger` 等。
- Legacy aliases 在迁移期保留，避免旧组件失效。
- Light Theme 为 **provisional**：结构完整，但未使用官方 50–950 色阶，对比度仍需最终色板验证。

## 3. Theme

- `apps/web/src/theme/ThemeProvider.tsx`：`paw.theme.v1`、Dark 默认、localStorage 持久化。
- `apps/web/index.html`：首屏前应用持久化主题，避免闪烁。
- `apps/web/src/components/ThemeSwitcher.tsx`：Dark / Light 切换，Light 标注 provisional。
- `apps/web/src/main.tsx`：ThemeProvider 包裹应用。

## 4. Icon

- `apps/web/src/components/Icon.tsx` 是唯一 Lucide 出口。
- 页面与组件不直接 import Lucide；Infrastructure Registry/Local Ops 使用集中图标名。
- 图标尺寸、strokeWidth、颜色由调用方/Token 控制。

## 5. Topbar / TabStrip / Workspace

- Topbar：品牌区独立 Logo 空间、两行文字层级；Theme/Language/API/Panel 操作保持右侧。
- 1280px 以下隐藏中央 Work Session 文案区域，品牌负责把操作区推到右侧。
- TabStrip 只渲染 Work Session；`+` 仍为 Capture，不是通用 Session 入口。
- Workspace：三栏布局、可调宽度；760px 下 Chat 为 Overlay Drawer。

## 6. Registry 与 Local Infrastructure 边界

### Registry

- `apps/web/src/infrastructure/registry.ts`、`InfrastructureView.tsx`、`InfrastructureDetailView.tsx`、`components/infrastructure/*`。
- 静态能力目录：evaluate / planned / in-progress / adopted / rejected。
- 不调用运维 API、不轮询；状态是工程记录，不是运行时健康。
- 不把 Registry 状态称为实际运行状态。

### Local Infrastructure

- `apps/web/src/views/LocalInfrastructureView.tsx`。
- 真实 API：`GET /api/v1/infrastructure/status`、`POST /actions/{start|stop|restart}`。
- 局部 `InfrastructureStatusProvider` 只在页面挂载时轮询；离开即卸载。
- 状态来自真实后端；Start/Stop/Restart 需确认；不自动启动。
- 截图采集时真实状态：`overall=stopped`、Colima stopped、Docker unavailable、Compose stopped、Langfuse unreachable；未执行任何生命周期操作。

## 7. Responsive

- 760px：Context Panel 隐藏、Chat 变为 `position:absolute` Overlay Drawer（`min(92vw, 380px)`），resize divider 隐藏。
- 940px：Context Panel 隐藏，Chat 仍为右侧列。
- 1280/1600：三栏 / 中央区域按宽度收缩。
- 截图矩阵检查未发现横向页面溢出。

## 8. 多轮 Polish 关键调整

- Semantic Token 迁移与 Legacy aliases。
- Topbar 品牌垂直留白与水平空间分配。
- Infrastructure 状态色独立于 FLEXOKI 品牌色阶（Runtime Status vs Operation Lifecycle vs Action Controls）。
- Capability Domain Header 对齐、Registry 状态徽标可读性。
- Local Ops Hero 独立状态区、按钮层级、生命周期完成标记。

## 9. 验证与证据

- 历史 FE 验证：`pnpm build` PASS；`check:i18n` 5/5、RAG i18n 3/3、chat commands 3/3、RAG polling 3/3、infrastructure rules 13/13（历史记录，Stage B 仅在必要时复跑）。
- Stage B 截图：`reports/fe-final/`，5 个可访问页面 × 4 视口 × 2 主题 = 40 张；另 2 张 760 Chat Drawer；程序化检查页面横向溢出均为 0。
- Page WorkSession 截图缺失：当前数据库无 Page 数据，且未获授权执行 Migration/写入；未伪造。
- Registry/Local Ops 边界源码检查通过：Registry 无 API/轮询；Local Ops 使用真实 status/action API。

## 10. 已知限制 / Deferred

- Light Theme 仍为 provisional。
- Vite chunk >500 kB 警告。
- Page WorkSession 未纳入本阶段截图验收（无可用 Page 数据）。
- `App.tsx` / `types.ts` 当前整体版本包含未提交的 Personal Knowledge 变更，Stage B 不拆分/不暂存；FE 提交范围以 Stage B Review 为准。
- 未执行 Docker Start/Stop/Restart；Local Ops 截图只反映采集时真实状态。

## 11. 本轮完成状态

**IMPLEMENTED / VERIFIED (BUILD + FE CHECKS + VISUAL SPOT CHECK) / COMMIT PENDING**

- Design System / Theme / Icon / Registry / Local Ops / Responsive 代码在当前工作区已实现。
- 文档与截图已归档；未 Commit / Push。
