"""The BibTeX type and field tables, exercised row by row.

The tables are the contract: a reader or writer that stops honouring a row changes what a
``.bib`` file means, so each row gets its own case. The literals come from the BibLaTeX
manual; the structural cases keep the two directions of one table in step with each other.
"""

from __future__ import annotations

from pathlib import Path

import bibtexparser
import pytest
from pyrefman_bibtex.mapping import (
    BIBTEX_TO_CSL,
    CSL_TO_BIBTEX,
    FIELD_SPECS,
    TYPE_SPECS,
    FieldSpec,
    csl_type,
    to_csl,
)

from pyrefman import ReferenceManager

#: A sample of the manual's entry types, written out so the table cannot drift silently.
KNOWN_TYPES = {
    "article": "article-journal",
    "book": "book",
    "inbook": "chapter",
    "inproceedings": "paper-conference",
    "mastersthesis": "thesis",
    "misc": "article",
    "online": "webpage",
    "patent": "patent",
    "phdthesis": "thesis",
    "software": "software",
    "unpublished": "manuscript",
}


@pytest.mark.parametrize("spelling,csl", sorted(KNOWN_TYPES.items()))
def test_a_known_entry_type_lands_on_its_csl_type(spelling: str, csl: str) -> None:
    assert csl_type(spelling) == (csl, None)


@pytest.mark.parametrize("spelling", sorted(BIBTEX_TO_CSL))
def test_every_spelling_in_the_table_is_answered_without_a_warning(spelling: str) -> None:
    assert csl_type(spelling) == (BIBTEX_TO_CSL[spelling], None)
    assert csl_type(spelling.upper()) == (BIBTEX_TO_CSL[spelling], None)


def test_the_first_row_for_a_spelling_wins_on_import() -> None:
    assert [spec.biblatex for spec in TYPE_SPECS].count("article") == 2
    assert BIBTEX_TO_CSL["article"] == "article-journal"
    assert BIBTEX_TO_CSL["incollection"] == "chapter"
    assert BIBTEX_TO_CSL["conference"] == "paper-conference"


def test_an_unknown_type_falls_back_and_says_so() -> None:
    csl, warning = csl_type("dataset")
    assert (csl, warning is not None) == ("article", True)


@pytest.mark.parametrize("csl,spelling", sorted(CSL_TO_BIBTEX.items()))
def test_every_exported_type_is_written_as_its_spelling(
    tmp_path: Path, csl: str, spelling: str
) -> None:
    manager = ReferenceManager(tmp_path / "library")
    manager.add({"title": "A Work"}, type=csl, key="work")
    written = manager.export_to(tmp_path / "out.bib")

    (entry,) = bibtexparser.parse_file(str(written)).entries
    assert entry.entry_type == spelling


@pytest.mark.parametrize("spec", FIELD_SPECS, ids=lambda spec: spec.csl)
def test_every_field_reads_every_spelling_it_declares(spec: FieldSpec) -> None:
    for spelling in spec.reads or (spec.biblatex,):
        _, fields, _ = to_csl({spelling: "value"}, "article")
        assert fields[spec.csl] == "value"


@pytest.mark.parametrize("spec", FIELD_SPECS, ids=lambda spec: spec.csl)
def test_every_field_is_written_under_the_spelling_it_declares(
    tmp_path: Path, spec: FieldSpec
) -> None:
    manager = ReferenceManager(tmp_path / "library")
    manager.add({"title": "A Work", spec.csl: "value"}, type="book", key="work")
    written = manager.export_to(tmp_path / "out.bib")

    (entry,) = bibtexparser.parse_file(str(written)).entries
    fields = {field.key: str(field.value) for field in entry.fields}
    assert fields[spec.biblatex] == "value"


@pytest.mark.parametrize("spec", FIELD_SPECS, ids=lambda spec: spec.csl)
def test_every_written_field_reads_back_where_it_came_from(tmp_path: Path, spec: FieldSpec) -> None:
    manager = ReferenceManager(tmp_path / "library")
    manager.add({"title": "A Work", spec.csl: "value"}, type="book", key="work")
    written = manager.export_to(tmp_path / "out.bib")

    reader = ReferenceManager(tmp_path / "reader")
    reader.import_from(written)
    (reference,) = reader.repository.all()
    assert reference.title == "A Work"
    assert reference.fields[spec.csl] == "value"


@pytest.mark.parametrize(
    "spec",
    [spec for spec in FIELD_SPECS if len(spec.reads) > 1],
    ids=lambda spec: spec.csl,
)
def test_the_first_spelling_present_wins(spec: FieldSpec) -> None:
    both = {spec.reads[0]: "first", spec.reads[1]: "second"}
    _, fields, _ = to_csl(both, "article")
    assert fields[spec.csl] == "first"
