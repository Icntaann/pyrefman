An identifier kind is a plugin, and one plugin owns it
========================================================

The library decides what an identifier is with a function in the core: a fixed table of
schemes, a DOI pattern, an arXiv pattern and an ISBN check digit. Adding PMID or DBLP would
mean another core edit, and the ISBN check digit is needed in two places at once — the ISBN
resolver that accepts a value and the PDF importer that scans text for one. A core that knows
every identifier shape is a core that claims capabilities it may not have, since recognising
an ISBN without an ISBN resolver only produces a value nothing can look up.

**Decision: the form of an identifier is provided by a plugin, and exactly one plugin owns
each scheme.** An identifier kind is a value: the scheme, the patterns that find it, and the
function that validates it and returns its canonical form. Kinds are registered under a
`pyrefman.identifiers` entry point and the core API — `Identifier.parse` and
`find_identifiers` — works only with the kinds that are installed. A value whose scheme has no
installed owner is not an identifier, however much it looks like one; the error names the
schemes that are installed, so the message stays actionable. The DOI kind belongs to
`pyrefman-doi`, the arXiv kind to `pyrefman-arxiv`, the ISBN kind to `pyrefman-isbn`, the PMID
kind to `pyrefman-pubmed`, the DBLP kind to `pyrefman-dblp`. A package that resolves a scheme
without owning its kind depends on the owner: `pyrefman-crossref` uses the DOI kind from
`pyrefman-doi`. A second registration for an owned scheme is refused and reported rather than
silently replacing the first.

*Considered options.* A core table that always recognises every scheme is simpler and gives
the better error — "no resolver claims the scheme isbn" tells the user to install a package,
while "unknown identifier" does not. It also makes the core assert five identifier shapes
forever, recognises values nothing can resolve, and lets the PDF importer report identifiers
the installation cannot use. Letting each resolver define its own kind would give the DOI two
owners, since both Crossref and the generic DOI resolver claim that scheme, and two copies of
one pattern drift. A shared package for the DOI kind alone would be more machinery than the
pattern is worth.

*Consequences.* Removing the built-in shapes is a wide change: every resolver package must
provide its kind before the core table can go, so the work is sequenced expand, migrate,
contract rather than one commit. Until the owning package is installed, its identifiers are
unknown; that is the intended meaning of "recognised" in the glossary. Identifier kinds and
resolvers stay separate contracts — a package may provide one, the other or both — and the
PDF importer scans with the same registry, so what it finds is exactly what the installation
can resolve. The ownership map is part of the model, not an implementation detail: a new
scheme is a new owner, and a second package claiming it is a conflict to resolve, not a
convenience to allow.
