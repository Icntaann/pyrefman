"""Every new public dataclass a caller constructs is keyword-only.

CODING_STANDARDS, "Public surface": a positional field added later silently rebinds every
earlier argument. A handful of public dataclasses predate the rule and keep their API;
that set may only shrink, and the next new one is caught here instead of in review. The
rule covers the core package and every frontend distribution under ``frontends/*/src``.
"""

from __future__ import annotations

import dataclasses
import importlib
import inspect
import pkgutil
from pathlib import Path
from types import ModuleType

import pyrefman

ROOT = Path(__file__).resolve().parent.parent

#: Public dataclasses that predate the keyword-only rule and keep their positional API.
#: Fix one and remove it here; never add a new class to this set.
LEGACY_POSITIONAL = frozenset(
    {
        "pyrefman.core.conformance.ConformanceReport",
        "pyrefman.core.conformance.Misplaced",
        "pyrefman.core.http.Fetched",
        "pyrefman.core.merge.FieldDecision",
        "pyrefman.core.merge.MergeReport",
        "pyrefman.core.model.Attachment",
        "pyrefman.core.model.Reference",
        "pyrefman.core.organize.Move",
        "pyrefman.core.organize.OrganizeReport",
        "pyrefman.core.reconcile.Finding",
        "pyrefman.core.reconcile.ReconcileReport",
        "pyrefman.plugins.registry.Registry",
    }
)


def frontend_packages() -> list[ModuleType]:
    """Every frontend package under ``frontends/*/src``, imported.

    Returns
    -------
    list of types.ModuleType
        One imported package per directory with an ``__init__.py`` under a frontend's
        ``src`` tree.
    """
    packages: list[ModuleType] = []
    for source in sorted((ROOT / "frontends").glob("*/src")):
        for directory in sorted(source.iterdir()):
            if directory.is_dir() and (directory / "__init__.py").is_file():
                packages.append(importlib.import_module(directory.name))
    return packages


def public_dataclasses() -> dict[str, type]:
    """Every dataclass the core and frontend packages define, by qualified name.

    Returns
    -------
    dict of str to type
        One entry per public ``@dataclass`` class in ``pyrefman``, its subpackages,
        and every package under ``frontends/*/src``, keyed ``module.Class`` so two
        modules cannot shadow one another.
    """
    roots: list[ModuleType] = [pyrefman, *frontend_packages()]
    modules: list[ModuleType] = []
    for root in roots:
        modules.append(root)
        modules.extend(
            importlib.import_module(info.name)
            for info in pkgutil.walk_packages(root.__path__, prefix=f"{root.__name__}.")
        )
    found: dict[str, type] = {}
    for module in modules:
        for name, obj in inspect.getmembers(module, inspect.isclass):
            if obj.__module__ != module.__name__ or name.startswith("_"):
                continue
            # Only classes decorated here: a subclass inherits __dataclass_fields__.
            if dataclasses.is_dataclass(obj) and "__dataclass_fields__" in obj.__dict__:
                found[f"{obj.__module__}.{name}"] = obj
    return found


def test_frontends_are_part_of_the_public_dataclass_scan() -> None:
    found = public_dataclasses()

    assert "pyrefman_cli.config.CliConfig" in found, "frontend dataclasses are not scanned"


def test_every_new_public_dataclass_is_keyword_only() -> None:
    positional = sorted(
        name
        for name, cls in public_dataclasses().items()
        if not cls.__dataclass_params__.kw_only and name not in LEGACY_POSITIONAL
    )

    assert positional == [], "public dataclasses that must be kw_only: " + ", ".join(positional)


def test_the_legacy_list_has_no_stale_entry() -> None:
    found = public_dataclasses()
    stale = sorted(
        name
        for name in LEGACY_POSITIONAL
        if name not in found or found[name].__dataclass_params__.kw_only
    )

    assert stale == [], "legacy entries that are gone or already keyword-only: " + ", ".join(stale)
