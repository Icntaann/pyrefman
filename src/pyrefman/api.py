"""The public façade: what callers use."""

from __future__ import annotations

import hashlib
import os
import shutil
from dataclasses import replace
from pathlib import Path
from typing import Any

from .adapters import (
    RECORD_NAME,
    RESERVED_NAMES,
    DefaultLayout,
    DirectoryRepository,
    free_path,
)
from .core.citation import STYLES
from .core.citation import render as render_citation
from .core.conformance import ConformanceReport, Misplaced
from .core.importing import ImportedEntry, ImportReport
from .core.keys import KeyFn, default_key, ensure_unique, family_name
from .core.matching import normalise_title
from .core.merge import MergeReport
from .core.merge import merge as merge_references
from .core.model import (
    KEY_PATTERN,
    MODEL_OWNED,
    RESERVED,
    Attachment,
    Reference,
    now,
    validate_key,
)
from .core.organize import Move, OrganizeReport
from .core.patterns import render
from .core.payload import FieldPayload, reference_from
from .core.reconcile import ReconcileReport
from .core.resolution import Identifier, ResolutionReport
from .core.selection import choose
from .plugins import Registry, default_registry
from .ports import AttachmentLayout, Exporter, Importer, Layout, Organizer, Repository


def _as_key_fn(spec: KeyFn | str) -> KeyFn:
    """A key rule may be a callable or a format string (ADR-0005)."""
    if callable(spec):
        return spec

    def from_template(reference: Reference, taken: frozenset[str]) -> str:
        return render(spec, family=family_name(reference), year=reference.year)

    return from_template


def _file_digest(path: Path) -> str:
    """sha256 of a file, read in chunks so a large PDF never lands in memory."""
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def _supplied_identifiers(entry: ImportedEntry, registry: Registry) -> list[str]:
    """Every identifier one imported entry carries, spelled as a kind accepts it.

    A value is handed over as the importer wrote it when an installed kind parses it
    that way, and with its scheme prefix otherwise. The raw spelling keeps a DOI stored
    as a URL a DOI; the prefix is what a scheme whose canonical form is not itself an
    accepted spelling needs, such as a bare dblp key. A DOI or ISBN is a CSL field;
    anything else the importer put in ``custom.identifiers`` is read under its own
    scheme. Equal values are asked about once.

    Parameters
    ----------
    entry : ImportedEntry
        What one importer returned.
    registry : Registry
        The kinds the installation resolves with, so the spelling is one they accept.

    Returns
    -------
    list of str
        Values such as ``"10.1234/x"`` or ``"dblp:conf/nips/X"``, in DOI, ISBN, then
        custom order.
    """
    found: list[str] = []

    def spelling(scheme: str, value: str) -> str:
        return (
            value if Identifier.parse(value, registry=registry) is not None else f"{scheme}:{value}"
        )

    for name in ("DOI", "ISBN"):
        value = entry.fields.get(name)
        if isinstance(value, str) and value.strip():
            found.append(spelling(name.lower(), value.strip()))
    custom = entry.custom.get("identifiers")
    if isinstance(custom, dict):
        for scheme, value in custom.items():
            if isinstance(value, str) and value.strip():
                found.append(spelling(scheme, value.strip()))
    return list(dict.fromkeys(found))


def _provided_schemes(kinds: dict[str, Any]) -> str:
    """Say what the installation recognises, for an error a caller can act on."""
    if not kinds:
        return "this installation provides no identifier scheme"
    return f"this installation provides the schemes {', '.join(sorted(kinds))}"


def _named_scheme(identifier: str) -> str | None:
    """The scheme a caller spelled before a colon, when there is one.

    Reading a prefix is not deciding what a value of that scheme looks like — the
    installed kind does that — so this only lets a refusal say ``invalid isbn``
    rather than ``unknown`` once the owning kind has turned the value down.

    Parameters
    ----------
    identifier : str
        Whatever the caller typed: prefixed, pasted as a URL, or bare.

    Returns
    -------
    str or None
        The lowercase word before the first colon, or ``None`` when the value
        carries no prefix.
    """
    prefix, separator, _ = identifier.strip().partition(":")
    if not separator or not prefix or not prefix.replace("-", "").isalnum():
        return None
    return prefix.casefold()


