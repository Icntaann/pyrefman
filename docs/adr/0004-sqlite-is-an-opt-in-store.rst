SQLite is an opt-in store, not the library’s record
===================================================

ADR-0001 says files are the record and the index is disposable. A ``SqliteRepository`` cannot honour that: it makes a database file the only home of the metadata. It exists anyway, because the ``Repository`` port is the design’s central promise and a claim about a port that only one adapter satisfies is untested.

The adapter is therefore a deliberate exception, chosen explicitly by a caller (``ReferenceManager(..., repository=SqliteRepository(path))``), never a default. **A caller who picks it gives up** plain-text diffability, ``organize`` (there is nothing to move), and the guarantee that the library survives without the tool. ``reconcile`` still reports what it can see — a row whose document no longer parses — but ``missing``, ``changed`` and ``adopted`` have no meaning without files.

**Considered options:** making SQLite the default store (fast, but every property ADR-0001 bought is gone); keeping the adapter out of the distribution entirely (the port stays untested against a second implementation).

**Consequences:** the two adapters behave the same through the façade for every case that does not involve files. Where they differ — ``organize``, ``reconcile`` — the difference is visible in the port, not hidden in a conditional.
