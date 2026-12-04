# termux-codex

**termux-codex** 是基于 [openai/codex](https://github.com/openai/codex) 的开源 fork，面向 Android Termux 环境做了兼容适配与功能精简。**不接入任何官方模型服务**，仅保留自定义模型（custom provider）接入方式。

- 上游许可：Apache-2.0（见 [LICENSE](LICENSE)）
- 维护守则与同步策略：见 [AGENTS.md](AGENTS.md)

> 注意：上游官方的安装渠道（`chatgpt.com/codex/install.sh`、npm `@openai/codex`、Homebrew `codex`）安装的是**官方版本**，不包含本仓库的适配，也无法获得本 fork 的行为。请使用本文的构建方式。

---

## 与上游的差异

| 项目 | 上游 Codex CLI | 本 fork |
|---|---|---|
| 内置默认模型选择器 | 展示 bundled 预设模型 | **隐藏**，仅展示自定义目录中的模型 |
| ChatGPT / OpenAI 官方 API 接入 | 官方登录与 API key 流程 | **不提供**，只走用户自配 `model_providers` |
| OS 沙箱（Seatbelt / bubblewrap / MXC） | 各平台启用 | **Android 上跳过**，命令以 `Auto` 模式直接执行 |
| `codex sandbox` 子命令 | 可用 | Termux 构建中不可用 |
| 剪贴板图片粘贴 | 支持 | **不支持**（Termux 无对应能力） |
| 凭据存储 | 系统钥匙串优先 | 钥匙串不可用时回退 `~/.codex/auth.json` |
| TLS 根证书 | 系统标准路径 | 优先读取 `$PREFIX` 下 Termux 证书目录 |
| V8 / code-mode 依赖 | 随 workspace 构建 | 可用 `tools/termux/codex-trim-v8.py` 可逆裁剪（省磁盘与网络） |
| TUI / app-server / exec / 工具调用 | — | **完整保留** |

## 分支与上游的关系

本仓库唯一主干分支为 `main`，同步推送至 `origin`（gitee）与 `github`（pang-harness）；上游 `upstream`（openai/codex）只读，永不合并其 `main` 开发分支。

```
openai/codex ────────────────────────────────────────────────（上游，只读）
  └─ rust-v0.173.0（fcff6f63，稳定 tag，另含 3 个 release 修补）
  └─ 1df7f6d42b（分支基点：上游 main，版本线 0.174.0，晚于 0.173 发布约 561 个提交）
       └─ termux-codex main（+7 个 fork 提交 → 当前 HEAD）
```

fork 相对上游基点 `1df7f6d42b` 的全部独有提交：

| 提交 | 类型 | 内容 |
|---|---|---|
| `7f55e0d12a` | feat | 隐藏内置默认模型，不在 `/model` 选择器中显示 |
| `bef4f73f9b` | docs | 新增 app-server 使用指南（docs/app-server.md） |
| `53d1845a23` | feat | Android/Termux 平台支持（沙箱跳过、证书、shell、剪贴板、HTTP 路由等） |
| `6a2b2d20ad` | feat | Termux 兼容完善与版本升级至 0.174.0（`$PREFIX` 证书目录、README 分支说明） |
| `bafa52e56b` | build | Termux 构建资产：V8 workspace 可逆裁剪 + 精简配置（tools/termux/） |
| `1f63202afe` | docs | 新增 AGENTS.md（fork 定位、修改守则、稳定版同步策略） |
| `3d3254a2ab` | docs | README 重写为 fork 定位版本 |

差异规模：**31 个文件，+1658 / −263 行**。集中在 `codex-rs` 的 `exec-server`、`models-manager`、`sandboxing`、`mxc-sandbox`、`http-client`、`network-proxy`、`file-system`、`shell-command`、`tui`、`cli`，外加 `tools/termux/`、`docs/`、`AGENTS.md`、`README.md` 与 `.trae/` 开发配置。逐文件清单与保护规则见 [AGENTS.md](AGENTS.md) 的 Upstream deltas to preserve。

## 安装与构建

### Termux（Android，主要目标）

```shell
git clone https://gitee.com/guodaolinyi/codex.git   # 或 git@github.com:pang-harness/codex.git
cd codex/codex-rs
bash scripts/setup-termux.sh                        # 安装依赖并构建 release
install -Dm755 target/release/codex "$PREFIX/bin/codex"
```

可选：在受限网络或小存储设备上，构建前先裁掉 V8 相关 workspace 成员（可随时 `revert` 恢复）：

```shell
python3 tools/termux/codex-trim-v8.py apply
```

### 桌面（Linux / macOS / Windows）

与上游一致（`just` / `cargo` / `pnpm`），平台差异均以 `cfg(target_os = "android")` 或运行时判断隔离，桌面行为不受影响。精简版配置可通过 `codex -p termux`（见 `tools/termux/termux.config.toml`）按需启用。

## 接入自定义模型（唯一方式）

本 fork 不提供可直接使用的默认模型，使用前需配置至少一个自定义 provider。

`~/.codex/config.toml` 示例（本地模型目录）：

```toml
model = "my-model"
model_provider = "my-gateway"
model_catalog_json = "/data/data/com.termux/files/home/.codex/models.json"

[model_providers.my-gateway]
name = "My Gateway"
base_url = "https://gateway.example.com/v1"
env_key = "MY_GATEWAY_API_KEY"
wire_api = "responses"
```

对应的 `models.json`（Codex catalog 格式）：

```json
{
  "models": [
    {
      "slug": "my-model",
      "display_name": "My Model",
      "description": "通过自建网关接入的模型",
      "visibility": "list",
      "priority": 1,
      "supported_in_api": true,
      "supported_reasoning_levels": [
        { "effort": "low", "description": "快速" },
        { "effort": "medium", "description": "均衡" },
        { "effort": "high", "description": "深度推理" }
      ],
      "shell_type": "unified_exec",
      "support_verbosity": false,
      "truncation_policy": { "mode": "bytes", "limit": 10000 },
      "base_instructions": "You are Codex, a coding agent.",
      "context_window": 128000,
      "max_context_window": 128000,
      "experimental_supported_tools": []
    }
  ]
}
```

要点：

- 只有 `visibility = "list"` 的模型会进入 `/model` 列表；`priority` 越小越靠前，优先级最高者作为默认模型。
- 每个模型必须提供 `base_instructions` 或 `model_messages.instructions_template`。
- 也可以让网关提供目录：在 provider 中设置 `model_catalog_url = "https://gateway.example.com/v1/codex/models"`，返回相同的 catalog JSON（**不是**公开的 `/v1/models` 格式）。
- 未配置任何目录时，仍可用 `codex -m <slug>` 或 `codex exec -m <slug>` 显式指定模型。

## 已知限制

- Android 无 OS 级沙箱，命令直接执行，请自行确认执行环境安全。
- 剪贴板仅支持纯文本，不支持图片粘贴。
- 无系统钥匙串时凭据以明文保存在 `~/.codex/auth.json`，请使用设备级加密存储。

## 版本策略

- 基线：上游稳定版本 `0.174.0`（紧随 `rust-v0.173.0` 之后的上游发布点）。
- **只跟进上游 stable release tag（`rust-vX.Y.Z`，不含 alpha/beta/rc）**，不合并上游 `main` 开发分支。
- 同步流程与兼容性验证清单见 [AGENTS.md](AGENTS.md) 的 Upstream sync policy。

## 文档

- [AGENTS.md](AGENTS.md) — fork 定位、上游差异清单、修改守则（贡献者与 AI agent 必读）
- [docs/app-server.md](docs/app-server.md) — app-server 使用指南
- [docs/config.md](docs/config.md) / [docs/install.md](docs/install.md) — 上游通用文档
- 上游完整文档：<https://developers.openai.com/codex>

---

本仓库同样基于 [openai/codex](https://github.com/openai/codex)，遵循 Apache-2.0 License，详见 [LICENSE](LICENSE)。
