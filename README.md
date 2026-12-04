<p align="center"><strong>Codex CLI</strong> is a coding agent from OpenAI that runs locally on your computer.
<p align="center">
  <img src="https://github.com/openai/codex/blob/main/.github/codex-cli-splash.png" alt="Codex CLI splash" width="80%" />
</p>
</br>
If you want Codex in your code editor (VS Code, Cursor, Windsurf), <a href="https://developers.openai.com/codex/ide">install in your IDE.</a>
</br>If you want the desktop app experience, run <code>codex app</code> or visit <a href="https://chatgpt.com/codex?app-landing-page=true">the Codex App page</a>.
</br>If you are looking for the <em>cloud-based agent</em> from OpenAI, <strong>Codex Web</strong>, go to <a href="https://chatgpt.com/codex">chatgpt.com/codex</a>.</p>

## 本分支说明

本仓库是基于 Codex CLI 的 **Termux / Android 兼容分支**，与上游的主要差异：

- **移除内置默认模型渠道**：`/model` 选择器不再展示 bundled 预设模型，只保留自定义模型接入方式。
- **Android 无沙箱降级**：Termux 上不启用 OS 沙箱，命令以 `Auto` 模式直接执行，`codex sandbox` 子命令不可用。
- **功能限制**：不支持剪贴板图片粘贴；系统钥匙串不可用时，凭据回退保存到 `~/.codex/auth.json`。

### 在 Termux 上构建

```shell
cd codex-rs
bash scripts/setup-termux.sh
install -Dm755 target/release/codex "$PREFIX/bin/codex"
```

### 添加自定义模型

本分支不提供可直接使用的默认模型，需要先配置至少一个自定义模型。

使用本地模型目录时，`~/.codex/config.toml` 示例：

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

说明：

- 只有 `visibility = "list"` 的模型会进入 `/model` 列表；`priority` 越小越靠前，优先级最高者作为默认模型。
- 每个模型必须提供 `base_instructions` 或 `model_messages.instructions_template`。
- 也可以让网关提供目录：在 provider 中设置 `model_catalog_url = "https://gateway.example.com/v1/codex/models"`，返回相同的 catalog JSON（不是公开的 `/v1/models` 格式）。
- 未配置任何目录时，仍可用 `codex -m <slug>` 或 `codex exec -m <slug>` 显式指定模型。

---

## Quickstart

### Installing and running Codex CLI

Run the following on Mac or Linux to install Codex CLI:

```shell
curl -fsSL https://chatgpt.com/codex/install.sh | sh
```

Run the following on Windows to install Codex CLI:

```shell
powershell -ExecutionPolicy ByPass -c "irm https://chatgpt.com/codex/install.ps1 | iex"
```

The standalone installers download from `https://releases.openai.com/codex` by default and fall back to GitHub Releases if a metadata or asset download is unavailable. To force GitHub Releases, set `CODEX_INSTALLER_USE_RELEASES_OPENAI_COM` to `false` (`0` and `no` are also accepted):

```shell
curl -fsSL https://chatgpt.com/codex/install.sh | CODEX_INSTALLER_USE_RELEASES_OPENAI_COM=false sh
```

```powershell
$env:CODEX_INSTALLER_USE_RELEASES_OPENAI_COM='false'; irm https://chatgpt.com/codex/install.ps1 | iex
```

Codex CLI can also be installed via the following package managers:

```shell
# Install using npm
npm install -g @openai/codex
```

```shell
# Install using Homebrew
brew install --cask codex
```

Then simply run `codex` to get started.

<details>
<summary>You can also go to the <a href="https://github.com/openai/codex/releases/latest">latest GitHub Release</a> and download the appropriate binary for your platform.</summary>

Each GitHub Release contains many executables, but in practice, you likely want one of these:

- macOS
  - Apple Silicon/arm64: `codex-aarch64-apple-darwin.tar.gz`
  - x86_64 (older Mac hardware): `codex-x86_64-apple-darwin.tar.gz`
- Linux
  - x86_64: `codex-x86_64-unknown-linux-musl.tar.gz`
  - arm64: `codex-aarch64-unknown-linux-musl.tar.gz`

Each archive contains a single entry with the platform baked into the name (e.g., `codex-x86_64-unknown-linux-musl`), so you likely want to rename it to `codex` after extracting it.

</details>

### Using Codex with your ChatGPT plan

Run `codex` and select **Sign in with ChatGPT**. We recommend signing into your ChatGPT account to use Codex as part of your Plus, Pro, Business, Edu, or Enterprise plan. [Learn more about what's included in your ChatGPT plan](https://help.openai.com/en/articles/11369540-codex-in-chatgpt).

You can also use Codex with an API key, but this requires [additional setup](https://developers.openai.com/codex/auth#sign-in-with-an-api-key).

## Docs

- [**Codex Documentation**](https://developers.openai.com/codex)
- [**Contributing**](./docs/contributing.md)
- [**Installing & building**](./docs/install.md)
- [**Open source fund**](./docs/open-source-fund.md)

This repository is licensed under the [Apache-2.0 License](LICENSE).
