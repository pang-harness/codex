# Codex app-server 使用指南

> 适用对象：需要通过程序化方式调用 Codex 的客户端开发者。
> 适用版本：本仓库当前源码构建（`codex-cli 0.0.0`）。app-server 协议标注为 experimental，升级后请重新生成 bindings 并核对本文。

## 1. 概述

`codex app-server` 是 Codex 的常驻服务进程，对外提供 **JSON-RPC 2.0** 接口。TUI、IDE 扩展、Python SDK 等上层产品都通过它驱动 Codex 会话。

与其他入口的区别：

| 入口 | 形态 | 适用场景 |
| --- | --- | --- |
| `codex` | 交互式 TUI | 人在终端里直接使用 |
| `codex exec` | 一次性进程 + JSONL 事件输出 | 脚本、CI、简单自动化 |
| `codex app-server` | 长驻服务 + 双向 JSON-RPC | IDE 集成、多轮会话、需要审批交互的客户端 |
| `codex mcp` | MCP 客户端配置管理 | 让 Codex 连接外部 MCP server（方向相反） |

app-server 的核心特征：

- 服务端主动推送流式事件（文本增量、命令输出、diff 等），不是请求-响应一问一答。
- 服务端会反向向客户端发请求（命令审批、文件修改审批、请求用户输入、MCP elicitation），客户端必须能处理。
- 一个进程可同时承载多个连接、多个 thread；thread 会持久化到 `$CODEX_HOME`（默认 `~/.codex`）。

## 2. 启动与传输

### 2.1 传输方式

通过 `--listen` 指定，默认为 stdio：

| 参数 | 说明 |
| --- | --- |
| `stdio://`（默认） | 由客户端进程拉起，stdin/stdout 上按行交换 JSON（JSONL），stderr 为日志 |
| `unix://` 或 `unix://PATH` | Unix domain socket，默认路径由服务端决定 |
| `ws://IP:PORT` | WebSocket，多客户端连接场景；需要配合 `--ws-auth` |
| `off` | 不监听传输层（特殊用途） |

stdio 模式注意：**每条消息必须是单行 JSON**，不能 pretty print；日志写入 stderr，不要混进 stdout。

### 2.2 基本启动命令

```bash
# 从源码构建的二进制
./codex-rs/target/debug/codex app-server

# 显式 stdio
codex app-server --listen stdio://

# WebSocket，能力令牌鉴权
codex app-server --listen ws://127.0.0.1:4222 \
  --ws-auth capability-token \
  --ws-token-file /absolute/path/to/token

# Unix socket
codex app-server --listen unix:///tmp/codex-app-server.sock
```

### 2.3 daemon 与代理

```bash
codex app-server daemon start|stop|restart|version   # 后台常驻
codex app-server daemon enable-remote-control        # 开启远程控制
codex app-server daemon disable-remote-control
codex app-server proxy                               # 把本地 stdio 转发到已运行的 daemon
```

源码构建场景下，daemon/remote-control 依赖“完整本地包”，可能出现 `this CLI has no complete local package`；直接以 stdio 启动 `codex app-server` 不受影响。

### 2.4 常用启动参数

| 参数 | 说明 |
| --- | --- |
| `-c, --config key=value` | 覆盖 `~/.codex/config.toml` 配置，value 按 TOML 解析 |
| `--enable <FEATURE>` / `--disable <FEATURE>` | 开关 feature，等价于 `-c features.<name>=true/false` |
| `--strict-config` | 配置里出现当前版本不认识的字段时直接报错 |
| `--print-startup-config` | 只校验配置并按 JSON 打印 requirements，不启动服务 |
| `--startup-oauth` | 在 stdio 上提供启动期 requirements/OAuth 辅助通道 |
| `--startup-sign-out` | 启动前先登出 |
| `--analytics-default-enabled` | 默认开启 analytics（默认关闭，需显式 opt-in） |
| `--ws-auth <MODE>` | WebSocket 鉴权模式：`capability-token` / `signed-bearer-token` |
| `--ws-token-file <PATH>` | capability-token 模式的令牌文件绝对路径 |

