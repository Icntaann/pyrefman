"""The public façade: what callers use."""

from __future__ import annotations

import warnings
from pathlib import Path
from typing import Any, Literal

from .adapters import DefaultLayout, DirectoryRepository
from .core.citation import STYLES
from .core.conformance import ConformanceReport
from .core.importing import ImportReport
from .core.merge import MergeReport
from .core.model import Attachment, Reference
from .core.organize import OrganizeReport, UpdateReport
from .core.patterns import Pattern
from .core.query import MATCH_ALL, Query
from .core.reconcile import ReconcileReport
from .core.resolution import ResolutionReport
from .plugins import Registry, default_registry
from .ports import Importer, Layout, Repository, Searcher
from .use_cases.attachments import Attachments
from .use_cases.citing import Citing
from .use_cases.context import LibraryContext
from .use_cases.exporting import Exporting
from .use_cases.importing import Importing
from .use_cases.organizing import Organizing
from .use_cases.records import Records


class ReferenceManager:
    """A library of references under one root directory.

    This is the whole public surface: add, find, rename, merge, attach, organize,
    reconcile, check, import, export and cite. Everything below it is a port or an
    adapter, so a different store or layout is a matter of what you pass in.

    A library is a directory, not a service: the root you name holds one directory per
    record (its CSL YAML, its files and its notes) plus an index that keeps ``find()``
    from scanning. Nothing is written until the first record is, and the same root opened
    twice is the same library. A record is identified by an id that never changes, while
    the citation key is the name you and your documents use. The default layout names the
    directory after the identity, first author and year, so renaming a key leaves it in
    place while a save that changes one of those fields relocates it.

    There are two ways in, and they share one promise. :meth:`add` takes fields you
    already hold; :meth:`import_from` reads a file and :meth:`import_source` reads a live
    library, and both hand every entry to the same accept path, where identity and title
    decide whether it is new or folds into a record already there. That is why importing
    twice adds nothing, and why every import answers with the same report.

    Parameters
    ----------
    root : str or pathlib.Path
        The library's root. A leading ``~`` is expanded. Created on first write, not on
        construction.
    layout : Layout, optional
        Where records and their files sit. Defaults to :class:`DefaultLayout`, one
        directory per record named after its identity, first author and year.
    key_pattern : Pattern, default: ``"{family}{year}"``
        Derives a citation key when the caller names none. A format string reads the raw
        fields ``id``, ``given``, ``family``, ``year`` and ``type`` (not ``key``), is
        normalized to lowercase ASCII key characters and becomes ``anon`` when empty; a
        callable takes the reference and the keys already taken, and its result is
        validated without normalization.
    unique_keys : bool, default: True
        Whether to rename a colliding key automatically. ``False`` lets two references
        keep the same key, which only makes sense if the store can hold both.
    importers : list of Importer, optional
        Use exactly these, instead of what the registry discovers. The seam tests rely
        on it.
    registry : Registry, optional
        Where importers and resolvers come from. Defaults to the registry built from
        installed entry points.
    repository : Repository, optional
        Where records live. Defaults to a directory store on ``layout``.
    searcher : Searcher, optional
        Narrows the candidates ``find()`` evaluates before the core decides. Defaults to
        ``None``, which scans every stored record. The scan and a searcher return the
        same references in the same order.

    Attributes
    ----------
    layout : Layout
        The layout in force. Assigning a new one does not move files; ``organize()``
        does that.
    registry : Registry
        The plugin registry this manager resolves and imports through.
    repository : Repository
        The store in use.
    searcher : Searcher or None
        Narrows the candidates ``find()`` evaluates, or ``None`` to scan every record.
    last_collision : tuple of (str, str) or None
        ``(requested, used)`` when the last ``add()`` or ``update(refresh_key=True)``
        had to change a key.
    last_merge : MergeReport or None
        What the last fold into an existing record decided.
    last_resolution : ResolutionReport or None
        What the last identifier lookup produced, including its error.

    Notes
    -----
    An installation that cannot work is reported when the library is opened: constructing
    a manager raises one ``UserWarning`` per distinct problem, and
    :attr:`plugin_warnings` lists the same sentences for a caller who asks.

    Examples
    --------
    A library, a record, and the search that finds it again::

        from pyrefman import ReferenceManager

        manager = ReferenceManager("Library")
        darwin = manager.add(
            {
                "title": "On the Origin of Species",
                "author": [{"family": "Darwin", "given": "Charles"}],
                "issued": {"date-parts": [[1859]]},
            },
            type="book",
            collections=["Reading list", "Science/Biology"],
        )
        darwin.citation_key         # 'darwin1859'
        darwin.collections          # ['Reading list', 'Science/Biology']
        manager.find("Darwin")      # [<Reference darwin1859>]

    A file belongs to the record, and the layout decides where it lives::

        manager.attach("darwin1859", "/home/me/Downloads/origin.pdf")
        stored = manager.find("Origin")[0]
        stored.attachments[0].path  # '<record id>/origin.pdf', relative to the root

    A whole library arrives the same way, files and filing included; a second run adds
    nothing, because identity and title decide::

        report = manager.import_source("zotero")     # needs pyrefman-zotero; reads ~/Zotero
        report.added, report.file_records, report.warnings

        manager.cite("darwin1859")                  # 'Darwin (1859)'
        manager.export_to("library.bib", fmt="bibtex")
    """

    def __init__(
        self,
        root: str | Path,
        *,
        layout: Layout | None = None,
        key_pattern: Pattern = "{family}{year}",
        unique_keys: bool = True,
        importers: list[Importer] | None = None,
        registry: Registry | None = None,
        repository: Repository | None = None,
        searcher: Searcher | None = None,
    ) -> None:
        root = Path(root).expanduser()
        chosen_layout = layout or DefaultLayout(root)
        self._context = LibraryContext(
            layout=chosen_layout,
            key_pattern=key_pattern,
            unique_keys=unique_keys,
            registry=registry if registry is not None else default_registry(),
            #: An explicit list wins over discovery: the seam tests need that.
            importers=importers,
            repository=(
                repository if repository is not None else DirectoryRepository(chosen_layout)
            ),
            searcher=searcher,
        )
        self._context.rebuild_lookups()
        # An installation that cannot work should say so when it is opened, not only to a
        # caller who thinks to ask. Each distinct problem is one warning.
        for problem in dict.fromkeys(self._context.registry.problems()):
            warnings.warn(problem, UserWarning, stacklevel=2)
        self._attachments = Attachments(self._context)
        self._organizing = Organizing(self._context)
        self._records = Records(self._context)
        self._importing = Importing(self._context, self._records)
        self._exporting = Exporting(self._context)
        self._citing = Citing(self._context)

    @property
    def layout(self) -> Layout:
        """The layout in force.

        Returns
        -------
        Layout
            Assigning a new one does not move files; ``organize()`` does that.
        """
        return self._context.layout

    @layout.setter
    def layout(self, value: Layout) -> None:
        """Replace the layout without moving anything already stored.

        Parameters
        ----------
        value : Layout
            The layout every use case reads from now on.
        """
        self._context.layout = value

    @property
    def key_pattern(self) -> Pattern:
        """The Pattern that derives a missing citation key.

        Returns
        -------
        Pattern
            A format string over the raw key fields, or a callable taking the reference
            and the keys already taken.
        """
        return self._context.key_pattern

    @key_pattern.setter
    def key_pattern(self, value: Pattern) -> None:
        """Replace the Pattern that derives a missing citation key.

        Parameters
        ----------
        value : Pattern
            A format string over the raw key fields, or a callable taking the reference
            and the keys already taken.
        """
        self._context.key_pattern = value

    @property
    def unique_keys(self) -> bool:
        """Whether a colliding key is renamed automatically.

        Returns
        -------
        bool
            ``False`` lets two references keep the same key.
        """
        return self._context.unique_keys

    @unique_keys.setter
    def unique_keys(self, value: bool) -> None:
        """Choose whether a colliding key is renamed automatically.

        Parameters
        ----------
        value : bool
            ``False`` lets two references keep the same key.
        """
        self._context.unique_keys = value

    @property
    def registry(self) -> Registry:
        """The plugin registry this manager imports, exports and resolves through.

        Returns
        -------
        Registry
            The same registry every use case reads from.
        """
        return self._context.registry

    @registry.setter
    def registry(self, value: Registry) -> None:
        """Replace the plugin registry every use case reads from.

        Parameters
        ----------
        value : Registry
            The registry to use from now on.
        """
        self._context.registry = value

    @property
    def repository(self) -> Repository:
        """The store in use.

        Returns
        -------
        Repository
            Where every use case reads and writes records.
        """
        return self._context.repository

    @repository.setter
    def repository(self, value: Repository) -> None:
        """Replace the store without copying anything out of the old one.

        Parameters
        ----------
        value : Repository
            The store to use from now on.
        """
        self._context.repository = value

    @property
    def searcher(self) -> Searcher | None:
        """What narrows the candidates ``find()`` evaluates.

        Returns
        -------
        Searcher or None
            ``None`` when ``find()`` scans every stored record.
        """
        return self._context.searcher

    @searcher.setter
    def searcher(self, value: Searcher | None) -> None:
        """Choose what narrows the candidates ``find()`` evaluates.

        Parameters
        ----------
        value : Searcher or None
            A searcher to narrow the candidates, or ``None`` to scan the store.
        """
        self._context.searcher = value

    @property
    def last_collision(self) -> tuple[str, str] | None:
        """``(requested, used)`` when the last call had to change a derived key.

        Returns
        -------
        tuple of (str, str) or None
            ``None`` when the last call could keep the key it asked for, including
            every update that did not refresh a colliding key.
        """
        return self._context.last_collision

    @last_collision.setter
    def last_collision(self, value: tuple[str, str] | None) -> None:
        """Record what the last call decided about a derived key.

        Parameters
        ----------
        value : tuple of (str, str) or None
            ``(requested, used)``, or ``None`` when no key had to change.
        """
        self._context.last_collision = value

    @property
    def last_merge(self) -> MergeReport | None:
        """The account of the last merge.

        Returns
        -------
        MergeReport or None
            What the last fold into an existing record decided.
        """
        return self._context.last_merge

    @last_merge.setter
    def last_merge(self, value: MergeReport | None) -> None:
        """Record the account of the last merge.

        Parameters
        ----------
        value : MergeReport or None
            What the fold decided, or ``None`` when nothing was folded.
        """
        self._context.last_merge = value

    @property
    def last_resolution(self) -> ResolutionReport | None:
        """What the last identifier lookup produced.

        Returns
        -------
        ResolutionReport or None
            The fields found and any error that kept them from being stored.
        """
        return self._context.last_resolution

    @last_resolution.setter
    def last_resolution(self, value: ResolutionReport | None) -> None:
        """Record what the last identifier lookup produced.

        Parameters
        ----------
        value : ResolutionReport or None
            The result, including its error when the lookup failed.
        """
        self._context.last_resolution = value

    @property
    def importers(self) -> list[Importer]:
        """The importers this manager will use.

        Returns
        -------
        list of Importer
            Read live, so a plugin registered after construction still counts.
        """
        return self._context.importers

    @property
    def plugin_warnings(self) -> list[str]:
        """Everything the installation cannot do, reported at startup.

        Returns
        -------
        list of str
            One message per plugin that raised while being discovered, per resolver
            whose scheme no installed kind owns and per kind no resolver claims. A
            broken or incomplete installation must not stop the library from opening,
            so each of these was also raised as a ``UserWarning`` when this manager was
            constructed, and is listed here for a caller who wants to inspect it.
        """
        return self.registry.problems()

    def add(
        self,
        fields: dict[str, Any] | None = None,
        *,
        type: str = "article",
        key: str | None = None,
        origin: str = "manual",
        identifier: str | None = None,
        collections: list[str] | None = None,
    ) -> Reference | None:
        """
        Create a reference, or fold it into the one that already describes the work.

        Parameters
        ----------
        fields : dict, optional
            CSL fields of the work. Required unless ``identifier`` is given.
        type : str, optional
            CSL type, default ``"article"``. A resolver may override it.
        key : str, optional
            Citation key. Derived from author and year when omitted.
        origin : str, optional
            Where the values came from. Default ``"manual"``.
        identifier : str, optional
            A DOI, ISBN or arXiv id, resolved through the resolver stage.
        collections : list of str, optional
            Slash-separated paths of the places to file the reference in, such as
            ``["Konferenzen/2024"]``. Filing never moves a file, and membership of a
            parent collection is not implied. Defaults to none.

        Returns
        -------
        Reference or None
            The new reference, the one it folded into, or ``None`` when the identifier could not
            be resolved; the reason is on ``last_resolution``.

        Examples
        --------
        >>> manager.add({"title": "On Widgets"}, type="article-journal").citation_key
        'smith2020'
        """
        return self._records.add(
            fields,
            type=type,
            key=key,
            origin=origin,
            identifier=identifier,
            collections=collections,
        )

    def find(self, query: str | Query = MATCH_ALL) -> list[Reference]:
        """
        Search the library.

        Parameters
        ----------
        query : str or Query, optional
            The question. Text is read as a query: a bare word is folded and looked for in
            what the record carries, and ``field:value`` names one field and compares its
            value, with an operator after the colon where it names one. Adjacent words are
            conjoined, ``and``, ``or`` and ``not`` combine, ``or`` binds looser than the
            conjunction, parentheses group, and ``"…"`` holds a value with spaces. A
            :class:`Query <pyrefman.core.query.Query>` value is taken as it is. The empty
            default matches every record, so a collection search names
            ``collection:Konferenzen`` like any other field.

        Returns
        -------
        list of Reference
            Every reference that matches, most specific match first. The order is total and
            depends on the records and the question alone, so two calls and a reload agree;
            an empty query comes back in citation-key order.

        Raises
        ------
        QuerySyntaxError
            If the text does not form a query.
        """
        return self._records.find(query)

    def update(
        self,
        key: str,
        fields: dict[str, Any] | None = None,
        *,
        type: str | None = None,
        new_key: str | None = None,
        refresh_key: bool = False,
        origin: str = "manual",
    ) -> UpdateReport:
        """
        Change fields, type or key of an existing reference, repairing its paths.

        The patch touches only the fields it names: an absent name keeps its value and
        provenance, and a value of ``None`` removes the field and its provenance. A
        changed value records ``origin`` and the current time; an equal value keeps the
        old provenance. ``type`` is changed through its own parameter and records no
        field provenance. ``new_key`` follows the same rules as ``rename()`` and keeps
        the previous key as an alias; ``refresh_key=True`` derives the key from the
        updated reference through the active ``key_pattern``, excluding the
        reference's own keys and aliases and suffixing a collision when ``unique_keys``
        is on. The two key instructions are mutually exclusive. The save recomputes
        the layout target and moves the record and its managed attachments; the report
        lists the actual moves and renames. ``update()`` does not call ``reconcile()``,
        ``check()`` or ``organize()``.

        Parameters
        ----------
        key : str
            Key or alias the reference is known by.
        fields : dict, optional
            CSL fields to change. Missing names are untouched, and ``None`` removes a
            field and its provenance. Defaults to no field change.
        type : str, optional
            New CSL type. ``None`` leaves the type unchanged.
        new_key : str, optional
            Explicit new citation key. Refused with ``ValueError`` when another
            reference owns it or it is malformed; cannot be combined with
            ``refresh_key=True``.
        refresh_key : bool, optional
            Derive a new key from the updated reference through the active
            ``key_pattern``. Defaults to ``False``.
        origin : str, optional
            Provenance origin recorded for every field whose value changed. Default
            ``"manual"``.

        Returns
        -------
        UpdateReport
            The saved reference, record moves and managed attachment renames. A call
            with no actual change writes nothing and reports empty lists.

        Raises
        ------
        KeyError
            If no reference carries ``key``.
        ValueError
            If ``fields`` names a model-owned field, ``new_key`` and ``refresh_key`` are
            both given, the key is malformed or taken by another reference, or a
            changed identifier or normalised title already belongs to another
            reference.
        """
        return self._records.update(
            key,
            fields,
            type=type,
            new_key=new_key,
            refresh_key=refresh_key,
            origin=origin,
        )

    def rename(self, current_key: str, new_key: str) -> Reference:
        """
        Give a reference a new citation key, keeping the old one as an alias.

        Parameters
        ----------
        current_key : str
            Key or alias the reference is known by now.
        new_key : str
            The key it should be known by.

        Returns
        -------
        Reference
            The stored reference, with attachments already moved if the layout asked for it.

        Raises
        ------
        KeyError
            If no reference carries ``current_key``.
        ValueError
            If ``new_key`` is taken or malformed.
        """
        return self._records.rename(current_key, new_key)

    def merge(self, keep_key: str, other_key: str) -> MergeReport:
        """
        Fold one reference into another.

        Parameters
        ----------
        keep_key : str
            Key of the reference that survives.
        other_key : str
            Key of the reference that is folded in and deleted.

        Returns
        -------
        MergeReport
            What was taken over, what was kept, and which aliases were added.

        Raises
        ------
        ValueError
            If both keys name the same reference.
        """
        return self._records.merge(keep_key, other_key)

    def attach(self, key: str, path: str | Path, origin: str = "manual") -> Attachment:
        """Copy a file into the library and record it as belonging to a reference.

        The same bytes are attached once: the hash decides, not the path, so a copy under
        another name does not duplicate the attachment. The copy is what makes the record
        own the file; an attachment the library did not copy is marked unmanaged and left
        where it lies.

        Parameters
        ----------
        key : str
            Citation key or alias of the reference the file belongs to.
        path : str or pathlib.Path
            The file to copy. It is read, never moved or modified.
        origin : str, optional
            How the file arrived, recorded as its origin. Default ``"manual"``.

        Returns
        -------
        Attachment
            The new attachment, or the existing one when these bytes are already attached.

        Raises
        ------
        KeyError
            If no reference carries ``key``.
        ValueError
            If the destination would take a name the library keeps for itself, such as
            ``refman.csl.yaml``.
        NotImplementedError
            If the layout in force cannot place attachments.

        Examples
        --------
        >>> manager.attach("smith2020", "/tmp/widgets.pdf").path
        '2020-smith2020/widgets.pdf'
        """
        return self._attachments.attach(key, path, origin)

    def organize(self, dry_run: bool = False, *, key: str | None = None) -> OrganizeReport:
        """
        Move every record, or one selected record, onto the layout currently in force.

        The repair half of ``reconcile()`` and ``check()``. Without a selector the whole
        Library is planned and repaired; with a key or Alias, only that Record and its
        managed Attachments are.

        Parameters
        ----------
        dry_run : bool, optional
            Plan only: report the moves and renames without performing them.
        key : str, optional
            Citation key or alias of the one Record to plan and repair. Defaults to
            ``None``, which plans and repairs the whole Library.

        Returns
        -------
        OrganizeReport
            ``moves`` for records, ``renames`` for attachments.

        Raises
        ------
        KeyError
            If ``key`` is supplied and no Record carries it.
        NotImplementedError
            If the store cannot move files, checked before ``key`` is resolved.
        """
        return self._organizing.organize(dry_run, key=key)

    def reconcile(self) -> ReconcileReport:
        """Report what happened while nobody looked: missing, changed, adopted, orphaned.

        The comparison is against what the last run saw, so a record deleted while the tool
        was closed is a difference too. Nothing is repaired here and nothing is deleted;
        ``organize()`` is the repair.

        Returns
        -------
        ReconcileReport
            Four lists of findings, plus ``total`` and ``clean``.

        See Also
        --------
        check : whether the library still follows its layout.
        organize : the repair for both questions.
        """
        return self._organizing.reconcile()

    def check(self) -> ConformanceReport:
        """Report the layout, and what answers queries.

        A layout derived from editable fields such as author or year can drift when those
        values change, so ``check()`` and ``organize()`` are part of the normal lifecycle.
        Nothing is moved here: ``organize(dry_run=True)`` shows the plan, ``organize()``
        carries it out. ``report.search`` says whether the store narrows from an index and
        whether its text is current, when the repository can answer; ``total`` and ``clean``
        stay about layout findings only.

        Returns
        -------
        ConformanceReport
            ``misplaced`` for files at the wrong path or under the wrong name, ``unknown``
            for files inside a record's directory that the library never wrote, and
            ``search`` for what answers a query and whether it is current.
        """
        return self._organizing.check()

    def import_from(
        self, path: str | Path, *, fmt: str | None = None, enrich: bool | None = None
    ) -> ImportReport:
        """
        Import records from a file.

        Parameters
        ----------
        path : str or pathlib.Path
            The file. Its suffix narrows the field; when several importers claim it, the
            file's head selects among them. Ignored when ``fmt`` names an importer.
        fmt : str, optional
            Import with the importer registered under this name, skipping suffix and
            signature detection entirely. Defaults to ``None``, which detects the format
            from the file. An unknown name raises and lists the available names.
        enrich : bool, optional
            Resolve every identifier the importer supplied (a DOI, an ISBN and each
            ``custom.identifiers`` entry) and merge the result. Defaults to the importer's
            ``enrich_by_default`` (true for PDF, false otherwise).

        Returns
        -------
        ImportReport
            ``added``, ``merged``, ``skipped`` and ``warnings``. A file that is empty under
            a contested suffix appears in ``skipped`` with the reason in ``warnings``; no
            importer is called for it. A warning about one entry is prefixed with the key
            the entry was accepted under and is indexed in ``record_warnings`` under that
            key.
        """
        return self._importing.import_from(path, fmt=fmt, enrich=enrich)

    def import_source(
        self, source: str, *, collections: Literal["store", "ignore"] = "store"
    ) -> ImportReport:
        """
        Import every record a registered Source hands over.

        A Source is a whole library (Zotero's, for instance) read once into this one.
        Its records go through the ordinary accept path, so duplicate detection, merge,
        keys and the report behave as for :meth:`import_from`, and its files go through
        the attachment path, so the Layout decides where they live. A file the Source
        manages is copied into the library; one it only links is recorded where it lies
        and never moved.

        Parameters
        ----------
        source : str
            The name the Source registered under, such as ``"zotero"``. An unknown name
            raises and lists the names the installation provides.
        collections : {"store", "ignore"}, optional
            ``"store"`` (the default) files each record in the Collections the Source
            supplied. ``"ignore"`` drops every membership before the record is accepted,
            for a one-off migration that does not want the old filing.

        Returns
        -------
        ImportReport
            ``added``, ``merged``, ``files``, ``file_records``, ``warnings`` and
            ``record_warnings``. What a Source could not read is named in ``warnings``;
            ``skipped`` stays empty, because it counts a file that carried nothing and a
            Source reads no file. A warning the Source reported about one record follows
            the key that record was accepted under and is indexed in ``record_warnings``
            under that key. A second run of the same Source adds nothing: identity and
            title decide, and the records it recognises are counted in ``merged``.

        Raises
        ------
        ValueError
            If no Source is registered under ``source``, or ``collections`` is neither
            ``"store"`` nor ``"ignore"``.
        """
        return self._importing.import_source(source, collections=collections)

    def export_to(self, path: str | Path, fmt: str = "bibtex") -> Path:
        """
        Write the library in a format a plugin provides.

        Parameters
        ----------
        path : str or pathlib.Path
            Destination file; its suffix picks the exporter.
        fmt : str, optional
            Format name when the suffix does not say it. Default ``"bibtex"``.

        Returns
        -------
        pathlib.Path
            The file written.

        Raises
        ------
        ValueError
            If no installed plugin exports that format. The message names what is
            available, because the answer is usually an install.
        """
        return self._exporting.export_to(path, fmt)

    def cite(self, key: str, style: str = "author-year") -> str:
        """
        Render one reference as a citation.

        Parameters
        ----------
        key : str
            Key or alias of the reference.
        style : str, optional
            ``"author-year"`` (default) or ``"numeric"``.

        Returns
        -------
        str
            The rendered citation.

        Raises
        ------
        KeyError
            If no reference carries ``key``.
        """
        return self._citing.cite(key, style)

    #: Citation styles the core renders without a CSL processor.
    available_styles = STYLES
