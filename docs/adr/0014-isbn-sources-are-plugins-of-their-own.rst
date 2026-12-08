ISBN sources are plugins of their own
=====================================

ADR-0011 decided that ``pyrefman-isbn`` ships all three sources, with Open Library as the
constructor default, because three entry points for one scheme would resolve to whichever
plugin was discovered first. That was a statement about entry points, not about packages:
since then resolvers gained ``priority``, so several resolvers claiming one scheme are
ordered by a number the package states rather than by installation order. The premise of
the earlier decision is gone, and the argument against it still stands: a package that owns
a scheme and a package that answers a scheme are different contracts, and one source
package can answer a second scheme without touching the owner of either.

**Decision: ``pyrefman-isbn`` owns the ``isbn`` kind and nothing else, and each source is a
distribution of its own.** ``pyrefman-openlibrary`` (provenance ``isbn-openl``),
``pyrefman-googlebooks`` (``isbn-google``) and ``pyrefman-wikipedia``
(``isbn-wikipedia``) each depend on ``pyrefman-isbn`` for the kind and the arithmetic, and
each registers one resolver under ``pyrefman.resolvers``. Every one of them answers the
``isbn`` scheme; among those installed, the lowest ``priority`` is asked first and a miss
passes to the next, so installing two sources chains them in the order the packages state.
``pyrefman-isbn`` keeps the kind, ``canonical_isbn`` and ``isbn10_from_13``.

*Considered options.* One package with a constructor — the previous decision — keeps the
sources in step and needs no new distribution, but it makes the scheme owner depend on
three HTTP routes it does not use, and a user who wants one source installs the other two.
One package with three entry points all claiming ``isbn`` was rejected when ADR-0011 was
written and would still be a package with three mappings and one release cadence. A source
per distribution costs three more releases but lets a source be fixed, replaced or refused
alone, and lets a source serve a scheme whose owner it does not own.

*Consequences.* Three more distributions to keep released alongside the kind, and the kind
package has to be installed for any of them to be recognised — a source without the owner
cannot even parse the value it answers. Installing several sources chains them: a book
Open Library does not know reaches Google Books, and the report names which resolver
answered, so provenance still says ``isbn-openl`` rather than a generic ``isbn``. Nothing
is cached, as ADR-0011 already decided. ADR-0013's route to Wikipedia through Wikidata is
unchanged; only the package it lives in is.