## 3. 协议基础

### 3.1 消息类型

所有消息遵循 JSON-RPC 2.0：

| 类型 | 特征 | 方向 |
| --- | --- | --- |
| 请求 Request | 带 `id` + `method` + `params` | 双向 |
| 响应 Response | 带相同 `id` + `result` 或 `error` | 双向 |
| 通知 Notification | 只有 `method` + `params`，无 `id` | 双向 |
| 服务端请求 Server Request | 带 `id` 的请求，由服务端发起 | server → client |

### 3.2 错误格式

标准 JSON-RPC 错误码，服务端会在 `error.data` 里补充机器可读的原因。已明确的约定：

| 码 | 场景 | data 示例 |
| --- | --- | --- |
| `-32600` | 无效请求 / 关闭期间拒绝新工作 / 状态冲突 | `{"reason":"serverShuttingDown"}`、`{"reason":"readStateConflict", ...}`、`{"type":"modelProviderNotConfigured", ...}` |
| `-32602` | 参数错误（如 `thread/list` 的 ID 过滤器超过 100 条） | — |
| `-32603` | 服务端内部错误（如 `useStateDbOnly` 时状态库无法服务查询） | — |
| `-32601` | 未知方法（如已移除的 `thread/rollback`） | — |

客户端应基于 `error.data.reason` / `error.data.type` 分支处理，不要匹配 message 文本。

### 3.3 连接与并发

- 单个 app-server 可同时服务多个连接，thread 是共享的，跨连接变更会以通知广播。
- 同一 thread 上的输入类请求会被串行化；客户端可用 `thread/unsubscribe` 释放订阅。
- 每个连接可通过 `initialize.capabilities.optOutNotificationMethods` 精确退订某些通知方法。

## 4. 握手：initialize

连接后的第一条业务消息必须是 `initialize`：

```json
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{
  "clientInfo":{"name":"my-client","title":"My Client","version":"0.1.0"},
  "capabilities":{"experimentalApi":true}
}}
```

成功响应：

```json
{"jsonrpc":"2.0","id":1,"result":{
  "userAgent":"codex_cli_rs/0.0.0",
  "codexHome":"/Users/you/.codex",
  "platformFamily":"unix",
  "platformOs":"macos"
}}
```

随后发送无参数通知（服务端仅记录，不强制但建议发送）：

```json
{"jsonrpc":"2.0","method":"initialized"}
```

### 4.1 capabilities 字段

| 字段 | 说明 |
| --- | --- |
| `experimentalApi` | 使用实验方法与实验字段的前提；不开则只能访问稳定 API |
| `requiredHumanApproval` | 声明客户端能向真人展示 `humanCommand` 审批并只返回一次性决定，需要同时开 `experimentalApi` |
| `explicitGatewayOauth` | 使用显式的网关 OAuth 登录流程，而不是自动打开浏览器 |
| `requestAttestation` | 允许服务端发起 `attestation/generate` |
| `mcpServerOpenaiFormElicitation` | 旧式 `openai/form` MCP 扩展 opt-in，新客户端应改用 `extensions` |
| `optOutNotificationMethods` | 精确退订的通知方法名数组，例如 `["thread/started"]` |
| `extensions` | 客户端声明的 MCP 扩展配置 |

## 5. 对象模型

- **Thread**：一条会话，含历史、配置（模型、审批策略、沙箱）、附件等。用 `thread/start` 创建，`thread/resume` 恢复，`thread/fork` 分叉。
- **Turn**：Thread 中的一轮用户输入及其全部执行。用 `turn/start` 发起，`turn/steer` 追加输入，`turn/interrupt` 打断。状态为 `inProgress` / `completed` / `interrupted` / `failed`。
- **Item**：Turn 内的原子条目，通过 `item/started`、`item/completed` 推送。常见 `type`：
  - `userMessage`、`agentMessage`、`reasoning`、`plan`
  - `commandExecution`、`fileChange`、`mcpToolCall`、`dynamicToolCall`
  - `functionCallOutput`、`imageView`、`contextCompaction`
  - `enteredReviewMode`、`exitedReviewMode`、`subAgentActivity`
