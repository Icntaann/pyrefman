Files are the Record, the Index is derived
==========================================

A Library has to stay readable without the tool: survive a lost database, be versionable in
git, be shareable through a synced folder. So every Reference lives as a file on disk, and
the SQLite index is a disposable acceleration structure that ``reconcile`` rebuilds. Identity
is stored *inside* the Record as a UUID, not in the directory name — unlike Papis, where
directory name and ``ref`` carry identity and a rename breaks it.

**Considered options:** database only (fast, but the Library becomes a binary artefact —
not diffable, not readable without the tool); filesystem only, as Papis does (readable, but
no remote operation and no transactional merge).

**Consequences:** every write touches two places — Record first, Index second. An abort in
between leaves the Index stale, never the Record. Conflicts are reported, not silently
resolved: a missing file is ``missing``, an orphaned file is ``orphaned``.
