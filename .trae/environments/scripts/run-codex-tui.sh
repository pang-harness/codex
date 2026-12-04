#!/usr/bin/env bash
# Build this checkout's Codex CLI and open its TUI in a macOS Terminal window
# (the TUI needs a real TTY, so it is presented through Terminal.app).
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"

# cargo is not on the non-interactive PATH.
# shellcheck disable=SC1091
source "$HOME/.cargo/env"
# Fetch git dependencies with the system git: cargo's libgit2 TLS handshake
# fails against chromium.googlesource.com (SecureTransport error).
export CARGO_NET_GIT_FETCH_WITH_CLI=true

# Reuse an already running instance instead of starting a second TUI.
if pgrep -f "codex-rs/target/debug/codex" >/dev/null 2>&1; then
  osascript -e 'tell application "Terminal" to activate'
  exit 0
fi

cd "$repo_root/codex-rs"
cargo build --bin codex

osascript \
  -e "tell application \"Terminal\" to do script \"cd '$repo_root' && exec ./codex-rs/target/debug/codex --no-daemon\"" \
  -e 'tell application "Terminal" to activate'
