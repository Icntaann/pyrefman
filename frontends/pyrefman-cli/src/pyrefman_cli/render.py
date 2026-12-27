"""Deterministic plain-text rendering for the command line."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Protocol

from pyrefman import Attachment, Reference

from .serialize import ATTACHMENT_FIELDS

#: How many characters of a title a one-line listing shows.
SHORT_TITLE_LIMIT = 60


class _ImportReportLike(Protocol):
    """The import-report attributes the text renderer reads."""

    @property
    def source(self) -> Path | None: ...

    @property
    def source_name(self) -> str: ...

    @property
    def added(self) -> Sequence[str]: ...

    @property
    def merged(self) -> Sequence[str]: ...

    @property
    def skipped(self) -> Sequence[str]: ...

    @property
    def files(self) -> Sequence[str]: ...

    @property
    def file_records(self) -> Sequence[str]: ...

    @property
    def warnings(self) -> Sequence[str]: ...

    @property
    def record_warnings(self) -> Mapping[str, Sequence[str]]: ...


class _FieldDecisionLike(Protocol):
    """One merge field decision read by the text renderer."""

    @property
    def name(self) -> str: ...

    @property
    def outcome(self) -> str: ...

    @property
    def origin(self) -> str: ...

    @property
    def value(self) -> Any: ...

    @property
    def rejected(self) -> Any: ...


class _MergeReportLike(Protocol):
    """The merge-report attributes the text renderer reads."""

    @property
    def kept_id(self) -> str: ...

    @property
    def folded_id(self) -> str: ...

    @property
    def fields(self) -> Sequence[_FieldDecisionLike]: ...

    @property
    def attachments_added(self) -> int: ...

    @property
    def aliases_added(self) -> Sequence[str]: ...

    @property
    def aliases_dropped(self) -> Sequence[str]: ...


class _MoveLike(Protocol):
    """One planned move read by the organize renderer."""

    @property
    def old(self) -> Path: ...

    @property
    def new(self) -> Path: ...


class _MovePlanLike(Protocol):
    """The move-plan attributes the organize and update renderers read."""

    @property
    def moves(self) -> Sequence[_MoveLike]: ...

    @property
    def renames(self) -> Sequence[_MoveLike]: ...


class _OrganizeReportLike(_MovePlanLike, Protocol):
    """The organize-report attributes the text renderer reads."""

    @property
    def moved(self) -> int: ...


class _UpdateReportLike(_MovePlanLike, Protocol):
    """The update-report attributes the text renderer reads."""

    @property
    def reference(self) -> Reference: ...


class _FindingLike(Protocol):
    """One reconcile finding read by the text renderer."""

    @property
    def path(self) -> Path: ...

    @property
    def reference_id(self) -> str | None: ...


class _ReconcileReportLike(Protocol):
    """The reconcile-report attributes the text renderer reads."""

    @property
    def missing(self) -> Sequence[_FindingLike]: ...

    @property
    def changed(self) -> Sequence[_FindingLike]: ...

    @property
    def adopted(self) -> Sequence[_FindingLike]: ...

    @property
    def orphaned(self) -> Sequence[_FindingLike]: ...


class _MisplacedLike(Protocol):
    """One misplaced entry read by the check renderer."""

    @property
    def reference_id(self) -> str: ...

    @property
    def expected(self) -> Path: ...

    @property
    def actual(self) -> Path: ...

    @property
    def reason(self) -> str: ...


class _SearchStatusLike(Protocol):
    """The search status read by the check renderer."""

    @property
    def mode(self) -> str: ...

    @property
    def current(self) -> bool: ...

    @property
    def problem(self) -> str | None: ...


class _ConformanceReportLike(Protocol):
    """The conformance-report attributes the text renderer reads."""

    @property
    def misplaced(self) -> Sequence[_MisplacedLike]: ...

    @property
    def unknown(self) -> Sequence[Path]: ...

    @property
    def search(self) -> _SearchStatusLike | None: ...


def short_title(title: str, limit: int = SHORT_TITLE_LIMIT) -> str:
    """Collapse whitespace and shorten a title for one line of output.

    Parameters
    ----------
    title : str
        The raw title.
    limit : int, optional
        The most characters to return, ``SHORT_TITLE_LIMIT`` by default.

    Returns
    -------
    str
        The title with runs of whitespace collapsed; when it is longer than ``limit``,
        cut to fit with a trailing ``...``.
    """
    collapsed = " ".join(title.split())
    if len(collapsed) <= limit:
        return collapsed
    return collapsed[: limit - 3].rstrip() + "..."


def format_find(references: list[Reference]) -> str:
    """One plain line per reference: key, type, short title and year.

    Parameters
    ----------
    references : list of Reference
        The references, in the order the façade returned them.

    Returns
    -------
    str
        One line per reference, ending in a newline when there is at least one.
    """
    lines = []
    for reference in references:
        line = "  ".join(
            (
                reference.citation_key,
                reference.type,
                short_title(reference.title),
                reference.year,
            )
        ).rstrip()
        lines.append(line)
    return "\n".join(lines) + ("\n" if lines else "")


def format_reference(reference: Reference) -> str:
    """Render one reference as plain text: fields, collections and attachments.

    Parameters
    ----------
    reference : Reference
        The reference to show.

    Returns
    -------
    str
        The deterministic plain-text block, ending in a newline.
    """
    lines = [
        f"key: {reference.citation_key}",
        f"type: {reference.type}",
        "fields:",
    ]
    if reference.fields:
        for name in sorted(reference.fields):
            lines.append(f"  {name}: {_format_value(reference.fields[name])}")
    else:
        lines.append("  (none)")
    collections = ", ".join(reference.collections) or "none"
    lines.append(f"collections: {collections}")
    if reference.attachments:
        lines.append("attachments:")
        for attachment in reference.attachments:
            lines.extend(_format_attachment(attachment))
    else:
        lines.append("attachments: none")
    return "\n".join(lines) + "\n"


def format_import_report(report: _ImportReportLike) -> str:
    """Render an import report as a concise plain-text summary.

    Parameters
    ----------
    report : ImportReport
        The report returned by the facade's ``import_from`` or ``import_source``.

    Returns
    -------
    str
        One line naming the source, one count per list field, and the record
        warnings by key, ending in a newline.
    """
    if report.source is not None:
        source = str(report.source)
    else:
        source = report.source_name or "(none)"
    lines = [
        f"source: {source}",
        f"added: {len(report.added)}",
        f"merged: {len(report.merged)}",
        f"skipped: {len(report.skipped)}",
        f"files: {len(report.files)}",
        f"file_records: {len(report.file_records)}",
        f"warnings: {len(report.warnings)}",
    ]
    if report.record_warnings:
        lines.append("record_warnings:")
        for key, warnings in report.record_warnings.items():
            lines.append(f"  {key}: {len(warnings)}")
    else:
        lines.append("record_warnings: none")
    return "\n".join(lines) + "\n"


def format_attachment(attachment: Attachment) -> str:
    """Render one attachment as a plain-text block.

    Parameters
    ----------
    attachment : Attachment
        The attachment to show.

    Returns
    -------
    str
        One line per public field, ending in a newline.
    """
    return (
        "\n".join(f"{name}: {_attachment_value(attachment, name)}" for name in ATTACHMENT_FIELDS)
        + "\n"
    )


def format_merge_report(report: _MergeReportLike) -> str:
    """Render a merge report: identities, each field decision and alias counts.

    Parameters
    ----------
    report : MergeReport
        The report returned by the facade's ``merge``.

    Returns
    -------
    str
        The kept and folded identities, every decision with its outcome, origin,
        value and rejected value, then the attachment and alias counts, ending in a
        newline.
    """
    lines = [
        f"kept_id: {report.kept_id}",
        f"folded_id: {report.folded_id}",
        "fields:",
    ]
    if report.fields:
        for decision in report.fields:
            rejected = "none" if decision.rejected is None else _format_value(decision.rejected)
            lines.extend(
                (
                    f"  {decision.name}: {decision.outcome}",
                    f"    origin: {decision.origin}",
                    f"    value: {_format_value(decision.value)}",
                    f"    rejected: {rejected}",
                )
            )
    else:
        lines.append("  (none)")
    aliases_added = ", ".join(report.aliases_added) or "none"
    aliases_dropped = ", ".join(report.aliases_dropped) or "none"
    lines.extend(
        (
            f"attachments_added: {report.attachments_added}",
            f"aliases_added: {aliases_added}",
            f"aliases_dropped: {aliases_dropped}",
        )
    )
    return "\n".join(lines) + "\n"


def _format_move_sections(
    moved: int, moves: Sequence[_MoveLike], renames: Sequence[_MoveLike]
) -> str:
    """Render the moved count and the move and rename sections."""
    lines = [f"moved: {moved}", "moves:"]
    if moves:
        lines.extend(f"  {move.old} -> {move.new}" for move in moves)
    else:
        lines.append("  (none)")
    lines.append("renames:")
    if renames:
        lines.extend(f"  {move.old} -> {move.new}" for move in renames)
    else:
        lines.append("  (none)")
    return "\n".join(lines) + "\n"


def format_organize_report(report: _OrganizeReportLike) -> str:
    """Render an organize report: moved count and the move and rename plan.

    Parameters
    ----------
    report : OrganizeReport
        The report returned by the facade's ``organize``.

    Returns
    -------
    str
        The moved count, then one ``old -> new`` line per move and rename, ending
        in a newline.
    """
    return _format_move_sections(report.moved, report.moves, report.renames)


def format_update_report(report: _UpdateReportLike) -> str:
    """Render an update report: the saved reference, then the actual path changes.

    Parameters
    ----------
    report : UpdateReport
        The report returned by the facade's ``update``.

    Returns
    -------
    str
        The saved reference in the ``show`` format, followed by the moved count
        and the move and rename sections, ending in a newline.
    """
    return format_reference(report.reference) + _format_move_sections(
        len(report.moves), report.moves, report.renames
    )


def format_reconcile_report(report: _ReconcileReportLike) -> str:
    """Render a reconcile report: one section per kind of finding.

    Parameters
    ----------
    report : ReconcileReport
        The report returned by the facade's ``reconcile``.

    Returns
    -------
    str
        A count and one line per finding naming its path and reference identity,
        ending in a newline.
    """
    lines: list[str] = []
    for label, findings in (
        ("missing", report.missing),
        ("changed", report.changed),
        ("adopted", report.adopted),
        ("orphaned", report.orphaned),
    ):
        lines.append(f"{label}: {len(findings)}")
        if findings:
            for finding in findings:
                reference_id = finding.reference_id if finding.reference_id is not None else "none"
                lines.append(f"  {finding.path} (reference_id: {reference_id})")
        else:
            lines.append("  (none)")
    return "\n".join(lines) + "\n"


def format_check_report(report: _ConformanceReportLike) -> str:
    """Render a conformance report: misplaced and unknown files plus search status.

    Parameters
    ----------
    report : ConformanceReport
        The report returned by the facade's ``check``.

    Returns
    -------
    str
        Misplaced entries with their paths, identity and reason, unknown paths, and
        the search mode, currency and problem, ending in a newline.
    """
    lines = [f"misplaced: {len(report.misplaced)}"]
    if report.misplaced:
        for item in report.misplaced:
            lines.append(
                f"  {item.actual} -> {item.expected} "
                f"(reference_id: {item.reference_id}, reason: {item.reason})"
            )
    else:
        lines.append("  (none)")
    lines.append(f"unknown: {len(report.unknown)}")
    if report.unknown:
        lines.extend(f"  {path}" for path in report.unknown)
    else:
        lines.append("  (none)")
    if report.search is None:
        lines.append("search: none")
    else:
        problem = report.search.problem if report.search.problem is not None else "none"
        lines.extend(
            (
                "search:",
                f"  mode: {report.search.mode}",
                f"  current: {str(report.search.current).lower()}",
                f"  problem: {problem}",
            )
        )
    return "\n".join(lines) + "\n"


def format_plugins(groups: dict[str, list[str]], warnings: list[str]) -> str:
    """Render the installed plugins: one line per group, then the warnings.

    Parameters
    ----------
    groups : dict
        Group name to the installed plugin names, already sorted. Every group is
        present, including an empty one.
    warnings : list of str
        The plugin load warnings reported by the manager.

    Returns
    -------
    str
        One ``group: names`` line per group, an empty group shown as ``(none)``,
        then either ``warnings: none`` or a ``warnings:`` header with one indented
        line per warning; ends in a newline.
    """
    lines = [
        f"{group}: {', '.join(names) if names else '(none)'}" for group, names in groups.items()
    ]
    if warnings:
        lines.append("warnings:")
        lines.extend(f"  {warning}" for warning in warnings)
    else:
        lines.append("warnings: none")
    return "\n".join(lines) + "\n"


def _format_value(value: Any) -> str:
    """Write one field value: text as is, structured values as deterministic JSON."""
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def _format_attachment(attachment: Attachment) -> list[str]:
    """Write one attachment block."""
    lines = []
    for index, name in enumerate(ATTACHMENT_FIELDS):
        prefix = "  - " if index == 0 else "    "
        lines.append(f"{prefix}{name}: {_attachment_value(attachment, name)}")
    return lines


def _attachment_value(attachment: Attachment, name: str) -> str:
    """Render one attachment field as text, lowercasing the boolean ``managed``."""
    value = getattr(attachment, name)
    if name == "managed":
        return str(value).lower()
    return str(value)
