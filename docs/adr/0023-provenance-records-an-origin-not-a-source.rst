Provenance records an Origin, not a Source
==========================================

Two things in the library were called a source. A **Source** is a library outside pyrefman —
a Zotero collection, a directory read in one go — and a plugin implements it as a port. The
label on a field's provenance (``manual``, ``bibtex``, ``doi``) and on an attachment says
what brought the value, which may be an Importer or a Resolver and is not a Source. The
same word in the API and in ``refman.csl.yaml`` made the two impossible to tell apart.

**Decision: the label is an Origin.** ``FieldPayload``, ``Reference.create``, ``add`` and
``attach`` take an ``origin`` (and per-field ``field_origins``); an attachment and each
provenance entry store ``origin``. Existing records carrying the old ``source`` key are
still read, and are written with ``origin`` the next time they are saved. The CSL field
``source`` and the path an import read are untouched: they never meant this label.

*Considered options.* Keeping the API as it was and using ``--origin`` only in the command
line would leave Python callers with the ambiguous word and document a permanent
translation. Renaming the on-disk key without reading the old one would silently reset the
provenance of existing libraries, which is worse than the name clash.

*Consequences.* This is a breaking change to the public API and to the written record,
made while the library is alpha. In-tree plugins move with it. A reader of the previous
version treats a rewritten record as having no provenance, so libraries shared with an
older copy keep their old files until the new version writes them.
