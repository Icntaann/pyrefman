"""The Reference: identity, citation key and CSL fields."""

from __future__ import annotations

import re
import uuid
from dataclasses import asdict, dataclass, field, replace
from datetime import UTC, datetime
from typing import Any

#: Names a caller may not smuggle in through ``fields``: they carry meaning the
#: model owns, and a record written with forged values would not reload truthfully.
RESERVED = frozenset({"id", "type", "citation-key", "custom"})

#: Keys inside ``custom.refman`` that belong to the model; a plugin may not set them.
MODEL_OWNED = frozenset({"aliases", "attachments", "collections", "provenance"})

#: Schemes whose values name the same work whatever their case. A dblp key is not one of
#: them: dblp generates it with mixed case, and two spellings are two records.
CASE_INSENSITIVE_SCHEMES = frozenset({"arxiv", "doi", "isbn", "pmid"})

#: A citation key becomes a directory name, so it must not carry separators or
#: traversal. Kept narrow on purpose: BibTeX keys are letters, digits and ``:.-_``.
KEY_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")


def validate_key(key: str) -> str:
    """Check that a citation key can safely name a file.

    Parameters
    ----------
    key : str
        The key a caller wants to use, typically family name plus year.

    Returns
    -------
    str
        The key, unchanged, so the call can sit inside an expression.

    Raises
    ------
    ValueError
        If the key is empty, starts with punctuation, or holds anything but letters,
        digits, ``.``, ``:``, ``-`` and ``_``. Such a key could leave the library
        through a path separator or a ``..``.
    """
    if not KEY_PATTERN.match(key):
        raise ValueError(
            f"invalid citation key {key!r}: letters, digits, '.', ':', '-' and '_' only"
        )
    return key


def now() -> str:
    """The current time as an ISO 8601 timestamp in UTC.

    Returns
    -------
    str
        Seconds precision, so two writes within one second compare equal.
    """
    return datetime.now(UTC).isoformat(timespec="seconds")


def _identifier_pair(scheme: str, value: str) -> tuple[str, str]:
    """One identifier as the model compares it: scheme folded, value folded if safe."""
    folded = scheme.lower()
    stripped = value.strip()
    return folded, stripped.lower() if folded in CASE_INSENSITIVE_SCHEMES else stripped


@dataclass(frozen=True)
class Attachment:
    """A file belonging to a reference. Not the reference itself.

    ``managed`` says whether the library copied the file into itself. Only a managed
    file may be moved by ``organize()`` or removed by ``delete()``; an unmanaged one is
    somebody else's file that the record merely points at.

    Attributes
    ----------
    path : str
        Location as stored in the record: relative to the library root for a managed
        file, otherwise whatever the caller gave.
    sha256 : str
        Hex digest of the bytes, taken when the file was attached. This, not the path,
        decides whether two attachments are the same file.
    added : str
        Timestamp of the attach, as :func:`now` writes it.
    origin : str
        Where the file came from: ``"manual"`` for a caller, else the name of the
        importer that found it.
    managed : bool
        Whether the library owns the copy and may move or delete it.
    """

    path: str
    sha256: str
    added: str
    origin: str = "manual"
    managed: bool = False

    @classmethod
    def from_dict(cls, document: dict[str, Any]) -> Attachment:
        """Read an attachment without insisting on an exact key set.

        A record shared with another tool may carry fields we do not know, or lack one
        we expect. Refusing it would cost the whole reference; filling in a blank costs
        an incomplete attachment.

        Parameters
        ----------
        document : dict
            One entry of the stored ``attachments`` list.

        Returns
        -------
        Attachment
            Every known key read, unknown ones dropped, missing ones defaulted.
        """
        return cls(
            path=str(document.get("path", "")),
            sha256=str(document.get("sha256", "")),
            added=str(document.get("added", "")),
            origin=str(document.get("origin", document.get("source", "manual"))),
            managed=bool(document.get("managed", False)),
        )


