# pyrefman-isbn

An ISBN identifier kind and resolver for [pyrefman](https://github.com/Icntaann/pyrefman).

```sh
pip install pyrefman pyrefman-isbn
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
reference = manager.add(identifier="9780262033848")
print(reference.title, reference.year)
```

The plugin owns the `isbn` scheme: ten or thirteen digits, `978`/`979` for the
thirteen-digit form, the check digit verified, and `ISBN:` labels, spaces and hyphens
normalised. A valid ten-digit ISBN is converted locally to its thirteen-digit form, so a
resolver always receives the same value; a bad check digit is refused before any source is
asked.

## Sources

Open Library is registered by the package's `isbn-openl` entry point. The other two are a
constructor choice, not a configuration file or a fallback chain — a book Open Library does
not know is an error naming Open Library and the ISBN, not an invitation to ask twice more.

```python
from pyrefman.plugins import Registry
from pyrefman_isbn import IsbnResolver, isbn_kind

registry = Registry()
registry.register("identifiers", isbn_kind())
registry.register("resolvers", IsbnResolver(source="google-books"))
manager = ReferenceManager("library", registry=registry)
```

| `source=` | provenance | what it supplies |
| --- | --- | --- |
| `open-library` | `isbn-openl` | title, authors, publisher, place, date, page count, URL, both ISBN spellings |
| `google-books` | `isbn-google` | title and subtitle, authors, publisher, date, page count, URL, both ISBN spellings |
| `wikipedia` | `isbn-wikipedia` | title, authors, publisher, date, the English Wikipedia article URL, both ISBN spellings |

Google Books answers keyless calls from many hosts with `429 Too Many Requests`; that is
reported as Google Books' answer. Wikipedia has no ISBN→book route: its search returns
pages that merely cite the book. The `wikipedia` source therefore asks Wikidata for the
edition whose `P212` statement is the ISBN, takes the edition's claims and follows its work
item's enwiki sitelink to the article. That is the one Wikimedia route that resolves an
ISBN; the article it finds is a real encyclopedia article, not the citing page Wikipedia's
own search would return.

## ISBNs in the record

CSL has one `ISBN` field, so the canonical thirteen-digit value goes there. When the ISBN
also has a ten-digit form, it is kept under `custom.refman.identifiers.ISBN`, so a library
can recognise the same book from either spelling. A `979` ISBN has no ten-digit twin.

**Status: alpha.** Every source is mapped from a recorded response in the tests, never the
live service. A missing book is an error naming the source and the ISBN; a 400, 429 or
timeout is reported as the source's answer. Fields a source does not carry are left out
rather than guessed.
