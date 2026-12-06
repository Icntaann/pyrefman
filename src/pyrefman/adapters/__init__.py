"""Adapters: the directory-backed repository and the default layout."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import yaml

try:  # libyaml, when the wheel ships it: several times faster in both directions
    from yaml import CSafeDumper as _Dumper
    from yaml import CSafeLoader as _Loader
except ImportError:  # pragma: no cover - depends on how PyYAML was built
    from yaml import SafeDumper as _Dumper  # type: ignore[assignment]
    from yaml import SafeLoader as _Loader  # type: ignore[assignment]

from ..core.model import Attachment, Reference
from ..core.patterns import render
from ..core.reconcile import Finding, ReconcileReport
from ..ports import AttachmentLayout, Layout

RECORD_NAME = "refman.csl.yaml"

#: Where the repository remembers what it saw last time. Deleting it costs nothing
#: but one round of reports — the records are the truth, this is a memo.
INDEX_NAME = ".refman-index.json"

#: Saves append one line here instead of rewriting the whole index: at a few thousand
#: records the rewrite dominated the cost of ``add()``. Compacted on reconcile.
JOURNAL_NAME = ".refman-index.log"

#: Files the library keeps for itself. An attachment may not take their names.
RESERVED_NAMES = frozenset({RECORD_NAME, INDEX_NAME, JOURNAL_NAME})


#: A record whose mtime is this close to now may still be mid-write; hash it anyway.
RACY_SECONDS = 2.0


def _digest(path: Path) -> str:
    """sha256 of a file, read in chunks instead of into memory."""
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def free_path(target: Path, digest: str) -> Path:
    """A path that does not hold a *different* file.

    Parameters
    ----------
    target : pathlib.Path
        The name wanted.
    digest : str
        sha256 of the bytes that will sit there. It is what tells a harmless
        same-name collision from one that would lose a file.

    Returns
    -------
    pathlib.Path
        ``target`` when it is free or already holds these bytes, otherwise ``target``
        with a digest fragment appended and, if that is taken too, a counter. The
        previous single retry could still land on an occupied name and overwrite it.
    """
    candidate = target
    attempt = 1
    while candidate.exists() and _digest(candidate) != digest:
        suffix = f"-{digest[:8]}" if attempt == 1 else f"-{digest[:8]}-{attempt}"
        candidate = target.with_name(f"{target.stem}{suffix}{target.suffix}")
        attempt += 1
        if attempt > 100:  # pragma: no cover - a library this dense has other problems
            raise OSError(f"cannot find a free name for {target}")
    return candidate


def _unchanged(path: Path, entry: dict[str, str]) -> bool:
    """Whether the cached digest can be trusted without reading the file.

    Size and modification time decide; the digest stays the authority whenever either
    moved. A file modified within the last couple of seconds is hashed regardless,
    because a filesystem with coarse timestamps could otherwise hide an edit that
    kept the size.
    """
    try:
        info = path.stat()
    except OSError:
        return False
    if entry.get("size") != str(info.st_size) or entry.get("mtime_ns") != str(info.st_mtime_ns):
        return False
    written = time.time() - info.st_mtime
    return written > RACY_SECONDS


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
        moves files whenever those change — allowed, but it needs ``organize()``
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


class DirectoryRepository:
    """Records on disk, a cache beside them. The records are the truth.

    Every record is a file the user can read, edit and copy. The index is a memo of
    what the last run saw, so a change made while the tool was closed is still
    visible; deleting it costs one round of reports and nothing else.

    Parameters
    ----------
    layout : Layout
        Decides where a record and its files sit. A layout that also implements
        ``AttachmentLayout`` brings attachment naming and moving along with it.

    Attributes
    ----------
    layout : Layout
        The layout this repository writes through.
    """

    def __init__(self, layout: Layout) -> None:
        self.layout = layout
        self._items: dict[str, Reference] = {}
        #: Where each record currently sits, so a key change can drop the old file.
        self._paths: dict[str, Path] = {}
        #: What each record looked like when we last read or wrote it.
        self._digests: dict[str, str] = {}
        #: What the previous run saw: reference id -> {path, digest}.
        self._known: dict[str, dict[str, str]] = self._read_index()
        #: ``root + separator``, so the hot path can slice strings instead of building Paths.
        self._root_prefix = str(self.layout.root).rstrip(os.sep) + os.sep
        self.load()

    def load(self) -> None:
        """Read every record in the library.

        Returns
        -------
        None
            The records are remembered, not returned. A record that cannot be read is
            skipped, and a second record carrying an identity already read is skipped
            too: one corrupt file must not cost the other thousand.
        """
        for path in self.layout.root.rglob(RECORD_NAME):
            reference = self._read(path)
            if reference is None or reference.id in self._items:
                continue
            self._remember(reference, path)

    def save(self, reference: Reference) -> None:
        """Write a record, moving what has to move first.

        The file is written next to its destination and renamed into place, so a crash
        leaves either the old record or the new one, never half of either.

        Parameters
        ----------
        reference : Reference
            The record to write. Its key may have changed since it was read; managed
            files follow it to the new directory before the old one is removed.
        """
        path = self.layout.record_for(reference)
        previous = self._paths.get(reference.id)
        if previous is not None and previous != path:
            # A key change moves the directory; the library's own files move with it.
            reference = self._relocate(reference, previous.parent, path.parent)

        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(
            yaml.dump(reference.to_csl(), Dumper=_Dumper, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        os.replace(temporary, path)

        if previous is not None and previous != path and previous.exists():
            previous.unlink()
            try:
                previous.parent.rmdir()
            except OSError:
                pass
        self._items[reference.id] = reference
        self._paths[reference.id] = path
        self._digests[reference.id] = _digest(path)
        self._note(reference.id)

    def path_of(self, reference: Reference) -> Path | None:
        """Where a record currently sits.

        Parameters
        ----------
        reference : Reference
            The record to locate.

        Returns
        -------
        pathlib.Path or None
            The file on disk, or ``None`` for a record this repository never read.
            Useful for planning a move without performing one.
        """
        return self._paths.get(reference.id)

    def all(self) -> list[Reference]:
        """Every record this repository holds in memory.

        Returns
        -------
        list of Reference
            A copy of the list, not the store, so a caller can sort or filter it without
            disturbing the library.
        """
        return list(self._items.values())

    def get(self, reference_id: str) -> Reference | None:
        """One record, by identity.

        Parameters
        ----------
        reference_id : str
            The identity to look up.

        Returns
        -------
        Reference or None
            ``None`` when the library holds nothing under that identity.
        """
        return self._items.get(reference_id)

    def _relocate(self, reference: Reference, old_dir: Path, new_dir: Path) -> Reference:
        """Move a record's managed files with it and rewrite their paths.

        An unmanaged attachment points at a file the library does not own, so it stays
        where it is.
        """
        if old_dir == new_dir or not isinstance(self.layout, AttachmentLayout):
            return reference
        attachments = []
        for attachment in reference.attachments:
            if not attachment.managed:
                attachments.append(attachment)
                continue
            source = old_dir / Path(attachment.path).name
            target = new_dir / self.layout.attachment_for(reference, source).name
            if source.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(source), str(target))
            attachments.append(replace(attachment, path=self._store(target)))
        return replace(reference, attachments=attachments)

    def rename_attachment(self, reference: Reference, attachment: Attachment) -> Attachment:
        """Give a managed attachment the name the current layout asks for.

        Parameters
        ----------
        reference : Reference
            The record the file belongs to; it supplies the pattern's fields.
        attachment : Attachment
            The file to rename. An unmanaged one is returned unchanged: the library
            does not own it and must not rename it.

        Returns
        -------
        Attachment
            With the new stored path, or the same attachment when it already carries
            the wanted name or the file is gone.
        """
        if not attachment.managed or not isinstance(self.layout, AttachmentLayout):
            return attachment
        current = self.layout.root / Path(attachment.path)
        proposed = self.layout.attachment_for(reference, current)
        if proposed == current or not current.exists():
            return attachment
        target = free_path(proposed, attachment.sha256)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(current), str(target))
        return replace(attachment, path=self._store(target))

    def adopt(self, reference: Reference, attachment: Attachment) -> Attachment:
        """Move one attachment's file into this reference's directory.

        Used when a reference is folded into another: the survivor must own the file
        before the folded record's directory is removed.

        Parameters
        ----------
        reference : Reference
            The record that will own the file.
        attachment : Attachment
            The file to move, as the folded record stored it.

        Returns
        -------
        Attachment
            With the path the survivor stores. Collisions are resolved, so an
            existing file is never overwritten.
        """
        source = self.layout.root / Path(attachment.path)
        if isinstance(self.layout, AttachmentLayout):
            proposed = self.layout.attachment_for(reference, source)
        else:  # pragma: no cover - a layout without attachments cannot have produced one
            proposed = self.layout.directory_for(reference) / source.name
        target = free_path(proposed, attachment.sha256)
        if source.exists() and source != target:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(source), str(target))
        return replace(attachment, path=self._store(target))

    def organize(self, reference: Reference) -> tuple[Path, Path] | None:
        """Move a record onto its layout path.

        Moves only. A record the index does not know is left alone: organising must not
        invent records, and a caller who wants it written can call ``save``.

        Parameters
        ----------
        reference : Reference
            The record to place.

        Returns
        -------
        move : tuple of (pathlib.Path, pathlib.Path) or None
            ``(old, new)`` when the record moved, ``None`` when it already sat right
            or was unknown.
        """
        target = self.layout.record_for(reference)
        current = self._paths.get(reference.id)
        if current is None or current == target:
            return None

        target.parent.mkdir(parents=True, exist_ok=True)
        relocated = self._relocate(reference, current.parent, target.parent)
        shutil.move(str(current), str(target))
        try:
            current.parent.rmdir()
        except OSError:
            pass  # something else still lives there; the directory stays
        self._items[relocated.id] = relocated
        self._paths[relocated.id] = target
        self._digests[relocated.id] = _digest(target)
        self._note(relocated.id)
        return current, target

    def reconcile(self) -> ReconcileReport:
        """Compare the records on disk with what the last run saw.

        The comparison is against the cached index, not against this process's own
        memory, so a record deleted or edited while the tool was closed is a difference
        too. Reports, never repairs by guessing: a missing record stays reported until
        someone puts the file back, and an unreadable one is left alone.

        Returns
        -------
        ReconcileReport
            Missing, changed, adopted and orphaned findings, plus a refreshed cache.
            Nothing is deleted on the strength of a finding.
        """
        report = ReconcileReport()

        for reference_id, entry in self._known.items():
            known_path = self._resolve(entry.get("path", ""))
            if not entry.get("path") or not known_path.exists():
                report.missing.append(Finding(path=known_path, reference_id=reference_id))
                continue
            if _unchanged(known_path, entry):
                self._paths.setdefault(reference_id, known_path)
                self._digests.setdefault(reference_id, entry.get("digest", ""))
                continue
            try:
                digest = _digest(known_path)
            except OSError:
                report.orphaned.append(Finding(path=known_path, reference_id=reference_id))
                continue
            if digest == entry.get("digest"):
                self._paths.setdefault(reference_id, known_path)
                self._digests.setdefault(reference_id, digest)
                continue

            reference = self._read(known_path)
            if reference is None:
                report.orphaned.append(Finding(path=known_path, reference_id=reference_id))
                continue
            if reference.id != reference_id:
                # The identity was edited outside the tool: the cached entry is a ghost.
                self._forget(reference_id)
            self._remember_digest(reference.id, known_path, digest)
            report.changed.append(Finding(path=known_path, reference_id=reference.id))

        for reference_id, path in list(self._paths.items()):
            reference = self._items.get(reference_id)
            if reference is None or not path.exists():
                continue
            for attachment in reference.attachments:
                if not attachment.managed:
                    continue
                file_path = self.layout.root / attachment.path
                if not file_path.exists():
                    report.missing.append(Finding(path=file_path, reference_id=reference_id))
                elif _digest(file_path) != attachment.sha256:
                    report.changed.append(Finding(path=file_path, reference_id=reference_id))

        # Records on disk that the cache has never seen, including one left by another
        # machine or a hand copy.
        known_paths = {
            self._resolve(entry["path"]) for entry in self._known.values() if entry.get("path")
        }
        for path in self.layout.root.rglob(RECORD_NAME):
            if path in known_paths:
                continue
            reference = self._read(path)
            if reference is None:
                report.orphaned.append(Finding(path=path))
                continue
            try:
                digest = _digest(path)
            except OSError:
                report.orphaned.append(Finding(path=path, reference_id=reference.id))
                continue
            self._remember_digest(reference.id, path, digest)
            report.adopted.append(Finding(path=path, reference_id=reference.id))

        self._known = self._snapshot(report)
        self._compact()
        return report

    def _snapshot(self, report: ReconcileReport) -> dict[str, dict[str, str]]:
        """What to remember: everything on disk, plus what is still reported missing.

        A reference whose record was deleted keeps its entry, so the loss stays visible
        until someone restores the file. Anything else that vanished from the index —
        a ghost whose identity was edited elsewhere — is dropped rather than carried.
        """
        remembered = {
            reference_id: self._entry(reference_id, path)
            for reference_id, path in self._paths.items()
        }
        for finding in report.missing:
            if finding.reference_id is not None:
                entry = self._known.get(finding.reference_id)
                remembered[finding.reference_id] = entry or self._entry(
                    finding.reference_id, finding.path
                )
        return remembered

    def _note(self, reference_id: str) -> None:
        """Record one reference in the cache and persist it."""
        path = self._paths.get(reference_id)
        if path is None:
            return
        self._known[reference_id] = self._entry(reference_id, path)
        self._append_journal({reference_id: self._known[reference_id]})

    def _entry(self, reference_id: str, path: Path) -> dict[str, str]:
        """What the cache remembers about one record."""
        entry = {
            "path": self._store(path),
            "digest": self._digests.get(reference_id, ""),
            "size": "",
            "mtime_ns": "",
        }
        try:
            info = path.stat()
        except OSError:
            return entry
        entry["size"] = str(info.st_size)
        entry["mtime_ns"] = str(info.st_mtime_ns)
        return entry

    def _read_index(self) -> dict[str, dict[str, str]]:
        """Read the cache, ignoring anything that is not a usable entry.

        A corrupt cache costs one round of reports; it must never stop a library from
        opening.
        """
        try:
            data = json.loads(self._index_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        data.update(self._read_journal())
        read: dict[str, dict[str, str]] = {}
        for reference_id, entry in data.items():
            if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
                continue
            read[str(reference_id)] = {
                "path": str(entry["path"]),
                "digest": str(entry.get("digest", "")),
                "size": str(entry.get("size", "")),
                "mtime_ns": str(entry.get("mtime_ns", "")),
            }
        return read

    def _store(self, path: Path) -> str:
        """A path as the cache holds it: relative to the library root when possible.

        String slicing rather than ``Path.relative_to``: this runs once per record on
        every reconcile, and the Path machinery made it the most expensive line in the
        whole call.
        """
        root = self._root_prefix
        text = str(path)
        if text.startswith(root):
            return text[len(root) :].replace(os.sep, "/")
        return text

    def _resolve(self, stored: str) -> Path:
        candidate = Path(stored)
        return candidate if candidate.is_absolute() else self.layout.root / candidate

    def _append_journal(self, entries: dict[str, dict[str, str]]) -> None:
        try:
            with self._journal_path().open("a", encoding="utf-8") as journal:
                journal.write(json.dumps(entries, ensure_ascii=False) + "\n")
        except OSError:
            pass  # a read-only library still works, without cross-run detection

    def _read_journal(self) -> dict[str, dict[str, str]]:
        try:
            lines = self._journal_path().read_text(encoding="utf-8").splitlines()
        except OSError:
            return {}
        replayed: dict[str, dict[str, str]] = {}
        for line in lines:
            try:
                entries = json.loads(line)
            except ValueError:
                continue
            if isinstance(entries, dict):
                replayed.update(entries)
        return replayed

    def _compact(self) -> None:
        """Fold the journal into the index file and start a fresh one."""
        self._write_index()
        try:
            self._journal_path().unlink(missing_ok=True)
        except OSError:
            pass

    def _journal_path(self) -> Path:
        return self.layout.root / JOURNAL_NAME

    def _write_index(self) -> None:
        try:
            temporary = self._index_path().with_suffix(".tmp")
            temporary.write_text(
                json.dumps(self._known, indent=2, sort_keys=True, ensure_ascii=False),
                encoding="utf-8",
            )
            os.replace(temporary, self._index_path())
        except OSError:
            pass  # a read-only library still works, without cross-run detection

    def _index_path(self) -> Path:
        return self.layout.root / INDEX_NAME

    def _remember_digest(self, reference_id: str, path: Path, digest: str) -> None:
        """Re-read a record from disk: the in-memory copy is the stale one."""
        reference = self._read(path)
        if reference is None:
            return
        self._items[reference.id] = reference
        self._paths[reference.id] = path
        self._digests[reference.id] = digest

    def _read(self, path: Path) -> Reference | None:
        """A record, or ``None`` when the file carries no readable metadata."""
        try:
            return Reference.from_csl(yaml.load(path.read_text(encoding="utf-8"), Loader=_Loader))
        except (OSError, UnicodeDecodeError, yaml.YAMLError, KeyError, TypeError, AttributeError):
            return None

    def _remember(self, reference: Reference, path: Path) -> None:
        """Register what was just read, without touching the cached baseline.

        Refreshing the baseline here would erase exactly the difference reconcile is
        supposed to find.
        """
        self._items[reference.id] = reference
        self._paths[reference.id] = path
        self._digests[reference.id] = _digest(path)

    def _forget(self, reference_id: str) -> None:
        self._items.pop(reference_id, None)
        self._paths.pop(reference_id, None)
        self._digests.pop(reference_id, None)

    def delete(self, reference: Reference) -> None:
        """Forget a reference and remove its record.

        Parameters
        ----------
        reference : Reference
            The record to remove. Only files the library manages are deleted with it;
            an unmanaged attachment is somebody else's file.

        Notes
        -----
        The record goes first and its files second: a leftover file is reported by
        ``check()``, while a record pointing at deleted files would be a lie.
        """
        path = self._paths.pop(reference.id, None)
        self._items.pop(reference.id, None)
        self._digests.pop(reference.id, None)
        if path is not None:
            # The record went first: a leftover file is reported by check(), a record
            # pointing at deleted files would be a lie.
            for attachment in reference.attachments:
                if attachment.managed:
                    (path.parent / Path(attachment.path).name).unlink(missing_ok=True)
        # A merged-away reference must not be reported missing for the rest of time.
        self._known.pop(reference.id, None)
        self._compact()
        if path is not None and path.exists():
            path.unlink()
            try:
                path.parent.rmdir()
            except OSError:
                pass  # attachments still live there; the directory stays

    def find_by_key(self, key: str) -> Reference | None:
        """The record a citation key or alias names.

        Parameters
        ----------
        key : str
            A current key or an alias.

        Returns
        -------
        Reference or None
            ``None`` when no record answers to it.

        Notes
        -----
        Scans the in-memory records rather than an index. The record count is what a
        person maintains by hand, not a scraped corpus, so the linear walk is cheaper
        than keeping a second structure in step.
        """
        for reference in self._items.values():
            if key in reference.all_keys():
                return reference
        return None

    def keys(self) -> set[str]:
        """Every key and alias in use.

        Returns
        -------
        set of str
            So a caller deriving a new key can avoid the ones already taken.
        """
        collected: set[str] = set()
        for reference in self._items.values():
            collected.update(reference.all_keys())
        return collected
