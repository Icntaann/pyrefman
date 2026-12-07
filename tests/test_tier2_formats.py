"""Four formats share ``.xml``; the file decides which one reads it.

EndNote, MODS, MARCXML and PubMed XML all arrive with the same suffix, so a library that
installs the tier together puts four importers in front of one extension. The root element
names the format, and a suffix that lies is overruled by ``fmt=``.

The plugins are separate distributions, so the module is skipped where they are not
installed; the packaged test runs against all of them.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from support import manager_with, write

from pyrefman import ReferenceManager

pytest.importorskip("pyrefman_endnote")
pytest.importorskip("pyrefman_mods")
pytest.importorskip("pyrefman_medline")
pytest.importorskip("pyrefman_marc")

from pyrefman_endnote import EndnoteImporter
from pyrefman_marc import MarcImporter
from pyrefman_medline import MedlineImporter
from pyrefman_mods import ModsImporter

ENDNOTE = """<xml><records><record><rec-number>1</rec-number>
<ref-type name="Journal Article">17</ref-type>
<titles><title>EndNote Import</title></titles></record></records></xml>"""

MODS = """<modsCollection xmlns="http://www.loc.gov/mods/v3"><mods>
<titleInfo><title>MODS Import</title></titleInfo></mods></modsCollection>"""

PUBMED = """<PubmedArticleSet><PubmedArticle><MedlineCitation><Article>
<ArticleTitle>PubMed Import</ArticleTitle><Journal><JournalIssue><PubDate>
<Year>2020</Year></PubDate></JournalIssue></Journal></Article>
</MedlineCitation></PubmedArticle></PubmedArticleSet>"""

MARC = """<collection xmlns="http://www.loc.gov/MARC21/slim"><record>
<datafield tag="245" ind1="1" ind2="0">
<subfield code="a">MARC Import</subfield></datafield>
</record></collection>"""

#: One document per format, its file name and the title it must produce.
FILES = [
    ("endnote.xml", ENDNOTE, "EndNote Import"),
    ("mods.xml", MODS, "MODS Import"),
    ("pubmed.xml", PUBMED, "PubMed Import"),
    ("marc.xml", MARC, "MARC Import"),
]


def _manager(tmp_path: Path) -> ReferenceManager:
    """A library whose only importers are the four this tier installs."""
    return manager_with(
        tmp_path,
        EndnoteImporter(),
        ModsImporter(),
        MedlineImporter(),
        MarcImporter(),
    )


@pytest.mark.parametrize(("name", "body", "title"), FILES, ids=lambda value: value)
def test_each_xml_root_selects_its_own_format(
    tmp_path: Path, name: str, body: str, title: str
) -> None:
    manager = _manager(tmp_path)

    report = manager.import_from(write(tmp_path, name, body))

    assert report.warnings == []
    assert [reference.title for reference in manager.find(title)] == [title]


def test_a_file_named_for_one_format_is_read_with_fmt(tmp_path: Path) -> None:
    manager = _manager(tmp_path)
    source = write(tmp_path, "export.nbib", MARC)

    report = manager.import_from(source, fmt="marc")

    assert report.warnings == []
    assert [reference.title for reference in manager.find("MARC Import")] == ["MARC Import"]


def test_the_suffix_alone_does_not_read_a_misnamed_file(tmp_path: Path) -> None:
    manager = _manager(tmp_path)
    source = write(tmp_path, "export.nbib", MARC)

    report = manager.import_from(source)

    assert report.total == 0
    assert report.warnings != []
