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

相比单行输入框灰色预测文字，**Agent Next Steps** 直接在每次回复最底部渲染 **1–2 张结构化的可执行选项卡片**——非常适合二选一方案拍板、确认提交/发版，或一键启动下一步验收，不用再反复手打确认指令。

## 支持的 Agent Harness

| Harness | 当前状态 | 适配目录 |
| --- | --- | --- |
| **Google Antigravity** | 已发布（`v1.1.0`） | [`harnesses/antigravity`](./harnesses/antigravity) |
| **OpenAI Codex** | 规划中 | 欢迎 PR 共建 |
| **Claude Code** | 规划中 | 欢迎 PR 共建 |

## 核心特性

- **结构化多选卡片**：同时给出 1–2 个具体下一步动作或方案选项，点一下即可确认执行。
- **点一下直接发送，点图标仅复制**：点击卡片主体直接作为下一条用户消息发送；点击右侧复制图标仅复制到剪贴板，方便修改后再发。
- **零额外 API 费用、无需 API Key**：由当前正在对话的 Agent 在同一轮顺手生成建议，本地服务不调用任何外部大模型或网络接口。
- **离开当前轮次自动消失，杜绝历史误点**：
  - 点击任意一张卡片后，整组卡片立即平滑消失并持久化落盘，刷新页面或重启后不会复活。
  - 在同一会话直接手打自定义回复时，生命周期 Hook 会自动将上一轮旧卡片置为过期，1–2 秒内自动消失。
  - 严格按会话隔离：在 A 会话继续聊天，绝不会误关 B 会话正在等待确认的卡片。
- **深浅色自适应 & 零运行期依赖**：后端仅使用 Python 3 标准库，前端已预打包为单文件，安装即用。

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

## 工作原理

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
│   └── test_antigravity.py  # 端到端 MCP 协议与生命周期 Hook 测试
├── CONTRIBUTING.md
└── LICENSE
```

## 更新与卸载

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

欢迎贡献新的 Harness 适配（Codex、Claude Code、OpenCode 等），详见 [CONTRIBUTING.md](./CONTRIBUTING.md)。

```bash
python3 tests/test_antigravity.py
```

## 常见问题

- **老长会话仍输出旧的纯文本建议**：超长对话有历史格式惯性，在会话中提醒一句（“以后末尾下一步建议一律调用 `suggest_next_steps` 出底部交互卡片”）或执行 `/compact` 即可切过来。
- **卡片跑到了文字上方**：保持 `rules/AGENTS.md` 中的顺序约定——先输出完整正文，最后再调用 `suggest_next_steps`。

## 许可证

[MIT](./LICENSE)
