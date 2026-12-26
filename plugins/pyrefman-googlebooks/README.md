# pyrefman-googlebooks

A Google Books resolver for [pyrefman](https://github.com/Icntaann/pyrefman).

```sh
pip install pyrefman pyrefman-googlebooks
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("~/Library")
reference = manager.add(identifier="9781493905249", type="book")
print(reference.title)  # Ecoregions: The Ecosystem Geography of the Oceans and Continents
```

The plugin registers itself through the `pyrefman.resolvers` entry-point group, so nothing
in your code names it. It depends on `pyrefman-isbn`, which owns the `isbn` identifier kind
and the checksum arithmetic, so installing this package is enough for an ISBN to be
recognised.

`GoogleBooksResolver` asks `https://www.googleapis.com/books/v1/volumes?q=isbn:<isbn>` and
maps the first volume's `volumeInfo` to CSL: title and subtitle, authors, publisher,
publication date, page count, the canonical URL, both ISBN spellings and `type: book`. The
answer's own ISBNs are ignored in favour of the requested value, canonicalised locally.

**Status: alpha.** Only the fields above are mapped; Google Books carries more (categories,
language, preview links) that the resolver leaves for an enricher.

## Several ISBN sources chain by `priority`

More than one source package can be installed at once. Each declares a `priority`, the
library asks the lowest number first, and a source that answers with no fields passes to
the next one, so installing two sources chains them in the order the packages state
(ADR-0014). No source is chosen by installation order and nothing is cached.

This resolver declares `priority = 20`: an ISBN source declaring a lower number, such as an
Open Library package, is asked first, and Google Books answers when that one does not know
the book. The record's provenance says which resolver answered (`isbn-google` here, not a
generic `isbn`), so a chained lookup still says where the fields came from.

## The 429 without an API key

Google Books answers `HTTP 429 Too Many Requests` to this host when no API key is supplied;
that is the service's normal answer to an unauthenticated caller, not a bug in this package.
The resolver reports it as an error string naming Google Books and the ISBN, like every
other failure: a lookup never raises, and a rate-limited book simply does not resolve here.
Authenticated use needs `key=` on the query, which this package does not send yet.

## License

MIT. See [LICENSE](LICENSE).
