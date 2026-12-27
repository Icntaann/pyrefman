"""The command line's update command."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from cli_support import add_reference, new_library, use_manager, write_config
from pyrefman_cli import main

from pyrefman import ReferenceManager
from pyrefman.adapters.layout import DefaultLayout


def test_update_title_patches_only_the_title(tmp_path: Path) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020")

    code = main(["--library", str(library), "update", "smith2020", "--title", "On Gadgets"])

    assert code == 0
    reference = ReferenceManager(library).find("")[0]
    assert reference.fields == {
        "title": "On Gadgets",
        "author": [{"family": "Smith", "given": "Jane"}],
        "issued": {"date-parts": [[2020]]},
    }
    assert reference.type == "article-journal"


def test_update_prints_the_reference_then_the_move_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "update", "smith2020", "--title", "On Gadgets"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert captured.out.startswith("key: smith2020\ntype: article-journal\n")
    assert "title: On Gadgets" in captured.out
    assert "moved: 0\nmoves:\n  (none)\nrenames:\n  (none)\n" in captured.out


def test_update_author_repeated_preserves_order_and_year_maps_to_issued(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(
        [
            "--library",
            str(library),
            "update",
            "smith2020",
            "--author",
            "Doe, Jane",
            "--author",
            "Johnson",
            "--year",
            "2021",
        ]
    )

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    reference = ReferenceManager(library).find("")[0]
    assert reference.fields["author"] == [
        {"family": "Doe", "given": "Jane"},
        {"family": "Johnson"},
    ]
    assert reference.fields["issued"] == {"date-parts": [[2021]]}
    assert reference.fields["title"] == "On Widgets"


def test_update_type_changes_the_type_only_when_supplied(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "update", "smith2020", "--type", "book"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert "type: book" in captured.out
    assert ReferenceManager(library).find("")[0].type == "book"


def test_update_field_value_is_a_string(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "update", "smith2020", "--field", "volume=12"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    reference = ReferenceManager(library).find("")[0]
    assert reference.fields["volume"] == "12"


def test_update_field_value_parses_a_json_list(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(
        ["--library", str(library), "update", "smith2020", "--field", 'keywords=["a", "b"]']
    )

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    reference = ReferenceManager(library).find("")[0]
    assert reference.fields["keywords"] == ["a", "b"]


def test_update_field_value_parses_a_json_object(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "update", "smith2020", "--field", 'note={"start": 1}'])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    reference = ReferenceManager(library).find("")[0]
    assert reference.fields["note"] == {"start": 1}


def test_update_repeated_field_uses_the_last_value(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(
        [
            "--library",
            str(library),
            "update",
            "smith2020",
            "--field",
            "volume=12",
            "--field",
            "volume=14",
        ]
    )

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    reference = ReferenceManager(library).find("")[0]
    assert reference.fields["volume"] == "14"


def test_update_sugar_flags_override_fields_for_the_same_name(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(
        [
            "--library",
            str(library),
            "update",
            "smith2020",
            "--field",
            "title=Raw Title",
            "--title",
            "Sugar Title",
            "--field",
            'issued={"date-parts": [[1999]]}',
            "--year",
            "2021",
            "--field",
            'author=[{"literal": "Raw Organization"}]',
            "--author",
            "Doe, Jane",
        ]
    )

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    reference = ReferenceManager(library).find("")[0]
    assert reference.fields["title"] == "Sugar Title"
    assert reference.fields["issued"] == {"date-parts": [[2021]]}
    assert reference.fields["author"] == [{"family": "Doe", "given": "Jane"}]


def test_update_clear_field_removes_the_field_and_its_provenance(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020")
    manager.update("smith2020", {"note": "temporary"})

    code = main(["--library", str(library), "update", "smith2020", "--clear-field", "note"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    reference = ReferenceManager(library).find("")[0]
    assert "note" not in reference.fields
    assert "note" not in reference.provenance
    assert reference.fields["title"] == "On Widgets"


def test_update_clear_field_accepts_author_and_issued(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(
        [
            "--library",
            str(library),
            "update",
            "smith2020",
            "--clear-field",
            "author",
            "--clear-field",
            "issued",
        ]
    )

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    reference = ReferenceManager(library).find("")[0]
    assert reference.fields == {"title": "On Widgets"}


@pytest.mark.parametrize(
    "arguments",
    [
        ["--field", "note=1", "--clear-field", "note"],
        ["--title", "On Widgets", "--clear-field", "title"],
        ["--year", "2021", "--clear-field", "issued"],
        ["--author", "Doe, Jane", "--clear-field", "author"],
    ],
)
def test_update_setting_and_clearing_the_same_field_exits_2_usage(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    arguments: list[str],
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "update", "smith2020", *arguments])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert "error: " in captured.err
    assert "cannot both set and clear" in captured.err
    assert ReferenceManager(library).find("")[0].fields["title"] == "On Widgets"


@pytest.mark.parametrize("arguments", [[], ["--origin", "xmp"]])
def test_update_with_no_change_action_exits_2_usage(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    arguments: list[str],
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "update", "smith2020", *arguments])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert "error: " in captured.err
    assert "needs a change" in captured.err


@pytest.mark.parametrize(
    "spec",
    ["volume", "=12", 'note={"start": 1', "note=[not json]"],
)
def test_update_malformed_field_input_exits_2_usage(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    spec: str,
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "update", "smith2020", "--field", spec])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert "error: " in captured.err
    assert "volume" not in ReferenceManager(library).find("")[0].fields


def test_update_non_numeric_year_is_usage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(
        [
            "--library",
            str(library),
            "update",
            "smith2020",
            "--title",
            "On Gadgets",
            "--year",
            "soon",
        ]
    )

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert captured.err != ""


def test_update_origin_defaults_to_manual(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "update", "smith2020", "--field", "note=hello"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    reference = ReferenceManager(library).find("")[0]
    assert reference.provenance["note"]["origin"] == "manual"


def test_update_origin_set_with_another_change_is_recorded(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(
        [
            "--library",
            str(library),
            "update",
            "smith2020",
            "--field",
            "note=hello",
            "--origin",
            "xmp",
        ]
    )

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    reference = ReferenceManager(library).find("")[0]
    assert reference.provenance["note"]["origin"] == "xmp"
    assert reference.provenance["title"]["origin"] == "manual"


def test_update_resolves_an_alias_as_the_selector(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020")
    manager.rename("smith2020", "smith2021")

    code = main(["--library", str(library), "update", "smith2020", "--title", "Via Alias"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    reference = ReferenceManager(library).find("")[0]
    assert reference.citation_key == "smith2021"
    assert reference.fields["title"] == "Via Alias"


def test_update_new_key_sets_key_and_keeps_old_key_as_alias(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020")

    code = main(
        [
            "--library",
            str(library),
            "update",
            "smith2020",
            "--new-key",
            "smith-widgets-2020",
        ]
    )

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert captured.out.startswith("key: smith-widgets-2020\n")
    assert "moved: 0\nmoves:\n  (none)\nrenames:\n  (none)\n" in captured.out
    stored = ReferenceManager(library).find("smith-widgets-2020")
    assert [reference.citation_key for reference in stored] == ["smith-widgets-2020"]
    assert stored[0].aliases == ["smith2020"]
    assert stored[0].fields["title"] == "On Widgets"
    assert [reference.id for reference in ReferenceManager(library).find("smith2020")] == [
        stored[0].id
    ]


def test_update_refresh_key_derives_the_key_through_the_active_pattern(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020")

    use_manager(monkeypatch, key_pattern="{family}{year}rev")

    code = main(["--library", str(library), "update", "smith2020", "--refresh-key"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert captured.out.startswith("key: smith2020rev\n")
    stored = ReferenceManager(library).find("smith2020rev")
    assert [reference.citation_key for reference in stored] == ["smith2020rev"]
    assert stored[0].aliases == ["smith2020"]
    assert ReferenceManager(library).find("smith2020")[0].id == stored[0].id


def test_update_refresh_key_suffixes_a_collision(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020")
    add_reference(manager, "other", title="Widgets Revisited")

    code = main(["--library", str(library), "--json", "update", "other", "--refresh-key"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    document = json.loads(captured.out)
    assert document["reference"]["citation_key"] == "smith2020a"
    assert document["reference"]["aliases"] == ["other"]


def test_update_refresh_key_respects_configured_unique_keys_false(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020")
    add_reference(manager, "other", title="Widgets Revisited")
    write_config(tmp_path / "xdg", f'library = "{library}"\nunique_keys = false\n')

    code = main(["--json", "update", "other", "--refresh-key"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    document = json.loads(captured.out)
    assert document["reference"]["citation_key"] == "smith2020"
    assert document["reference"]["aliases"] == ["other"]


def test_update_new_key_and_refresh_key_together_exit_2_usage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(
        [
            "--library",
            str(library),
            "update",
            "smith2020",
            "--new-key",
            "smith-widgets-2020",
            "--refresh-key",
        ]
    )

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert captured.err.startswith("error: ")
    assert "--new-key" in captured.err
    assert "--refresh-key" in captured.err
    stored = ReferenceManager(library).find("smith2020")
    assert [reference.citation_key for reference in stored] == ["smith2020"]
    assert stored[0].aliases == []


def test_update_new_key_and_refresh_key_together_under_json_is_a_usage_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(
        [
            "--library",
            str(library),
            "--json",
            "update",
            "smith2020",
            "--new-key",
            "smith-widgets-2020",
            "--refresh-key",
        ]
    )

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "usage"
    assert "--new-key" in payload["error"]["message"]


def test_update_new_key_taken_by_another_reference_exits_1_failed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020")
    add_reference(manager, "doe2021", title="On Gears", family="Doe", year=2021)

    code = main(["--library", str(library), "update", "smith2020", "--new-key", "doe2021"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert captured.err.startswith("error: ")
    assert "already taken" in captured.err
    unchanged = ReferenceManager(library).find("smith2020")
    assert [reference.citation_key for reference in unchanged] == ["smith2020"]
    assert unchanged[0].aliases == []


def test_update_new_key_malformed_exits_1_failed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "update", "smith2020", "--new-key", "bad key"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert captured.err.startswith("error: ")
    assert "invalid citation key" in captured.err
    stored = ReferenceManager(library).find("smith2020")
    assert [reference.citation_key for reference in stored] == ["smith2020"]
    assert stored[0].aliases == []


@pytest.mark.parametrize("arguments", [["--new-key", "smith-widgets-2020"], ["--refresh-key"]])
def test_update_missing_key_with_a_key_action_exits_1_not_found(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    arguments: list[str],
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "update", "missing", *arguments])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert captured.err.startswith("error: ")
    assert "missing" in captured.err


def test_update_missing_key_exits_1_not_found(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "update", "missing", "--title", "On Gadgets"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert captured.err.startswith("error: ")
    assert "missing" in captured.err


def test_update_missing_key_under_json_is_a_not_found_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "--json", "update", "missing", "--title", "X"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "not_found"
    assert "missing" in payload["error"]["message"]


@pytest.mark.parametrize(
    "arguments",
    [
        ["--field", "type=book"],
        ["--clear-field", "id"],
        ["--field", 'collections=["Reading"]'],
    ],
)
def test_update_protected_names_are_refused_by_the_facade_as_failed(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    arguments: list[str],
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "update", "smith2020", *arguments])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert captured.err.startswith("error: ")
    assert "model-owned" in captured.err
    assert ReferenceManager(library).find("")[0].type == "article-journal"


def test_update_protected_name_under_json_is_a_failed_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(
        ["--library", str(library), "--json", "update", "smith2020", "--field", "type=book"]
    )

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "failed"
    assert "model-owned" in payload["error"]["message"]


def test_update_facade_conflict_exits_1_failed_with_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020")
    add_reference(manager, "doe2021", title="On Gears", family="Doe", year=2021)
    manager.update("doe2021", {"DOI": "10.1/conflict"})

    code = main(["--library", str(library), "update", "smith2020", "--field", "DOI=10.1/conflict"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert captured.err.startswith("error: ")
    assert "already belongs to another reference" in captured.err
    saved = [
        item for item in ReferenceManager(library).find("") if item.citation_key == "smith2020"
    ]
    assert saved[0].fields.get("DOI") is None


def test_update_set_and_clear_conflict_under_json_is_a_usage_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(
        [
            "--library",
            str(library),
            "--json",
            "update",
            "smith2020",
            "--field",
            "note=1",
            "--clear-field",
            "note",
        ]
    )

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "usage"


def test_update_rejects_an_identifier_flag(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(
        [
            "--library",
            str(library),
            "update",
            "smith2020",
            "--title",
            "On Gadgets",
            "--identifier",
            "10.1038/nphys1170",
        ]
    )

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert "unrecognized arguments" in captured.err


def test_update_json_reports_reference_moves_and_renames(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(
        [
            "--library",
            str(library),
            "--json",
            "update",
            "smith2020",
            "--field",
            "DOI=10.1/example",
        ]
    )

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    document = json.loads(captured.out)
    assert set(document) == {"reference", "moves", "renames"}
    assert set(document["reference"]) == {
        "id",
        "citation_key",
        "type",
        "fields",
        "aliases",
        "collections",
        "attachments",
    }
    assert document["reference"]["fields"]["DOI"] == "10.1/example"
    assert document["reference"]["fields"]["title"] == "On Widgets"
    assert document["reference"]["type"] == "article-journal"
    assert document["moves"] == []
    assert document["renames"] == []


def test_update_moves_the_record_and_prints_the_move_in_text(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    reference = add_reference(manager, "smith2020")
    layout = DefaultLayout(library)
    old_path = layout.record_for(reference)

    code = main(["--library", str(library), "update", "smith2020", "--author", "Doe, Jane"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    updated = ReferenceManager(library).find("")[0]
    new_path = layout.record_for(updated)
    assert updated.fields["author"] == [{"family": "Doe", "given": "Jane"}]
    assert "moved: 1\n" in captured.out
    assert f"  {old_path} -> {new_path}\n" in captured.out
    assert old_path.parent.exists() is False
    assert new_path.is_file()


def test_update_moves_the_record_in_json(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    reference = add_reference(manager, "smith2020")
    layout = DefaultLayout(library)
    old_path = layout.record_for(reference)

    code = main(
        [
            "--library",
            str(library),
            "--json",
            "update",
            "smith2020",
            "--author",
            "Doe, Jane",
        ]
    )

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    updated = ReferenceManager(library).find("")[0]
    new_path = layout.record_for(updated)
    document = json.loads(captured.out)
    assert document["moves"] == [{"old": str(old_path), "new": str(new_path)}]
    assert document["renames"] == []
    assert document["reference"]["fields"]["author"] == [{"family": "Doe", "given": "Jane"}]
    assert new_path.is_file()
    assert not old_path.exists()


def _attached_library(tmp_path: Path) -> tuple[Path, Path]:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020")
    source = tmp_path / "widgets.pdf"
    source.write_bytes(b"%PDF widgets")
    attachment = manager.attach("smith2020", source, origin="manual")
    return library, library / attachment.path


def _use_key_layout(
    monkeypatch: pytest.MonkeyPatch,
    *,
    pattern: str = "{key}",
    attachment_pattern: str = "{original}{ext}",
) -> None:
    use_manager(
        monkeypatch,
        layout=lambda library: DefaultLayout(
            library, pattern=pattern, attachment_pattern=attachment_pattern
        ),
    )


def test_update_new_key_moves_the_record_and_renames_attachment_in_text(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    library, old_attachment = _attached_library(tmp_path)
    old_record = old_attachment.parent / "refman.csl.yaml"
    _use_key_layout(monkeypatch)

    code = main(
        [
            "--library",
            str(library),
            "update",
            "smith2020",
            "--new-key",
            "smith-widgets-2020",
        ]
    )

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    updated = ReferenceManager(library).find("smith-widgets-2020")[0]
    new_attachment = library / updated.attachments[0].path
    new_record = new_attachment.parent / "refman.csl.yaml"
    assert updated.citation_key == "smith-widgets-2020"
    assert updated.aliases == ["smith2020"]
    assert (
        f"moved: 1\nmoves:\n  {old_record} -> {new_record}\n"
        f"renames:\n  {old_attachment} -> {new_attachment}\n"
    ) in captured.out
    assert new_record.is_file()
    assert new_attachment.is_file()
    assert not old_record.exists()
    assert not old_attachment.exists()


def test_update_new_key_moves_the_record_and_renames_attachment_in_json(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    library, old_attachment = _attached_library(tmp_path)
    old_record = old_attachment.parent / "refman.csl.yaml"
    _use_key_layout(monkeypatch)

    code = main(
        [
            "--library",
            str(library),
            "--json",
            "update",
            "smith2020",
            "--new-key",
            "smith-widgets-2020",
        ]
    )

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    updated = ReferenceManager(library).find("smith-widgets-2020")[0]
    new_attachment = library / updated.attachments[0].path
    new_record = new_attachment.parent / "refman.csl.yaml"
    document = json.loads(captured.out)
    assert document["reference"]["citation_key"] == "smith-widgets-2020"
    assert document["reference"]["aliases"] == ["smith2020"]
    assert document["moves"] == [{"old": str(old_record), "new": str(new_record)}]
    assert document["renames"] == [{"old": str(old_attachment), "new": str(new_attachment)}]
    assert new_record.is_file()
    assert new_attachment.is_file()
    assert not old_record.exists()
    assert not old_attachment.exists()


def test_update_refresh_key_moves_the_record_and_renames_attachment_in_text(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    library, old_attachment = _attached_library(tmp_path)
    old_record = old_attachment.parent / "refman.csl.yaml"
    _use_key_layout(
        monkeypatch,
        pattern="{year}-{key}",
        attachment_pattern="{family}-{key}{ext}",
    )

    code = main(
        [
            "--library",
            str(library),
            "update",
            "smith2020",
            "--year",
            "2021",
            "--refresh-key",
        ]
    )

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    updated = ReferenceManager(library).find("smith2021")[0]
    assert updated.aliases == ["smith2020"]
    new_record = library / "2021-smith2021" / "refman.csl.yaml"
    new_attachment = library / "2021-smith2021" / "Smith-smith2021.pdf"
    assert (
        f"moved: 1\nmoves:\n  {old_record} -> {new_record}\n"
        f"renames:\n  {old_attachment} -> {new_attachment}\n"
    ) in captured.out
    assert new_record.is_file()
    assert new_attachment.is_file()
    assert not old_record.exists()
    assert not old_attachment.exists()


def test_update_renames_a_managed_attachment_in_text(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    library, old_attachment = _attached_library(tmp_path)
    use_manager(
        monkeypatch,
        layout=lambda path: DefaultLayout(path, attachment_pattern="{type}{ext}"),
    )

    code = main(["--library", str(library), "update", "smith2020", "--type", "book"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    updated = ReferenceManager(library).find("")[0]
    new_attachment = library / updated.attachments[0].path
    assert "moved: 0\n" in captured.out
    assert f"  {old_attachment} -> {new_attachment}\n" in captured.out
    assert new_attachment.is_file()
    assert not old_attachment.exists()


def test_update_renames_a_managed_attachment_in_json(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    library, old_attachment = _attached_library(tmp_path)
    use_manager(
        monkeypatch,
        layout=lambda path: DefaultLayout(path, attachment_pattern="{type}{ext}"),
    )

    code = main(["--library", str(library), "--json", "update", "smith2020", "--type", "book"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    updated = ReferenceManager(library).find("")[0]
    new_attachment = library / updated.attachments[0].path
    document = json.loads(captured.out)
    assert document["moves"] == []
    assert document["renames"] == [{"old": str(old_attachment), "new": str(new_attachment)}]
    assert document["reference"]["type"] == "book"
    assert new_attachment.is_file()
    assert not old_attachment.exists()
