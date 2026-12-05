"""The same work arriving twice becomes one reference, and the merge says why."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from pyrefman import ReferenceManager
from pyrefman.adapters import RECORD_NAME

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
    "DOI": "10.1234/widgets",
}


def test_the_same_identifier_twice_yields_one_reference(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    first = manager.add(WIDGETS, type="article-journal", key="smith2020", source="bibtex")
    second = manager.add(
        {"DOI": "10.1234/widgets", "page": "1-10"},
        type="article-journal",
        key="from-doi",
        source="doi",
    )

    assert second.id == first.id
    assert len(manager.find("widgets")) == 1
    assert len(list(tmp_path.rglob(RECORD_NAME))) == 1


def test_the_same_title_in_another_spelling_yields_one_reference(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    first = manager.add(WIDGETS, type="article-journal", key="smith2020")

    second = manager.add(
        {"title": "on widgets.", "author": [{"family": "Smith", "given": "J."}]},
        type="article-journal",
        key="pdf-copy",
        source="pdf",
    )

    assert second.id == first.id
    assert len(list(tmp_path.rglob(RECORD_NAME))) == 1


def test_the_folded_in_key_survives_as_an_alias(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.add(WIDGETS | {"page": "1-10"}, type="article-journal", key="pdf-copy", source="pdf")

    merged = manager.find("widgets")[0]

    assert merged.citation_key == "smith2020"
    assert "pdf-copy" in merged.aliases


def test_precedence_is_decided_per_field(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(
        WIDGETS | {"page": "1-10", "title": "On Widgets"},
        type="article-journal",
        key="smith2020",
        source="bibtex",
    )

    manager.add(
        {
            "DOI": "10.1234/widgets",
            "title": "On Widgets: A Study",
            "page": "1-12",
            "author": [{"family": "Smith", "given": "Jane"}],
        },
        type="article-journal",
        source="doi",
    )

    merged = manager.find("widgets")[0]

    assert merged.fields["title"] == "On Widgets: A Study", "the identifier outranks BibTeX"
    assert merged.provenance["title"]["source"] == "doi"
    assert merged.fields["page"] == "1-12"


def test_manual_work_beats_automatic_extraction(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020", source="doi")

    manager.add(
        WIDGETS | {"title": "On Widgets (corrected)"},
        type="article-journal",
        source="manual",
    )

    merged = manager.find("widgets")[0]

    assert merged.fields["title"] == "On Widgets (corrected)"
    assert merged.provenance["title"]["source"] == "manual"


def test_the_merge_report_names_the_conflicts(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(
        WIDGETS | {"page": "1-10"}, type="article-journal", key="smith2020", source="bibtex"
    )
    manager.add(
        WIDGETS | {"page": "1-12"},
        type="article-journal",
        key="pdf-copy",
        source="doi",
    )

    report = manager.last_merge

    assert report is not None
    assert report.kept_id == manager.find("widgets")[0].id
    assert [decision.name for decision in report.conflicts] == ["page"]
    conflict = report.conflicts[0]
    assert (conflict.outcome, conflict.source, conflict.value) == ("replaced", "doi", "1-12")


def test_every_field_records_its_source_and_when_it_was_read(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", source="bibtex")

    reference = manager.find("widgets")[0]

    for name in reference.fields:
        assert reference.provenance[name]["source"] == "bibtex"
        assert reference.provenance[name]["at"], f"{name} carries no timestamp"


def test_merging_two_references_removes_the_folded_one(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(
        {"title": "Widgets at Scale", "author": [{"family": "Doe", "given": "John"}]},
        type="article-journal",
        key="doe2021",
        source="bibtex",
    )
    manager.add(
        {"title": "Widgets at scale, extended version", "page": "5-9"},
        type="article-journal",
        key="doe-extended",
        source="doi",
    )

    report = manager.merge("doe2021", "doe-extended")

    assert report.aliases_added == ["doe-extended"]
    records = list(tmp_path.rglob(RECORD_NAME))
    assert len(records) == 1, "the folded record must be gone from disk"
    assert len(manager.find("widgets")) == 1
    assert manager.find("doe-extended"), "the old key still resolves"


def test_merging_a_reference_into_itself_is_refused(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    with pytest.raises(ValueError, match="itself"):
        manager.merge("smith2020", "smith2020")


def test_the_merged_record_carries_the_winning_value_and_the_alias(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(
        WIDGETS | {"page": "1-10"}, type="article-journal", key="smith2020", source="bibtex"
    )
    manager.add(WIDGETS | {"page": "1-12"}, type="article-journal", key="pdf-copy", source="doi")

    document = yaml.safe_load(next(tmp_path.rglob(RECORD_NAME)).read_text(encoding="utf-8"))

    assert document["page"] == "1-12"
    assert document["custom"]["refman"]["aliases"] == ["pdf-copy"]


def test_a_conflict_the_existing_value_wins_is_reported_too(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020", source="manual")
    manager.add(
        WIDGETS | {"title": "On Widgets: A Study"},
        type="article-journal",
        source="doi",
    )

    report = manager.last_merge

    assert report is not None
    decision = next(item for item in report.conflicts if item.name == "title")
    assert decision.outcome == "kept"
    assert decision.value == "On Widgets"
    assert decision.rejected == "On Widgets: A Study", "the losing value must survive"


def test_an_arxiv_identifier_recognises_the_same_work(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    first = manager.add(
        {"arXiv": "2101.00001", "title": "Widgets Preprint"},
        type="article-journal",
        key="preprint",
        source="arxiv",
    )

    second = manager.add(
        {"arXiv": "2101.00001", "title": "Widgets Preprint (v2)"},
        type="article-journal",
        source="arxiv",
    )

    assert second.id == first.id
    assert len(list(tmp_path.rglob(RECORD_NAME))) == 1
