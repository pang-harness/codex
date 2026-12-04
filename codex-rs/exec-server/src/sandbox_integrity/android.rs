//! Integrity backend for Android/Termux.
//!
//! Codex has no supported OS sandbox backend on Android, so there are no
//! sandbox dependencies to inspect. The shared runner is also paused, but a
//! concrete backend keeps the module compiling on this target.

use super::dependencies::Dependency;
use super::dependencies::IntegrityCommand;
use codex_protocol::permissions::FileSystemSandboxPolicy;
use codex_sandboxing::SandboxType;
use codex_utils_absolute_path::AbsolutePathBuf;
use std::io;

pub(super) const SANDBOX_TYPE: SandboxType = SandboxType::None;
pub(super) const NAME: &str = "none";

pub(super) fn critical_dependencies(
    _request: &IntegrityCommand,
    _policy: &FileSystemSandboxPolicy,
    _cwd: &AbsolutePathBuf,
) -> io::Result<Vec<Dependency>> {
    Ok(Vec::new())
}

pub(super) fn prepare_policy(
    _request: &IntegrityCommand,
    policy: FileSystemSandboxPolicy,
    _cwd: &AbsolutePathBuf,
) -> io::Result<FileSystemSandboxPolicy> {
    Ok(policy)
}
