"""The CLI source imports only the public ``pyrefman`` package and the standard library.

Only ``src/pyrefman_cli`` is under test here. The CLI test modules under ``tests/`` may
import core and plugin types to build offline stubs and assert stored state.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pyrefman

#: Only the CLI source is scanned; test modules are outside the import boundary.
SOURCE = Path(__file__).resolve().parent.parent / "src" / "pyrefman_cli"

#: Packages under ``pyrefman`` a frontend may never import: they are behind the façade.
FORBIDDEN = (
    "pyrefman.core",
    "pyrefman.adapters",
    "pyrefman.plugins",
    "pyrefman.ports",
    "pyrefman.use_cases",
)


def violations(source: str, filename: str = "<string>") -> list[str]:
    """Every forbidden import in one module's source.

    Parameters
    ----------
    source : str
        Python source text.
    filename : str, optional
        The name to put in messages.

    Returns
    -------
    list of str
        One sentence per offending import, empty when the module respects the boundary.
    """
    tree = ast.parse(source, filename=filename)
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                name = alias.name
                if name == "pyrefman":
                    continue
                if name.startswith("pyrefman."):
                    found.append(f"{filename}:{node.lineno}: imports {name}")
                    continue
                if name.split(".")[0] in sys.stdlib_module_names:
                    continue
                found.append(f"{filename}:{node.lineno}: imports {name}")
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                continue
            module = node.module or ""
            if module == "__future__":
                continue
            if module == "pyrefman":
                for alias in node.names:
                    if alias.name == "*" or alias.name not in pyrefman.__all__:
                        found.append(
                            f"{filename}:{node.lineno}: imports non-public pyrefman.{alias.name}"
                        )
                continue
            if module.startswith("pyrefman."):
                found.append(f"{filename}:{node.lineno}: imports {module}")
                continue
            if module.split(".")[0] not in sys.stdlib_module_names:
                found.append(f"{filename}:{node.lineno}: imports {module}")
    return found


def test_the_cli_source_tree_is_not_empty() -> None:
    assert sorted(SOURCE.rglob("*.py")), "the test below would pass vacuously"


def test_cli_source_imports_only_public_pyrefman_and_the_standard_library() -> None:
    found = [
        problem
        for path in sorted(SOURCE.rglob("*.py"))
        for problem in violations(path.read_text(encoding="utf-8"), str(path.relative_to(SOURCE)))
    ]

    assert found == [], "; ".join(found)


def test_detection_catches_forbidden_pyrefman_imports() -> None:
    for prefix in FORBIDDEN:
        assert violations(f"from {prefix} import Thing\n"), f"missed from {prefix}"
        assert violations(f"import {prefix}\n"), f"missed import {prefix}"

    assert violations("from pyrefman import ReferenceManager\n") == []
    assert violations("import json\n") == []
    assert violations("from pyrefman import _private\n"), "non-public names must fail"
