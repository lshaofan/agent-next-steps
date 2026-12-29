<div align="center">

<img src="./harnesses/antigravity/assets/logo.svg" alt="Agent Next Steps Logo" width="72" height="72" />

# Agent Next Steps（Agent 下一步交互卡片）

**面向多 AI Agent Harness 的下一步交互式快捷卡片。**  
点一下直接发送 · 点图标仅复制 · 零额外 API 费用 · 用完或手打回复后自动消失

[![CI](https://github.com/lshaofan/agent-next-steps/actions/workflows/ci.yml/badge.svg)](https://github.com/lshaofan/agent-next-steps/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB.svg)](https://www.python.org/)
[![Antigravity](https://img.shields.io/badge/Harness-Antigravity-2563EB.svg)](#快速开始google-antigravity)

[English](./README.md) | **简体中文**

<br />

<img src="./docs/assets/demo-zh.gif" alt="Agent Next Steps 交互演示" width="780" />

</div>

---

Agent Next Steps 让当前对话里的 Agent 提出 1–2 个可执行的下一步。上图演示的是 Antigravity。Codex 的显示位置、发送和复制能力取决于客户端，终端可使用文字建议。

## 支持的 Agent Harness

| Harness | 当前状态 | 适配目录 |
| --- | --- | --- |
| **Google Antigravity** | 已发布（`v1.1.0`） | [`harnesses/antigravity`](./harnesses/antigravity) |
| **Pi Roam** | 已发布（`v0.1.0`，原生插件） | [`harnesses/pi-roam`](./harnesses/pi-roam) |
| **OpenAI Codex** | 本地插件，卡片支持为实验性 | [`harnesses/codex`](./harnesses/codex) |
| **Claude Code** | 规划中 | 欢迎 PR 共建 |

## 完整卡片模式的特性

- **结构化多选卡片**：同时给出 1–2 个具体下一步动作或方案选项，点一下即可确认执行。
- **点一下直接发送，点图标仅复制**：点击卡片主体直接作为下一条用户消息发送；点击右侧复制图标仅复制到剪贴板，方便修改后再发。
- **零额外 API 费用、无需 API Key**：由当前正在对话的 Agent 在同一轮顺手生成建议，本地服务不调用任何外部大模型或网络接口。
- **离开当前轮次自动消失，杜绝历史误点**：
  - 点击任意一张卡片后，整组卡片立即平滑消失并持久化落盘，刷新页面或重启后不会复活。
  - 在同一会话直接手打自定义回复时，生命周期 Hook 会自动将上一轮旧卡片置为过期，1–2 秒内自动消失。
  - 严格按会话隔离：在 A 会话继续聊天，绝不会误关 B 会话正在等待确认的卡片。
- **深浅色自适应 & 零运行期依赖**：后端仅使用 Python 3 标准库，前端已预打包为单文件，安装即用。

## 快速开始 · Pi Roam

原生 TypeScript Pi Roam 插件（`lshaofan.next-steps`，适配 Pi Roam `^1.10.0`），无需外部 Python/MCP 进程，也无需前端轮询：

- 在**输入框正上方**（回复正文与输入框之间）渲染 1–2 张紧凑卡片。
- **点卡片主体**直接发送并收起；**点右侧铅笔图标**把提示词填入输入框编辑、不发送；**点右上角 `×`** 关闭建议。
- 使用 Durable 按会话持久化（`scope: "conversation"`）并通过 Chord 实时推送；调用 `suggest_next_steps` 后直接结束当前轮（`control: { terminate: true }`），手动发新消息时由 `beforeRequest` 钩子自动使旧卡片失效。

```bash
./install.sh pi-roam
# 如希望用软链安装（后续 git pull 自动同步）：
./install.sh pi-roam --link
```

安装后在 **Pi Roam → Plugins** 页面点击 **Apply**（或运行 `pi-roam apply`）即可生效；也可以直接在 **Plugins → Add plugin** 中填写 `harnesses/pi-roam` 本地目录。

卸载时在 **Plugins** 页面关闭或移除 `lshaofan.next-steps`（或删除 `~/.config/pi/plugins/next-steps` 后点击 **Apply**）。

## 快速开始 · OpenAI Codex

在 macOS 或 Linux 上使用支持 `codex plugin` 的 Codex CLI 与 Python 3.9+（含 sqlite3）。在仓库根目录运行以下命令。

```bash
./install.sh codex
```

1. 在桌面端 **设置 → Hooks** 或 CLI `/hooks` 中检查 Next Steps 的 `UserPromptSubmit`。信任后打开新对话。更新后若脚本发生变化，需要重新审核。
2. 试着说「检查当前仓库的改动，不修改文件，最后用 suggest_next_steps 给我两个下一步选项」。
3. 支持 MCP Apps 的宿主可显示卡片，点击发送可能需要确认。不支持发送时只能复制。无法核验状态时，建议以不可点击的文字显示，避免误点。客户端未声明支持时，工具会提示模型在最终答复中给出编号建议。部分客户端可能同时显示两种形式。

所有启用并信任此 Hook 的会话都会收到同一条输出指令。需要提供下一步建议时，先在可见消息中写完正文，再把 `suggest_next_steps` 作为最后一次工具调用。返回 `cards` 时立即结束，不再追加文字。返回 `text` 或工具不可用时，只补充编号建议。插件无法强制模型遵守顺序，实际显示位置由客户端决定。

CLI 0.180.0 将 `enable_mcp_apps` 标为开发中。可运行 `codex features list` 查看当前状态。安装脚本不会更改实验开关或代为信任 Hook。如接受全局影响，可用 `codex features enable enable_mcp_apps` 试用，关闭用 `codex features disable enable_mcp_apps`。

Hook 只记录线程、轮次、批次、状态和时间，保存在 `$CODEX_HOME/agent-next-steps/` 下的 `cards.sqlite3` 和按线程区分的 `.turn` 文件中（默认在 `~/.codex` 下）。新输入让本线程的旧卡片失效。缺少线程或轮次标识、初次未运行 Hook 时，工具提供文字建议。生成建议不会授权提交、推送或部署。

Codex 使用安装缓存。拉取新版本后重跑 `./install.sh codex`，无需 `--link` 或 `--force`。卸载时依次执行以下命令，保留本地状态文件。

```bash
codex plugin remove next-steps@agent-next-steps
codex plugin marketplace remove agent-next-steps
```

## 快速开始：Google Antigravity

### 环境要求

- Google Antigravity（支持 MCP Apps 与插件 Hooks）
- Python 3.9+（`PATH` 中存在 `python3`）

### 安装（macOS / Linux）

```bash
git clone https://github.com/lshaofan/agent-next-steps.git
./agent-next-steps/install.sh antigravity
```

如果希望用软链安装（后续只需 `git pull` 即可直接同步更新）：

```bash
./agent-next-steps/install.sh antigravity --link
```

### 安装（Windows PowerShell）

```powershell
git clone https://github.com/lshaofan/agent-next-steps.git
Copy-Item -Recurse -Force ".\agent-next-steps\harnesses\antigravity" "$env:USERPROFILE\.gemini\config\plugins\next-steps"
```

> **Windows 提示**：如果你的环境只有 `python` 而没有 `python3`，请将 `mcp_config.json` 中的 `"command": "python3"` 与 `hooks.json` 中的 `python3 ./hooks/lifecycle.py` 改为 `python`。

安装到 `~/.gemini/config/plugins/next-steps/` 后无需构建、无需重启，从**下一轮对话**起自动生效；后续可随时在 Antigravity 的 **Plugins → Next Steps** 页面一键开关或卸载。

## Antigravity 工作原理

```text
Agent 输出完整文字回复
   │
   ├─► PreToolUse Hook 记录 (conversationId, itemsHash)
   │
   ▼
调用 MCP 工具：suggest_next_steps(items)
   ├─► 签发绑定到该会话的持久化 batchId
   └─► 在回复最底部渲染内联卡片（ui/app.html）

用户操作：
   ├─► 点击卡片 ──► app.sendMessage() + app_mark_batch_used() ──► 整组持久化消失
   └─► 手动回复 ──► PreInvocation (invocationNum=0) 标为 expired ──► 卡片自动消失
```

### 仓库结构

```text
agent-next-steps/
├── harnesses/
│   ├── codex/               # Codex MCP + UserPromptSubmit
│   ├── pi-roam/             # 原生 Pi Roam 插件（worker + web + Durable 状态）
│   └── antigravity/         # 开箱即用的 Antigravity MCP App + Hook 插件
│       ├── plugin.json
│       ├── mcp_config.json  # 注册 suggest_next_steps（eager: true 一级直出）
│       ├── hooks.json       # 失败放行（fail-open）的 PreInvocation & PreToolUse Hook
│       ├── bin/             # 纯 Python 标准库 MCP 服务与原子持久化状态库
│       ├── hooks/           # 生命周期 Hook 处理脚本
│       ├── rules/AGENTS.md  # 触发时机与底部渲染顺序规则
│       └── ui/              # 预打包单文件 app.html + TypeScript 源码
├── docs/assets/             # 英文与中文动态演示图
├── install.sh               # macOS / Linux 一键安装脚本
├── tests/
│   ├── test_codex.py
│   ├── test_pi_roam.py      # Pi Roam 清单、接线与 install.sh 测试
│   └── test_antigravity.py  # 端到端 MCP 协议与生命周期 Hook 测试
├── CONTRIBUTING.md
└── LICENSE
```

## Antigravity 更新与卸载

**更新：**

```bash
cd agent-next-steps && git pull && ./install.sh antigravity --force
```

*(若使用 `--link` 软链安装，直接 `git pull` 即可生效。)*

**卸载：**

在 Antigravity 的 **Plugins** 设置页关闭/卸载，或直接删除目录：

```bash
rm -rf ~/.gemini/config/plugins/next-steps
```

## 本地开发与贡献

欢迎贡献新的 Harness 适配（Claude Code、OpenCode 等），详见 [CONTRIBUTING.md](./CONTRIBUTING.md)。

```bash
python3 tests/test_antigravity.py
python3 tests/test_codex.py
python3 tests/test_pi_roam.py
node --test harnesses/pi-roam/test/normalize.test.ts
```

## Antigravity 常见问题

- **老长会话仍输出旧的纯文本建议**：超长对话有历史格式惯性，在会话中提醒一句（“以后末尾下一步建议一律调用 `suggest_next_steps` 出底部交互卡片”）或执行 `/compact` 即可切过来。
- **卡片跑到了文字上方**：保持 `rules/AGENTS.md` 中的顺序约定——先输出完整正文，最后再调用 `suggest_next_steps`。

## 许可证

[MIT](./LICENSE)
