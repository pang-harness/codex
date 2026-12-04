# Agents guide — termux-codex (Termux / Android fork of `openai/codex`)

**termux-codex** is a trimmed fork of the upstream
[Codex CLI](https://github.com/openai/codex) targeted at Termux on Android. It keeps the
TUI / app-server / exec pipeline intact but drops the pieces that cannot work (or are not
wanted) on a phone:

- No bundled model picker entries — users bring their own model through a custom provider.
- No OS-level sandbox on Android — commands run in `Auto` mode.
- No ChatGPT / OpenAI OAuth onboarding in the user-facing flows.

Keep changes minimal and rebase-friendly against upstream **stable releases** (see
Upstream sync policy below). Every delta should have a Termux-specific reason; do not
opportunistically refactor upstream code.

## Upstream deltas to preserve

These are the intentional divergences. Do **not** revert them when syncing with upstream.

- **Model picker hides bundled presets.**
  `codex-rs/models-manager/src/manager.rs` — `list_models` / `bundled_model_slugs` /
  `hide_bundled_presets` mark bundled entries `show_in_picker = false`. Bundled metadata
  is still loaded so model-info lookups and default-selection fallback keep working; only
  the picker view is filtered. Related tests under
  `codex-rs/app-server/tests/suite/v2/model_list*.rs` and `gateway_oauth_tests.rs` encode
  this behavior.
- **Android sandbox skip.**
  `codex-rs/exec-server/src/sandbox_selection.rs`, `codex-rs/sandboxing/manager.rs`,
  and `codex-rs/exec-server/src/sandbox_integrity/android.rs` short-circuit sandbox setup
  on Android. `codex sandbox` is unavailable in Termux builds; do not try to make it work.
- **Termux TLS / cert paths.**
  `codex-rs/network-proxy/src/native_certs.rs` prefers the cert directory under `$PREFIX`
  before falling back to system locations. Keep honoring `$PREFIX`.
- **Termux build deps & toolchain wiring.**
  `codex-rs/scripts/setup-termux.sh` installs `rust clang make pkg-config openssl
  libsqlite git perl cmake binutils` via `pkg`, sets `CARGO_NET_GIT_FETCH_WITH_CLI=true`,
  points `CC/CXX/AR_*_linux_android` at Termux clang/llvm-ar, and exports `OPENSSL_DIR`,
  `OPENSSL_NO_VENDOR=1`, `PKG_CONFIG_PATH`. Do not switch to vendored OpenSSL on Android.
- **Platform-specific file-system, shell, clipboard, HTTP routing.**
  `codex-rs/file-system/src/lib.rs`, `codex-rs/shell-command/src/shell_detect.rs`,
  `codex-rs/tui/src/clipboard_paste.rs`, and
  `codex-rs/http-client/src/route_aware_client_pool.rs` have small `cfg(target_os =
  "android")` / runtime branches. Clipboard image paste is intentionally unsupported.
- **Auth fallback when keyring is missing.**
  When no system keyring is available (the common Termux case), credentials persist to
  `~/.codex/auth.json`. Do not add a hard keyring requirement.
- **Termux build assets under `tools/termux/`.**
  `codex-trim-v8.py` is a reversible switch (apply/revert/status/diff) that drops the
  `code-mode-host` / `code-mode-runtime` / `v8-poc` workspace members so cargo's
  `[patch.crates-io] v8` no longer fetches rusty_v8 and Chromium abseil-cpp during
  resolution; backups live in the user cache dir, never in the repo.
  `codex-config.toml` is a standalone trimmed Termux config (analytics/feedback/otel
  off, `metrics_exporter = "none"`), and `termux.config.toml` is a profile-v2 override
  layer for `codex -p termux` so desktop builds keep the default feature set.

## Upstream sync policy

Sync only against upstream **stable releases** — tags matching `rust-v<X.Y.Z>` with no
`alpha` / `beta` / `rc` suffix (e.g. `rust-v0.173.0`). Never merge the upstream `main`
development branch: it moves hundreds of commits between releases and drags unfinished
APIs into this fork.

Current baseline: `0.174.0`, taken from upstream `main` commit `1df7f6d42b` (~561 commits
after `rust-v0.173.0` on the development line; the fork adds 7 commits on top of it,
listed in the “分支与上游的关系” section of `README.md`). Align to the `rust-v0.174.x`
stable tag at the next sync.

Sync procedure:

1. `git fetch upstream tag rust-vX.Y.Z` (the `upstream` remote points to
   `openai/codex`).
2. Rebase the fork commits onto the tag, resolving each item in “Upstream deltas to
   preserve” by hand — never blanket-accept either side.
3. Re-verify on a real Termux device: `scripts/setup-termux.sh` builds cleanly, the
   `/model` picker stays empty without a custom catalog, the sandbox is skipped on
   Android, certs resolve under `$PREFIX`, and auth falls back to `~/.codex/auth.json`.
4. Push to `origin` (gitee) and `github` only after every check passes.

## Model access: custom provider only

There is **no default model** shipped in this fork. Users must configure at least one
provider before `/model` will show anything. Two supported catalog sources:

1. Local file: `model_catalog_json = "<path>/models.json"` in `~/.codex/config.toml`.
2. Remote catalog: `model_catalog_url = "<base>/codex/models"` on the provider entry.
   This must return the Codex catalog JSON, **not** the public OpenAI `/v1/models` shape.

Provider entry still uses the standard Codex fields:

```toml
[model_providers.my-gateway]
name = "My Gateway"
base_url = "https://gateway.example.com/v1"
env_key = "MY_GATEWAY_API_KEY"
wire_api = "responses"
```

Every catalog entry must set `base_instructions` (or
`model_messages.instructions_template`) and `visibility = "list"` to appear in the picker.
The lowest `priority` becomes the default. With no catalog configured,
`codex -m <slug>` / `codex exec -m <slug>` still work as an explicit escape hatch.

Do not reintroduce OpenAI-hosted defaults, ChatGPT sign-in prompts, or first-run flows
that call `chatgpt.com` / `api.openai.com` without an explicit user-configured provider.

## Build

- **Termux / Android** (the primary target):
  ```shell
  python3 tools/termux/codex-trim-v8.py apply   # optional: skip V8-related workspace members
  cd codex-rs
  bash scripts/setup-termux.sh
  install -Dm755 target/release/codex "$PREFIX/bin/codex"
  ```
- **Desktop** (macOS / Linux / Windows): unchanged from upstream — use `just`, `cargo`,
  or `pnpm` at the repo root as documented in `README.md` and `docs/install.md`.

## Editing rules for agents

- Prefer `#[cfg(target_os = "android")]` or a narrow runtime check over forking an
  upstream function. Keep the patch surface small so future `git rebase` onto the next
  stable tag stays cheap.
- Do not add new bundled models, provider presets, or an `openai` default provider to
  the picker. Bundled catalog data may only be used internally (lookup / default).
- Do not gate Termux fixes behind a feature flag that ships off-by-default on desktop —
  they should apply automatically on Android.
- Keep Chinese comments in user-facing docs (`README.md`) and English comments in code
  to match upstream style.
- Before touching `models-manager`, `app-server` model catalog tests, or `sandboxing`,
  re-read this file: those are the modules most likely to break the fork contract when
  upstream moves.
