"""The resolver plugins reach the network only through the core helper.

Seven packages used to build the same ``urllib`` request by hand. They now delegate to
``pyrefman.core.http``, and this test keeps a plugin from growing a transport of its own:
importing ``urllib.request`` or ``urllib.error`` fails here, while ``urllib.parse`` (URL
spelling, not transport) stays allowed.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

#: The seven plugins that resolve an identifier over the network, by package suffix.
RESOLVERS = ("crossref", "dblp", "doi", "googlebooks", "openlibrary", "pubmed", "wikipedia")

#: The transport modules the core helper owns.
TRANSPORT = frozenset({"urllib.request", "urllib.error"})


def source(slug: str) -> Path:
    """The single ``__init__.py`` a resolver plugin ships."""
    return ROOT / "plugins" / f"pyrefman-{slug}" / "src" / f"pyrefman_{slug}" / "__init__.py"


def imported_modules(path: Path) -> set[str]:
    """Every module name the file imports, including a ``from urllib import request``.

    Parameters
    ----------
    path : Path
        The Python file to parse.

    Returns
    -------
    set of str
        The module of every ``import`` and ``from … import``, with a ``from`` name appended
        so ``from urllib import request`` is reported as ``urllib.request``.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            names.add(node.module)
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return names


def test_the_seven_resolvers_are_the_files_walked() -> None:
    missing = [str(source(slug)) for slug in RESOLVERS if not source(slug).is_file()]
    assert not missing, f"the walk found no source for {missing}"


@pytest.mark.parametrize("slug", RESOLVERS)
def test_a_resolver_imports_no_http_transport(slug: str) -> None:
    found = sorted(imported_modules(source(slug)) & TRANSPORT)
    assert not found, f"pyrefman-{slug} imports {', '.join(found)}; use pyrefman.core.http"
