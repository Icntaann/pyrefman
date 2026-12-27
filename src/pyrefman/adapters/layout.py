"""The default layout: one directory per record, named by a pattern."""

from __future__ import annotations

import unicodedata
from pathlib import Path
from typing import NamedTuple

from ..core.model import Reference
from ..core.patterns import Pattern, PatternError, _reference_fields, render

#: The file a record lives in, inside the directory the layout names.
RECORD_NAME = "refman.csl.yaml"


class _Rendered(NamedTuple):
    """A rendered pattern together with the pattern that produced it."""

    pattern: Pattern
    text: str


def _normalize_segment(value: str) -> str:
    """Reduce one name to a safe path segment, keeping readable letters and inner dots."""
    text = unicodedata.normalize("NFC", value)
    cleaned: list[str] = []
    for character in text:
        if character.isalnum() or character in {"-", "_", "."}:
            cleaned.append(character)
        elif cleaned and cleaned[-1] != "_":
            cleaned.append("_")
    return "".join(cleaned).strip("_-.")


def _normalized_name(rendered: _Rendered, *, nested: bool, kind: str) -> str:
    """Normalize a format string's result into safe path segments."""
    parts = rendered.text.split("/") if nested else [rendered.text]
    segments = [segment for segment in map(_normalize_segment, parts) if segment]
    if not segments:
        raise PatternError(
            f"pattern {rendered.pattern!r} produced no usable {kind} name: {rendered.text!r}"
        )
    return "/".join(segments)


def _checked_path(
    rendered: _Rendered,
    *,
    base: Path,
    kind: str,
    one_name: bool,
    container: str,
) -> Path:
    """Accept a callable's finished path only inside the directory that owns it."""
    relative = Path(rendered.text)
    is_single_name = (
        len(relative.parts) == 1
        and relative.parts[0] not in {".", ".."}
        and "/" not in rendered.text
    )
    if (
        not relative.parts
        or relative.is_absolute()
        or ".." in relative.parts
        or (one_name and not is_single_name)
    ):
        wanted = "one file name" if one_name else "a relative path"
        raise PatternError(
            f"{kind} pattern {rendered.pattern!r} must return {wanted} inside {base}: "
            f"{rendered.text!r}"
        )
    target = base / relative
    resolved = target.resolve()
    resolved_base = base.resolve()
    contained = (
        resolved.parent == resolved_base if one_name else resolved.is_relative_to(resolved_base)
    )
    if not contained:
        raise PatternError(
            f"{kind} pattern {rendered.pattern!r} escapes {container}: {rendered.text!r}"
        )
    return target


class DefaultLayout:
    """One directory per record: ``<root>/<pattern>/refman.csl.yaml``.

    Both the directory and the attachment name follow ADR-0005: a ``Pattern`` is a
    format string over the record's raw fields, or a callable taking them as keywords.
    Format strings are normalized for their destination; callables return the finished
    name and are checked only at the boundary.

    Parameters
    ----------
    root : str or pathlib.Path
        The library's root directory. Created on demand, not in the constructor.
    pattern : Pattern, default: ``"{id}_{given}_{family}_{year}"``
        Names the directory. Reads ``{id}`` (the identity without its dashes),
        ``{given}`` and ``{family}`` (the first author's raw names), ``{year}``,
        ``{key}`` and ``{type}``; a missing field is empty. A format string renders raw
        values, splits on ``/`` into nested segments and normalizes each segment to safe
        path characters (letters, digits, hyphens, underscores and inner dots, trimming
        edge dots, hyphens and underscores), so ``Müller`` stays readable and spaces
        become underscores. A callable receives the same fields as keywords and returns a
        relative path inside the root; its result is checked, not normalized. The default
        joins them so the directory is readable while the identity keeps it unique; a
        layout that includes ``{key}`` moves on rename, while any layout needs
        ``organize()`` after a change to a field it names.
    attachment_pattern : Pattern, default: ``"{original}{ext}"``
        Names an attached file. Reads ``{original}`` and ``{ext}`` in addition to the
        record's fields. A format string yields one safe file name with inner dots and
        its extension kept (edge dots are trimmed), so ``my paper.pdf`` becomes
        ``my_paper.pdf``; a callable receives the same keywords and must return one file
        name inside the record directory.
    rename_attachments : bool, default: True
        Whether the pattern is applied at all. ``False`` keeps the name a file arrived
        with.
    """

    def __init__(
        self,
        root: str | Path,
        pattern: Pattern = "{id}_{given}_{family}_{year}",
        *,
        #: The file keeps the name it arrived with: a metadata-derived name would
        #: reintroduce drift into a layout that already follows author and year.
        attachment_pattern: Pattern = "{original}{ext}",
        rename_attachments: bool = True,
    ) -> None:
        self.root = Path(root)
        self.pattern = pattern
        self.attachment_pattern = attachment_pattern
        self.rename_attachments = rename_attachments

    def fields_for(self, reference: Reference) -> dict[str, str]:
        """The raw fields a pattern reads.

        ``id`` is the identity without its dashes. Sixteen hex characters are enough
        that a collision is not worth a check: at ten thousand records the chance is
        below one in a hundred billion. ``given`` and ``family`` are the first author's
        raw names; a corporate author's ``literal`` fills ``family``, and a missing part
        is empty. ``year`` is the issued year, ``key`` the citation key and ``type`` the
        CSL type. Values stay raw: the destination normalizes the rendered name, so
        ``{family}`` reads the same here and in a citation key. The default pattern joins
        ``id``, ``given``, ``family`` and ``year``; a save that changes one of them
        relocates the record, and ``organize()`` repairs a layout change or an external
        move.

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
        return _reference_fields(reference)

    def directory_for(self, reference: Reference) -> Path:
        """Return the directory that belongs to one record.

        Parameters
        ----------
        reference : Reference
            The record to place.

        Returns
        -------
        pathlib.Path
            The pattern rendered against :meth:`fields_for`. A format string is
            normalized into safe segments beneath :attr:`root`; a callable result is
            checked as a relative path inside it. Not created.

        Raises
        ------
        PatternError
            If a format string produces no usable segment or a callable returns a path
            that is absolute or leaves the root.
        """
        rendered = _Rendered(self.pattern, render(self.pattern, **self.fields_for(reference)))
        if callable(self.pattern):
            return _checked_path(
                rendered,
                base=self.root,
                kind="layout",
                one_name=False,
                container=f"the library at {self.root}",
            )
        return self.root / _normalized_name(rendered, nested=True, kind="directory")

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
            The wanted name, inside :meth:`directory_for`. A format string is normalized
            to one safe file name; a callable result must be one file name inside the
            record directory and is not normalized again. A taken name is resolved by
            the repository, not here.

        Raises
        ------
        PatternError
            If a format string produces no usable file name or a callable returns an
            absolute path, a separator or a name that leaves the record directory.
        """
        source = Path(source)
        record_dir = self.directory_for(reference)
        if not self.rename_attachments:
            return record_dir / source.name
        fields = self.fields_for(reference) | {"original": source.stem, "ext": source.suffix}
        rendered = _Rendered(self.attachment_pattern, render(self.attachment_pattern, **fields))
        if callable(self.attachment_pattern):
            return _checked_path(
                rendered,
                base=record_dir,
                kind="attachment",
                one_name=True,
                container=f"the record directory {record_dir}",
            )
        return record_dir / _normalized_name(rendered, nested=False, kind="attachment")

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
