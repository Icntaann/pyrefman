"""Refer / BibIX import: percent-tagged records from the older bibliographic tools.

No real Refer fixture ships with the workspace, so these records are synthesised from
Zotero's ``ReferBibIX.js`` translator (``fieldMap``, ``typeMap`` and ``inputTypeMap``) and
kept to the tags the importer claims.
"""

from __future__ import annotations

from pathlib import Path

from tagged_support import refer_manager_at, write

REFER = """\
%0 Journal Article
%A Calvino, Italo
%A 余敏
%T Usynlige byer
%J Journal of Modern Information
%D 2009
%V 29
%N 2
%P 94-98
%R 10.3969/j.issn.1008-0821.2009.02.027
%U https://example.org/periodical/usynlige-byer
%K libraries; reference management
%X A study of reference-management tools.

%0 Book
%A Newman, W. H.
%T Corn
%J Canebrake Agricultural Experiment Station
%D 1891
%V 3
%P 12-18
"""


def test_a_refer_export_maps_its_citation_fields(tmp_path: Path) -> None:
    manager = refer_manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "export.txt", REFER))

    reference = manager.find("Usynlige byer")[0]
    assert reference.type == "article-journal"
    assert reference.fields["author"] == [
        {"family": "Calvino", "given": "Italo"},
        {"family": "余敏"},
    ]
    assert reference.fields["container-title"] == "Journal of Modern Information"
    assert reference.fields["issued"] == {"date-parts": [[2009]]}
    assert reference.fields["volume"] == "29"
    assert reference.fields["issue"] == "2"
    assert reference.fields["page"] == "94-98"
    assert reference.fields["DOI"] == "10.3969/j.issn.1008-0821.2009.02.027"
    assert reference.fields["URL"] == "https://example.org/periodical/usynlige-byer"
    assert reference.fields["keyword"] == "libraries, reference management"
    assert reference.fields["abstract"] == "A study of reference-management tools."
    assert reference.provenance["title"]["source"] == "refer"


def test_two_records_in_one_file_import_separately(tmp_path: Path) -> None:
    manager = refer_manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "export.txt", REFER))

    assert len(report.added) == 2, report.warnings
    assert [reference.title for reference in manager.find("")] == [
        "Usynlige byer",
        "Corn",
    ]
