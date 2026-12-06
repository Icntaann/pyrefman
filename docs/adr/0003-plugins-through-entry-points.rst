Plugins through entry points, separate protocols
================================================

Everything that talks to the outside world is a plugin: Importers (BibTeX, CSL-JSON, PDF),
Resolvers (DOI, arXiv), Enrichers (extra fields), Layouts (file placement), Repositories
(SQLite, remote) and Renderers (citations). They are discovered through ``entry_points``
groups (``pyrefman.importers``, ``pyrefman.resolvers``, ``pyrefman.enrichers``,
``pyrefman.layouts``, ``pyrefman.repositories``, ``pyrefman.renderers``), so that
``pip install pyrefman-crossref`` takes effect without configuration; an explicit ``register()``
covers tests where nothing is installed.

Six separate protocols instead of one generic hook, because each stage has its own failures
and delivers different data: a Resolver can fail without ending the import; a Renderer needs
different input than a Layout. A shared hook turns every signature into a special case.

**Considered options:** a single generic hook (every signature becomes a special case,
errors cannot be handled per stage); explicit registration only (no ecosystem, every
installation needs wiring code).

**Consequences:** the core knows only the protocols, never the concrete packages. A failing
Resolver is a report in the result, not a crash of the import.
