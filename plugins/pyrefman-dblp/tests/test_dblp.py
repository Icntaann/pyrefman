"""DBLP keys and records become the values pyrefman can use."""

from __future__ import annotations

import urllib.error
from pathlib import Path

import pytest
from pyrefman_dblp import DblpResolver, dblp_kind, to_csl

from pyrefman import ReferenceManager
from pyrefman.core.resolution import Identifier, find_identifiers
from pyrefman.plugins import Registry

DATA = Path(__file__).parent / "data"
KEY = "conf/nips/VaswaniSPUJGKP17"


def recorded(name: str) -> str:
    """The recorded DBLP document, as the Wayback Machine kept it."""
    return (DATA / name).read_text(encoding="ascii")


def registry() -> Registry:
    """A registry with only the DBLP kind, so nothing else claims the value."""
    built = Registry()
    built.register("identifiers", dblp_kind())
    return built


def test_the_prefixed_and_url_spellings_parse_to_one_canonical_key() -> None:
    prefixed = Identifier.parse(f"dblp:{KEY}", registry=registry())
    url = Identifier.parse(f"dblp.org/rec/{KEY}", registry=registry())

    assert prefixed is not None
    assert prefixed == url
    assert prefixed.scheme == "dblp"
    assert prefixed.value == KEY


@pytest.mark.parametrize(
    "spelling",
    [
        f"dblp:{KEY}",
        f"DBLP:{KEY}",
        f"dblp.org/rec/{KEY}",
        f"https://dblp.org/rec/{KEY}",
        f"http://dblp.org/rec/{KEY}",
        f"https://www.dblp.org/rec/{KEY}",
        f"https://dblp.org/rec/{KEY}.html",
        f"https://dblp.org/rec/{KEY}.xml",
    ],
)
def test_every_accepted_spelling_names_the_same_canonical_key(spelling: str) -> None:
    assert Identifier.parse(spelling, registry=registry()) == Identifier(scheme="dblp", value=KEY)


def test_the_key_is_never_lower_cased() -> None:
    parsed = Identifier.parse(f"https://dblp.org/rec/{KEY}.html", registry=registry())

    assert parsed is not None
    assert parsed.value == KEY
    assert parsed.value != KEY.lower()


@pytest.mark.parametrize(
    "not_a_key",
    [
        KEY,
        "https://example.org/rec/conf/nips/X17",
        "dblp:not-a-key",
        "doi:10.1234/Widgets",
        "arXiv:2101.00001",
    ],
)
def test_a_value_that_is_not_a_dblp_key_is_not_claimed(not_a_key: str) -> None:
    assert Identifier.parse(not_a_key, registry=registry()) is None


@pytest.mark.parametrize(
    "prose",
    [
        "The read/write/execute bits",
        "src/pyrefman/ports.py",
    ],
)
def test_a_slash_string_in_prose_is_not_a_dblp_key(prose: str) -> None:
    assert find_identifiers(prose, registry=registry()) == []


# --- the record document -----------------------------------------------------


def test_a_conference_record_becomes_csl_fields() -> None:
    fields = to_csl(recorded("vaswani.xml"))

    assert fields["title"] == "Attention is All you Need"
    assert len(fields["author"]) == 8
    assert fields["author"][0] == {"literal": "Ashish Vaswani"}
    assert fields["container-title"] == "NIPS"
    assert fields["issued"] == {"date-parts": [[2017]]}
    assert fields["type"] == "paper-conference"
    assert fields["URL"] == f"https://dblp.org/rec/{KEY}"
    assert "DOI" not in fields, "the record carries no DOI"
    assert fields["custom"] == {"identifiers": {"dblp": KEY}}


def test_a_journal_record_keeps_volume_issue_pages_and_doi() -> None:
    fields = to_csl(recorded("knuth.xml"))

    assert fields["title"] == "Computer Programming as an Art"
    assert fields["author"] == [{"literal": "Donald E. Knuth"}]
    assert fields["container-title"] == "Commun. ACM"
    assert fields["issued"] == {"date-parts": [[1974]]}
    assert fields["type"] == "article-journal"
    assert fields["DOI"] == "10.1145/361604.361612"
    assert fields["volume"] == "17"
    assert fields["issue"] == "12"
    assert fields["page"] == "667-673"
    assert fields["URL"] == "https://dblp.org/rec/journals/cacm/Knuth74"


def test_a_structured_author_keeps_its_given_and_family_name() -> None:
    document = (
        '<dblp><inproceedings key="conf/nips/Knuth17">'
        "<author><given>Donald E.</given><family>Knuth</family></author>"
        "<title>A Paper.</title>"
        "</inproceedings></dblp>"
    )

    assert to_csl(document)["author"] == [{"family": "Knuth", "given": "Donald E."}]


# --- the resolver ------------------------------------------------------------


def test_the_resolver_returns_the_fields_of_a_record() -> None:
    fields, error = DblpResolver(fetch=lambda key: recorded("vaswani.xml")).resolve(KEY)

    assert error is None
    assert fields is not None
    assert fields["title"] == "Attention is All you Need"


def test_an_unknown_key_is_a_reason_naming_the_identifier() -> None:
    def fetch(key: str) -> str:
        raise LookupError(f"DBLP has no entry for {key!r}")

    fields, error = DblpResolver(fetch=fetch).resolve("conf/nope/X00")

    assert fields is None
    assert "conf/nope/X00" in (error or "")


def test_a_missing_record_is_a_reason_naming_the_identifier() -> None:
    def fetch(key: str) -> str:
        raise urllib.error.HTTPError(
            f"https://dblp.org/rec/{key}.xml", 404, "Not Found", None, None
        )

    fields, error = DblpResolver(fetch=fetch).resolve("journals/nope/X74")

    assert fields is None
    assert "journals/nope/X74" in (error or "")


def test_an_http_status_is_reported() -> None:
    def fetch(key: str) -> str:
        raise urllib.error.HTTPError(
            f"https://dblp.org/rec/{key}.xml", 503, "Service Unavailable", None, None
        )

    fields, error = DblpResolver(fetch=fetch).resolve(KEY)

    assert fields is None
    assert "503" in (error or "")


def test_a_document_that_is_not_a_record_is_a_reason() -> None:
    fields, error = DblpResolver(fetch=lambda key: "<html>challenge</html>").resolve(KEY)

    assert fields is None
    assert "unexpected" in (error or "")


# --- through the public API --------------------------------------------------


def test_the_plugin_creates_a_reference_through_the_api(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", dblp_kind())
    registry.register("resolvers", DblpResolver(fetch=lambda key: recorded("knuth.xml")))
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    reference = manager.add(identifier="https://dblp.org/rec/journals/cacm/Knuth74.html")

    assert reference is not None
    assert reference.title == "Computer Programming as an Art"
    assert reference.refman_extra["identifiers"] == {"dblp": "journals/cacm/Knuth74"}
    assert reference.provenance["title"]["source"] == "dblp"


def test_two_spellings_fold_into_one_reference(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", dblp_kind())
    registry.register("resolvers", DblpResolver(fetch=lambda key: recorded("vaswani.xml")))
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    first = manager.add(identifier=f"dblp:{KEY}")
    second = manager.add(identifier=f"https://dblp.org/rec/{KEY}.html")

    assert first is not None and second is not None
    assert second.id == first.id
