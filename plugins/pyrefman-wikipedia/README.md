# pyrefman-wikipedia

A Wikipedia resolver for [pyrefman](https://github.com/Icntaann/pyrefman).

```sh
pip install pyrefman pyrefman-isbn pyrefman-wikipedia
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("~/Library")
reference = manager.add(identifier="isbn:9780262033848", type="book")
print(reference.title)  # Introduction to Algorithms
```

The plugin registers itself through the `pyrefman.resolvers` entry-point group, so nothing
in your code names it. It answers the `isbn` scheme and depends on `pyrefman-isbn`, which
owns the identifier kind: installing both is enough for an ISBN to be recognised.

**Status: alpha.** The mapping covers the fields a Wikidata edition item actually carries;
a claim the item does not have is left out rather than guessed.

## Wikipedia, found through Wikidata

Wikipedia's own search index matches the words on a page, so searching it for an ISBN
returns the pages that *cite* the book (a review, a syllabus, a bibliography) rather than a
record of the book. There is no rule that turns that set into one book, and the first hit
is as likely to be a review as the book itself (ADR-0013).

So the service keeps the name Wikipedia, because that is the encyclopaedia whose article a
citation wants, and finds the article through Wikidata: the edition item whose P212 ISBN
statement carries the requested value, read with `wbgetentities`. The record's provenance
says `isbn-wikipedia`, the field values are Wikidata's, and the one value that comes from
English Wikipedia is the `URL`.

## Fields

The lookup reads the edition item's claims:

| CSL field | Wikidata |
| --- | --- |
| `title` | P1476, or the item's English label |
| `author` | P50, as literal names |
| `publisher` | P123 |
| `issued` | P577 |
| `number-of-pages` | P1104 |
| `ISBN` | the requested value, canonicalised |
| `custom.refman.identifiers.ISBN` | P957 when it names this book, else the derived twin |
| `URL` | the work item's enwiki sitelink, else the edition's |

The `type` is `book`. A lookup is two requests, plus one for the work, publisher and author
items together; nothing is cached, because the caller decides how often a value is worth
asking for (ADR-0011).

## Where it sits in the priority chain

`WikipediaResolver` declares `priority = 30`. Among the resolvers that claim `isbn`, the
lowest number is asked first and an error passes to the next one, so installing this
package beside [`pyrefman-openlibrary`](https://pypi.org/project/pyrefman-openlibrary/)
and [`pyrefman-googlebooks`](https://pypi.org/project/pyrefman-googlebooks/), whose
priorities are lower, asks it last: its route takes three requests and is only as complete
as Wikidata's ISBN statements. Installed alone, it is the only source asked. When no source
knows the ISBN, `add()` returns `None` and `manager.last_resolution.error` says why.

## Reports, not exceptions

An unknown ISBN, an HTTP status, a timeout and a body that is not what Wikidata documents
all become an error string naming Wikipedia and the ISBN. A plugin that raised through the
caller would take down an import over one book.

## License

MIT. See [LICENSE](LICENSE).
