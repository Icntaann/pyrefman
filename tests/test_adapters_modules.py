"""Each adapter responsibility has its own module, and the package still exports it.

A caller that imports from ``pyrefman.adapters`` keeps working; a caller, or the docs
build, that names the module keeps finding the same object there.
"""

from __future__ import annotations

import pyrefman.adapters
import pyrefman.adapters.directory
import pyrefman.adapters.layout
import pyrefman.ports

PUBLIC_NAMES = (
    "RECORD_NAME",
    "INDEX_NAME",
    "JOURNAL_NAME",
    "RESERVED_NAMES",
    "DefaultLayout",
    "DirectoryRepository",
    "Layout",
    "AttachmentLayout",
    "free_path",
)


def test_layout_lives_in_its_own_module() -> None:
    assert pyrefman.adapters.layout.DefaultLayout is pyrefman.adapters.DefaultLayout


def test_directory_repository_lives_in_its_own_module() -> None:
    assert pyrefman.adapters.directory.DirectoryRepository is pyrefman.adapters.DirectoryRepository
    assert pyrefman.adapters.directory.free_path is pyrefman.adapters.free_path


def test_package_still_exports_the_public_names() -> None:
    missing = [name for name in PUBLIC_NAMES if not hasattr(pyrefman.adapters, name)]
    assert missing == []


def test_record_name_is_the_name_the_layout_writes() -> None:
    assert pyrefman.adapters.layout.RECORD_NAME == "refman.csl.yaml"
    assert pyrefman.adapters.RECORD_NAME == pyrefman.adapters.layout.RECORD_NAME


def test_the_ports_the_module_used_to_import_are_still_exported() -> None:
    assert pyrefman.adapters.Layout is pyrefman.ports.Layout
    assert pyrefman.adapters.AttachmentLayout is pyrefman.ports.AttachmentLayout
