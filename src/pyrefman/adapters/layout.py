"""The default layout: one directory per record, named by a pattern."""

from __future__ import annotations

import unicodedata
from pathlib import Path

from ..core.model import Reference
from ..core.patterns import Pattern, PatternError, _reference_fields, render

#: The file a record lives in, inside the directory the layout names.
RECORD_NAME = "refman.csl.yaml"


def _normalize_segment(value: str) -> str:
    """Reduce one name to a safe path segment, keeping readable letters and dots."""
    text = unicodedata.normalize("NFC", value)
    cleaned: list[str] = []
    for character in text:
        if character.isalnum() or character in {"-", "_", "."}:
            cleaned.append(character)
        elif cleaned and cleaned[-1] != "_":
            cleaned.append("_")
    return "".join(cleaned).strip("_-")


def _directory_name(rendered: str, pattern: Pattern) -> str:
    """Turn a rendered directory pattern into nested safe segments."""
    segments: list[str] = []
    for part in rendered.split("/"):
        segment = _normalize_segment(part)
        if segment and set(segment) != {"."}:
            segments.append(segment)
    if not segments:
        raise PatternError(f"pattern {pattern!r} produced no usable directory name: {rendered!r}")
    return "/".join(segments)


def _attachment_name(rendered: str, pattern: Pattern) -> str:
    """Turn a rendered attachment pattern into one safe file name."""
    name = _normalize_segment(rendered)
    if not name or set(name) == {"."}:
        raise PatternError(f"pattern {pattern!r} produced no usable attachment name: {rendered!r}")
    return name


def _checked_directory(root: Path, rendered: str, pattern: Pattern) -> Path:
    """Accept a callable's finished relative path only inside the library root."""
    relative = Path(rendered)
    if not relative.parts or relative.is_absolute() or ".." in relative.parts or "\\" in rendered:
        raise PatternError(
            f"layout pattern {pattern!r} must return a relative path inside {root}: {rendered!r}"
        )
    candidate = root / relative
    if not candidate.resolve().is_relative_to(root.resolve()):
        raise PatternError(
            f"layout pattern {pattern!r} escapes the library at {root}: {rendered!r}"
        )
    return candidate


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
        path characters (letters, digits, hyphens, underscores and dots), so ``Müller``
        stays readable and spaces become underscores. A callable receives the same
        fields as keywords and returns a relative path inside the root; its result is
        checked, not normalized. The default joins them so the directory is readable
        while the identity keeps it unique; a layout that includes ``{key}`` moves on
        rename, while any layout needs ``organize()`` after a change to a field it names.
    attachment_pattern : Pattern, default: ``"{original}{ext}"``
        Names an attached file. Reads ``{original}`` and ``{ext}`` in addition to the
        record's fields. A format string yields one safe file name with its extension
        kept, so ``my paper.pdf`` becomes ``my_paper.pdf``; a callable receives the same
        keywords and must return one file name inside the record directory.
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
        rendered = render(self.pattern, **self.fields_for(reference))
        if callable(self.pattern):
            return _checked_directory(self.root, rendered, self.pattern)
        return self.root / _directory_name(rendered, self.pattern)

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
        rendered = render(self.attachment_pattern, **fields)
        if callable(self.attachment_pattern):
            name = _checked_attachment_name(record_dir, rendered, self.attachment_pattern)
        else:
            name = _attachment_name(rendered, self.attachment_pattern)
        return record_dir / name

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


def _checked_attachment_name(record_dir: Path, rendered: str, pattern: Pattern) -> str:
    """Accept a callable's finished file name only inside the record directory."""
    relative = Path(rendered)
    if (
        len(relative.parts) != 1
        or relative.is_absolute()
        or relative.parts[0] in {".", ".."}
        or "/" in rendered
        or "\\" in rendered
    ):
        raise PatternError(
            f"attachment pattern {pattern!r} must return one file name inside {record_dir}: "
            f"{rendered!r}"
        )
    target = record_dir / rendered
    resolved = target.resolve()
    if resolved.parent != record_dir.resolve():
        raise PatternError(
            f"attachment pattern {pattern!r} escapes the record directory {record_dir}: {rendered!r}"
        )
    return rendered
