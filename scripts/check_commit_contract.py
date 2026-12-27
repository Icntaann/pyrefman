#!/usr/bin/env python3
"""Refuse a commit whose contract document is not staged with its code.

A public signature change in ``src/pyrefman/api.py`` must stage its ``docs/specs/``
update in the same commit. A CLI option or subcommand change in
``frontends/pyrefman-cli/src/pyrefman_cli/cli.py`` must stage the CLI README.

The pre-commit hook runs this script from the repository root. It exits 0 when both
contracts hold or the guarded files are not staged, and 1 with the missing update named.
"""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

API_PATH = "src/pyrefman/api.py"
CLI_PATH = "frontends/pyrefman-cli/src/pyrefman_cli/cli.py"
CLI_README = "frontends/pyrefman-cli/README.md"
SPECS_DIRECTORY = "docs/specs/"


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run one git command in ``root`` and capture its output."""
    return subprocess.run(
        ["git", *args],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )


def _root() -> Path:
    """Find the repository root from the current working directory."""
    result = _git(Path.cwd(), "rev-parse", "--show-toplevel")
    if result.returncode != 0:
        return Path.cwd()
    return Path(result.stdout.strip())


def _staged_paths(root: Path) -> set[str]:
    """Return every added, copied, modified or renamed path in the index."""
    result = _git(root, "diff", "--cached", "--name-only", "--diff-filter=ACMR")
    if result.returncode != 0:
        return set()
    return {line for line in result.stdout.splitlines() if line}


def _head_source(root: Path, path: str) -> str | None:
    """Read ``path`` from HEAD, or ``None`` when the path is not committed yet."""
    result = _git(root, "show", f"HEAD:{path}")
    return result.stdout if result.returncode == 0 else None


def _staged_source(root: Path, path: str) -> str | None:
    """Read the version of ``path`` in the index, or ``None`` when it is absent."""
    result = _git(root, "show", f":{path}")
    return result.stdout if result.returncode == 0 else None


def _describe_function(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    """Return a stable description of a function's arguments, return and decorators."""
    arguments = ast.dump(node.args, include_attributes=False)
    returns = ast.dump(node.returns, include_attributes=False) if node.returns else ""
    decorators = ",".join(ast.dump(item, include_attributes=False) for item in node.decorator_list)
    return f"{decorators}|{arguments}|{returns}"


def public_api_signatures(source: str | None) -> dict[str, str]:
    """Map public function and method names in ``api.py`` to their signatures."""
    if source is None:
        return {}
    tree = ast.parse(source)
    signatures: dict[str, str] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith(
            "_"
        ):
            signatures[node.name] = _describe_function(node)
        elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and (
                    not child.name.startswith("_")
                ):
                    signatures[f"{node.name}.{child.name}"] = _describe_function(child)
    return signatures


def cli_surface(source: str | None) -> tuple[set[str], set[str]]:
    """Return the CLI's long options and subcommand names."""
    if source is None:
        return set(), set()
    tree = ast.parse(source)
    options: set[str] = set()
    commands: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        if node.func.attr == "add_argument":
            for argument in node.args:
                if (
                    isinstance(argument, ast.Constant)
                    and isinstance(argument.value, str)
                    and argument.value.startswith("-")
                ):
                    options.add(argument.value)
        elif node.func.attr == "add_parser":
            for argument in node.args:
                if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
                    commands.add(argument.value)
    return options, commands


def _changed(before: dict[str, str], after: dict[str, str]) -> list[str]:
    """Names whose signature differs between two API snapshots."""
    return sorted(
        name for name in before.keys() | after.keys() if before.get(name) != after.get(name)
    )


def _surface_changes(before: set[str], after: set[str]) -> list[str]:
    """Describe added and removed CLI names."""
    changes = [f"added {name}" for name in sorted(after - before)]
    changes.extend(f"removed {name}" for name in sorted(before - after))
    return changes


def main() -> int:
    """Check the staged commit against both contract rules.

    Returns
    -------
    int
        ``0`` when nothing needs a contract update, otherwise ``1``.
    """
    root = _root()
    staged = _staged_paths(root)
    failures: list[str] = []

    if API_PATH in staged:
        changed = _changed(
            public_api_signatures(_head_source(root, API_PATH)),
            public_api_signatures(_staged_source(root, API_PATH)),
        )
        if changed and not any(path.startswith(SPECS_DIRECTORY) for path in staged):
            failures.append(
                "Public signature changed in src/pyrefman/api.py without a staged "
                "docs/specs/ update:\n  "
                + "\n  ".join(changed)
                + "\nStage the matching docs/specs/ file in the same commit."
            )

    if CLI_PATH in staged:
        before_options, before_commands = cli_surface(_head_source(root, CLI_PATH))
        after_options, after_commands = cli_surface(_staged_source(root, CLI_PATH))
        changed_cli = _surface_changes(before_options, after_options) + _surface_changes(
            before_commands, after_commands
        )
        if changed_cli and CLI_README not in staged:
            failures.append(
                "CLI surface changed in frontends/pyrefman-cli/src/pyrefman_cli/cli.py "
                "without a staged frontends/pyrefman-cli/README.md update:\n  "
                + "\n  ".join(changed_cli)
                + "\nStage the README in the same commit."
            )

    for failure in failures:
        print(failure, file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
