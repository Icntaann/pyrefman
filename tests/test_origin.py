"""Provenance and attachments carry an origin, not a source.

The tests cover the payload and model contract through the public API, plus
storage-contract assertions on the record YAML written to disk.
"""

from __future__ import annotations

import inspect
import shutil
from pathlib import Path

import yaml

from pyrefman import Attachment, Reference, ReferenceManager
from pyrefman.adapters import RECORD_NAME
from pyrefman.core.payload import FieldPayload, reference_from

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
}
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def legacy_library(tmp_path: Path) -> ReferenceManager:
    """A library holding the real legacy record fixture."""
    target = tmp_path / "7f3c1e2a11114c3d" / RECORD_NAME
    target.parent.mkdir(parents=True)
    shutil.copyfile(FIXTURES / "legacy-record.csl.yaml", target)
    return ReferenceManager(tmp_path)


def test_the_public_label_is_named_origin_not_source() -> None:
    for method in (ReferenceManager.add, ReferenceManager.attach, Reference.create):
        parameters = inspect.signature(method).parameters
        assert "origin" in parameters
        assert "source" not in parameters
    assert "field_origins" in inspect.signature(Reference.create).parameters
    assert "field_sources" not in inspect.signature(Reference.create).parameters


def test_add_storage_contract_records_origin_as_provenance(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)

    reference = manager.add(WIDGETS, type="article-journal", key="smith2020", origin="bibtex")

    assert reference is not None
    assert reference.provenance["title"]["origin"] == "bibtex"
    document = yaml.safe_load(next(tmp_path.rglob(RECORD_NAME)).read_text(encoding="utf-8"))
    provenance = document["custom"]["refman"]["provenance"]
    assert provenance["title"]["origin"] == "bibtex"
    assert "source" not in provenance["title"]


def test_attach_storage_contract_records_origin_as_the_attachment_label(
    tmp_path: Path,
) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    paper = tmp_path / "widgets.pdf"
    paper.write_bytes(b"%PDF-1.4 widgets")

    attachment = manager.attach("smith2020", paper, origin="download")

    assert attachment.origin == "download"
    document = yaml.safe_load(next(tmp_path.rglob(RECORD_NAME)).read_text(encoding="utf-8"))
    stored = document["custom"]["refman"]["attachments"][0]
    assert stored["origin"] == "download"
    assert "source" not in stored


def test_a_payload_carries_origin_and_field_origins() -> None:
    payload = FieldPayload(
        fields={"title": "On Widgets", "author": [{"family": "Smith", "given": "Jane"}]},
        origin="pdf",
        field_origins={"title": "pdf-xmp"},
    )

    reference = reference_from(payload, key="smith2020", type="article-journal")

    assert payload.origin == "pdf"
    assert payload.field_origins == {"title": "pdf-xmp"}
    assert reference.provenance["title"]["origin"] == "pdf-xmp"
    assert reference.provenance["author"]["origin"] == "pdf"


def test_reference_create_takes_origin_and_field_origins() -> None:
    reference = Reference.create(
        type="article-journal",
        citation_key="smith2020",
        fields={"title": "On Widgets", "page": "1-10"},
        origin="bibtex",
        field_origins={"page": "crossref"},
    )

    assert reference.provenance["title"]["origin"] == "bibtex"
    assert reference.provenance["page"]["origin"] == "crossref"


def test_an_attachment_carries_origin() -> None:
    attachment = Attachment(
        path="widgets.pdf", sha256="abc", added="2026-01-01T00:00:00+00:00", origin="download"
    )

    assert attachment.origin == "download"


def test_a_merge_decision_records_the_winning_origin(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(
        WIDGETS | {"page": "1-10"}, type="article-journal", key="smith2020", origin="bibtex"
    )
    manager.add(WIDGETS | {"page": "1-12"}, type="article-journal", key="pdf-copy", origin="doi")

    report = manager.last_merge

    assert report is not None
    conflict = next(decision for decision in report.conflicts if decision.name == "page")
    assert conflict.origin == "doi"


def test_a_legacy_record_loads_with_its_origins_intact(tmp_path: Path) -> None:
    manager = legacy_library(tmp_path)

    reference = manager.find("widgets")[0]

    assert reference.provenance["title"] == {
        "origin": "bibtex",
        "at": "2026-01-01T00:00:00+00:00",
    }
    assert reference.provenance["DOI"] == {
        "origin": "doi",
        "scheme": "doi",
        "at": "2026-01-01T00:00:00+00:00",
    }
    assert reference.provenance["page"] == {
        "origin": "manual",
        "at": "2026-01-01T00:00:00+00:00",
    }
    assert [attachment.origin for attachment in reference.attachments] == ["download", "zotero"]
    assert reference.fields["source"] == "Widgets Quarterly"


def test_rewriting_a_legacy_record_storage_contract_writes_origin_and_keeps_the_csl_source_field(
    tmp_path: Path,
) -> None:
    manager = legacy_library(tmp_path)

    manager.rename("smith2020", "smith2020b")

    document = yaml.safe_load(
        (tmp_path / "7f3c1e2a11114c3d_Jane_Smith_2020" / RECORD_NAME).read_text(encoding="utf-8")
    )
    provenance = document["custom"]["refman"]["provenance"]
    assert provenance["title"] == {"origin": "bibtex", "at": "2026-01-01T00:00:00+00:00"}
    assert provenance["DOI"] == {
        "origin": "doi",
        "scheme": "doi",
        "at": "2026-01-01T00:00:00+00:00",
    }
    assert provenance["page"] == {"origin": "manual", "at": "2026-01-01T00:00:00+00:00"}
    attachments = document["custom"]["refman"]["attachments"]
    assert [attachment["origin"] for attachment in attachments] == ["download", "zotero"]
    assert all("source" not in attachment for attachment in attachments)
    assert "source" not in provenance["title"]
    assert "source" not in provenance["page"]
    assert document["source"] == "Widgets Quarterly"