- **ServerRequest**：服务端反向请求，如审批（`item/commandExecution/requestApproval`）与用户输入。

## 6. 最小调用流程

### 6.1 创建 Thread

```json
{"jsonrpc":"2.0","id":2,"method":"thread/start","params":{
  "cwd":"/Users/bytedance/01_projects/codex",
  "model":"<自定义模型 slug>",
  "approvalPolicy":"on-request",
  "sandbox":"workspace-write"
}}
```

响应关键字段：

```json
{"jsonrpc":"2.0","id":2,"result":{
  "thread":{"id":"<threadId>"},
  "model":"<model>",
  "modelProvider":"<providerId>",
  "cwd":"/Users/bytedance/01_projects/codex",
  "approvalPolicy":"on-request",
  "sandbox":"<sandboxPolicy>",
  "reasoningEffort":null
}}
```

同时推送 `thread/started`。

`thread/start` 常用可选参数：

| 参数 | 说明 |
| --- | --- |
| `model` / `modelProvider` | 指定模型与 provider |
| `cwd` | 工作目录 |
| `approvalPolicy` | `untrusted` / `on-request` / `never`（实验性 `granular`） |
| `sandbox` | `read-only` / `workspace-write` / `danger-full-access` |
| `permissions` | 命名权限 profile，不能与 `sandbox` 同用 |
| `config` | thread 级配置覆盖（JSON map） |
| `baseInstructions` / `developerInstructions` | 覆盖指令 |
| `ephemeral` | 临时会话，不持久化 |
| `historyMode` | 持久化历史格式（实验） |

### 6.2 发起 Turn

```json
{"jsonrpc":"2.0","id":3,"method":"turn/start","params":{
  "threadId":"<threadId>",
  "input":[{"type":"text","text":"列出最近的改动"}]
}}
```

响应：

```json
{"jsonrpc":"2.0","id":3,"result":{"turn":{"id":"<turnId>","status":"inProgress"}}}
```

`input` 支持的类型（JSON 中 `type` 为 camelCase）：

| type | 关键字段 |
| --- | --- |
| `text` | `text`，可选 `textElements` |
| `image` | base64 图片引用 + 可选 `detail` |
| `localImage` | `path` + 可选 `detail` |
| `audio` / `localAudio` | 音频引用 / 本地路径 |
| `skill` | `name` + `path` |
| `mention` | `name` + `path` |

`turn/start` 还支持按轮覆盖：`model`、`effort`、`summary`、`outputSchema`、`approvalPolicy`、`approvalsReviewer`、`sandboxPolicy`、`permissions`、`cwd`、`serviceTier` 等。传 `outputSchema` 可约束最后一轮助手消息为指定 JSON 结构。

### 6.3 处理事件

服务端按顺序推送：

1. `turn/started`
2. `item/started` → `item/agentMessage/delta`（流式）→ `item/completed`
3. 命令执行时：`item/commandExecution/outputDelta`、`item/commandExecution/terminalInteraction`
4. 文件变更时：`item/fileChange/patchUpdated`、`turn/diff/updated`
5. `thread/tokenUsage/updated`
6. `turn/completed`

### 6.4 打断

```json
{"jsonrpc":"2.0","id":4,"method":"turn/interrupt","params":{
  "threadId":"<threadId>",
  "turnId":"<turnId>"
}}
```

### 6.5 继续与分叉

- `thread/resume`：恢复已持久化会话，继续 `turn/start`。
- `thread/steer`：向正在运行的 turn 追加输入。
- `thread/fork`：从指定边界分叉新会话。
- 历史读取：`thread/list`、`thread/read`、`thread/items/list`、`thread/items/read`。

