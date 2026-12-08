"""A PubMed record becomes CSL; every failure comes back as a reason, not an exception."""

from __future__ import annotations

import urllib.error
from pathlib import Path
from typing import Any

import pytest
from pyrefman_pubmed import PubmedKind, PubmedResolver

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry

RECORD = (Path(__file__).parent / "fixtures" / "pubmed-22664220.xml").read_text(encoding="utf-8")

EMPTY = """\
<?xml version="1.0" ?>
<!DOCTYPE PubmedArticleSet PUBLIC "-//NLM//DTD PubMedArticle, 1st January 2025//EN" \
"https://dtd.nlm.nih.gov/ncbi/pubmed/out/pubmed_250101.dtd">
<PubmedArticleSet></PubmedArticleSet>
"""

REFUSED = """\
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE eEfetchResult PUBLIC "-//NLM//DTD efetch 20131226//EN" \
"https://dtd.nlm.nih.gov/eutils/dtd/20131226/efetch.dtd">
<eFetchResult>
\t<ERROR>ID list is empty! Possibly it has no correct IDs.</ERROR>
</eFetchResult>
"""

RATE_LIMITED = '{"error":"API rate limit exceeded","count":"4","limit":"3"}'


def fake_fetch(body: str = RECORD, *, status: int = 200, error: Exception | None = None):
    def fetch(url: str) -> tuple[int, str]:
        if error is not None:
            raise error
        return status, body

    return fetch


def resolver(body: str = RECORD, *, status: int = 200) -> PubmedResolver:
    return PubmedResolver(fetch=fake_fetch(body, status=status))


# --- the record ----------------------------------------------------------------


def test_a_record_becomes_csl_fields() -> None:
    fields, error = resolver().resolve("22664220")

    assert error is None
    assert fields is not None
    assert fields["title"] == (
        "The INs and OUTs of pattern recognition receptors at the cell surface."
    )
    assert fields["container-title"] == "Current opinion in plant biology"
    assert fields["container-title-short"] == "Curr Opin Plant Biol"
    assert fields["volume"] == "15"
    assert fields["issue"] == "4"
    assert fields["page"] == "367-74", "MedlinePgn, the form the importer prefers"
    assert fields["issued"] == {"date-parts": [[2012, 8]]}
    assert fields["DOI"] == "10.1016/j.pbi.2012.05.004"
    assert fields["type"] == "article-journal"


def test_the_authors_keep_their_family_and_given_names() -> None:
    fields, _ = resolver().resolve("22664220")

    assert fields is not None
    assert fields["author"] == [
        {"family": "Beck", "given": "Martina"},
        {"family": "Heard", "given": "William"},
        {"family": "Mbengue", "given": "Malick"},
        {"family": "Robatzek", "given": "Silke"},
    ]


def test_the_pmid_travels_in_the_records_own_slot() -> None:
    fields, _ = resolver().resolve("22664220")

    assert fields is not None
    assert fields["custom"] == {"identifiers": {"pmid": "22664220"}}


def test_the_request_names_the_pmid_and_asks_for_xml() -> None:
    seen: list[str] = []

    def fetch(url: str) -> tuple[int, str]:
        seen.append(url)
        return 200, RECORD

    PubmedResolver(fetch=fetch).resolve("22664220")

    assert len(seen) == 1
    assert "efetch.fcgi" in seen[0]
    assert "db=pubmed" in seen[0]
    assert "id=22664220" in seen[0]
    assert "retmode=xml" in seen[0]


# --- the ways a lookup fails ---------------------------------------------------


def test_an_unknown_pmid_is_an_error_naming_the_identifier() -> None:
    fields, error = resolver(EMPTY).resolve("999999999")

    assert fields is None
    assert "999999999" in (error or "")
    assert "no record" in (error or "")


def test_a_refused_id_reports_the_services_own_sentence() -> None:
    fields, error = resolver(REFUSED, status=400).resolve("abc")

    assert fields is None
    assert "abc" in (error or "")
    assert "ID list is empty" in (error or "")


def test_a_rate_limit_is_a_reason_not_an_exception() -> None:
    fields, error = resolver(RATE_LIMITED, status=429).resolve("22664220")

    assert fields is None
    assert "22664220" in (error or "")
    assert "rate limit" in (error or "")


def test_an_unreachable_service_is_a_reason_not_an_exception() -> None:
    fetch = fake_fetch(error=urllib.error.URLError("offline"))

    fields, error = PubmedResolver(fetch=fetch).resolve("22664220")

    assert fields is None
    assert "unreachable" in (error or "")


def test_a_malformed_body_is_a_reason_not_an_exception() -> None:
    fields, error = resolver("<PubmedArticleSet>").resolve("22664220")

    assert fields is None
    assert "unusable" in (error or "")


# --- through the library -------------------------------------------------------


def manager_at(tmp_path: Path, body: str = RECORD) -> ReferenceManager:
    registry = Registry()
    registry.register("identifiers", PubmedKind())
    registry.register("resolvers", PubmedResolver(fetch=fake_fetch(body)))
    return ReferenceManager(tmp_path / "library", registry=registry)


def test_the_plugin_creates_a_reference_from_a_pmid(tmp_path: Path) -> None:
    manager = manager_at(tmp_path)

    reference = manager.add(identifier="pmid:22664220")

    assert reference is not None
    assert reference.title == (
        "The INs and OUTs of pattern recognition receptors at the cell surface."
    )
    assert reference.type == "article-journal"
    assert reference.provenance["title"]["source"] == "pubmed"
    assert ("pmid", "22664220") in reference.identifiers()


def test_the_plugin_creates_the_same_reference_from_a_pubmed_url(tmp_path: Path) -> None:
    manager = manager_at(tmp_path)

    reference = manager.add(identifier="https://pubmed.ncbi.nlm.nih.gov/22664220/")

    assert reference is not None
    assert ("pmid", "22664220") in reference.identifiers()


@pytest.mark.parametrize("text", ["12345", "22664220"])
def test_a_bare_number_claims_no_identifier(tmp_path: Path, text: str) -> None:
    manager = manager_at(tmp_path)

    assert manager.add(identifier=text) is None
    assert manager.last_resolution is not None
    assert "unknown identifier" in (manager.last_resolution.error or "")


def test_an_unknown_pmid_creates_nothing(tmp_path: Path) -> None:
    manager = manager_at(tmp_path, EMPTY)

    assert manager.add(identifier="pmid:999999999") is None
    assert manager.find("999999999") == []


# --- the entry points ----------------------------------------------------------


def entry_points(group: str) -> dict[str, Any]:
    from importlib.metadata import entry_points as installed

    return {entry.name: entry for entry in installed(group=group)}


def test_both_entry_points_load() -> None:
    kind = entry_points("pyrefman.identifiers")["pubmed"].load()()
    resolver_entry = entry_points("pyrefman.resolvers")["pubmed"].load()()

    assert kind.scheme == "pmid"
    assert resolver_entry.name == "pubmed"
    assert resolver_entry.schemes == ("pmid",)
