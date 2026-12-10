"""Importing records from a file, in whatever format a plugin reads."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from pathlib import Path
from typing import Literal

from ..core.importing import ImportedEntry, ImportReport, SourceFile, SourceRecord
from ..core.model import Attachment, Reference
from ..core.payload import reference_from
from ..core.resolution import Identifier
from ..core.selection import choose
from ..plugins import Registry
from .attachments import Attachments, _file_digest
from .context import LibraryContext
from .records import Records


def _supplied_identifiers(entry: ImportedEntry, registry: Registry) -> list[str]:
    """Every identifier one imported entry carries, spelled as a kind accepts it.

    A value is handed over as the importer wrote it when an installed kind parses it
    that way, and with its scheme prefix otherwise. The raw spelling keeps a DOI stored
    as a URL a DOI; the prefix is what a scheme whose canonical form is not itself an
    accepted spelling needs, such as a bare dblp key.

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


def _report_record_warnings(report: ImportReport, key: str, warnings: Iterable[str]) -> None:
    """Report lines about one record, prefixed with the key it was filed under.

    The key is the accepted one, so a record whose requested key collided reads under the
    name the library chose. The same sentence goes into the flat list and into the index,
    which is why :attr:`ImportReport.record_warnings` is an index and not a second account.

    Parameters
    ----------
    report : ImportReport
        The report the lines are added to.
    key : str
        The citation key the record was accepted under.
    warnings : iterable of str
        What the Source or the importer said about the record, unprefixed.
    """
    for warning in warnings:
        line = f"{key}: {warning}"
        report.warnings.append(line)
        report.record_warnings.setdefault(key, []).append(line)


def _unusable_key_note(key: str, error: ValueError) -> str:
    """What to report when the key a record asked for cannot be a directory name.

    Parameters
    ----------
    key : str
        The key the Source or the importer asked for.
    error : ValueError
        What the store raised when it tried the key.

    Returns
    -------
    str
        The line, without the prefix the report puts in front: it names the key that was
        refused, because the prefix already carries the key the record ended up with.
    """
    return f"key {key!r} unusable ({error}); a key was generated instead"


def _with_memberships(
    reference: Reference, record: SourceRecord, collections: Literal["store", "ignore"]
) -> Reference:
    """Give one incoming reference the memberships the caller asked to keep.

    Parameters
    ----------
    reference : Reference
        The reference built from the record, not yet accepted.
    record : SourceRecord
        The record the Source handed over, which carries the memberships it found.
    collections : {"store", "ignore"}
        ``"store"`` keeps every membership the record carries; ``"ignore"`` keeps none.

    Returns
    -------
    Reference
        The same reference, so the caller builds and files it in one expression.
    """
    reference.collections = list(record.collections) if collections == "store" else []
    return reference


