"""The command line's add command."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from cli_support import (
    StubResolver,
    new_library,
    stub_doi_kind,
    use_registry,
)
from pyrefman_cli import main

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry


def test_add_creates_a_reference_from_the_sugar_flags(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)

    code = main(
        [
            "--library",
            str(library),
            "add",
            "--title",
            "On Widgets",
            "--author",
            "Smith, Jane",
            "--year",
            "2020",
            "--type",
            "article-journal",
            "--key",
            "smith2020",
        ]
    )

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    references = ReferenceManager(library).find("")
    assert [reference.citation_key for reference in references] == ["smith2020"]
    reference = references[0]
    assert reference.type == "article-journal"
    assert reference.fields == {
        "title": "On Widgets",
        "author": [{"family": "Smith", "given": "Jane"}],
        "issued": {"date-parts": [[2020]]},
    }


def test_add_defaults_type_to_article(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    library = new_library(tmp_path)

    code = main(["--library", str(library), "add", "--title", "On Widgets", "--key", "smith2020"])

    assert code == 0
    capsys.readouterr()
    reference = ReferenceManager(library, registry=Registry()).find("")[0]
    assert reference.type == "article"


def test_add_text_reports_the_stored_reference_like_show(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)

    code = main(
        [
            "--library",
            str(library),
            "add",
            "--title",
            "On Widgets",
            "--author",
            "Smith, Jane",
            "--year",
            "2020",
            "--key",
            "smith2020",
        ]
    )
    added = capsys.readouterr()
    shown_code = main(["--library", str(library), "show", "smith2020"])
    shown = capsys.readouterr()

    assert code == 0
    assert shown_code == 0
    assert added.out == shown.out
    assert added.out != ""


def test_add_json_reports_the_reference_document(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)

    code = main(
        [
            "--library",
            str(library),
            "--json",
            "add",
            "--title",
            "On Widgets",
            "--author",
            "Smith, Jane",
            "--year",
            "2020",
            "--key",
            "smith2020",
        ]
    )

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
    assert document["citation_key"] == "smith2020"
    assert document["type"] == "article"
    assert document["fields"] == {
        "title": "On Widgets",
        "author": [{"family": "Smith", "given": "Jane"}],
        "issued": {"date-parts": [[2020]]},
    }
    assert document["aliases"] == []
    assert document["collections"] == []
    assert document["attachments"] == []


def test_add_author_without_comma_is_family_only_and_order_is_preserved(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)

    code = main(
        [
            "--library",
            str(library),
            "add",
            "--title",
            "On Widgets",
            "--author",
            "Smith",
            "--author",
            "Doe, Jane",
            "--author",
            "Johnson, Ann",
            "--key",
            "smith2020",
        ]
    )

    assert code == 0
    capsys.readouterr()
    reference = ReferenceManager(library, registry=Registry()).find("")[0]
    assert reference.fields["author"] == [
        {"family": "Smith"},
        {"family": "Doe", "given": "Jane"},
        {"family": "Johnson", "given": "Ann"},
    ]


def test_add_corporate_author_through_a_json_field(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)

    code = main(
        [
            "--library",
            str(library),
            "add",
            "--title",
            "On Widgets",
            "--field",
            'author=[{"literal": "World Health Organization"}]',
            "--key",
            "who2020",
        ]
    )

    assert code == 0
    capsys.readouterr()
    reference = ReferenceManager(library, registry=Registry()).find("")[0]
    assert reference.fields["author"] == [{"literal": "World Health Organization"}]


def test_add_field_values_are_strings_unless_json(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)

    code = main(
        [
            "--library",
            str(library),
            "add",
            "--title",
            "On Widgets",
            "--field",
            "volume=12",
            "--field",
            'keywords=["a", "b"]',
            "--field",
            'note={"start": 1}',
            "--key",
            "smith2020",
        ]
    )

    assert code == 0
    capsys.readouterr()
    reference = ReferenceManager(library, registry=Registry()).find("")[0]
    assert reference.fields["volume"] == "12"
    assert reference.fields["keywords"] == ["a", "b"]
    assert reference.fields["note"] == {"start": 1}


def test_add_field_without_equals_exits_2_usage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)

    code = main(["--library", str(library), "add", "--title", "On Widgets", "--field", "volume"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert "--field" in captured.err
    assert ReferenceManager(library, registry=Registry()).find("") == []


def test_add_field_with_malformed_json_exits_2_usage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)

    code = main(
        [
            "--library",
            str(library),
            "add",
            "--title",
            "On Widgets",
            "--field",
            'author=[{"family": "Smith"',
        ]
    )

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert "JSON" in captured.err
    assert ReferenceManager(library, registry=Registry()).find("") == []


def test_add_non_numeric_year_is_usage(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    library = new_library(tmp_path)

    code = main(["--library", str(library), "add", "--title", "On Widgets", "--year", "soon"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert captured.err != ""


def test_add_repeatable_collection_files_the_reference(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)

    code = main(
        [
            "--library",
            str(library),
            "add",
            "--title",
            "On Widgets",
            "--key",
            "smith2020",
            "--collection",
            "Reading list",
            "--collection",
            "Science/Biology",
        ]
    )

    assert code == 0
    capsys.readouterr()
    reference = ReferenceManager(library, registry=Registry()).find("")[0]
    assert reference.collections == ["Reading list", "Science/Biology"]


def test_add_origin_flag_records_provenance(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)

    code = main(
        [
            "--library",
            str(library),
            "add",
            "--title",
            "On Widgets",
            "--key",
            "smith2020",
            "--origin",
            "xmp",
        ]
    )

    assert code == 0
    capsys.readouterr()
    reference = ReferenceManager(library, registry=Registry()).find("")[0]
    assert reference.provenance["title"]["origin"] == "xmp"


def test_add_defaults_origin_to_manual(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    library = new_library(tmp_path)

    code = main(["--library", str(library), "add", "--title", "On Widgets", "--key", "smith2020"])

    assert code == 0
    capsys.readouterr()
    reference = ReferenceManager(library, registry=Registry()).find("")[0]
    assert reference.provenance["title"]["origin"] == "manual"


def test_add_identifier_resolves_through_the_facade(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    resolver = StubResolver(
        name="crossref",
        fields={
            "DOI": "10.1038/nphys1170",
            "title": "On Widgets",
            "author": [{"family": "Smith", "given": "Jane"}],
            "issued": {"date-parts": [[2020]]},
        },
    )
    registry = Registry()
    registry.register("identifiers", stub_doi_kind())
    registry.register("resolvers", resolver)
    use_registry(monkeypatch, registry)

    code = main(["--library", str(library), "add", "--identifier", "10.1038/nphys1170"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert resolver.seen == ["10.1038/nphys1170"]
    reference = ReferenceManager(library, registry=Registry()).find("")[0]
    assert reference.fields["DOI"] == "10.1038/nphys1170"
    assert reference.fields["title"] == "On Widgets"
    assert reference.provenance["title"]["origin"] == "crossref"


def test_add_field_DOI_stores_the_field_without_calling_a_resolver(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    resolver = StubResolver(name="crossref", fields={"title": "Resolved"})
    registry = Registry()
    registry.register("identifiers", stub_doi_kind())
    registry.register("resolvers", resolver)
    use_registry(monkeypatch, registry)

    code = main(
        [
            "--library",
            str(library),
            "add",
            "--title",
            "On Widgets",
            "--field",
            "DOI=10.1038/nphys1170",
            "--key",
            "smith2020",
        ]
    )

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert resolver.seen == []
    reference = ReferenceManager(library, registry=Registry()).find("")[0]
    assert reference.fields["DOI"] == "10.1038/nphys1170"
    assert reference.fields["title"] == "On Widgets"


def test_add_unresolvable_identifier_exits_1_not_found_with_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    resolver = StubResolver(name="crossref", error="DOI not found")
    registry = Registry()
    registry.register("identifiers", stub_doi_kind())
    registry.register("resolvers", resolver)
    use_registry(monkeypatch, registry)

    code = main(["--library", str(library), "add", "--identifier", "10.9999/missing"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert "DOI not found" in captured.err
    assert ReferenceManager(library, registry=Registry()).find("") == []


def test_add_unresolvable_identifier_json_is_a_not_found_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    resolver = StubResolver(name="crossref", error="DOI not found")
    registry = Registry()
    registry.register("identifiers", stub_doi_kind())
    registry.register("resolvers", resolver)
    use_registry(monkeypatch, registry)

    code = main(["--library", str(library), "--json", "add", "--identifier", "10.9999/missing"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "not_found"
    assert "DOI not found" in payload["error"]["message"]


def test_add_invalid_key_exits_1_failed_with_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)

    code = main(["--library", str(library), "add", "--title", "On Widgets", "--key", "bad/key"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert "invalid citation key" in captured.err
    assert ReferenceManager(library, registry=Registry()).find("") == []


def test_add_malformed_field_json_under_json_is_a_usage_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)

    code = main(
        [
            "--library",
            str(library),
            "--json",
            "add",
            "--title",
            "On Widgets",
            "--field",
            "author=[not json]",
        ]
    )

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "usage"


def test_add_invalid_key_under_json_is_a_failed_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)

    code = main(
        [
            "--library",
            str(library),
            "--json",
            "add",
            "--title",
            "On Widgets",
            "--key",
            "bad/key",
        ]
    )

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "failed"
    assert "invalid citation key" in payload["error"]["message"]


def test_added_reference_is_returned_by_find(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    added = main(
        [
            "--library",
            str(library),
            "add",
            "--title",
            "On Widgets",
            "--author",
            "Smith, Jane",
            "--year",
            "2020",
            "--type",
            "article-journal",
            "--key",
            "smith2020",
        ]
    )
    capsys.readouterr()

    found = main(["--library", str(library), "find", "smith2020"])

    captured = capsys.readouterr()
    assert added == 0
    assert found == 0
    assert captured.out == "smith2020  article-journal  On Widgets  2020\n"
