# leglaude

Run Claude Code in a Docker Sandbox with host config injected.

Wraps the `claude` CLI so each workspace gets an isolated sandbox with your
`~/.claude/` configuration (CLAUDE.md, settings.json, skills/) piped in
automatically.

## Requirements

Python 3 (stdlib only), Docker with sandbox support, `claude` CLI in PATH.

## Usage

```bash
leglaude -w ~/src/myproject -p "fix this bug"   # explicit workspace
leglaude -p "explain this code"                 # uses cwd as workspace
leglaude -w ~/src/myproject --dry-run           # preview without creating sandbox
```

## Flags

| Flag | Description |
|------|-------------|
| `--workspace`, `-w` | Workspace directory (default: cwd) |
| `--dry-run` | Print the command that would run, then exit |

All other flags are passed through to `claude` unchanged.

## Development

```bash
make test    # lint + unit tests in Docker
make lint    # ruff only
```

## Smoke test

Requires Docker daemon and `~/.claude/` config to exist:

```bash
./smoke_test.sh
```
