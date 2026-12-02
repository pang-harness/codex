#!/usr/bin/env python3
"""可选裁剪 codex-rs 的 V8 相关 workspace 成员。

`codex` 二进制本身不需要 V8：只有 code-mode-host / code-mode-runtime / v8-poc
这三个 workspace 成员会拉 rusty_v8（连带 chromium 的 abseil-cpp 子模块）。
在受限网络（无法访问 chromium.googlesource.com）或磁盘紧张的环境里，裁剪掉
它们可以显著降低依赖解析成本；标准 Linux 构建同样可选用。

用法:
    codex-trim-v8.py apply    [--manifest PATH] [--verify]
    codex-trim-v8.py revert   [--manifest PATH]
    codex-trim-v8.py status   [--manifest PATH]
    codex-trim-v8.py diff     [--manifest PATH]

裁剪状态通过仓库外的备份文件记录，仓库本身除了 Cargo.toml 内容外不产生任何
额外文件。
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
# 备份写到用户缓存目录，避免在仓库里留下未跟踪文件。
STATE_DIR = Path(
    os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
) / "codex-trim-v8"

# 脚本既可以在仓库外运行，也可以作为 tools/termux/ 下的入库副本运行。
MANIFEST_CANDIDATES = (
    os.environ.get("CODEX_RS_CARGO_TOML"),
    str(SCRIPT_DIR.parent.parent / "codex-rs" / "Cargo.toml"),
    str(SCRIPT_DIR.parent / "codex" / "codex-rs" / "Cargo.toml"),
    str(Path.cwd() / "codex-rs" / "Cargo.toml"),
    str(Path.cwd() / "Cargo.toml"),
)
DEFAULT_MANIFEST = next(
    (Path(p) for p in MANIFEST_CANDIDATES if p and Path(p).is_file()), None
)

# 从 [workspace] members 列表中移除的条目。
MEMBER_ENTRIES = {"code-mode-host", "code-mode-runtime", "v8-poc"}
# 从 [workspace.dependencies] / [patch.*] 表中移除的键。
DEP_KEYS = {"v8", "codex-code-mode-runtime"}
# 上游原样 manifest 应当命中的全部裁剪点，用于区分 keep 与 mixed。
EXPECTED_TOKENS = (
    {f"member:{name}" for name in MEMBER_ENTRIES}
    | {"dep:v8", "dep:codex-code-mode-runtime", "patch:v8"}
)

KEEP = "keep"
TRIMMED = "trimmed"


def backup_path(manifest: Path) -> Path:
    # 用路径摘要区分不同仓库副本，避免多份 checkout 互相覆盖备份。
    token = hashlib.sha256(str(manifest.resolve()).encode()).hexdigest()[:12]
    return STATE_DIR / f"cargo.toml.{token}.orig"


def classify(lines: list[str]) -> tuple[str, list[str]]:
    """返回 (状态, 裁剪后的行)。状态为 keep/trimmed/mixed。"""
    section = ""
    in_members = False
    kept: list[str] = []
    found: set[str] = set()

    for line in lines:
        stripped = line.strip()

        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped[1:-1]
            in_members = False
            kept.append(line)
            continue

        if section == "workspace" and not in_members and stripped.startswith("members"):
            in_members = "[" in stripped
            if stripped.endswith("]"):
                in_members = False
            kept.append(line)
            continue

        if in_members:
            if stripped == "]":
                in_members = False
                kept.append(line)
                continue
            name = stripped.strip('",').strip()
            if name in MEMBER_ENTRIES:
                found.add(f"member:{name}")
                continue
            kept.append(line)
            continue

        if section == "workspace.dependencies" or section.startswith("patch"):
            key = stripped.split("=", 1)[0].strip()
            if key in DEP_KEYS:
                found.add(f"{'patch' if section.startswith('patch') else 'dep'}:{key}")
                continue

        kept.append(line)

    if not found:
        return TRIMMED, kept
    if found == EXPECTED_TOKENS:
        return KEEP, kept
    return "mixed", kept


def read_lines(manifest: Path) -> list[str]:
    return manifest.read_text(encoding="utf-8").splitlines(keepends=True)


def resolve_manifest(args: argparse.Namespace) -> Path:
    if args.manifest:
        manifest = Path(args.manifest)
    elif DEFAULT_MANIFEST is not None:
        manifest = DEFAULT_MANIFEST
    else:
        sys.exit(
            "未能定位 codex-rs/Cargo.toml，请用 --manifest 指定（或设置 CODEX_RS_CARGO_TOML）。"
        )
    if not manifest.is_file():
        sys.exit(f"找不到 manifest: {manifest}")
    return manifest


def need_backup(manifest: Path) -> Path:
    path = backup_path(manifest)
    if not path.is_file():
        sys.exit(f"没有备份记录（{path}），无法还原。")
    return path


def cmd_status(manifest: Path) -> int:
    state, _ = classify(read_lines(manifest))
    path = backup_path(manifest)
    has_backup = path.is_file()
    label = {KEEP: "未裁剪（上游原样）", TRIMMED: "已裁剪", "mixed": "混合（可能被手工改过）"}[state]
    print(f"manifest : {manifest}")
    print(f"状态     : {label}")
    print(f"备份     : {'存在 ' + str(path) if has_backup else '无'}")
    return 0 if state in (KEEP, TRIMMED) else 1


def cmd_diff(manifest: Path) -> int:
    lines = read_lines(manifest)
    state, trimmed = classify(lines)
    if state != KEEP:
        print("（当前 manifest 已不含可裁剪项，无差异）")
        return 0
    sys.stdout.writelines(
        difflib.unified_diff(lines, trimmed, fromfile=str(manifest), tofile=str(manifest) + " (trimmed)")
    )
    return 0


def cmd_apply(manifest: Path, verify: bool) -> int:
    lines = read_lines(manifest)
    state, trimmed = classify(lines)
    if state != KEEP:
        print(f"已经处于裁剪状态（{state}），无需重复执行。")
        return 0

    backup = backup_path(manifest)
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(manifest, backup)
    manifest.write_text("".join(trimmed), encoding="utf-8")
    print(f"已裁剪 {len(lines) - len(trimmed)} 行，备份: {backup}")

    if verify:
        result = subprocess.run(
            ["cargo", "metadata", "--no-deps", "--format-version", "1"],
            cwd=manifest.parent,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            print("cargo metadata --no-deps 校验失败，正在还原：", file=sys.stderr)
            print(result.stderr, file=sys.stderr)
            shutil.copy2(backup, manifest)
            return 1
        print("cargo metadata --no-deps 校验通过。")
    return 0


def cmd_revert(manifest: Path) -> int:
    path = need_backup(manifest)
    original = path.read_text(encoding="utf-8")
    if manifest.read_text(encoding="utf-8") == original:
        print("manifest 与备份一致，无需还原。")
    else:
        manifest.write_text(original, encoding="utf-8")
        print(f"已还原: {manifest}")
    path.unlink()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["apply", "revert", "status", "diff"])
    parser.add_argument("--manifest", help="codex-rs/Cargo.toml 路径（缺省时自动向上查找）")
    parser.add_argument("--verify", action="store_true", help="apply 后运行 cargo metadata --no-deps 校验并自动回滚")
    args = parser.parse_args()

    manifest = resolve_manifest(args)
    if args.command == "status":
        return cmd_status(manifest)
    if args.command == "diff":
        return cmd_diff(manifest)
    if args.command == "apply":
        return cmd_apply(manifest, args.verify)
    return cmd_revert(manifest)


if __name__ == "__main__":
    sys.exit(main())
