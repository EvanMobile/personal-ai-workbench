# Claude Code Permission Policy

**状态：** Active — 2026-12-01 Owner 授权施工并审查
**适用项目：** Personal AI Workbench
**配置入口：** `.claude/settings.json`（项目共享）
**个人配置：** `.claude/settings.local.json`（本地，不提交）
**模式：** Manual Permission Mode；`defaultMode: default`；Auto/Bypass 禁用
**当前规则量：** 144 Allow / 179 Ask / 89 Deny
**当前 SHA-256：** `8cca5cdf4576a93410d62db1f78240579852e782a29f53dc147a0c48c3a6f75c`

## 1. 目的与边界

本策略用于减少 RAG 施工期间安全、重复、高频操作的确认中断，同时保留高危操作、敏感数据、项目外访问和不可逆动作的边界。

不得将本策略解释为：

- 放宽 Owner 对 Commit / Push、Migration、数据库写入或安全变更的授权要求；
- 允许读取真实 `.env`、密钥、凭据或用户数据；
- 允许绕过 Claude Code 的权限判断或使用 Bypass Permissions；
- 允许全局 `Bash` 放行。

## 2. 配置分层

| 层级 | 文件 | 作用 | 是否提交 |
|---|---|---|---|
| 项目共享 | `.claude/settings.json` | Allow / Ask / Deny、`blockReadsOutsideWorkingDirectories`、PreToolUse Hooks | 是 |
| 项目本地 | `.claude/settings.local.json` | 个人项目级 Allow（当前仅 Serena REPL、`git status`） | 否，本地忽略 |
| 用户级 | `~/.claude/settings.json` | 个人全局设置；当前无 `permissions` | 否 |
| Managed | 未配置本地 managed settings | 无覆盖 | 否 |

优先级：`deny > ask > allow`；列表合并；项目本地高于项目共享，高于用户级。当前所有相关 Ask 均来自项目共享配置。

## 3. 权限分层

### Tier 1 — 安全只读

自动执行项目内只读命令：`pwd`、`ls`、`cat`、`head`、`tail`、`find`、`grep`、`rg`、`wc`、`file`、`stat`、`jq`；Git 查询；项目内 Read/Grep/Glob；`.env.example` 读取。

### Tier 2 — 受控工程操作

自动执行明确的测试、检查、构建和本地开发命令：`pytest`、`ruff`、`mypy`、`pnpm check:*`、`pnpm build`、`pnpm exec tsc/eslint/prettier/vite`、`uvicorn`、`fastapi`、Alembic 只读查询。

### Tier 3 — 工程修改

源码、配置与 Schema/Migration 修改保持 Manual 确认；`git add` / `git commit` 在工具层 Allow，但仍必须遵守 Owner 授权与交接协议。

### Tier 4 — 高危操作

继续 Ask 或 Deny：`psql`、Git Push、Force Push、Migration 执行、数据库破坏性操作、真实凭据、项目外路径、全局安装、发布/登录、远程安装脚本、批量 Add 等。

## 4. 本轮关键变更

1. **`.env.example` 误报修复**
   - 移除宽泛 `Bash(*.env*)` Ask。
   - 新增真实 env 的窄 Ask：`*.env`、`*.env.local*`、`*.env.production*`、`*.env.development*`、`*.env.test*`、`*.env.staging*`、`*.env.prod*`、`*.env.dev*`、`*.envrc*`。
   - 新增 Secret Env PreToolUse Hook：识别 `.env` / `.envrc` / `.env.*`，明确排除 `.env.example`；只返回 Ask。
   - 文件工具继续保留 `Read(.env)` / `Edit(.env)` Deny 与 `! .env.example` 例外。
2. **Git Push 收紧**
   - `Bash(git push *)` 从 Allow 移入 Ask，满足 Tier 4 “Git Push 仍需确认”。
   - 既有 Owner 授权协议不变；Force Push 仍 Deny。
3. **未变**
   - `psql` 仍 Ask；未添加不安全的全量 Allow。
   - `blockReadsOutsideWorkingDirectories: true` 保留。
   - `additionalDirectories` 未添加；项目子目录本来就在工作目录内。
   - Auto/Bypass 继续禁用。

## 5. 未解决问题

| 编号 | 问题 | 当前状态 | 影响 |
|---|---|---|---|
| P1 | 只读 `psql` 仍 Ask | 未解决 | 无只读 DB 角色；未擅自创建数据库角色 |
| P2 | `.env.example` 误报 | 已修复 | 真实 `.env` 仍 Ask/Deny |
| P3 | 复杂变量/循环仍可能 Ask | 未修改 | Shell 分析限制；未用宽泛 Allow 绕过 |
| P4 | `cd` + `git` 等跨目录组合仍可能 Ask | 未修改 | 建议拆分命令/从项目根执行 |
| P5 | 组合命令仍可能因未匹配 Ask | 未修改 | 需逐项定位，不扩大权限 |
| 其他 | Secret Hook 依赖 `python3`；UI `/permissions` 未验证 | 待补充 | Python 不可用时窄 Ask 兜底；UI 需 Owner 核对 |

**P1 后续建议：** Owner 授权创建只读数据库角色（仅 `CONNECT`、`USAGE`、`SELECT`），再增加严格限定 `Bash(psql -U <ro-role> *)` Allow；Migration/DROP/TRUNCATE/DELETE/UPDATE/INSERT 继续 Ask/Deny。

## 6. 验证记录

- JSON 语法：通过。
- `claude doctor`：`No installation issues found`，无权限规则告警。
- Secret Hook：`.env.example` 不 Ask；真实 `.env`/`.env.local`/`.envrc`/`cp .env.example .env` Ask。
- Git Hook：普通 add/commit/push 不触发；`:branch`、`-f` 触发。
- 规则完整性：无重复、无精确 Allow/Ask/Deny 交叉。
- 项目外读取：`blockReadsOutsideWorkingDirectories` 生效。
- `pnpm check:i18n`：5/5 通过。
- 未执行真实 Git Push、psql、数据库写入或 `/permissions` UI 验证。
- 本地备份 `backups/settings-before-yes-fix-20261201-005305.json` 保持本地、被 Git 忽略，不纳入版本控制。

## 7. 变更控制

- 权限策略修改必须由 Owner 授权，并记录原因、影响范围、验证证据与未解决问题。
- 不得删除全部 Ask/Deny、关闭项目外保护、使用 Bypass Permissions 或通过 Shell 包装绕过权限判断。
- Git Push 的工具层确认与 Owner 授权是两层独立要求，不得互相替代。
- 权限策略不代表安全边界；Shell 解析、递归读取、脚本与函数内部行为仍需人工审查与协议约束。
