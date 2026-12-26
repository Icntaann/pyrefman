# pyrefman-pubmed

A PubMed resolver and the PMID identifier kind for
[pyrefman](https://github.com/Icntaann/pyrefman).

```sh
pip install pyrefman pyrefman-pubmed
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("~/Library")
reference = manager.add(identifier="pmid:22664220")
print(reference.title)
```

The package registers two entry points: the PMID kind under `pyrefman.identifiers`,
because a package owns the identifier scheme it resolves (ADR-0012), and the resolver under
`pyrefman.resolvers`. Nothing in your code names either one.

## What it claims

`pmid:22664220` in any case and the two URL shapes PubMed uses are one identifier with the
digits as its canonical form:

| Written as | Canonical |
|---|---|
| `pmid:22664220`, `PMID: 22664220` | `22664220` |
| `https://pubmed.ncbi.nlm.nih.gov/22664220/` | `22664220` |
| `https://www.ncbi.nlm.nih.gov/pubmed/22664220` | `22664220` |

A bare number is never claimed. Any run of digits could be a page, a year or a postal code,
and the PDF importer's text scan would send all of them to the resolver. A PMID is one to
eight digits and never starts with zero; `pmid:abc` is refused before any request is made.
A `?term=` URL is a search, not an identifier.

## What it maps

The resolver asks PubMed's `efetch.fcgi` for the record as XML and returns the citation
fields: title, authors, journal and its abbreviation, volume, issue, pages, publication date,
abstract, DOI and item type. The PMID travels in `custom.refman.identifiers.pmid`, the same
slot the MEDLINE importer writes, so an imported record and a resolved one recognise each
other.

The element-to-field mapping is `pyrefman-medline`'s `entries_from_text`, not a copy. A
resolved record therefore agrees with an import of the same response body, and a fix to the
importer reaches the resolver too. This is the one place where a plugin depends on a sibling
package: the dependency is deliberate, and an agreement test runs both over the same
recorded fixture.

MeSH headings and the other clinical metadata are not mapped: they are out of scope for a
resolver, which returns citation fields, not a clinical record.

## When it cannot answer

`add()` returns `None` and `manager.last_resolution.error` says why. None of these raises:

- an unknown PMID (PubMed answers HTTP 200 with an empty article set),
- an id the service refuses (HTTP 400 with the service's own sentence),
- a rate limit (HTTP 429; the unauthenticated limit is three requests per second),
- a network failure or an unreadable body.

The request names the package and a contact URL in its `User-Agent`, as NCBI's usage note
asks. The service is exercised from recorded responses in the tests, never the live
endpoint.

**Status: alpha.**

## License

MIT. See [LICENSE](LICENSE).