## 7. 方法总览

方法名以 [common.rs](../codex-rs/app-server-protocol/src/protocol/common.rs) 为准，下表为常用方法。

### 7.1 初始化与诊断

| 方法 | 说明 |
| --- | --- |
| `initialize` | 握手与能力协商 |
| `server/diagnostics` | 进程级诊断信息（实验） |
| `environment/info` | 连接配置的 environment，返回 shell 与默认 cwd（实验） |

### 7.2 Thread

| 方法 | 说明 |
| --- | --- |
| `thread/start` | 新建会话 |
| `thread/resume` | 恢复会话 |
| `thread/fork` | 分叉会话 |
| `thread/list` | 分页列出本地会话，支持 `currentAccountOnly`、`includedThreadIds`、`excludedThreadIds`、`useStateDbOnly` |
| `thread/read` | 读取会话详情与只读状态 |
| `thread/items/list` | 分页读取某 turn 的 items，支持条目锚点 cursor |
| `thread/items/read` | 读取单条 item 的完整输出（配合 `deferOutput`） |
| `thread/search` / `thread/search/stream` | 搜索本地历史（stream 为实验） |
| `thread/archive` / `thread/unarchive` | 归档/取消归档 |
| `thread/delete` | 删除会话 |
| `thread/revert` | 回滚分页 thread（`thread/rollback` 已移除） |
| `thread/inject_items` | 注入历史条目 |
| `thread/settings/update` | 更新 thread 级设置 |
| `thread/memory/read` | 读取 thread 的记忆摘要（实验） |
| `thread/sample` | 基于 thread 的一次采样请求（实验） |
| `thread/unsubscribe` | 释放对 thread 的订阅 |

### 7.3 Turn

| 方法 | 说明 |
| --- | --- |
| `turn/start` | 发起一轮 |
| `turn/steer` | 向运行中的 turn 追加输入 |
| `turn/interrupt` | 打断当前 turn |
| `turn/settings/update` | 只修改当前 turn 后续步骤的设置（实验） |

### 7.4 模型与 Provider

| 方法 | 说明 |
| --- | --- |
| `model/list` | 分页列出模型；`modelProvider` 选择 provider，`includeHidden` 包含隐藏模型 |
| `modelProvider/list` | 列出可用 provider 摘要 |
| `modelProvider/default/set` | 设置默认 provider |
| `modelProvider/config/write` | 增改 provider 配置（patch 语义） |

`model/list` 返回项关键字段：`id`、`model`、`displayName`、`description`、`hidden`、`supportedReasoningEfforts`、`defaultReasoningEffort`、`serviceTiers`、`isDefault`。

### 7.5 账户

| 方法 | 说明 |
| --- | --- |
| `account/read` | 当前账户与 workspace routing |
| `account/login/start` | 发起登录（支持 API key、ChatGPT、Bedrock 等） |
| `account/login/cancel` | 取消登录 |
| `account/logout` | 登出 |
| `account/rateLimits/read` | 读取速率/用量限制，可传 `threadId` 选择 provider 账户 |
| `account/gatewayOAuth/read` / `login` / `cancel` | 网关 OAuth 显式流程 |
| `account/bedrock/setup` | Bedrock 账户配置 |
| `account/gcp/setup` | Vertex AI 账户配置（实验） |
| `account/voiceSettings/read` / `write` | 语音设置（实验） |

### 7.6 配置、MCP 与插件

| 方法 | 说明 |
| --- | --- |
| `config/read` | 读取生效配置 |
| `config/value/write` | 写入配置项 |
| `configRequirements/read` | 读取 managed requirements |
| `config/mcpServer/reload` | 重载 MCP server 配置 |
| `mcpServerStatus/list` | 列出 MCP server 状态、能力与工具 |
| `mcpServer/oauth/login` | 发起 MCP OAuth 登录 |
| `mcpServer/resource/read` | 读取 MCP 资源 |
| `plugin/list` / `plugin/installed` / `plugin/read` / `plugin/install` / `plugin/uninstall` | 插件管理 |
| `review/start` | 在指定 thread 上发起代码审查 |

