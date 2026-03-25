#!/usr/bin/env python3
"""Run Claude Code in a Docker Sandbox with host config injected."""

import os
import re
import subprocess
import sys
import tarfile
from io import BytesIO
from pathlib import Path

CLAUDE_HOME = Path.home() / ".claude"
CONFIG_FILES = ["CLAUDE.md", "settings.json"]
CONFIG_DIRS = ["skills"]


def parse_args(argv):
    """Extract leglaude flags, return (opts, claude_args)."""
    opts = {"workspace": None, "dry_run": False}
    claude_args = []
    i = 0
    while i < len(argv):
        if argv[i] in ("--workspace", "-w") and i + 1 < len(argv):
            opts["workspace"] = argv[i + 1]
            i += 2
        elif argv[i] == "--dry-run":
            opts["dry_run"] = True
            i += 1
        else:
            claude_args.append(argv[i])
            i += 1
    return opts, claude_args


def resolve_workspace(path):
    """Return absolute workspace path, defaulting to cwd."""
    if path is None:
        return os.path.realpath(os.getcwd())
    resolved = os.path.realpath(path)
    if not os.path.isdir(resolved):
        print(f"Workspace not found: {path}", file=sys.stderr)
        sys.exit(2)
    return resolved


def find_config_sources(claude_home):
    """Return dict of config name -> absolute path for existing items."""
    sources = {}
    for name in CONFIG_FILES:
        p = claude_home / name
        if p.is_file():
            sources[name] = str(p)
    for name in CONFIG_DIRS:
        p = claude_home / name
        if p.is_dir():
            sources[name] = str(p)
    return sources


def sandbox_name(workspace):
    """Deterministic sandbox name from workspace path."""
    basename = Path(workspace.rstrip("/")).name
    sanitized = re.sub(r"[^a-zA-Z0-9_-]", "-", basename)
    return f"leglaude-{sanitized}"


def ensure_sandbox(name, workspace):
    """Create a Docker Sandbox, or reuse if it already exists."""
    result = subprocess.run(
        ["docker", "sandbox", "create", "--name", name,
         "claude", workspace],
        capture_output=True, text=True,
    )
    if result.returncode == 0:
        return
    if "already exists" in result.stderr:
        print(f"Reusing existing sandbox: {name}", file=sys.stderr)
        return
    print(
        f"Failed to create sandbox: {result.stderr.strip()}",
        file=sys.stderr,
    )
    sys.exit(1)


def inject_config(name, sources):
    """Inject config files/dirs into sandbox's ~/.claude/."""
    for config_name, host_path in sources.items():
        if os.path.isfile(host_path):
            _inject_file(name, config_name, host_path)
        elif os.path.isdir(host_path):
            _inject_dir(name, config_name, host_path)


def _inject_file(name, config_name, host_path):
    """Pipe a single file into the sandbox."""
    with open(host_path, "rb") as f:
        content = f.read()
    result = subprocess.run(
        ["docker", "sandbox", "exec", "-i", name,
         "sh", "-c",
         f"mkdir -p ~/.claude && cat > ~/.claude/{config_name}"],
        input=content,
        capture_output=True,
    )
    if result.returncode != 0:
        print(
            f"Failed to inject {config_name}: "
            f"{result.stderr.decode().strip()}",
            file=sys.stderr,
        )
        sys.exit(1)


def _inject_dir(name, config_name, host_path):
    """Tar a directory and pipe it into the sandbox."""
    buf = BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        tar.add(host_path, arcname=config_name)
    buf.seek(0)
    result = subprocess.run(
        ["docker", "sandbox", "exec", "-i", name,
         "sh", "-c",
         "mkdir -p ~/.claude && tar -xf - -C ~/.claude/"],
        input=buf.read(),
        capture_output=True,
    )
    if result.returncode != 0:
        print(
            f"Failed to inject {config_name}/: "
            f"{result.stderr.decode().strip()}",
            file=sys.stderr,
        )
        sys.exit(1)


def build_run_command(name, claude_args):
    """Build the docker sandbox run command."""
    return (
        ["docker", "sandbox", "run", name,
         "--", "--dangerously-skip-permissions"]
        + claude_args
    )


def main():
    opts, claude_args = parse_args(sys.argv[1:])
    workspace = resolve_workspace(opts["workspace"])
    sources = find_config_sources(CLAUDE_HOME)
    name = sandbox_name(workspace)

    if opts["dry_run"]:
        cmd = build_run_command(name, claude_args)
        print(" ".join(cmd))
        if sources:
            print(f"Would inject: {', '.join(sources.keys())}")
        return

    ensure_sandbox(name, workspace)
    if sources:
        inject_config(name, sources)

    cmd = build_run_command(name, claude_args)
    try:
        os.execvp("docker", cmd)
    except FileNotFoundError:
        print("docker: command not found", file=sys.stderr)
        sys.exit(127)


if __name__ == "__main__":
    main()
