#!/bin/sh
# Set up one checkout or worktree: documentation dependencies, the editable core, then
# every plugin. Run once per worktree; safe to run again.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
WORKSPACE=$(dirname "$ROOT")
if [ -f "$WORKSPACE/env.sh" ] && [ -f "$WORKSPACE/AGENTS.md" ]; then
    cd "$WORKSPACE"
    . ./env.sh
fi
cd "$ROOT"

case "${1:-}" in
    "") groups="--group docs" ;;
    --no-docs) groups="" ;;
    *)
        echo "usage: $0 [--no-docs]" >&2
        exit 2
        ;;
esac

echo "dev-setup: uv sync ${groups}" >&2
uv sync ${groups}
echo "dev-setup: editable core, then every plugin" >&2
uv pip install -e .
for plugin in plugins/*/; do
    uv pip install -e "$plugin"
done
