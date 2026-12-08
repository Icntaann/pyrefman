"""Importing records from a file, in whatever format a plugin reads."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from ..core.importing import ImportedEntry, ImportReport
from ..core.model import Reference
from ..core.payload import reference_from
from ..core.resolution import Identifier
from ..core.selection import choose
from ..plugins import Registry
from .attachments import _file_digest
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
            report.warnings.extend(entry.warnings)
            payload = entry if entry.source else replace(entry, source=importer.name)
            try:
                reference = self._records.accept(
                    reference_from(payload, key=entry.key, type=entry.type),
                    requested_key=entry.key,
                )
            except ValueError as error:
                # A key that cannot be a directory name costs the key, not the entry.
                report.warnings.append(f"{entry.key}: {error}; key generated instead")
                reference = self._records.accept(
                    reference_from(payload, key="", type=entry.type), requested_key=None
                )
            if reference is None:
                report.warnings.append(f"{entry.key}: nothing could be created")
                continue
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
