#!/bin/sh
# Run the checks CI runs. With no argument: everything. --no-docs is the code job;
# --docs-only builds the documentation and proves it leaves the tracked tree clean.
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
    "") mode=all ;;
    --no-docs) mode=code ;;
    --docs-only) mode=docs ;;
    *)
        echo "usage: $0 [--no-docs|--docs-only]" >&2
        exit 2
        ;;
esac

if [ "$mode" != "docs" ]; then
    echo "check: ruff format" >&2
    uv run ruff format --check .
    echo "check: ruff" >&2
    uv run ruff check .
    echo "check: mypy" >&2
    uv run mypy
    echo "check: core tests" >&2
    uv run pytest -q
    echo "check: plugin tests, all suites in one process" >&2
    uv run pytest -q plugins/*/tests
    echo "check: cli tests" >&2
    uv run pytest -q frontends/pyrefman-cli/tests
fi

if [ "$mode" != "code" ]; then
    echo "check: docs" >&2
    uv run sphinx-build -W -b html docs .tmp/docs-build
    if [ -n "$(git status --porcelain -- docs/generated)" ]; then
        echo "check: the docs build changed generated files; commit them:" >&2
        git status --short -- docs/generated >&2
        exit 1
    fi
fi
