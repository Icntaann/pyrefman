"""Facade tests drive ReferenceManager, not its repository.

CODING_STANDARDS, "Go through the facade": reaching into ``manager.repository`` couples a
test to an implementation that may change. The storage-contract test and the use-case
collaborator tests are the documented exceptions; they are listed here so a new offender
fails before review.
"""

from __future__ import annotations

import ast
import inspect
from pathlib import Path

from pyrefman import ReferenceManager

TESTS = Path(__file__).resolve().parent

#: Test modules whose subject is the storage contract or a use-case collaborator.
ALLOWED_MODULES = frozenset({"test_sqlite_search.py"})
ALLOWED_PREFIXES = ("test_use_cases_",)


def allowed(path: Path) -> bool:
    """Whether this test module may read ``repository`` directly.

    Parameters
    ----------
    path : pathlib.Path
        One test module.

    Returns
    -------
    bool
        True for a storage-contract or use-case collaborator module.
    """
    return path.name in ALLOWED_MODULES or path.name.startswith(ALLOWED_PREFIXES)


def repository_accesses(path: Path) -> list[int]:
    """Line numbers where a module reads a ``.repository`` attribute.

    Parameters
    ----------
    path : pathlib.Path
        One test module.

    Returns
    -------
    list of int
        Every attribute access named ``repository``, in source order.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return sorted(
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute) and node.attr == "repository"
    )


def test_facade_tests_do_not_reach_into_the_repository() -> None:
    offenders = [
        f"{path.name}:{line}"
        for path in sorted(TESTS.glob("test_*.py"))
        if not allowed(path)
        for line in repository_accesses(path)
    ]

    assert offenders == [], (
        "reach the repository through the ReferenceManager facade: " + ", ".join(offenders)
    )


def test_no_sync_repair_or_update_repair_convenience_exists() -> None:
    assert not hasattr(ReferenceManager, "sync")
    assert not hasattr(ReferenceManager, "repair")
    assert "repair" not in inspect.signature(ReferenceManager.update).parameters
