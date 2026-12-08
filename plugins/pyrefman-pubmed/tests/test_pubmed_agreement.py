"""The resolver and the MEDLINE importer read the same record into the same fields.

``pyrefman-pubmed`` adapts ``pyrefman-medline``'s ``entries_from_text`` instead of
repeating its element-to-field mapping, so this test guards the join: the two packages
must not drift apart on a recorded response body.
"""

from __future__ import annotations

from pathlib import Path

from pyrefman_medline import entries_from_text
from pyrefman_pubmed import PubmedResolver

RECORD = (Path(__file__).parent / "fixtures" / "pubmed-22664220.xml").read_text(encoding="utf-8")


def test_the_resolver_agrees_with_the_medline_importer() -> None:
    entries, _ = entries_from_text(RECORD)
    assert len(entries) == 1

    fields, error = PubmedResolver(fetch=lambda url: (200, RECORD)).resolve("22664220")

    assert error is None
    assert fields is not None
    entry = entries[0]
    assert {
        name: value for name, value in fields.items() if name not in ("type", "custom")
    } == entry.fields
    assert fields["type"] == entry.type
    assert fields["custom"] == entry.custom
