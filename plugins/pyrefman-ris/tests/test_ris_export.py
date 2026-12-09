"""RIS export: framed blocks the importer reads back into the same records."""

from __future__ import annotations

from pathlib import Path

from ris_support import manager_at


def test_export_writes_one_framed_block_per_record_in_library_order(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "First Work"}, type="article-journal", key="first")
    manager.add({"title": "Second Work"}, type="book", key="second")

    written = manager.export_to(tmp_path / "out.ris", fmt="ris")

    lines = written.read_text(encoding="utf-8").splitlines()
    assert [line for line in lines if line.startswith("TY  - ")] == [
        "TY  - JOUR",
        "TY  - BOOK",
    ]
    assert sum(1 for line in lines if line.startswith("ER  -")) == 2
    assert [line for line in lines if line.startswith("TI  - ")] == [
        "TI  - First Work",
        "TI  - Second Work",
    ]


def test_a_record_carries_its_mapped_tags(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add(
        {
            "title": "On Widgets",
            "container-title": "Journal of Widgets",
            "volume": "12",
            "issue": "3",
            "page": "2309-2327",
            "issued": {"date-parts": [[2020, 5, 1]]},
            "DOI": "10.1234/widgets",
            "URL": "https://example.com/widgets",
            "abstract": "A study of widgets.",
            "keyword": "Widgets, Practice",
            "author": [
                {"family": "Smith", "given": "Jane"},
                {"literal": "The Widget Consortium"},
            ],
        },
        type="article-journal",
        key="smith2020",
    )

    written = manager.export_to(tmp_path / "out.ris", fmt="ris")

    assert written.read_text(encoding="utf-8") == (
        "TY  - JOUR\n"
        "AU  - Smith, Jane\n"
        "AU  - The Widget Consortium\n"
        "TI  - On Widgets\n"
        "T2  - Journal of Widgets\n"
        "PY  - 2020/05/01/\n"
        "VL  - 12\n"
        "IS  - 3\n"
        "SP  - 2309\n"
        "EP  - 2327\n"
        "DO  - 10.1234/widgets\n"
        "UR  - https://example.com/widgets\n"
        "AB  - A study of widgets.\n"
        "KW  - Widgets, Practice\n"
        "ER  - \n"
    )


def test_a_missing_or_empty_field_omits_its_tag(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "Bare", "volume": "", "DOI": ""}, type="book", key="bare")

    written = manager.export_to(tmp_path / "out.ris", fmt="ris")

    assert written.read_text(encoding="utf-8") == "TY  - BOOK\nTI  - Bare\nER  - \n"


def test_csl_types_map_onto_their_ris_counterparts(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    pairs = [
        ("article-journal", "JOUR"),
        ("book", "BOOK"),
        ("chapter", "CHAP"),
        ("paper-conference", "CONF"),
        ("thesis", "THES"),
        ("report", "RPRT"),
        ("article", "GEN"),
        ("dataset", "GEN"),
    ]
    for index, (csl_type, _) in enumerate(pairs):
        manager.add({"title": f"Title {index}"}, type=csl_type, key=f"key{index}")

    written = manager.export_to(tmp_path / "out.ris", fmt="ris")

    lines = written.read_text(encoding="utf-8").splitlines()
    assert [line for line in lines if line.startswith("TY  - ")] == [
        f"TY  - {ris_type}" for _, ris_type in pairs
    ]


def test_a_newline_and_a_tag_like_line_in_a_value_are_replaced(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add(
        {
            "title": "Line one\nTY  - forged\nER  - inline",
            "abstract": "First line\nSecond line",
        },
        type="article",
        key="odd",
    )

    written = manager.export_to(tmp_path / "out.ris", fmt="ris")

    assert written.read_text(encoding="utf-8") == (
        "TY  - GEN\nTI  - Line one TY - forged ER - inline\nAB  - First line Second line\nER  - \n"
    )


def test_export_then_import_returns_the_same_record(tmp_path: Path) -> None:
    library = manager_at(tmp_path / "library")
    library.add(
        {
            "title": "A transversely isotropic composite",
            "container-title": "Journal of the Mechanics and Physics of Solids",
            "volume": "52",
            "issue": "10",
            "page": "2309-2327",
            "issued": {"date-parts": [[2004]]},
            "DOI": "10.1016/j.jmps.2004.03.010",
            "URL": "https://example.com/article",
            "abstract": "A geometrical approach to overall properties.",
            "keyword": "Composite, Inclusions",
            "author": [
                {"family": "Federico", "given": "S."},
                {"family": "Grillo", "given": "A."},
                {"literal": "The Composite Consortium"},
            ],
        },
        type="article-journal",
        key="federico2004",
    )
    written = library.export_to(tmp_path / "out.ris", fmt="ris")

    inbox = manager_at(tmp_path / "inbox")
    report = inbox.import_from(written)

    assert len(report.added) == 1, report.warnings
    reference = inbox.find("transversely")[0]
    assert reference.type == "article-journal"
    assert reference.year == "2004"
    assert reference.fields["container-title"] == "Journal of the Mechanics and Physics of Solids"
    assert reference.fields["page"] == "2309-2327"
    assert reference.title == "A transversely isotropic composite"
    assert reference.fields["volume"] == "52"
    assert reference.fields["issue"] == "10"
    assert reference.fields["DOI"] == "10.1016/j.jmps.2004.03.010"
    assert reference.fields["URL"] == "https://example.com/article"
    assert reference.fields["abstract"] == "A geometrical approach to overall properties."
    assert reference.fields["keyword"] == "Composite, Inclusions"
    assert reference.fields["author"] == [
        {"family": "Federico", "given": "S."},
        {"family": "Grillo", "given": "A."},
        {"literal": "The Composite Consortium"},
    ]


def test_a_single_page_is_written_as_sp_without_ep(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "Online First", "page": "e12345"}, key="online")

    written = manager.export_to(tmp_path / "out.ris", fmt="ris")

    lines = written.read_text(encoding="utf-8").splitlines()
    assert "SP  - e12345" in lines
    assert not any(line.startswith("EP  - ") for line in lines)


def test_a_full_date_round_trips_its_month_and_day(tmp_path: Path) -> None:
    library = manager_at(tmp_path / "library")
    library.add({"title": "Dated", "issued": {"date-parts": [[2020, 5, 1]]}}, key="dated")

    written = library.export_to(tmp_path / "out.ris", fmt="ris")
    inbox = manager_at(tmp_path / "inbox")
    inbox.import_from(written)

    assert "PY  - 2020/05/01/" in written.read_text(encoding="utf-8")
    assert inbox.find("Dated")[0].fields["issued"] == {"date-parts": [[2020, 5, 1]]}


def test_a_collection_never_reaches_the_export(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add(
        {"title": "On Widgets"},
        type="article-journal",
        key="smith2020",
        collections=["Konferenzen/2024"],
    )

    written = manager.export_to(tmp_path / "out.ris", fmt="ris")

    text = written.read_text(encoding="utf-8")
    assert "collections" not in text
    assert "Konferenzen" not in text
