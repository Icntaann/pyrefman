# pyrefman-arxiv

An arXiv resolver for [pyrefman](https://github.com/Icntaann/pyrefman).

```sh
pip install pyrefman pyrefman-arxiv
```

```python
from pyrefman import ReferenceManager

manager = ReferenceManager("library")
reference = manager.add(identifier="arXiv:2101.00001")
print(reference.title, reference.year)
```

The plugin registers itself through the `pyrefman.resolvers` entry-point group. The arXiv
identifier has no CSL field, so it is stored in the record's own
`custom.refman.identifiers` — which is what lets two preprints, one from arXiv and one from
a DOI, be recognised as the same work.

**Status: alpha.** Mapped: title, authors, publication date, journal reference, DOI, URL,
and the identifier itself. Authors arrive as literal names rather than split into family
and given — arXiv writes them as one string, and guessing the split would break names like
*van der Waals*. Abstracts are not mapped: they belong to an enricher, not a resolver.
