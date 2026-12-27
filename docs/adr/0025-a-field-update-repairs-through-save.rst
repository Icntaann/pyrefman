A field update repairs through save
===================================

A Field update changes fields, ``type`` or the Citation key of an existing Reference under
its Identity. Every save recomputes the target from the active Layout and moves the Record
and its managed Attachments, applying the current Attachment Pattern and resolving a name
collision with a suffix rather than overwriting another file; the returned UpdateReport
lists the saved Reference, record moves and attachment renames. ``update()`` does not call
``reconcile()``, ``check()`` or ``organize()``: the save already repairs the paths for the
changed record, while ``reconcile()`` stays a report over changes made outside the process
and ``organize()`` remains the explicit repair for layout drift.

The update takes ``key, fields=None, *, type=None, new_key=None, refresh_key=False,
origin="manual"`` and patches only named fields; an absent field stays untouched, an
explicit ``None`` removes a field and its Provenance. A call with no field and no other
change is a no-op: it writes nothing and returns an UpdateReport with empty ``moves`` and
``renames``. A
missing selector raises ``KeyError``. Model-owned names in ``fields`` are refused with
``ValueError``; ``type`` belongs in its own parameter. The update can set ``type`` and an
explicit ``new_key``; ``rename()`` is a thin wrapper with the same key rules and returns
the Reference. ``refresh_key=True`` derives a new key from the updated Reference through
the active ``key_pattern``; it excludes the Reference’s own keys and aliases, honours
``unique_keys`` with the same uniqueness helper as ``add()``, and conflicts with an explicit
``new_key``. A changed key keeps the old key as an Alias. An explicit key conflict, or a
duplicate Identifier or normalised title conflict with another Reference, is refused with
``ValueError`` rather than merged. ``origin`` records a new Provenance entry only for a
field that actually changed; equal values and untouched fields keep their Provenance, and a
``type`` change has no field Provenance. ``last_collision`` is reset at the start and set
only after a successful ``refresh_key`` that resolves a key collision to a different key,
not when the suffix matches the Reference's own current key. The UpdateReport carries only
``reference``, ``moves`` and ``renames``. Repositories without paths return empty ``moves``
and ``renames``.

**Considered options:** calling ``reconcile()``, ``check()``, ``organize(dry_run=True)`` and
``organize()`` in sequence after every update (redundant after ``save()``, scans the whole
Library, hides reports and fails on stores without ``Organizer``); keeping ``new_key`` out
of ``update()`` and forcing a second call (two writes and two reports for one change);
refreshing the key whenever author or year changes (surprising, especially with custom key
patterns); auto-merging a newly colliding Reference (destructive and outside a Field
update).

**Consequences:** the repair is visible in ``UpdateReport`` without a separate repair pass;
external edits still use ``reconcile()`` before ``organize()``; a key change from
``refresh_key=True`` records its collision through ``last_collision``; stores without paths
still accept Field updates; a missing-selector or model-owned-name call leaves the Library
unchanged.
