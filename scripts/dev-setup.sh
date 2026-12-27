#!/bin/sh
# Set up one checkout or worktree: documentation dependencies, the editable core, then
# every plugin and frontend. Run once per worktree; safe to run again.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
WORKSPACE=$ROOT
while [ "$WORKSPACE" != "/" ]; do
    if [ -f "$WORKSPACE/env.sh" ] && [ -f "$WORKSPACE/AGENTS.md" ]; then
        cd "$WORKSPACE"
        . ./env.sh
        break
    fi
    WORKSPACE=$(dirname "$WORKSPACE")
done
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
# One uv call: a plugin may depend on another plugin in this tree (pyrefman-crossref on
# pyrefman-doi), and installing them one at a time asks PyPI for the unpublished one.
set --
for plugin in plugins/*/; do
    set -- "$@" -e "$plugin"
done
uv pip install "$@"
echo "dev-setup: editable cli frontend" >&2
uv pip install -e frontends/pyrefman-cli
