"""Turn references, attachments and report dataclasses into JSON values."""

from __future__ import annotations

import json
from dataclasses import fields, is_dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

from pyrefman import Attachment, Reference

#: The attachment fields the CLI exposes, in the order JSON and text emit them.
ATTACHMENT_FIELDS: tuple[str, ...] = ("path", "sha256", "added", "origin", "managed")


def jsonable(value: Any) -> Any:
    """Convert a value into something ``json.dumps`` writes deterministically.

    Dataclass instances become objects of their public fields, paths become strings,
    dates become ISO 8601 text, and lists, tuples, sets and mappings are converted
    recursively.

    Parameters
    ----------
    value : Any
        The value to convert.

    Returns
    -------
    Any
        A value built from JSON primitives, lists and dictionaries.
    """
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if is_dataclass(value) and not isinstance(value, type):
        return {
            field.name: jsonable(getattr(value, field.name))
            for field in fields(value)
            if not field.name.startswith("_")
        }
    if isinstance(value, dict):
        return {str(key): jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(item) for item in value]
    if isinstance(value, (set, frozenset)):
        converted = [jsonable(item) for item in value]
        return sorted(converted, key=lambda item: json.dumps(item, sort_keys=True, default=str))
    return str(value)


def attachment_document(attachment: Attachment) -> dict[str, Any]:
    """Write one attachment in the CLI's JSON shape.

    Parameters
    ----------
    attachment : Attachment
        The attachment to write.

    Returns
    -------
    dict
        Exactly ``path``, ``sha256``, ``added``, ``origin`` and ``managed``.
    """
    return {name: getattr(attachment, name) for name in ATTACHMENT_FIELDS}


def reference_document(reference: Reference) -> dict[str, Any]:
    """Write one reference in the CLI's JSON shape.

    Parameters
    ----------
    reference : Reference
        The reference to write.

    Returns
    -------
    dict
        Exactly ``id``, ``citation_key``, ``type``, ``fields``, ``aliases``,
        ``collections`` and ``attachments``.
    """
    return {
        "id": reference.id,
        "citation_key": reference.citation_key,
        "type": reference.type,
        "fields": jsonable(reference.fields),
        "aliases": list(reference.aliases),
        "collections": list(reference.collections),
        "attachments": [attachment_document(item) for item in reference.attachments],
    }