@dataclass
class Reference:
    """A single bibliographic work.

    ``id`` is the identity and never changes. ``citation_key`` is the human-readable
    alias and may change later, which is why they are separate fields.

    Attributes
    ----------
    id : str
        The identity. Minted by :meth:`create`, carried through merges, never shown to
        a reader.
    type : str
        The CSL item type, such as ``"article-journal"``. Deliberately unchecked
        against a list: CSL grows, and a record from another tool may use a type we do
        not know.
    citation_key : str
        The readable handle. Must satisfy :func:`validate_key`.
    fields : dict
        CSL fields, spelled as CSL spells them. Everything that is not a field lives
        beside this dict, not in it.
    aliases : list of str
        Keys this reference used to answer to. A lookup tries the key, then the aliases.
    attachments : list of Attachment
        Files that belong to the work.
    collections : list of str
        Slash-separated paths of the places this reference is filed in, such as
        ``Konferenzen/2024``. A place in this library, not a fact about the work: filing
        never moves a file, and membership of a parent is not inherited.
    provenance : dict
        Per field, its origin and when it was read, so a merge can prefer a better
        origin and a reader can see why a value is what it is.
    foreign_custom : dict
        Everything other tools left under ``custom`` that is not ours. Kept so a
        rewrite stays lossless for records shared with other applications.
    refman_extra : dict
        Our own extra slots under ``custom.refman`` — identifiers CSL has no field for,
        and whatever a resolver wants remembered. Model-owned keys always win.
    """

    id: str
    type: str
    citation_key: str
    fields: dict[str, Any] = field(default_factory=dict)
    aliases: list[str] = field(default_factory=list)
    attachments: list[Attachment] = field(default_factory=list)
    collections: list[str] = field(default_factory=list)
    provenance: dict[str, dict[str, str]] = field(default_factory=dict)
    foreign_custom: dict[str, Any] = field(default_factory=dict)
    refman_extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def create(
        cls,
        *,
        type: str,
        citation_key: str,
        fields: dict[str, Any],
        origin: str = "manual",
        field_origins: dict[str, str] | None = None,
    ) -> Reference:
        """Mint a new reference.

        Parameters
        ----------
        type : str
            CSL item type.
        citation_key : str
            The key to start with. Uniqueness is the caller's business: the library
            adjusts the key before it writes.
        fields : dict
            CSL fields. Reserved names are dropped rather than raised about, because an
            importer may hand over everything it read.
        origin : str, default: "manual"
            Recorded as the provenance origin of every accepted field.
        field_origins : dict, optional
            Per field overrides of ``origin``, for an importer that read each field
            somewhere else.

        Returns
        -------
        Reference
            With a fresh :attr:`id` and a provenance entry per field.
        """
        accepted = {name: value for name, value in fields.items() if name not in RESERVED}
        reference = cls(id=str(uuid.uuid4()), type=type, citation_key=citation_key, fields=accepted)
        overrides = field_origins or {}
        for name in accepted:
            reference.provenance[name] = {"origin": overrides.get(name, origin), "at": now()}
        return reference

    def identifiers(self) -> list[tuple[str, str]]:
        """Every identifier this reference carries, CSL fields and our extras alike.

        Returns
        -------
        list of tuple of (str, str)
            Scheme and value, with the scheme lower-cased. The value is lower-cased too
            for a scheme whose values are case-insensitive (DOI, arXiv, ISBN, PMID) and
            kept as stored otherwise, because a dblp key is case-sensitive. Empty values
            are left out, so every pair is worth comparing.
        """
        found: list[tuple[str, str]] = []
        for name in ("DOI", "ISBN", "arXiv"):
            value = self.fields.get(name)
            if isinstance(value, str) and value.strip():
                found.append(_identifier_pair(name, value))
        extra = self.refman_extra.get("identifiers")
        if isinstance(extra, dict):
            for name, value in extra.items():
                if isinstance(value, str) and value.strip():
                    found.append(_identifier_pair(str(name), value))
        return found

    # --- keys ----------------------------------------------------------------
    def all_keys(self) -> list[str]:
        """The current citation key followed by every alias.

        Returns
        -------
        list of str
            In lookup order, not checked for duplicates.
        """
        return [self.citation_key, *self.aliases]

    def with_key(self, new_key: str) -> Reference:
        """A copy carrying ``new_key``, with the previous key kept as an alias.

        Returns a new object rather than mutating: the caller can write the record
        before the index learns about it, so a failed write leaves the index stale
        instead of the data.

        Parameters
        ----------
        new_key : str
            The key to carry from now on.

        Returns
        -------
        Reference
            A copy. The previous key becomes an alias, and ``new_key`` is removed from
            the aliases so it cannot answer twice.

        Raises
        ------
        ValueError
            If ``new_key`` is not a valid citation key.
        """
        validate_key(new_key)
        if new_key == self.citation_key:
            return replace(self, aliases=list(self.aliases))
        aliases = [alias for alias in self.aliases if alias != new_key]
        if self.citation_key:
            aliases.append(self.citation_key)
        return replace(self, citation_key=new_key, aliases=aliases)

    # --- CSL serialisation ---------------------------------------------------
    def to_csl(self) -> dict[str, Any]:
        """Write the reference as a CSL-JSON item.

        Returns
        -------
        dict
            The fields, then the identity, then ``custom``. The order matters:
            identity comes last among the flat keys so no field can shadow it, and the
            model's own ``custom.refman`` block comes last inside ``custom`` so a
            plugin cannot forge it.
        """
        document: dict[str, Any] = dict(self.fields)
        # Written last, so a field of the same name can never shadow the identity.
        document["id"] = self.id
        document["type"] = self.type
        document["citation-key"] = self.citation_key
        custom = dict(self.foreign_custom)
        ours = dict(self.refman_extra)
        # Written last, so the model's own bookkeeping cannot be forged by a plugin.
        ours.update(
            {
                "aliases": self.aliases,
                "attachments": [asdict(attachment) for attachment in self.attachments],
                "collections": self.collections,
                "provenance": self.provenance,
            }
        )
        custom["refman"] = ours
        document["custom"] = custom
        return document

    @classmethod
    def from_csl(cls, document: dict[str, Any]) -> Reference:
        """Read a CSL-JSON item back into a reference.

        Parameters
        ----------
        document : dict
            One item, as :meth:`to_csl` writes it or as another tool wrote it.

        Returns
        -------
        Reference
            Keys this model does not know stay as fields, unknown ``custom`` keys are
            kept for a lossless rewrite, and anything missing is defaulted rather than
            refused.

        Raises
        ------
        KeyError
            If the document carries no ``id``: without identity it cannot be stored.
        """
        custom = dict(document.get("custom") or {})
        ours = dict(custom.pop("refman", {}))
        extra = {name: value for name, value in ours.items() if name not in MODEL_OWNED}
        return cls(
            id=str(document["id"]),
            type=str(document["type"]),
            citation_key=str(document.get("citation-key", "")),
            fields={name: value for name, value in document.items() if name not in RESERVED},
            aliases=list(ours.get("aliases", [])),
            attachments=[
                Attachment.from_dict(attachment) for attachment in ours.get("attachments", [])
            ],
            collections=[str(path) for path in ours.get("collections", [])],
            provenance=_normalised_provenance(ours.get("provenance", {})),
            foreign_custom=custom,
            refman_extra=extra,
        )

    # --- convenience ---------------------------------------------------------
    @property
    def title(self) -> str:
        """The title, or an empty string when the record has none.

        Returns
        -------
        str
            The raw title as stored. Never ``None``, so callers need no guard.
        """
        return str(self.fields.get("title", ""))

    @property
    def year(self) -> str:
        """The year of ``issued``, or an empty string when it is missing or open-ended.

        Returns
        -------
        str
            The first date part as text, so a year range or a partial date still
            yields the year the record claims.
        """
        parts = (self.fields.get("issued") or {}).get("date-parts") or [[]]
        first = parts[0][0] if parts and parts[0] else None
        return str(first) if first else ""

    def authors(self) -> list[str]:
        """The author family names, in the order the record lists them.

        Returns
        -------
        list of str
            One name per author. A corporate author contributes its ``literal``; an
            entry with neither family nor literal is dropped rather than shown blank.
        """
        names = []
        for name in self.fields.get("author") or []:
            if isinstance(name, dict):
                names.append(str(name.get("family") or name.get("literal") or ""))
        return [name for name in names if name]


def _normalised_provenance(raw: Any) -> dict[str, dict[str, str]]:
    """Read provenance entries under the ``origin`` key, accepting a legacy ``source``.

    An entry carrying both keeps ``origin`` and drops the legacy key, so a rewritten
    record stores only ``origin``. Other keys such as ``at`` and ``scheme`` stay as read.
    """
    if not isinstance(raw, dict):
        return {}
    provenance: dict[str, dict[str, str]] = {}
    for name, entry in raw.items():
        if not isinstance(entry, dict):
            provenance[str(name)] = entry
            continue
        normalised = dict(entry)
        if "source" in normalised:
            normalised.setdefault("origin", normalised["source"])
            del normalised["source"]
        provenance[str(name)] = normalised
    return provenance
