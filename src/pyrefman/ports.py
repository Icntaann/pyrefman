"""Ports: the contracts the core depends on, implemented by adapters and plugins."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from .core.conformance import SearchStatus
from .core.importing import ImportedEntry, SourceReading
from .core.model import Reference
from .core.query import Query
from .core.reconcile import ReconcileReport


@runtime_checkable
class Importer(Protocol):
    """Reads one file format into entries the core can take.

    An importer reads a file and returns what it found. It never writes to the
    library, never touches the network and never raises for a broken file: a file
    that cannot be understood is reported, because one bad file must not stop an
    import of many.

    Attributes
    ----------
    name : str
        Recorded as the provenance origin of the fields it produces, unless an entry
        names an origin per field.
    extensions : tuple of str
        Suffixes this importer answers for, such as ``(".pdf",)``.

    Notes
    -----
    An importer may also declare how its format is recognised. These are optional
    capabilities, read structurally and never required by this port:

    ``signatures``
        A tuple of :class:`Signature <pyrefman.core.selection.Signature>` values: a
        literal prefix, an anchored regex or an XML root element name.
    ``sniff``
        A callable ``sniff(head: str) -> bool`` for formats that cannot be written down
        as a signature. It receives the decoded head of the file and answers whether the
        importer recognises it. It is asked only when no candidate's signature matched,
        and a raise means "did not match": the note reaches the import report and the
        next candidate is tried.
    ``priority``
        An integer tie-breaker among equally specific signatures; lower wins. Absent
        means ``0``.
    ``registry``
        A writable attribute holding the :class:`Registry <pyrefman.plugins.Registry>`
        to consult. The manager hands its own registry to the importer before
        ``load``, so an importer that recognises identifiers scans with exactly the
        kinds the installation resolves with. Absent means the importer needs none.

    An importer that declares none of them keeps working: a unique extension selects
    it without the file being opened.
    """

    name: str
    extensions: tuple[str, ...]

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Read one file.

        Parameters
        ----------
        path : pathlib.Path
            The file to read. It is opened read-only.

        Returns
        -------
        entries : list of ImportedEntry
            One entry per record found. An empty list means the file held nothing
            usable.
        warnings : list of str
            Human-readable reasons for what was skipped or guessed. Empty when
            everything was understood.
        """

        ...


@runtime_checkable
class Source(Protocol):
    """A library outside pyrefman, read whole rather than one file at a time.

    A Source is not an :class:`Importer`: one read returns many records, each with the
    files that belong to it, and the library may hold items that have no bibliography.
    The core takes what a Source returns through the ordinary accept path, so duplicate
    detection, merge, keys and the import report behave as for any other import.

    A Source reads the other library and never writes to it. It reports what it could
    not read instead of raising for one item, because one unreadable item must not cost
    the whole library. Raising is reserved for a library that cannot be read at all; an
    import then leaves nothing half-written behind.

    Attributes
    ----------
    name : str
        The name ``import_source`` asks for.

    Notes
    -----
    A Source says where bytes are, not where they should end up. The library copies a
    managed file into itself and records an unmanaged one where it lies, using the same
    rules as :meth:`ReferenceManager.attach <pyrefman.ReferenceManager.attach>`: the
    digest decides whether the same bytes are attached twice, the layout names the
    destination, and a collision is broken rather than overwritten.

    Collections travel beside the payload, in ``SourceRecord.collections``, never inside
    ``FieldPayload.custom``: a Collection is model-owned, so a Source may file a record
    while a file or a resolver payload still cannot.
    """

    name: str

    def read(self) -> SourceReading:
        """Read the whole library.

        A Source returns its reading whole rather than yielding records as it goes: the
        core holds the value before it writes anything, so a Source that raises costs the
        import and leaves no record and no attachment behind (ADR-0016).

        Returns
        -------
        SourceReading
            The records the library held, in the order it lists them, and the warnings
            that belong to no single record. An empty reading means the library held
            nothing importable. A warning about one record travels on that record's
            ``warnings``; the core prefixes it with the key the record was accepted
            under.
        """

        ...


