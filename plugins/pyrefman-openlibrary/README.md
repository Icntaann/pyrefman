# pyrefman-openlibrary

An Open Library resolver for [pyrefman](https://github.com/Icntaann/pyrefman).

```sh
pip install pyrefman pyrefman-isbn pyrefman-openlibrary
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
reference = manager.add(identifier="isbn:9780262033848")
print(reference.title)  # Introduction to Algorithms
```

The plugin registers itself through the `pyrefman.resolvers` entry-point group, so nothing
in your code names it. It answers the `isbn` scheme, and it depends on `pyrefman-isbn`,
which owns the kind and the ISBN arithmetic: a malformed value is refused there, before
this package is asked.

```python
from pyrefman_openlibrary import OpenLibraryResolver

fields, error = OpenLibraryResolver().resolve("9780262033848")
```

## Several sources, one scheme

More than one package can answer an ISBN. Each states a `priority`, the lowest number is
asked first, and a source that does not know the book says so and passes the lookup to the
next. Open Library declares `priority = 10` and is the first of the three sources: a
Wikipedia or Google Books package installed beside it is asked only after Open Library has
no record. Nothing is cached and no configuration file chooses the order — the installed
packages state it (ADR-0014).

A miss is an ordinary answer: `resolve()` returns `(None, error)` and never raises. The
error names Open Library and the ISBN, whether the book is unknown, the service answered
an HTTP status, the request timed out, or the body was not the shape expected. The record's
provenance says `isbn-openl`, so a library records which source answered instead of a
generic `isbn`.

## What the mapping reads

The resolver asks `https://openlibrary.org/api/books?bibkeys=ISBN:{isbn}&format=json&jscmd=data`
through the core's shared fetch helper, which sends the one `pyrefman` `User-Agent`. From the
recorded answer it maps title, authors as literal names, publisher and place, the date,
the page count and the record URL; the canonical thirteen-digit ISBN and its ten-digit twin
go to `ISBN` and `custom.identifiers`. Only the standard library is used. Tests answer from
recorded responses, never the live service.

**Status: alpha.** The mapping covers the bibliographic fields Open Library's `data` view
is reliable for; subjects, tables of contents and cover images are not mapped.

## License

MIT. See [LICENSE](LICENSE).
