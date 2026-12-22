"""What a plugin says about fields, in one shape for both channels.

An importer and a resolver both answer the same question — which CSL fields describe this
work, and where did each value come from — so they hand back the same value. The ports stay
separate: one reads a file, the other asks a register, and their failures differ. What they
*return* is this.
"""

from dataclasses import dataclass, field
from typing import Any

from .model import MODEL_OWNED, Reference


@dataclass(frozen=True, kw_only=True)
class FieldPayload:
    """CSL fields plus their provenance. Carried by importers and resolvers alike.

    Attributes
    ----------
    fields : dict
        CSL fields, as the importer or Source spelled them. Identity keys are ignored when
        the record is built, so a payload may safely carry a whole item.
    origin : str
        The name recorded as provenance origin for every field without an override.
    field_origins : dict
        Per-field overrides of ``origin`` — a PDF that read the title from XMP and the
        author from the document information dictionary says so here.
    custom : dict
        Our own extra slots, stored under ``custom.refman``: identifiers CSL has no field
        for, and whatever an importer or Source wants remembered.
    foreign_custom : dict
        Other tools' keys under ``custom``, kept so a rewrite stays lossless.
    """

    fields: dict[str, Any] = field(default_factory=dict)
    origin: str = ""
    field_origins: dict[str, str] = field(default_factory=dict)
    custom: dict[str, Any] = field(default_factory=dict)
    foreign_custom: dict[str, Any] = field(default_factory=dict)


def split_custom(custom: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    """Split a CSL ``custom`` block into our slots, foreign keys, and what was ignored.

    Parameters
    ----------
    custom : dict
        The block as a file or a resolver handed it over. ``custom.refman`` is ours; every
        other key belongs to whoever wrote it.

    Returns
    -------
    extras : dict
        Our own slots, model-owned keys removed. Safe to store under ``custom.refman``.
    foreign : dict
        Every other key, ready for ``Reference.foreign_custom``.
    ignored : list of str
        Model-owned keys that were in the block. A file may not claim aliases, attachments,
        collections or provenance — those describe this record's place and history, and an
        attachment taken from a file would become deletable by this library.
    """
    ours = custom.get("refman")
    ours = ours if isinstance(ours, dict) else {}
    foreign = {name: value for name, value in custom.items() if name != "refman"}
    extras = {name: value for name, value in ours.items() if name not in MODEL_OWNED}
    ignored = sorted(set(ours) & MODEL_OWNED)
    return extras, foreign, ignored


def reference_from(payload: FieldPayload, *, key: str, type: str) -> Reference:
    """Build a fresh reference from what a plugin brought back.

    Parameters
    ----------
    payload : FieldPayload
        The fields and their provenance.
    key : str
        The citation key to start with. Empty means "derive one"; the library makes it
        unique before it writes.
    type : str
        CSL type. A payload that carries its own ``type`` field has it ignored here — the
        caller has already read it, because the model owns the slot.

    Returns
    -------
    Reference
        With a fresh identity, per-field provenance, and the payload's own slots under
        ``custom.refman``. Model-owned keys are not taken from the payload.
    """
    reference = Reference.create(
        type=type,
        citation_key=key,
        fields=payload.fields,
        origin=payload.origin,
        field_origins=payload.field_origins,
    )
    reference.refman_extra.update(
        {name: value for name, value in payload.custom.items() if name not in MODEL_OWNED}
    )
    reference.foreign_custom.update(payload.foreign_custom)
    return reference
