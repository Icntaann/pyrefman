"""BibTeX files that were not written by our own exporter."""

from __future__ import annotations

from pathlib import Path

from pyrefman import ReferenceManager


def write_bytes(tmp_path: Path, payload: bytes, name: str = "in.bib") -> Path:
    path = tmp_path / name
    path.write_bytes(payload)
    return path


def test_a_windows_1252_file_imports(tmp_path: Path) -> None:
    """Old tools saved Latin-1; refusing them loses whole libraries."""
    payload = b"@article{mueller2020,\n  title = {M\xfcller und S\xf6hne},\n  year = {2020}\n}\n"
    manager = ReferenceManager(tmp_path / "library")

    manager.import_from(write_bytes(tmp_path, payload))

    assert manager.find("mueller2020"), "the entry is imported"
    assert manager.find("2020"), "and it is readable"


def test_a_utf16_file_with_bom_imports(tmp_path: Path) -> None:
    payload = "@article{k2020,\n  title = {Grüße},\n  year = {2020}\n}\n".encode("utf-16")

    manager = ReferenceManager(tmp_path / "library")
    manager.import_from(write_bytes(tmp_path, payload))

    assert [reference.title for reference in manager.find("k2020")] == ["Grüße"]


def test_a_duplicate_key_is_reported_in_words(tmp_path: Path) -> None:
    payload = "@article{k, title={A}}\n@article{k, title={B}}\n"

    manager = ReferenceManager(tmp_path / "library")
    report = manager.import_from(write_bytes(tmp_path, payload.encode("utf-8")))

    assert len(report.added) == 1
    assert any("Duplicate entry key 'k'" in warning for warning in report.warnings), report.warnings


def test_a_broken_entry_is_reported_with_its_line(tmp_path: Path) -> None:
    payload = "@article{good2020,\n  title = {Fine},\n  year = {2020}\n}\n\n@article{bad2020,\n  title = {Missing closing brace\n}\n"

    manager = ReferenceManager(tmp_path / "library")
    report = manager.import_from(write_bytes(tmp_path, payload.encode("utf-8")))

    assert any("line" in warning for warning in report.warnings), report.warnings
    assert not any("object at 0x" in warning for warning in report.warnings)
