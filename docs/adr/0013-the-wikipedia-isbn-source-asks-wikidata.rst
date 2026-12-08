The Wikipedia ISBN source asks Wikidata
========================================

Ticket #67 asks for a Wikipedia source. Wikipedia has no route from an ISBN to the book
itself: its search index matches the words on a page, so an ISBN search returns articles
that cite the book — a review, a syllabus, a bibliography — not a record of the book. An
article that describes a book is addressed by its title, and the title is precisely what an
ISBN lookup is trying not to guess.

**Decision: the ``wikipedia`` source is reached through Wikidata.** The source package
asks Wikidata's SPARQL statement search for the edition whose ISBN-13 statement (P212)
matches
the requested value, then reads that item with ``wbgetentities``: the title (P1476 or the
English label), authors (P50), publisher (P123), publication date, and the work it is an
edition of (P629). The article address comes from the enwiki sitelink of that work item,
falling back to the edition item's own sitelink. The answer is recorded with provenance
``isbn-wikipedia``. Statement values are stored with hyphens while a canonical ISBN is not,
so the comparison ignores the separators instead of rebuilding them.

*Considered options.* Wikipedia's open search is one request and no key, but it answers
with pages that cite the ISBN; there is no rule that turns that set into one book, and the
first hit is as likely to be a review as the book. The MediaWiki REST search endpoint takes
text, not an identifier, so searching by title would require a title from somewhere else —
the lookup would depend on the answer it was trying to produce. Dropping the source keeps
the package smaller, but the ticket names it, and a Wikimedia route needs no API key and no
new distribution. Reading the ISBN statement directly from Wikipedia's own pages is not a
route at all: the pages do not carry structured ISBN data.

*Consequences.* The source is only as complete as Wikidata's ISBN statements: a book with
no item, or with the statement missing or wrong, is a miss reported as a miss. A lookup is
two requests — the statement search, then the entities — and one more when the related work,
publisher and author items are read. Nothing is cached, as ADR-0011 already decides.
Because the route asks Wikidata rather than Wikipedia, the provenance says
``isbn-wikipedia`` while the field values are Wikidata's; the article URL is the one value
that comes from English Wikipedia. This route was never a fallback after Open Library or
Google Books, and no caller chooses it in code any more: ADR-0014 makes it a distribution
of its own.

.. note::

   ADR-0014 replaces the packaging ADR-0011 decided: this route ships as
   ``pyrefman-wikipedia``, chained by ``priority`` rather than chosen in a constructor.
   The route described above is unchanged.
