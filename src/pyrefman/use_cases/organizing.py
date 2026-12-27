"""Organising a library: where records sit, what drifted, and the repair for both."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from ..adapters import RECORD_NAME
from ..core.conformance import ConformanceReport, Misplaced
from ..core.organize import Move, OrganizeReport
from ..core.reconcile import ReconcileReport
from ..ports import AttachmentLayout, Organizer, SearchStatusProvider
from ._paths import attachment_moves, attachment_paths, record_move, record_path
from .context import LibraryContext


class Organizing:
    """Placing records on the layout in force and reporting what does not follow it.

    ``organize`` is the repair; ``reconcile`` and ``check`` are the two questions it
    answers. The store and the layout are read from the context on every call, so a
    caller who swaps either one between calls gets the new one.

    Parameters
    ----------
    context : LibraryContext
        The live state the manager shares with its use cases.
    """

    def __init__(self, context: LibraryContext) -> None:
        self._context = context

    def organize(self, dry_run: bool = False, *, key: str | None = None) -> OrganizeReport:
        """Move every record, or one selected record, onto the layout currently in force.

        Parameters
        ----------
        dry_run : bool, optional
            Plan only: report the moves and renames without performing them.
        key : str, optional
            Citation key or alias of the one record to plan and repair. Defaults to
            ``None``, which plans and repairs the whole library.

        Returns
        -------
        OrganizeReport
            ``moves`` for records, ``renames`` for attachments.

        Raises
        ------
        KeyError
            If a selector is supplied and no record carries it.
        NotImplementedError
            If the store has no ``Organizer`` capability, checked before the selector
            is resolved.
        """
        repository = self._context.repository
        if not isinstance(repository, Organizer):
            raise NotImplementedError("this repository has no records to move")

        if key is None:
            references = repository.all()
        else:
            selected = repository.find_by_key(key)
            if selected is None:
                raise KeyError(key)
            references = [selected]

        report = OrganizeReport()
        layout = self._context.layout
        if dry_run:
            for reference in references:
                current_path = record_path(repository, reference)
                report.moves.extend(record_move(current_path, layout.record_for(reference)))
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

        for reference in references:
            before = attachment_paths(layout, reference)

            move = repository.organize(reference)
            if move is not None:
                report.moves.append(Move(old=move[0], new=move[1]))

            # Without moving the record, its attachments may still be named by an older
            # pattern; organize is the repair, so it renames them too.
            rename = getattr(repository, "rename_attachment", None)
            current = repository.find_by_key(reference.citation_key) or reference
            if rename is not None:
                renamed = [rename(current, attachment) for attachment in current.attachments]
                if renamed != current.attachments:
                    current = replace(current, attachments=renamed)
                    repository.save(current)

            # Report every attachment whose path changed, including files carried along
            # by a record move or renamed by the attachment pattern.
            report.renames.extend(attachment_moves(layout, before, current))
        return report

    def reconcile(self) -> ReconcileReport:
        """Report what happened while nobody looked: missing, changed, adopted, orphaned.

        Returns
        -------
        ReconcileReport
            Four lists of findings, plus ``total`` and ``clean``.
        """
        return self._context.repository.reconcile()

    def check(self) -> ConformanceReport:
        """Report the layout and what answers a query.

        Returns
        -------
        ConformanceReport
            ``misplaced`` for files at the wrong path or under the wrong name, ``unknown``
            for files inside a record's directory that the library never wrote, and
            ``search`` for what answers queries when the repository can say. A repository
            with no files to check reports no layout finding and no raise.
        """
        repository = self._context.repository
        report = ConformanceReport()
        if isinstance(repository, SearchStatusProvider):
            report.search = repository.search_status()

        path_of = getattr(repository, "path_of", None)
        if path_of is None:
            return report

        for reference in repository.all():
            current = path_of(reference)
            expected = self._context.layout.record_for(reference)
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
            layout = self._context.layout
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
