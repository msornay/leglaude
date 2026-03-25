#!/bin/sh
# Smoke test: create a real Docker Sandbox, inject config, verify files.
# No ANTHROPIC_API_KEY needed — does not invoke Claude.
set -eu

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
WORKSPACE="$(mktemp -d)"
SANDBOX_NAME="leglaude-$(basename "$WORKSPACE" | tr -c 'a-zA-Z0-9_-' '-')"

cleanup() {
    docker sandbox rm "$SANDBOX_NAME" 2>/dev/null || true
    rm -rf "$WORKSPACE"
}
trap cleanup EXIT

echo "=== Smoke test: leglaude ==="

# --- Test 1: --dry-run output ---
echo "--- dry-run ---"
OUTPUT=$(python3 "$SCRIPT_DIR/leglaude.py" -w "$WORKSPACE" --dry-run 2>&1)
echo "$OUTPUT" | grep -q "docker sandbox run"
echo "$OUTPUT" | grep -q "dangerously-skip-permissions"
echo "$OUTPUT" | grep -q "Would inject:"
echo "PASS: dry-run output correct"

# --- Test 2: create sandbox and inject config ---
echo "--- config injection ---"
python3 -c "
import sys
sys.path.insert(0, '$SCRIPT_DIR')
import leglaude
from pathlib import Path

name = '$SANDBOX_NAME'
workspace = '$WORKSPACE'
leglaude.ensure_sandbox(name, workspace)
sources = leglaude.find_config_sources(Path.home() / '.claude')
assert sources, 'No config sources found in ~/.claude'
leglaude.inject_config(name, sources)
print('Injected:', ', '.join(sources.keys()))
"

# --- Test 3: reuse existing sandbox ---
echo "--- reuse existing sandbox ---"
python3 -c "
import sys
sys.path.insert(0, '$SCRIPT_DIR')
import leglaude
leglaude.ensure_sandbox('$SANDBOX_NAME', '$WORKSPACE')
print('Reuse succeeded')
"
echo "PASS: reuse existing sandbox"

# --- Test 4: verify files inside the sandbox ---
echo "--- verify inside sandbox ---"

# CLAUDE.md exists and has content
CONTENT=$(docker sandbox exec "$SANDBOX_NAME" sh -c 'cat ~/.claude/CLAUDE.md')
if echo "$CONTENT" | grep -q "DO NOT"; then
    echo "PASS: CLAUDE.md injected with expected content"
else
    echo "FAIL: CLAUDE.md missing or empty"
    echo "Got: $CONTENT"
    exit 1
fi

# skills/ directory exists and is non-empty
SKILLS=$(docker sandbox exec "$SANDBOX_NAME" sh -c 'ls ~/.claude/skills/')
if [ -n "$SKILLS" ]; then
    echo "PASS: skills/ directory has content: $SKILLS"
else
    echo "FAIL: skills/ directory is empty or missing"
    exit 1
fi

# settings.json exists
docker sandbox exec "$SANDBOX_NAME" sh -c 'test -f ~/.claude/settings.json'
echo "PASS: settings.json exists"

echo "All smoke tests passed"
