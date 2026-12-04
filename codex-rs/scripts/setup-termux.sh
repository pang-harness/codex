#!/data/data/com.termux/files/usr/bin/bash
#
# Setup script for building the Codex CLI on Termux (Android).
#
# Usage (inside Termux):
#   bash scripts/setup-termux.sh
#
# The script installs the native build dependencies, configures the Rust
# linker/toolchain environment for Android, and builds the `codex` binary.

set -euo pipefail

if [ -z "${TERMUX_VERSION:-}" ] && [ ! -d "/data/data/com.termux/files/usr" ]; then
  echo "This script must run inside Termux." >&2
  exit 1
fi

PREFIX="${PREFIX:-/data/data/com.termux/files/usr}"
export PATH="$PREFIX/bin:$PATH"

echo "Installing Termux build dependencies..."
pkg install -y rust clang make pkg-config openssl libsqlite git perl cmake binutils

# Cargo's bundled libgit2 cannot always negotiate TLS on Android; use system git.
export CARGO_NET_GIT_FETCH_WITH_CLI=true

# Native C dependencies (ring, bundled SQLite, zstd, tree-sitter) are built
# with Termux's clang for the default aarch64-linux-android target.
export CC_aarch64_linux_android="${CC_aarch64_linux_android:-clang}"
export CXX_aarch64_linux_android="${CXX_aarch64_linux_android:-clang++}"
if command -v llvm-ar >/dev/null 2>&1; then
  export AR_aarch64_linux_android="${AR_aarch64_linux_android:-llvm-ar}"
else
  export AR_aarch64_linux_android="${AR_aarch64_linux_android:-ar}"
fi
export CARGO_TARGET_AARCH64_LINUX_ANDROID_LINKER="${CARGO_TARGET_AARCH64_LINUX_ANDROID_LINKER:-clang}"

# Termux keeps headers and libraries under $PREFIX; make them discoverable.
# `OPENSSL_NO_VENDOR` keeps vendored OpenSSL off even if a cross-target feature
# accidentally enables it, so the system OpenSSL from `pkg install openssl` is used.
export OPENSSL_DIR="${OPENSSL_DIR:-$PREFIX}"
export OPENSSL_NO_VENDOR="${OPENSSL_NO_VENDOR:-1}"
export PKG_CONFIG_PATH="${PKG_CONFIG_PATH:-$PREFIX/lib/pkgconfig}"

cd "$(dirname "$0")/.."

echo "Building codex (release)..."
cargo build --release --bin codex

echo
echo "Built: $(pwd)/target/release/codex"
echo "Install with: install -Dm755 target/release/codex \"$PREFIX/bin/codex\""
