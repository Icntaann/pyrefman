"""The command line's mutating and maintenance commands."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import NamedTuple

import pytest
import yaml
from cli_support import add_reference, new_library, use_manager
from pyrefman_cli import main

from pyrefman import Reference, ReferenceManager
from pyrefman.adapters.directory import DirectoryRepository
from pyrefman.adapters.layout import DefaultLayout
from pyrefman.adapters.sqlite import SqliteRepository
from pyrefman.core.conformance import SearchStatus


def test_rename_reports_the_renamed_reference_like_show(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "rename", "smith2020", "smith2021"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert "key: smith2021" in captured.out
    assert "title: On Widgets" in captured.out
    [reference] = ReferenceManager(library).find("")
    assert reference.citation_key == "smith2021"
    assert reference.aliases == ["smith2020"]


def test_rename_keeps_the_old_key_resolvable_for_find_and_show(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    renamed = main(["--library", str(library), "rename", "smith2020", "smith2021"])
    capsys.readouterr()

    found = main(["--library", str(library), "find", "smith2020"])
    find_captured = capsys.readouterr()
    shown = main(["--library", str(library), "show", "smith2021"])
    show_captured = capsys.readouterr()

    assert renamed == 0
    assert found == 0
    assert [line.split("  ", 1)[0] for line in find_captured.out.splitlines()] == ["smith2021"]
    assert shown == 0
    assert "key: smith2021" in show_captured.out
    assert "title: On Widgets" in show_captured.out


def test_rename_json_reports_the_reference_document(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "--json", "rename", "smith2020", "smith2021"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    document = json.loads(captured.out)
    assert set(document) == {
        "id",
        "citation_key",
        "type",
        "fields",
        "aliases",
        "collections",
        "attachments",
    }
    assert document["citation_key"] == "smith2021"
    assert document["aliases"] == ["smith2020"]
    assert document["fields"]["title"] == "On Widgets"


def test_rename_missing_key_exits_1_not_found(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "rename", "missing", "smith2021"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert captured.err.startswith("error: ")
    assert "missing" in captured.err


def test_rename_missing_key_under_json_is_a_not_found_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "--json", "rename", "missing", "smith2021"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "not_found"
    assert "missing" in payload["error"]["message"]


@pytest.mark.parametrize(
    ("new_key", "reason"),
    [("doe2021", "already taken"), ("bad/key", "invalid citation key")],
)
def test_rename_refusal_exits_1_failed_with_reason(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    new_key: str,
    reason: str,
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020")
    add_reference(manager, "doe2021", title="On Gears", family="Doe", year=2021)

    code = main(["--library", str(library), "rename", "smith2020", new_key])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert captured.err.startswith("error: ")
    assert reason in captured.err
    keys = sorted(reference.citation_key for reference in ReferenceManager(library).find(""))
    assert keys == ["doe2021", "smith2020"]


def test_rename_refusal_under_json_is_a_failed_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020")
    add_reference(manager, "doe2021", title="On Gears", family="Doe", year=2021)

    code = main(["--library", str(library), "--json", "rename", "smith2020", "doe2021"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "failed"
    assert "already taken" in payload["error"]["message"]


def _merge_library(tmp_path: Path) -> tuple[Path, object, object]:
    """Two records with distinct fields, collections and managed attachments each."""
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    keep = manager.add(
        {
            "title": "On Widgets",
            "author": [{"family": "Smith", "given": "Jane"}],
            "issued": {"date-parts": [[2020]]},
        },
        type="article-journal",
        key="keep2020",
    )
    other = manager.add(
        {
            "title": "Widgets Revised",
            "author": [{"family": "Smith", "given": "Jane"}],
            "issued": {"date-parts": [[2021]]},
            "volume": "12",
        },
        type="article-journal",
        key="other2021",
        origin="bibtex",
        collections=["Reading list"],
    )
    keep_source = tmp_path / "keep.pdf"
    keep_source.write_bytes(b"%PDF keep")
    other_source = tmp_path / "other.pdf"
    other_source.write_bytes(b"%PDF other")
    manager.attach("keep2020", keep_source, origin="manual")
    manager.attach("other2021", other_source, origin="scan")
    assert keep is not None and other is not None
    return library, keep, other


def test_merge_without_yes_exits_2_and_leaves_records_and_files_unchanged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library, _keep, _other = _merge_library(tmp_path)
    records_before = {
        path.relative_to(library): path.read_bytes() for path in library.rglob("refman.csl.yaml")
    }

    code = main(["--library", str(library), "merge", "keep2020", "other2021"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert captured.err.startswith("error: ")
    assert "--yes" in captured.err
    assert {
        path.relative_to(library): path.read_bytes() for path in library.rglob("refman.csl.yaml")
    } == records_before
    manager = ReferenceManager(library)
    references = sorted(manager.find(""), key=lambda reference: reference.citation_key)
    assert [reference.citation_key for reference in references] == ["keep2020", "other2021"]
    assert [len(reference.attachments) for reference in references] == [1, 1]
    for reference in references:
        for attachment in reference.attachments:
            assert (library / attachment.path).is_file()


def test_merge_without_yes_under_json_is_a_usage_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library, _keep, _other = _merge_library(tmp_path)

    code = main(["--library", str(library), "--json", "merge", "keep2020", "other2021"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "usage"
    assert len(ReferenceManager(library).find("")) == 2


def test_merge_with_yes_folds_fields_attachments_and_reports_decisions(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library, keep, other = _merge_library(tmp_path)

    code = main(["--library", str(library), "merge", "keep2020", "other2021", "--yes"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert f"kept_id: {keep.id}" in captured.out
    assert f"folded_id: {other.id}" in captured.out
    assert "title: kept" in captured.out
    assert "origin: manual" in captured.out
    assert "volume: added" in captured.out
    assert "origin: bibtex" in captured.out
    assert "attachments_added: 1" in captured.out
    assert "aliases_added: other2021" in captured.out
    assert "aliases_dropped: none" in captured.out
    [survivor] = ReferenceManager(library).find("")
    assert survivor.id == keep.id
    assert survivor.citation_key == "keep2020"
    assert survivor.aliases == ["other2021"]
    assert survivor.title == "On Widgets"
    assert survivor.fields["issued"] == {"date-parts": [[2020]]}
    assert survivor.fields["volume"] == "12"
    assert survivor.collections == ["Reading list"]
    assert len(survivor.attachments) == 2
    assert {attachment.origin for attachment in survivor.attachments} == {"manual", "scan"}
    assert all((library / attachment.path).is_file() for attachment in survivor.attachments)


def test_merge_json_report_has_public_fields_and_nested_decisions(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library, keep, other = _merge_library(tmp_path)

    code = main(["--library", str(library), "--json", "merge", "keep2020", "other2021", "--yes"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    document = json.loads(captured.out)
    assert set(document) == {
        "kept_id",
        "folded_id",
        "fields",
        "attachments_added",
        "aliases_added",
        "aliases_dropped",
    }
    assert document["kept_id"] == keep.id
    assert document["folded_id"] == other.id
    assert document["attachments_added"] == 1
    assert document["aliases_added"] == ["other2021"]
    assert document["aliases_dropped"] == []
    decisions = {decision["name"]: decision for decision in document["fields"]}
    assert set(decisions) == {"title", "issued", "volume"}
    for decision in decisions.values():
        assert set(decision) == {"name", "outcome", "origin", "value", "rejected"}
    assert decisions["title"] == {
        "name": "title",
        "outcome": "kept",
        "origin": "manual",
        "value": "On Widgets",
        "rejected": "Widgets Revised",
    }
    assert decisions["issued"] == {
        "name": "issued",
        "outcome": "kept",
        "origin": "manual",
        "value": {"date-parts": [[2020]]},
        "rejected": {"date-parts": [[2021]]},
    }
    assert decisions["volume"] == {
        "name": "volume",
        "outcome": "added",
        "origin": "bibtex",
        "value": "12",
        "rejected": None,
    }


@pytest.mark.parametrize(
    "pair",
    [("missing", "keep2020"), ("keep2020", "missing")],
)
def test_merge_missing_key_exits_1_not_found(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    pair: tuple[str, str],
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "keep2020")

    code = main(["--library", str(library), "merge", *pair, "--yes"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert captured.err.startswith("error: ")
    assert "missing" in captured.err
    assert [reference.citation_key for reference in ReferenceManager(library).find("")] == [
        "keep2020"
    ]


def test_merge_missing_key_under_json_is_a_not_found_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "keep2020")

    code = main(["--library", str(library), "--json", "merge", "keep2020", "missing", "--yes"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "not_found"
    assert "missing" in payload["error"]["message"]


def test_merge_a_reference_into_itself_exits_1_failed_with_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "keep2020")

    code = main(["--library", str(library), "merge", "keep2020", "keep2020", "--yes"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert captured.err.startswith("error: ")
    assert "itself" in captured.err
    assert [reference.citation_key for reference in ReferenceManager(library).find("")] == [
        "keep2020"
    ]


def test_merge_a_reference_into_itself_under_json_is_a_failed_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "keep2020")

    code = main(["--library", str(library), "--json", "merge", "keep2020", "keep2020", "--yes"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "failed"
    assert "itself" in payload["error"]["message"]


def test_attach_creates_an_attachment_with_the_given_origin(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    source = tmp_path / "widgets.pdf"
    payload = b"%PDF widgets"
    source.write_bytes(payload)

    code = main(["--library", str(library), "attach", "smith2020", str(source), "--origin", "scan"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    [reference] = ReferenceManager(library).find("")
    [attachment] = reference.attachments
    assert captured.out == (
        f"path: {attachment.path}\n"
        f"sha256: {attachment.sha256}\n"
        f"added: {attachment.added}\n"
        "origin: scan\n"
        "managed: true\n"
    )
    assert attachment.origin == "scan"
    assert attachment.sha256 == hashlib.sha256(payload).hexdigest()
    assert attachment.managed is True
    assert (library / attachment.path).read_bytes() == payload
    assert source.read_bytes() == payload


def test_attach_json_reports_exact_attachment_shape_and_show_keeps_origin(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    source = tmp_path / "widgets.pdf"
    source.write_bytes(b"%PDF widgets")

    code = main(
        [
            "--library",
            str(library),
            "--json",
            "attach",
            "smith2020",
            str(source),
            "--origin",
            "scan",
        ]
    )
    attached = capsys.readouterr()
    shown_code = main(["--library", str(library), "--json", "show", "smith2020"])
    shown = capsys.readouterr()

    assert code == 0
    assert attached.err == ""
    document = json.loads(attached.out)
    assert set(document) == {"path", "sha256", "added", "origin", "managed"}
    [reference] = ReferenceManager(library).find("")
    [attachment] = reference.attachments
    assert document == {
        "path": attachment.path,
        "sha256": attachment.sha256,
        "added": attachment.added,
        "origin": "scan",
        "managed": attachment.managed,
    }
    assert shown_code == 0
    assert json.loads(shown.out)["attachments"] == [document]


def test_attach_defaults_origin_to_manual(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    source = tmp_path / "widgets.pdf"
    source.write_bytes(b"%PDF widgets")

    code = main(["--library", str(library), "attach", "smith2020", str(source)])
    capsys.readouterr()
    shown_code = main(["--library", str(library), "--json", "show", "smith2020"])
    shown = capsys.readouterr()

    assert code == 0
    [reference] = ReferenceManager(library).find("")
    assert reference.attachments[0].origin == "manual"
    assert shown_code == 0
    assert json.loads(shown.out)["attachments"][0]["origin"] == "manual"


def test_attach_missing_key_under_json_is_a_not_found_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    source = tmp_path / "widgets.pdf"
    source.write_bytes(b"%PDF widgets")

    code = main(["--library", str(library), "--json", "attach", "missing", str(source)])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "not_found"
    assert "missing" in payload["error"]["message"]
    assert ReferenceManager(library).find("")[0].attachments == []


def test_attach_os_error_is_failed_with_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    missing = tmp_path / "missing.pdf"

    code = main(["--library", str(library), "attach", "smith2020", str(missing)])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert captured.err.startswith("error: ")
    assert "missing.pdf" in captured.err
    assert ReferenceManager(library).find("")[0].attachments == []


def test_attach_reserved_name_is_failed_with_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    reserved = tmp_path / "refman.csl.yaml"
    reserved.write_text("not a record", encoding="utf-8")

    code = main(["--library", str(library), "attach", "smith2020", str(reserved)])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert captured.err.startswith("error: ")
    assert "refman.csl.yaml" in captured.err
    assert ReferenceManager(library).find("")[0].attachments == []


def _misplace_record(tmp_path: Path) -> tuple[Path, Reference, Path, Path]:
    """A library whose one record sits in a directory the layout does not name."""
    library = new_library(tmp_path)
    reference = add_reference(ReferenceManager(library), "smith2020")
    expected = next(library.rglob("refman.csl.yaml"))
    wrong_dir = library / "wrong-place"
    shutil.move(str(expected.parent), str(wrong_dir))
    return library, reference, expected, wrong_dir / "refman.csl.yaml"


class _TwoMisplacedRecords(NamedTuple):
    """Two records, each moved into a directory the layout does not name."""

    library: Path
    expected_smith: Path
    actual_smith: Path
    expected_doe: Path
    actual_doe: Path


def _misplace_two_records(tmp_path: Path) -> _TwoMisplacedRecords:
    """A library whose two records each sit in a directory the layout does not name."""
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020")
    add_reference(manager, "doe2021", title="Widgets at Scale", family="Doe", year=2021)

    def record_for(key: str) -> Path:
        for path in library.rglob("refman.csl.yaml"):
            document = yaml.safe_load(path.read_text(encoding="utf-8"))
            if document.get("citation-key") == key:
                return path
        raise AssertionError(f"no record for {key}")

    expected_smith = record_for("smith2020")
    expected_doe = record_for("doe2021")
    wrong_smith = library / "wrong-smith"
    wrong_doe = library / "wrong-doe"
    shutil.move(str(expected_smith.parent), str(wrong_smith))
    shutil.move(str(expected_doe.parent), str(wrong_doe))
    return _TwoMisplacedRecords(
        library=library,
        expected_smith=expected_smith,
        actual_smith=wrong_smith / "refman.csl.yaml",
        expected_doe=expected_doe,
        actual_doe=wrong_doe / "refman.csl.yaml",
    )


def test_organize_plans_by_default_and_moves_no_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library, reference, expected, actual = _misplace_record(tmp_path)

    code = main(["--library", str(library), "organize"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert "moved: 1" in captured.out
    assert "moves:" in captured.out
    assert f"{actual} -> {expected}" in captured.out
    assert "renames:" in captured.out
    assert actual.is_file()
    assert not expected.exists()
    [stored] = ReferenceManager(library).find("")
    assert stored.id == reference.id
    assert stored.citation_key == "smith2020"


def test_organize_json_dry_run_has_public_fields_and_nested_moves(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library, reference, expected, actual = _misplace_record(tmp_path)

    code = main(["--library", str(library), "--json", "organize"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    document = json.loads(captured.out)
    assert set(document) == {"moved", "moves", "renames"}
    assert document["moved"] == 1
    assert document["moves"] == [{"old": str(actual), "new": str(expected)}]
    assert document["renames"] == []
    assert actual.is_file()
    assert not expected.exists()
    assert ReferenceManager(library).find("")[0].id == reference.id


def test_organize_apply_moves_the_record_and_a_following_check_is_clean(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library, _reference, expected, actual = _misplace_record(tmp_path)

    applied = main(["--library", str(library), "organize", "--apply"])
    apply_captured = capsys.readouterr()
    checked = main(["--library", str(library), "check"])
    check_captured = capsys.readouterr()

    assert applied == 0
    assert apply_captured.err == ""
    assert "moved: 1" in apply_captured.out
    assert expected.is_file()
    assert not actual.exists()
    assert checked == 0
    assert check_captured.err == ""
    assert "misplaced: 0" in check_captured.out
    assert "unknown: 0" in check_captured.out


def test_organize_apply_json_reports_moved_count_and_plan(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library, reference, expected, actual = _misplace_record(tmp_path)

    code = main(["--library", str(library), "--json", "organize", "--apply"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    document = json.loads(captured.out)
    assert set(document) == {"moved", "moves", "renames"}
    assert document == {
        "moved": 1,
        "moves": [{"old": str(actual), "new": str(expected)}],
        "renames": [],
    }
    assert expected.is_file()
    assert not actual.exists()
    assert ReferenceManager(library).find("")[0].id == reference.id


def test_organize_key_dry_run_prints_only_the_selected_record(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    case = _misplace_two_records(tmp_path)

    code = main(["--library", str(case.library), "organize", "smith2020"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert "moved: 1" in captured.out
    assert f"{case.actual_smith} -> {case.expected_smith}" in captured.out
    assert str(case.actual_doe) not in captured.out
    assert case.actual_smith.is_file()
    assert not case.expected_smith.exists()
    assert case.actual_doe.is_file()
    assert not case.expected_doe.exists()


def test_organize_key_apply_moves_only_the_selected_record(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    case = _misplace_two_records(tmp_path)

    code = main(["--library", str(case.library), "organize", "smith2020", "--apply"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert "moved: 1" in captured.out
    assert case.expected_smith.is_file()
    assert not case.actual_smith.exists()
    assert case.actual_doe.is_file()
    assert not case.expected_doe.exists()


def test_organize_key_apply_is_idempotent(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    case = _misplace_two_records(tmp_path)
    applied = main(["--library", str(case.library), "organize", "smith2020", "--apply"])
    capsys.readouterr()

    again = main(["--library", str(case.library), "organize", "smith2020", "--apply"])

    again_captured = capsys.readouterr()
    assert applied == 0
    assert again == 0
    assert again_captured.err == ""
    assert "moved: 0" in again_captured.out


def test_organize_key_json_dry_run_has_public_fields_for_the_selected_record(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    case = _misplace_two_records(tmp_path)

    code = main(["--library", str(case.library), "--json", "organize", "smith2020"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    document = json.loads(captured.out)
    assert set(document) == {"moved", "moves", "renames"}
    assert document == {
        "moved": 1,
        "moves": [{"old": str(case.actual_smith), "new": str(case.expected_smith)}],
        "renames": [],
    }
    assert case.actual_smith.is_file()
    assert not case.expected_smith.exists()
    assert case.actual_doe.is_file()
    assert not case.expected_doe.exists()


@pytest.mark.parametrize("arguments", [["organize", "missing"], ["organize", "missing", "--apply"]])
def test_organize_missing_key_exits_1_not_found(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], arguments: list[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), *arguments])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert captured.err.startswith("error: ")
    assert "missing" in captured.err


def test_organize_missing_key_under_json_is_a_not_found_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "--json", "organize", "missing"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "not_found"
    assert "missing" in payload["error"]["message"]


@pytest.mark.parametrize("json_mode", [False, True])
def test_organize_on_a_store_without_paths_exits_1_failed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    json_mode: bool,
) -> None:
    library = new_library(tmp_path)
    store = tmp_path / "library.sqlite"

    use_manager(monkeypatch, repository=lambda library_path: SqliteRepository(store))
    options = ["--library", str(library)]
    if json_mode:
        options.append("--json")

    code = main([*options, "organize", "smith2020"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    if json_mode:
        payload = json.loads(captured.err.splitlines()[0])
        assert payload["error"]["code"] == "failed"
        assert "no records to move" in payload["error"]["message"]
    else:
        assert captured.err.startswith("error: ")
        assert "no records to move" in captured.err


def _reconcile_library(
    tmp_path: Path,
) -> tuple[Path, Reference, Path, Reference, Path, Reference, Path, Path]:
    """A library with one missing, changed, adopted and orphaned record."""
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    missing = add_reference(manager, "missing2020", title="Missing Work")
    changed = add_reference(manager, "changed2020", title="Changed Work", family="Doe", year=2021)
    donor_library = tmp_path / "donor"
    donor_library.mkdir()
    adopted = add_reference(
        ReferenceManager(donor_library),
        "adopted2020",
        title="Adopted Work",
        family="Roe",
        year=2022,
    )
    [donor_record] = donor_library.rglob("refman.csl.yaml")
    adopted_path = library / "adopted" / "refman.csl.yaml"
    adopted_path.parent.mkdir()
    shutil.copyfile(donor_record, adopted_path)
    changed_path = next(
        path
        for path in library.rglob("refman.csl.yaml")
        if "changed2020" in path.read_text(encoding="utf-8")
    )
    changed_path.write_text(
        changed_path.read_text(encoding="utf-8").replace("Changed Work", "Changed Elsewhere"),
        encoding="utf-8",
    )
    missing_path = next(
        path
        for path in library.rglob("refman.csl.yaml")
        if "missing2020" in path.read_text(encoding="utf-8")
    )
    missing_path.unlink()
    orphan_path = library / "orphan" / "refman.csl.yaml"
    orphan_path.parent.mkdir()
    orphan_path.write_text("not a readable record\n", encoding="utf-8")
    return library, missing, missing_path, changed, changed_path, adopted, adopted_path, orphan_path


def test_reconcile_prints_findings_and_exits_0(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (
        library,
        missing,
        missing_path,
        changed,
        changed_path,
        adopted,
        adopted_path,
        orphan_path,
    ) = _reconcile_library(tmp_path)

    code = main(["--library", str(library), "reconcile"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert "missing: 1" in captured.out
    assert "changed: 1" in captured.out
    assert "adopted: 1" in captured.out
    assert "orphaned: 1" in captured.out
    assert str(missing_path) in captured.out
    assert missing.id in captured.out
    assert str(changed_path) in captured.out
    assert changed.id in captured.out
    assert str(adopted_path) in captured.out
    assert adopted.id in captured.out
    assert str(orphan_path) in captured.out


def test_reconcile_json_has_public_findings_and_exits_0(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (
        library,
        missing,
        missing_path,
        changed,
        changed_path,
        adopted,
        adopted_path,
        orphan_path,
    ) = _reconcile_library(tmp_path)

    code = main(["--library", str(library), "--json", "reconcile"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    document = json.loads(captured.out)
    assert set(document) == {"missing", "changed", "adopted", "orphaned"}
    assert document["missing"] == [{"path": str(missing_path), "reference_id": missing.id}]
    assert document["changed"] == [{"path": str(changed_path), "reference_id": changed.id}]
    assert document["adopted"] == [{"path": str(adopted_path), "reference_id": adopted.id}]
    assert document["orphaned"] == [{"path": str(orphan_path), "reference_id": None}]
    for findings in document.values():
        for finding in findings:
            assert set(finding) == {"path", "reference_id"}


def test_check_clean_text_prints_the_report_and_exits_0(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "check"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert "misplaced: 0" in captured.out
    assert "unknown: 0" in captured.out
    assert "search:" in captured.out
    assert "mode: scan" in captured.out
    assert "current: true" in captured.out
    assert "problem: none" in captured.out


def test_check_clean_json_has_public_fields_and_search_status(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "--json", "check"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert json.loads(captured.out) == {
        "misplaced": [],
        "unknown": [],
        "search": {"mode": "scan", "current": True, "problem": None},
    }


def test_check_findings_exit_1_with_the_report_still_on_stdout(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library, reference, expected, actual = _misplace_record(tmp_path)
    stray = actual.parent / "notes.txt"
    stray.write_text("notes", encoding="utf-8")

    code = main(["--library", str(library), "check"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.err == ""
    assert "misplaced: 1" in captured.out
    assert f"{actual} -> {expected}" in captured.out
    assert reference.id in captured.out
    assert "reason: record" in captured.out
    assert "unknown: 1" in captured.out
    assert str(stray) in captured.out
    assert "search:" in captured.out


def test_check_findings_json_has_public_fields_and_exits_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library, reference, expected, actual = _misplace_record(tmp_path)
    stray = actual.parent / "notes.txt"
    stray.write_text("notes", encoding="utf-8")

    code = main(["--library", str(library), "--json", "check"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.err == ""
    document = json.loads(captured.out)
    assert set(document) == {"misplaced", "unknown", "search"}
    assert document["misplaced"] == [
        {
            "reference_id": reference.id,
            "expected": str(expected),
            "actual": str(actual),
            "reason": "record",
        }
    ]
    assert document["unknown"] == [str(stray)]
    assert document["search"] == {"mode": "scan", "current": True, "problem": None}


class _StaleSearchRepository(DirectoryRepository):
    """A directory repository whose search status reports stale derived text."""

    def search_status(self) -> SearchStatus:
        return SearchStatus(mode="text", current=False, problem="stale search text")


def test_check_exits_0_when_only_the_search_status_is_stale(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    use_manager(
        monkeypatch,
        repository=lambda library_path: _StaleSearchRepository(DefaultLayout(library_path)),
    )

    code = main(["--library", str(library), "check"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert "misplaced: 0" in captured.out
    assert "unknown: 0" in captured.out
    assert "mode: text" in captured.out
    assert "current: false" in captured.out
    assert "problem: stale search text" in captured.out


def test_organize_dry_run_reports_attachment_renames_without_moving(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020")
    source = tmp_path / "widgets.pdf"
    source.write_bytes(b"%PDF widgets")
    attachment = manager.attach("smith2020", source, origin="manual")
    original = library / attachment.path
    layout = DefaultLayout(library, attachment_pattern="{key}{ext}")
    target = layout.attachment_for(ReferenceManager(library).find("")[0], original)

    use_manager(
        monkeypatch,
        layout=lambda library_path: DefaultLayout(library_path, attachment_pattern="{key}{ext}"),
    )

    text_code = main(["--library", str(library), "organize"])
    text_captured = capsys.readouterr()
    json_code = main(["--library", str(library), "--json", "organize"])
    json_captured = capsys.readouterr()

    assert text_code == 0
    assert text_captured.err == ""
    assert f"{original} -> {target}" in text_captured.out
    assert json_code == 0
    assert json_captured.err == ""
    document = json.loads(json_captured.out)
    assert document == {
        "moved": 0,
        "moves": [],
        "renames": [{"old": str(original), "new": str(target)}],
    }
    assert original.is_file()
    assert not target.exists()
