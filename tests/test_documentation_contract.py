"""The specification and the façade must not drift apart.

Three times a public method existed in code before anyone wrote it into the spec; a review
found it each time. This turns that into a failing test.
"""

from __future__ import annotations

import inspect
from pathlib import Path

from pyrefman import ReferenceManager

SPEC = Path(__file__).resolve().parent.parent / "docs" / "specs" / "pyrefman-v1.rst"
ROOT = Path(__file__).resolve().parent.parent


def public_methods() -> list[str]:
    return [
        name
        for name, _ in inspect.getmembers(ReferenceManager, predicate=inspect.isfunction)
        if not name.startswith("_")
    ]


def test_every_public_method_is_mentioned_in_the_spec() -> None:
    spec = SPEC.read_text(encoding="utf-8")

    missing = [name for name in public_methods() if name not in spec]

    assert missing == [], f"the spec does not mention: {', '.join(missing)}"


def test_the_imported_package_is_the_working_tree() -> None:
    import pyrefman

    assert pyrefman.__file__ is not None
    package = Path(pyrefman.__file__).resolve()
    assert package.is_relative_to(ROOT / "src" / "pyrefman"), (
        "tests must run against the source tree, not a released wheel"
    )
