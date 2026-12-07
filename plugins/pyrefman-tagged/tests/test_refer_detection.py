"""Refer detection at the façade: its prefix outranks EndNote's ``%0`` regex.

EndNote's tagged reader declares a line-start ``%0`` regex. A Refer file also opens with
``%0`` in most exports, so the two only stay apart because Refer's literal ``%0 `` prefix
outranks every regex. The first test makes EndNote claim ``.txt`` as well, which it does not
do in the shipped plugin, to prove the ranking rather than the suffix.
"""

from __future__ import annotations

import re
from pathlib import Path

from pyrefman_endnote import EndnoteImporter
from pyrefman_tagged import ReferImporter
from tagged_support import write

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry

REFER = """\
%0 Journal Article
%A Calvino, Italo
%T Usynlige byer
%J Journal of Modern Information
%D 2009
%V 29
%N 2
%P 94-98
%R 10.3969/j.issn.1008-0821.2009.02.027
%U https://example.org/periodical/usynlige-byer
"""

TITLE_FIRST = """\
%T Corn
%A Newman, W. H.
%D 1891
"""


class TextEndnoteImporter(EndnoteImporter):
    """EndNote's tagged reader claiming ``.txt``, so it competes with Refer for the file."""

    extensions = (".txt",)

    def load(self, path: Path) -> tuple[list[object], list[str]]:
        """Fail loudly: a Refer file must not be read by this importer."""
        raise AssertionError(f"{path.name} should have been read by the Refer importer")


def test_a_refer_file_reaches_refer_not_endnote_when_both_claim_txt(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("importers", TextEndnoteImporter())
    registry.register("importers", ReferImporter())
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    report = manager.import_from(write(tmp_path / "export.txt", REFER))

    assert len(report.added) == 1, report.warnings
    reference = manager.find("Usynlige byer")[0]
    assert reference.provenance["title"]["source"] == "refer"


def test_a_refer_file_that_opens_with_another_tag_is_claimed_by_the_regex(
    tmp_path: Path,
) -> None:
    registry = Registry()
    registry.register("importers", TextEndnoteImporter())
    registry.register("importers", ReferImporter())
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    report = manager.import_from(write(tmp_path / "export.txt", TITLE_FIRST))

    assert len(report.added) == 1, report.warnings
    assert manager.find("Corn")[0].provenance["title"]["source"] == "refer"


def test_endnote_still_reads_its_own_percent_tagged_file(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("importers", EndnoteImporter())
    registry.register("importers", ReferImporter())
    manager = ReferenceManager(tmp_path / "library", registry=registry)
    path = tmp_path / "export.enw"
    path.write_text("%0 Book\n%T An EndNote record\n%A Doe, Jane\n", encoding="utf-8")

    report = manager.import_from(path)

    assert len(report.added) == 1, report.warnings
    assert manager.find("An EndNote record")[0].provenance["title"]["source"] == "endnote"


def test_the_signatures_claim_refer_by_prefix_before_regex() -> None:
    importer = ReferImporter()

    assert importer.name == "refer"
    assert importer.extensions == (".txt",)
    signatures = {signature.kind: signature.value for signature in importer.signatures}
    assert signatures["prefix"] == "%0 "
    assert re.search(signatures["regex"], "%T A title\n%A Doe, Jane\n") is not None
    assert re.search(signatures["regex"], " %0 Book\n") is None, (
        "the fallback still anchors at the line start"
    )
