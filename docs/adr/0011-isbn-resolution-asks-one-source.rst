ISBN resolution asks one source at a time
=========================================

.. note::

   Superseded by ADR-0014: ``pyrefman-isbn`` now owns the ``isbn`` kind alone, and each
   source is a distribution of its own, chained by resolver ``priority``.

An ISBN names a book, but no free service is both complete and stable: Open Library answers
without a key and returns title, authors, publisher, date, pages and both ISBN spellings;
Google Books answered a keyless request with ``429 Too Many Requests`` while this was being
decided and wants a project for a dependable quota; Wikipedia carries little beyond a title.

**Decision: ``pyrefman-isbn`` ships all three sources, and Open Library is the registered
default.** The package exposes one resolver class whose constructor takes a source, and its
entry point registers the Open Library instance. A user who wants Google Books or Wikipedia
constructs the resolver with that source and registers it, the same way any plugin is chosen
explicitly. No automatic fallback: a missing book is a failure with a reason, not an
invitation to ask two more services. The resolver reports the source it used, so provenance
says ``isbn-openl`` rather than a generic ``isbn``.

*Considered options.* Google Books as the only source has the better catalogue for recent and
technical books but cannot be relied on without a key, and its author names are worse
structured. A fallback chain would hide which service answered, triple the mapping and the
tests, and turn one lookup into three network calls whenever a book is absent. Three separate
entry points would all claim the ``isbn`` scheme, and the winner would be whichever plugin was
discovered first — that is installation order, not a default.

*Consequences.* Selecting another source is a code-level choice, not a setting; pyrefman has
no configuration file and this is not the decision that introduces one. Adding a fourth source
is a row in the package and a constructor value, not a new plugin. A bare ISBN pasted without
a prefix must be recognised as ``isbn``, or the resolver would be unreachable from the façade;
since ADR-0012 that spelling belongs to the kind ``pyrefman-isbn`` owns. The resolver sends a
``User-Agent`` with a contact address and does not cache: Open Library asks for identification
and for answers to be reused, so a caller who resolves the same ISBN repeatedly should do the
caching.