### 7.7 命令与进程（实验）

| 方法 | 说明 |
| --- | --- |
| `command/exec` | 在服务端执行命令并流式输出 |
| `process/spawn` | 启动长驻进程，配合 `process/outputDelta`、`process/exited` |

## 8. 通知参考

客户端必须能处理任意未知通知（忽略即可），以下是常用通知：

| 通知 | 说明 |
| --- | --- |
| `error` | 异步错误 |
| `thread/started` | 新 thread 已创建 |
| `thread/status/changed` | thread 状态变化 |
| `thread/closed` | thread 被关闭 |
| `thread/archived` / `thread/unarchived` / `thread/deleted` | 生命周期变更 |
| `thread/name/updated` | 标题变化 |
| `thread/tokenUsage/updated` | token 用量 |
| `turn/started` / `turn/completed` | 轮次边界 |
| `turn/diff/updated` | 本轮聚合 diff |
| `turn/plan/updated` | 计划步骤变化 |
| `item/started` / `item/completed` | 条目边界 |
| `item/agentMessage/delta` | 助手文本增量 |
| `item/plan/delta` | 计划文本增量（实验） |
| `item/commandExecution/outputDelta` | 命令输出增量 |
| `item/commandExecution/terminalInteraction` | 终端交互事件 |
| `item/fileChange/patchUpdated` | 文件补丁更新 |
| `item/mcpToolCall/progress` | MCP 工具进度 |
| `serverRequest/resolved` | 某个服务端请求已被处理 |
| `account/updated` | 账户变化 |
| `mcpServer/startupStatus/updated` | MCP server 启动状态 |

## 9. 服务端反向请求

### 9.1 命令审批

服务端发起：

```json
{"jsonrpc":"2.0","id":"approval-1","method":"item/commandExecution/requestApproval","params":{
  "threadId":"...","turnId":"...","itemId":"...",
  "command":"...","cwd":"...","reason":"..."
}}
```

客户端用同一 `id` 回复：

```json
{"jsonrpc":"2.0","id":"approval-1","result":{"decision":"accept"}}
```

`decision` 取值：

| 值 | 含义 |
| --- | --- |
| `accept` | 允许本次执行 |
| `acceptForSession` | 允许本次并加入会话级审批缓存 |
| `decline` | 拒绝，turn 继续 |
| `cancel` | 拒绝并立即打断 turn |
| `acceptWithExecpolicyAmendment` | 允许并应用执行策略修订（实验） |
| `applyNetworkPolicyAmendment` | 应用网络策略规则（实验） |

### 9.2 其他反向请求

| 方法 | 场景 |
| --- | --- |
| `item/fileChange/requestApproval` | 文件修改审批 |
| `item/tool/requestUserInput` | 工具向用户提问（实验） |
| `mcpServer/elicitation/request` | MCP server elicitation |
| `attestation/generate` | 上游 attestation（需客户端 opt-in） |

注意：`turn/completed` 可能在审批尚未回复时被并发推送；客户端要以 `serverRequest/resolved` 或自身状态为准，避免残留请求。

## 10. 生成类型定义

协议类型由 Rust 源码生成，务必用与二进制同版本的命令生成：

```bash
# TypeScript 类型
codex app-server generate-ts --out ./generated --experimental

# JSON Schema
codex app-server generate-json-schema --out ./schema --experimental
```

- `--out/-o` 必填。
- `--experimental` 包含实验方法与字段；不传则只生成稳定 API。
- `generate-ts` 可选 `--prettier <bin>` 格式化输出。
- 协议权威定义在 `codex-rs/app-server-protocol/src/protocol/`：方法名总表在 `common.rs`，`initialize` 在 `v1.rs`，thread/turn/item 结构在 `v2/` 下。

## 11. 调试与验证

