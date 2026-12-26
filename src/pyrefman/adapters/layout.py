"""The default layout: one directory per record, named by a pattern."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from ..core.model import Reference
from ..core.patterns import render

#: The file a record lives in, inside the directory the layout names.
RECORD_NAME = "refman.csl.yaml"


class DefaultLayout:
    """One directory per record: ``<root>/<pattern>/refman.csl.yaml``.

    Both the directory and the attachment name follow ADR-0005: a format string over
    the record's fields, or a callable taking them as keywords.

    Parameters
    ----------
    root : str or pathlib.Path
        The library's root directory. Created on demand, not in the constructor.
    pattern : str or callable, default: ``"{id}"``
        Names the directory. ``{id}`` is the identity without its dashes, which never
        changes; ``{key}``, ``{year}`` and ``{type}`` are allowed but drift when those
        values change.
    attachment_pattern : str or callable, default: ``"{original}{ext}"``
        Names an attached file. Reads ``{original}`` and ``{ext}`` in addition to the
        record's fields.
    rename_attachments : bool, default: True
        Whether the pattern is applied at all. ``False`` keeps the name a file arrived
        with.
    """

    def __init__(
        self,
        root: str | Path,
        pattern: str | Callable[..., str] = "{id}",
        *,
        #: The file keeps the name it arrived with: a key-derived name would reintroduce
        #: drift into a layout that is otherwise built on identity.
        attachment_pattern: str | Callable[..., str] = "{original}{ext}",
        rename_attachments: bool = True,
    ) -> None:
        self.root = Path(root)
        self.pattern = pattern
        self.attachment_pattern = attachment_pattern
        self.rename_attachments = rename_attachments

    def fields_for(self, reference: Reference) -> dict[str, str]:
        """What a pattern may use.

        ``id`` is the identity without its dashes. Sixteen hex characters are enough
        that a collision is not worth a check: at ten thousand records the chance is
        below one in a hundred billion. A layout built on ``key`` or ``year`` instead
        moves files whenever those change, which is allowed, but it needs ``organize()``
        afterwards.

        Parameters
        ----------
        reference : Reference
            The record to name.

        Returns
        -------
        dict of str
            ``id``, ``year``, ``key`` and ``type``, all as strings so a pattern never
            has to format a number differently.
        """
        return {
            "id": reference.id.replace("-", "")[:16],
            "year": reference.year,
            "key": reference.citation_key,
            "type": reference.type,
        }

    def directory_for(self, reference: Reference) -> Path:
        """Return the directory that belongs to one record.

        Parameters
        ----------
        reference : Reference
            The record to place.

        Returns
        -------
        pathlib.Path
            The pattern rendered against :meth:`fields_for`. Not created.
        """
        return self.root / render(self.pattern, **self.fields_for(reference))

    def attachment_for(self, reference: Reference, source: Path) -> Path:
        """Where an attachment's file goes, before collision handling.

        The file lives in the record's own directory, so a layout change carries it
        along.

        Parameters
        ----------
        reference : Reference
            The record the file will belong to.
        source : pathlib.Path
            The file being attached, which supplies the original name and suffix.

        Returns
        -------
        pathlib.Path
            The wanted name, inside :meth:`directory_for`. A taken name is resolved by
            the repository, not here.
        """
        source = Path(source)
        if not self.rename_attachments:
            name = source.name
        else:
            fields = self.fields_for(reference) | {"original": source.stem, "ext": source.suffix}
            name = render(self.attachment_pattern, **fields)
        return self.directory_for(reference) / name

    def record_for(self, reference: Reference) -> Path:
        """Return the file that holds one record.

        Parameters
        ----------
        reference : Reference
            The record to place.

        Returns
        -------
        pathlib.Path
            ``refman.csl.yaml`` inside :meth:`directory_for`.
        """
        return self.directory_for(reference) / RECORD_NAME