@runtime_checkable
class Resolver(Protocol):
    """Turns an identifier into CSL fields.

    A resolver that cannot answer returns an error string instead of raising: an
    unresolvable identifier is normal, not exceptional. Fields may carry a
    ``custom`` dict for identifiers CSL has no field of its own for, such as an
    arXiv id. The model keeps its own keys under that name and reports anything it
    had to ignore.

    Attributes
    ----------
    name : str
        Recorded as the provenance origin of the fields it returns.
    schemes : tuple of str
        Identifier schemes it accepts, such as ``("doi",)``. The library picks a
        resolver by scheme, not by name.

    Notes
    -----
    A resolver may declare one optional capability, read structurally and never
    required by this port:

    ``priority``
        An integer preference among the resolvers that claim one scheme; lower wins.
        Absent means ``0``. The library asks the best priority first and falls back to
        the next candidate when it returns no fields, so a general resolver can stand
        behind a more specific one. Equal priorities keep registration order.
    """

    name: str
    schemes: tuple[str, ...]

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        """Look one identifier up.

        Parameters
        ----------
        identifier : str
            The bare identifier, without its scheme prefix.

        Returns
        -------
        fields : dict or None
            CSL fields, optionally including a ``custom`` payload. ``None`` when the
            lookup failed.
        error : str or None
            Why the lookup failed, for the caller to report. ``None`` on success.
        """

        ...


class Repository(Protocol):
    """Where records live.

    The core never assumes a file layout: everything to do with storage goes through
    this port. A question a repository cannot answer yields ``None`` or an empty
    collection rather than an exception.

    Notes
    -----
    A repository is the only thing that knows where bytes live. The core never turns a
    reference into a path, so a database-backed or remote store fits behind the same
    interface.

    A store that keeps a derived index may also implement ``SearchStatusProvider``, which
    is how ``check()`` learns what answers a query without assuming a store keeps one.
    """

    def save(self, reference: Reference) -> None:
        """Store a reference, replacing what is stored under the same identity.

        Parameters
        ----------
        reference : Reference
            The record to write. The whole record is written, not a patch.
        """

        ...

    def all(self) -> list[Reference]:
        """Return every stored reference.

        Returns
        -------
        list of Reference
            In no particular order. A record that cannot be read is reported by
            :meth:`reconcile`, not raised here.
        """

        ...

    def get(self, reference_id: str) -> Reference | None:
        """Return one reference by identity.

        Parameters
        ----------
        reference_id : str
            The identity, as :attr:`Reference.id` holds it.

        Returns
        -------
        Reference or None
            ``None`` when no record carries that identity.
        """

        ...

    def delete(self, reference: Reference) -> None:
        """Remove a reference.

        Parameters
        ----------
        reference : Reference
            The record to remove. Removing what was never stored is not an error, so a
            caller can delete twice without checking first.
        """

        ...

    def find_by_key(self, key: str) -> Reference | None:
        """Return the reference a citation key or alias names.

        Parameters
        ----------
        key : str
            A current key or an alias.

        Returns
        -------
        Reference or None
            ``None`` when no reference answers to that key.
        """

        ...

    def keys(self) -> set[str]:
        """Return every key and alias in use.

        Returns
        -------
        set of str
            So a new key can be derived without colliding.
        """

        ...

    def reconcile(self) -> ReconcileReport:
        """Report where the stored records and this repository disagree.

        Returns
        -------
        ReconcileReport
            What is missing, changed, adopted or orphaned. Nothing is deleted on the
            strength of it.
        """

        ...


@runtime_checkable
class Searcher(Protocol):
    """Narrows which references a query is evaluated against.

    A Searcher is an accelerator, not an answer: it may return too many references and
    must never return too few, because the core never sees a reference it was not given.
    The scan over every stored record is the reference implementation; an index is an
    optimisation in front of it (ADR-0020).

    Notes
    -----
    The core hands the searcher the same :class:`Query <pyrefman.core.query.Query>` value
    it evaluates. Whatever comes back is passed through ``matches`` and ordered by
    ``rank``, so neither the searcher's filter nor its order can change the answer — only
    how much there is to evaluate.
    """

    def candidates(self, query: Query) -> list[Reference]:
        """Return a superset of the references that may match a query.

        Parameters
        ----------
        query : Query
            The question the core will evaluate.

        Returns
        -------
        list of Reference
            References to consider, in any order. Omitting one the core would have
            matched is the one mistake this port does not allow.
        """

        ...