仓库自带 `codex-app-server-test-client`，可直接验证客户端行为：

```bash
cd codex-rs

# 构建 codex
cargo build -p codex-cli --bin codex

# 以 WebSocket 方式启动 app-server
cargo run -p codex-app-server-test-client -- \
  --codex-bin ./target/debug/codex \
  serve --listen ws://127.0.0.1:4222 --kill

# 发一轮消息
cargo run -p codex-app-server-test-client -- send-message-v2 "hello"

# 其他常用命令
cargo run -p codex-app-server-test-client -- model-list
cargo run -p codex-app-server-test-client -- thread-list --limit 5
cargo run -p codex-app-server-test-client -- thread-resume <THREAD_ID>
cargo run -p codex-app-server-test-client -- watch   # 打印全部原始流量
```

`send-message` / `send-message-v2` 会交互式处理 `request_user_input`，是审批/提问流程的现成参考。

## 12. 自定义模型接入注意事项

`model/list` 与 TUI 使用同一套模型目录逻辑：

- 模型目录来自 `model_catalog_json`（绝对路径的本地 JSON）或 provider 的 `model_catalog_url`；两者都没有时列表为空，但仍可在 `thread/start` / `turn/start` 中显式传 `model`。
- 目录条目只有 `visibility: "list"` 才进入默认列表；`includeHidden: true` 可拿到隐藏项。
- `priority` 越小越靠前，最高优先级者作为默认模型。
- 每个条目必须带 `base_instructions` 或 `model_messages.instructions_template`，否则启动即报错。
- 本仓库当前实现会隐藏 bundled 内置模型，`model/list` 只返回账号远端下发和自定义目录中的模型。
- `wire_api` 目前只支持默认的 `responses`，网关需要兼容 `/v1/responses`。

## 13. 注意事项与常见问题

1. **协议是 experimental**：主流方法稳定，但字段会变化；升级 Codex 后重新生成 bindings。
2. **stdio 分帧**：一行一个 JSON；不要输出多行 JSON，也不要把日志写到 stdout。
3. **先 initialize 再发业务请求**：除 `--startup-oauth` 辅助通道外，未初始化的业务请求会被拒绝。
4. **错误处理分支**：使用 `error.data.reason` / `error.data.type`，不要匹配错误文案。
5. **stderr 是日志**：客户端应持续读取 stderr，否则 pipe 满了可能阻塞服务端。
6. **会话持久化**：非 `ephemeral` thread 写入 `$CODEX_HOME`；测试时建议用独立 `CODEX_HOME` 隔离（例如 `export CODEX_HOME=$(mktemp -d)`）。
7. **源码构建与 daemon**：daemon/remote-control 在源码构建下可能因缺少完整本地包失败；直接 stdio 启动不受影响。
8. **关闭语义**：优雅关闭期间新工作会被拒绝，返回 `-32600` 且 `data.reason = "serverShuttingDown"`。
9. **WebSocket 鉴权**：对外监听时必须配置 `--ws-auth` 与 `--ws-token-file`，否则连接无法建立。

## 14. 参考资料

- [app-server 行为说明与变更日志](../codex-rs/app-server/README.md)
- [测试客户端使用说明](../codex-rs/app-server-test-client/README.md)
- [协议方法总表](../codex-rs/app-server-protocol/src/protocol/common.rs)
- [initialize 参数与响应](../codex-rs/app-server-protocol/src/protocol/v1.rs)
- [thread 参数结构](../codex-rs/app-server-protocol/src/protocol/v2/thread.rs)
- [turn 参数与事件结构](../codex-rs/app-server-protocol/src/protocol/v2/turn.rs)
- [item 与审批 decision 定义](../codex-rs/app-server-protocol/src/protocol/v2/item.rs)
- [Python SDK 文档](../sdk/python/docs/api-reference.md)（Python SDK 即 app-server 的 typed JSON-RPC 客户端）
- [Python SDK 客户端实现](../sdk/python/src/openai_codex/client.py)
