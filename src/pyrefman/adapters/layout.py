"""The default layout: one directory per record, named by a pattern."""

from __future__ import annotations

import unicodedata
from collections.abc import Callable
from pathlib import Path

from ..core.model import Reference
from ..core.patterns import render

#: The file a record lives in, inside the directory the layout names.
RECORD_NAME = "refman.csl.yaml"


def _path_part(value: object) -> str:
    """Reduce one name to a single directory component without escaping the root."""
    text = unicodedata.normalize("NFC", str(value or ""))
    cleaned: list[str] = []
    for character in text:
        if character.isalnum() or character in {"-", "_"}:
            cleaned.append(character)
        elif cleaned and cleaned[-1] != "_":
            cleaned.append("_")
    return "".join(cleaned).strip("_-")


def _first_author_names(reference: Reference) -> tuple[str, str]:
    """The first author's given and family name, or empty strings."""
    authors = reference.fields.get("author")
    first = authors[0] if isinstance(authors, (list, tuple)) and authors else None
    if not isinstance(first, dict):
        return "", ""
    given = str(first.get("given") or "")
    family = str(first.get("family") or first.get("literal") or "")
    return _path_part(given), _path_part(family)


class DefaultLayout:
    """One directory per record: ``<root>/<pattern>/refman.csl.yaml``.

    Both the directory and the attachment name follow ADR-0005: a format string over
    the record's fields, or a callable taking them as keywords.

    Parameters
    ----------
    root : str or pathlib.Path
        The library's root directory. Created on demand, not in the constructor.
    pattern : str or callable, default: ``"{id}_{given}_{family}_{year}"``
        Names the directory. ``{id}`` is the identity without its dashes, which never
        changes; ``{given}`` and ``{family}`` are the first author's names; ``{year}``
        is the issued year. The default joins them so the directory is readable while
        the identity keeps it unique. Characters outside letters, digits, hyphens and
        underscores become underscores, and a missing part stays empty. ``{key}`` and
        ``{type}`` are allowed too; a layout that includes ``{key}`` moves on rename,
        while any layout needs ``organize()`` after a change to a field it names.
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
        pattern: str | Callable[..., str] = "{id}_{given}_{family}_{year}",
        *,
        #: The file keeps the name it arrived with: a metadata-derived name would
        #: reintroduce drift into a layout that already follows author and year.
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
        below one in a hundred billion. ``given`` and ``family`` are the first author's
        names, reduced to one safe path segment; a corporate author's ``literal`` fills
        ``family``, and a missing part is empty. ``year`` is the issued year, ``key``
        the citation key and ``type`` the CSL type. The default pattern joins ``id``,
        ``given``, ``family`` and ``year``; a save that changes one of them relocates
        the record, and ``organize()`` repairs a layout change or an external move.

        Parameters
        ----------
        reference : Reference
            The record to name.

        Returns
        -------
        dict of str
            ``id``, ``given``, ``family``, ``year``, ``key`` and ``type``, all as
            strings so a pattern never has to format a number differently.
        """
        given, family = _first_author_names(reference)
        return {
            "id": reference.id.replace("-", "")[:16],
            "given": given,
            "family": family,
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
