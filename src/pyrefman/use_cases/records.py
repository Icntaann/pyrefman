"""The record lifecycle: adding, finding, renaming and folding references."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from ..core.keys import ensure_unique
from ..core.matching import normalise_title
from ..core.merge import MergeReport
from ..core.merge import merge as merge_references
from ..core.model import KEY_PATTERN, Reference, validate_key
from ..core.payload import FieldPayload, reference_from
from ..core.query import MATCH_ALL, Query, matching
from ..core.resolution import ResolutionReport, resolve
from .context import LibraryContext


def _in_collection(reference: Reference, collection: str) -> bool:
    """Whether a reference is filed in ``collection`` or anywhere beneath it.

    The separator is part of the prefix, so ``Konferenzen`` covers
    ``Konferenzen/2024`` but not ``Konferenzen2``. The stored path is what it is:
    membership of a parent is a search rule, not a column written into the record.
    """
    wanted = collection.rstrip("/")
    beneath = wanted + "/"
    return any(path == wanted or path.startswith(beneath) for path in reference.collections)


class Records:
    """Creating, finding, renaming and merging the records in one library.

    Every call reads the store and the settings from the context, so a caller who swaps
    either one between calls gets the new one. The context also holds the duplication
    index, which this collaborator keeps in step with the store.

    Parameters
    ----------
    context : LibraryContext
        The live state the manager shares with its use cases.
    """

    def __init__(self, context: LibraryContext) -> None:
        self._context = context

    def add(
        self,
        fields: dict[str, Any] | None = None,
        *,
        type: str = "article",
        key: str | None = None,
        source: str = "manual",
        identifier: str | None = None,
        collections: list[str] | None = None,
    ) -> Reference | None:
        """Create a reference, or fold it into the one that already describes the work.

        Parameters
        ----------
        fields : dict, optional
            CSL fields of the work. Required unless ``identifier`` is given.
        type : str, optional
            CSL type, default ``"article"``. A resolver may override it.
        key : str, optional
            Citation key. Derived from author and year when omitted.
        source : str, optional
            Where the values came from. Default ``"manual"``.
        identifier : str, optional
            A DOI, ISBN or arXiv id, resolved through the resolver stage.
        collections : list of str, optional
            Slash-separated paths of the places to file the reference in, such as
            ``["Konferenzen/2024"]``. Filing never moves a file. Defaults to none.

        Returns
        -------
        Reference or None
            The new reference, the one it folded into, or ``None`` when the identifier
            could not be resolved.
        """
        self._context.last_collision = None
        self._context.last_merge = None
        self._context.last_resolution = None

        payload: FieldPayload
        scheme: str | None = None
        if identifier is not None:
            resolution = self._resolve(identifier)
            self._context.last_resolution = resolution
            if not resolution.ok:
                return None
            resolved_type = resolution.fields.get("type")
            if isinstance(resolved_type, str):
                type = resolved_type
            payload = resolution
            scheme = resolution.scheme
        else:
            if fields is None:
                raise ValueError("add() needs fields or an identifier")
            payload = FieldPayload(fields=fields, source=source)

        if key:
            validate_key(key)

        incoming = reference_from(payload, key=key or "", type=type)
        incoming.collections = list(collections or [])
        if scheme is not None:
            # The scheme outranks the resolver's own name when fields compete.
            for name in incoming.provenance:
                incoming.provenance[name]["scheme"] = scheme
        return self.accept(incoming, requested_key=key)

    def accept(self, incoming: Reference, *, requested_key: str | None) -> Reference:
        """Fold a prepared reference into the library: duplicate check, key, write.

        Parameters
        ----------
        incoming : Reference
            The reference to store, with its citation key still empty when the caller
            named none.
        requested_key : str or None
            The key the caller asked for, or ``None`` to derive one.

        Returns
        -------
        Reference
            The stored reference, which is the existing one when the bytes describe a
            work the library already holds.

        Raises
        ------
        ValueError
            If the key cannot become a directory name. The caller decides whether that
            costs the entry or only the key.
        """
        if incoming.citation_key:
            validate_key(incoming.citation_key)
        # Each entry starts clean: the import loop reads these to sort the entry's fate.
        self._context.last_collision = None
        self._context.last_merge = None
        duplicate = self._duplicate_of(incoming)
        if duplicate is not None:
            merged, report = self._fold(duplicate, incoming)
            self._context.repository.save(merged)
            self._context.index(merged)
            self._context.last_merge = report
            return merged

        taken = frozenset(self._context.repository.keys())
        requested = requested_key or self._context.key_fn(incoming, taken)
        if self._context.unique_keys:
            used, collided_with = ensure_unique(requested, taken)
            if collided_with is not None:
                self._context.last_collision = (collided_with, used)
        else:
            used = requested

        incoming.citation_key = used
        self._context.repository.save(incoming)
        self._context.index(incoming)
        return incoming

    def find(
        self, query: str | Query = MATCH_ALL, *, collection: str | None = None
    ) -> list[Reference]:
        """Search the library.

        Parameters
        ----------
        query : str or Query, optional
            The question. Text is read as a term: it is folded and looked for in the
            title, the keys and aliases, the names and the identifiers of each record. A
            :class:`Query <pyrefman.core.query.Query>` value is taken as it is. The empty
            default matches every record, so a collection search need name none.
        collection : str, optional
            A collection path. Only records filed in it or anywhere beneath it are
            returned; ``Konferenzen`` finds ``Konferenzen/2024`` but not
            ``Konferenzen2``. A record's own paths are never rewritten.

        Returns
        -------
        list of Reference
            Every reference that matches, most specific match first.
        """
        parsed = Query.from_text(query) if isinstance(query, str) else query
        candidates = (
            reference
            for reference in self._context.repository.all()
            if collection is None or _in_collection(reference, collection)
        )
        return matching(candidates, parsed)

    def rename(self, current_key: str, new_key: str) -> Reference:
        """Give a reference a new citation key, keeping the old one as an alias.

        Parameters
        ----------
        current_key : str
            Key or alias the reference is known by now.
        new_key : str
            The key it should be known by.

        Returns
        -------
        Reference
            The stored reference, with attachments already moved if the layout asked for
            it.

        Raises
        ------
        KeyError
            If no reference carries ``current_key``.
        ValueError
            If ``new_key`` is taken or malformed.
        """
        repository = self._context.repository
        reference = repository.find_by_key(current_key)
        if reference is None:
            raise KeyError(current_key)

        taken = repository.keys() - set(reference.all_keys())
        if new_key in taken:
            raise ValueError(f"citation key {new_key!r} is already taken")

        # Record first, index second: a failed write must not leave the index ahead.
        renamed = reference.with_key(new_key)
        repository.save(renamed)
        self._context.rebuild_lookups()
        # save() may have relocated the record and its files; return the stored object.
        return repository.get(renamed.id) or renamed

    def merge(self, keep_key: str, other_key: str) -> MergeReport:
        """Fold one reference into another.

        Parameters
        ----------
        keep_key : str
            Key of the reference that survives.
        other_key : str
            Key of the reference that is folded in and deleted.

        Returns
        -------
        MergeReport
            What was taken over, what was kept, and which aliases were added.

        Raises
        ------
        KeyError
            If no reference carries one of the keys.
        ValueError
            If both keys name the same reference.
        """
        repository = self._context.repository
        keep = repository.find_by_key(keep_key)
        other = repository.find_by_key(other_key)
        if keep is None:
            raise KeyError(keep_key)
        if other is None:
            raise KeyError(other_key)
        if keep.id == other.id:
            raise ValueError("cannot merge a reference into itself")

        merged, report = self._fold(keep, other)
        # The survivor must own the folded reference's files before its directory goes.
        merged = self._adopt_files(merged, other)
        # Record first, then forget the folded one: a crash leaves a duplicate, not a gap.
        repository.save(merged)
        repository.delete(other)
        self._context.rebuild_lookups()
        self._context.last_merge = report
        return report

    def _resolve(self, identifier: str) -> ResolutionReport:
        """Ask a resolver for the fields of an identifier, best priority first."""
        return resolve(
            identifier,
            kinds=self._context.registry.of("identifiers"),
            resolvers=list(self._context.registry.of("resolvers").values()),
        )

    def _duplicate_of(self, incoming: Reference) -> Reference | None:
        """The stored reference these fields describe, if the library holds one."""
        for identifier in incoming.identifiers():
            known = self._context.by_identifier.get(identifier)
            if known is not None:
                return self._context.repository.get(known)

        title = normalise_title(incoming.title)
        if title:
            known = self._context.by_title.get(title)
            if known is not None:
                return self._context.repository.get(known)
        return None

    def _adopt_files(self, merged: Reference, folded: Reference) -> Reference:
        """Move a folded reference's managed attachments into the survivor's directory."""
        adopt = getattr(self._context.repository, "adopt", None)
        if adopt is None or not folded.attachments:
            return merged

        known = {attachment.sha256 for attachment in merged.attachments} - {
            attachment.sha256 for attachment in folded.attachments
        }
        attachments = []
        for attachment in merged.attachments:
            if attachment.managed and attachment.sha256 not in known:
                attachment = adopt(merged, attachment)
            attachments.append(attachment)
        return replace(merged, attachments=attachments)

    def _fold(self, keep: Reference, other: Reference) -> tuple[Reference, MergeReport]:
        """Merge and drop aliases another reference already holds."""
        merged, report = merge_references(keep, other)
        blocked = self._context.repository.keys() - set(keep.all_keys()) - set(other.all_keys())
        kept = [
            alias for alias in merged.aliases if alias not in blocked and KEY_PATTERN.match(alias)
        ]
        dropped = [alias for alias in report.aliases_added if alias not in kept]
        merged.aliases = kept
        report.aliases_added = [alias for alias in report.aliases_added if alias in kept]
        report.aliases_dropped = dropped
        return merged, report
