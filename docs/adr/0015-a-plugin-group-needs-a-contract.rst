A plugin group needs a contract
===============================

ADR-0003 declared eight entry-point groups and named Enricher and Renderer among the
protocols. Neither protocol exists in ``pyrefman.ports``, and no package fills either group:
a plugin could advertise itself as an enricher or a renderer and the core would have nothing
to do with it. The registry was promising capabilities it cannot deliver, and a group with
no contract also hides the day a typo in a group name stops discovery. The rule is narrower
than the original sketch: every group a plugin can claim maps to a documented contract, and
no group is declared without one.

**Decision: the ``pyrefman.enrichers`` and ``pyrefman.renderers`` groups are removed.** An
Enricher (citation counts, retraction data, abstracts) and a Renderer (full CSL through
citeproc) remain plausible plugins, but each returns when its port exists and a package
fills it; until then the group is not advertised. The remaining groups each map to a
contract: ``pyrefman.importers`` to ``Importer``, ``pyrefman.exporters`` to ``Exporter``,
``pyrefman.resolvers`` to ``Resolver``, ``pyrefman.identifiers`` to ``IdentifierKind``,
``pyrefman.layouts`` to ``Layout`` and ``pyrefman.repositories`` to ``Repository``. A test
over ``GROUPS`` and the group-to-port map keeps that true, so a future group cannot be
declared without a page that documents it.

*Considered options.* Designing the two protocols now would satisfy the letter of the rule,
but their signatures would be invented rather than grown from a caller: nothing exercises an
enricher's merge rule or a renderer's input today. Keeping the groups as planned promises,
with a note that they are planned, leaves the registry claiming what the core cannot do.
Removing the groups costs nothing installed, because nothing filled them.

*Consequences.* Adding an Enricher or a Renderer starts with the port and an amendment to
this decision, not with an entry-point group. ``Layout`` and ``Repository`` stay despite
having no plugin yet: their ports exist, which is the distinction this decision draws.
Startup also names the incomplete pairings it can already see — a resolver whose scheme no
installed kind owns, and a kind no resolver claims — by raising one ``UserWarning`` per
problem when a ``ReferenceManager`` is constructed and listing the same sentences on
``ReferenceManager.plugin_warnings``; a healthy installation stays silent.
