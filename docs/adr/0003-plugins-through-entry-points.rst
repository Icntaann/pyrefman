Plugins through entry points, separate protocols
================================================

Everything that talks to the outside world is a plugin: Importers (BibTeX, CSL-JSON, PDF),
Exporters (BibTeX), Resolvers (DOI, arXiv), Enrichers (extra fields), Layouts (file
placement), Repositories (SQLite, remote) and Renderers (citations). They are discovered
through ``entry_points`` groups (``pyrefman.importers``, ``pyrefman.exporters``,
``pyrefman.resolvers``, ``pyrefman.enrichers``, ``pyrefman.layouts``,
``pyrefman.repositories``, ``pyrefman.renderers``), so that
``pip install pyrefman-crossref`` takes effect without configuration; an explicit ``register()``
covers tests where nothing is installed.

Six separate protocols instead of one generic hook, because each stage has its own failures
and delivers different data: a Resolver can fail without ending the import; a Renderer needs
different input than a Layout. A shared hook turns every signature into a special case.

Amendment (December 2026): exporters got their own protocol and group. Reading and writing a
format are different jobs with different shapes — one answers a file extension, the other a
format name — and the core had been writing BibTeX through a hard-wired import until the
BibTeX support became its own distribution.

**Considered options:** a single generic hook (every signature becomes a special case,
errors cannot be handled per stage); explicit registration only (no ecosystem, every
installation needs wiring code).

**Consequences:** the core knows only the protocols, never the concrete packages. A failing
Resolver is a report in the result, not a crash of the import.

Amendment (December 2026): the group list above is superseded. ``pyrefman.enrichers`` and
``pyrefman.renderers`` were declared without a protocol and are removed; every remaining
group maps to a port. See ADR-0015.