@runtime_checkable
class SearchStatusProvider(Protocol):
    """A repository that can say what answers a query, and whether it is current.

    Optional in the way ``Organizer`` is: a store that keeps no derived search text simply
    does not implement it, and ``check()`` then reports no search status at all rather than
    guessing one.

    Notes
    -----
    The core asks for this capability with ``isinstance`` and never requires it, so an
    existing repository keeps working as it is.
    """

    def search_status(self) -> SearchStatus:
        """Report what answers a query and whether what it reads is up to date.

        Returns
        -------
        SearchStatus
            ``mode`` names what answers — the scan, the stored text or an index over it —
            ``current`` says whether that is up to date, and ``problem`` says why not.
        """

        ...


@runtime_checkable
class Exporter(Protocol):
    """Writes references out in a foreign file format.

    The mirror image of :class:`Importer`, and a plugin for the same reason: the core
    knows no format, so the format that leaves the library is whatever answered under
    that name in the registry. An exporter writes the file it was asked for and reports
    what it wrote; it never changes the records it was handed.

    Attributes
    ----------
    name : str
        The format name ``export_to`` asks for, such as ``"bibtex"``.
    extensions : tuple of str
        Suffixes this exporter usually writes, such as ``(".bib",)``.
    """

    name: str
    extensions: tuple[str, ...]

    def write(self, references: list[Reference], path: Path) -> Path:
        """Write references to a file.

        Parameters
        ----------
        references : list of Reference
            The records to write, in the order the library listed them.
        path : pathlib.Path
            The file to write. Overwritten if it exists.

        Returns
        -------
        pathlib.Path
            The file that was written, so a caller can chain or assert on it.
        """

        ...


@runtime_checkable
class Organizer(Protocol):
    """A repository whose records sit in files that can be moved.

    Kept apart from ``Repository`` on purpose: a remote or database-backed
    repository has no paths to hand out, so it simply does not implement this.

    Notes
    -----
    An adapter that can move its records implements this on top of ``Repository``; the
    core asks for it with ``isinstance`` and does nothing when it is absent.
    """

    def organize(self, reference: Reference) -> tuple[Path, Path] | None:
        """Move one record onto the current layout.

        Parameters
        ----------
        reference : Reference
            The record to place. Nothing happens if it already sits where the layout
            says it belongs.

        Returns
        -------
        move : tuple of (pathlib.Path, pathlib.Path) or None
            Where the record was and where it went, or ``None`` when it did not have
            to move.
        """

        ...


@runtime_checkable
class AttachmentLayout(Protocol):
    """A layout that can place attachment files, not only records.

    Separate from ``Layout`` so an existing layout implementation keeps working: a
    layout that does not place attachments simply does not implement this.

    Notes
    -----
    The core checks for this port before asking it for a name, so a layout written
    against the older contract stays usable as it is.
    """

    def attachment_for(self, reference: Reference, source: Path) -> Path:
        """Name the destination of a file that is about to be copied in.

        Parameters
        ----------
        reference : Reference
            The record the file will belong to; it supplies the pattern's fields.
        source : pathlib.Path
            The file being attached; it supplies ``{original}`` and ``{ext}``.

        Returns
        -------
        pathlib.Path
            Where the copy belongs. This is the wanted name, not the final one: the
            library adds a suffix when other bytes already sit under that name.
        """

        ...


class Layout(Protocol):
    """Where a record sits and what its files are called.

    A layout is a plugin: swapping it must not require touching the core.

    Attributes
    ----------
    root : pathlib.Path
        The library's root directory. Every record path lies beneath it.
    """

    root: Path

    def directory_for(self, reference: Reference) -> Path:
        """Return the directory that belongs to one record.

        Parameters
        ----------
        reference : Reference
            The record to place.

        Returns
        -------
        pathlib.Path
            Beneath :attr:`root`. The directory need not exist yet.
        """

        ...

    def record_for(self, reference: Reference) -> Path:
        """Return the file that holds one record.

        Parameters
        ----------
        reference : Reference
            The record to place.

        Returns
        -------
        pathlib.Path
            Inside :meth:`directory_for`, so a record and its files stay together.
        """

        ...
