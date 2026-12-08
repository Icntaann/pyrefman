"""An import enriches every identifier the importer supplied.

The spelling handed to ``add()`` has to be one an installed kind accepts: a DOI stored
as a URL is a DOI, and a bare dblp key needs the prefix its kind requires.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from support import StubImporter

from pyrefman import ReferenceManager
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.resolution import IdentifierKind
from pyrefman.plugins import Registry

URL_DOI = "https://doi.org/10.1234/widgets"
DBLP_KEY = "conf/nips/VaswaniSPUJGKP17"


def url_doi_kind() -> IdentifierKind:
    """A DOI kind that also accepts the ``https://doi.org/`` spelling."""
    pattern = re.compile(r"(?:doi:|https://doi\.org/)?10\.\d{4,9}/\S+", re.IGNORECASE)

    def canonical(candidate: str) -> str:
        return re.sub(r"^(?:doi:|https://doi\.org/)", "", candidate.strip(), flags=re.IGNORECASE)

    return IdentifierKind(scheme="doi", patterns=(pattern,), validate=canonical)


def prefixed_dblp_kind() -> IdentifierKind:
    """A dblp kind that accepts the prefix, not the bare key (the package's rule)."""
    pattern = re.compile(r"dblp:[A-Za-z][A-Za-z0-9_-]*(?:/[^/\s]+){2,}", re.IGNORECASE)

    return IdentifierKind(
        scheme="dblp",
        patterns=(pattern,),
        validate=lambda candidate: candidate.split(":", 1)[1],
    )


@dataclass
class RecordingResolver:
    """Answers one scheme with a fixed title and remembers every value it was asked."""

    name: str
    schemes: tuple[str, ...]
    title: str = "On Widgets"
    seen: list[str] = field(default_factory=list)

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        self.seen.append(identifier)
        return {"title": self.title}, None


def import_one(
    tmp_path: Path, entry: ImportedEntry, *kinds: IdentifierKind
) -> tuple[ReferenceManager, RecordingResolver]:
    resolver = RecordingResolver(name="stub", schemes=tuple(kind.scheme for kind in kinds))
    registry = Registry()
    registry.register("importers", StubImporter(name="stub", extensions=(".txt",), entries=[entry]))
    for kind in kinds:
        registry.register("identifiers", kind)
    registry.register("resolvers", resolver)
    manager = ReferenceManager(tmp_path / "library", registry=registry)
    source = tmp_path / "one.txt"
    source.write_text("", encoding="utf-8")
    manager.import_from(source, enrich=True)
    return manager, resolver


def test_a_doi_stored_as_a_url_is_enriched(tmp_path: Path) -> None:
    entry = ImportedEntry(
        key="widgets", type="article", fields={"title": "On Widgets", "DOI": URL_DOI}
    )

    _, resolver = import_one(tmp_path, entry, url_doi_kind())

    assert resolver.seen == ["10.1234/widgets"]


def test_a_bare_dblp_key_in_custom_identifiers_is_enriched(tmp_path: Path) -> None:
    entry = ImportedEntry(
        key="vaswani",
        type="paper-conference",
        fields={"title": "Attention is All you Need"},
        custom={"identifiers": {"dblp": DBLP_KEY}},
    )

    _, resolver = import_one(tmp_path, entry, prefixed_dblp_kind())

    assert resolver.seen == [DBLP_KEY]
