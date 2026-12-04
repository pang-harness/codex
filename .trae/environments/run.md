# Run notes

## Common prerequisites

- macOS (verified on macOS 15.7.3, Apple Silicon). The TUI is presented through `Terminal.app`.
- Rust toolchain is pinned by `codex-rs/rust-toolchain.toml` (1.99.1, with clippy/rustfmt/rust-src).
- `cargo` is not on the non-interactive PATH; run `source "$HOME/.cargo/env"` first.
- First build downloads crates plus the workspace's git dependencies (rusty_v8's Chromium submodules, ~3 GB) and took 36m16s here.

### One-time setup (already done on this machine)

```bash
rustup toolchain install 1.99.1-aarch64-apple-darwin --profile minimal --component clippy,rustfmt,rust-src
```

- Do not let rustup auto-install with the default profile: it also pulls `rust-docs`, which stalled at ~60 KB/s here. The minimal profile finished in ~15 s.

## codex-tui

- Action: `codex-tui` in [run.json](./run.json).
- Launcher: [run-codex-tui.sh](./scripts/run-codex-tui.sh) builds `codex-rs/target/debug/codex` and opens it in a new `Terminal.app` window (the TUI needs a TTY).
- Always fetch git dependencies with the system git (`CARGO_NET_GIT_FETCH_WITH_CLI=true`): cargo's libgit2 fails with `SecureTransport error` against `chromium.googlesource.com`.
- Run the TUI with `--no-daemon`: a source build has no complete local package, so the shared background server refuses to start (`this CLI has no complete local package`).
- Startup evidence: `./target/debug/codex --version` prints `codex-cli 0.0.0`; the TUI window shows the "Welcome to Codex" sign-in chooser.
- First-run sign-in (ChatGPT account / device code / API key) is user-owned and not verified here.
