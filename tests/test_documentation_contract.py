"""The specification and the façade must not drift apart.

Three times a public method existed in code before anyone wrote it into the spec; a review
found it each time. This turns that into a failing test: public methods, ports, façade
keywords and the fields of what ``check()`` returns must each be named in the spec.
"""

from __future__ import annotations

import dataclasses
import inspect
import re
from pathlib import Path

from pyrefman import ReferenceManager, ports
from pyrefman.core.conformance import ConformanceReport, SearchStatus

SPEC = Path(__file__).resolve().parent.parent / "docs" / "specs" / "pyrefman-v1.rst"
ROOT = Path(__file__).resolve().parent.parent


def public_methods() -> list[str]:
    return [
        name
        for name, _ in inspect.getmembers(ReferenceManager, predicate=inspect.isfunction)
        if not name.startswith("_")
    ]


def public_ports() -> list[str]:
    """Every protocol ``pyrefman.ports`` defines for plugins and adapters."""
    return [
        name
        for name, obj in inspect.getmembers(ports, inspect.isclass)
        if not name.startswith("_")
        and obj.__module__ == ports.__name__
        and getattr(obj, "_is_protocol", False)
    ]


def facade_keywords() -> list[str]:
    """Every keyword-only argument of the façade constructor."""
    parameters = inspect.signature(ReferenceManager.__init__).parameters
    return [
        name
        for name, parameter in parameters.items()
        if name != "self" and parameter.kind is inspect.Parameter.KEYWORD_ONLY
    ]


def report_fields() -> list[str]:
    """Every field of the conformance report and its search status."""
    return [
        *(field.name for field in dataclasses.fields(ConformanceReport)),
        *(field.name for field in dataclasses.fields(SearchStatus)),
    ]


def mentioned(spec: str, name: str) -> bool:
    """Whether the spec names ``name`` as a whole word."""
    return re.search(rf"\b{re.escape(name)}\b", spec) is not None


def test_every_public_method_is_mentioned_in_the_spec() -> None:
    spec = SPEC.read_text(encoding="utf-8")

    missing = [name for name in public_methods() if name not in spec]

    assert missing == [], f"the spec does not mention: {', '.join(missing)}"


def test_every_public_port_is_mentioned_in_the_spec() -> None:
    spec = SPEC.read_text(encoding="utf-8")

    missing = [name for name in public_ports() if not mentioned(spec, name)]

    assert missing == [], f"the spec does not mention the port: {', '.join(missing)}"


def test_every_facade_keyword_is_mentioned_in_the_spec() -> None:
    spec = SPEC.read_text(encoding="utf-8")

    missing = [name for name in facade_keywords() if not mentioned(spec, name)]

    assert missing == [], f"the spec does not mention the keyword: {', '.join(missing)}"


def test_every_report_field_is_mentioned_in_the_spec() -> None:
    spec = SPEC.read_text(encoding="utf-8")

    missing = [name for name in report_fields() if not mentioned(spec, name)]

    assert missing == [], f"the spec does not mention the field: {', '.join(missing)}"


def test_the_imported_package_is_the_working_tree() -> None:
    import pyrefman

    assert pyrefman.__file__ is not None
    package = Path(pyrefman.__file__).resolve()
    assert package.is_relative_to(ROOT / "src" / "pyrefman"), (
        "tests must run against the source tree, not a released wheel"
    )
