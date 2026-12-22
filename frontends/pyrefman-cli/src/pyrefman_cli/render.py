"""Deterministic plain-text rendering for the command line."""

from __future__ import annotations

import json
from typing import Any

from pyrefman import Attachment, Reference

#: How many characters of a title a one-line listing shows.
SHORT_TITLE_LIMIT = 60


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


def format_import_report(report: Any) -> str:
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


def _format_value(value: Any) -> str:
    """Write one field value: text as is, structured values as deterministic JSON."""
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def _format_attachment(attachment: Attachment) -> list[str]:
    """Write one attachment block."""
    return [
        f"  - path: {attachment.path}",
        f"    sha256: {attachment.sha256}",
        f"    added: {attachment.added}",
        f"    origin: {attachment.origin}",
        f"    managed: {str(attachment.managed).lower()}",
    ]