class ReferenceManager:
    """A library of references under one root directory.

    This is the whole public surface: add, find, rename, merge, attach, organize,
    reconcile, check, import, export and cite. Everything below it is a port or an
    adapter, so a different store or layout is a matter of what you pass in.

    Parameters
    ----------
    root : str or pathlib.Path
        The library's root. Created on first write, not on construction.
    layout : Layout, optional
        Where records and their files sit. Defaults to :class:`DefaultLayout`, one
        directory per record named after its identity.
    key_fn : callable, default: ``default_key``
        Derives a citation key when the caller names none. Takes the reference and the
        keys already taken.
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

    Attributes
    ----------
    layout : Layout
        The layout in force. Assigning a new one does not move files; ``organize()``
        does that.
    registry : Registry
        The plugin registry this manager resolves and imports through.
    repository : Repository
        The store in use.
    last_collision : tuple of (str, str) or None
        ``(requested, used)`` when the last ``add()`` had to change a key.
    last_merge : MergeReport or None
        What the last fold into an existing record decided.
    last_resolution : ResolutionReport or None
        What the last identifier lookup produced, including its error.
    """

    def __init__(
        self,
        root: str | Path,
        *,
        layout: Layout | None = None,
        key_fn: KeyFn = default_key,
        unique_keys: bool = True,
        importers: list[Importer] | None = None,
        registry: Registry | None = None,
        repository: Repository | None = None,
    ) -> None:
        self.layout: Layout = layout or DefaultLayout(root)
        self.key_fn = _as_key_fn(key_fn)
        self.unique_keys = unique_keys
        self.registry = registry if registry is not None else default_registry()
        #: An explicit list wins over discovery — the seam tests need that.
        self._importers: list[Importer] | None = importers
        self.repository: Repository = (
            repository if repository is not None else DirectoryRepository(self.layout)
        )
        #: Identifier and normalised title -> reference id. Built once, kept in step,
        #: because scanning the whole library on every ``add()`` made bulk imports
        #: quadratic.
        self._by_identifier: dict[tuple[str, str], str] = {}
        self._by_title: dict[str, str] = {}
        self._rebuild_lookups()
        #: ``(requested, used)`` when the last ``add()`` had to change a key.
        self.last_collision: tuple[str, str] | None = None
        #: The account of the last merge, whether triggered by ``add()`` or ``merge()``.
        self.last_merge: MergeReport | None = None
        #: What happened the last time an identifier was resolved.
        self.last_resolution: ResolutionReport | None = None

    @property
    def importers(self) -> list[Importer]:
        """The importers this manager will use.

        Returns
        -------
        list of Importer
            Read live, so a plugin registered after construction still counts.
        """
        if self._importers is not None:
            return self._importers
        return list(self.registry.importers.values())

    @property
    def plugin_warnings(self) -> list[str]:
        """Everything the installation cannot do, reported at startup.

        Returns
        -------
        list of str
            One message per plugin that raised while being discovered, per resolver
            whose scheme no installed kind owns and per kind no resolver claims. A
            broken or incomplete installation must not stop the library from opening,
            so it is reported here instead.
        """
        return self.registry.problems()

    def add(
        self,
        fields: dict[str, Any] | None = None,
        *,
        type: str = "article",
        key: str | None = None,
        source: str = "manual",
        identifier: str | None = None,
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
        source : str, optional
            Where the values came from, recorded in their provenance. Default ``"manual"``.
        identifier : str, optional
            A DOI, ISBN or arXiv id, resolved through the resolver stage.

        Returns
        -------
        Reference or None
            The new reference, the one it folded into, or ``None`` when the identifier could not
            be resolved — the reason is on ``last_resolution``.

        Examples
        --------
        >>> manager.add({"title": "On Widgets"}, type="article-journal").citation_key
        'smith2020'
        """
        self.last_collision = None
        self.last_merge = None
        self.last_resolution = None

        payload: FieldPayload
        scheme: str | None = None
        if identifier is not None:
            resolution = self._resolve(identifier)
            self.last_resolution = resolution
            if not resolution.ok:
                return None
            resolved_type = resolution.fields.get("type")
            if isinstance(resolved_type, str):
                type = resolved_type
            payload = resolution
            scheme = resolution.scheme
        else:
            if fields is None:
                raise ValueError("add() needs fields or an identifier")
            payload = FieldPayload(fields=fields, source=source)

        if key:
            validate_key(key)

        incoming = reference_from(payload, key=key or "", type=type)
        if scheme is not None:
            # The scheme outranks the resolver's own name when fields compete.
            for name in incoming.provenance:
                incoming.provenance[name]["scheme"] = scheme
        return self._accept(incoming, requested_key=key)

    def _accept(self, incoming: Reference, *, requested_key: str | None) -> Reference | None:
        """Fold a prepared reference into the library: duplicate check, key, write.

        Raises
        ------
        ValueError
            If the key cannot become a directory name. The caller decides whether that
            costs the entry or only the key.
        """
        if incoming.citation_key:
            validate_key(incoming.citation_key)
        # Each entry starts clean: the import loop reads these to sort the entry's fate.
        self.last_collision = None
        self.last_merge = None
        duplicate = self._duplicate_of(incoming)
        if duplicate is not None:
            merged, report = self._fold(duplicate, incoming)
            self.repository.save(merged)
            self._index(merged)
            self.last_merge = report
            return merged

        taken = frozenset(self.repository.keys())
        requested = requested_key or self.key_fn(incoming, taken)
        if self.unique_keys:
            used, collided_with = ensure_unique(requested, taken)
            if collided_with is not None:
                self.last_collision = (collided_with, used)
        else:
            used = requested

        incoming.citation_key = used
        self.repository.save(incoming)
        self._index(incoming)
        return incoming

    def _resolve(self, identifier: str) -> ResolutionReport:
        """Ask a resolver for the fields of an identifier, best priority first."""
        kinds = self.registry.of("identifiers")
        parsed = Identifier.parse(identifier, registry=self.registry)
        if parsed is not None:
            scheme, value = parsed.scheme, parsed.value
        else:
            # No installed kind claims the value. A prefix naming one of them means the
            # kind refused it, and that refusal is the answer; anything else is a value
            # this installation cannot recognise at all.
            named = _named_scheme(identifier)
            if named is None or named not in kinds:
                return ResolutionReport(
                    identifier=identifier,
                    scheme=named or "unknown",
                    error=(f"unknown identifier {identifier!r}: {_provided_schemes(kinds)}"),
                )
            return ResolutionReport(
                identifier=identifier,
                scheme=named,
                error=f"invalid {named} identifier {identifier!r}",
            )
        error: str | None = None
        notes: list[str] = []

        def failed(reason: str) -> ResolutionReport:
            return ResolutionReport(
                identifier=identifier, scheme=scheme, notes=tuple(notes), error=reason
            )

        candidates = [r for r in self.registry.of("resolvers").values() if scheme in r.schemes]
        # Lower wins, and an absent priority means 0. The sort is stable, so equal
        # priorities keep the order the registry discovered them in.
        candidates.sort(key=lambda resolver: int(getattr(resolver, "priority", 0)))
        if not candidates:
            reason = f"no resolver claims the scheme {scheme!r}"
            if scheme not in kinds:
                reason += f"; {_provided_schemes(kinds)}"
            return failed(reason)

        for resolver in candidates:
            try:
                fields, failure = resolver.resolve(value)
            except Exception as raised:  # noqa: BLE001 - a plugin must not break add()
                error = f"{resolver.name} raised {raised}"
                continue
            if failure is not None:
                error = failure
                continue
            if fields is not None and not isinstance(fields, dict):
                error = f"{resolver.name} returned {type(fields).__name__}, not fields"
                continue
            if not fields:
                continue

            fields = dict(fields)
            custom = fields.pop("custom", None)
            extras: dict[str, Any] = {}
            if isinstance(custom, dict):
                # A resolver's custom payload *is* our block, not a CSL block: the keys
                # arrive already meant for custom.refman.
                extras = {name: value for name, value in custom.items() if name not in MODEL_OWNED}
                ignored = sorted(set(custom) & MODEL_OWNED)
                if ignored:
                    notes.append(
                        f"{resolver.name}: {', '.join(ignored)} belong to the model and "
                        "were ignored"
                    )
            dropped = sorted(((set(fields) & RESERVED) - {"type"}) | (set(fields) & MODEL_OWNED))
            if dropped:
                notes.append(
                    f"{resolver.name}: {', '.join(dropped)} is set by the library and was ignored"
                )
            return ResolutionReport(
                identifier=identifier,
                scheme=scheme,
                source=resolver.name,
                fields={
                    name: value
                    for name, value in fields.items()
                    if (name == "type" or name not in RESERVED) and name not in MODEL_OWNED
                },
                custom=extras,
                notes=tuple(notes),
            )

        return failed(error or f"no resolver returned fields for {value!r}")

    def _duplicate_of(self, incoming: Reference) -> Reference | None:
        for identifier in incoming.identifiers():
            known = self._by_identifier.get(identifier)
            if known is not None:
                return self.repository.get(known)

        title = normalise_title(incoming.title)
        if title:
            known = self._by_title.get(title)
            if known is not None:
                return self.repository.get(known)
        return None

    def _rebuild_lookups(self) -> None:
        """Index what decides duplication: identifiers and normalised titles."""
        self._by_identifier = {}
        self._by_title = {}
        for reference in self.repository.all():
            self._index(reference)

    def _index(self, reference: Reference) -> None:
        for identifier in reference.identifiers():
            self._by_identifier[identifier] = reference.id
        title = normalise_title(reference.title)
        if title:
            self._by_title[title] = reference.id

    def _adopt_files(self, merged: Reference, folded: Reference) -> Reference:
        """Move a folded reference's managed attachments into the survivor's directory."""
        adopt = getattr(self.repository, "adopt", None)
        if adopt is None or not folded.attachments:
            return merged

        known = {attachment.sha256 for attachment in merged.attachments} - {
            attachment.sha256 for attachment in folded.attachments
        }
        attachments = []
        for attachment in merged.attachments:
            if attachment.managed and attachment.sha256 not in known:
                attachment = adopt(merged, attachment)
            attachments.append(attachment)
        return replace(merged, attachments=attachments)

    def _fold(self, keep: Reference, other: Reference) -> tuple[Reference, MergeReport]:
        """Merge and drop aliases another reference already holds."""
        merged, report = merge_references(keep, other)
        blocked = self.repository.keys() - set(keep.all_keys()) - set(other.all_keys())
        kept = [
            alias for alias in merged.aliases if alias not in blocked and KEY_PATTERN.match(alias)
        ]
        dropped = [alias for alias in report.aliases_added if alias not in kept]
        merged.aliases = kept
        report.aliases_added = [alias for alias in report.aliases_added if alias in kept]
        report.aliases_dropped = dropped
        return merged, report

    def find(self, query: str) -> list[Reference]:
        """
        Search the library.

        Parameters
        ----------
        query : str
            Matched against keys, aliases, titles, authors, year and identifiers.

        Returns
        -------
        list of Reference
            Every reference that matches, most specific match first.
        """
        return [reference for reference in self.repository.all() if reference.matches(query)]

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
        reference = self.repository.find_by_key(current_key)
        if reference is None:
            raise KeyError(current_key)

        taken = self.repository.keys() - set(reference.all_keys())
        if new_key in taken:
            raise ValueError(f"citation key {new_key!r} is already taken")

        # Record first, index second: a failed write must not leave the index ahead.
        renamed = reference.with_key(new_key)
        self.repository.save(renamed)
        self._rebuild_lookups()
        # save() may have relocated the record and its files; return the stored object.
        return self.repository.get(renamed.id) or renamed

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
        keep = self.repository.find_by_key(keep_key)
        other = self.repository.find_by_key(other_key)
        if keep is None:
            raise KeyError(keep_key)
        if other is None:
            raise KeyError(other_key)
        if keep.id == other.id:
            raise ValueError("cannot merge a reference into itself")

        merged, report = self._fold(keep, other)
        # The survivor must own the folded reference's files before its directory goes.
        merged = self._adopt_files(merged, other)
        # Record first, then forget the folded one: a crash leaves a duplicate, not a gap.
        self.repository.save(merged)
        self.repository.delete(other)
        self._rebuild_lookups()
        self.last_merge = report
        return report

    def attach(self, key: str, path: str | Path, source: str = "manual") -> Attachment:
        """Copy a file into the library and record it as belonging to a reference.

        The same bytes are attached once: the hash decides, not the path, so a copy under
        another name does not duplicate the attachment. The copy is what makes the record
        own the file — an attachment the library did not copy is marked unmanaged and left
        where it lies.

        Parameters
        ----------
        key : str
            Citation key or alias of the reference the file belongs to.
        path : str or pathlib.Path
            The file to copy. It is read, never moved or modified.
        source : str, optional
            How the file arrived, recorded in its provenance. Default ``"manual"``.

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
        reference = self.repository.find_by_key(key)
        if reference is None:
            raise KeyError(key)
        if not isinstance(self.layout, AttachmentLayout):
            raise NotImplementedError("this layout does not place attachments")

        location = Path(path)
        digest = _file_digest(location)
        for existing in reference.attachments:
            if existing.sha256 == digest:
                return existing

        destination = self._attachment_target(reference, location, digest)
        destination.parent.mkdir(parents=True, exist_ok=True)
        partial = destination.with_name(destination.name + ".part")
        try:
            with location.open("rb") as source_file, partial.open("wb") as target:
                shutil.copyfileobj(source_file, target, length=1 << 20)
            os.replace(partial, destination)
        finally:
            partial.unlink(missing_ok=True)

        attachment = Attachment(
            path=self._relative_to_library(destination),
            sha256=digest,
            added=now(),
            source=source,
            managed=True,
        )
        updated = replace(reference, attachments=[*reference.attachments, attachment])
        self.repository.save(updated)
        return attachment

    def _attachment_target(self, reference: Reference, location: Path, digest: str) -> Path:
        """Where the copy goes, with the library's own names refused and collisions broken."""
        assert isinstance(self.layout, AttachmentLayout)
        target = self.layout.attachment_for(reference, location)
        if target.name in RESERVED_NAMES:
            raise ValueError(
                f"{target.name!r} is the library's own file and cannot be used for an attachment"
            )
        root = self.layout.root.resolve()
        if not target.resolve().is_relative_to(root):
            raise ValueError(f"attachment target {target} escapes the library at {root}")
        return free_path(target, digest)

    def _relative_to_library(self, path: Path) -> str:
        root = self.layout.root.resolve()
        try:
            return path.resolve().relative_to(root).as_posix()
        except ValueError:
            return str(path)

    def organize(self, dry_run: bool = False) -> OrganizeReport:
        """
        Move every record onto the layout currently in force.

        The repair half of ``reconcile()`` and ``check()``.

        Parameters
        ----------
        dry_run : bool, optional
            Plan only: report the moves and renames without performing them.

        Returns
        -------
        OrganizeReport
            ``moves`` for records, ``renames`` for attachments.
        """
        if not isinstance(self.repository, Organizer):
            raise NotImplementedError("this repository has no records to move")

        report = OrganizeReport()
        if dry_run:
            layout = self.layout
            for reference in self.repository.all():
                current = getattr(self.repository, "path_of", lambda _ref: None)(reference)
                target = self.layout.record_for(reference)
                if current is not None and current != target:
                    report.moves.append(Move(old=current, new=target))
                if not isinstance(layout, AttachmentLayout):
                    continue
                for attachment in reference.attachments:
                    if not attachment.managed:
                        continue
                    actual = layout.root / attachment.path
                    proposed = layout.attachment_for(reference, actual)
                    if proposed != actual:
                        report.renames.append(Move(old=actual, new=proposed))
            return report

        for reference in self.repository.all():
            move = self.repository.organize(reference)
            if move is not None:
                report.moves.append(Move(old=move[0], new=move[1]))

            # Without moving the record, its attachments may still be named by an older
            # pattern; organize is the repair, so it renames them too.
            rename = getattr(self.repository, "rename_attachment", None)
            if rename is None:
                continue
            current = self.repository.find_by_key(reference.citation_key) or reference
            renamed = [rename(current, attachment) for attachment in current.attachments]
            if renamed != current.attachments:
                self.repository.save(replace(current, attachments=renamed))
        return report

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
        return self.repository.reconcile()

    def check(self) -> ConformanceReport:
        """Report files that exist and are unchanged but do not follow the layout.

        A layout named by identity cannot fail this check, which is why that is the default.
        Nothing is moved here: ``organize(dry_run=True)`` shows the plan, ``organize()``
        carries it out.

        Returns
        -------
        ConformanceReport
            ``misplaced`` for files at the wrong path or under the wrong name, ``unknown``
            for files inside a record's directory that the library never wrote.

        Nothing is moved here; ``organize()`` is what repairs. A layout built on the
        identity cannot fail this check, which is why the default one does.
        """
        path_of = getattr(self.repository, "path_of", None)
        if path_of is None:
            raise NotImplementedError("this repository keeps no files to check")

        report = ConformanceReport()
        for reference in self.repository.all():
            current = path_of(reference)
            expected = self.layout.record_for(reference)
            if current is not None and current != expected:
                report.misplaced.append(
                    Misplaced(
                        reference_id=reference.id,
                        expected=expected,
                        actual=current,
                        reason="record",
                    )
                )

            record_dir = (current or expected).parent
            layout = self.layout
            for attachment in reference.attachments:
                if not attachment.managed or not isinstance(layout, AttachmentLayout):
                    continue
                actual = layout.root / attachment.path
                expected_file = layout.attachment_for(reference, actual)
                if actual.parent != record_dir:
                    report.misplaced.append(
                        Misplaced(reference.id, record_dir / actual.name, actual, "outside-record")
                    )
                elif expected_file != actual:
                    report.misplaced.append(
                        Misplaced(reference.id, expected_file, actual, "attachment-name")
                    )

            if record_dir.exists():
                known = {RECORD_NAME} | {
                    Path(attachment.path).name
                    for attachment in reference.attachments
                    if attachment.managed
                }
                for entry in record_dir.iterdir():
                    if entry.is_file() and entry.name not in known:
                        report.unknown.append(entry)
        return report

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
            Resolve every identifier the importer supplied — a DOI, an ISBN and each
            ``custom.identifiers`` entry — and merge the result. Defaults to the importer's
            ``enrich_by_default`` — true for PDF, false otherwise.

        Returns
        -------
        ImportReport
            ``added``, ``merged``, ``skipped``, ``duplicates`` and ``warnings``. A file that
            is empty under a contested suffix appears in ``skipped`` with the reason in
            ``warnings``; no importer is called for it.
        """
        source = Path(path)
        notes: tuple[str, ...] = ()
        if fmt is not None:
            importer = next(
                (candidate for candidate in self.importers if candidate.name == fmt),
                None,
            )
            if importer is None:
                known = ", ".join(sorted(candidate.name for candidate in self.importers))
                raise ValueError(
                    f"no importer named {fmt!r}: known importers are {known or 'none installed'}"
                )
        else:
            selection = choose(self.importers, source)
            if selection.importer is None:
                report = ImportReport(source=source, warnings=list(selection.warnings))
                report.skipped.append(str(source))
                return report
            importer = selection.importer
            notes = selection.warnings

        # An importer that reads identifiers scans with the same registry the manager
        # resolves with, so what it finds is exactly what the installation can resolve.
        if hasattr(importer, "registry"):
            importer.registry = self.registry
        if enrich is None:
            enrich = bool(getattr(importer, "enrich_by_default", False))

        entries, warnings = importer.load(source)
        report = ImportReport(source=source, warnings=[*notes, *warnings])

        if not entries:
            report.skipped.append(str(source))
            return report

        attached = self._attached_reference(source)
        if attached is not None:
            report.merged.append(attached.id)
            report.warnings.append(f"{source.name} is already attached to {attached.citation_key}")
            return report

        for entry in entries:
            report.warnings.extend(entry.warnings)
            payload = entry if entry.source else replace(entry, source=importer.name)
            try:
                reference = self._accept(
                    reference_from(payload, key=entry.key, type=entry.type),
                    requested_key=entry.key,
                )
            except ValueError as error:
                # A key that cannot be a directory name costs the key, not the entry.
                report.warnings.append(f"{entry.key}: {error}; key generated instead")
                reference = self._accept(
                    reference_from(payload, key="", type=entry.type), requested_key=None
                )
            if reference is None:
                report.warnings.append(f"{entry.key}: nothing could be created")
                continue
            if self.last_merge is not None:
                report.merged.append(reference.id)
            else:
                report.added.append(reference.id)

            if enrich:
                for identifier in _supplied_identifiers(entry, self.registry):
                    resolved = self.add(identifier=identifier, type=reference.type)
                    resolution = self.last_resolution
                    if resolution is not None and resolution.error is not None:
                        report.warnings.append(f"{identifier}: {resolution.error}")
                    elif resolution is not None:
                        report.warnings.extend(resolution.notes)
                    if resolved is not None and resolved.id != reference.id:
                        report.merged.append(resolved.id)

        return report

    def _attached_reference(self, path: Path) -> Reference | None:
        """The reference whose attachment already holds these bytes, if any."""
        try:
            digest = _file_digest(path)
        except OSError:
            return None
        for reference in self.repository.all():
            if any(attachment.sha256 == digest for attachment in reference.attachments):
                return reference
        return None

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
        exporters = self.registry.of("exporters")
        exporter: Exporter | None = exporters.get(fmt)
        if exporter is None:
            known = ", ".join(sorted(exporters)) or "none installed"
            raise ValueError(
                f"no exporter for {fmt!r}: {known}. "
                f"Install a plugin that provides it, such as pyrefman-bibtex."
            )
        return exporter.write(self.repository.all(), Path(path))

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
        """
        reference = self.repository.find_by_key(key)
        if reference is None:
            raise KeyError(key)

        ordered = sorted(self.repository.all(), key=lambda item: item.citation_key)
        position = ordered.index(reference) + 1
        return render_citation(reference, style, position)

    #: Citation styles the core renders without a CSL processor.
    available_styles = STYLES
