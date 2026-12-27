"""The record lifecycle: adding, finding, renaming and folding references."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from typing import Any

from ..core.keys import _derive_key, ensure_unique
from ..core.matching import normalise_title
from ..core.merge import MergeReport
from ..core.merge import merge as merge_references
from ..core.model import KEY_PATTERN, MODEL_OWNED, RESERVED, Reference, now, validate_key
from ..core.organize import UpdateReport
from ..core.payload import FieldPayload, reference_from
from ..core.query import MATCH_ALL, Query
from ..core.ranking import matching
from ..core.resolution import ResolutionReport, resolve
from ._paths import attachment_moves, attachment_paths, record_move, record_path
from .context import LibraryContext

#: Model-owned names a caller may not smuggle in through an update patch.
_MODEL_OWNED_NAMES = RESERVED | MODEL_OWNED


def _lookup_changed(before: Reference, after: Reference) -> bool:
    """Whether a saved record changed what the duplication index reads."""
    return set(before.identifiers()) != set(after.identifiers()) or normalise_title(
        before.title
    ) != normalise_title(after.title)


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
        origin: str = "manual",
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
            Citation key. Derived from the key pattern when omitted.
        origin : str, optional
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
            payload = FieldPayload(fields=fields, origin=origin)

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
        used, collision = self._key_for(incoming, requested_key, taken)
        incoming.citation_key = used
        self._context.repository.save(incoming)
        self._context.last_collision = collision
        self._context.index(incoming)
        return incoming

    def find(self, query: str | Query = MATCH_ALL) -> list[Reference]:
        """Search the library.

        Parameters
        ----------
        query : str or Query, optional
            The question. Text is read as a query: a bare word is folded and looked for in
            what the record carries, and ``field:value`` names one field and compares its
            value, with an operator after the colon where it names one. Adjacent words are
            conjoined, ``and``, ``or`` and ``not`` combine, ``or`` binds looser than the
            conjunction, parentheses group, and ``"…"`` holds a value with spaces. A
            :class:`Query <pyrefman.core.query.Query>` value is taken as it is. The empty
            default matches every record, so a collection search names
            ``collection:Konferenzen`` like any other field.

        Returns
        -------
        list of Reference
            Every reference that matches, most specific match first. The order is total and
            depends on the records and the question alone, so two calls and a reload agree;
            an empty query comes back in citation-key order.

        Raises
        ------
        QuerySyntaxError
            If the text does not form a query.
        """
        parsed = Query.from_text(query) if isinstance(query, str) else query
        searcher = self._context.searcher
        candidates = (
            searcher.candidates(parsed) if searcher is not None else self._context.repository.all()
        )
        return matching(candidates, parsed)

    def update(
        self,
        key: str,
        fields: dict[str, Any] | None = None,
        *,
        type: str | None = None,
        new_key: str | None = None,
        refresh_key: bool = False,
        origin: str = "manual",
    ) -> UpdateReport:
        """Change fields, type or key of an existing reference, repairing its paths.

        Parameters
        ----------
        key : str
            Key or alias the reference is known by.
        fields : dict, optional
            CSL fields to change. A missing name is untouched; a value of ``None``
            removes the field and its provenance. Defaults to no field change.
        type : str, optional
            New CSL type. ``None`` leaves the type unchanged, and a change records no
            field provenance.
        new_key : str, optional
            Explicit new citation key. It follows the same rules as ``rename()``:
            validated, refused when another reference holds it, promoting an alias when
            it names one, and keeping the previous key as an alias. Cannot be combined
            with ``refresh_key=True``.
        refresh_key : bool, optional
            Derive the key from the updated reference through the active
            ``key_pattern``. The reference's own keys and aliases are excluded from the
            taken set; a collision is suffixed when ``unique_keys`` is true and
            recorded in ``last_collision``. Defaults to ``False``.
        origin : str, optional
            Provenance origin recorded for every field whose value changed. Default
            ``"manual"``.

        Returns
        -------
        UpdateReport
            The saved reference, the record moves and the managed attachment renames.
            A call with no actual change writes nothing and reports no paths.

        Raises
        ------
        KeyError
            If no reference carries ``key``.
        ValueError
            If ``fields`` names a model-owned field, ``new_key`` and ``refresh_key`` are
            both given, the key is malformed or taken by another reference, or a
            changed identifier or normalised title already belongs to another
            reference.
        """
        self._context.last_collision = None
        repository = self._context.repository
        reference = repository.find_by_key(key)
        if reference is None:
            raise KeyError(key)
        if new_key is not None and refresh_key:
            raise ValueError("update() cannot take both new_key and refresh_key")

        patch = dict(fields) if fields is not None else {}
        model_owned = sorted(name for name in patch if name in _MODEL_OWNED_NAMES)
        if model_owned:
            raise ValueError(
                f"field {model_owned[0]!r} is model-owned and cannot be patched through fields"
            )

        new_fields = dict(reference.fields)
        new_provenance = dict(reference.provenance)
        changed = False
        for name, value in patch.items():
            if value is None:
                if name in new_fields:
                    del new_fields[name]
                    new_provenance.pop(name, None)
                    changed = True
            elif name not in new_fields or new_fields[name] != value:
                new_fields[name] = deepcopy(value)
                new_provenance[name] = {"origin": origin, "at": now()}
                changed = True
        new_type = reference.type
        if type is not None and type != reference.type:
            new_type = type
            changed = True

        updated = replace(
            reference,
            type=new_type,
            fields=new_fields,
            provenance=new_provenance,
        )
        key_changed = False
        pending_collision: tuple[str, str] | None = None
        if new_key is not None or refresh_key:
            taken = frozenset(repository.keys() - set(reference.all_keys()))
            if new_key is not None:
                validate_key(new_key)
                if new_key in taken:
                    raise ValueError(f"citation key {new_key!r} is already taken")
                if new_key != updated.citation_key:
                    updated = updated.with_key(new_key)
                    key_changed = True
            else:
                used, collision = self._key_for(updated, None, taken)
                if used != updated.citation_key:
                    updated = updated.with_key(used)
                    key_changed = True
                    pending_collision = collision
        if not changed and not key_changed:
            return UpdateReport(reference=reference, moves=[], renames=[])

        self._check_update_conflicts(reference, updated)

        layout = self._context.layout
        old_record = record_path(repository, reference)
        before_attachments = attachment_paths(layout, reference) if old_record is not None else None
        repository.save(updated)
        saved = repository.get(updated.id) or updated
        if _lookup_changed(reference, saved):
            self._context.unindex(reference)
        self._context.index(saved)
        self._context.last_collision = pending_collision

        moves = record_move(old_record, record_path(repository, saved))
        renames = (
            attachment_moves(layout, before_attachments, saved)
            if before_attachments is not None
            else []
        )
        return UpdateReport(reference=saved, moves=moves, renames=renames)

    def _key_for(
        self, reference: Reference, requested_key: str | None, taken: frozenset[str]
    ) -> tuple[str, tuple[str, str] | None]:
        """Derive or validate a citation key and resolve a uniqueness collision.

        Parameters
        ----------
        reference : Reference
            The reference, carrying the fields the key pattern reads.
        requested_key : str or None
            The key the caller asked for, or ``None`` to derive one.
        taken : frozenset of str
            Keys and aliases already in use by other references.

        Returns
        -------
        key : str
            The validated key to store.
        collision : tuple of (str, str) or None
            ``(requested, used)`` when uniqueness had to suffix the key, else ``None``.
        """
        requested = validate_key(
            requested_key or _derive_key(self._context.key_pattern, reference, taken)
        )
        if not self._context.unique_keys:
            return requested, None
        used, collided_with = ensure_unique(requested, taken)
        return used, (None if collided_with is None else (collided_with, used))

    def _check_update_conflicts(self, before: Reference, candidate: Reference) -> None:
        """Refuse an update whose changed identifier or title names another record."""
        original_identifiers = set(before.identifiers())
        for identifier in candidate.identifiers():
            if identifier in original_identifiers:
                continue
            other = self._context.by_identifier.get(identifier)
            if other is not None and other != before.id:
                raise ValueError(
                    f"identifier {identifier[1]!r} ({identifier[0]}) already belongs to "
                    "another reference"
                )
        old_title = normalise_title(before.title)
        title = normalise_title(candidate.title)
        if title and title != old_title:
            other = self._context.by_title.get(title)
            if other is not None and other != before.id:
                raise ValueError(f"title {candidate.title!r} conflicts with another reference")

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
        return self.update(current_key, new_key=new_key).reference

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
