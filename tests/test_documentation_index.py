"""Every public object the API reference promises is actually indexed.

``docs/api.rst`` is hand-maintained: autosummary generates a page only for the rows it is
given. A new public object therefore shipped with a docstring and no page, and nothing
failed until a review noticed. This walks the modules whose surface the reference promises
and fails for one that has no row.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
API = ROOT / "docs" / "api.rst"

#: Modules whose public objects the API reference indexes in full. ``core.keys``,
#: ``core.model`` and ``core.matching`` stay out on purpose: the façade re-exports what a
#: caller needs from them, and a page for every helper would promise an internal detail.
INDEXED = (
    "core.encoding",
    "core.http",
    "core.resolution",
    "core.selection",
    "ports",
    "plugins.registry",
    "adapters.directory",
    "adapters.layout",
    "adapters.sqlite",
)

#: An autosummary row: three spaces, a dotted target, nothing else.
ROW = re.compile(r"^ {3}(pyrefman\.[\w.]+)$", re.MULTILINE)


def public_objects(module: str) -> list[str]:
    path = ROOT / "src" / "pyrefman" / Path(*module.split("."))
    tree = ast.parse(path.with_suffix(".py").read_text(encoding="utf-8"))
    return [
        node.name
        for node in tree.body
        if isinstance(node, (ast.ClassDef, ast.FunctionDef)) and not node.name.startswith("_")
    ]


def indexed_names() -> set[str]:
    return {target.rsplit(".", 1)[-1] for target in ROW.findall(API.read_text(encoding="utf-8"))}


def test_the_indexed_module_list_is_not_empty() -> None:
    assert INDEXED, "the test below would pass vacuously"


@pytest.mark.parametrize("module", INDEXED)
def test_every_public_object_has_a_row_in_the_api_reference(module: str) -> None:
    indexed = indexed_names()

    missing = sorted(name for name in public_objects(module) if name not in indexed)

    assert missing == [], f"{module} is indexed without: {', '.join(missing)}"