class Importing:
    """Reading a file into the library through the importer that claims it.

    The importers, the registry and the store are read from the context on every call.
    A reference is stored through the records collaborator, so an import goes through
    exactly the duplicate, key and merge rules as a direct ``add()``.

    Parameters
    ----------
    context : LibraryContext
        The live state the manager shares with its use cases.
    records : Records
        The collaborator that stores each imported entry.
    """

    def __init__(self, context: LibraryContext, records: Records) -> None:
        self._context = context
        self._records = records
        self._attachments = Attachments(context)

    def import_from(
        self, path: str | Path, *, fmt: str | None = None, enrich: bool | None = None
    ) -> ImportReport:
        """Import records from a file.

        Parameters
        ----------
        path : str or pathlib.Path
            The file. Its suffix narrows the field; when several importers claim it, the
            file's head selects among them. Ignored when ``fmt`` names an importer.
        fmt : str, optional
            Import with the importer registered under this name. Defaults to ``None``,
            which detects the format from the file.
        enrich : bool, optional
            Resolve every identifier the importer supplied and merge the result.
            Defaults to the importer's ``enrich_by_default``.

        Returns
        -------
        ImportReport
            ``added``, ``merged``, ``skipped``, ``duplicates`` and ``warnings``.
        """
        source = Path(path)
        notes: tuple[str, ...] = ()
        if fmt is not None:
            importer = next(
                (candidate for candidate in self._context.importers if candidate.name == fmt),
                None,
            )
            if importer is None:
                known = ", ".join(sorted(candidate.name for candidate in self._context.importers))
                raise ValueError(
                    f"no importer named {fmt!r}: known importers are {known or 'none installed'}"
                )
        else:
            selection = choose(self._context.importers, source)
            if selection.importer is None:
                report = ImportReport(source=source, warnings=list(selection.warnings))
                report.skipped.append(str(source))
                return report
            importer = selection.importer
            notes = selection.warnings

        # An importer that reads identifiers scans with the same registry the manager
        # resolves with, so what it finds is exactly what the installation can resolve.
        if hasattr(importer, "registry"):
            importer.registry = self._context.registry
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
            payload = entry if entry.source else replace(entry, source=importer.name)
            try:
                reference = self._records.accept(
                    reference_from(payload, key=entry.key, type=entry.type),
                    requested_key=entry.key,
                )
            except ValueError as error:
                # A key that cannot be a directory name costs the key, not the entry.
                note = _unusable_key_note(entry.key, error)
                reference = self._records.accept(
                    reference_from(payload, key="", type=entry.type), requested_key=None
                )
                _report_record_warnings(report, reference.citation_key, [note])
            _report_record_warnings(report, reference.citation_key, entry.warnings)
            if self._context.last_merge is not None:
                report.merged.append(reference.id)
            else:
                report.added.append(reference.id)

            if enrich:
                for identifier in _supplied_identifiers(entry, self._context.registry):
                    resolved = self._records.add(identifier=identifier, type=reference.type)
                    resolution = self._context.last_resolution
                    if resolution is not None and resolution.error is not None:
                        report.warnings.append(f"{identifier}: {resolution.error}")
                    elif resolution is not None:
                        report.warnings.extend(resolution.notes)
                    if resolved is not None and resolved.id != reference.id:
                        report.merged.append(resolved.id)

        return report

    def import_source(
        self, name: str, *, collections: Literal["store", "ignore"] = "store"
    ) -> ImportReport:
        """Import every record a registered Source hands over.

        Parameters
        ----------
        name : str
            The name the Source registered under. An unknown name raises and lists the
            names the installation provides.
        collections : {"store", "ignore"}, optional
            ``"store"`` (the default) files each record in the Collections the Source
            supplied; ``"ignore"`` drops every membership before the record is accepted.

        Returns
        -------
        ImportReport
            ``added``, ``merged``, ``files``, ``warnings``, ``file_records`` and
            ``record_warnings``. What a Source could not read is named in ``warnings``;
            ``skipped`` stays empty because it counts a file that carried nothing. A
            Source that read nothing returns an empty report rather than raising. A
            warning about one record follows the key the record was accepted under and is
            also in ``record_warnings`` under that key; an import that dropped
            Collections names each record and the number of memberships it lost.

        Raises
        ------
        ValueError
            If no Source is registered under ``name``, or ``collections`` is neither
            ``"store"`` nor ``"ignore"``.
        """
        if collections not in ("store", "ignore"):
            raise ValueError(f"collections must be 'store' or 'ignore', not {collections!r}")
        sources = self._context.registry.of("sources")
        source = next((candidate for candidate in sources.values() if candidate.name == name), None)
        if source is None:
            known = ", ".join(sorted(candidate.name for candidate in sources.values()))
            raise ValueError(
                f"no source named {name!r}: known sources are {known or 'none installed'}"
            )

        # Read the whole library before anything is written: a Source that raises costs
        # the import, never a half-written record. Materialising the records means a
        # Source that hands back a generator raises here, before any record is accepted —
        # the promise does not depend on a plugin honouring its own annotation.
        reading = source.read()
        records = tuple(reading.records)
        report = ImportReport(source_name=name, warnings=list(reading.warnings))

        for record in records:
            reference = self._accept_source_record(record, source.name, collections, report)
            _report_record_warnings(report, reference.citation_key, record.warnings)
            if collections == "ignore" and record.collections:
                count = len(record.collections)
                noun = "collection" if count == 1 else "collections"
                _report_record_warnings(report, reference.citation_key, [f"{count} {noun} dropped"])
            for source_file in record.files:
                try:
                    attachment = self._place(source_file, reference, source.name)
                except (OSError, ValueError) as error:
                    _report_record_warnings(report, reference.citation_key, [str(error)])
                    continue
                if attachment.path not in report.files:
                    report.files.append(attachment.path)
        return report

    def _accept_source_record(
        self,
        record: SourceRecord,
        source_name: str,
        collections: Literal["store", "ignore"],
        report: ImportReport,
    ) -> Reference:
        """Take one Source record through the ordinary accept path."""
        payload = record if record.source else replace(record, source=source_name)
        incoming = _with_memberships(
            reference_from(payload, key=record.key, type=record.type), record, collections
        )
        try:
            reference = self._records.accept(incoming, requested_key=record.key)
        except ValueError as error:
            # A key that cannot be a directory name costs the key, not the record.
            note = _unusable_key_note(record.key, error)
            incoming = _with_memberships(
                reference_from(payload, key="", type=record.type), record, collections
            )
            reference = self._records.accept(incoming, requested_key=None)
            _report_record_warnings(report, reference.citation_key, [note])
        if self._context.last_merge is not None:
            report.merged.append(reference.id)
        else:
            report.added.append(reference.id)
            if record.file_record:
                report.file_records.append(reference.id)
        return reference

    def _place(self, source_file: SourceFile, reference: Reference, source_name: str) -> Attachment:
        """Put one Source file where its rule says: copied in, produced, or linked."""
        if source_file.content is not None:
            return self._attachments.attach_bytes(
                reference.citation_key, source_file.name, source_file.content, source_name
            )
        assert source_file.path is not None
        if not source_file.managed:
            return self._attachments.link(
                reference.citation_key, source_file.path, source_name, sha256=source_file.sha256
            )
        return self._attachments.attach(
            reference.citation_key, source_file.path, source_name, name=source_file.name or None
        )

    def _attached_reference(self, path: Path) -> Reference | None:
        """The reference whose attachment already holds these bytes, if any."""
        try:
            digest = _file_digest(path)
        except OSError:
            return None
        for reference in self._context.repository.all():
            if any(attachment.sha256 == digest for attachment in reference.attachments):
                return reference
        return None
